#!/usr/bin/env python3
"""Atlas «estancias»: dibuja lo impreso, lo pintado y el género de los interiores de Calle del Sol.

    python3 -P tools/world/make_interiores.py                    todas las celdas (4 procesos, un par de minutos)
    python3 -P tools/world/make_interiores.py tele reloj          repinta solo esas en el atlas que ya hay
    python3 -P tools/world/process_textures.py --only estancias   lo publica en public/assets/env/textures/estancias

Salida: _gen/estancias_albedo.png (2048 × 2048, RGB, sRGB), con el reparto de atlas_interiores.RECT.
Todo se genera aquí, sin imágenes de fuera: las escenas de cuadros y fotos son volúmenes con luz y sombra (marcha de
rayos) que luego se pintan a pincel o se revelan como foto vieja; la letra de tiza y de rotulador es de trazo propio.
Marcas, nombres, lugares, equipos y personas: inventados.
"""
import math
import os
import sys
import zlib

import numpy as np
from PIL import Image, ImageDraw, ImageFont

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import atlas_interiores as AI  # noqa: E402

GEN = os.path.join(HERE, '_gen')
SALIDA = os.path.join(GEN, 'estancias_albedo.png')
SS = 4                                   # sobremuestreo: se dibuja a 4× y se reduce
F32 = np.float32
_U = '/usr/share/fonts/opentype/urw-base35/'
_N = '/usr/share/fonts/truetype/noto/'
FUENTES = {
    'script': _U + 'Z003-MediumItalic.otf', 'serif': _U + 'P052-Bold.otf', 'serifi': _U + 'P052-BoldItalic.otf',
    'libro': _U + 'P052-Roman.otf', 'gorda': _U + 'URWBookman-Demi.otf', 'gordai': _U + 'URWBookman-DemiItalic.otf',
    'siglo': _U + 'C059-Bold.otf', 'sigloi': _U + 'C059-BdIta.otf', 'romana': _U + 'NimbusRoman-Bold.otf',
    'estrecha': _U + 'NimbusSansNarrow-Bold.otf', 'estrechar': _U + 'NimbusSansNarrow-Regular.otf',
    'gotica': _U + 'URWGothic-Demi.otf', 'goticar': _U + 'URWGothic-Book.otf', 'mono': _U + 'NimbusMonoPS-Bold.otf',
    'sans': _U + 'NimbusSans-Regular.otf', 'sansb': _U + 'NimbusSans-Bold.otf', 'sansbi': _U + 'NimbusSans-BoldItalic.otf',
    'cond': '/usr/share/fonts/truetype/dejavu/DejaVuSansCondensed-Bold.ttf',
    'didona': _N + 'NotoSerifDisplay-Bold.ttf', 'didonai': _N + 'NotoSerifDisplay-BoldItalic.ttf',
}
_fuente = {}


def fuente(k, tam):
    c = (k, max(4, int(round(tam))))
    if c not in _fuente:
        _fuente[c] = ImageFont.truetype(FUENTES[k], c[1])
    return _fuente[c]


# ================================================================================================ utilidades
def rgb(c):
    """'#rrggbb', gris 0-255 o (r, g, b[, a]) 0-255 → tupla de enteros."""
    if isinstance(c, str):
        c = c.lstrip('#')
        return tuple(int(c[i:i + 2], 16) for i in range(0, len(c), 2))
    if isinstance(c, (int, float)):
        return (int(c),) * 3
    return tuple(int(round(v)) for v in c)


def f(c):
    """Color → array 0-1 de 3."""
    return np.array(rgb(c)[:3], F32) / 255


def arr(im):
    return np.asarray(im, F32) / 255


def img(a):
    return Image.fromarray((np.clip(a, 0, 1) * 255 + 0.5).astype(np.uint8))


def suave(x, a, b):
    t = np.clip((x - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


def mezcla(a, b, m):
    """a → b según la máscara m (h, w)."""
    b = np.asarray(b, F32)
    return a + (b - a) * (m[..., None] if np.ndim(m) == a.ndim - 1 else m)


def desenfoca(a, r):
    if r <= 0:
        return a
    if a.ndim == 2:
        return np.asarray(_gauss(a, r), F32)
    return np.dstack([_gauss(a[..., k], r) for k in range(a.shape[2])])


def _gauss(a, r):
    """Gaussiano en coma flotante (tres pasadas de caja con sumas acumuladas)."""
    a = a.astype(np.float64)
    w = max(1, int(round(math.sqrt(4 * r * r + 1))))
    w += 1 - w % 2
    n = w // 2
    for eje in (0, 1):
        for _ in range(3):
            p = np.pad(a, [(n + 1, n) if e == eje else (0, 0) for e in (0, 1)], mode='edge')
            c = np.cumsum(p, axis=eje)
            a = (c[w:, :] - c[:-w, :] if eje == 0 else c[:, w:] - c[:, :-w]) / w
    return a.astype(F32)


def ruido(h, w, esc, rng, oct=4, pers=0.5, ax=1.0, ay=1.0):
    """Ruido suave de media 0 y desviación 1; esc = tamaño del grano en px (ax, ay lo estiran)."""
    out, amp = np.zeros((h, w), F32), 1.0
    for _ in range(oct):
        nx, ny = int(w / max(esc * ax, 1)) + 3, int(h / max(esc * ay, 1)) + 3
        g = Image.fromarray(rng.random((ny, nx)).astype(F32))
        ex, ey = (nx - 2) * max(esc * ax, 1), (ny - 2) * max(esc * ay, 1)
        ox, oy = rng.random() * 0.9, rng.random() * 0.9
        g = g.resize((w, h), Image.BICUBIC, box=(ox, oy, ox + (nx - 2) * w / ex, oy + (ny - 2) * h / ey))
        out += amp * np.asarray(g, F32)
        amp *= pers
        esc /= 2
        if esc < 1:
            break
    out -= out.mean()
    return out / max(out.std(), 1e-6)


def muestrea(a, x, y):
    """Lectura bilineal de a en (x, y) px."""
    h, w = a.shape[:2]
    x, y = np.clip(x, 0, w - 1.001), np.clip(y, 0, h - 1.001)
    i, j = x.astype(np.int32), y.astype(np.int32)
    fx, fy = (x - i).astype(F32), (y - j).astype(F32)
    if a.ndim == 3:
        fx, fy = fx[..., None], fy[..., None]
    return (a[j, i] * (1 - fx) + a[j, i + 1] * fx) * (1 - fy) + (a[j + 1, i] * (1 - fx) + a[j + 1, i + 1] * fx) * fy


def malla(h, w):
    y, x = np.mgrid[0:h, 0:w].astype(F32)
    return x, y


def ondula(a, rng, esc, amp):
    """Deforma la imagen con ruido: quita la perfección de las líneas."""
    h, w = a.shape[:2]
    x, y = malla(h, w)
    return muestrea(a, x + ruido(h, w, esc, rng, 2) * amp, y + ruido(h, w, esc, rng, 2) * amp)


def celdillas(h, w, tam, rng):
    """Voronoi: distancia al borde de la celda (px) y número de celda."""
    ny, nx = int(h / tam) + 3, int(w / tam) + 3
    px, py = rng.random((ny, nx)).astype(F32), rng.random((ny, nx)).astype(F32)
    x, y = malla(h, w)
    i, j = (x / tam).astype(np.int32) + 1, (y / tam).astype(np.int32) + 1
    d1, d2, idn = np.full((h, w), 1e9, F32), np.full((h, w), 1e9, F32), np.zeros((h, w), np.int32)
    for dj in (-1, 0, 1):
        for di in (-1, 0, 1):
            jj, ii = j + dj, i + di
            jj, ii = np.clip(jj, 0, ny - 1), np.clip(ii, 0, nx - 1)
            d = np.hypot((ii - 1 + px[jj, ii]) * tam - x, (jj - 1 + py[jj, ii]) * tam - y)
            men = d < d1
            d2 = np.where(men, d1, np.minimum(d2, d))
            idn = np.where(men, jj * nx + ii, idn)
            d1 = np.where(men, d, d1)
    return (d2 - d1) * 0.5, idn


def baja(a, w, h):
    return arr(img(a).resize((w, h), Image.LANCZOS)) if a.shape[:2] != (h, w) else a


class Dib:
    """Dibujo vectorial en píxeles de la celda (con decimales); por dentro va a SS×."""

    def __init__(s, w, h, fondo=0, modo='RGB', ss=SS):
        s.w, s.h, s.ss, s.modo = w, h, ss, modo
        W, H = int(round(w * ss)), int(round(h * ss))
        if isinstance(fondo, np.ndarray):
            s.im = img(fondo)
            if s.im.size != (W, H):
                s.im = s.im.resize((W, H), Image.BICUBIC)
        else:
            s.im = Image.new(modo, (W, H), rgb(fondo)[:3] if modo == 'RGB' else fondo)
        s.d = ImageDraw.Draw(s.im, 'RGBA' if modo == 'RGB' else None)

    def _c(s, c):
        return c if c is None or s.modo == 'L' else rgb(c)

    def rect(s, x0, y0, x1, y1, c=None, r=0, borde=None, g=1):
        k = s.ss
        q = (x0 * k, y0 * k, x1 * k - 1, y1 * k - 1)
        if q[2] < q[0] or q[3] < q[1]:
            return s
        gr = max(1, int(round(g * k))) if borde is not None else 0
        if r:
            s.d.rounded_rectangle(q, r * k, fill=s._c(c), outline=s._c(borde), width=gr)
        else:
            s.d.rectangle(q, fill=s._c(c), outline=s._c(borde), width=gr)
        return s

    def poli(s, pts, c):
        s.d.polygon([(x * s.ss, y * s.ss) for x, y in pts], fill=s._c(c))
        return s

    def elipse(s, cx, cy, rx, ry=None, c=None, borde=None, g=1):
        k, ry = s.ss, rx if ry is None else ry
        s.d.ellipse(((cx - rx) * k, (cy - ry) * k, (cx + rx) * k, (cy + ry) * k), fill=s._c(c), outline=s._c(borde),
                    width=max(1, int(round(g * k))) if borde is not None else 0)
        return s

    def arco(s, cx, cy, rx, ry, a0, a1, c, g):
        k = s.ss
        s.d.arc(((cx - rx) * k, (cy - ry) * k, (cx + rx) * k, (cy + ry) * k), a0, a1, fill=s._c(c), width=max(1, int(round(g * k))))
        return s

    def quesito(s, cx, cy, r, a0, a1, c):
        k = s.ss
        s.d.pieslice(((cx - r) * k, (cy - r) * k, (cx + r) * k, (cy + r) * k), a0, a1, fill=s._c(c))
        return s

    def linea(s, pts, c, g=1.0, redondo=True):
        k = s.ss
        p = [(x * k, y * k) for x, y in pts]
        an = max(1, int(round(g * k)))
        s.d.line(p, fill=s._c(c), width=an, joint='curve')
        if redondo and an > 2:
            r = an / 2
            for x, y in (p[0], p[-1]):
                s.d.ellipse((x - r, y - r, x + r, y + r), fill=s._c(c))
        return s

    def txt(s, x, y, t, fu, tam, c, anc='mm', ancho=None, giro=0, entre=0.0, borde=None, gb=0, estira=1.0):
        """Texto; anc = ancla de PIL (l/m/r + t/m/b/s); ancho = tope en px (encoge el cuerpo); entre = espacio entre letras."""
        k = s.ss
        fo = fuente(fu, tam * k)

        def largo(fo):
            return (fo.getlength(t) + entre * k * (len(t) - 1)) * estira
        while ancho and largo(fo) > ancho * k and fo.size > 6:
            fo = fuente(fu, min(fo.size - 1, int(fo.size * ancho * k / largo(fo))))
        if not entre and not giro and estira == 1.0:
            s.d.text((x * k, y * k), t, font=fo, fill=s._c(c), anchor=anc, stroke_width=int(round(gb * k)), stroke_fill=s._c(borde))
            return s
        # con giro, espaciado o estirado: se pinta en una máscara aparte
        m = int(fo.size * 0.8) + int(gb * k)
        W, H = int(largo(fo) / estira) + 2 * m, int(fo.size * 1.4) + 2 * m
        capas = []
        for col, grosor in (((borde, gb), (c, 0)) if gb else ((c, 0),)):
            M = Image.new('L', (W, H), 0)
            dd = ImageDraw.Draw(M)
            cx = m
            for ch in (t if entre else [t]):
                dd.text((cx, H / 2), ch, font=fo, fill=255, anchor='l' + ('m' if anc[1] in 'tmb' else 's'), stroke_width=int(round(grosor * k)))
                cx += fo.getlength(ch) + entre * k
            if estira != 1.0:
                M = M.resize((int(W * estira), H), Image.LANCZOS)
            capas.append((col, M))
        L = largo(fo)
        dx = {'l': m * estira, 'm': m * estira + L / 2, 'r': m * estira + L}[anc[0]]
        dy = H / 2 + {'t': -0.36, 'm': 0, 'b': 0.36, 's': 0}[anc[1]] * fo.size
        for col, M in capas:
            if giro:
                g = math.radians(giro)
                M2 = M.rotate(giro, Image.BICUBIC, expand=True)
                ox, oy = dx - M.width / 2, dy - H / 2
                px = M2.width / 2 + ox * math.cos(g) + oy * math.sin(g)
                py = M2.height / 2 - ox * math.sin(g) + oy * math.cos(g)
                M = M2
            else:
                px, py = dx, dy
            co = rgb(col) if s.modo == 'RGB' else col
            if s.modo == 'RGB' and len(co) == 4:
                M = M.point(lambda v, a=co[3]: v * a // 255)
                co = co[:3]
            s.im.paste(co, (int(round(x * k - px)), int(round(y * k - py))), M)
        s.d = ImageDraw.Draw(s.im, 'RGBA' if s.modo == 'RGB' else None)
        return s

    def pega(s, otro, x, y, m=None):
        """Pega otro dibujo (Dib o Image) con su esquina en (x, y)."""
        im = otro.im if isinstance(otro, Dib) else otro
        s.im.paste(im, (int(round(x * s.ss)), int(round(y * s.ss))), m)
        s.d = ImageDraw.Draw(s.im, 'RGBA' if s.modo == 'RGB' else None)
        return s

    def a(s):
        return arr(s.im)


def mascara(w, h, fn, ss=SS):
    """Máscara 0-1 dibujada por fn(d) en blanco sobre negro."""
    d = Dib(w, h, 0, 'L', ss)
    fn(d)
    return d.a()


def degradado(h, w, c0, c1, vertical=True, exp=1.0):
    t = (np.linspace(0, 1, h if vertical else w, dtype=F32) ** exp)
    t = t[:, None, None] if vertical else t[None, :, None]
    return np.broadcast_to(f(c0) * (1 - t) + f(c1) * t, (h, w, 3)).astype(F32).copy()


# ================================================================================================ uso y suciedad
def grano(a, rng, k=0.02, esc=1.0):
    h, w = a.shape[:2]
    return a + (ruido(h, w, esc, rng, 1) * k)[..., None]


def solera(a, rng, tono='#e8d3a4', k=0.35, manchas=0.5, borde=0.5, esc=90):
    """Papel que ha amarilleado: más por los bordes y a rodales."""
    h, w = a.shape[:2]
    x, y = malla(h, w)
    e = np.minimum(np.minimum(x, w - x), np.minimum(y, h - y)) / min(w, h)
    m = k * (1 + manchas * 0.5 * ruido(h, w, esc, rng, 4)) + borde * k * np.exp(-e * 14)
    return a * (1 - np.clip(m, 0, 1)[..., None] * (1 - f(tono)))


def dobleces(a, rng, xs=(), ys=(), k=0.07, blanco='#efe8d8', rotura=0.8, ancho=10):
    """Marcas de haber estado plegado: sombra a un lado, luz al otro y la tinta saltada en la raya."""
    h, w = a.shape[:2]
    x, y = malla(h, w)
    for eje, lista in ((0, xs), (1, ys)):
        for q in lista:
            n = ruido(h, w, 120, rng, 2)
            d = (x - q * w if eje == 0 else y - q * h) + n * 1.2
            s = np.sign(d) * np.exp(-np.abs(d) / ancho)
            a = a * (1 + s * k)[..., None]
            raya = np.exp(-(d / 1.5) ** 2) * suave(ruido(h, w, 90, rng, 5, 0.75), -0.3, 1.6) * rotura
            a = mezcla(a, f(blanco), raya * 0.75)
    return a


def rozaduras(a, rng, color, k=0.5, esc=5, umbral=1.7, borde=0.0):
    """Tinta o pintura saltada: motas y bordes gastados que dejan ver «color»."""
    h, w = a.shape[:2]
    n = ruido(h, w, esc, rng, 3) + 0.6 * ruido(h, w, esc * 12, rng, 2)
    if borde:
        x, y = malla(h, w)
        e = np.minimum(np.minimum(x, w - x), np.minimum(y, h - y))
        n = n + 3.2 * np.exp(-e / borde)
    return mezcla(a, f(color), suave(n, umbral, umbral + 0.7) * k)


def mugre(a, rng, color='#5a4a34', k=0.25, esc=60, abajo=0.0, umbral=0.3):
    """Suciedad de uso: velo muy flojo, algo más en rodales y sobre todo por los bordes y rincones."""
    h, w = a.shape[:2]
    n = ruido(h, w, esc, rng, 6, 0.62)
    x, y = malla(h, w)
    e = np.minimum(np.minimum(x, w - x), np.minimum(y, h - y))
    m = (suave(n, umbral, umbral + 3.2) * 0.45 + np.exp(-e / (0.05 * min(h, w))) * np.clip(0.75 + 0.35 * n, 0, 1.6)) * k
    if abajo:
        m = m + abajo * (np.linspace(0, 1, h, dtype=F32)[:, None] ** 4) * (0.7 + 0.3 * ruido(h, w, esc / 2, rng, 3))
    return a * (1 - np.clip(m, 0, 1)[..., None] * (1 - f(color)))


def churretes(a, rng, n=10, color='#6b5236', k=0.35, x0=0.0, x1=1.0, y0=0.0, largo=0.4, ancho=3):
    """Regueros verticales que se van perdiendo."""
    h, w = a.shape[:2]
    m = np.zeros((h, w), F32)
    x, y = malla(h, w)
    for _ in range(n):
        cx, cy, L = (x0 + (x1 - x0) * rng.random()) * w, (y0 + 0.1 * rng.random()) * h, largo * h * rng.uniform(0.3, 1)
        an = ancho * rng.uniform(0.4, 1.3)
        i0, i1 = max(0, int(cx - 4 * an)), min(w, int(cx + 4 * an) + 1)
        t = (y[:, i0:i1] - cy) / L
        m[:, i0:i1] += np.exp(-((x[:, i0:i1] - cx - np.sin(y[:, i0:i1] * 0.02 + cx) * 2) / an) ** 2) * np.where(t < 0, 0, np.exp(-t * 2.2)) * rng.uniform(0.3, 1)
    return a * (1 - np.clip(m * k, 0, 1)[..., None] * (1 - f(color)))


def rasguños(a, rng, n=30, color='#d8d2c4', k=0.4, largo=60, g=1.0, ang=None):
    h, w = a.shape[:2]
    M = Image.new('L', (w, h), 0)
    d = ImageDraw.Draw(M)
    for _ in range(n):
        x, y = rng.random() * w, rng.random() * h
        t = (rng.random() * math.pi if ang is None else ang + rng.normal(0, 0.25))
        L = largo * rng.uniform(0.2, 1.4)
        d.line([(x, y), (x + math.cos(t) * L / 2 + rng.normal(0, 2), y + math.sin(t) * L / 2), (x + math.cos(t) * L, y + math.sin(t) * L)],
               fill=int(255 * rng.uniform(0.2, 1)), width=max(1, int(round(g * rng.uniform(0.6, 1.8)))))
    return mezcla(a, f(color), arr(M) * k)


def celo(d, x, y, w=22, h=8, giro=0, c=(222, 204, 150, 120)):
    """Trozo de celo amarillento sujetando un papel."""
    g = math.radians(giro)
    p = [(x + a * math.cos(g) - b * math.sin(g), y + a * math.sin(g) + b * math.cos(g))
         for a, b in ((-w / 2, -h / 2), (w / 2, -h / 2), (w / 2, h / 2), (-w / 2, h / 2))]
    d.poli(p, c)


def chincheta(d, x, y, c, r=2.6):
    d.elipse(x + r * 0.5, y + r * 0.7, r, r * 0.9, (30, 20, 10, 90))
    d.elipse(x, y, r, r, c)
    d.elipse(x, y, r * 0.55, r * 0.55, tuple(min(255, int(v * 1.25 + 18)) for v in rgb(c)))
    d.elipse(x - r * 0.3, y - r * 0.35, r * 0.22, r * 0.22, (255, 255, 255, 200))


def sombra(d_arr, mask, dx, dy, r, k=0.45):
    """Oscurece la imagen con la sombra desplazada de una máscara (misma resolución)."""
    m = desenfoca(np.roll(np.roll(mask, int(dy), 0), int(dx), 1), r)
    return d_arr * (1 - m * k)[..., None]


# ================================================================================================ letra a mano
# Trazos en una caja de 10 de alto (mayúsculas); «l» quebrada, «c» curva; x a la derecha, y hacia arriba.
_O = 'c3.4,10 .8,8.6 0,5 .9,1.2 3.4,0 6,1.3 6.8,5 6,8.7 3.4,10'
_a = 'c4.4,5 2.6,6 .5,4.8 0,2.4 1.2,.1 3.2,.6 4.5,3'
TRAZOS = {
    'A': (7, 'l0,0 3.5,10 7,0', 'l1.2,3.6 5.8,3.6'), 'B': (6, 'l0,0 0,10', 'c0,10 4.5,9.8 5.2,7.8 4,5.6 0,5.3', 'c0,5.3 5,5 6.2,2.7 4.8,.3 0,0'),
    'C': (6.4, 'c6.3,8.4 4.5,10 1.6,9 .1,5 1.6,1 4.5,0 6.4,1.6'), 'D': (6.6, 'l0,0 0,10', 'c0,10 4,9.6 6.6,7 6.6,3.4 4,.5 0,0'),
    'E': (5.5, 'l5.4,10 0,10 0,0 5.6,0', 'l0,5.2 4.4,5.2'), 'F': (5.2, 'l5.4,10 0,10 0,0', 'l0,5.2 4.4,5.2'),
    'G': (6.6, 'c6.4,8.5 4.6,10 1.6,9 .1,5 1.6,1 4.4,0 6.4,1.6 6.4,4.4', 'l6.6,4.4 3.8,4.4'), 'H': (6, 'l0,0 0,10', 'l6,0 6,10', 'l0,5 6,5'),
    'I': (.4, 'l0,0 0,10'), 'J': (3.8, 'c3.6,10 3.7,5 3.6,2 2,0 0,1.4'), 'K': (6, 'l0,0 0,10', 'l5.6,10 0,4.6', 'l1.6,6 6,0'),
    'L': (5, 'l0,10 0,0 5,0'), 'M': (8, 'l0,0 .6,10 4,3 7.4,10 8,0'), 'N': (6.2, 'l0,0 0,10 6.2,0 6.2,10'),
    'O': (6.8, _O), 'P': (6, 'l0,0 0,10', 'c0,10 5,9.8 6,7.4 4.6,5 0,4.6'), 'Q': (7, _O, 'l4,2.4 7,-.6'),
    'R': (6.2, 'l0,0 0,10', 'c0,10 5,9.8 6,7.4 4.6,5 0,4.6', 'l2.6,4.6 6.2,0'), 'S': (5.6, 'c5.6,8.6 3.6,10 .8,9 .8,6.6 3.2,5.2 5.6,3.6 5.2,.9 2.6,0 0,1.4'),
    'T': (7, 'l0,10 7,10', 'l3.5,10 3.5,0'), 'U': (6.2, 'c0,10 0,3.4 1.2,.5 3.2,0 5.2,.6 6.2,3.4 6.2,10'), 'V': (6.6, 'l0,10 3.3,0 6.6,10'),
    'W': (8.8, 'l0,10 2.2,0 4.4,7.6 6.6,0 8.8,10'), 'X': (6.2, 'l0,10 6.2,0', 'l6.2,10 0,0'), 'Y': (6.4, 'l0,10 3.2,5 6.4,10', 'l3.2,5 3.2,0'),
    'Z': (6.2, 'l0,10 6,10 0,0 6.2,0'),
    '0': (5.6, 'c2.8,10 .7,8.6 0,5 .7,1.2 2.8,0 5,1.3 5.6,5 5,8.7 2.8,10'), '1': (2.8, 'l0,7.6 2.4,10 2.4,0'),
    '2': (5.6, 'c0,7.8 1.2,9.7 3.4,10 5.2,8.6 4.9,6.2 2.6,3 0,0', 'l0,0 5.6,0'), '3': (5.6, 'c.2,9 2.4,10 4.8,9 4.7,6.6 2,5.4', 'c2,5.4 5,4.9 5.6,2.4 3.6,.1 0,1'),
    '4': (5.8, 'l4,10 0,3.2 5.8,3.2', 'l4,6 4,0'), '5': (5.4, 'l5,10 .8,10 .5,5.8', 'c.5,5.8 3,6.4 5.4,4.6 5.2,1.6 2.8,0 0,1'),
    '6': (5.4, 'c4.8,9.8 2,7.6 .3,4 .8,1 3,0 5.2,1.2 5.3,4 3.2,5.6 .5,4'), '7': (5.6, 'l0,10 5.6,10 2,0', 'l1.4,5.4 4.6,5.4'),
    '8': (5.4, 'c2.8,5.4 .6,7.2 1,9.4 2.8,10 4.8,9.3 5,7.2 2.8,5.4 .2,3.6 .2,1.2 2.8,0 5.4,1.2 5.4,3.6 2.8,5.4'),
    '9': (5.2, 'c5,6.4 3.4,4.4 1,4.9 .3,7.4 1.6,9.8 4,9.8 5.2,7.8 5,4 4,0'),
    'a': (5, _a, 'c4.6,5.8 4.4,2 4.7,.2 5.5,.4'), 'b': (4.6, 'l0,10 0,0', 'c0,3.6 1.8,5.9 4,5.3 4.6,2.8 3.2,.2 1.2,0 0,1.6'),
    'c': (4.2, 'c4.2,4.8 2.6,5.9 .6,4.8 0,2.6 1.2,.2 3,0 4.4,1.2'), 'd': (4.6, _a, 'l4.5,10 4.5,0'),
    'e': (4.4, 'c.2,3 4.3,3.3 4,5.2 2.4,5.9 .6,4.8 0,2.6 1.2,.3 3,0 4.6,1.2'), 'f': (3.2, 'c3.6,9.4 2.4,10 1.5,8.8 1.4,0', 'l0,5.6 3.2,5.6'),
    'g': (4.6, 'c4.4,5 2.4,5.9 .4,4.6 .2,2.4 1.6,.6 3.4,1.2 4.5,3.2', 'c4.6,5.8 4.6,0 4,-2.6 2,-3.3 .2,-2.2'),
    'h': (4.4, 'l0,10 0,0', 'c0,3.4 2,5.8 4,5.2 4.3,3.4 4.3,0'), 'i': (.4, 'l0,5.8 0,0', 'l0,8.2 0,8.5'), 'j': (1.4, 'c1.4,5.8 1.5,-1 1,-2.9 -.6,-2.8', 'l1.4,8.2 1.4,8.5'),
    'k': (4.2, 'l0,10 0,0', 'l3.8,5.8 0,2.4', 'l1.4,3.4 4.2,0'), 'l': (1.4, 'c0,10 0,1.2 .6,.1 1.6,.3'),
    'm': (6.8, 'l0,5.8 0,0', 'c0,3.4 1.6,5.8 3.2,5.2 3.4,3.4 3.4,0', 'c3.4,3.4 5,5.8 6.6,5.2 6.8,3.4 6.8,0'), 'n': (4.2, 'l0,5.8 0,0', 'c0,3.4 2,5.8 3.9,5.2 4.2,3.4 4.2,0'),
    'o': (4.7, 'c2.3,5.9 .5,4.8 0,2.8 .8,.6 2.4,0 4,.8 4.7,3 4,5 2.3,5.9'), 'p': (4.6, 'l0,5.8 0,-3.4', 'c0,3.6 1.8,5.9 4,5.3 4.6,2.8 3.2,.2 1.2,0 0,1.6'),
    'q': (4.6, _a, 'l4.5,5.8 4.5,-3.4'), 'r': (3, 'l0,5.8 0,0', 'c0,3.2 1.2,5.4 3,5.7'), 's': (3.7, 'c3.6,4.9 2,5.9 .3,4.8 1,3.4 3,2.6 3.6,1.2 2,0 0,.9'),
    't': (3.5, 'c1.4,8.4 1.4,1.4 2.2,.1 3.6,.6', 'l0,5.7 3.3,5.7'), 'u': (4.4, 'c0,5.8 0,1.8 1.2,.1 3,.5 4.2,2.6', 'l4.3,5.8 4.4,0'), 'v': (4.2, 'l0,5.8 2.1,0 4.2,5.8'),
    'w': (6.4, 'l0,5.8 1.6,0 3.2,4.6 4.8,0 6.4,5.8'), 'x': (4.2, 'l0,5.8 4.2,0', 'l4.2,5.8 0,0'), 'y': (4.4, 'l0,5.8 2.2,.4', 'l4.4,5.8 2,-.6 .4,-3.2'),
    'z': (4.2, 'l0,5.8 4,5.8 0,0 4.2,0'), '€': (6, 'c6,8.6 4.2,9.8 2,8.6 1.2,5 2,1.4 4.2,.2 6,1.4', 'l0,6.1 4.6,6.1', 'l0,4.2 4.4,4.2'),
    ',': (.8, 'l.6,.8 0,-1.8'), '.': (.4, 'l0,0 0,.4'), ':': (.4, 'l0,.6 0,1', 'l0,4.8 0,5.2'), '-': (2.8, 'l0,3.6 2.8,3.6'), '/': (3.6, 'l0,-1 3.6,10.6'),
    '!': (.4, 'l0,10 0,3', 'l0,0 0,.4'), '¡': (.4, 'l0,6 0,-3', 'l0,8.6 0,9'), "'": (.4, 'l0,10 0,8'), '+': (4, 'l0,4 4,4', 'l2,6 2,2'), 'º': (2, 'c1,10 0,8.9 1,7.8 2,8.9 1,10'),
    '?': (4.4, 'c0,8.4 2,10 4.4,8.6 4,6 2,4.4 2,3', 'l2,0 2,.4'), '¿': (4.4, 'c4.4,-1 2.4,-3 0,-1.4 .4,1 2.4,2.6 2.4,4', 'l2.4,6.6 2.4,7'), '(': (2, 'c2,10.6 .3,7 .3,3 2,-1'), ')': (2, 'c0,10.6 1.7,7 1.7,3 0,-1'),
    '·': (.4, 'l0,3.6 0,4'), '*': (3, 'l0,8 3,5', 'l3,8 0,5', 'l1.5,8.6 1.5,4.4'), '=': (3, 'l0,5 3,5', 'l0,3 3,3'), '&': (5.6, 'c5.6,0 1,7 1.4,9.4 3,10 4,8.4 .6,4.4 0,2 1.6,0 3.6,.6 5.4,3.6'),
}
_BASE = {'á': 'a', 'é': 'e', 'í': 'i', 'ó': 'o', 'ú': 'u', 'Á': 'A', 'É': 'E', 'Í': 'I', 'Ó': 'O', 'Ú': 'U', 'ñ': 'n', 'Ñ': 'N', 'ü': 'u'}
_trz = {}


def _curva(p, n=9):
    """Catmull-Rom por los puntos."""
    out = []
    q = [p[0]] + p + [p[-1]]
    if p[0] == p[-1] and len(p) > 3:
        q = [p[-2]] + p + [p[1]]
    for i in range(1, len(q) - 2):
        p0, p1, p2, p3 = q[i - 1], q[i], q[i + 1], q[i + 2]
        for k in range(n):
            t = k / n
            out.append(tuple(0.5 * (2 * p1[c] + (p2[c] - p0[c]) * t + (2 * p0[c] - 5 * p1[c] + 4 * p2[c] - p3[c]) * t * t
                                    + (3 * p1[c] - p0[c] - 3 * p2[c] + p3[c]) * t ** 3) for c in (0, 1)))
    return out + [p[-1]]


def _glifo(ch):
    if ch not in _trz:
        w, *tr = TRAZOS[_BASE.get(ch, ch)]
        ls = []
        for t in tr:
            p = [tuple(float(v) for v in q.split(',')) for q in t[1:].split()]
            ls.append((t[0], p))
        top = 10 if _BASE.get(ch, ch).isupper() else 5.8
        if ch in 'áéíóúÁÉÍÓÚ':
            if ch == 'í':
                ls = ls[:1]
            ls.append(('l', [(w / 2 - 0.2, top + 1.3), (w / 2 + 1.3, top + 3.1)]))
        elif ch in 'ñÑ':
            ls.append(('c', [(w / 2 - 1.8, top + 1.4), (w / 2 - .8, top + 2.3), (w / 2 + .6, top + 1.5), (w / 2 + 1.8, top + 2.5)]))
        elif ch == 'ü':
            ls += [('l', [(1.2, 8), (1.2, 8.3)]), ('l', [(3.2, 8), (3.2, 8.3)])]
        _trz[ch] = (w, ls)
    return _trz[ch]


def ancho_mano(t, tam, entre=1.9, estrecho=1.0):
    return sum((3.6 if c == ' ' else _glifo(c)[0] * estrecho + entre) for c in t) * tam / 10 - (entre * tam / 10 if t else 0)


def mano(d, x, y, t, tam, rng, g=1.2, c=255, anc='l', temblor=0.22, inclina=0.08, entre=1.9, estrecho=1.0, sube=0.0, ancho=None):
    """Escribe a mano sobre el Dib d: (x, y) es la línea de base; tam = alto de la mayúscula en px; g = grosor."""
    L = ancho_mano(t, tam, entre, estrecho)
    if ancho and L > ancho:
        estrecho, entre = estrecho * ancho / L, entre * ancho / L
        L = ancho
    x0 = x - {'l': 0, 'm': L / 2, 'r': L}[anc]
    e = tam / 10
    cx = x0
    fase = rng.random() * 6
    for ch in t:
        if ch == ' ':
            cx += 3.6 * e * estrecho
            continue
        w, tr = _glifo(ch)
        dy = math.sin((cx - x0) * 0.05 + fase) * 0.25 * e * (temblor / 0.22) + rng.normal(0, 0.12) * e
        esc = 1 + rng.normal(0, 0.03)
        inc = inclina + rng.normal(0, 0.025)
        for tipo, p in tr:
            p = [(a + rng.normal(0, temblor), b + rng.normal(0, temblor)) for a, b in p]
            if tipo == 'c':
                if tr and p and abs(p[0][0] - p[-1][0]) < 1 and abs(p[0][1] - p[-1][1]) < 1 and len(p) > 6:
                    p[-1] = (p[0][0] + 0.25, p[0][1] + 0.2)
                q = _curva(p)
            else:
                q = []
                for (a0, b0), (a1, b1) in zip(p[:-1], p[1:]):
                    q += [(a0 + (a1 - a0) * k / 6 + rng.normal(0, temblor * 0.18), b0 + (b1 - b0) * k / 6) for k in range(6)]
                q.append(p[-1])
            pts = [(cx + (a * estrecho + b * inc) * e * esc, y - b * e * esc + dy - (cx - x0) * sube) for a, b in q]
            gr = g * (1 + rng.normal(0, 0.07))
            d.linea(pts, c, gr)
        cx += (w * estrecho + entre + rng.normal(0, 0.12)) * e
    return cx


def tiza(a, m, color, rng, k=0.95, polvo=0.10):
    """Pasa una máscara a trazo de tiza: el grano de la pizarra se come parte del trazo y queda polvillo alrededor."""
    h, w = m.shape
    n = ruido(h, w, 3.2, rng, 2, 0.7) + 0.5 * ruido(h, w, 26, rng, 2)
    t = m * suave(n, -1.5, 0.5) * k
    a = mezcla(a, f(color), desenfoca(m, 9) * polvo * 1.6)
    return mezcla(a, f(color), np.clip(t, 0, 1))


def rotulador(a, m, color, rng, k=0.93):
    """Tinta de rotulador: casi opaca, con solapes más oscuros y borde algo corrido."""
    h, w = m.shape
    n = 1 + 0.06 * ruido(h, w, 14, rng, 3)
    return a * (1 - (np.clip(desenfoca(m, 1.2) * k * n, 0, 1))[..., None] * (1 - f(color)))


# ================================================================================================ volúmenes con luz (para cuadros y fotos)
# Cada pieza es (distancia(x, y, z), color); color = (r, g, b) 0-1 lineal aproximado o función (x, y, z, nx, ny, nz) → (n, 3).
def _s(c):
    return f(c) ** 2.2


def elipsoide(c, r):
    c, r = [float(v) for v in c], [float(v) for v in r]

    def d(x, y, z):
        a, b, e = (x - c[0]) / r[0], (y - c[1]) / r[1], (z - c[2]) / r[2]
        k0 = np.sqrt(a * a + b * b + e * e)
        k1 = np.sqrt((a / r[0]) ** 2 + (b / r[1]) ** 2 + (e / r[2]) ** 2) + 1e-6
        return k0 * (k0 - 1) / k1
    return d


def capsula(a, b, r0, r1=None):
    r1 = r0 if r1 is None else r1
    ux, uy, uz = b[0] - a[0], b[1] - a[1], b[2] - a[2]
    L2 = ux * ux + uy * uy + uz * uz + 1e-9

    def d(x, y, z):
        px, py, pz = x - a[0], y - a[1], z - a[2]
        t = np.clip((px * ux + py * uy + pz * uz) / L2, 0, 1)
        return np.sqrt((px - ux * t) ** 2 + (py - uy * t) ** 2 + (pz - uz * t) ** 2) - (r0 + (r1 - r0) * t)
    return d


def bloque(c, h, giro=0.0, red=0.0):
    co, si = math.cos(giro), math.sin(giro)

    def d(x, y, z):
        px, pz = x - c[0], z - c[2]
        qx, qz = np.abs(px * co - pz * si) - h[0] + red, np.abs(px * si + pz * co) - h[2] + red
        qy = np.abs(y - c[1]) - h[1] + red
        return np.sqrt(np.maximum(qx, 0) ** 2 + np.maximum(qy, 0) ** 2 + np.maximum(qz, 0) ** 2) + np.minimum(np.maximum(qx, np.maximum(qy, qz)), 0) - red
    return d


def tejado(c, h, giro=0.0, alto=0.5, aguas=2):
    """Cubierta sobre la caja (c, h): c en el centro de su base; a dos aguas (cumbrera en x) o a cuatro."""
    co, si = math.cos(giro), math.sin(giro)
    n = math.hypot(alto, h[1])
    m = math.hypot(alto, h[0])

    def d(x, y, z):
        px, pz, py = x - c[0], z - c[2], y - c[1]
        qx, qz = np.abs(px * co - pz * si), np.abs(px * si + pz * co)
        e = ((py - alto) * h[1] + qz * alto) / n
        e2 = ((py - alto) * h[0] + qx * alto) / m if aguas == 4 else qx - h[0]
        return np.maximum(np.maximum(e, e2), -py)
    return d


def torno(c, perfil, paso=0.7):
    """Pieza de revolución: perfil = [(y, radio)…] de abajo arriba."""
    ys, rs = np.array([p[0] for p in perfil], F32), np.array([p[1] for p in perfil], F32)

    def d(x, y, z):
        r = np.hypot(x - c[0], z - c[2])
        py = y - c[1]
        e = (r - np.interp(py, ys, rs)) * paso
        return np.maximum(e, np.maximum(py - ys[-1], ys[0] - py))
    return d


def suelo(y0=0.0):
    return lambda x, y, z: y - y0


class Obj:
    """Conjunto de piezas fundidas con radio k. cerca = (centro, radio) para no evaluarlo de lejos."""

    def __init__(s, partes, k=0.0, cerca=None, brillo=0.0, duro=30, pos=None, giro=0.0, esc=1.0):
        s.p, s.k, s.cerca, s.brillo, s.duro, s.pos, s.giro, s.esc = partes, k, cerca, brillo, duro, pos, giro, esc
        s.co, s.si = math.cos(giro), math.sin(giro)

    def loc(s, x, y, z):
        if s.pos is None:
            return x, y, z
        px, py, pz = (x - s.pos[0]) / s.esc, (y - s.pos[1]) / s.esc, (z - s.pos[2]) / s.esc
        return px * s.co - pz * s.si, py, px * s.si + pz * s.co

    def _d(s, x, y, z):
        x, y, z = s.loc(x, y, z)
        r = None
        for q, _ in s.p:
            v = q(x, y, z)
            if r is None:
                r = v
            elif s.k:
                h = np.clip(0.5 + 0.5 * (r - v) / s.k, 0, 1)
                r = r + (v - r) * h - s.k * h * (1 - h)
            else:
                r = np.minimum(r, v)
        return r * s.esc

    def d(s, x, y, z):
        if s.cerca is None:
            return s._d(x, y, z)
        c, R = s.cerca
        b = np.sqrt((x - c[0]) ** 2 + (y - c[1]) ** 2 + (z - c[2]) ** 2) - R
        out = np.maximum(b, 0.12 * R) + 0.02
        i = np.nonzero(b < 0.12 * R)[0]
        if len(i):
            out[i] = s._d(x[i], y[i], z[i])
        return out

    def color(s, x, y, z, n):
        x, y, z = s.loc(x, y, z)
        nx, nz = n[0] * s.co - n[2] * s.si, n[0] * s.si + n[2] * s.co
        D = np.stack([q(x, y, z) for q, _ in s.p])
        w = np.exp(-(D - D.min(0)) / max(s.k * 0.05, 1e-4))
        w /= w.sum(0)
        out = np.zeros((len(x), 3), F32)
        for i, (_, c) in enumerate(s.p):
            if w[i].max() > 0.01:
                v = c(x, y, z, nx, n[1], nz) if callable(c) else np.asarray(c, F32)
                out += w[i][:, None] * v
        return out


def fotografia(objs, w, h, ojo, mira, fov, sol=(-0.5, 0.7, 0.6), luz=(3.0, 2.8, 2.4), cielo=(0.55, 0.65, 0.85), rebote=(0.25, 0.2, 0.15),
               fondo=None, tmax=60.0, niebla=0.0, cniebla=(0.7, 0.75, 0.85), blando=10.0, ss=1, con_sombra=True, oa=0.12):
    """Marcha de rayos en numpy. Devuelve (lineal (h, w, 3), profundidad (h, w), índice de objeto (h, w), -1 el fondo)."""
    W, H = w * ss, h * ss
    ojo, mira = np.array(ojo, F32), np.array(mira, F32)
    fz = mira - ojo
    fz /= np.linalg.norm(fz)
    fx = np.cross(fz, [0, 1, 0])
    fx /= np.linalg.norm(fx)
    fy = np.cross(fx, fz)
    t = math.tan(math.radians(fov) / 2)
    px, py = np.meshgrid((np.arange(W, dtype=F32) + 0.5) / W * 2 - 1, 1 - (np.arange(H, dtype=F32) + 0.5) / H * 2)
    px, py = px.ravel() * t * W / H, py.ravel() * t
    rd = (fz[:, None] + fx[:, None] * px + fy[:, None] * py).astype(F32)
    rd /= np.linalg.norm(rd, axis=0)

    def mapa(x, y, z):
        r = objs[0].d(x, y, z)
        for o in objs[1:]:
            r = np.minimum(r, o.d(x, y, z))
        return r

    N = W * H
    dist = np.zeros(N, F32)
    vivo = np.arange(N)
    dado = np.zeros(N, bool)
    for _ in range(110):
        T = dist[vivo]
        v = mapa(ojo[0] + rd[0, vivo] * T, ojo[1] + rd[1, vivo] * T, ojo[2] + rd[2, vivo] * T)
        toca = v < 0.0009 * np.maximum(T, 0.5)
        dado[vivo[toca]] = True
        dist[vivo] = T + np.where(toca, 0, v * 0.92)
        vivo = vivo[~toca & (T < tmax)]
        if not len(vivo):
            break
    dado[vivo[dist[vivo] < tmax * 0.98]] = True
    i = np.nonzero(dado & (dist < tmax))[0]
    P = [ojo[c] + rd[c, i] * dist[i] for c in range(3)]
    e = 0.0012 * np.maximum(dist[i], 0.5)
    n = np.zeros((3, len(i)), F32)
    for k in ((1, -1, -1), (-1, -1, 1), (-1, 1, -1), (1, 1, 1)):
        v = mapa(P[0] + k[0] * e, P[1] + k[1] * e, P[2] + k[2] * e)
        for c in range(3):
            n[c] += k[c] * v
    n /= np.linalg.norm(n, axis=0) + 1e-9
    D = np.stack([o.d(*P) for o in objs])
    ido = D.argmin(0)
    col = np.zeros((len(i), 3), F32)
    bri, dur = np.zeros(len(i), F32), np.ones(len(i), F32)
    for j, o in enumerate(objs):
        s = np.nonzero(ido == j)[0]
        if len(s):
            col[s] = o.color(P[0][s], P[1][s], P[2][s], n[:, s])
            bri[s], dur[s] = o.brillo, o.duro
    L = np.array(sol, F32)
    L /= np.linalg.norm(L)
    nl = np.clip(n[0] * L[0] + n[1] * L[1] + n[2] * L[2], 0, 1)
    so = np.ones(len(i), F32)
    if con_sombra:
        s = np.nonzero(nl > 0.01)[0]
        T = np.full(len(s), 0.02, F32) + e[s] * 6
        O = [P[c][s] + n[c][s] * e[s] * 4 for c in range(3)]
        r = np.ones(len(s), F32)
        act = np.arange(len(s))
        for _ in range(34):
            v = mapa(O[0][act] + L[0] * T[act], O[1][act] + L[1] * T[act], O[2][act] + L[2] * T[act])
            r[act] = np.minimum(r[act], np.clip(blando * v / T[act], 0, 1))
            T[act] += np.clip(v, 0.012, 1.5)
            act = act[(r[act] > 0.01) & (T[act] < tmax * 0.5)]
            if not len(act):
                break
        so[s] = r * r * (3 - 2 * r)
    ao = np.zeros(len(i), F32)
    for k in range(1, 5):
        q = oa * k / 4 * 2.2
        ao += np.clip(q - mapa(P[0] + n[0] * q, P[1] + n[1] * q, P[2] + n[2] * q), 0, None) / q * (0.62 ** k)
    ao = np.clip(1 - 1.15 * ao, 0.05, 1)
    vis = -rd[:, i]
    hv = vis + L[:, None]
    hv /= np.linalg.norm(hv, axis=0) + 1e-9
    esp = np.clip((n * hv).sum(0), 0, 1) ** dur * bri * so
    fr = (1 - np.clip((n * vis).sum(0), 0, 1)) ** 4 * np.minimum(bri, 1) * 0.35
    c = col * ((nl * so)[:, None] * np.array(luz, F32) + ((0.45 + 0.55 * n[1]) * ao)[:, None] * np.array(cielo, F32)
               + (np.clip(0.5 - 0.5 * n[1], 0, 1) * ao)[:, None] * np.array(rebote, F32)) * 0.6
    c += (esp[:, None] * np.array(luz, F32) + fr[:, None] * np.array(cielo, F32) * ao[:, None])
    if niebla:
        k = 1 - np.exp(-dist[i] * niebla)
        c = c * (1 - k[:, None]) + np.array(cniebla, F32) * k[:, None]
    out = np.zeros((N, 3), F32)
    if fondo is not None:
        out[:] = (fondo(rd[0], rd[1], rd[2]) if callable(fondo) else np.asarray(fondo, F32))
    out[i] = c
    Z = np.full(N, tmax, F32)
    Z[i] = dist[i]
    I = np.full(N, -1, np.int32)
    I[i] = ido
    out = out.reshape(H, W, 3)
    if ss > 1:
        out = out.reshape(h, ss, w, ss, 3).mean((1, 3))
        Z, I = Z.reshape(H, W)[::ss, ::ss], I.reshape(H, W)[::ss, ::ss]
    else:
        Z, I = Z.reshape(H, W), I.reshape(H, W)
    return out, Z, I


def revela(c, exp=1.0):
    """Lineal → sRGB con hombro suave."""
    c = np.clip(c * exp, 0, None)
    c = c * (1 + c / 9) / (1 + c * 0.72)
    return np.clip(c, 0, 1) ** (1 / 2.2)


def cabeza(piel='#c8967a', pelo='#2a1c14', peinado='corto', barba=None, mira=0.0):
    """Piezas de una cabeza con la barbilla en y = 0 y la cara a +Z (alto 0,235 m)."""
    P, H = _s(piel), _s(pelo)
    osc, lab = _s('#241812'), P * np.array([0.82, 0.48, 0.46], F32)

    def cara(x, y, z, nx, ny, nz):
        out = np.broadcast_to(P, (len(x), 3)).copy()
        del_ = z > 0.03
        ojo = suave(-(((np.abs(x) - 0.031) / 0.0155) ** 2 + ((y - 0.122) / 0.0075) ** 2), -1.25, -0.75) * del_
        blanco = suave(-(((np.abs(x) - 0.031 + mira * np.sign(x)) / 0.0058) ** 2 + ((y - 0.122) / 0.0075) ** 2), -1.3, -0.7) * del_
        ceja = suave(-(((np.abs(x) - 0.033) / 0.021) ** 2 + ((y - 0.143 - 0.08 * (0.033 - np.abs(np.abs(x) - 0.033))) / 0.0048) ** 2), -1.4, -0.6) * del_
        boca = suave(-((x / 0.025) ** 2 + ((y - 0.052 - 0.06 * np.abs(x)) / 0.0088) ** 2), -1.4, -0.6) * del_
        raya = suave(-((x / 0.026) ** 2 + ((y - 0.053 - 0.06 * np.abs(x)) / 0.0022) ** 2), -1.4, -0.6) * del_
        mej = np.exp(-(((np.abs(x) - 0.042) / 0.02) ** 2 + ((y - 0.085) / 0.02) ** 2)) * del_
        out = mezcla(out, P * np.array([1.0, 0.72, 0.68], F32), mej * 0.45)
        out = mezcla(out, _s('#b9aa98'), ojo * 0.75)
        out = mezcla(out, osc, blanco)
        out = mezcla(out, H * 0.7 + P * 0.1, ceja * 0.85)
        out = mezcla(out, lab, boca * 0.8)
        out = mezcla(out, lab * 0.35, raya * 0.8)
        if barba:
            b = suave(-y + 0.075 + 0.9 * np.maximum(np.abs(x) - 0.03, 0), 0, 0.02) * (1 - boca)
            out = mezcla(out, _s(barba), b * 0.7)
        return out
    pz = [(elipsoide((0, 0.142, -0.012), (0.074, 0.092, 0.092)), cara), (elipsoide((0, 0.075, 0.018), (0.056, 0.068, 0.068)), cara),
          (elipsoide((0, 0.022, 0.050), (0.026, 0.020, 0.024)), cara),
          (capsula((0, 0.130, 0.078), (0, 0.088, 0.099), 0.009, 0.0135), cara), (elipsoide((0, 0.148, 0.068), (0.05, 0.010, 0.014)), cara),
          (elipsoide((0.045, 0.088, 0.045), (0.022, 0.018, 0.022)), cara), (elipsoide((-0.045, 0.088, 0.045), (0.022, 0.018, 0.022)), cara),
          (elipsoide((0, 0.053, 0.079), (0.022, 0.009, 0.010)), cara),
          (elipsoide((0.077, 0.108, -0.008), (0.010, 0.030, 0.018)), P), (elipsoide((-0.077, 0.108, -0.008), (0.010, 0.030, 0.018)), P)]
    if peinado == 'corto':
        pz += [(elipsoide((0, 0.178, -0.026), (0.081, 0.072, 0.092)), H), (elipsoide((0, 0.130, -0.052), (0.078, 0.075, 0.064)), H)]
    elif peinado == 'raya':
        pz += [(elipsoide((0.012, 0.182, -0.014), (0.080, 0.066, 0.096)), H), (elipsoide((0, 0.130, -0.052), (0.079, 0.075, 0.062)), H)]
    elif peinado == 'moño':
        pz += [(elipsoide((0, 0.176, -0.020), (0.084, 0.076, 0.092)), H), (elipsoide((0, 0.128, -0.050), (0.083, 0.080, 0.064)), H),
               (elipsoide((0, 0.180, -0.120), (0.045, 0.045, 0.040)), H)]
    elif peinado == 'melena':
        pz += [(elipsoide((0, 0.172, -0.022), (0.090, 0.084, 0.096)), H), (elipsoide((0, 0.080, -0.062), (0.098, 0.115, 0.058)), H),
               (elipsoide((0.080, 0.070, -0.024), (0.024, 0.090, 0.038)), H), (elipsoide((-0.080, 0.070, -0.024), (0.024, 0.090, 0.038)), H)]
    elif peinado == 'calvo':
        pz += [(elipsoide((0, 0.118, -0.056), (0.081, 0.058, 0.060)), H)]
    elif peinado == 'gorra':
        pz += [(elipsoide((0, 0.185, -0.016), (0.086, 0.060, 0.100)), H), (elipsoide((0, 0.168, 0.075), (0.060, 0.012, 0.052)), H),
               (elipsoide((0, 0.125, -0.052), (0.078, 0.060, 0.060)), _s('#2a2018'))]
    return pz


def _mueve(pz, dy=0.0, dx=0.0, dz=0.0, giro=0.0, esc=1.0, lado=0.0):
    """Lleva un grupo de piezas a otro sitio (gira sobre y; lado = ladea la cabeza)."""
    co, si, cl, sl = math.cos(giro), math.sin(giro), math.cos(lado), math.sin(lado)

    def loc(x, y, z):
        px, py, pz_ = (x - dx) / esc, (y - dy) / esc, (z - dz) / esc
        px, pz_ = px * co - pz_ * si, px * si + pz_ * co
        return px * cl + py * sl, -px * sl + py * cl, pz_
    out = []
    for q, c in pz:
        out.append(((lambda x, y, z, q=q: q(*loc(x, y, z)) * esc),
                    (lambda x, y, z, nx, ny, nz, c=c: c(*loc(x, y, z), nx, ny, nz)) if callable(c) else c))
    return out


def persona(pos=(0, 0, 0), giro=0.0, alto=1.70, torso='#33363c', piernas='#26282c', zapato='#141210', manga=None, piel='#c8967a', pelo='#2a1c14',
            peinado='corto', barba=None, pose='pie', falda=None, camisa=None, corbata=None, ancho=1.0, cab=0.0, lado=0.0, media=None, dibujo=None):
    """Figura de cuerpo entero. pose: pie, brazos (cruzados), jarras, cuclillas, sentado, manos (juntas delante)."""
    P, T, B = _s(piel), _s(torso), _s(piernas)
    M = _s(manga or torso)
    a = ancho

    def tela(x, y, z, nx, ny, nz):
        out = np.broadcast_to(T, (len(x), 3)).copy()
        if dibujo:
            out = dibujo(x, y, z, out)
        if camisa:
            v = (z > 0.02) & (np.abs(x) < 0.012 + (y - 1.16) * 0.22) & (y > 1.16)
            out[v] = _s(camisa)
            if corbata:
                v = (z > 0.02) & (np.abs(x) < 0.018) & (y > 1.14) & (y < 1.44)
                out[v] = _s(corbata)
        return out
    y0 = {'cuclillas': -0.52, 'sentado': -0.42}.get(pose, 0.0)
    pz = [(elipsoide((0, 1.27, 0), (0.175 * a, 0.21, 0.115 * a)), tela), (elipsoide((0, 1.06, 0.005), (0.150 * a, 0.18, 0.112 * a)), tela),
          (capsula((-0.135 * a, 1.405, -0.01), (0.135 * a, 1.405, -0.01), 0.060), tela), (capsula((0, 1.40, -0.005), (0, 1.50, 0.005), 0.052), P)]
    for s in (-1, 1):
        ho = (s * 0.190 * a, 1.395, -0.01)
        if pose == 'brazos':
            co_, ma = (s * 0.225 * a, 1.13, 0.05), (-s * 0.07, 1.17 + 0.02 * s, 0.17)
        elif pose == 'jarras':
            co_, ma = (s * 0.36 * a, 1.16, -0.03), (s * 0.185 * a, 1.00, 0.06)
        elif pose == 'manos':
            co_, ma = (s * 0.225 * a, 1.13, 0.0), (s * 0.03, 0.98, 0.15)
        elif pose in ('cuclillas', 'sentado'):
            co_, ma = (s * 0.225 * a, 1.13, 0.05), (s * 0.14, 1.00, 0.30)
        elif pose == 'brazo' and s == 1:
            co_, ma = (s * 0.24 * a, 1.14, 0.02), (s * 0.10, 1.12, 0.17)
        else:
            co_, ma = (s * 0.235 * a, 1.12, -0.02), (s * 0.235 * a, 0.86, 0.045)
        pz += [(capsula(ho, co_, 0.054 * a, 0.043), M), (capsula(co_, ma, 0.043, 0.030), M), (elipsoide((ma[0], ma[1] - 0.03, ma[2] + 0.01), (0.032, 0.045, 0.034)), P)]
        if pose == 'cuclillas':
            ro, pi = (s * 0.14, 0.98, 0.36), (s * 0.13, 0.58, 0.18)
        elif pose == 'sentado':
            ro, pi = (s * 0.11, 0.92, 0.42), (s * 0.11, 0.47, 0.44)
        else:
            ro, pi = (s * 0.095, 0.50, 0.012), (s * 0.10, 0.07, -0.01)
        if not falda:
            pz += [(capsula((s * 0.085, 0.94, 0), ro, 0.082, 0.056), B), (capsula(ro, pi, 0.054, 0.040), _s(media) if media else B)]
        elif pose in ('pie', 'manos', 'brazo', 'jarras', 'brazos'):
            pz += [(capsula(ro, pi, 0.05, 0.036), P * 0.9)]
        pz += [(elipsoide((pi[0], pi[1] - 0.035, pi[2] + 0.055), (0.044, 0.035, 0.115)), _s(zapato))]
    if falda:
        col, bajo, r = falda
        if pose == 'sentado':
            pz += [(capsula((0, 0.94, 0.02), (0, 0.90, 0.40), 0.16, 0.17), _s(col)), (elipsoide((0, 0.68, 0.44), (0.20, 0.28, 0.12)), _s(col))]
        else:
            pz += [(torno((0, 0, 0), [(bajo, r), (0.95, 0.135), (1.02, 0.11)], 0.8), _s(col))]
    pz += _mueve(cabeza(piel, pelo, peinado, barba), 1.485, 0, 0.012, cab, 1.0, lado)
    e = alto / 1.72
    pz = [(q, c) for q, c in pz]
    return Obj(pz, 0.035, ((pos[0], pos[1] + (0.90 + y0 * 0.5) * e, pos[2]), 0.98 * e), pos=(pos[0], pos[1] + y0 * e, pos[2]), giro=giro, esc=e)


# ================================================================================================ óleo
def oleo(base, rng, capas=((30, 9), (15, 5), (8, 3)), direccion=None, pasta=0.5, tono=0.05, denso=1.5, lienzo_=0.03):
    """Pinta «base» a brochazos orientados, de grandes a finos; pasta = relieve de la pintura."""
    h, w = base.shape[:2]
    L = base @ np.array([0.3, 0.59, 0.11], F32)
    if direccion is None:
        g = desenfoca(L, 5)
        gy, gx = np.gradient(g)
        c2, s2 = desenfoca(gx * gx - gy * gy, 9), desenfoca(2 * gx * gy, 9)
        direccion = 0.5 * np.arctan2(s2, c2) + math.pi / 2 + ruido(h, w, 90, rng, 2) * 0.35
    out = desenfoca(base, 10) * (0.93 + 0.0 * L)[..., None]
    out = out * f('#d9c4a2') ** 0.3
    alt = np.zeros((h, w), F32)
    for nc, (lar, an) in enumerate(capas):
        ref = desenfoca(base, an * 0.32)
        # sellos: 24 giros × 3 cerdas
        R = int(lar * 0.62 + 3)
        yy, xx = np.mgrid[-R:R + 1, -R:R + 1].astype(F32)
        sellos = []
        for k in range(24):
            t = math.pi * k / 24
            u, v = xx * math.cos(t) + yy * math.sin(t), -xx * math.sin(t) + yy * math.cos(t)
            fila = []
            for _ in range(3):
                cerda = np.interp(v.ravel(), np.linspace(-an, an, 15), rng.random(15)).reshape(v.shape).astype(F32)
                m = suave(an / 2 - np.abs(v) + (cerda - 0.5) * 1.6, 0, 1.6) * suave(lar / 2 - np.abs(u) + (cerda - 0.5) * lar * 0.25, 0, lar * 0.12)
                fila.append((m.astype(F32), (cerda * m).astype(F32)))
            sellos.append(fila)
        paso = math.sqrt(lar * an) / denso
        ny, nx = int(h / paso) + 1, int(w / paso) + 1
        cy, cx = np.mgrid[0:ny, 0:nx]
        cy = (cy.ravel() + rng.random(ny * nx)) * paso
        cx = (cx.ravel() + rng.random(ny * nx)) * paso
        ok = (cy < h) & (cx < w)
        cy, cx = cy[ok].astype(int), cx[ok].astype(int)
        if nc:
            dif = np.abs(desenfoca(out, an * 0.4) - ref).sum(-1)
            ok = dif[cy, cx] > 0.03 + 0.035 * nc + 0.05 * rng.random(len(cy))
            cy, cx = cy[ok], cx[ok]
        for q in rng.permutation(len(cy)):
            y, x = cy[q], cx[q]
            k = int(round(direccion[y, x] / math.pi * 24 + rng.normal(0, 0.9))) % 24
            m, c = sellos[k][q % 3]
            y0, x0 = max(0, y - R), max(0, x - R)
            y1, x1 = min(h, y + R + 1), min(w, x + R + 1)
            m, c = m[y0 - y + R:y1 - y + R, x0 - x + R:x1 - x + R], c[y0 - y + R:y1 - y + R, x0 - x + R:x1 - x + R]
            col = ref[y, x] * (1 + rng.normal(0, tono * 1.3)) + rng.normal(0, tono * 0.5, 3)
            s = out[y0:y1, x0:x1]
            s += (col * (1 + (c - 0.5 * m) * 0.24)[..., None] - s) * (m * 0.92)[..., None]
            t = alt[y0:y1, x0:x1]
            t += (c * (0.5 + nc * 0.35) - t) * m
    gy, gx = np.gradient(alt)
    out = out * (1 + np.clip(gx * 0.7 + gy, -0.5, 0.5) * pasta * 0.8)[..., None]
    x, y = malla(h, w)
    trama = np.sin(x * 2 * math.pi / 5) * np.sin(y * 2 * math.pi / 5)
    return np.clip(out * (1 + trama * lienzo_)[..., None], 0, 1)


def barniz(a, rng, viejo=0.6, grietas=0.5, tam=22, tono='#e6c78a'):
    """Barniz amarillento a rodales, craquelado y humo por los bordes."""
    h, w = a.shape[:2]
    n = ruido(h, w, 200, rng, 3)
    a = a * (1 - np.clip(viejo * (0.8 + 0.2 * n), 0, 1)[..., None] * (1 - f(tono)))
    a = np.clip(0.5 + (a - 0.47) * 1.14, 0, 1) * 0.96 + f('#4a3418') * 0.04
    x, y = malla(h, w)
    dx, dy = ruido(h, w, tam, rng, 2) * tam * 0.12, ruido(h, w, tam, rng, 2) * tam * 0.12
    if grietas:
        b, idn = celdillas(h, w, tam, rng)
        b = muestrea(b, x + dx, y + dy)
        m = np.exp(-(b / 1.15) ** 2) * suave(ruido(h, w, 150, rng, 3), -0.1, 1.9) * grietas
        a = a * (1 - m * 0.55)[..., None]
        luz = np.exp(-((b - 2.4) / 1.4) ** 2) * suave(ruido(h, w, 160, rng, 3), -0.6, 1.2) * grietas
        a = a * (1 + luz * 0.10)[..., None]
    e = np.minimum(np.minimum(x, w - x), np.minimum(y, h - y)) / min(w, h)
    return a * (1 - 0.35 * np.exp(-e * 16))[..., None]


def foto_vieja(lin, w, h, rng, marco=5, vira='sepia', exp=1.0, borroso=1.4, papel='#e9dfc6', ss=4, vin=0.5, orla=True, contraste=1.0):
    """Revela una escena lineal como foto en blanco y negro: grano, halo, viñeta, virado y borde de papel. (w, h) de la celda."""
    W, H, m = w * ss, h * ss, int(marco * ss)
    g = revela(lin, exp) @ np.array([0.24, 0.62, 0.14], F32)
    g = arr(Image.fromarray((np.clip(g, 0, 1) * 255).astype(np.uint8)).resize((W - 2 * m, H - 2 * m), Image.BICUBIC))
    g = desenfoca(g, borroso * ss * 0.55)
    g = g * 0.8 + desenfoca(g, 14 * ss / 4) * 0.2
    hh, ww = g.shape
    x, y = malla(hh, ww)
    r = np.hypot((x / ww - 0.5) * 1.1, (y / hh - 0.5) * 1.1)
    g = g * (1 - vin * suave(r, 0.32, 0.85))
    g = np.clip(0.5 + (g - 0.5) * contraste, 0, 1)
    g = g + ruido(hh, ww, 2.2 * ss / 2, rng, 2) * 0.021 * (0.4 + 1.2 * np.sqrt(np.clip(g, 0, 1)))
    g = np.clip(g, 0, 1)
    if vira == 'sepia':
        a = f('#2b1d12') * (1 - g)[..., None] + f('#ecdfc2') * g[..., None]
    elif vira == 'gris':
        a = f('#20201f') * (1 - g)[..., None] + f('#dfdbcd') * g[..., None]
    else:                                                      # color lavado de los setenta
        c = revela(lin, exp)
        c = np.dstack([arr(Image.fromarray((np.clip(c[..., k], 0, 1) * 255).astype(np.uint8)).resize((ww, hh), Image.BICUBIC)) for k in range(3)])
        c = desenfoca(c, borroso * ss * 0.55)
        a = np.clip(c * f('#f2d6b4') * 0.86 + f('#5a3428') * 0.18, 0, 1) * (1 - vin * 0.5 * suave(r, 0.32, 0.85))[..., None]
        a = grano(a, rng, 0.02, 3)
    out = np.zeros((H, W, 3), F32) + f(papel)
    out[m:H - m, m:W - m] = a
    if orla:
        d = Dib(w, h, out, ss=ss)
        d.rect(marco - 0.4, marco - 0.4, w - marco + 0.4, h - marco + 0.4, None, borde=(90, 74, 52, 70), g=0.4)
        out = d.a()
    out = solera(out, rng, '#e3cc9a', 0.28, 0.7, 0.4, 120)
    out = rozaduras(out, rng, '#efe6d2', 0.6, 9, 3.0, borde=6)
    return rasguños(out, rng, 7, '#efe6d2', 0.35, 60, 1.0)


# ================================================================================================ celdas
CELDAS = {}


def celda(*nombres):
    def g(fn):
        for n in nombres:
            CELDAS[n] = fn
        return fn
    return g


def _repetible(n, rng, celdas_=8, oct=6):
    """Ruido de n × n que casa por los cuatro lados."""
    out = np.zeros((n, n), F32)
    for k in range(oct):
        c = celdas_ << k
        g = np.pad(rng.random((c, c)).astype(F32), 3, mode='wrap')
        e = n / c
        out += 0.5 ** k * np.asarray(Image.fromarray(g).resize((n, n), Image.BICUBIC, box=(3, 3, 3 + c, 3 + c)), F32)
        if e <= 2:
            break
    out -= out.mean()
    return out / out.std()


_NM = _repetible(512, np.random.default_rng(7))


def nmundo(x, z, esc):
    """Ruido fijo al suelo (periódico cada 8·esc metros)."""
    return _NM[np.floor(np.asarray(z) / esc * 64).astype(np.int64) % 512, np.floor(np.asarray(x) / esc * 64).astype(np.int64) % 512]


def _lleno(c, x):
    return np.broadcast_to(_s(c) if isinstance(c, (str, tuple)) else np.asarray(c, F32), (len(x), 3)).astype(F32).copy()


def liso(c, var=0.0, esc=0.4):
    """Color plano con algo de variación."""
    def g(x, y, z, *_):
        return _lleno(c, x) * (1 + var * nmundo(x + y * 0.7, z + y * 0.4, esc))[:, None]
    return g


# ------------------------------------------------------------------------------------------------ cuadros al óleo
def _barca(pos, giro, casco, franja, dentro='#8a6a42', esc=1.0):
    fuera, hueco = elipsoide((0, 0.50, 0), (1.95, 0.56, 0.72)), elipsoide((0, 0.60, 0), (1.80, 0.52, 0.62))

    def d(x, y, z):
        return np.maximum(np.maximum(fuera(x, y, z), y - 0.46 - 0.22 * (x / 1.95) ** 2), -hueco(x, y, z))

    def c(x, y, z, *_):
        o = _lleno(casco, x)
        q = y - 0.46 - 0.22 * (x / 1.95) ** 2
        o[(q > -0.13) & (q < -0.03)] = _s(franja)
        o[y < 0.13] = _s('#7a3a28')
        o[hueco(x, y, z) < 0.02] = _s(dentro)
        return o * (1 + 0.12 * nmundo(x, y * 3, 0.5))[:, None]
    p = [(d, c)] + [(bloque((q, 0.44, 0), (0.10, 0.016, 0.52)), _s(dentro)) for q in (-0.7, 0.1, 0.9)]
    return Obj(p, 0.0, (pos, 2.3 * esc), pos=pos, giro=giro, esc=esc)


@celda('cuadro_marina')
def _marina(w, h, rng):
    W, H = w * 3, h * 3

    def orilla(x):
        return -9.0 + 0.9 * np.sin(x * 0.25) + 0.4 * np.sin(x * 0.7 + 1)

    def piso(x, y, z, *_):
        o = _lleno('#c9ab7c', x) * (1 + 0.10 * nmundo(x, z, 2.5) + 0.07 * nmundo(x, z, 0.6))[:, None]
        hu = suave(-z + orilla(x) + 3.0, 0, 2.6)
        o = o * (1 - 0.45 * hu)[:, None]
        m = z < orilla(x)
        p = np.clip((-z - 9) / 60, 0, 1)
        mar = _s('#3f8086') * (1 - p[:, None]) + _s('#2b4f74') * p[:, None]
        ola = nmundo(x * 0.35, z, 5.0) + 0.6 * nmundo(x * 0.3, z, 1.6)
        mar = mar * (1 + 0.20 * ola)[:, None]
        ref = suave(ola, 0.5, 1.4) * np.exp(-((x - 0.42 * z * -1 - 0) / (3 + 0.10 * np.abs(z))) ** 2)
        mar = mar + ref[:, None] * _s('#ffd9a0') * 0.9
        esp = suave(np.sin((orilla(x) - z) * 1.5 + nmundo(x, z, 3) * 0.9), 0.75, 1.0) * np.exp(-(orilla(x) - z) / 5.0)
        mar = mezcla(mar, _s('#f0e8d6'), np.clip(esp, 0, 1))
        o[m] = mar[m]
        return o

    def cielo(dx, dy, dz):
        t = np.clip(dy * 3.2, 0, 1)[:, None]
        o = _s('#f3cf96') * (1 - t) ** 1.6 + _s('#7fa3c4') * (1 - (1 - t) ** 1.6)
        n = nmundo(dx * 3.0, dy * 13 + 2, 1.0) + 0.6 * nmundo(dx * 6, dy * 20, 1.0)
        o = mezcla(o, _s('#f6d2ae'), suave(n, 0.15, 1.6) * 0.85)
        o = mezcla(o, _s('#9a8296'), suave(n, 0.9, 2.2) * suave(dy, 0.02, 0.25) * 0.6)
        cabo = 0.060 * suave(-dx, 0.05, 0.48) + 0.008 * np.sin(dx * 40) * suave(-dx, 0.1, 0.4)
        m = (dy < cabo) & (dy > -0.01)
        o[m] = (_s('#8f8792') * 0.8 + _s('#c9a184') * 0.2)
        return o
    ob = [Obj([(suelo(), piso)]), _barca((-1.9, -0.05, -2.2), 0.55, '#e6e0cf', '#2e5f86'), _barca((1.55, -0.05, -3.7), -0.42, '#2f6d70', '#d9b84a'),
          _barca((4.9, -0.05, -6.4), 0.2, '#b0492f', '#e9e2d0'),
          persona((3.5, 0, -4.5), 2.5, 1.7, '#d8cfb8', '#3c4a5e', peinado='gorra', pelo='#5d4a34', pose='jarras')]
    c, Z, I = fotografia(ob, W, H, (0, 2.1, 3.6), (0.15, 0.75, -6), 42, sol=(0.75, 0.42, -0.5), luz=(3.6, 2.7, 1.8), cielo=(0.7, 0.75, 0.95), fondo=cielo, tmax=150)
    a = revela(c, 1.05)
    d = Dib(w, h, a, ss=3)
    hz = 67.5
    for x, e, col in ((108, 1.0, '#f4e6c8'), (232, 0.72, '#e9c79c'), (262, 0.4, '#d8bfa4'), (66, 0.34, '#d9c5ae')):   # velas latinas
        d.poli([(x - 15 * e, hz + 1), (x + 15 * e, hz), (x + 10 * e, hz + 5 * e), (x - 11 * e, hz + 5 * e)], '#4a3a34')
        d.poli([(x - 13 * e, hz - 3 * e), (x + 16 * e, hz - 40 * e), (x + 13 * e, hz - 1)], col)
        d.poli([(x + 4 * e, hz - 2 * e), (x + 16 * e, hz - 40 * e), (x + 13 * e, hz - 1)], '#c9a583')
        d.linea([(x - 1 * e, hz + 1), (x + 2 * e, hz - 34 * e)], '#4a3a34', 0.7 * e)
    for k in range(5):
        x, y = 150 + k * 9 + rng.normal(0, 4), 30 + rng.normal(0, 7)
        d.linea([(x - 4, y - 1.2), (x - 1.4, y - 1.6), (x, y), (x + 1.6, y - 1.5), (x + 4, y - 0.8)], '#5a5a66', 0.7)
    a = oleo(d.a(), rng, ((48, 14), (26, 8), (14, 5), (8, 3)), pasta=0.6)
    return barniz(a, rng, 0.42, 0.7, 20)


def _arbol(x, z, r, y=1.5, c='#3f5a2c'):
    pz = [(capsula((x, 0, z), (x, y, z), 0.10, 0.07), _s('#5a4230'))]

    def hoja(px, py, pz_, nx, ny, nz):
        return _lleno(c, px) * (1 + 0.30 * nmundo(px + pz_ * 0.7, py + pz_ * 0.7, 0.45) + 0.2 * nmundo(px - pz_ * 0.7, py, 0.2))[:, None]
    for k in range(5):
        a = k * 1.256 + x
        pz.append((elipsoide((x + math.cos(a) * r * 0.42, y + r * 0.55 + 0.22 * math.sin(a * 2), z + math.sin(a) * r * 0.42), (r * 0.60, r * 0.62, r * 0.60)), hoja))
    pz.append((elipsoide((x, y + r * 1.1, z), (r * 0.62, r * 0.62, r * 0.62)), hoja))
    return Obj(pz, 0.12, ((x, y * 0.5 + r * 0.6, z), y * 0.5 + r * 1.3))


@celda('cuadro_huerta')
def _huerta(w, h, rng):
    W, H = w * 3, h * 3

    def piso(x, y, z, *_):
        tie = _lleno('#9a6f48', x) * (1 + 0.12 * nmundo(x, z, 1.5))[:, None]
        q = np.abs(((x + 0.05 * z) / 0.8) % 1 - 0.5) * 2
        mata = suave(q + 0.30 * nmundo(x, z, 0.55), 0.42, 0.72) * (z > -17)
        ver = _s('#5f7d35') * (1 + 0.35 * nmundo(x, z, 0.5))[:, None]
        o = mezcla(tie, ver, mata)
        lejos = suave(-z, 16, 18)
        o = mezcla(o, _s('#a89a58') * (1 + 0.2 * nmundo(x, z, 6))[:, None], lejos)
        ac = np.abs(x + 2.6 + 0.10 * z) < 0.42                                    # acequia
        o[ac & (z > -17)] = (_s('#8fb0bf') * (1 + 0.12 * nmundo(x, z * 0.3, 0.6))[:, None])[ac & (z > -17)]
        bo = (np.abs(np.abs(x + 2.6 + 0.10 * z) - 0.52) < 0.12) & (z > -17)
        o[bo] = _s('#8d8a4e')
        return o

    def cielo(dx, dy, dz):
        t = np.clip(dy * 2.2, 0, 1)[:, None]
        o = _s('#e9dcc0') * (1 - t) + _s('#7ba6c9') * t
        n = nmundo(dx * 2.6 + 3, dy * 7 + 5, 1.0) + 0.5 * nmundo(dx * 6, dy * 14, 1.0)
        o = mezcla(o, _s('#fbf1de'), suave(n, 0.3, 1.5) * 0.9)
        for amp, base, col, fr in ((0.055, 0.085, '#8b9bb4', 5.0), (0.04, 0.045, '#7f8f7c', 9.0)):
            m = dy < base + amp * nmundo(dx * fr * 0.18, dx * 0 + 0.7 + fr, 1.0) * 0.6
            o[m] = _s(col)
        return o

    def cal(x, y, z, nx, ny, nz):
        o = _lleno('#ece4d2', x) * (1 + 0.05 * nmundo(x + z, y, 0.8))[:, None]
        fr = nz > 0.7
        o[fr & (np.abs(x - 3.6) < 0.42) & (y < 1.9)] = _s('#4c6b58')
        for vx in (2.1, 5.1):
            o[fr & (np.abs(x - vx) < 0.30) & (np.abs(y - 1.45) < 0.36)] = _s('#3d4a4c')
        o[y < 0.35] = _s('#7f93a6')
        return o

    def teja(x, y, z, *_):
        return _lleno('#b0633f', x) * (1 + 0.20 * np.sin(x * 26) + 0.12 * nmundo(x, z, 0.8))[:, None]
    ob = [Obj([(suelo(), piso)]), Obj([(bloque((3.6, 1.2, -15), (2.6, 1.25, 1.7)), cal), (tejado((3.6, 2.45, -15), (2.9, 0.9, 2.0), 0, 1.15), teja),
                                       (bloque((7.0, 0.8, -15.2), (1.1, 0.85, 1.3)), cal), (bloque((2.2, 3.4, -15.3), (0.28, 0.5, 0.28)), cal)], 0, ((4.2, 1.6, -15), 4.8))]
    for x, z, r in ((-5.6, -9.5, 1.25), (-7.0, -13, 1.35), (-4.9, -15.5, 1.2), (5.2, -8.6, 1.2), (8.4, -11.5, 1.3), (-1.0, -17.5, 1.1), (-9.5, -16.5, 1.4), (10.5, -15.5, 1.4)):
        ob.append(_arbol(x, z, r * 0.92, 1.0, '#4a6a33'))
    ob += [persona((1.0, 0, -8.6), 0.7, 1.62, '#6b7f93', '#4a4238', falda=('#4d4a5a', 0.25, 0.30), peinado='gorra', pelo='#d9bd80', pose='manos')]
    c, Z, I = fotografia(ob, W, H, (0, 2.5, 3.5), (0.3, 0.9, -9), 44, sol=(-0.65, 0.55, 0.45), luz=(3.4, 2.9, 2.1), cielo=(0.6, 0.7, 0.9), fondo=cielo, tmax=140,
                         niebla=0.006, cniebla=(0.62, 0.66, 0.70))
    d = Dib(w, h, revela(c, 1.0), ss=3)
    for x, y, L in ((262, 76, 46), (278, 78, 36)):                                  # palmeras
        d.linea([(x, y), (x + 2, y - L * 0.5), (x + 1, y - L)], '#6b5138', 2.2)
        for k in range(15):
            t = math.pi * (0.02 + k / 14 * 0.96) + rng.normal(0, 0.06)
            r = 17 + rng.normal(0, 1.5)
            pts = [(x + 1 + math.cos(t) * r * q, y - L - math.sin(t) * r * q * 0.75 + 13 * q * q) for q in np.linspace(0, 1, 6)]
            d.linea(pts, '#4d6a35' if k % 2 else '#33502b', 1.7)
    a = oleo(d.a(), rng, ((44, 14), (24, 8), (13, 5), (8, 3)), pasta=0.6)
    d = Dib(w, h, a, ss=3)                                                          # hojas y naranjas a toques
    ys, xs = np.nonzero((I >= 2) & (I < 10) & (c[..., 1] > c[..., 0] * 1.02))
    for col, n, r in (('#2f4a28', 260, 1.5), ('#8aa050', 300, 1.3), ('#d8812c', 230, 1.15), ('#f0aa4c', 90, 0.7)):
        for k in rng.integers(0, len(ys), n):
            x, y = xs[k] / 3 + rng.normal(0, 0.5), ys[k] / 3 + rng.normal(0, 0.5)
            d.elipse(x, y, r * rng.uniform(0.7, 1.4), r * rng.uniform(0.6, 1.1), col)
    return barniz(d.a(), rng, 0.40, 0.55, 20)


@celda('cuadro_bodegon')
def _bodegon(w, h, rng):
    W, H = w * 4, h * 4
    vid = _s('#2f4a30')

    def mesa(x, y, z, *_):
        o = _lleno('#6b4527', x) * (1 + 0.18 * nmundo(x * 0.25, z * 3, 0.3))[:, None]
        pa = x < 0.03 + 0.03 * np.sin(z * 14)
        tela = _s('#d9d0b8') * (1 + 0.05 * nmundo(x, z, 0.1))[:, None]
        ra = (np.abs(((x + 0.31) % 0.115) - 0.05) < 0.006)
        o[pa] = tela[pa]
        o[pa & ra] = _s('#9a5a48')
        return o

    def limon(x, y, z, *_):
        return _lleno('#d9b23a', x) * (1 + 0.08 * nmundo(x + y, z - y, 0.03))[:, None]

    def pan(x, y, z, *_):
        o = _lleno('#a8683a', x) * (1 + 0.22 * nmundo(x, z + y, 0.08))[:, None]
        o[np.abs(((x * 0.9 + z * 0.5) % 0.062) - 0.03) < 0.007] = _s('#e2c797')
        return o

    def barro(x, y, z, *_):
        return _lleno('#b27a55', x) * (1 + 0.07 * np.sin(y * 260) * 0.5 + 0.10 * nmundo(x + z, y, 0.1))[:, None]
    ob = [Obj([(bloque((0, -0.05, 0), (0.75, 0.05, 0.36), red=0.01), mesa)]),
          Obj([(torno((-0.245, 0, -0.10), [(0, 0.040), (0.01, 0.042), (0.17, 0.042), (0.205, 0.030), (0.225, 0.0155), (0.30, 0.0145), (0.302, 0.018), (0.315, 0.018)]), vid),
               (torno((-0.245, 0.298, -0.10), [(0, 0.011), (0.034, 0.012)]), _s('#a57c4e'))], 0, ((-0.245, 0.16, -0.1), 0.2), 0.9, 90),
          Obj([(elipsoide((0.05, 0.125, -0.12), (0.105, 0.112, 0.105)), barro), (torno((0.05, 0, -0.12), [(0, 0.062), (0.03, 0.055)]), barro),
               (capsula((-0.018, 0.200, -0.12), (0.020, 0.272, -0.12), 0.013), barro), (capsula((0.020, 0.272, -0.12), (0.080, 0.272, -0.12), 0.013), barro),
               (capsula((0.080, 0.272, -0.12), (0.118, 0.200, -0.12), 0.013), barro), (capsula((-0.030, 0.205, -0.115), (-0.062, 0.262, -0.10), 0.018, 0.010), barro),
               (capsula((0.112, 0.205, -0.12), (0.140, 0.245, -0.115), 0.022, 0.026), barro)], 0.012, ((0.05, 0.14, -0.12), 0.19), 0.18, 14),
          Obj([(elipsoide((0.265, 0.050, 0.02), (0.135, 0.058, 0.072)), pan)], 0, None),
          Obj([(elipsoide((-0.09, 0.034, 0.075), (0.045, 0.034, 0.034)), limon), (elipsoide((-0.045, 0.036, 0.075), (0.012, 0.010, 0.010)), limon)], 0.01, ((-0.09, 0.03, 0.075), 0.08), 0.35, 26),
          Obj([(elipsoide((-0.175, 0.034, 0.105), (0.034, 0.034, 0.045)), limon)], 0, ((-0.175, 0.03, 0.105), 0.07), 0.35, 26),
          Obj([(elipsoide((-0.355, 0.046, 0.02), (0.049, 0.046, 0.049)), lambda x, y, z, *_: _lleno('#8e2f22', x) * (1 + 0.25 * nmundo(x + z, y, 0.09))[:, None]),
               (torno((-0.355, 0.082, 0.02), [(0, 0.013), (0.012, 0.008), (0.024, 0.015)]), _s('#7a3a26'))], 0.012, ((-0.355, 0.05, 0.02), 0.09), 0.3, 24)]
    uv = []
    for k in range(34):                                                            # racimo
        t, r = rng.random() * 6.28, rng.random() ** 0.5
        cx, cz = 0.07 + r * math.cos(t) * 0.078, 0.095 + r * math.sin(t) * 0.040
        uv.append((elipsoide((cx, 0.018 + 0.030 * (1 - r) + 0.010 * rng.random(), cz), (0.0175,) * 3), _s('#4a2540') * rng.uniform(0.7, 1.5)))
    ob.append(Obj(uv, 0, ((0.07, 0.03, 0.095), 0.12), 0.55, 40))
    for x, z in ((0.225, 0.150), (0.275, 0.168)):
        ob.append(Obj([(elipsoide((x, 0.021, z), (0.027, 0.021, 0.026)), lambda x, y, z, *_: _lleno('#e6dccb', x) * (1 + 0.10 * np.sin(np.arctan2(z - 0.16, x - 0.25) * 9))[:, None]),
                       (capsula((x, 0.035, z), (x + 0.012, 0.062, z - 0.006), 0.007, 0.004), _s('#cdbf9f'))], 0.008, ((x, 0.03, z), 0.06)))
    pared = lambda dx, dy, dz: _s('#5a4632') * np.clip(0.75 - 0.9 * dx + 0.4 * dy + 0.06 * nmundo(dx * 3, dy * 3, 1), 0.10, 1.6)[:, None]
    c, Z, I = fotografia(ob, W, H, (0.0, 0.33, 0.98), (-0.02, 0.105, 0), 30, sol=(-0.75, 0.62, 0.50), luz=(4.2, 3.5, 2.5), cielo=(0.13, 0.12, 0.11),
                         rebote=(0.14, 0.09, 0.05), fondo=pared, tmax=8, blando=9, oa=0.05)
    a = oleo(revela(c, 1.15), rng, ((44, 14), (22, 7), (12, 4.5), (8, 3)), pasta=0.45, tono=0.035)
    return barniz(a, rng, 0.45, 0.8, 26)


@celda('cuadro_pueblo')
def _pueblo(w, h, rng):
    W, H = w * 3, h * 3

    def loma(x, z):
        return np.clip(-(z + 6) * 0.40, 0, 9.5) * np.exp(-((x - 0.5) / 15) ** 2)

    def piso(x, y, z, *_):
        o = _lleno('#a98f5c', x) * (1 + 0.16 * nmundo(x, z, 3) + 0.10 * nmundo(x, z, 0.8))[:, None]
        m = nmundo(x + 9, z, 1.6) > 0.55
        o[m] = (_s('#6c7a45') * (1 + 0.25 * nmundo(x, z, 0.6))[:, None])[m]
        cam = np.abs(x + 2.4 * np.sin(z * 0.30) - 0.6) < 0.75
        o[cam & (z > -9)] = _s('#dcc79c')
        return o
    ob = [Obj([(lambda x, y, z: (y - loma(x, z)) * 0.85, piso)])]
    for fila, (z, n, a0) in enumerate(((-8, 7, 0.0), (-11, 8, 0.6), (-14, 8, 0.1), (-17, 7, 0.7), (-20, 5, 0.2))):
        for k in range(n):
            x = (k - (n - 1) / 2) * 2.45 + a0 + rng.normal(0, 0.3)
            if fila == 0 and abs(x - 0.6 + 2.4 * math.sin(z * 0.3)) < 1.5:
                continue
            y = float(loma(np.array(x), np.array(z - 1.0)))
            hw, hh, hd, g = rng.uniform(0.95, 1.35), rng.uniform(1.1, 1.75), 1.15, rng.normal(0, 0.18)
            cal = _s(('#f3eee0', '#efe6d2', '#f5f1e8', '#ead9bd')[rng.integers(4)])
            pu, v1 = rng.uniform(-0.5, 0.1), rng.uniform(0.35, 0.65)
            cp = _s(('#3f6a86', '#5a4030', '#4a6b4c')[rng.integers(3)])

            def muro(px, py, pz, nx, ny, nz, x=x, y=y, hw=hw, hh=hh, g=g, z=z, cal=cal, pu=pu, v1=v1, cp=cp):
                o = _lleno(cal, px)
                u = (px - x) * math.cos(g) - (pz - z) * math.sin(g)
                fr = nz > 0.6
                v = py - y + 0.7
                o[fr & (np.abs(u - pu) < 0.20) & (v < 0.95 + 0.5)] = cp
                o[fr & (np.abs(u - v1) < 0.16) & (np.abs(v - 1.35) < 0.22)] = _s('#38404a')
                o[fr & (np.abs(u - pu) < 0.15) & (np.abs(v - 2.15) < 0.19)] = _s('#38404a')
                return o
            te = _s(('#b5694a', '#a65a3c', '#bd7a55')[rng.integers(3)])
            ob.append(Obj([(bloque((x, y + hh - 0.7, z), (hw, hh, hd), g), muro),
                           (tejado((x, y + 2 * hh - 0.7, z), (hw + 0.10, 0.5, hd + 0.12), g, rng.uniform(0.35, 0.6)),
                            lambda px, py, pz, *_, te=te: te * (1 + 0.16 * np.sin(px * 24) + 0.1 * nmundo(px, pz, 0.7))[:, None])], 0, ((x, y + hh - 0.4, z), 2.6)))
    y = 7.4                                                                        # iglesia
    pie = _s('#d8b98a')

    def torre(px, py, pz, nx, ny, nz):
        o = _lleno(pie, px) * (1 + 0.07 * nmundo(px + pz, py, 0.8))[:, None]
        o[(np.abs(px - 1.2) < 0.28) & (np.abs(py - y - 4.3) < 0.55) & (nz > 0.5)] = _s('#3a2f2a')
        return o
    ob += [Obj([(bloque((1.2, y + 2.4, -22.5), (0.95, 3.2, 0.95)), torre), (tejado((1.2, y + 5.6, -22.5), (1.1, 1.1, 1.1), 0, 1.5, 4), _s('#a65a3c'))], 0, ((1.2, y + 3, -22.5), 5.5)),
           Obj([(bloque((-1.9, y + 0.9, -22.8), (2.2, 1.9, 1.3)), torre), (elipsoide((-1.9, y + 2.8, -22.8), (1.25, 1.35, 1.25)), _s('#4f7f94'))], 0, ((-1.9, y + 1.5, -22.8), 4.5))]
    for x, z, s in ((-6.3, -6.6, 1.0), (7.0, -7.0, 1.2), (8.1, -7.6, 0.9), (-8.8, -10, 1.2), (9.3, -13, 1.1), (4.8, -19.6, 1.3)):    # cipreses
        y1 = float(loma(np.array(x), np.array(z)))
        ob.append(Obj([(elipsoide((x, y1 + 1.5 * s, z), (0.36 * s, 1.75 * s, 0.36 * s)), liso('#2f4630', 0.3, 0.4))], 0, ((x, y1 + 1.5 * s, z), 2 * s)))

    def cielo(dx, dy, dz):
        t = np.clip(dy * 1.9, 0, 1)[:, None]
        o = _s('#cfdde0') * (1 - t) + _s('#4d86b8') * t
        n = nmundo(dx * 2.2 + 1, dy * 5 + 8, 1.0)
        return mezcla(o, _s('#fbf3e4'), suave(n, 0.5, 1.7) * 0.85)
    c, Z, I = fotografia(ob, W, H, (0, 3.2, 9.5), (0.2, 5.0, -14), 38, sol=(-0.70, 0.60, 0.42), luz=(3.5, 3.1, 2.5), cielo=(0.50, 0.62, 0.90), fondo=cielo, tmax=80, oa=0.3)
    a = oleo(revela(c, 1.0), rng, ((34, 12), (20, 7), (11, 4.2), (6, 2.6)), pasta=0.6, tono=0.04)
    return barniz(a, rng, 0.38, 0.5, 18)


@celda('cuadro_retrato')
def _retrato(w, h, rng):
    W, H = w * 4, h * 4
    def manton(x, y, z, *_):
        o = _lleno('#26201f', x)
        o = o * (1 + 0.25 * nmundo(x * 3, y + z * 0.6, 0.25))[:, None]
        fle = (y < 1.10) & (np.sin(x * 260) > 0.1)
        o[fle] = o[fle] * 0.45
        o[np.abs(y - 1.115) < 0.007] = _s('#7a4a34')
        return o
    p = persona((0, 0, 0), 0.16, 1.66, '#2a2224', piel='#cfa07e', pelo='#1c1310', peinado='moño', cab=0.06, lado=0.06)
    p.p += [(elipsoide((0, 1.24, 0.01), (0.245, 0.245, 0.16)), manton), (elipsoide((0, 1.46, -0.02), (0.085, 0.03, 0.075)), manton),
            (elipsoide((0.082, 1.575, 0.012), (0.007, 0.016, 0.007)), _s('#d8a83c')), (elipsoide((-0.082, 1.575, 0.012), (0.007, 0.016, 0.007)), _s('#d8a83c')),
            (elipsoide((0, 1.372, 0.150), (0.010, 0.013, 0.007)), _s('#b08a3a'))]
    ne2 = _s('#181416')
    mantilla = [(elipsoide((0, 1.555, -0.085), (0.135, 0.185, 0.095)), ne2), (elipsoide((0, 1.38, -0.09), (0.200, 0.25, 0.10)), ne2),
                (elipsoide((0, 1.715, -0.065), (0.070, 0.070, 0.022)), _s('#5a3420'))]
    p.p += [(elipsoide((s * 0.045, 1.692, 0.040), (0.050, 0.030, 0.052)), _s('#241814')) for s in (-1, 1)]
    p.p += [(elipsoide((s * 0.076, 1.630, 0.014), (0.018, 0.052, 0.044)), _s('#1e1412')) for s in (-1, 1)]
    extra = [Obj(mantilla, 0.03, None, 0.05, 10, pos=(0, 0, 0), giro=0.16)]
    fondo = lambda dx, dy, dz: _s('#4a4430') * np.clip(0.8 - 1.8 * dx + 1.2 * dy + 0.14 * nmundo(dx * 4, dy * 4, 1), 0.2, 2)[:, None]
    c, Z, I = fotografia([p] + extra, W, H, (0, 1.53, 1.85), (0.0, 1.485, 0), 19.5, sol=(-0.62, 0.55, 0.66), luz=(3.6, 2.9, 2.1), cielo=(0.16, 0.15, 0.14),
                         rebote=(0.12, 0.08, 0.05), fondo=fondo, tmax=8, oa=0.06)
    a = desenfoca(revela(c, 1.1), 2.0)
    a = oleo(a, rng, ((40, 14), (22, 8), (13, 5), (9, 3.4)), pasta=0.35, tono=0.03)
    return barniz(a, rng, 0.62, 0.9, 24)


def _toro(pos, giro, esc=1.0, c='#1c1614'):
    n = _s(c)
    p = [(elipsoide((0, 1.02, 0), (0.80, 0.36, 0.29)), n), (elipsoide((0.52, 1.16, 0), (0.40, 0.34, 0.26)), n), (elipsoide((-0.62, 1.04, 0), (0.34, 0.32, 0.26)), n),
         (capsula((0.80, 1.12, 0), (1.12, 0.86, 0), 0.20, 0.13), n), (capsula((1.12, 0.88, 0), (1.27, 0.62, 0), 0.12, 0.075), n)]
    for sx, x in ((1, 0.56), (1, 0.42), (-1, -0.66), (-1, -0.80)):
        lado = 0.13 if x in (0.56, -0.66) else -0.13
        p += [(capsula((x, 0.80, lado), (x + 0.10 * sx, 0.42, lado), 0.10, 0.058), n), (capsula((x + 0.10 * sx, 0.42, lado), (x + (0.20 if x > 0 else -0.10), 0.05, lado), 0.05, 0.042), n)]
    for s in (-1, 1):
        p += [(capsula((1.08, 0.97, 0.08 * s), (1.15, 1.02, 0.27 * s), 0.035, 0.028), _s('#d9ccb0')), (capsula((1.15, 1.02, 0.27 * s), (1.36, 1.10, 0.27 * s), 0.028, 0.008), _s('#d9ccb0'))]
    p += [(capsula((-0.94, 1.18, 0), (-1.08, 0.92, 0.04), 0.03, 0.02), n), (capsula((-1.08, 0.92, 0.04), (-1.02, 0.45, 0.06), 0.02, 0.04), n)]
    return Obj(p, 0.07, ((pos[0], pos[1] + 0.8 * esc, pos[2]), 1.75 * esc), pos=pos, giro=giro, esc=esc)


@celda('cuadro_toros')
def _toros(w, h, rng):
    # estampa: la suerte de la verónica, el diestro de espaldas; pasada a litografía de cuatro tintas
    iw, ih = w - 24, 150

    def ruedo(x, y, z, *_):
        o = _lleno('#e0b873', x) * (1 + 0.07 * nmundo(x, z, 1.2))[:, None]
        o[np.abs(np.hypot(x, z + 0) - 5.2) < 0.06] = _s('#b8452e')
        return o

    def barrera(x, y, z, *_):
        o = _lleno('#a83a28', x)
        o[np.abs(y - 1.02) < 0.05] = _s('#e6d6b0')
        return o * (1 - 0.25 * (np.abs((x % 1.1) - 0.55) < 0.04))[:, None]

    def capote(x, y, z, *_):
        o = _lleno('#c23a5a', x)
        o[z < 0.02 + 0.16 * np.sin(x * 9)] = _s('#e0b13c')
        return o

    def dcap(x, y, z):
        s = 0.10 * np.sin(x * 9 + y * 2)
        q = np.abs(z - s) - 0.022
        bajo = 0.32 + 0.10 * np.sin(x * 5)
        return np.maximum(np.maximum(q, np.abs(x) - 0.60 - 0.12 * (1.3 - y)), np.maximum(y - 1.24, bajo - y)) * 0.6
    oro = lambda x, y, z, o: np.where((nmundo(x * 3, y * 3, 0.4) > 0.2)[:, None], _s('#d8a53a'), o)
    dies = persona((-0.80, 0, -0.55), 2.2, 1.76, '#2c5a4a', '#2c5a4a', media='#d59aa0', peinado='raya', pose='manos', dibujo=oro, cab=0.2)
    gente = lambda dx, dy, dz: np.where((nmundo(dx * 90, dy * 70, 1.0) > 0.3)[:, None], _s('#8a5a44'), _s('#d8c090')) * (0.75 + 0.5 * (nmundo(dx * 140 + 3, dy * 110, 1)[:, None] > 0.4))
    ob = [Obj([(suelo(), ruedo)]), Obj([(bloque((0, 0.6, -5.6), (30, 0.65, 0.1)), barrera)]), _toro((1.02, 0, 0.55), 2.98, 0.95),
          dies, Obj([(dcap, capote)], 0, ((-0.2, 0.8, -0.2), 1.3), pos=(-0.16, 0, -0.22), giro=0.25)]
    c, Z, I = fotografia(ob, iw * 4, ih * 4, (-0.2, 1.75, 5.3), (0.22, 0.95, 0), 29, sol=(-0.55, 0.7, 0.45), luz=(3.4, 3.0, 2.3), fondo=gente, tmax=40)
    g = revela(c, 1.05)
    g = oleo(g, rng, ((24, 8), (12, 4.5), (8, 3)), pasta=0.0, lienzo_=0.0, tono=0.03)
    q = np.floor(g * 6 + 0.5 + 0.55 * ruido(ih * 4, iw * 4, 2.4, rng, 1)[..., None] * 0.6) / 6          # grano de piedra litográfica
    g = np.clip(g * 0.45 + q * 0.55, 0, 1)
    pap = f('#ecdcb4')
    d = Dib(w, h, '#ecdcb4')
    d.rect(5, 5, w - 5, h - 5, None, borde='#8f2a1e', g=1.6)
    d.rect(8.5, 8.5, w - 8.5, h - 8.5, None, borde='#2e2620', g=0.6)
    d.txt(w / 2, 20, 'PLAZA DE TOROS DE', 'siglo', 13, '#2e2620', ancho=150, entre=1.2)
    d.txt(w / 2, 38, 'VALDELOMAR', 'gorda', 29, '#a02a1c', ancho=192)
    d.txt(w / 2, 54, 'DOMINGO 15 DE AGOSTO DE 1954', 'estrecha', 11.5, '#2e2620', ancho=180, entre=0.5)
    d.im.paste(img(mezcla(g * (0.35 + 0.65 * pap), pap, np.zeros((ih * 4, iw * 4), F32))), (12 * 4, 62 * 4))
    d.rect(12, 62, w - 12, 62 + ih, None, borde='#2e2620', g=0.8)
    y = 62 + ih
    d.txt(w / 2, y + 12, 'GRAN CORRIDA DE TOROS', 'siglo', 15, '#2e2620', ancho=190)
    d.txt(26, y + 33, '6', 'gorda', 34, '#a02a1c')
    d.txt(w - 26, y + 33, '6', 'gorda', 34, '#a02a1c')
    d.txt(w / 2, y + 27, 'HERMOSOS TOROS', 'estrecha', 19, '#2e2620', ancho=140)
    d.txt(w / 2, y + 42, 'de Dª Casilda Montánchez', 'sigloi', 11.5, '#2e2620', ancho=140)
    d.rect(16, y + 54, w - 16, y + 76, '#a02a1c')
    d.txt(w / 2, y + 65, 'TRES AFAMADOS DIESTROS', 'estrecha', 16, '#f0e2bc', ancho=180, entre=0.4)
    d.txt(w / 2, y + 83.5, 'A LAS CINCO Y MEDIA DE LA TARDE', 'siglo', 9.5, '#2e2620', ancho=188)
    d.txt(w / 2, y + 94, 'Con permiso de la autoridad y si el tiempo no lo impide', 'libro', 7.8, '#2e2620', ancho=188)
    a = d.a()
    a = rozaduras(a, rng, '#eadcb8', 0.75, 4, 1.8)
    a = dobleces(a, rng, (0.5,), (0.335, 0.67), 0.08, '#f2e8cc', 0.95)
    a = solera(a, rng, '#c9a25e', 0.42, 0.9, 0.7, 130)
    return mugre(a, rng, '#6b4a28', 0.3, 60)


# ------------------------------------------------------------------------------------------------ fotos
def _telon(c='#8a8474', suelo_='#6b6252'):
    return lambda x, y, z, *_: _lleno(suelo_, x) * (1 + 0.10 * nmundo(x, z, 0.6))[:, None]


@celda('foto_boda')
def _boda(w, h, rng):
    fl = [(elipsoide((0.27 + rng.normal(0, 0.045), 1.02 + rng.normal(0, 0.05), 0.27 + rng.normal(0, 0.02)), (0.030,) * 3), _s('#f3eee4' if k % 4 else '#7f8a66')) for k in range(20)]
    novia = persona((0.27, 0, 0.05), -0.18, 1.62, '#efeae0', piel='#d2a184', falda=('#efeae0', 0.02, 0.36), peinado='moño', pose='manos', lado=-0.09)
    velo = Obj([(lambda x, y, z, e=elipsoide((0, 1.08, -0.12), (0.30, 0.66, 0.17)): np.maximum(e(x, y, z), z + 0.02), _s('#f4f0e8')),
                (elipsoide((0, 1.61, -0.035), (0.105, 0.085, 0.095)), _s('#f4f0e8'))], 0.02, ((0.27, 1.1, -0.1), 0.9), pos=(0.27, 0, 0.05), giro=-0.18)
    novio = persona((-0.24, 0, 0), 0.16, 1.76, '#1c1c20', '#1c1c20', camisa='#eceae2', corbata='#d9d5c8', peinado='raya', pose='brazo', lado=0.05)
    ob = [Obj([(suelo(), _telon())]), novio, novia, velo, Obj(fl, 0.01, ((0.27, 1.02, 0.27), 0.22))]
    fon = lambda dx, dy, dz: _s('#a59c88') * np.clip(1.0 - 3.2 * (dx * dx + (dy - 0.02) ** 2) + 0.05 * nmundo(dx * 3, dy * 3, 1), 0.25, 1.2)[:, None]
    c, _, _ = fotografia(ob, w * 3, h * 3, (0, 1.30, 3.4), (0, 1.00, 0), 30, sol=(-0.55, 0.65, 0.7), luz=(2.6, 2.6, 2.6), cielo=(0.55,) * 3, rebote=(0.2,) * 3, fondo=fon, tmax=9)
    return foto_vieja(c, w, h, rng, 7, 'sepia', 1.25, 0.8, contraste=1.18)


def _cielo_foto(c0='#e6e2d6', c1='#b9bdc0'):
    return lambda dx, dy, dz: _s(c0) * (1 - np.clip(dy * 2.4, 0, 1))[:, None] + _s(c1) * np.clip(dy * 2.4, 0, 1)[:, None]


@celda('foto_equipo')
def _equipo(w, h, rng):
    pi, pe = ('#c8967a', '#b98468', '#d2a184', '#a87860'), ('#2a1c14', '#3a2618', '#1c1512', '#5a4028')

    def rayas(x, y, z, o):
        o = o.copy()
        o[(np.floor(x / 0.075 + 0.5) % 2) == 0] = _s('#e6e0d0')
        return o
    ob = [Obj([(suelo(), lambda x, y, z, *_: _lleno('#8c8458', x) * (1 + 0.16 * nmundo(x, z, 0.8) + 0.12 * nmundo(x, z, 0.25))[:, None])])]
    for k in range(6):
        por = k == 0
        ob.append(persona(((k - 2.5) * 0.56, 0, -0.45), rng.normal(0, 0.08), rng.uniform(1.68, 1.83), '#c9a23a' if por else '#2f5a8c', '#24303c' if por else '#e2dccc',
                          piel=pi[k % 4], pelo=pe[(k * 3) % 4], peinado=('corto', 'raya', 'melena', 'corto')[k % 4], pose='brazos', manga='#c9a23a' if por else '#2f5a8c',
                          dibujo=None if por else rayas, media='#2f5a8c', zapato='#17130f', barba='#2a1c14' if k == 3 else None))
    for k in range(5):
        ob.append(persona(((k - 2) * 0.60, 0, 0.42), rng.normal(0, 0.10), rng.uniform(1.66, 1.78), '#2f5a8c', '#e2dccc', piel=pi[(k + 1) % 4], pelo=pe[(k * 2 + 1) % 4],
                          peinado=('raya', 'corto', 'corto', 'melena', 'raya')[k], pose='cuclillas', dibujo=rayas, media='#2f5a8c', zapato='#17130f'))
    ob.append(Obj([(elipsoide((0, 0.12, 0.98), (0.115,) * 3), lambda x, y, z, *_: np.where((np.sin(x * 60) * np.sin(y * 60 + 1) * np.sin(z * 60) > 0.22)[:, None], _s('#2a2622'), _s('#d9d2bf')))]))

    def tapia(x, y, z, *_):
        o = _lleno('#d9cdb4', x) * (1 + 0.08 * nmundo(x, y, 1.2))[:, None]
        o[y < 0.8] = _s('#7f8f86')
        return o
    ob += [Obj([(bloque((0, 1.2, -6), (12, 1.25, 0.1)), tapia)]), _arbol(-3.4, -8.5, 1.6, 2.2, '#5a6b45'), _arbol(3.0, -9.0, 1.9, 2.4, '#5a6b45'),
           Obj([(capsula((-3.1, 0, -4), (-3.1, 2.44, -4), 0.06), _s('#ece6d6')), (capsula((3.1, 0, -4), (3.1, 2.44, -4), 0.06), _s('#ece6d6')), (capsula((-3.1, 2.44, -4), (3.1, 2.44, -4), 0.06), _s('#ece6d6'))])]
    c, _, _ = fotografia(ob, w * 4, h * 4, (0, 1.45, 5.2), (0, 0.93, 0), 23.5, sol=(-0.45, 0.72, 0.62), luz=(3.0, 2.8, 2.4), fondo=_cielo_foto('#e9e2d0', '#a9bcc8'), tmax=60)
    a = foto_vieja(c, w, h, rng, 6, 'color', 1.1, 0.45, vin=0.35, contraste=1.05)
    d = Dib(w, h, a)
    m = mascara(w, h, lambda q: mano(q, w - 12, h - 10, 'Campeones 1978', 8, rng, 0.9, anc='r', inclina=0.2))
    return mezcla(d.a(), f('#f0e8d4'), m * 0.9)


@celda('foto_mili')
def _mili(w, h, rng):

    def uni(x, y, z, o):
        o = o.copy()
        o[(np.abs(x) < 0.008) & (z > 0.02)] *= 0.55
        for q in (1.08, 1.17, 1.26, 1.35):
            o[(x ** 2 + (y - q) ** 2 < 0.010 ** 2) & (z > 0.02)] = _s('#cdbb80')
        o[(np.abs(np.abs(x) - 0.085) < 0.045) & (np.abs(y - 1.285) < 0.006) & (z > 0.02)] *= 0.55
        o[(np.abs(np.abs(x) - 0.045 - (y - 1.38) * 0.5) < 0.026) & (y > 1.38) & (z > 0.0)] *= 0.72
        return o
    p = persona((0, 0, 0), 0.32, 1.74, '#6a6650', '#6a6650', piel='#c8967a', pelo='#6a6650', peinado='gorra', dibujo=uni, cab=-0.12)
    fon = lambda dx, dy, dz: _s('#9a968a') * np.clip(0.95 - 1.6 * dx - 1.1 * dy, 0.3, 1.3)[:, None]
    c, _, _ = fotografia([p], w * 4, h * 4, (0, 1.52, 2.2), (0, 1.43, 0), 21, sol=(-0.6, 0.6, 0.65), luz=(2.7,) * 3, cielo=(0.42,) * 3, rebote=(0.15,) * 3, fondo=fon, tmax=8, oa=0.06)
    return foto_vieja(c, w, h, rng, 6, 'gris', 1.45, 0.6, contraste=1.4)


@celda('foto_comunion')
def _comunion(w, h, rng):
    bl = '#eeeadf'

    def marinero(x, y, z, o):
        o = o.copy()
        v = (z > 0.0) & (y > 1.24) & (np.abs(np.abs(x) - 0.03 - (y - 1.24) * 0.55) < 0.012)
        o[v] = _s('#3a4766')
        o[(z > 0.03) & (np.abs(x) < 0.03) & (y > 1.13) & (y < 1.27)] = _s('#3a4766')
        o[np.abs(y - 1.02) < 0.012] = _s('#b9a45a')
        return o
    p = persona((0, 0, 0), 0.10, 1.32, bl, bl, zapato='#e6e2d6', piel='#d8aa8c', pelo='#4a3020', peinado='raya', pose='manos', dibujo=marinero, ancho=1.04)
    p.p = p.p[:-13] + _mueve(p.p[-13:], -1.52 * 0.24, 0, 0, 0, 1.24)
    p.cerca = ((0, 0.75, 0), 0.95)
    libro = Obj([(bloque((0, 0.80, 0.155), (0.045, 0.060, 0.012), 0.1), _s('#f5f1e6')), (capsula((0.06, 0.62, 0.16), (0.115, 1.02, 0.17), 0.011), _s('#efe6cc'))])
    recl = Obj([(bloque((0.42, 0.34, -0.12), (0.20, 0.35, 0.15), 0.2, 0.01), liso('#5a3d28', 0.2)), (bloque((0.42, 0.71, -0.12), (0.22, 0.03, 0.17), 0.2, 0.01), _s('#7c2f2a'))])
    fon = lambda dx, dy, dz: _s('#9fa6a4') * np.clip(1.0 - 1.2 * dy + 0.12 * nmundo(dx * 2.2, dy * 2.2, 1), 0.4, 1.4)[:, None]
    c, _, _ = fotografia([Obj([(suelo(), _telon(suelo_='#7a6f5c'))]), p, libro, recl], w * 4, h * 4, (0, 1.0, 2.9), (0.04, 0.78, 0), 28,
                         sol=(-0.5, 0.65, 0.7), luz=(2.6, 2.6, 2.6), cielo=(0.5,) * 3, fondo=fon, tmax=8)
    return foto_vieja(c, w, h, rng, 6, 'color', 1.15, 0.7, contraste=1.1)


def _coche(pos, giro, c='#b9b09a'):
    """Utilitario redondo de los sesenta, sin marca."""
    P = _s(c)

    def carro(x, y, z, *_):
        o = _lleno(P, x)
        v = (y > 0.92) & (y < 1.22) & ((np.abs(x - 0.02) > 0.05) | (np.abs(z) < 0.4)) & (np.abs(z) > 0.1)
        o[v] = _s('#2a3036')
        o[(y > 0.92) & (y < 1.20) & (np.abs(z) < 0.50) & (np.abs(x) > 0.4)] = _s('#39434a')
        o[y < 0.30] = _s('#1c1a18')
        return o
    p = [(elipsoide((0, 0.62, 0), (1.62, 0.42, 0.72)), carro), (bloque((0, 0.60, 0), (1.35, 0.26, 0.62), 0, 0.2), carro), (elipsoide((-0.05, 0.98, 0), (0.92, 0.44, 0.60)), carro)]
    q = []
    for x in (-0.95, 0.95):
        for z in (-0.58, 0.58):
            q += [(lambda px, py, pz, x=x, z=z: np.maximum(np.hypot(px - x, py - 0.28) - 0.28, np.abs(pz - z) - 0.09),
                   lambda px, py, pz, *_, x=x: np.where((np.hypot(px - x, py - 0.28) < 0.16)[:, None], _s('#c9c4b6'), _s('#1a1816')))]
    for z in (-0.46, 0.46):
        q.append((elipsoide((1.50, 0.66, z), (0.08, 0.10, 0.10)), _s('#f0ead8')))
    return [Obj(p, 0.10, (pos, 2.0), 0.4, 40, pos=pos, giro=giro), Obj(q, 0, (pos, 2.0), 0.2, 20, pos=pos, giro=giro)]


@celda('foto_barrio')
def _barrio(w, h, rng):
    def calle(x, y, z, *_):
        o = _lleno('#8f867a', x) * (1 + 0.10 * nmundo(x, z, 1.0) + 0.06 * nmundo(x, z, 0.3))[:, None]
        o[np.abs(x) > 2.6] *= 1.25
        return o

    def casa(cal, zoc, paso, x0):
        def g(x, y, z, nx, ny, nz):
            o = _lleno(cal, x) * (1 + 0.06 * nmundo(z, y, 1.4))[:, None]
            lat = np.abs(nx) > 0.6
            u = (z + x0) % paso - paso / 2
            pl = np.floor(y / 3.1)
            v = y - pl * 3.1
            hueco = lat & (np.abs(u) < 0.48) & np.where(pl == 0, v < 2.25, (v > 0.35) & (v < 2.3))
            marco_ = lat & (np.abs(u) < 0.62) & np.where(pl == 0, v < 2.4, (v > 0.22) & (v < 2.45))
            o[lat & (y < 0.75)] = _s(zoc)
            o[marco_] = _s('#ddd4c0')
            o[hueco] = _s('#4a4038')
            o[hueco & ((y * 18 % 1) < 0.5)] *= 1.45
            return o
        return g
    ob = [Obj([(suelo(), calle)])]
    z = 2.0
    for k in range(5):
        L = rng.uniform(5, 7)
        for s in (-1, 1):
            H_ = rng.uniform(5.6, 9.2)
            ob.append(Obj([(bloque((s * 6.6, H_ / 2, z - L / 2), (2.9, H_ / 2, L / 2)), casa(('#e2d6bd', '#cfc3ae', '#d9c4a4', '#bfb39c')[rng.integers(4)], '#86796a', L / 2, -z)),
                           (bloque((s * 6.6, H_ + 0.08, z - L / 2), (3.1, 0.10, L / 2)), _s('#8a7560')),
                           (bloque((s * 3.5, 3.38, z - L * 0.25), (0.42, 0.05, 0.75)), _s('#a59a88')), (bloque((s * 3.12, 3.8, z - L * 0.25), (0.02, 0.42, 0.75)), _s('#4a443c'))], 0, None))
        z -= L
    ob.append(Obj([(bloque((0.5, 4, z - 3), (5, 5, 2)), casa('#d6cab2', '#86796a', 2.4, 0))]))
    ob += _coche((1.65, 0, -5.2), 1.45)
    ob += [persona((-2.35, 0, -2.2), 1.1, 1.58, '#3a3a40', falda=('#3a3a40', 0.25, 0.30), peinado='moño', pose='manos'), persona((-2.05, 0, -3.1), 0.5, 1.68, '#d6d0c0', '#5a5348', peinado='gorra', pelo='#4a443a', pose='jarras'),
           persona((-0.55, 0, -4.1), 0.2, 1.22, '#c9c2b0', '#6a6256', peinado='corto', pose='pie'), persona((-1.0, 0, -4.5), -0.3, 1.12, '#8a5a4a', falda=('#c9bfa8', 0.40, 0.26), piel='#cfa084', peinado='melena', pose='pie'),
           persona((-2.4, 0, -8.5), 0.9, 1.7, '#6a6458', '#3f3a34', pose='pie')]
    c, _, _ = fotografia(ob, w * 4, h * 4, (0.25, 1.62, 2.6), (-0.25, 1.75, -6), 46, sol=(0.55, 0.78, 0.25), luz=(3.0,) * 3, cielo=(1.05,) * 3, fondo=_cielo_foto('#f0ece2', '#d9d6cc'), tmax=70,
                         niebla=0.006, cniebla=(0.62, 0.60, 0.56), oa=0.3)
    a = foto_vieja(c, w, h, rng, 6, 'sepia', 1.05, 0.4, contraste=1.3)
    d = Dib(w, h, a)
    d.txt(w - 11, h - 12, 'Calle del Sol, 1961', 'sigloi', 8, (240, 230, 205), 'rm')
    return d.a()


@celda('foto_abuelos')
def _abuelos(w, h, rng):
    def punto(x, y, z, o):
        return o * (1 + 0.10 * np.sin(y * 420))[:, None]
    el = persona((-0.29, 0, 0), 0.12, 1.70, '#5a544a', '#3a3630', camisa='#d9d4c6', piel='#bd8f74', pelo='#b9b4a8', peinado='calvo', pose='sentado', dibujo=punto, ancho=1.08)
    ella = persona((0.30, 0, 0.03), -0.12, 1.60, '#222024', falda=('#222024', 0.1, 0.3), piel='#cda48a', pelo='#6f6a64', peinado='moño', pose='sentado', ancho=1.10)
    pz = [(bloque((s, 0.46, -0.10), (0.24, 0.03, 0.24), 0, 0.01), _s('#6b4a30')) for s in (-0.29, 0.30)]
    pz += [(bloque((s + q, 0.80, -0.32), (0.018, 0.36, 0.018)), _s('#6b4a30')) for s in (-0.29, 0.30) for q in (-0.2, 0.2)]
    bas = [(capsula((-0.40, 0.02, 0.55), (-0.31, 0.68, 0.34), 0.012), _s('#4a3020')), (capsula((-0.31, 0.68, 0.34), (-0.23, 0.68, 0.34), 0.014), _s('#4a3020'))]

    def pared(x, y, z, *_):
        o = _lleno('#e0d8c4', x) * (1 + 0.07 * nmundo(x, y, 0.8))[:, None]
        o[(np.abs(x - 0.02) < 0.50) & (y < 2.15)] = _s('#5c4a38')
        o[(np.abs(x - 0.02) < 0.012) & (y < 2.15)] = _s('#2c221a')
        o[(y < 0.6) & (np.abs(x - 0.02) >= 0.50)] = _s('#8e8778')
        return o
    ma = [(elipsoide((1.02 + rng.normal(0, 0.13), 0.55 + rng.normal(0, 0.14), -0.35 + rng.normal(0, 0.08)), (0.085, 0.06, 0.085)), _s('#5d6b4a') * rng.uniform(0.6, 1.4)) for _ in range(16)]
    ma.append((torno((1.02, 0, -0.35), [(0, 0.13), (0.34, 0.19), (0.38, 0.20)]), _s('#a86a48')))
    ob = [Obj([(suelo(), _telon(suelo_='#9a8c78'))]), el, ella, Obj(pz), Obj(bas), Obj([(bloque((0, 1.5, -0.9), (4, 1.6, 0.1)), pared)]), Obj(ma, 0.02, ((1.02, 0.45, -0.35), 0.62))]
    c, _, _ = fotografia(ob, w * 4, h * 4, (0.05, 1.18, 3.3), (0.03, 0.78, 0), 32, sol=(-0.6, 0.75, 0.55), luz=(3.0,) * 3, cielo=(0.5,) * 3, tmax=12)
    return foto_vieja(c, w, h, rng, 6, 'gris', 1.12, 0.6, contraste=1.15)


# ------------------------------------------------------------------------------------------------ carteles e impresos
def _impreso(a, rng, papel='#e9dfc8', xs=(0.5,), ys=(0.5,), viejo=0.25, roce=0.6, tono='#d8bd86', doblez=0.06, umbral=2.2):
    """Tinta de imprenta sobre papel, con pliegues y uso."""
    h, w = a.shape[:2]
    a = mezcla(a, f(papel), suave(ruido(h, w, 2.2, rng, 1) + 0.35 * ruido(h, w, 60, rng, 2), 1.7, 3.2) * 0.35)      # tinta que no cubre
    a = rozaduras(a, rng, papel, roce * 0.8, 7, umbral + 0.55, borde=6)
    a = dobleces(a, rng, xs, ys, doblez, papel, 0.9)
    a = solera(a, rng, tono, viejo, 0.8, 0.5, 150)
    return a * (1 + ruido(h, w, 200, rng, 2) * 0.02)[..., None]


def _pin(d, w, h, rng, modo='celo'):
    if modo == 'celo':
        for x, y, g in ((9, 5, -42), (w - 9, 5, 40), (9, h - 5, 38), (w - 9, h - 5, -44)):
            celo(d, x + rng.normal(0, 1), y + rng.normal(0, 1), 26, 9, g + rng.normal(0, 5))
    else:
        for x, y in ((6, 6), (w - 6, 6), (6, h - 6), (w - 6, h - 6)):
            chincheta(d, x, y, ('#b03a2e', '#c9a53a', '#3c6a8c', '#5a7a4a')[rng.integers(4)], 2.6)


@celda('cartel_verbena')
def _verbena(w, h, rng):
    d = Dib(w, h, degradado(h * SS, w * SS, '#1d2f55', '#c4694a', exp=1.7))
    for _ in range(90):
        x, y, r = rng.random() * w, rng.random() * h * 0.5, rng.uniform(0.25, 0.8)
        d.elipse(x, y, r, r, (250, 236, 200, int(rng.uniform(90, 230))))
    for r, al in ((44, 26), (37, 34)):
        d.elipse(196, 150, r, r, (246, 222, 160, al))
    d.elipse(196, 150, 28, 28, '#f3e0ac')
    for x, y, r in ((186, 143, 5), (203, 157, 7), (192, 162, 3.4), (206, 140, 3)):
        d.elipse(x, y, r, r, (222, 198, 138, 150))
    x, k = -8, 0                                                                    # tejados del barrio, en tres planos
    for base, col, ven, am in ((222, '#6a4a5e', None, 26), (238, '#43304c', '#f0b95a', 30), (258, '#241c30', '#f6cf74', 22)):
        x = -10 - 7 * (k % 2)
        while x < w + 10:
            an, al = rng.uniform(26, 44), rng.uniform(0, am)
            y = base - al
            d.rect(x, y, x + an + 0.6, h, col)
            if rng.random() < 0.6:
                d.poli([(x - 1.5, y), (x + an / 2, y - an * 0.24), (x + an + 2, y)], col)
            else:
                d.rect(x + an * 0.2, y - 5, x + an * 0.32, y, col)
            if ven:
                for i in range(int(an // 11)):
                    for j in range(2):
                        if rng.random() < 0.6:
                            d.rect(x + 4 + i * 11, y + 7 + j * 14, x + 8.4 + i * 11, y + 14 + j * 14, ven)
            x += an
        k += 1
        if k == 2:
            d.poli([(60, 226), (60, 176), (69, 158), (78, 176), (78, 226)], '#43304c')       # campanario
            d.elipse(69, 184, 3.4, 5, '#f0b95a')
            d.linea([(69, 158), (69, 149)], '#43304c', 1.1)
            d.linea([(66, 152.5), (72, 152.5)], '#43304c', 1.1)
    lz = np.exp(-(((malla(h * SS, w * SS)[0] / SS - 121) / 44) ** 2 + ((malla(h * SS, w * SS)[1] / SS - 250) / 36) ** 2))      # la plaza encendida
    d = Dib(w, h, mezcla(d.a(), f('#e8a14e'), lz * 0.85))
    # farolillos
    for (x0, y0), (x1, y1), hu, n in (((-6, 72), (w + 6, 58), 30, 7), ((-6, 96), (w + 6, 112), 26, 6)):
        g = lambda t: (x0 + (x1 - x0) * t, y0 + (y1 - y0) * t + 4 * hu * t * (1 - t))
        d.linea([g(t) for t in np.linspace(0, 1, 40)], '#e8dcb8', 0.8)
        for i in range(n):
            x, y = g((i + 0.6) / (n + 0.2))
            c = ('#d8483a', '#e9b13c', '#3f8f86', '#e27a34', '#d9d0b4')[(i + n) % 5]
            q = rgb(c)
            for r, al in ((17, 22), (13, 34)):
                d.elipse(x, y + 10, r, r, q + (al,))
            d.elipse(x, y + 10, 8.2, 9.2, c)
            for t in (-0.55, 0, 0.55):
                d.arco(x, y + 10, 8.2 * abs(t) + 0.4, 9.2, 0, 360, tuple(int(v * 0.78) for v in q), 0.5)
            d.elipse(x - 1.4, y + 10, 3.2, 4.6, tuple(min(255, int(v * 0.55 + 125)) for v in q) + (120,))
            d.rect(x - 3, y, x + 3, y + 1.9, '#2a2230')
            d.rect(x - 3, y + 18.2, x + 3, y + 20, '#2a2230')
    # la pareja que baila (silueta)
    s = '#17121f'
    d.elipse(119, 214, 5.2, 6.4, s).elipse(134, 210, 5.4, 6.6, s)
    d.elipse(116.5, 208.5, 4.4, 3.6, s)
    d.poli([(114, 221), (124, 220), (126, 240), (113, 241)], s)
    d.poli([(114, 238), (126, 238), (139, 281), (124, 288), (94, 283)], s)
    d.poli([(129, 217), (141, 217), (142, 244), (130, 244)], s)
    d.poli([(130, 242), (142, 242), (147, 288), (141, 288), (136, 256), (131, 288), (125, 288)], s)
    d.linea([(122, 222), (111, 208), (101, 197)], s, 3.6).linea([(133, 220), (116, 212), (101, 197)], s, 3.4).linea([(139, 220), (134, 234), (122, 233)], s, 4)
    d.rect(0, 286, w, h, '#241c30')
    d.poli([(0, 286), (w, 280), (w, 292), (0, 292)], '#241c30')
    d.txt(w / 2, 30, 'VERBENA', 'gorda', 47, '#f3dfa8', ancho=222, borde='#8f2f2a', gb=1.0)
    d.txt(w / 2, 56, 'de la Calle del Sol', 'script', 26, '#f6ead0', ancho=200)
    d.txt(w / 2, 303, '14 · 15 · 16 DE AGOSTO', 'estrecha', 23, '#f0b95a', ancho=226)
    d.linea([(22, 317), (w - 22, 317)], '#c4694a', 0.9)
    for i, t in enumerate(('Orquesta LOS PÁJAROS DEL SUR', 'Concurso de paellas · Baile del farol', 'Chocolatada y cucañas para los pequeños')):
        d.txt(w / 2, 328 + i * 13, t, 'estrechar' if i else 'estrecha', 12, '#f0e3c8', ancho=220)
    d.txt(w / 2, 373, 'Asociación de Vecinos · Entrada libre', 'goticar', 9, '#c9b48e', ancho=210)
    a = _impreso(d.a(), rng, '#eadfc6', (0.5,), (0.34, 0.67), 0.22, 0.65)
    d = Dib(w, h, a)
    _pin(d, w, h, rng)
    return d.a()


@celda('cartel_flamenco')
def _flamenco(w, h, rng):
    d = Dib(w, h, '#a8261e')
    d.im = img(degradado(h * SS, w * SS, '#b23222', '#7a1a18'))
    d = Dib(w, h, d.a())
    # abanico abierto con lunares y encaje, varillas de madera
    cx, cy, R, a0, a1 = 128, 246, 118, 192, 348
    n = 22
    for i in range(n):
        t0, t1 = [math.radians(a0 + (a1 - a0) * q / n) for q in (i, i + 1)]
        tm = (t0 + t1) / 2
        P = lambda r, t: (cx + math.cos(t) * r, cy + math.sin(t) * r)
        d.poli([P(R * 0.50, t0), P(R, t0), P(R * 1.025, tm), P(R, t1), P(R * 0.50, t1)], '#1c1518' if i % 2 else '#2a1f22')
        d.linea([P(6, tm), P(R * 0.51, tm)], '#c99a58' if i % 2 else '#a97a40', 2.7, False)
        for r in (0.17, 0.26, 0.35, 0.44):
            d.elipse(*P(R * r, tm), 0.7, 0.7, '#5a3418')
        for r, o in ((0.62, 0), (0.75, 1), (0.88, 0)):
            if i % 2 == o:
                d.elipse(*P(R * r, tm), 3.5, 3.5, '#e9dcc0')
        d.elipse(*P(R * 1.005, tm), 5.2, 5.2, None, '#e9dcc0', 0.9)
        d.elipse(*P(R * 0.965, tm), 1.1, 1.1, '#e9dcc0')
    d.elipse(cx, cy, 5, 5, '#d8b878').elipse(cx, cy, 2, 2, '#5a3418')
    # guitarra en diagonal por delante
    g = Dib(w, h, 0, 'L')
    M = Dib(w, h, '#000000')
    c = '#c98a48'
    M.elipse(128, 268, 43, 37, c).elipse(128, 219, 33, 29, c).rect(103, 225, 153, 262, c)
    M.elipse(128, 268, 40, 34, None, '#7a4a22', 0.8).elipse(128, 219, 30, 26, None, '#7a4a22', 0.8).rect(105, 226, 151, 260, c)
    for k in range(26):
        M.linea([(88 + k * 3.2, 188), (88 + k * 3.2 + rng.normal(0, 0.6), 306)], (120, 70, 30, 40), 0.6)
    M.elipse(128, 236, 14.5, 14.5, '#8a5a2c').elipse(128, 236, 12.5, 12.5, None, '#e6d2a0', 0.7).elipse(128, 236, 10.6, 10.6, '#1a1210')
    M.rect(121, 128, 135, 226, '#3a2418').rect(112, 282, 144, 288, '#3a2418').rect(119, 283, 137, 285, '#e6d8b8')
    for k in range(13):
        yk = 226 - 98 * (1 - 0.944 ** (k * 1.55)) / (1 - 0.944 ** 19)
        M.linea([(121, yk), (135, yk)], '#c9b98a', 0.6, False)
    M.poli([(119, 128), (137, 128), (140, 100), (134, 96), (122, 96), (116, 100)], '#4a2c1a')
    for k in range(3):
        M.rect(111, 103 + k * 8, 116, 107 + k * 8, '#e6d8b8').rect(140, 103 + k * 8, 145, 107 + k * 8, '#e6d8b8')
    for k in range(6):
        M.linea([(122.2 + k * 2.3, 126), (121.4 + k * 2.65, 284)], (240, 230, 205, 210), 0.35, False)
    g.elipse(128, 268, 43, 37, 255).elipse(128, 219, 33, 29, 255).rect(103, 225, 153, 262, 255).rect(121, 126, 135, 228, 255)
    g.poli([(119, 128), (137, 128), (140, 100), (134, 96), (122, 96), (116, 100)], 255)
    for k in range(3):
        g.rect(111, 103 + k * 8, 116, 107 + k * 8, 255).rect(140, 103 + k * 8, 145, 107 + k * 8, 255)
    gi, ma = M.im.rotate(-27, Image.BICUBIC, center=(128 * SS, 236 * SS)), g.im.rotate(-27, Image.BICUBIC, center=(128 * SS, 236 * SS))
    a = sombra(d.a(), arr(ma), 10, 14, 7, 0.5)
    d = Dib(w, h, a)
    d.im.paste(gi, (0, 0), ma)
    d = Dib(w, h, arr(d.im))
    for x, y, r in ((52, 262, 17), (72, 276, 12)):                                    # claveles
        for k in range(46):
            t, q = rng.random() * 6.28, rng.random() ** 0.6
            v = 1 - 0.55 * q * rng.random()
            p = (x + math.cos(t) * r * q, y + math.sin(t) * r * q * 0.9)
            d.elipse(p[0], p[1], r * 0.24, r * 0.15, tuple(int(c * v) for c in (222, 62, 48)))
        d.linea([(x + 2, y + r * 0.7), (x + 12, y + r * 1.9)], '#3f5a35', 2)
    d.rect(0, 0, w, 84, '#1c1518')
    d.txt(w / 2, 27, 'NOCHE', 'didona', 46, '#ead9b4', ancho=170, entre=5)
    d.txt(w / 2, 62, 'FLAMENCA', 'didona', 40, '#d8432f', ancho=222, entre=2)
    d.rect(0, 84, w, 86, '#d8a04a')
    d.rect(0, 306, w, h, '#1c1518').rect(0, 304.4, w, 306, '#d8a04a')
    d.txt(w / 2, 318, 'CANTE · TOQUE · BAILE', 'gotica', 13, '#d8a04a', ancho=210, entre=1)
    d.txt(w / 2, 334, 'La Niña del Aljibe · Juanele Tarantas', 'serifi', 13, '#ead9b4', ancho=226)
    d.txt(w / 2, 348, 'y el cuadro de baile de Soledad Maroto', 'serifi', 12, '#ead9b4', ancho=226)
    d.txt(12, 369, 'VIERNES 8 DE AGOSTO', 'estrecha', 14, '#d8432f', 'lm', 116)
    d.txt(w - 12, 365, 'Peña El Candil', 'serif', 11.5, '#ead9b4', 'rm', 104)
    d.txt(w - 12, 376, '22:30 h · 10 € con copa', 'estrechar', 9.5, '#c9b48e', 'rm', 104)
    a = _impreso(d.a(), rng, '#e8dcc4', (0.5,), (0.5,), 0.16, 0.6, umbral=2.0)
    d = Dib(w, h, a)
    _pin(d, w, h, rng, 'chinche')
    return d.a()


@celda('cartel_partido')
def _partido(w, h, rng):
    d = Dib(w, h, '#e8dcc0')
    d.rect(0, 0, w, 92, '#1f3f6a')
    d.txt(w / 2, 20, 'CAMPO MUNICIPAL «EL SALADAR»', 'estrecha', 14, '#e8dcc0', ancho=226, entre=0.5)
    d.txt(w / 2, 47, 'FÚTBOL', 'cond', 48, '#e9b93c', ancho=170, estira=1.12)
    d.txt(w / 2, 79, 'DOMINGO 17 · A LAS 12 DE LA MAÑANA', 'estrecha', 13.5, '#e8dcc0', ancho=230)
    # estampa a dos tintas: portero al vuelo y balón
    iw, ih = w, 134

    def campo(x, y, z, *_):
        o = _lleno('#7f9460', x) * (1 + 0.18 * nmundo(x, z, 0.8))[:, None]
        o[np.abs(z + 1.2) < 0.06] = _s('#efe8d4')
        return o
    p = persona((0, 0, 0), 0.0, 1.8, '#c9502f', '#26282c', piel='#d2a184', media='#c9502f', peinado='corto', pose='pie')
    base = p.p

    def tumba(q):                                                                      # lo acuesta en el aire
        t = math.radians(62)
        co, si = math.cos(t), math.sin(t)
        return lambda x, y, z: q((x + 0.45) * co + (y - 1.25) * si, -(x + 0.45) * si + (y - 1.25) * co + 0.95, z)
    br = [(capsula((0.19, 1.40, 0), (0.34, 1.98, 0.02), 0.055, 0.036), _s('#c9502f')), (capsula((-0.19, 1.40, 0), (0.10, 2.02, 0.05), 0.055, 0.036), _s('#c9502f')),
          (elipsoide((0.36, 2.06, 0.02), (0.06, 0.07, 0.05)), _s('#e6dcc4')), (elipsoide((0.12, 2.10, 0.05), (0.06, 0.07, 0.05)), _s('#e6dcc4'))]
    por = Obj([(tumba(q), c if not callable(c) else (lambda x, y, z, nx, ny, nz: _lleno('#c9502f', x)) if i < 3 else _s('#cf9c7e')) for i, (q, c) in enumerate(base) if i not in (4, 5, 10, 11)] + [(tumba(q), c) for q, c in br],
              0.035, ((-0.4, 1.2, 0), 1.5))
    bal = Obj([(elipsoide((-1.62, 2.02, 0.05), (0.15,) * 3), lambda x, y, z, *_: np.where(((np.abs((x * 3 + y * 5) % 0.45 - 0.22) < 0.03) | (np.abs((y * 4 - x * 4) % 0.5 - 0.25) < 0.03))[:, None], _s('#4a2f1c'), _s('#b8793f')))])
    red = lambda dx, dy, dz: np.where(((np.abs((dx * 26 + dy * 26) % 1 - 0.5) > 0.45) | (np.abs((dx * 26 - dy * 26) % 1 - 0.5) > 0.45))[:, None], _s('#e8e0cc'), _s('#7ea0b4') * (1 - 0.35 * dy)[:, None])
    palo = Obj([(capsula((1.75, 0, -0.5), (1.75, 2.45, -0.5), 0.06), _s('#f0e8d6')), (capsula((-6, 2.45, -0.5), (1.75, 2.45, -0.5), 0.06), _s('#f0e8d6'))])
    c, _, _ = fotografia([Obj([(suelo(), campo)]), por, bal, palo], iw * 4, ih * 4, (-0.1, 1.1, 5.6), (-0.1, 1.36, 0), 27, sol=(-0.5, 0.8, 0.5), fondo=red, tmax=40)
    g = revela(c, 1.1)
    L = np.clip((g @ np.array([0.3, 0.59, 0.11], F32) - 0.12) * 1.25, 0, 1)
    x, y = malla(ih * 4, iw * 4)
    tr = 0.5 + 0.25 * (np.sin((x + y) * 0.62) + np.sin((x - y) * 0.62))                    # trama de puntos
    tinta = suave(tr - L, -0.12, 0.12)
    e = f('#e8dcc0') * (0.55 + 0.45 * np.clip(g / (L[..., None] + 0.25), 0, 1.3))
    e = mezcla(np.clip(e, 0, 1), f('#1b2c44'), tinta * 0.88)
    d.im.paste(img(e), (0, 92 * SS))
    d = Dib(w, h, arr(d.im))
    d.rect(0, 226, w, 229, '#c9402e')
    d.txt(w / 2, 246, 'C. D. ROMPEOLAS', 'estrecha', 33, '#1f3f6a', ancho=232)
    d.elipse(w / 2, 268, 11, 9, '#c9402e').txt(w / 2, 268, 'vs', 'serifi', 14, '#e8dcc0')
    d.linea([(18, 268), (110, 268)], '#1f3f6a', 0.9).linea([(146, 268), (w - 18, 268)], '#1f3f6a', 0.9)
    d.txt(w / 2, 291, 'U. D. VALDELOMAR', 'estrecha', 30, '#c9402e', ancho=232)
    d.rect(0, 310, w, 338, '#1f3f6a')
    d.txt(w / 2, 324, 'PRIMERA REGIONAL · 27ª JORNADA', 'estrecha', 14, '#e9b93c', ancho=226)
    d.txt(16, 351, 'General 5 €', 'serif', 12, '#26282c', 'lm').txt(w - 16, 351, 'Jubilados y niños, gratis', 'serif', 12, '#26282c', 'rm', 132)
    d.txt(w / 2, 369, '¡TODOS CON EL EQUIPO DEL BARRIO!', 'estrecha', 14, '#c9402e', ancho=226)
    a = _impreso(d.a(), rng, '#efe6d0', (), (0.31, 0.66), 0.30, 0.7, umbral=1.9)
    d = Dib(w, h, a)
    _pin(d, w, h, rng)
    return d.a()


@celda('calendario')
def _calendario(w, h, rng):
    d = Dib(w, h, '#e9e3d2')
    # estampa: cala con pinos
    iw, ih = w - 12, 104

    def piso(x, y, z, *_):
        o = _lleno('#3f8a96', x) * (1 + 0.12 * nmundo(x * 0.4, z, 2))[:, None]
        o = mezcla(o, _s('#7fc0b4'), suave(z, -9, -2))
        o = mezcla(o, _s('#dcc79a'), suave(z + 0.8 * np.sin(x * 0.5), -1.6, -1.2))
        return o
    roca = lambda x, y, z, *_: mezcla(_lleno('#b39a74', x) * (1 + 0.22 * nmundo(x, y * 2 + z, 1.2))[:, None], _s('#5a6f3c') * (1 + 0.3 * nmundo(x, z, 0.8))[:, None], suave(y + 0.5 * nmundo(x, z, 1.5), 1.6, 2.4))
    ob = [Obj([(suelo(), piso)]), Obj([(elipsoide((-7, 0, -9), (4.6, 3.6, 5)), roca), (elipsoide((8, 0, -14), (5.5, 4.4, 6)), roca), (elipsoide((-4.0, 0, -13), (2, 1.6, 2)), roca)], 0.8), _barca((1.4, 0.0, -5.2), 0.5, '#e6e0cf', '#b8452e', esc=0.7),
          _arbol(-3.6, -3.4, 1.3, 2.2, '#46602f')]
    c, _, _ = fotografia(ob, iw * 4, ih * 4, (0, 2.3, 4.5), (0.2, 1.2, -8), 42, sol=(-0.5, 0.75, 0.4), fondo=_cielo_foto('#dfe8e6', '#5d9ccb'), tmax=80)
    d.im.paste(img(revela(c, 1.1)), (6 * SS, 17 * SS))
    d = Dib(w, h, arr(d.im))
    d.rect(0, 0, w, 9, '#8a8478')
    for k in range(24):
        d.elipse(6 + k * 7.1, 6.5, 1.5, 1.5, '#3a3630').linea([(6 + k * 7.1, 1), (6 + k * 7.1, 7)], '#c9c5ba', 1.0)
    d.txt(w / 2, 131, 'FERRETERÍA EL CLAVO', 'estrecha', 14.5, '#1f3c66', ancho=162)
    d.txt(w / 2, 142.5, 'Llaves al momento · Pintura · Calle del Pozo, 4', 'estrechar', 7.6, '#4a4640', ancho=160)
    d.rect(6, 149, w - 6, 166, '#a8322a')
    d.txt(12, 157.8, 'AGOSTO', 'estrecha', 14, '#efe8d6', 'lm').txt(w - 12, 157.8, '2025', 'estrecha', 14, '#efe8d6', 'rm')
    for i, t in enumerate('LMXJVSD'):
        d.txt(17.5 + i * 23.5, 174, t, 'sansb', 8.5, '#a8322a' if i == 6 else '#4a4640')
    d.linea([(8, 180), (w - 8, 180)], '#8a8478', 0.6)
    cruz = Dib(w, h, 0, 'L')
    for dia in range(1, 32):                                                            # agosto de 2025 empieza en viernes
        q = dia + 3
        x, y = 17.5 + (q % 7) * 23.5, 190 + (q // 7) * 16.2
        d.txt(x, y, str(dia), 'sansb', 12, '#a8322a' if q % 7 == 6 or dia == 15 else '#2c2a28')
        if dia < 13:
            cruz.linea([(x - 6 + rng.normal(0, 1), y - 5), (x + 6, y + 5 + rng.normal(0, 1))], 255, 1.1).linea([(x + 6, y - 5 + rng.normal(0, 1)), (x - 6, y + 5)], 255, 1.1)
    cruz.arco(17.5 + 3 * 23.5, 190 + 2 * 16.2, 10.5, 8, 20, 395, 255, 1.3)
    a = rotulador(d.a(), cruz.a(), '#28407c', rng, 0.85)
    return solera(a, rng, '#dcc79a', 0.2, 0.7, 0.4, 150)


@celda('aviso_precios')
def _lista_precios(w, h, rng):
    d = Dib(w, h, '#e6dfcb')
    d.rect(3, 3, w - 3, h - 3, None, borde='#5a1e18', g=1.4)
    d.rect(5.6, 5.6, w - 5.6, h - 5.6, None, borde='#5a1e18', g=0.5)
    d.txt(w / 2, 16, 'CERVECERÍA LA PARRA', 'serif', 12.5, '#5a1e18', ancho=112)
    d.txt(w / 2, 26.5, 'LISTA DE PRECIOS', 'estrecha', 9, '#3a342c', ancho=100, entre=0.8)
    L = (('Café solo', '1,20'), ('Cortado', '1,30'), ('Con leche', '1,40'), ('Caña', '1,50'), ('Tercio', '2,20'), ('Vino de la casa', '1,60'), ('Vermut', '2,40'),
         ('Refresco', '2,00'), ('Agua', '1,20'), ('Tostada', '1,80'), ('Bocadillo', '4,50'), ('Carajillo', '1,90'))
    for i, (t, p) in enumerate(L):
        y = 38 + i * 9.6
        d.txt(11, y, t, 'estrecha', 9.6, '#2c2824', 'lm').txt(w - 11, y, p + ' €', 'estrecha', 9.6, '#2c2824', 'rm')
        x0 = 13 + fuente('estrecha', 9.6 * SS).getlength(t) / SS
        for k in range(int((w - 36 - x0) / 3)):
            d.elipse(x0 + k * 3, y + 2.6, 0.45, 0.45, '#6a6256')
    d.txt(w / 2, 157, 'IVA incluido · Terraza +10 %', 'estrechar', 7.6, '#5a5448', ancho=104)
    d.txt(w / 2, 166, 'Hay hojas de reclamaciones', 'estrechar', 7.6, '#5a5448', ancho=104)
    m = Dib(w, h, 0, 'L')
    m.linea([(95, 67.6), (119, 65.8)], 255, 1.2)
    mano(m, 91, 70, '1,60', 7.5, rng, 1.0, anc='r')
    a = rotulador(d.a(), m.a(), '#2a3a78', rng, 0.85)
    a = solera(a, rng, '#d2b273', 0.32, 0.9, 0.6, 100)
    return churretes(a, rng, 4, '#8a6a3a', 0.25, largo=0.3, ancho=7)


@celda('loteria')
def _loteria(w, h, rng):
    d = Dib(w, h, '#6a4a30')
    a = d.a() * (1 + 0.10 * ruido(h * SS, w * SS, 30, rng, 4, ax=6, ay=0.4))[..., None]
    d = Dib(w, h, a)

    def decimo(num, tinta, dib, c1, c2, sorteo):
        q = Dib(104, 56, '#e9e2cc')
        for k in range(38):                                                             # guilloche
            q.linea([(x, 28 + 26 * math.sin(x * 0.10 + k * 0.17) * math.sin(k * 0.4)) for x in range(0, 105, 4)], rgb(c1) + (70,), 0.35)
        q.rect(2, 2, 102, 54, None, borde=c1, g=0.8)
        q.rect(66, 5, 99, 51, c2)
        dib(q)
        q.txt(34, 9.5, 'LOTERÍA DE LA COSTA', 'serif', 7.6, tinta, ancho=60)
        q.rect(6, 15, 62, 32, '#f3eedd', borde=c1, g=0.5)
        q.txt(34, 24, num, 'mono', 17.5, '#1d1b1a', ancho=52)
        q.txt(6, 38.5, sorteo, 'estrecha', 6.6, tinta, 'lm', 56)
        q.txt(6, 46.5, 'Décimo · 6 €', 'estrechar', 6.4, '#3a342c', 'lm')
        for k in range(17):
            q.rect(40 + k * 1.35, 42, 40 + k * 1.35 + rng.uniform(0.3, 1.0), 50, '#26221e')
        return q
    faro = lambda q: (q.rect(66, 36, 99, 51, '#2f6a86'), q.poli([(78, 44), (79.6, 15), (85.4, 15), (87, 44)], '#ece4d2'), q.rect(78.9, 22, 86, 27, '#b8452e'), q.rect(78.4, 33, 86.6, 38, '#b8452e'),
                      q.rect(79, 10, 86, 15, '#e9c65a'), q.poli([(78, 10), (82.5, 6), (87, 10)], '#5a2a20'), q.poli([(86, 11), (99, 6), (99, 18), (86, 14)], (250, 230, 150, 120)))
    sol_ = lambda q: ([q.quesito(82, 34, 20, k * 24, k * 24 + 11, '#e9b13c') for k in range(15)], q.elipse(82, 34, 10, 10, '#f0cf6a'), q.rect(66, 40, 99, 51, '#3f7a8a'), q.linea([(68, 44), (97, 44)], '#cfe0d8', 0.7))
    pina = lambda q: ([q.elipse(82 + (k % 3 - 1) * 6, 22 + (k // 3) * 6, 3.6, 3.6, ('#6a3a6a', '#7f4a7c')[k % 2]) for k in range(12)], q.poli([(82, 18), (75, 9), (89, 9)], '#4f7a3c'))
    barco = lambda q: (q.rect(66, 34, 99, 51, '#2f6a86'), q.poli([(70, 34), (95, 34), (90, 40), (74, 40)], '#5a3424'), q.poli([(83, 32), (83, 10), (95, 32)], '#f0e8d4'), q.poli([(81, 32), (81, 14), (71, 32)], '#e0cda8'))
    datos = ((4, 4, -3, '27418', '#8a2a24', faro, '#8a2a24', '#a9c9cf', 'Sorteo del Faro · 14 ago'), (113, 6, 2.5, '05963', '#2c5a3a', sol_, '#2c5a3a', '#cfe0dc', 'Sorteo de Verano · 16 ago'),
             (7, 66, 2, '71204', '#5a3a6a', pina, '#5a3a6a', '#e0d6b8', 'Sorteo Vendimia · 23 ago'), (114, 67, -2, '38850', '#24507a', barco, '#24507a', '#bcd2d6', 'Sorteo del Mar · 30 ago'))
    for x, y, g, num, tin, dib, c1, c2, so in datos:
        q = decimo(num, tin, dib, c1, c2, so)
        q = Image.fromarray((np.clip(solera(q.a(), rng, '#dcc79a', 0.18, 0.6, 0.3, 80), 0, 1) * 255).astype(np.uint8))
        m = Image.new('L', q.size, 255).rotate(g, Image.BICUBIC, expand=True)
        q = q.rotate(g, Image.BICUBIC, expand=True)
        base = Image.new('L', d.im.size, 0)
        base.paste(m, (int(x * SS), int(y * SS)))
        d = Dib(w, h, sombra(d.a(), arr(base), 3, 5, 4, 0.55))
        d.im.paste(q, (int(x * SS), int(y * SS)), m)
        d = Dib(w, h, arr(d.im))
        celo(d, x + 52, y + 2, 20, 6, g + rng.normal(0, 6), (226, 214, 170, 130))
    return d.a()


@celda('periodico')
def _periodico(w, h, rng):
    d = Dib(w, h, '#d9d3c4')
    ti = '#24221f'
    d.txt(w / 2, 14, 'LA VOZ DEL ESPIGÓN', 'didona', 20, ti, ancho=162)
    d.linea([(6, 25.5), (w - 6, 25.5)], ti, 0.5)
    d.txt(7, 30, 'Miércoles 13 de agosto · Año LXII', 'libro', 6.6, ti, 'lm').txt(w - 7, 30, '1,80 €', 'libro', 6.6, ti, 'rm')
    d.linea([(6, 34.5), (w - 6, 34.5)], ti, 0.9)
    d.txt(w / 2, 47, 'Ordenan vaciar', 'didona', 23, ti, ancho=160)
    d.txt(w / 2, 67, 'el barrio del Sol', 'didona', 23, ti, ancho=160)
    d.txt(w / 2, 81, 'Los vecinos tienen hasta la tarde para salir con lo puesto', 'serifi', 7.4, '#3a3630', ancho=160)

    # foto de portada: la gente que se va con maletas
    iw, ih = 104, 72
    ob = [Obj([(suelo(), lambda x, y, z, *_: _lleno('#8a857c', x) * (1 + 0.1 * nmundo(x, z, 0.8))[:, None])])]
    for x, z, g, al, fa in ((-0.7, 0, 3.4, 1.72, None), (0.05, 0.4, 3.0, 1.62, ('#4a4650', 0.3, 0.28)), (0.65, -0.2, 3.3, 1.15, None), (1.4, -1.6, 2.9, 1.75, None), (-1.8, -1.9, 3.3, 1.66, ('#6a5a50', 0.3, 0.28))):
        ob.append(persona((x, 0, z), g, al, ('#3a3e48', '#a89c88', '#7a4038', '#5a5e52', '#c9c2b0')[len(ob) % 5], '#35322e', falda=fa, peinado='moño' if fa else 'corto', pose='pie'))
    ob.append(Obj([(bloque((-1.02, 0.42, 0), (0.09, 0.22, 0.30), 0.2, 0.02), _s('#6a4a32')), (bloque((0.40, 0.36, 0.42), (0.09, 0.18, 0.26), 0, 0.02), _s('#3a3a3e'))]))
    ca = lambda x, y, z, nx, ny, nz: np.where(((np.abs(nx) > 0.5) & (np.abs(z % 2.6 - 1.3) < 0.45) & (np.abs(y % 3 - 1.4) < 0.9))[:, None], _s('#3a3630'), _s('#c9bfa8'))
    ob += [Obj([(bloque((-4.6, 4, -10), (2, 4, 14)), ca), (bloque((5.0, 3.4, -10), (2, 3.4, 14)), ca)])]
    c, _, _ = fotografia(ob, iw * 4, ih * 4, (0, 1.6, 4.2), (0, 1.15, -2), 40, sol=(0.4, 0.7, 0.5), luz=(2.8,) * 3, cielo=(0.7,) * 3, fondo=_cielo_foto(), tmax=60, niebla=0.02)
    g = revela(c, 1.1) @ np.array([0.3, 0.59, 0.11], F32)
    g = np.clip(0.5 + (g - 0.5) * 1.25, 0, 1)
    d.im.paste(img(f(ti) * (1 - g)[..., None] + f('#d9d3c4') * g[..., None]), (7 * SS, 89 * SS))
    d = Dib(w, h, arr(d.im))
    d.txt(7, 165.5, 'Una familia deja la calle del Pozo, ayer.', 'serifi', 5.8, ti, 'lm')

    def col(x, y, an, al, tam=2.6):
        yy = y
        while yy < y + al:
            fin = rng.random() < 0.16
            xx = x
            tope = x + an * (rng.uniform(0.3, 0.8) if fin else 1)
            while xx < tope - 1:
                L = min(rng.uniform(2.2, 8.5), tope - xx)
                d.rect(xx, yy, xx + L, yy + tam * 0.44, (48, 45, 41, 190))
                xx += L + 1.0
            yy += tam
    col(115, 90, 54, 74)
    d.txt(7, 177, 'La lonja, sin subasta', 'serif', 8.6, ti, 'lm', 50).txt(63, 177, 'Cortes de luz', 'serif', 8.6, ti, 'lm', 50).txt(119, 177, 'El Rompeolas', 'serif', 8.6, ti, 'lm', 50)
    d.txt(119, 186, 'aplaza su estreno', 'serif', 7.4, ti, 'lm', 50)
    col(7, 184, 50, 26)
    col(63, 184, 50, 26)
    col(119, 192, 50, 18)
    d.linea([(60, 172), (60, 211)], ti, 0.3).linea([(116, 172), (116, 211)], ti, 0.3).linea([(6, 170.5), (w - 6, 170.5)], ti, 0.4)
    d.rect(6, 214, w - 6, h - 6, '#2c2a27')
    d.txt(12, 220.5, 'ALMACENES TORNAVIENTO', 'estrecha', 9.5, '#d9d3c4', 'lm').txt(12, 229, 'Liquidación total de mobiliario', 'estrechar', 6.8, '#d9d3c4', 'lm').txt(w - 12, 224.5, '−50 %', 'cond', 13, '#d9d3c4', 'rm')
    a = mezcla(d.a(), f('#d9d3c4'), suave(ruido(h * SS, w * SS, 2, rng, 1), 1.2, 3.2) * 0.35)
    a = dobleces(a, rng, (0.5,), (0.5,), 0.09, '#dcd6c6', 0.4, 22)
    a = a * (1 + 0.035 * ruido(h * SS, w * SS, 130, rng, 3))[..., None]
    return solera(a, rng, '#d9c08a', 0.24, 0.6, 0.6, 140)


@celda('revistas')
def _revistas(w, h, rng):
    """Dos portadas enteras, media celda cada una (se usan juntas en el revistero y sueltas sobre la mesa)."""
    cw, ch = 80, 106

    def plato_(x, y, z, *_):
        r = np.hypot(x, z)
        o = _lleno('#e9e4d6', x)
        o[(r > 0.118) & (r < 0.124)] = _s('#3f6a86')
        return o

    def bodega():
        ar = lambda x, y, z, *_: _lleno('#d9a03c', x) * (1 + 0.28 * nmundo(x, z, 0.012))[:, None]
        ob = [Obj([(suelo(), liso('#8f3a2c', 0.06, 0.1))]), Obj([(torno((0, 0, 0), [(0, 0.07), (0.008, 0.10), (0.016, 0.135), (0.020, 0.135)]), plato_)]), Obj([(elipsoide((0, 0.012, 0), (0.095, 0.028, 0.095)), ar)])]
        for k in range(5):                                                              # mejillones abiertos, tiras de pimiento y guisantes
            t = k * 1.257 + 0.3
            x, z = math.cos(t) * 0.062, math.sin(t) * 0.062
            ob.append(Obj([(elipsoide((0, 0, 0), (0.021, 0.008, 0.011)), _s('#23202c')), (elipsoide((0.001, 0.0055, 0), (0.014, 0.005, 0.0065)), _s('#d08a3c'))], 0, None, 0.4, 20, pos=(x, 0.036, z), giro=-t))
            q = t + 0.63
            ob.append(Obj([(capsula((math.cos(q) * 0.024, 0.040, math.sin(q) * 0.024), (math.cos(q + 0.25) * 0.072, 0.033, math.sin(q + 0.25) * 0.072), 0.0048, 0.0036), _s('#b8342a'))], 0, None, 0.3, 20))
        for k in range(26):
            q, r_ = rng.random() * 6.283, 0.084 * math.sqrt(rng.random())
            ob.append(Obj([(elipsoide((math.cos(q) * r_, 0.012 + 0.028 * math.sqrt(max(0, 1 - (r_ / 0.095) ** 2)), math.sin(q) * r_), (0.0045,) * 3), _s('#6f9440'))], 0, None, 0.2, 20))
        c, _, _ = fotografia(ob, cw * 4, ch * 4, (0, 0.42, 0.20), (0, 0.0, 0.018), 42, sol=(-0.6, 0.6, -0.3), tmax=3, oa=0.03)
        return revela(c, 1.05)

    def playa():
        ob = [Obj([(suelo(), lambda x, y, z, *_: np.where((z < -6 + np.sin(x) * 0.4)[:, None], _s('#2f8a9a'), _s('#dcc493')) * (1 + 0.1 * nmundo(x, z, 1.5))[:, None])]), _barca((0.4, 0, -4), 0.7, '#e9e2d0', '#c9502f'), _arbol(-2.6, -5, 1.2, 2.0, '#4a6a33')]
        c, _, _ = fotografia(ob, cw * 4, ch * 4, (0, 2, 3), (0, 1.5, -6), 50, sol=(0.4, 0.7, 0.4), fondo=_cielo_foto('#dfe8e4', '#3f86bf'), tmax=60)
        return revela(c, 1.05)

    def portada(im, cab, col, lineas, tam=16, fu='didona', franja=None):
        d = Dib(cw, ch, im)
        if franja:
            d.rect(0, 0, cw, 20, franja)
        d.txt(cw / 2, 11, cab, fu, tam, col, ancho=cw - 7)
        if lineas and lineas[0][-1] == B:
            y = np.linspace(0, ch, ch * 4)[:, None]
            d = Dib(cw, ch, d.a() * (1 - 0.72 * suave(y, 66, 88))[..., None])
        elif lineas:
            d.rect(0, 71, cw, ch, '#e6dfcf')
        for x, y, t, f_, q, c in lineas:
            d.txt(x, y, t, f_, q, c, 'lm' if x < 40 else 'rm', cw - 8)
        d.rect(cw - 17, ch - 10, cw - 3, ch - 3, '#eeeae0')
        for k in range(9):
            d.rect(cw - 16 + k * 1.35, ch - 9, cw - 16 + k * 1.35 + rng.uniform(0.3, 0.9), ch - 4, '#24221f')
        a = d.a()
        y, x = np.mgrid[0:ch * 4, 0:cw * 4].astype(F32)
        a = a + (np.exp(-((x - y * 0.25 - cw * 1.6) / 40) ** 2) * 0.07)[..., None]
        a = a * (1 - 0.35 * np.exp(-x / 5))[..., None]
        return rozaduras(a, rng, '#e6e0d2', 0.6, 5, 2.4, borde=3)
    N, B = '#1f1d1c', '#f0ebde'
    d = Dib(w, h, '#3a3028')
    for k, p in enumerate((portada(bodega(), 'PUCHERO', B, [(4, 90, 'Arroces de costa', 'gordai', 8.6, B), (4, 99, '8 fondos paso a paso', 'estrecha', 6.6, B)], 19, 'gorda'),
                           portada(playa(), 'RUMBO SUR', B, [(4, 82, 'Calas a las que', 'estrecha', 9, B), (4, 91, 'solo se llega andando', 'estrecha', 8, B)], 17, 'gotica'))):
        d.im.paste(img(p).resize((w * SS // 2, h * SS), Image.LANCZOS), (k * w * SS // 2, 0))
    return d.a()


# ------------------------------------------------------------------------------------------------ pizarras, cerámica y pared del bar
def _pizarra(w, h, rng, c='#252b29'):
    """Pizarra usada: borrones de trapo y restos de lo que ponía ayer."""
    H, W = h * SS, w * SS
    a = np.zeros((H, W, 3), F32) + f(c)
    n = ruido(H, W, 160, rng, 4, ax=1.6) + 0.5 * ruido(H, W, 60, rng, 3, ax=3.0, ay=0.7)
    a = mezcla(a, f('#8d938c'), suave(n, -0.6, 2.8) * 0.34)
    fa = Dib(w, h, 0, 'L')
    for i in range(7):
        mano(fa, w * 0.10 + rng.normal(0, 6), h * (0.14 + 0.12 * i), ('Lentejas', 'Merluza', 'Flan casero', 'Judías', 'Pisto', 'Conejo', 'Arroz')[i], 12, rng, 1.4)
    m = desenfoca(np.roll(fa.a(), 9, 1), 5) + desenfoca(fa.a(), 3)
    a = mezcla(a, f('#c9ccc2'), np.clip(m * 0.16 * (1 + 0.4 * n), 0, 0.2))
    tr = Image.new('L', (W, H), 0)
    dd = ImageDraw.Draw(tr)
    for _ in range(26):                                                              # pasadas del trapo
        x, y = rng.random() * W, rng.random() * H
        L, t, an = rng.uniform(0.2, 0.6) * W, rng.normal(0, 0.5), rng.uniform(30, 80)
        dd.line([(x + L * q, y + math.sin(t) * L * q + 40 * math.sin(q * 3 + t)) for q in np.linspace(0, 1, 12)], fill=int(rng.uniform(30, 120)), width=int(an))
    b = desenfoca(arr(tr), 12) * (0.6 + 0.4 * ruido(H, W, 9, rng, 2, ax=6))
    return mezcla(a, f('#a9ada3'), np.clip(b * 0.22, 0, 0.3))


@celda('pizarra_menu')
def _menu(w, h, rng):
    a = _pizarra(w, h, rng, '#22272a')
    b, am, ro = Dib(w, h, 0, 'L'), Dib(w, h, 0, 'L'), Dib(w, h, 0, 'L')
    mano(am, w / 2, 40, 'MENÚ DEL DÍA', 25, rng, 3.0, anc='m', ancho=212, entre=2.4)
    am.linea([(30 + k * 4, 49 + 1.6 * math.sin(k * 0.9) + rng.normal(0, 0.3)) for k in range(50)], 255, 1.8)
    mano(b, w / 2, 66, 'miércoles 13', 10, rng, 1.3, anc='m')
    mano(ro, 16, 90, 'Primeros', 14, rng, 1.9)
    for i, t in enumerate(('Gazpacho', 'Lentejas con chorizo', 'Ensalada de la huerta')):
        mano(b, 28, 109 + i * 18.5, '- ' + t, 11.5, rng, 1.55, ancho=208)
    mano(ro, 16, 172, 'Segundos', 14, rng, 1.9)
    for i, t in enumerate(('Boquerones fritos', 'Pollo al ajillo', 'Tortilla de patatas')):
        mano(b, 28, 191 + i * 18.5, '- ' + t, 11.5, rng, 1.55, ancho=208)
    b.linea([(26, 206.5), (190, 204)], 255, 1.7)                                      # se acabó el pollo
    mano(ro, 196, 211, 'no hay', 9, rng, 1.3, sube=0.1)
    mano(b, 16, 256, 'Postre o café', 12, rng, 1.6)
    mano(b, 16, 274, 'Pan, vino y gaseosa', 11, rng, 1.5)
    mano(am, 128, 336, '12,50 €', 37, rng, 4.0, anc='m', ancho=170)
    am.arco(128, 319, 102, 33, 8, 372, 255, 1.7).arco(127, 320, 105, 30, 190, 420, 255, 1.3)
    mano(b, w - 14, 373, 'fuera de carta, preguntar', 8.5, rng, 1.1, anc='r')
    a = tiza(a, b.a(), '#e9e6da', rng)
    a = tiza(a, ro.a(), '#d98a78', rng)
    a = tiza(a, am.a(), '#e6cf80', rng)
    m = np.zeros((h * SS, w * SS), F32)                                               # una manga que pasó por encima
    m[:, :] = suave(ruido(h * SS, w * SS, 110, rng, 2), 1.3, 2.4)
    c = desenfoca(a, 9)
    return grano(mezcla(a, c, m * 0.75), rng, 0.012)


@celda('carta_tapas')
def _tapas(w, h, rng):
    a = _pizarra(w, h, rng, '#26352e')
    b, am, az, ro = [Dib(w, h, 0, 'L') for _ in range(4)]
    mano(am, w / 2, 44, 'TAPAS', 33, rng, 4.2, anc='m', entre=3.2)
    mano(b, w / 2, 62, 'La Parra', 12, rng, 1.4, anc='m')
    for s in (-1, 1):                                                                 # adorno a los lados
        cx = w / 2 + s * 100
        for k in range(3):
            r = 5 + k * 5
            am.arco(cx, 32, r, r * 0.8, 200 if s > 0 else 40, 420 if s > 0 else 300, 255, 1.3)
    L = (('Ensaladilla', '3,50'), ('Boquerones en vinagre', '4,00'), ('Patatas bravas', '3,80'), ('Croquetas de puchero', '4,50'), ('Calamares', '6,50'), ('Pulpo seco', '8,00'),
         ('Tortilla', '2,80'), ('Jamón con tomate', '7,50'), ('Berenjenas con miel', '4,20'), ('Sardinas a la plancha', '5,50'), ('Caracoles', '5,00'), ('Queso curado', '5,00'))
    for i, (t, p) in enumerate(L):
        y = 88 + i * 21.5
        mano(b, 15, y, t, 11.5, rng, 1.55, ancho=176)
        x0 = 20 + min(176, ancho_mano(t, 11.5))
        for k in range(int((w - 62 - x0) / 5.5)):
            b.elipse(x0 + k * 5.5 + rng.normal(0, 0.4), y - 1.5 + rng.normal(0, 0.4), 0.6, 0.6, 190)
        mano(am, w - 14, y, p, 11.5, rng, 1.7, anc='r')
    y = 88 + 10 * 21.5
    ro.linea([(12, y - 5), (120, y - 3.5), (276, y - 6)], 255, 1.8)
    mano(ro, 118, y - 1, 'agotados', 9, rng, 1.4, sube=0.05)
    mano(az, 18, 353, 'Pescaíto fresco los viernes', 12, rng, 1.7, ancho=196)
    mano(az, 18, 371, 'Se fía mañana', 10, rng, 1.4)
    p = [(222 + 24 * (1 - math.cos(t)) , 358 - 9.5 * math.sin(t)) for t in np.linspace(0, math.pi, 16)]    # un pez
    az.linea(p, 255, 1.6).linea([(x, 716 - y_) for x, y_ in p], 255, 1.6).linea([(268, 358), (280, 350), (277, 358), (280, 367), (268, 358)], 255, 1.5)
    az.elipse(231, 356, 1.4, 1.4, 255).arco(236, 358, 6, 8, -70, 70, 255, 1.2)
    for k in range(3):
        az.arco(244 + k * 7, 358, 4, 5, -60, 60, 200, 1.0)
    a = tiza(a, b.a(), '#e9e6da', rng)
    a = tiza(a, am.a(), '#e8c868', rng)
    a = tiza(a, az.a(), '#9cc3d0', rng)
    a = tiza(a, ro.a(), '#d9806c', rng)
    return grano(a, rng, 0.012)


def ilumina(a, alt, k=1.0, oc=0.6, r=8, luz=(0.55, 0.85)):
    """Da relieve con un mapa de altura: luz de arriba a la izquierda y sombra en los huecos."""
    gy, gx = np.gradient(alt)
    s = np.clip((gx * luz[0] + gy * luz[1]) * k, -0.6, 0.5)
    o = np.clip((desenfoca(alt, r) - alt), 0, 1) * oc
    a = a * (1 + np.minimum(s, 0) * 1.1)[..., None] * (1 - o)[..., None]
    return a + (np.maximum(s, 0) * 0.55)[..., None] * (1 - a)


def alturas(w, h, fn, r=1.5):
    return desenfoca(mascara(w, h, fn), r)


def tornillo(d, x, y, r=1.6, c='#b9b7ae', ang=None):
    d.elipse(x + 0.3, y + 0.5, r * 1.15, r * 1.15, (0, 0, 0, 110)).elipse(x, y, r, r, c)
    t = (x * 1.7 + y) % 3.1 if ang is None else ang
    d.linea([(x - math.cos(t) * r * 0.8, y - math.sin(t) * r * 0.8), (x + math.cos(t) * r * 0.8, y + math.sin(t) * r * 0.8)], '#4a4842', 0.55, False)


def _pol(cx, cy, r, t):
    return cx + math.cos(t) * r, cy + math.sin(t) * r


@celda('reloj')
def _reloj(w, h, rng):
    c = w / 2
    d = Dib(w, h, '#5a3a22')
    x, y = malla(h * SS, w * SS)
    a = d.a() * (1 + 0.12 * ruido(h * SS, w * SS, 60, rng, 4, ax=5, ay=0.5))[..., None]
    d = Dib(w, h, a)
    d.elipse(c, c, 93, 93, '#6b4527').elipse(c, c, 84, 84, '#b98a3e').elipse(c, c, 81, 81, '#e6dcc0')
    d.elipse(c, c, 74, 74, None, '#2a2622', 0.8).elipse(c, c, 68.5, 68.5, None, '#2a2622', 0.5)
    for k in range(60):
        t = k * math.pi / 30
        d.linea([_pol(c, c, 68.5, t), _pol(c, c, 74, t)], '#2a2622', 1.8 if k % 5 == 0 else 0.6, False)
    for k, n in enumerate(('XII', 'I', 'II', 'III', 'IIII', 'V', 'VI', 'VII', 'VIII', 'IX', 'X', 'XI')):
        X, Y = _pol(c, c, 57, k * math.pi / 6 - math.pi / 2)
        g = -k * 30
        d.txt(X, Y, n, 'romana', 19, '#2a2622', giro=g if 3 < k < 9 and False else g, estira=0.82)
    d.txt(c, c - 27, 'ROMPEOLAS', 'serif', 8.5, '#4a3a2a', entre=0.6)
    d.txt(c, c + 28, 'a cuerda · 8 días', 'serifi', 7, '#4a3a2a')
    for s in (-1, 1):
        d.elipse(c + s * 22, c + 14, 2.4, 2.4, '#b98a3e').elipse(c + s * 22, c + 14, 1.1, 1.1, '#1d1a18')
    m = Dib(w, h, 0, 'L')
    th, tm = (7 + 52 / 60) * math.pi / 6 - math.pi / 2, 52 * math.pi / 30 - math.pi / 2          # las 7:52 de la tarde
    for t, L, an in ((th, 41, 4.4), (tm, 62, 3.2)):
        u, v = (math.cos(t), math.sin(t)), (-math.sin(t), math.cos(t))
        P = lambda a_, b_: (c + u[0] * a_ + v[0] * b_, c + u[1] * a_ + v[1] * b_)
        m.poli([P(-9, -an * 0.35), P(L * 0.55, -an * 0.28), P(L * 0.72, -an), P(L, 0), P(L * 0.72, an), P(L * 0.55, an * 0.28), P(-9, an * 0.35)], 255)
    m.elipse(c, c, 4.4, 4.4, 255)
    a = sombra(d.a(), m.a(), 5, 7, 4, 0.4)
    a = mezcla(a, f('#1d1b1a'), m.a())
    d = Dib(w, h, a)
    d.elipse(c, c, 2.2, 2.2, '#c9a04a')
    r = np.hypot(x / SS - c, y / SS - c)
    alt = suave(r, 80, 86) * suave(-r, -96, -89) * 1.0
    a = ilumina(d.a(), desenfoca(alt, 3), 7, 0.4)
    esf = r < 81
    a = np.where(esf[..., None], solera(a, rng, '#d2b06a', 0.30, 0.8, 0, 90), a)
    a = a * (1 - 0.25 * np.exp(-np.abs(81 - r) / 3) * esf)[..., None]
    return a + (0.10 * suave(-(x + y) / SS + w * 0.86, 0, 18) * esf * (r > 30))[..., None]


def _ceramica(a, rng, w, h):
    """Vidriado: el color se junta en los bordes, brillo suelto, cascarillado y aro."""
    x, y = malla(h * SS, w * SS)
    r = np.hypot(x / SS - w / 2, y / SS - h / 2) / (w / 2)
    a = ondula(a, rng, 40, 1.8)
    a = a * (1 + 0.05 * ruido(h * SS, w * SS, 26, rng, 3))[..., None]
    alt = np.where(r < 0.60, 0, suave(r, 0.60, 0.70) * 0.5 + suave(r, 0.70, 0.97) * 0.5)
    a = ilumina(a, desenfoca(alt.astype(F32), 3), 14, 0.35, 14)
    b, _ = celdillas(h * SS, w * SS, 34, rng)
    a = a * (1 - 0.16 * np.exp(-(b / 0.9) ** 2))[..., None]
    a = a + (0.16 * np.exp(-(((x / SS - w * 0.33) / 13) ** 2 + ((y / SS - h * 0.24) / 7) ** 2)))[..., None]
    q = suave(ruido(h * SS, w * SS, 26, rng, 3) + (r > 0.95) * 0.9, 2.5, 2.8) * (r > 0.90) * (r < 1.0)
    return mezcla(a, f('#a8663f'), q)


@celda('plato_a', 'plato_b')
def _plato(w, h, rng, b=False):
    b = rng.random() < 0  # (la variante la decide el nombre: ver más abajo)
    return _plato_de(w, h, rng, b)


def _plato_de(w, h, rng, b):
    c = w / 2
    d = Dib(w, h, '#e6dfcd')
    az, ve, am, ma, ne = '#2c4f86', '#3f7a55', '#cf9a3a', '#7a3e24', '#26324a'
    if not b:                                                                        # azul de cobalto con un pájaro
        d.elipse(c, c, 71.6, 71.6, None, az, 3.4).elipse(c, c, 45, 45, None, az, 1.4).elipse(c, c, 42, 42, None, az, 0.6)
        for k in range(12):
            t = k * math.pi / 6
            p = _pol(c, c, 56, t)
            for j in range(5):
                q = t + (j - 2) * 0.62
                e = _pol(p[0], p[1], 8.6, q)
                d.linea([p, e], az, 3.2)
            d.elipse(p[0], p[1], 2.6, 2.6, '#e6dfcd').elipse(p[0], p[1], 1.4, 1.4, az)
            q = _pol(c, c, 57, t + math.pi / 12)
            d.elipse(q[0], q[1], 1.7, 1.7, az).elipse(*_pol(c, c, 65, t + math.pi / 12), 1.1, 1.1, az).elipse(*_pol(c, c, 50, t + math.pi / 12), 1.1, 1.1, az)
        d.poli([(50, 78), (56, 66), (68, 60), (80, 62), (88, 56), (95, 58), (99, 63), (93, 66), (91, 76), (82, 86), (66, 88), (52, 86), (36, 96), (40, 84)], az)
        d.elipse(92.6, 60.6, 1.3, 1.3, '#e6dfcd')
        for k in range(4):
            d.arco(66 + k * 5, 74, 8, 7, 20, 150, '#b9c4d4', 0.9)
        d.linea([(72, 88), (71, 97)], az, 1.4).linea([(77, 87), (78, 97)], az, 1.4)
        d.linea([(44, 100), (60, 97), (84, 97), (102, 101)], az, 1.8)
        for x, y, g in ((50, 98, -1), (92, 98, 1), (100, 92, 1), (44, 60, -1), (58, 50, 1), (84, 46, 1)):
            for j in range(3):
                t = -math.pi / 2 + (j - 1) * 0.6 + g * 0.2
                d.linea([(x, y), _pol(x, y, 6, t)], az, 2.0)
    else:                                                                            # estrella de colores
        d.elipse(c, c, 71.6, 71.6, None, ma, 2.6).elipse(c, c, 67.5, 67.5, None, am, 2.6)
        for k in range(24):
            t0, t1, t2 = [2 * math.pi * (k + q) / 24 for q in (0, 0.5, 1)]
            d.poli([_pol(c, c, 47, t0), _pol(c, c, 64, t1), _pol(c, c, 47, t2)], ve if k % 2 else az)
            d.elipse(*_pol(c, c, 61, t0), 1.8, 1.8, ma)
        d.elipse(c, c, 46, 46, '#e6dfcd', ma, 1.2)
        for n, r, an, co in ((8, 41, 7.5, az), (8, 30, 6, am), (8, 19, 4.5, ve)):
            for k in range(n):
                t = 2 * math.pi * (k + (0.5 if r == 30 else 0)) / n
                u = _pol(c, c, r * 0.55, t)
                d.poli([_pol(c, c, 6, t), _pol(u[0], u[1], an, t + math.pi / 2), _pol(c, c, r, t), _pol(u[0], u[1], an, t - math.pi / 2)], co)
                d.linea([_pol(c, c, 6, t), _pol(c, c, r, t)], ne, 0.6)
        d.elipse(c, c, 7.5, 7.5, am, ma, 1.2).elipse(c, c, 2.6, 2.6, ma)
        for k in range(16):
            d.elipse(*_pol(c, c, 43, 2 * math.pi * (k + 0.5) / 16), 1.1, 1.1, ma)
    a = d.a()
    t = ruido(h * SS, w * SS, 9, rng, 3)                                              # el pincel no carga igual en todas partes
    a = mezcla(a, f('#e6dfcd'), np.clip(0.10 + 0.09 * t, 0, 0.35))
    return _ceramica(a, rng, w, h)


CELDAS['plato_a'] = lambda w, h, rng: _plato_de(w, h, rng, False)
CELDAS['plato_b'] = lambda w, h, rng: _plato_de(w, h, rng, True)


@celda('diana')
def _diana(w, h, rng):
    c = w / 2
    d = Dib(w, h, '#1f1c1a')
    NE, CR, RO, VE = '#26221f', '#d8c9a0', '#a8342a', '#2f6a48'
    for R0, a_, b_ in ((70, RO, VE), (66, NE, CR), (44, RO, VE), (40, NE, CR)):
        for k in range(20):
            d.quesito(c, c, R0, k * 18 - 9 - 90, k * 18 + 9 - 90, a_ if k % 2 == 0 else b_)
    d.elipse(c, c, 7, 7, VE).elipse(c, c, 3, 3, RO)
    al = '#a9a79e'
    for r in (70, 66, 44, 40, 7, 3):
        d.elipse(c, c, r, r, None, al, 0.55)
    for k in range(20):
        t = math.radians(k * 18 - 9)
        d.linea([_pol(c, c, 7, t), _pol(c, c, 72, t)], al, 0.5, False)
    d.elipse(c, c, 88, 88, None, al, 0.6)
    for k, n in enumerate((20, 1, 18, 4, 13, 6, 10, 15, 2, 17, 3, 19, 7, 16, 8, 11, 14, 9, 12, 5)):
        X, Y = _pol(c, c, 79.5, math.radians(k * 18 - 90))
        d.txt(X, Y, str(n), 'sansb', 12.5, '#d5d2c6')
    a = d.a()
    x, y = malla(h * SS, w * SS)
    r = np.hypot(x / SS - c, y / SS - c)
    t = np.arctan2(y / SS - c, x / SS - c)
    fib = ruido(h * SS, w * SS, 2.0, rng, 1)                                           # sisal prensado
    a = np.where((r < 70)[..., None], a * (1 + 0.075 * fib)[..., None], a)
    pin = Dib(w, h, 0, 'L')
    for _ in range(620):                                                               # agujeros de los dardos: se tira al 20 y al centro
        s = rng.random()
        X, Y = (c + rng.normal(0, 7), c - 42 + rng.normal(0, 8)) if s < 0.45 else (c + rng.normal(0, 11), c + rng.normal(0, 11)) if s < 0.75 else (c + rng.normal(0, 30), c + rng.normal(0, 30))
        pin.elipse(X, Y, 0.34, 0.34, 255)
    a = a * (1 - 0.75 * pin.a() * (r < 88))[..., None]
    a = mezcla(a, f('#b9a47a'), np.clip(desenfoca(pin.a(), 9) * 1.4, 0, 0.45) * (r < 70))
    alt = suave(-r, -92, -89) + 0.0 * t
    a = ilumina(a, desenfoca(alt.astype(F32), 3), 6, 0.3)
    return a * (1 + 0.03 * ruido(h * SS, w * SS, 120, rng, 3))[..., None]


@celda('bufanda')
def _bufanda(w, h, rng):
    H, W = h * SS, w * SS
    d = Dib(w, h, '#234a7c')
    for x0, x1 in ((22, 34), (40, 46), (w - 34, w - 22), (w - 46, w - 40)):
        d.rect(x0, 0, x1, h, '#e2dccb')
    d.rect(0, 6, w, 9, '#e2dccb').rect(0, h - 9, w, h - 6, '#e2dccb')
    d.txt(w / 2, h / 2 + 1, 'C. D. ROMPEOLAS', 'estrecha', 34, '#e2dccb', ancho=240, entre=1.5)
    for s in (-1, 1):
        x = w / 2 + s * 134
        d.poli([(x - 9, 19), (x + 9, 19), (x + 9, 34), (x, 46), (x - 9, 34)], '#c9a23a').poli([(x - 6, 22), (x + 6, 22), (x + 6, 33), (x, 41), (x - 6, 33)], '#234a7c')
        for k in range(3):
            d.linea([(x - 5 + q, 27 + k * 4 + 1.0 * math.sin(q * 1.2)) for q in range(11)], '#e2dccb', 0.9)
    g = arr(d.im.resize((w // 2, h // 2), Image.BOX).resize((W, H), Image.NEAREST)) * 0.55 + desenfoca(d.a(), 2) * 0.45      # el dibujo va por puntos
    x, y = malla(H, W)
    px, py = 8.0, 7.0                                                                   # punto en V
    u, v = (x % px) / px - 0.5, ((y + np.abs((x % px) / px - 0.5) * 9) % py) / py
    ov = np.clip(np.sin(v * math.pi), 0, 1) ** 0.7 * (0.55 + 0.9 * np.minimum(np.abs(u) * 2, 1 - np.abs(u) * 1.6))
    a = g * (0.55 + 0.75 * ov)[..., None]
    a = a * (1 + 0.10 * ruido(H, W, 3, rng, 1) + 0.06 * ruido(H, W, 80, rng, 3))[..., None]
    for s in (0, 1):                                                                    # flecos
        z = x < 17 * SS if s == 0 else x > W - 17 * SS
        q = np.clip(np.sin(((y + 5 * np.sin(x * 0.05 + np.floor(y / (H / 13)) * 2.1)) / (H / 13) % 1) * math.pi), 0, 1)
        fl = np.where((np.floor(y / (H / 13)) % 3 == 1)[..., None], f('#e2dccb'), f('#234a7c')) * (0.45 + 0.75 * q)[..., None]
        fl = fl * (0.85 + 0.25 * np.sin(x * 0.9 + y * 0.7))[..., None]
        fl = mezcla(fl, f('#2a2420'), suave(-q, -0.42, -0.25))
        a = np.where(z[..., None], fl, a)
    return mugre(a, rng, '#8a7a60', 0.15, 70)


# ------------------------------------------------------------------------------------------------ aparatos
def _brillo(a, capas):
    """Suma halos: capas = [(máscara, color, radio, fuerza)]."""
    for m, c, r, k in capas:
        a = a + (desenfoca(m, r) * k)[..., None] * f(c)
    return a


def _simbolo(d, x, y, s, n):
    """Figuras de los rodillos: 0 cereza, 1 campana, 2 limón, 3 ancla, 4 siete, 5 faro, 6 sandía."""
    if n == 0:
        d.linea([(x - 5 * s, y + 4 * s), (x - 1 * s, y - 5 * s), (x + 4 * s, y - 8 * s)], '#4a6a2c', 1.1 * s).linea([(x + 5 * s, y + 5 * s), (x + 4 * s, y - 8 * s)], '#4a6a2c', 1.1 * s)
        d.elipse(x - 5 * s, y + 5 * s, 4.6 * s, 4.6 * s, '#b32a26').elipse(x + 5 * s, y + 6 * s, 4.6 * s, 4.6 * s, '#c23a30').elipse(x - 6.4 * s, y + 3.4 * s, 1.2 * s, 1.2 * s, '#f0c8b8').elipse(x + 3.6 * s, y + 4.4 * s, 1.2 * s, 1.2 * s, '#f0c8b8')
    elif n == 1:
        d.poli([(x - 8 * s, y + 6 * s), (x - 5.4 * s, y + 1 * s), (x - 4.6 * s, y - 6 * s), (x, y - 9 * s), (x + 4.6 * s, y - 6 * s), (x + 5.4 * s, y + 1 * s), (x + 8 * s, y + 6 * s)], '#d8a232')
        d.elipse(x, y + 8 * s, 2.2 * s, 2.2 * s, '#8a5a1c').rect(x - 8.4 * s, y + 5 * s, x + 8.4 * s, y + 7 * s, '#b9801f').linea([(x - 2.6 * s, y - 5 * s), (x - 3.4 * s, y + 2 * s)], '#f3d98a', 1.4 * s)
    elif n == 2:
        d.elipse(x, y, 9 * s, 6.4 * s, '#e0be3a').elipse(x + 9 * s, y, 2 * s, 1.7 * s, '#e0be3a').elipse(x - 9 * s, y, 1.7 * s, 1.5 * s, '#c9a42e').elipse(x - 3 * s, y - 2.4 * s, 3.2 * s, 1.5 * s, '#f3e08a')
    elif n == 3:
        c = '#2c4a72'
        d.elipse(x, y - 7.4 * s, 2.2 * s, 2.2 * s, None, c, 1.3 * s).linea([(x, y - 5 * s), (x, y + 8 * s)], c, 2.2 * s).linea([(x - 4 * s, y - 3 * s), (x + 4 * s, y - 3 * s)], c, 1.8 * s)
        d.arco(x, y + 1 * s, 7 * s, 7 * s, 15, 165, c, 2.2 * s)
    elif n == 4:
        d.txt(x, y, '7', 'gordai', 24 * s, '#b32a26', borde='#e0b43a', gb=0.7 * s)
    elif n == 5:
        d.elipse(x, y, 10.6 * s, 10.6 * s, '#2c5a80')
        d.poli([(x - 4.4 * s, y + 9 * s), (x - 2.6 * s, y - 4 * s), (x + 2.6 * s, y - 4 * s), (x + 4.4 * s, y + 9 * s)], '#ece4d2').rect(x - 3.4 * s, y - 0.5 * s, x + 3.4 * s, y + 3 * s, '#b32a26')
        d.rect(x - 2.6 * s, y - 7.4 * s, x + 2.6 * s, y - 4 * s, '#e9c65a').poli([(x - 3.2 * s, y - 7.4 * s), (x, y - 10 * s), (x + 3.2 * s, y - 7.4 * s)], '#4a2a20')
    else:
        d.quesito(x, y - 5 * s, 11 * s, 10, 170, '#3f7a45').quesito(x, y - 5 * s, 9.6 * s, 10, 170, '#e6e0cc').quesito(x, y - 5 * s, 8.6 * s, 10, 170, '#c23a34')
        for k in range(5):
            d.elipse(x + (k - 2) * 3 * s, y - 0.4 * s + (k % 2) * 2 * s, 0.6 * s, 1.0 * s, '#1d1a18')


@celda('tragaperras')
def _tragaperras(w, h, rng):
    d = Dib(w, h, '#1c1a1e')
    d.rect(5, 4, w - 5, h - 3, '#26232a', r=5)
    # marquesina
    d.rect(12, 9, w - 12, 92, '#14233e', r=5)
    d.im = img(mezcla(d.a(), degradado(h * SS, w * SS, '#16294c', '#c9702e'), mascara(w, h, lambda q: q.rect(12, 9, w - 12, 92, 255, r=5))))
    d = Dib(w, h, arr(d.im))
    d.poli([(150, 26), (12, 12), (12, 40)], (255, 236, 160, 60)).poli([(166, 26), (212, 14), (212, 38)], (255, 236, 160, 60))
    d.rect(12, 74, w - 12, 90, '#1f5a76')
    for k in range(4):
        d.linea([(14 + q * 5, 76 + k * 4 + 0.9 * math.sin(q * 1.3 + k)) for q in range(40)], (170, 215, 220, 130), 0.7)
    d.poli([(146, 82), (152, 34), (164, 34), (170, 82)], '#ece4d2').rect(150, 45, 166, 54, '#b32a26').rect(148, 64, 168, 73, '#b32a26')
    d.rect(152, 21, 164, 34, '#f6dc7a').poli([(150, 21), (158, 12), (166, 21)], '#4a2a20').rect(150, 33, 166, 36, '#3a2a28')
    d.txt(74, 27, 'EL TESORO', 'gordai', 21, '#f6d466', ancho=112, borde='#7a1f1a', gb=1.1)
    d.txt(74, 44, 'DEL', 'gordai', 11, '#f0e6cc', borde='#7a1f1a', gb=0.7)
    d.txt(76, 61, 'FARO', 'gordai', 29, '#f6d466', ancho=112, borde='#7a1f1a', gb=1.3)
    for k in range(25):
        for y in (9.8, 91.2):
            d.elipse(15 + k * 8.1, y, 1.9, 1.9, '#f6dc8a' if (k + (y > 50)) % 2 else '#8a5a2c')
    # tabla de premios
    d.rect(12, 97, w - 12, 146, '#5a1c1c', r=3, borde='#c9a04a', g=1)
    for i, (s, p) in enumerate(((4, '200 €'), (5, '100 €'), (1, '50 €'), (3, '20 €'), (6, '10 €'), (0, '4 €'))):
        x, y = 20 + (i % 3) * 64, 110 + (i // 3) * 23
        for q in range(3):
            _simbolo(d, x + 2 + q * 10, y, 0.44, s)
        d.txt(x + 29, y, p, 'estrecha', 11.5, '#f6d466', 'lm', 29)
    # rodillos
    d.rect(10, 151, w - 10, 236, '#c9c5b8', r=5).rect(13, 154, w - 13, 233, '#17151a', r=4)
    ro = ((4, 0, 2), (1, 4, 5), (3, 6, 4))
    for i in range(3):
        x0 = 20 + i * 62.5
        d.rect(x0, 159, x0 + 59, 228, '#ece5d2')
        for j in range(3):
            _simbolo(d, x0 + 29.5, 171 + j * 23, 0.98, ro[i][j])
        for y in (182.2, 205.4):
            d.rect(x0, y, x0 + 59, y + 0.6, '#b9b09a')
    a = d.a()
    yy = np.linspace(0, h, h * SS)[:, None]
    m = mascara(w, h, lambda q: [q.rect(20 + i * 62.5, 159, 79 + i * 62.5, 228, 255) for i in range(3)])
    cil = 1 - 0.72 * np.abs((yy - 193.5) / 34.5) ** 2.4
    a = a * (1 - m * (1 - cil))[..., None]
    d = Dib(w, h, a)
    d.linea([(14, 194), (w - 14, 194)], (190, 40, 36, 150), 1.0, False)
    d.poli([(13, 189), (19, 194), (13, 199)], '#d8432f').poli([(w - 13, 189), (w - 19, 194), (w - 13, 199)], '#d8432f')
    # visores y pulsadores
    d.rect(10, 240, w - 10, 296, '#3a363c', r=4)
    for x0, t, v in ((16, 'CRÉDITOS', '0.00'), (78, 'BANCO', '0.40'), (140, 'PREMIO', '----')):
        d.rect(x0, 244, x0 + 54, 259, '#170d0c', r=1.5).txt(x0 + 27, 252, v, 'mono', 12.5, '#e2482c').txt(x0 + 27, 264, t, 'estrecha', 6, '#d8d2c2')
    for i, (t, c, on) in enumerate((('AVANCE', '#d8a232', 1), ('RETENER', '#c23a30', 0), ('RETENER', '#c23a30', 1), ('RETENER', '#c23a30', 0), ('JUGAR', '#3f8a52', 1))):
        x0 = 15 + i * 39.3
        d.rect(x0, 272, x0 + 35, 290, '#141216', r=4)
        q = tuple(min(255, int(v * (1.15 if on else 0.55))) for v in rgb(c))
        d.rect(x0 + 2, 273.5, x0 + 33, 288, q, r=3).rect(x0 + 4, 274.5, x0 + 31, 278, (255, 255, 255, 70 if on else 30), r=1.5)
        d.txt(x0 + 17.5, 282.5, t, 'estrecha', 7, '#1d1a18' if on else '#c9bfae', ancho=28)
    # monedero, billetero y panza
    d.rect(10, 300, w - 10, 346, '#1d3350', r=3, borde='#8f8b80', g=0.8)
    d.txt(70, 314, '¡SUBE AL FARO', 'gordai', 12, '#f6d466', ancho=104).txt(70, 328, 'Y LLÉVATE EL BOTE!', 'gordai', 12, '#f0e6cc', ancho=104)
    d.txt(70, 339.5, 'Máquina tipo B · Premio máximo 500 €', 'estrechar', 6, '#c9c5b8', ancho=108)
    d.rect(138, 305, 170, 341, '#a9a69b', r=2).rect(151, 311, 154, 325, '#141216').elipse(161, 333, 4, 4, '#77746a').txt(146, 334, '€', 'sansb', 8, '#2a2622')
    d.rect(175, 305, 207, 341, '#2a282c', r=2).rect(179, 316, 203, 320, '#0e0d0f').rect(178, 322, 204, 324, '#5fae6a').txt(191, 311, 'BILLETES', 'estrecha', 5.6, '#d8d2c2').txt(191, 332, '5 · 10 · 20', 'estrecha', 6.4, '#d8d2c2')
    d.rect(40, 353, w - 40, 377, '#8d8a80', r=5).rect(45, 357, w - 45, 376, '#1a181b', r=4)
    alt = alturas(w, h, lambda q: (q.rect(5, 4, w - 5, h - 3, 60, r=5), q.rect(12, 9, w - 12, 92, 110, r=5), q.rect(12, 97, w - 12, 146, 100, r=3), q.rect(10, 151, w - 10, 236, 190, r=5), q.rect(16, 157, w - 16, 230, 40, r=3),
                                   q.rect(10, 240, w - 10, 296, 150, r=4), [q.rect(17 + i * 39.3, 273, 48 + i * 39.3, 288.5, 230, r=3) for i in range(5)], q.rect(10, 300, w - 10, 346, 100, r=3),
                                   q.rect(138, 305, 170, 341, 170, r=2), q.rect(175, 305, 207, 341, 170, r=2), q.rect(40, 353, w - 40, 377, 200, r=5), q.rect(45, 357, w - 45, 376, 10, r=4)), 2.0)
    a = ilumina(d.a(), alt, 5.0, 0.7)
    luz = mascara(w, h, lambda q: (q.rect(12, 9, w - 12, 92, 255, r=5), q.rect(12, 97, w - 12, 146, 110, r=3), [q.rect(20 + i * 62.5, 159, 79 + i * 62.5, 228, 170) for i in range(3)], q.rect(10, 300, w - 10, 346, 90)))
    a = a * (1 + 0.22 * luz)[..., None]
    a = _brillo(a, ((mascara(w, h, lambda q: q.rect(152, 21, 164, 34, 255)), '#ffd98a', 22, 0.8), (mascara(w, h, lambda q: [q.rect(17 + i * 39.3, 274, 48 + i * 39.3, 288, 255) for i in (0, 2, 4)]), '#d89a4a', 14, 0.18),
                    (luz, '#e0a060', 26, 0.07)))
    x, y = malla(h * SS, w * SS)
    a = a + (0.055 * suave(np.sin((x + y * 0.5) / SS * 0.028 + 1.1), 0.55, 0.8))[..., None]                 # reflejo en los cristales
    a = rasguños(a, rng, 30, '#c9c5b8', 0.14, 50)
    return mugre(a, rng, '#3a2c20', 0.35, 60, 0.35)


@celda('futbolin')
def _futbolin(w, h, rng):
    d = Dib(w, h, '#4f7a52')
    H, W = h * SS, w * SS
    x, y = malla(H, W)
    a = d.a() * (1 + 0.05 * ruido(H, W, 90, rng, 4, ax=3))[..., None]
    a = a * np.where((np.floor(x / W * 12) % 2 == 0)[..., None], 1.05, 0.95)
    d = Dib(w, h, a)
    L = '#e2ddc9'
    d.rect(8, 8, w - 8, h - 8, None, borde=L, g=2).linea([(w / 2, 8), (w / 2, h - 8)], L, 2, False)
    d.elipse(w / 2, h / 2, 30, 30, None, L, 2).elipse(w / 2, h / 2, 3, 3, L)
    for s in (0, 1):
        q = lambda v: v if s == 0 else w - v
        for an, al in ((58, 124), (26, 66)):
            a0, a1 = sorted((q(8), q(8 + an)))
            d.rect(a0, h / 2 - al / 2, a1, h / 2 + al / 2, None, borde=L, g=2)
        d.elipse(q(48), h / 2, 2, 2, L)
        d.arco(q(48), h / 2, 26, 26, -65 if s == 0 else 115, 65 if s == 0 else 245, L, 2)
        a0, a1 = sorted((q(0), q(8)))
        d.rect(a0, h / 2 - 25, a1, h / 2 + 25, '#1a1816')
        for cy in (8, h - 8):
            d.arco(q(8), cy, 9, 9, (0 if cy < 50 else -90) if s == 0 else (90 if cy < 50 else 180), (90 if cy < 50 else 0) if s == 0 else (180 if cy < 50 else 270), L, 2)
    a = d.a()
    # el barniz se va donde arrastran los muñecos: arcos cortos bajo cada barra
    m = np.zeros((H, W), F32)
    for i, n in enumerate((1, 2, 3, 5, 5, 3, 2, 1)):
        cx = (0.0625 + i * 0.125) * W
        for k in range(n):
            cy = H * (k + 0.5) / n
            m += np.exp(-((x - cx) / 44) ** 2) * np.exp(-(np.abs(y - cy) / (H / n * 0.42)) ** 4) * 0.8
    des = np.clip(m * suave(ruido(H, W, 26, rng, 4, ax=2.4, ay=0.5), 0.1, 1.7), 0, 1)
    a = mezcla(a, f('#a98a5c') * (1 + 0.08 * ruido(H, W, 20, rng, 3, ax=6, ay=0.4))[..., None], des * 0.75)
    a = rasguños(a, rng, 120, '#cfc6a8', 0.22, 60, 0.9, 0.0)
    a = rozaduras(a, rng, '#a98a5c', 0.5, 6, 2.4, borde=6)
    return mugre(a, rng, '#4a3c26', 0.35, 90)


@celda('tele')
def _tele(w, h, rng):
    H, W = h * SS, w * SS
    am = _s('#2f6f9a')

    def fondo(dx, dy, dz):
        o = _s('#143a5c') * (1 + 0.9 * dy + 0.5 * dx)[:, None]
        ba = np.abs((dx * 7 + dy * 2.2) % 1 - 0.5)
        return o + am * suave(-ba, -0.10, -0.02)[:, None] * 0.35
    pre = persona((0.52, 0, 0), -0.16, 1.70, '#7a2f38', piel='#d2a184', pelo='#3a2218', peinado='melena', camisa='#e6e0d2', pose='manos', cab=0.06)
    mesa = Obj([(bloque((0.45, 0.90, 0.45), (1.6, 0.035, 0.32), 0, 0.02), _s('#d8dcdc')), (bloque((0.45, 0.45, 0.50), (1.5, 0.42, 0.22), 0, 0.02), _s('#2a5a80'))], 0, None, 0.5, 40)
    pap = Obj([(bloque((0.40, 0.942, 0.42), (0.13, 0.004, 0.09), 0.1), _s('#f3f0e6'))])
    c, _, _ = fotografia([pre, mesa, pap], W, H, (0.12, 1.48, 3.1), (0.08, 1.31, 0), 24, sol=(-0.35, 0.55, 0.8), luz=(2.6, 2.6, 2.6), cielo=(0.65, 0.7, 0.8), rebote=(0.4,) * 3, fondo=fondo, tmax=9, oa=0.06)
    a = arr(img(revela(c, 1.15)).resize((W, H), Image.BICUBIC))
    d = Dib(w, h, a)
    # ventana con el mapa de la costa
    d.rect(19, 23, 147, 111, '#d9d5c6').rect(21, 25, 145, 109, '#3f7f9a')
    d.poli([(21, 25), (145, 25), (145, 58), (128, 63), (116, 74), (98, 72), (86, 80), (62, 79), (48, 92), (30, 94), (21, 104)], '#c9b98a')
    d.poli([(60, 25), (98, 25), (92, 43), (74, 51), (56, 41)], '#a8a468')
    d.linea([(21, 71), (44, 67), (70, 60), (100, 55), (145, 40)], '#8a5a3c', 1.1)
    for r, al in ((17, 70), (11, 110)):
        d.elipse(95, 66, r, r, (214, 60, 40, al))
    d.elipse(95, 66, 3, 3, '#d8302a', '#f3eee0', 0.8)
    d.txt(92, 47, 'BARRIO DEL SOL', 'estrecha', 9.5, '#1f1d1c').txt(118, 98, 'MAR', 'estrecha', 9, '#cfe2e6', entre=2)
    d.rect(21, 25, 145, 36, '#8a1f1f').txt(25, 30.6, 'ZONA EVACUADA', 'estrecha', 9.5, '#f3eee0', 'lm')
    # rótulos
    d.rect(0, 132, w, 168, '#123250').rect(0, 131, w, 133, '#d8a232')
    d.rect(12, 124, 88, 137, '#b3261f').txt(50, 131, 'ÚLTIMA HORA', 'estrecha', 11, '#f6f0e0', ancho=68)
    d.txt(12, 147, 'EVACUADO EL BARRIO DEL SOL', 'estrecha', 17.5, '#f3f0e6', 'lm', 236)
    d.txt(12, 161, 'Los vecinos se refugian en el polideportivo del puerto', 'estrechar', 9.8, '#c9d6de', 'lm', 236)
    d.rect(262, 138, 308, 163, '#d8a232').txt(285, 146, 'CANAL', 'estrecha', 9, '#123250').txt(285, 156, 'ESPIGÓN', 'estrecha', 11, '#123250', ancho=42)
    d.rect(0, 168, w, h, '#0c1f33').txt(8, 174.4, '19:52  ·  Cortada la carretera de la costa  ·  Suspendida la verbena  ·  Teléfono de familias: 600 000 000', 'estrechar', 9, '#e6d9a8', 'lm')
    d.txt(301, 14, 'DIRECTO', 'estrecha', 8, '#f3eee0', 'rm').elipse(306, 14, 2.4, 2.4, '#d8302a')
    a = d.a()
    x, y = malla(H, W)
    a = _brillo(a, ((suave(a.mean(-1), 0.6, 1.0), '#ffffff', 10, 0.12),))
    a = a * (0.90 + 0.10 * np.sin(y * math.pi * 2 / 5.0))[..., None]                         # líneas de barrido
    r = np.hypot((x / W - 0.5), (y / H - 0.5) * 0.9)
    a = a * (1.12 - 0.55 * suave(r, 0.25, 0.75))[..., None]
    return a + (0.07 * np.exp(-(((x / W - 0.22) / 0.16) ** 2 + ((y / H - 0.12) / 0.10) ** 2)))[..., None]


@celda('radio')
def _radio(w, h, rng):
    H, W = h * SS, w * SS
    a = np.zeros((H, W, 3), F32) + f('#6a3f22')
    a = a * (1 + 0.13 * ruido(H, W, 50, rng, 4, ax=6, ay=0.45))[..., None]
    d = Dib(w, h, a)
    d.rect(8, 8, 104, 88, '#b39a6a', r=4)
    d.rect(110, 8, 184, 50, '#e3d8b4', r=3)
    for i, (t, l) in enumerate((('OM', '530  700  900  1200  1600'), ('FM', '88  92  96  100  104  108'), ('OC', '6   9   12   16   20'))):
        d.txt(114, 17 + i * 11.5, t, 'estrecha', 8.5, '#8a2a20', 'lm').txt(181, 17 + i * 11.5, l, 'estrechar', 7.6, '#2c2824', 'rm', 54)
        for k in range(28):
            d.linea([(127 + k * 1.95, 21.5 + i * 11.5), (127 + k * 1.95, 23 + i * 11.5 + (k % 5 == 0))], '#4a4438', 0.35, False)
    d.linea([(153, 10), (153, 48)], '#c23a24', 1.2, False)
    d.txt(147, 57, 'Levantina de Luxe', 'script', 12, '#d8b870', ancho=68)
    tela = mascara(w, h, lambda q: q.rect(11, 11, 101, 85, 255, r=3))
    x, y = malla(H, W)
    t = 0.80 + 0.16 * np.sin(x * 1.05) * np.sin(y * 1.05) + 0.12 * np.sin(x * 0.52 + y * 0.13)
    a = d.a()
    a = np.where((tela > 0.5)[..., None], f('#a08a5c') * t[..., None] * (1 - 0.16 * suave(np.hypot(x / SS - 56, (y / SS - 48)), 33, 28))[..., None], a)
    d = Dib(w, h, a)
    for k in range(5):
        d.rect(8, 20 + k * 14, 104, 22 + k * 14, '#c9a45a')
    for cx, r in ((126, 12.5), (168, 12.5)):
        d.elipse(cx + 1.5, 77, r + 1, r + 1, (20, 12, 8, 130)).elipse(cx, 75, r, r, '#c9a45a').elipse(cx, 75, r - 1.8, r - 1.8, '#3a2418').elipse(cx, 75, r - 5, r - 5, '#d8b870')
        d.linea([(cx, 75), (cx + 5, 65.5)], '#f0e6cc', 1.2)
    for k in range(4):
        d.rect(141 + k * 3.4 - 0.6, 70, 143.4 + k * 3.4 - 0.6, 82, '#e6dcc0' if k != 1 else '#b8a47a')
    alt = alturas(w, h, lambda q: (q.rect(0, 0, w, h, 150), q.rect(8, 8, 104, 88, 60, r=4), [q.rect(8, 20 + k * 14, 104, 22 + k * 14, 170) for k in range(5)], q.rect(110, 8, 184, 50, 50, r=3), [q.elipse(cx, 75, 12, 12, 255) for cx in (126, 168)]), 2)
    a = ilumina(d.a(), alt, 5, 0.6)
    a = a + (0.12 * mascara(w, h, lambda q: q.poli([(118, 8), (140, 8), (122, 50), (110, 50), (110, 26)], 255)))[..., None]
    return mugre(solera(a, rng, '#d2b06a', 0.12), rng, '#3a2a18', 0.3, 50)


@celda('tabaco_maquina')
def _tabaco(w, h, rng):
    d = Dib(w, h, '#8f2620')
    d.rect(4, 4, w - 4, h - 4, '#7c1f1b', r=4)
    d.rect(10, 9, w - 10, 50, '#d9a83e', r=3)
    d.txt(w / 2, 26, 'TABACO', 'gotica', 29, '#7c1f1b', ancho=160, entre=2).txt(w / 2, 43, 'Expendeduría Nº 7 · Calle del Sol', 'estrecha', 8.6, '#3a2418', ancho=170)
    marcas = (('BRUMA', '#d9d5c8', '#24507a'), ('GALERNA', '#1f3f6a', '#e6e0d0'), ('SOLANO', '#c9402e', '#f0e6cc'), ('BREZAL', '#3f5f3c', '#e6d9a8'), ('PARDAL', '#8a5a34', '#f0e6cc'), ('TERRAL', '#26242a', '#d8a83c'),
              ('MISTRAL Nº3', '#e0d6b8', '#8a2a24'), ('LONJA', '#d8a232', '#2a2622'), ('ALJIBE', '#5a7f8c', '#f0ebdc'), ('CIERZO', '#e6e2d6', '#3a3a40'), ('MARISMA', '#5a3a5a', '#e6d9c4'), ('JARA', '#b9b4a4', '#6a2a2a'))
    for i in range(18):
        cx, cy = 14 + (i % 6) * 30.4, 57 + (i // 6) * 51
        t, c, k = marcas[(i * 5 + i // 6) % 12]
        d.rect(cx, cy, cx + 27.6, cy + 48, '#1b1614')
        d.rect(cx + 2.4, cy + 2, cx + 25.2, cy + 34, c)
        d.rect(cx + 2.4, cy + 2, cx + 25.2, cy + 10, '#e9e5da').txt(cx + 13.8, cy + 6, 'FUMAR MATA', 'estrecha', 4.6, '#1d1a18', ancho=21)
        d.elipse(cx + 13.8, cy + 25, 6, 6, None, k, 1.0) if i % 3 == 0 else d.poli([(cx + 7, cy + 31), (cx + 13.8, cy + 20), (cx + 20.6, cy + 31)], k) if i % 3 == 1 else d.rect(cx + 2.4, cy + 22, cx + 25.2, cy + 26, k)
        d.txt(cx + 13.8, cy + 15, t, 'estrecha', 7, k, ancho=20.5)
        ag = i in (3, 8, 13)
        d.rect(cx + 3, cy + 37.5, cx + 24.6, cy + 45.5, '#4a4640' if ag else '#d8d2c0', r=1.5)
        d.txt(cx + 13.8, cy + 41.7, 'AGOTADO' if ag else ('5,20', '4,85', '5,60')[i % 3], 'estrecha', 5.2 if ag else 6.6, '#d8432f' if ag else '#2a2622', ancho=19)
        if ag:
            d.rect(cx + 2.4, cy + 2, cx + 25.2, cy + 34, (24, 18, 16, 170))
    d.rect(10, 214, 132, 262, '#2a2624', r=3).rect(16, 220, 126, 238, '#10201a', r=1.5).txt(71, 229.4, 'IMPORTE EXACTO', 'mono', 11, '#7fd08a', ancho=102)
    d.txt(71, 246, 'Pida al camarero que', 'estrechar', 8, '#d8d2c2', ancho=108).txt(71, 255, 'active la máquina', 'estrechar', 8, '#d8d2c2', ancho=108)
    d.rect(140, 214, w - 10, 262, '#a9a69b', r=3).rect(150, 221, 153.4, 237, '#141216').txt(174, 229, '€', 'sansb', 17, '#2a2622').elipse(152, 251, 4, 4, '#6a675e').rect(164, 246, 190, 256, '#2a2624', r=2).txt(177, 251, 'DEVOLUCIÓN', 'estrecha', 4.8, '#d8d2c2')
    d.rect(10, 268, w - 10, 288, '#e9e5da').txt(w / 2, 274, 'PROHIBIDA LA VENTA A MENORES DE 18 AÑOS', 'estrecha', 9, '#1d1a18', ancho=176).txt(w / 2, 283, 'Fumar perjudica gravemente su salud y la de los que están a su alrededor', 'estrechar', 6.6, '#1d1a18', ancho=176)
    d.rect(16, 296, w - 16, 334, '#1a1413', r=5).rect(24, 301, w - 24, 318, '#6a675e', r=3).txt(w / 2, 309.6, 'RECOJA AQUÍ SU PAQUETE', 'estrecha', 8, '#e6e0d0', ancho=130)
    d.elipse(w - 18, 342, 3.4, 3.4, '#b9b7ae').rect(w - 18.6, 339.6, w - 17.4, 344, '#2a2622')
    alt = alturas(w, h, lambda q: (q.rect(4, 4, w - 4, h - 4, 90, r=4), q.rect(10, 9, w - 10, 50, 170, r=3), q.rect(12, 55, w - 12, 210, 50), [q.rect(14 + (i % 6) * 30.4 + 2.4, 59 + (i // 6) * 51, 14 + (i % 6) * 30.4 + 25.2, 91 + (i // 6) * 51, 110) for i in range(18)],
                                   [q.rect(17 + (i % 6) * 30.4, 94.5 + (i // 6) * 51, 38.6 + (i % 6) * 30.4, 102.5 + (i // 6) * 51, 180, r=1.5) for i in range(18)],
                                   q.rect(10, 214, 132, 262, 140, r=3), q.rect(140, 214, w - 10, 262, 160, r=3), q.rect(16, 296, w - 16, 334, 10, r=5), q.rect(24, 301, w - 24, 318, 120, r=3)), 1.8)
    a = ilumina(d.a(), alt, 5, 0.7)
    luz = mascara(w, h, lambda q: q.rect(10, 9, w - 10, 50, 255, r=3))
    a = _brillo(a * (1 + 0.12 * luz)[..., None], ((luz, '#e6c070', 20, 0.10), (mascara(w, h, lambda q: q.txt(71, 229.4, 'IMPORTE EXACTO', 'mono', 11, 255, ancho=102)), '#7fd08a', 8, 0.25)))
    d = Dib(w, h, a)
    d.rect(142, 193, 194, 211, '#e6d98a').txt(168, 199, 'NO DEVUELVE', 'estrecha', 7.4, '#2a2622', ancho=46).txt(168, 206.6, 'CAMBIO', 'estrecha', 7.4, '#2a2622')
    a = rasguños(d.a(), rng, 40, '#d8c4b0', 0.18, 40)
    a = rozaduras(a, rng, '#c9a08a', 0.35, 4, 2.6, borde=5)
    return mugre(a, rng, '#3a2418', 0.35, 60, 0.4)


@celda('nevera_helados')
def _helados(w, h, rng):
    H, W = h * SS, w * SS
    d = Dib(w, h, degradado(H, W, '#dfe3de', '#cdd4d0'))
    d.poli([(0, 18), (w, 6), (w, 60), (0, 104)], '#2f7fa6').poli([(0, 96), (w, 56), (w, 66), (0, 110)], '#e6b83c')
    for _ in range(16):                                                              # copos
        x, y, r = rng.uniform(10, w - 10), rng.uniform(22, 92), rng.uniform(2, 5)
        if y < 104 - x * 0.16 and y > 20 - x * 0.04:
            for k in range(3):
                t = k * math.pi / 3 + rng.random()
                d.linea([_pol(x, y, r, t), _pol(x, y, -r, t)], (230, 240, 240, 110), 0.7)
    d.txt(104, 38, 'HELADOS', 'gotica', 17, '#e6ecea', ancho=120, giro=2.6, entre=1.5)
    d.txt(106, 62, 'Ventisquero', 'gordai', 32, '#f3f0e6', ancho=182, giro=5.2, borde='#1b4f6e', gb=1.1)
    # polo de limón y fresa, y cucurucho
    for (x, y, g, c1, c2) in ((226, 58, -16, '#e0567a', '#f0d058'),):
        q = Dib(60, 100, 0, 'RGB')
        m = Dib(60, 100, 0, 'L')
        for dd, col in ((q, None), (m, 255)):
            dd.rect(26, 62, 34, 92, col or '#d9b98a', r=3.5)
            dd.rect(13, 6, 47, 68, col or c1, r=14)
        q.rect(13, 30, 47, 48, c2).rect(13, 48, 47, 68, '#8fc4b4', r=5).rect(13, 48, 47, 56, '#8fc4b4')
        for k in (22, 30, 38):
            q.rect(k - 1.2, 14, k + 1.2, 60, (255, 255, 255, 60), r=1)
        q.rect(16, 12, 20, 58, (255, 255, 255, 110), r=2)
        qi, mi = q.im.rotate(g, Image.BICUBIC, expand=True), m.im.rotate(g, Image.BICUBIC, expand=True)
        px, py = int(x * SS - qi.width / 2), int(y * SS - qi.height / 2)
        base = Image.new('L', (W, H), 0)
        base.paste(mi, (px, py))
        d = Dib(w, h, sombra(d.a(), arr(base), 8, 10, 8, 0.4))
        d.im.paste(qi, (px, py), mi)
        d = Dib(w, h, arr(d.im))
    d.poli([(254, 60), (280, 54), (274, 100)], '#c98a48')
    for k in range(5):
        d.linea([(255 + k * 5, 60 - k * 1.2), (272.5 + k * 0.6, 97)], '#9a6230', 0.6).linea([(256 + k * 3.4, 66 + k * 7), (279 - k * 1.4, 60 + k * 7.4)], '#9a6230', 0.6)
    d.elipse(267, 50, 13.5, 11.5, '#ead9b4').elipse(263, 38, 11, 9.5, '#7a4a30').elipse(259, 34, 3.4, 2.2, (255, 255, 255, 90)).elipse(262, 46, 4, 2, (255, 255, 255, 120))
    d.rect(0, 114, w, h, '#4a4d4e')
    for k in range(48):
        d.rect(6 + k * 5.8, 119, 9.4 + k * 5.8, 139, '#1d1e20')
    d.rect(238, 118, 282, 140, '#c9ccc6', r=2).elipse(250, 129, 6, 6, '#3a3c3e').linea([(250, 129), (253, 124.5)], '#e6e2d6', 1.1).rect(262, 124, 276, 134, '#141a18').txt(269, 129.2, '-18', 'mono', 8.5, '#e2482c')
    d.txt(12, 107, 'Limón · Fresa · Mantecado · Turrón', 'estrecha', 9, '#1b4f6e', 'lm')
    alt = alturas(w, h, lambda q: (q.rect(0, 0, w, 112, 150), q.rect(0, 114, w, h, 90), [q.rect(6 + k * 5.8, 119, 9.4 + k * 5.8, 139, 10) for k in range(40)], q.rect(238, 118, 282, 140, 170, r=2)), 1.4)
    a = ilumina(d.a(), alt, 5, 0.6)
    a = rozaduras(a, rng, '#e0ddd0', 0.7, 6, 2.5, borde=6)
    a = churretes(a, rng, 9, '#8a6a42', 0.35, y0=0.0, largo=0.7, ancho=3)
    a = mugre(a, rng, '#7a6a50', 0.22, 80, 0.45)
    return rasguños(a, rng, 24, '#e6e6e0', 0.25, 50)


@celda('cuadro_electrico')
def _electrico(w, h, rng):
    d = Dib(w, h, '#d6d2c4')
    d.rect(6, 6, w - 6, h - 6, '#dedacd', r=4).rect(13, 26, w - 13, 116, '#3f4246', r=2).rect(13, 128, w - 13, 196, '#3f4246', r=2)
    d.txt(16, 16, 'CUADRO GENERAL', 'estrecha', 10, '#4a4842', 'lm')
    d.poli([(w - 28, 23), (w - 20, 9), (w - 12, 23)], '#e0b43a').poli([(w - 20.6, 12), (w - 23, 17.6), (w - 20.4, 17.2), (w - 21.6, 21.4), (w - 17.2, 15.8), (w - 19.8, 16)], '#1d1b19')
    alt = Dib(w, h, 0, 'L')
    alt.rect(6, 6, w - 6, h - 6, 120, r=4).rect(13, 26, w - 13, 116, 30, r=2).rect(13, 128, w - 13, 196, 30, r=2)
    for fila, (y, n, x0, an) in enumerate(((34, 6, 18, 20.4), (134, 7, 18, 17.6))):
        for k in range(n):
            x, al = x0 + k * an, 74 if fila == 0 else 54
            dif = fila == 0 and k < 2
            if fila == 0 and k == 1:
                continue
            an2 = an * 2 - 1.4 if dif else an - 1.4
            d.rect(x, y, x + an2, y + al, '#e9e6da', r=1)
            alt.rect(x, y, x + an2, y + al, 130, r=1)
            cy = y + al * 0.5
            baja_ = (fila == 1 and k in (2, 5))
            d.rect(x + an2 * 0.22, cy - 10, x + an2 * 0.78, cy + 10, '#c9c5b8').rect(x + an2 * 0.27, cy + (1 if baja_ else -9), x + an2 * 0.73, cy + (9 if baja_ else -1), '#2a5f8c' if not baja_ else '#2a2c30')
            alt.rect(x + an2 * 0.22, cy - 10, x + an2 * 0.78, cy + 10, 60).rect(x + an2 * 0.27, cy + (1 if baja_ else -9), x + an2 * 0.73, cy + (9 if baja_ else -1), 240)
            d.txt(x + an2 / 2, y + 7, 'C40' if dif else ('C25', 'C16', 'C10')[(k + fila) % 3], 'estrecha', 6.6, '#2a2826').txt(x + an2 / 2, y + 13, '30 mA' if dif else '230 V', 'estrechar', 4.8, '#4a4842', ancho=an2 - 2)
            d.elipse(x + an2 / 2, y + al - 5, 2, 2, '#77746a')
            if dif:
                d.rect(x + 4, cy + 14, x + 13, cy + 20, '#e0b43a').txt(x + 24, cy + 17, 'TEST', 'estrecha', 6, '#2a2826')
    alt = desenfoca(alt.a(), 1.3)
    a = ilumina(d.a(), alt, 4.5, 0.6)
    d = Dib(w, h, a)
    d.rect(14, 118, w - 14, 126.5, '#efe9d4').rect(14, 198, w - 14, 208, '#efe9d4')
    m = Dib(w, h, 0, 'L')
    for x, t in ((22, 'gen.'), (62, 'cocina'), (92, 'barra'), (118, 'luz')):
        mano(m, x, 125, t, 5.6, rng, 0.75)
    for x, t in ((17, 'cámara'), (47, 'aseos'), (72, 'toldo'), (94, 'aire'), (112, 'tele'), (128, 'patio')):
        mano(m, x, 206, t, 5.6, rng, 0.75)
    a = rotulador(d.a(), m.a(), '#24407a', rng)
    d = Dib(w, h, a)
    for x, y in ((11, 11), (w - 11, h - 11), (11, h - 11)):
        tornillo(d, x, y, 2.2)
    a = solera(d.a(), rng, '#d8c48a', 0.28, 0.8, 0.6, 80)
    a = mugre(a, rng, '#5a4a34', 0.25, 40, 0.2)
    dedos = np.exp(-(((malla(h * SS, w * SS)[0] / SS - 84) / 30) ** 2 + ((malla(h * SS, w * SS)[1] / SS - 71) / 13) ** 2)) * suave(ruido(h * SS, w * SS, 12, rng, 3), 0, 2)
    return a * (1 - 0.35 * dedos)[..., None]


@celda('contador')
def _contador(w, h, rng):
    d = Dib(w, h, '#6a6256')
    d.rect(4, 3, w - 4, h - 3, '#23211f', r=8).rect(12, 11, w - 12, 112, '#cfcabb', r=10)
    d.txt(w / 2, 22, 'kWh', 'sansb', 11, '#26241f').rect(20, 30, w - 20, 48, '#141210', r=2)
    for i, c in enumerate('048317'):
        x = 24 + i * 10.8
        d.rect(x, 32, x + 9.8, 46, '#a8261e' if i == 5 else '#1d1b19').txt(x + 4.9, 39.2, c, 'sansb', 12, '#ece6d6')
        d.rect(x, 32, x + 9.8, 34.5, (0, 0, 0, 120)).rect(x, 43.5, x + 9.8, 46, (0, 0, 0, 120))
    d.txt(w / 2, 56, 'CONTADOR MONOFÁSICO', 'estrecha', 6.8, '#26241f', ancho=74).txt(w / 2, 64, '230 V · 10 (40) A · 50 Hz', 'estrechar', 6.2, '#26241f', ancho=74)
    d.rect(18, 71, w - 18, 81, '#3a3733', r=1).rect(19, 74, w - 19, 78, '#d8d5cc').rect(60, 74, 66, 78, '#a8261e')
    d.txt(w / 2, 89, 'Nº 2 704 418', 'mono', 7.4, '#26241f').rect(22, 95, w - 22, 107, '#e9e4d2').txt(w / 2, 101, '2º DCHA.', 'estrecha', 9, '#26241f')
    d.rect(18, 120, w - 18, 148, '#2f2c29', r=3)
    for k in range(4):
        tornillo(d, 27 + k * 19.4, 134, 4.2, '#8f8b80')
    d.linea([(w - 15, 114), (w - 9, 122), (w - 13, 131)], '#a9a69b', 0.8).elipse(w - 13, 134, 3.6, 3.6, '#8a867a')
    alt = alturas(w, h, lambda q: (q.rect(4, 3, w - 4, h - 3, 130, r=8), q.rect(10, 9, w - 10, 114, 220, r=11), q.rect(13, 12, w - 13, 111, 120, r=9), q.rect(20, 30, w - 20, 48, 40, r=2), q.rect(18, 71, w - 18, 81, 30, r=1), q.rect(18, 120, w - 18, 148, 170, r=3)), 2)
    a = ilumina(d.a(), alt, 5, 0.6)
    x, y = malla(h * SS, w * SS)
    cr = mascara(w, h, lambda q: q.rect(13, 12, w - 13, 111, 255, r=9))
    a = a + (cr * (0.13 * suave(-np.abs((x * 0.9 + y * 0.55) / SS - 62), -14, -9) + 0.06 * suave(-np.abs((x * 0.9 + y * 0.55) / SS - 86), -5, -2)))[..., None]
    a = a * (1 - 0.18 * cr * suave(ruido(h * SS, w * SS, 60, rng, 4), 0.2, 2))[..., None]
    return mugre(a, rng, '#6a5a40', 0.3, 40, 0.3)


@celda('lavadora')
def _lavadora(w, h, rng):
    H, W = h * SS, w * SS
    x, y = malla(H, W)
    d = Dib(w, h, degradado(H, W, '#e2e1da', '#d2d0c6'))
    d.rect(0, 0, w, 34, '#d6d5cd').rect(8, 5, 52, 29, '#c4c3ba', r=2).txt(30, 13, 'LEVANTE', 'gotica', 7.6, '#3a4a5a', ancho=38).txt(30, 22, 'Superautomática', 'serifi', 6, '#5a5a56', ancho=40)
    d.elipse(w - 26, 17, 12.5, 12.5, '#efeee6', '#a9a79c', 0.6)
    for k in range(16):
        t = k * math.pi / 8
        d.linea([_pol(w - 26, 17, 13.2, t), _pol(w - 26, 17, 15.2, t)], '#5a5a56', 0.5, False)
    d.linea([_pol(w - 26, 17, 3, -1.9), _pol(w - 26, 17, 11, -1.9)], '#3a5a86', 1.7)
    for k, c in enumerate(('#efeee6', '#efeee6', '#c94a34')):
        d.rect(62 + k * 15, 12, 73 + k * 15, 22, c, r=1.6, borde='#a9a79c', g=0.5)
    for k, t in enumerate(('frío', 'media', 'ON')):
        d.txt(67.5 + k * 15, 27, t, 'estrechar', 5.6, '#5a5a56')
    cx, cy = w / 2, 116
    d.elipse(cx, cy, 58, 58, '#c9c8be').elipse(cx, cy, 53, 53, '#a9a89e').elipse(cx, cy, 47, 47, '#4a4c4c').elipse(cx, cy, 43, 43, '#1f2426')
    a = d.a()
    r = np.hypot(x / SS - cx, y / SS - cy)                                             # ropa a medio lavar tras el cristal
    ropa = ruido(H, W, 120, rng, 2)
    pl = ruido(H, W, 46, rng, 4, ax=2.6) - 1.2 * np.exp(-(ruido(H, W, 60, rng, 2, ax=2) / 0.22) ** 2)
    co = np.where((ropa > 0.5)[..., None], f('#8a9aa8'), np.where((ropa < -0.9)[..., None], f('#8a5a50'), f('#cfcabc')))
    dentro = (r < 43) & (y / SS > cy - 4 + 5 * np.sin(x / SS * 0.11))
    a = np.where(dentro[..., None], co * np.clip(0.50 + 0.15 * pl, 0.1, 1)[..., None], a)
    a = np.where((r < 43)[..., None], a * (0.55 + 0.45 * suave(-r, -43, -22))[..., None], a)
    a = a + (((r < 43) * (0.28 * np.exp(-(((x / SS - cx + 15) / 9) ** 2 + ((y / SS - cy + 20) / 13) ** 2)) + 0.10 * np.exp(-((r - 38) / 2.0) ** 2) * (y / SS < cy))))[..., None]
    d = Dib(w, h, a)
    d.rect(cx + 44, cy - 10, cx + 56, cy + 10, '#b9b8ae', r=3)
    d.rect(10, 190, 62, 214, '#d2d1c8', r=2, borde='#a9a89e', g=0.6).elipse(36, 202, 5, 5, '#c4c3ba', '#97968c', 0.6)
    alt = Dib(w, h, 0, 'L')
    alt.rect(1, 1, w - 1, 33, 150, r=2).rect(1, 35.5, w - 1, 219, 150, r=2).rect(8, 5, 52, 29, 110, r=2).elipse(w - 26, 17, 12.5, 12.5, 255)
    for k in range(3):
        alt.rect(62 + k * 15, 12, 73 + k * 15, 22, 230, r=1.6)
    alt.elipse(cx, cy, 58, 58, 210).elipse(cx, cy, 52, 52, 250).elipse(cx, cy, 47, 47, 70).elipse(cx, cy, 43, 43, 100).rect(cx + 44, cy - 10, cx + 56, cy + 10, 255, r=3).rect(10, 190, 62, 214, 120, r=2)
    a = ilumina(d.a(), desenfoca(alt.a(), 2.0), 5.5, 0.55, 10)
    a = churretes(a, rng, 7, '#8a5a2c', 0.45, 0.25, 0.75, 0.76, 0.24, 3)
    a = rozaduras(a, rng, '#7a4a2c', 0.8, 4, 2.7, borde=3)
    return mugre(a, rng, '#8a7a58', 0.18, 90, 0.35)


@celda('cocina')
def _cocina(w, h, rng):
    """Encimera de gas vista desde arriba; el frente (mandos) queda abajo."""
    H, W = h * SS, w * SS
    a = np.zeros((H, W, 3), F32) + f('#b9b8b0')
    a = a * (1 + 0.035 * ruido(H, W, 40, rng, 3, ax=12, ay=0.15))[..., None]
    d = Dib(w, h, a)
    alt = Dib(w, h, 90, 'L')
    d.rect(3, 3, w - 3, h - 3, None, r=5, borde='#96958c', g=1)
    alt.rect(3, 3, w - 3, h - 3, 170, r=5).rect(8, 8, w - 8, h - 30, 90, r=6)
    q = ((46, 46, 19), (130, 46, 15), (46, 108, 15), (130, 108, 22))
    for x, y, r in q:
        d.elipse(x, y, r * 1.45, r * 1.45, '#a3a198').elipse(x, y, r, r, '#c9b88a').elipse(x, y, r * 0.86, r * 0.86, '#6a675e').elipse(x, y, r * 0.72, r * 0.72, '#2a2826').elipse(x, y, r * 0.60, r * 0.60, '#34312e')
        for k in range(24):
            t = k * math.pi / 12
            d.elipse(*_pol(x, y, r * 0.93, t), 0.6, 0.6, '#3a3630')
        alt.elipse(x, y, r * 1.45, r * 1.45, 60).elipse(x, y, r, r, 150).elipse(x, y, r * 0.72, r * 0.72, 210)
    gr = Dib(w, h, 0, 'L')
    for x0, x1 in ((12, 84), (92, 164)):
        gr.rect(x0, 12, x1, 142, None, r=6, borde=255, g=3.4).rect(x0, 75.4, x1, 78.6, 255)
        for x, y, r in q:
            if x0 < x < x1:
                for k in range(4):
                    t = math.pi / 4 + k * math.pi / 2
                    ex, ey = (x0 if math.cos(t) < 0 else x1), (12 if math.sin(t) < 0 else 142) if (y < 77) == (math.sin(t) < 0) else 77
                    gr.linea([_pol(x, y, r * 0.45, t), (x + (ex - x) * 0.72, y + (ey - y) * 0.86)], 255, 3.2)
                for k in range(4):
                    t = k * math.pi / 2
                    e = (x0 if k == 2 else x1, y) if k % 2 == 0 else (x, (12 if y < 77 else 77) if k == 3 else (77 if y < 77 else 142))
                    gr.linea([_pol(x, y, r * 0.5, t), e], 255, 3.2)
    for k in range(5):
        x = 30 + k * 29
        d.elipse(x + 1, h - 15, 9, 9, (40, 36, 30, 120)).elipse(x, h - 16, 8.4, 8.4, '#2c2a28').rect(x - 1.8, h - 24, x + 1.8, h - 8, '#45423e', r=1.4).rect(x - 0.6, h - 24, x + 0.6, h - 19, '#e6e2d6')
        alt.elipse(x, h - 16, 8.4, 8.4, 200).rect(x - 1.8, h - 24, x + 1.8, h - 8, 255, r=1.4)
    a = ilumina(d.a(), desenfoca(alt.a(), 2), 5, 0.6)
    gra = np.zeros((H, W), F32)                                                       # grasa quemada alrededor de los fuegos
    x_, y_ = malla(H, W)
    for x, y, r in q:
        rr = np.hypot(x_ / SS - x, y_ / SS - y) / r
        gra += np.exp(-((rr - 1.35) / 0.55) ** 2) * suave(ruido(H, W, 26, rng, 4), -0.4, 1.8)
    a = a * (1 - np.clip(gra * 0.75, 0, 0.8)[..., None] * (1 - f('#4a2e18')))
    m = gr.a()
    a = sombra(a, m, 6, 9, 5, 0.6)
    a = mezcla(a, f('#1f1d1c') * (1 + 0.5 * suave(ruido(H, W, 9, rng, 3), 0.4, 2))[..., None], m)
    a = ilumina(a, desenfoca(m, 2.2), 2.4, 0.0)
    a = rozaduras(a, rng, '#5a3a20', 0.55, 9, 2.4)
    return mugre(a, rng, '#7a5a30', 0.3, 50)


@celda('horno')
def _horno(w, h, rng):
    H, W = h * SS, w * SS
    a = (np.zeros((H, W, 3), F32) + f('#b9b8b0')) * (1 + 0.03 * ruido(H, W, 40, rng, 3, ax=14, ay=0.12))[..., None]
    d = Dib(w, h, a)
    alt = Dib(w, h, 60, 'L')
    alt.rect(1, 1, w - 1, 33, 160, r=2).rect(1, 36, w - 1, h - 2, 170, r=3).rect(20, 58, w - 20, h - 18, 60, r=5)
    d.rect(20, 58, w - 20, h - 18, '#17171a', r=5)
    d.rect(66, 8, 110, 26, '#141a18', r=2).txt(88, 17.4, '12:41', 'mono', 15, '#e2882c')
    for k, x in enumerate((20, 46, 130, 156)):
        d.elipse(x + 1, 18, 10, 10, (30, 26, 22, 130)).elipse(x, 17, 9, 9, '#2c2a28').rect(x - 1.8, 8.6, x + 1.8, 25.4, '#45423e', r=1.4).rect(x - 0.6, 9, x + 0.6, 14, '#e6e2d6')
        alt.elipse(x, 17, 9, 9, 230)
        for j in range(9):
            t = -2.4 + j * 0.6 - math.pi / 2 + 0.0
            d.elipse(*_pol(x, 17, 11.8, t), 0.45, 0.45, '#3a3630')
    a = d.a()
    x, y = malla(H, W)
    vi = mascara(w, h, lambda q: q.rect(24, 62, w - 24, h - 22, 255, r=4))
    ins = np.zeros((H, W, 3), F32) + f('#2a211c')
    ins = ins * (0.6 + 0.8 * suave(y / SS, 60, 120))[..., None]
    for yy in (84, 104):
        ins = mezcla(ins, f('#77746a'), (np.abs(y / SS - yy) < 0.7).astype(F32) * 0.8)
        ins = mezcla(ins, f('#5a574e'), ((np.abs(y / SS - yy - 1.5) < 1.4) & ((x / SS) % 5 < 0.8)).astype(F32) * 0.7)
    a = mezcla(a, ins, vi)
    d = Dib(w, h, a)
    d.rect(16, 43.5, w - 16, 49.5, '#d8d6cc', r=3).rect(18, 44, w - 18, 45.6, '#f3f1e8', r=1)
    alt.rect(16, 43, w - 16, 50, 255, r=3)
    d.txt(w / 2, h - 9.6, 'BRASERO 60', 'gotica', 8, '#4a4842', entre=1)
    a = ilumina(sombra(d.a(), mascara(w, h, lambda q: q.rect(16, 43.5, w - 16, 49.5, 255, r=3)), 3, 16, 5, 0.55), desenfoca(alt.a(), 2), 5, 0.6)
    a = a + (vi * 0.10 * suave(-np.abs((x + y * 0.6) / SS - 92), -22, -14))[..., None]
    a = churretes(a, rng, 8, '#6a4422', 0.55, 0.15, 0.85, 0.42, 0.5, 4)
    return mugre(a, rng, '#6a4a28', 0.28, 50, 0.3)


# ------------------------------------------------------------------------------------------------ portal
@celda('buzones')
def _buzones(w, h, rng):
    d = Dib(w, h, '#4a4640')
    alt = Dib(w, h, 20, 'L')
    pap, tin = Dib(w, h, 0, 'L'), Dib(w, h, 0, 'L')
    vec = (('BAJO A', 'Quintanilla'), ('BAJO B', 'Bar El Rincón'), ('1º A', 'Morcillo Vela'), ('1º B', 'T. Escandell'), ('2º A', 'Fam. Peñarrubia'), ('2º B', 'C. Montánchez'), ('3º A', 'Vda. de Alpañés'), ('3º B', ''),
           ('4º A', 'Lloréns y Gea'), ('4º B', 'R. Zapatero'), ('ÁTICO', 'Marisa y Tono'), ('', 'COMUNIDAD'))
    abierto = 7
    cartas = {2: 1, 4: 2, 9: 3, 6: 1}
    for i, (p, n) in enumerate(vec):
        x, y = 5 + (i % 4) * 78, 5 + (i // 4) * 61.5
        X, Y = x + 74, y + 57.5
        if i == abierto:                                                             # sin puerta: se la llevaron
            d.rect(x, y, X, Y, '#1a1816').rect(x + 3, y + 5, X - 3, Y - 2, '#2a2724')
            d.poli([(x + 10, Y - 4), (x + 50, Y - 9), (x + 56, Y - 4)], '#cfc9b8').poli([(x + 22, Y - 4), (x + 60, Y - 6), (x + 64, Y - 3)], '#d8b86a')
            continue
        d.rect(x, y, X, Y, '#a9a596', r=1.5)
        alt.rect(x, y, X, Y, 170, r=1.5)
        d.rect(x + 9, y + 8, X - 9, y + 15, '#1c1a18', r=1)
        alt.rect(x + 7, y + 6, X - 7, y + 17, 235, r=2).rect(x + 9, y + 8, X - 9, y + 15, 20, r=1)
        for k in range(cartas.get(i, 0)):
            q = x + 13 + k * 14
            d.poli([(q, y + 14), (q + 24, y + 13), (q + 25, y + 4 + k), (q + 1, y + 3 + k * 1.5)], ('#e6e0cf', '#d9c48a', '#cfd6d8')[k])
            d.linea([(q + 1, y + 3 + k * 1.5), (q + 13, y + 9), (q + 25, y + 4 + k)], '#9a9484', 0.4)
        d.rect(x + 11, y + 23, X - 11, y + 42, '#e9e3cf').rect(x + 11, y + 23, X - 11, y + 42, None, borde='#6a665a', g=0.8)
        alt.rect(x + 10, y + 22, X - 10, y + 43, 215)
        d.txt(x + 37, y + 27.4, p, 'estrecha', 6.4, '#8a2a22') if p else None
        if i in (1, 4, 11):
            d.txt(x + 37, y + 35.8 if p else y + 32.5, n, 'estrecha', 8.6 if p else 9.5, '#24221f', ancho=47)
        elif n:
            mano(tin, x + 37, y + 39, n, 6.0, rng, 0.8, anc='m', ancho=46)
        d.elipse(x + 37, y + 49.6, 4.0, 4.0, '#c9c5b8').elipse(x + 37, y + 49.6, 1.5, 1.5, '#2a2826').rect(x + 36.6, y + 49.6, x + 37.4, y + 52, '#2a2826')
        alt.elipse(x + 37, y + 49.6, 4.0, 4.0, 255)
        if i in (0, 5, 8):
            d.rect(x + 14, y + 17, X - 14, y + 21.6, '#c9b04a').txt(x + 37, y + 19.4, 'PUBLICIDAD NO, GRACIAS', 'estrecha', 4.2, '#24221f', ancho=42)
    a = rotulador(d.a(), tin.a(), '#2a3a78', rng)
    a = a * (1 + 0.035 * ruido(h * SS, w * SS, 8, rng, 2))[..., None]
    a = ilumina(a, desenfoca(alt.a(), 1.5) + 0.05 * ruido(h * SS, w * SS, 70, rng, 2), 4.5, 0.65)
    a = rasguños(a, rng, 60, '#d8d4c4', 0.3, 26)
    a = rozaduras(a, rng, '#6a4a34', 0.6, 5, 2.7, borde=4)
    return mugre(a, rng, '#4a3a28', 0.35, 60, 0.2)


@celda('telefonillo')
def _telefonillo(w, h, rng):
    H, W = h * SS, w * SS
    a = (np.zeros((H, W, 3), F32) + f('#a9a79c')) * (1 + 0.05 * ruido(H, W, 30, rng, 3, ax=0.12, ay=9))[..., None]
    d = Dib(w, h, a)
    alt = Dib(w, h, 60, 'L')
    alt.rect(2, 2, w - 2, h - 2, 180, r=4)
    for i in range(7):                                                                # rejilla del altavoz
        for j in range(9):
            if (i - 3) ** 2 / 10 + (j - 4) ** 2 / 17 < 1.1:
                d.elipse(w / 2 - 24 + j * 6, 16 + i * 5.2, 1.6, 1.6, '#1a1816')
                alt.elipse(w / 2 - 24 + j * 6, 16 + i * 5.2, 1.9, 1.9, 40)
    for i, (p, q) in enumerate((('4º A', '4º B'), ('3º A', '3º B'), ('2º A', '2º B'), ('1º A', '1º B'), ('BAJO', 'PORT.'))):
        y = 62 + i * 20
        for s, t in enumerate((p, q)):
            x = 8 + s * 33
            d.rect(x, y, x + 20, y + 13, '#e6dfc4' if (i, s) != (2, 1) else '#cfae5a', borde='#6a675c', g=0.6).txt(x + 10, y + 6.6, t, 'estrecha', 7.4, '#2a2824', ancho=17)
            d.elipse(x + 26, y + 6.5, 4.3, 4.3, '#d8d6cc').elipse(x + 26, y + 6.5, 3.0, 3.0, '#8f8d82' if (i + s) % 3 else '#7a776c')
            alt.elipse(x + 26, y + 6.5, 4.4, 4.4, 255).rect(x, y, x + 20, y + 13, 120)
    d.txt(w / 2, h - 11, 'LLAME Y ESPERE', 'estrecha', 6.2, '#3a3832', entre=0.3)
    for x, y in ((7, 7), (w - 7, 7), (7, h - 7), (w - 7, h - 7)):
        tornillo(d, x, y, 2.0)
    a = ilumina(d.a(), desenfoca(alt.a(), 1.3), 4.5, 0.6)
    x, y = malla(H, W)
    a = a * (1 - 0.28 * np.exp(-(((x / SS - 40) / 26) ** 2 + ((y / SS - 112) / 44) ** 2)) * suave(ruido(H, W, 18, rng, 4), -0.2, 1.8))[..., None]
    a = rasguños(a, rng, 22, '#e6e4da', 0.35, 30)
    return mugre(a, rng, '#4a3c28', 0.4, 30, 0.25)


def _renglones(d, x, y, an, n, paso, rng, c=(48, 45, 41, 190), g=1.1, ult=0.55):
    for i in range(n):
        xx, tope = x, x + an * (ult if i == n - 1 else rng.uniform(0.93, 1.0))
        while xx < tope - 1:
            L = min(rng.uniform(2, 8), tope - xx)
            d.rect(xx, y + i * paso, xx + L, y + i * paso + g, c)
            xx += L + 1.0


def _sello(d, x, y, r, c, t1, t2, giro, rng):
    q = Dib(r * 2 + 4, r * 2 + 4, 0, 'L')
    k = r + 2
    q.elipse(k, k, r, r, None, 255, 1.1).elipse(k, k, r * 0.68, r * 0.68, None, 255, 0.6)
    n = len(t1)
    for i, ch in enumerate(t1):
        t = -math.pi / 2 + (i - (n - 1) / 2) * min(0.36, 5.2 / n)
        q.txt(k + math.cos(t) * r * 0.84, k + math.sin(t) * r * 0.84, ch, 'estrecha', r * 0.32, 255, giro=-math.degrees(t) - 90)
    q.txt(k, k, t2, 'estrecha', r * 0.42, 255, ancho=r * 1.2)
    m = arr(q.im.rotate(giro, Image.BICUBIC))
    m = m * suave(ruido(*m.shape, 8, rng, 3), -1.6, 0.2) * 0.75
    im = Image.new('RGB', q.im.size, rgb(c))
    d.pega(im, x - k, y - k, Image.fromarray((m * 255).astype(np.uint8)))


@celda('aviso_portal')
def _aviso(w, h, rng):
    d = Dib(w, h, '#ece7d8')
    d.poli([(9, 8), (21, 8), (21, 17), (15, 22), (9, 17)], '#2c5a86').poli([(11, 14), (15, 10), (19, 14)], '#d8b04a')
    d.txt(26, 12, 'AYUNTAMIENTO', 'estrecha', 9, '#24221f', 'lm', 78).txt(26, 20, 'Protección Civil', 'estrechar', 6.8, '#24221f', 'lm')
    d.rect(6, 27, w - 6, 45, '#a8261e').txt(w / 2, 36.2, 'AVISO URGENTE', 'estrecha', 14, '#f3eee0', ancho=94)
    d.txt(w / 2, 54, 'EVACUACIÓN DEL EDIFICIO', 'estrecha', 9, '#24221f', ancho=98)
    d.txt(w / 2, 63, 'Miércoles 13, antes de las 18 h', 'sansb', 6.6, '#24221f', ancho=98)
    _renglones(d, 8, 70, 96, 5, 4.0, rng)
    for i, t in enumerate(('Cierre el gas y el agua.', 'Lleve documentos y medicinas.', 'No use el ascensor.')):
        d.elipse(11, 96 + i * 8.4, 1.1, 1.1, '#24221f').txt(15, 96 + i * 8.4, t, 'estrecha', 7.2, '#24221f', 'lm', 90)
    _renglones(d, 8, 121, 96, 3, 4.0, rng)
    d.txt(8, 141, 'Punto de encuentro:', 'estrechar', 6.8, '#24221f', 'lm').txt(8, 149, 'PLAZA MAYOR', 'estrecha', 9, '#a8261e', 'lm')
    _sello(d, 87, 141, 14.5, '#3a4a8a', 'PROTECCIÓN CIVIL', 'URGENTE', 14, rng)
    a = dobleces(d.a(), rng, (), (0.34, 0.67), 0.08, '#f3efe2', 0.3, 14)
    a = solera(a, rng, '#e0cfa2', 0.12, 0.6, 0.4, 100)
    a = a * (1 + 0.03 * ruido(h * SS, w * SS, 60, rng, 3))[..., None]
    d = Dib(w, h, a)
    celo(d, w / 2, 3, 30, 8, 2)
    return d.a()


@celda('tablon')
def _tablon(w, h, rng):
    H, W = h * SS, w * SS
    b, idn = celdillas(H, W, 9, rng)                                                   # corcho
    t = np.random.default_rng(5).random(idn.max() + 1).astype(F32)[idn]
    a = f('#a87a4a') * (0.72 + 0.42 * t)[..., None] * (0.80 + 0.20 * suave(b, 0, 1.6))[..., None]
    a = np.where((t > 0.93)[..., None], f('#5a3a20'), a) * (1 + 0.05 * ruido(H, W, 120, rng, 3))[..., None]
    d = Dib(w, h, a)

    def papel(x, y, pw, ph, g, fn, c='#ece7d8', pins=(('#b03a2e', 0.5, 0.06),), alab=0.0):
        nonlocal d
        q = Dib(pw, ph, c)
        fn(q)
        m = Dib(pw, ph, 255, 'L')
        qa = q.a() * (1 + 0.025 * ruido(ph * SS, pw * SS, 40, rng, 3))[..., None]
        yy = np.linspace(0, 1, int(ph * SS))[:, None]
        qa = qa * (1 - alab * yy ** 5)[..., None]
        qi, mi = img(qa).rotate(g, Image.BICUBIC, expand=True), m.im.rotate(g, Image.BICUBIC, expand=True)
        px, py = int(x * SS), int(y * SS)
        base = Image.new('L', (W, H), 0)
        base.paste(mi, (px, py))
        d = Dib(w, h, sombra(d.a(), arr(base), 5, 8, 5, 0.55))
        d.im.paste(qi, (px, py), mi)
        d = Dib(w, h, arr(d.im))
        for col, u, v in pins:
            chincheta(d, x + u * qi.width / SS, y + v * qi.height / SS, col)

    def junta(q):
        q.txt(45, 9.5, 'COMUNIDAD DE PROPIETARIOS', 'estrecha', 6.8, '#24221f', ancho=68).txt(45, 17.5, 'Calle del Sol, 12', 'serifi', 7, '#24221f')
        q.txt(45, 29, 'JUNTA ORDINARIA', 'estrecha', 11, '#24221f', ancho=80).txt(45, 38.5, 'martes 19 · 20:30 h · portal', 'sansb', 5.8, '#24221f', ancho=80)
        _renglones(q, 7, 46, 76, 8, 4.4, rng)
        for i, t in enumerate(('1. Derrama del tejado', '2. Goteras del 3º B', '3. Ruegos y preguntas')):
            q.txt(8, 88 + i * 7.6, t, 'estrecha', 6.8, '#24221f', 'lm')
        q.linea([(54, 117), (58, 111), (61, 118), (66, 110), (70, 117), (80, 113)], '#2a3a78', 0.8)
    papel(20, 14, 90, 124, 1.5, junta, pins=(('#b03a2e', 0.07, 0.035), ('#3c6a8c', 0.94, 0.03)))

    def asc(q):
        m = Dib(q.w, q.h, 0, 'L')
        mano(m, q.w / 2, 27, 'NO FUNCIONA', 14, rng, 2.4, anc='m', ancho=100)
        mano(m, q.w / 2, 46, 'EL ASCENSOR', 15, rng, 2.4, anc='m', ancho=100)
        mano(m, q.w / 2, 61, 'avisado el lunes, otra vez', 6.6, rng, 0.9, anc='m', ancho=100)
        q.im = img(rotulador(q.a(), m.a(), '#1f1d1c', rng))
        q.d = ImageDraw.Draw(q.im, 'RGBA')
    papel(120, 12, 112, 70, -2.2, asc, '#e6d98a', (('#5a7a4a', 0.5, 0.05),))

    def gata(q):
        q.txt(39, 10, 'SE BUSCA GATA', 'cond', 9.5, '#24221f', ancho=70)
        q.rect(8, 18, 70, 66, '#9fa6a0')
        q.elipse(41, 58, 21, 14, '#4a4440').elipse(34, 39, 11.5, 10, '#4a4440').poli([(24, 36), (25, 22), (33, 31)], '#4a4440').poli([(37, 30), (44, 22), (45, 36)], '#4a4440')
        q.elipse(30, 38, 2.1, 2.5, '#d8c04a').elipse(39, 38, 2.1, 2.5, '#d8c04a').elipse(30, 38, 0.6, 2.1, '#1d1a18').elipse(39, 38, 0.6, 2.1, '#1d1a18').elipse(34.5, 42.6, 1.2, 0.9, '#c98a80')
        q.elipse(34, 53, 7, 8, '#e0dbcc')
        for s in (-1, 1):
            q.linea([(34.5 + s * 3, 43), (34.5 + s * 14, 41)], '#e0dbcc', 0.4).linea([(34.5 + s * 3, 44), (34.5 + s * 14, 46)], '#e0dbcc', 0.4)
        q.txt(39, 74, 'Atiende por «Canela»', 'sansb', 6.4, '#24221f', ancho=68).txt(39, 83, 'Se gratificará', 'estrecha', 8.5, '#a8261e').txt(39, 92, 'Tel. 600 000 000 · 2º A', 'estrecha', 6.8, '#24221f', ancho=68)
    papel(128, 100, 78, 100, 2.6, gata, '#e6e3da', (('#c9a53a', 0.5, 0.04),))

    def clases(q):
        q.txt(47, 13, 'CLASES DE GUITARRA', 'gorda', 11, '#24407a', ancho=86).txt(47, 25, 'todos los niveles', 'serifi', 8.5, '#24221f').txt(47, 36, 'Patio de vecinos, 4º A', 'estrecha', 7, '#24221f')
        _renglones(q, 9, 43, 76, 3, 4.4, rng)
        for k in range(9):
            if k in (2, 3, 6):
                q.rect(3 + k * 9.8, 60, 12.8 + k * 9.8, 86, '#8a6238')
                continue
            q.rect(3 + k * 9.8, 60, 12.6 + k * 9.8, 86, '#ece7d8', borde='#8f897a', g=0.3).txt(7.8 + k * 9.8, 72.5, '600 000 000', 'estrecha', 5.4, '#24221f', giro=90)
    papel(238, 14, 94, 88, 1.8, clases, '#ece7d8', (('#3c6a8c', 0.5, 0.05),))

    def turnos(q):
        q.txt(55, 9.5, 'TURNOS DE LIMPIEZA · AGOSTO', 'estrecha', 8, '#24221f', ancho=86)
        for i in range(7):
            q.linea([(6, 17 + i * 11), (104, 17 + i * 11)], '#4a4640', 0.45)
        for x in (6, 34, 58, 81, 104):
            q.linea([(x, 17), (x, 83)], '#4a4640', 0.45)
        m = Dib(q.w, q.h, 0, 'L')
        for i, r in enumerate((('sem.', 'esc.', 'portal', 'patio'), ('4-10', '1º A', '1º B', '2º A'), ('11-17', '2º B', '3º A', '4º A'), ('18-24', '4º B', '1º A', '1º B'), ('25-31', '2º A', '2º B', '3º A'))):
            for j, t in enumerate(r):
                mano(m, (9, 38, 61, 84)[j], 25.8 + i * 11, t, 5.6, rng, 0.75)
        q.im = img(rotulador(q.a(), m.a(), '#2a3a78', rng))
        q.d = ImageDraw.Draw(q.im, 'RGBA')
        q.poli([(6, 28), (104, 28), (104, 39), (6, 39)], (230, 214, 90, 90))
    papel(218, 118, 110, 88, -1.6, turnos, '#f0ecdf', (('#b03a2e', 0.045, 0.06), ('#b03a2e', 0.955, 0.04)))

    def nota(q):
        m = Dib(q.w, q.h, 0, 'L')
        for i, t in enumerate(('Por favor, cierren', 'la puerta. Gracias')):
            mano(m, 7, 15 + i * 12, t, 7.6, rng, 1.0, ancho=82)
        q.im = img(rotulador(q.a(), m.a(), '#26242a', rng))
        q.d = ImageDraw.Draw(q.im, 'RGBA')
    papel(226, 209, 96, 33, 1.6, nota, '#d9c4a8', (('#5a7a4a', 0.95, 0.16),), 0.12)

    def oficial(q):
        q.rect(0, 0, q.w, 15, '#a8261e').txt(q.w / 2, 7.8, 'EVACUACIÓN', 'estrecha', 11.5, '#f3eee0', ancho=54)
        q.txt(q.w / 2, 23, 'Miércoles 13', 'estrecha', 9.5, '#24221f').txt(q.w / 2, 32, 'antes de las 18 h', 'estrecha', 8, '#24221f')
        _renglones(q, 6, 39, q.w - 12, 7, 4.2, rng)
        _sello(q, q.w - 17, q.h - 14, 11, '#3a4a8a', 'PROTECCIÓN CIVIL', 'URGENTE', -12, rng)
    papel(33, 146, 76, 88, -2.4, oficial, '#f0ecdf', (('#c9a53a', 0.075, 0.075), ('#3c6a8c', 0.925, 0.045)))
    for x, y, c in ((120, 214, '#b03a2e'), (208, 236, '#c9a53a'), (337, 190, '#3c6a8c')):
        chincheta(d, x, y, c)
    d.rect(0, 0, w, h, None, borde='#a9a79c', g=8)
    alt = desenfoca(mascara(w, h, lambda q: q.rect(0, 0, w, h, None, borde=255, g=8)), 3)
    a = ilumina(d.a(), alt, 5, 0.0)
    x, y = malla(H, W)
    den = np.minimum(np.minimum(x, W - x), np.minimum(y, H - y)) / SS - 8
    a = a * (1 - 0.35 * np.exp(-np.clip(den, 0, None) / 4) * (den > 0))[..., None]
    return solera(a, rng, '#dcc79a', 0.12, 0.6, 0.0, 140)


def _placa(w, h, rng, c, fn, viejo=0.18, borde=None, torn=True):
    """Señal de plástico atornillada: canto, brillo flojo, sol y roces."""
    d = Dib(w, h, c)
    fn(d)
    if borde:
        d.rect(4, 4, w - 4, h - 4, None, r=3, borde=borde, g=1.6)
    if torn:
        for x, y in ((8.5, h / 2), (w - 8.5, h / 2)) if w > h * 1.4 else ((w / 2, 7.5), (w / 2, h - 7.5)):
            tornillo(d, x, y, 1.9)
    alt = alturas(w, h, lambda q: q.rect(0.8, 0.8, w - 0.8, h - 0.8, 255, r=2.5), 1.6)
    a = ilumina(d.a(), alt, 4, 0)
    a = solera(a, rng, '#d8c48a', viejo, 0.8, 0.5, 80)
    a = rasguños(a, rng, 16, '#e6e2d4', 0.25, 26)
    return mugre(a, rng, '#4a3c28', 0.3, 40)


def _llama(d, x, y, s, c):
    d.poli([(x, y - 13 * s), (x + 3 * s, y - 6 * s), (x + 7 * s, y - 8 * s), (x + 8.5 * s, y), (x + 5 * s, y + 6 * s), (x - 5 * s, y + 6 * s), (x - 8.5 * s, y - 0.5 * s), (x - 5 * s, y - 6 * s), (x - 3 * s, y - 3 * s)], c)


@celda('extintor_placa')
def _extintor(w, h, rng):
    def fn(d):
        B, R = '#efeadc', '#b3261f'
        d.rect(30, 38, 54, 92, B, r=7).rect(37, 29, 47, 40, B, r=2).rect(33, 25, 60, 30, B, r=1.5).linea([(47, 28), (61, 24)], B, 3.4)
        d.linea([(38, 30), (27, 36), (23, 48), (23, 64)], B, 3.4).poli([(19, 62), (27, 62), (28.5, 74), (17.5, 74)], B)
        d.rect(34, 54, 50, 70, R)
        _llama(d, 81, 78, 1.75, B)
        _llama(d, 81, 81, 0.85, R)
        d.txt(w / 2, 14.5, 'EXTINTOR', 'estrecha', 11.5, B, entre=0.8, ancho=68)
    return _placa(w, h, rng, '#b3261f', fn, 0.12, '#efeadc')


def _figura(d, x, y, s, c, falda=False):
    d.elipse(x, y - 25 * s, 5.4 * s, 5.4 * s, c)
    if falda:
        d.poli([(x - 5 * s, y - 18 * s), (x + 5 * s, y - 18 * s), (x + 12.5 * s, y + 9 * s), (x - 12.5 * s, y + 9 * s)], c)
        for q in (-1, 1):
            d.linea([(x + q * 6 * s, y - 16 * s), (x + q * 13.5 * s, y + 1 * s)], c, 3.6 * s).rect(x + q * 4.2 * s - 2.4 * s, y + 8 * s, x + q * 4.2 * s + 2.4 * s, y + 26 * s, c)
    else:
        d.rect(x - 8 * s, y - 18 * s, x + 8 * s, y + 4 * s, c, r=3 * s)
        for q in (-1, 1):
            d.linea([(x + q * 9.6 * s, y - 15 * s), (x + q * 10.6 * s, y + 3 * s)], c, 3.8 * s).rect(x + q * 4.2 * s - 3.4 * s, y + 2 * s, x + q * 4.2 * s + 3.4 * s, y + 26 * s, c)


@celda('aseos')
def _aseos(w, h, rng):
    def fn(d):
        c = '#e9dcb8'
        _figura(d, 34, 52, 1.0, c)
        _figura(d, 78, 52, 1.0, c, True)
        d.linea([(56, 22), (56, 80)], c, 1.2)
        d.txt(w / 2, 93, 'ASEOS', 'serif', 16, c, entre=2.2)
    a = _placa(w, h, rng, '#4a2f1e', fn, 0.12, '#c9a45a')
    return a * (1 + 0.05 * ruido(h * SS, w * SS, 30, rng, 3, ax=6, ay=0.4))[..., None]


@celda('no_fumar')
def _nofumar(w, h, rng):
    def fn(d):
        N, R = '#24221f', '#b3261f'
        d.rect(24, 49, 74, 57, N).rect(77, 49, 81, 57, N).rect(83.5, 49, 87, 57, N)
        d.linea([(79, 45), (80, 40), (75, 36), (76, 31)], N, 2.4).linea([(85, 45), (86, 38), (80, 33), (81, 27)], N, 2.4)
        d.elipse(56, 48, 37, 37, None, R, 7.5)
        d.linea([_pol(56, 48, 33, math.radians(45)), _pol(56, 48, 33, math.radians(225))], R, 7.5, False)
        d.txt(w / 2, 97, 'PROHIBIDO FUMAR', 'estrecha', 12.5, N, ancho=94)
    return _placa(w, h, rng, '#ece7d8', fn, 0.32, None, False)


@celda('salida')
def _salida(w, h, rng):
    def fn(d):
        B = '#e6ecd2'
        d.rect(9 + 8, 12, 60, 68, B).rect(23, 18, 54, 68, '#1f7a4c')
        c = B
        d.elipse(43, 25, 4.2, 4.2, c).linea([(41, 32), (36, 46)], c, 7).linea([(41, 32), (51, 36), (55, 31)], c, 3.4).linea([(40, 32), (30, 34), (27, 42)], c, 3.4)
        d.linea([(36, 46), (46, 51), (45, 62)], c, 4).linea([(35, 46), (31, 56), (22, 59)], c, 4)
        d.txt(105, 28, 'SALIDA', 'estrecha', 25, B, ancho=74)
        d.rect(76, 52, 118, 59, B).poli([(116, 43), (134, 55.5), (116, 68)], B)
    a = _placa(w, h, rng, '#1f7a4c', fn, 0.16, None, False)
    x, y = malla(h * SS, w * SS)
    return a * (1.06 - 0.14 * np.abs(x / SS / w - 0.5) * 2)[..., None]


@celda('interruptor')
def _interruptor(w, h, rng):
    d = Dib(w, h, '#dcd8c8')
    d.rect(15, 9.5, 33, 38.5, '#e4e0d2', r=1.5)
    d.elipse(24, 34, 0.9, 0.9, '#c94a34')
    alt = Dib(w, h, 0, 'L')
    alt.rect(1, 1, w - 1, h - 1, 150, r=3).rect(14, 8.5, 34, 39.5, 40, r=2)
    A = desenfoca(alt.a(), 1.6)
    x, y = malla(h * SS, w * SS)
    te = mascara(w, h, lambda q: q.rect(15, 9.5, 33, 38.5, 255, r=1.5))
    A = A + desenfoca(te, 1.2) * (0.25 + 0.55 * np.clip((y / SS - 9) / 30, 0, 1))
    a = ilumina(d.a(), A, 4.2, 0.55, 5)
    a = a * (1 - 0.24 * np.exp(-(((x / SS - 25) / 12) ** 2 + ((y / SS - 15) / 12) ** 2)) * suave(ruido(h * SS, w * SS, 14, rng, 4), -0.6, 1.6))[..., None]
    return mugre(solera(a, rng, '#d8c080', 0.30, 0.5, 0.6, 60), rng, '#4a3c28', 0.35, 20)


@celda('enchufe')
def _enchufe(w, h, rng):
    d = Dib(w, h, '#dcd8c8')
    c = 24
    d.elipse(c, c, 17, 17, '#cfcbba').elipse(c, c, 14.6, 14.6, '#c4c0ae')
    d.elipse(c - 6.8, c, 2.5, 2.5, '#141210').elipse(c + 6.8, c, 2.5, 2.5, '#141210').rect(c - 2, 8.4, c + 2, 13.6, '#a9a79c').rect(c - 2, 34.4, c + 2, 39.6, '#a9a79c')
    tornillo(d, c, c, 1.9)
    alt = Dib(w, h, 0, 'L')
    alt.rect(1, 1, w - 1, h - 1, 150, r=3).elipse(c, c, 18.6, 18.6, 215).elipse(c, c, 16, 16, 30).elipse(c - 6.8, c, 2.8, 2.8, 0).elipse(c + 6.8, c, 2.8, 2.8, 0)
    a = ilumina(d.a(), desenfoca(alt.a(), 1.5), 4.2, 0.6, 6)
    q = suave(-np.hypot(malla(h * SS, w * SS)[0] / SS - 33, malla(h * SS, w * SS)[1] / SS - 20), -9, -3)
    a = a * (1 - 0.30 * q * suave(ruido(h * SS, w * SS, 10, rng, 3), -0.5, 1.6))[..., None]           # chamuscado de algún cortocircuito
    return mugre(solera(a, rng, '#d8c080', 0.32, 0.5, 0.6, 60), rng, '#4a3c28', 0.35, 20)


# ------------------------------------------------------------------------------------------------ telas
def _nudos(a, rng, px=3.4, py=3.0, k=0.16, pelo=0.07):
    """Nudo de alfombra o tejido: grano en filas."""
    h, w = a.shape[:2]
    x, y = malla(h, w)
    t = np.sin(x * 2 * math.pi / px + (np.floor(y / py) % 2) * math.pi) * np.sin(y * 2 * math.pi / py)
    return a * (1 + k * 0.5 * t + pelo * ruido(h, w, 2.4, rng, 1))[..., None]


def _flecos(a, rng, lado, largo, c='#d8cba8', hueco='#3a2c20', paso=11):
    """Cordones sueltos en un borde («i» izquierda, «d» derecha, «a» arriba, «b» abajo); largo en px de trabajo."""
    h, w = a.shape[:2]
    x, y = malla(h, w)
    u, v = {'i': (largo - x, y), 'd': (x - (w - largo), y), 'a': (largo - y, x), 'b': (y - (h - largo), x)}[lado]
    s = rng.random() * 9
    q = (v + 4.5 * np.sin(u * 0.05 + np.floor(v / paso) * 1.9 + s) * np.clip(u / largo, 0, 1)) / paso
    tubo = np.sin((q % 1) * math.pi)
    lar = 0.72 + 0.28 * np.sin(np.floor(q) * 12.9898) ** 2
    m = (tubo > 0.42) & (u < largo * lar)
    co = f(c) * (0.50 + 0.55 * tubo)[..., None] * (0.92 + 0.10 * np.sin(u * 0.8 + q * 6))[..., None]
    fl = np.where(m[..., None], co, f(hueco) * (0.8 + 0.2 * tubo)[..., None])
    nudo = (u > 0) & (u < 7)
    fl = np.where(nudo[..., None], f(c) * (0.7 + 0.3 * tubo)[..., None], fl)
    return np.where((u > 0)[..., None], fl, a)


@celda('alfombra_a')
def _alfombra(w, h, rng):
    """Alfombra de medallón, de dibujo propio; flecos en los lados cortos."""
    W2, H2 = w / 2, h / 2
    gr, az, cr, oc, ve, os_ = '#7a2620', '#26344e', '#d2c096', '#b0803a', '#4a5a42', '#2a1c18'
    d = Dib(w, h, gr)

    def sim(fn):                                                                      # cuatro cuadrantes
        for sx in (-1, 1):
            for sy in (-1, 1):
                fn(lambda x, y: (W2 + sx * x, H2 + sy * y))

    def flor(P, x, y, r, c1, c2):
        for k in range(8):
            d.elipse(*P(*_pol(x, y, r * 0.62, k * math.pi / 4)), r * 0.32, r * 0.32, c1)
        d.elipse(*P(x, y), r * 0.36, r * 0.36, c2)
    ax, ay = W2 - 11, H2 - 2                                                           # semiejes sin los flecos
    for m, c in ((0, os_), (3, oc), (6, az), (34, oc), (37, cr), (40, gr)):
        d.rect(W2 - ax + m, H2 - ay + m, W2 + ax - m, H2 + ay - m, c)
    n = 9
    for k in range(-n, n + 1):                                                         # cenefa ancha
        for s in (-1, 1):
            x, y = W2 + k * (ax - 20) / n, H2 + s * (ay - 20)
            if k % 2:
                for q in range(8):
                    d.elipse(*_pol(x, y, 6.2, q * math.pi / 4), 2.6, 2.6, cr if q % 2 else '#b34a38')
                d.elipse(x, y, 3, 3, oc)
            else:
                d.poli([(x - 8, y), (x, y - 9), (x + 8, y), (x, y + 9)], ve).poli([(x - 4.6, y), (x, y - 5.4), (x + 4.6, y), (x, y + 5.4)], cr).elipse(x, y, 1.8, 1.8, gr)
    n = 5
    for k in range(-n, n + 1):
        for s in (-1, 1):
            x, y = W2 + s * (ax - 20), H2 + k * (ay - 20) / n
            if (k + n) % 2:
                for q in range(8):
                    d.elipse(*_pol(x, y, 6.2, q * math.pi / 4), 2.6, 2.6, cr if q % 2 else '#b34a38')
                d.elipse(x, y, 3, 3, oc)
            else:
                d.poli([(x - 8, y), (x, y - 9), (x + 8, y), (x, y + 9)], ve).poli([(x - 4.6, y), (x, y - 5.4), (x + 4.6, y), (x, y + 5.4)], cr).elipse(x, y, 1.8, 1.8, gr)
    for k in range(64):
        t = k / 64
        d.rect(W2 - ax + 35 + t * (2 * ax - 72), H2 - ay + 34.6, W2 - ax + 36.4 + t * (2 * ax - 72), H2 - ay + 36.6, os_).rect(W2 - ax + 35 + t * (2 * ax - 72), H2 + ay - 36.6, W2 - ax + 36.4 + t * (2 * ax - 72), H2 + ay - 34.6, os_)
    X, Y = ax - 40, ay - 40

    def cuad(P):
        d.poli([P(X, Y), P(X - 62, Y), P(X - 52, Y - 14), P(X - 34, Y - 18), P(X - 24, Y - 34), P(X - 8, Y - 40), P(X, Y - 54)], az)
        d.linea([P(X - 62, Y), P(X - 52, Y - 14), P(X - 34, Y - 18), P(X - 24, Y - 34), P(X - 8, Y - 40), P(X, Y - 54)], oc, 1.6)
        flor(P, X - 15, Y - 13, 9, cr, oc)
        flor(P, X - 38, Y - 7, 5, '#b34a38', cr)
        flor(P, X - 8, Y - 32, 5, '#b34a38', cr)
        d.linea([P(74, 6), P(88, 16), P(92, 30), P(80, 40), P(64, 38)], ve, 1.5)
        d.linea([P(88, 16), P(104, 14), P(112, 4)], ve, 1.5)
        for x, y, r, c in ((92, 30, 6, cr), (64, 38, 5, oc), (104, 14, 5.5, cr), (80, 40, 3.6, '#b34a38'), (112, 3, 4, oc), (40, 46, 5, cr), (20, 50, 3.4, oc)):
            flor(P, x, y, r, c, os_ if c != oc else cr)
        for x, y in ((82, 11), (91, 22), (87, 36), (72, 40), (97, 16), (109, 9)):
            d.elipse(*P(x, y), 2.4, 1.5, ve)
    sim(cuad)
    for r, c in ((1.0, oc), (0.95, az), (0.70, oc), (0.65, cr), (0.42, gr), (0.30, oc), (0.24, az)):
        d.poli([(W2 + math.cos(t) * 66 * r * (1 + 0.10 * math.cos(8 * t)), H2 + math.sin(t) * 44 * r * (1 + 0.10 * math.cos(8 * t))) for t in np.linspace(0, 2 * math.pi, 96)], c)
    for s in (-1, 1):
        d.poli([(W2 + s * 70, H2), (W2 + s * 78, H2 - 7), (W2 + s * 90, H2), (W2 + s * 78, H2 + 7)], oc).poli([(W2, H2 + s * 47), (W2 - 7, H2 + s * 53), (W2, H2 + s * 62), (W2 + 7, H2 + s * 53)], oc)
    for k in range(16):
        t = k * math.pi / 8
        x, y = W2 + math.cos(t) * 54, H2 + math.sin(t) * 36
        d.elipse(x, y, 3.4, 3.0, cr if k % 2 else '#b34a38').elipse(x, y, 1.3, 1.2, oc)
        x, y = W2 + math.cos(t) * 35, H2 + math.sin(t) * 23
        d.elipse(x, y, 2.2, 2.0, gr if k % 2 else az)
    for k in range(8):
        d.linea([(W2, H2), (W2 + math.cos(k * math.pi / 4) * 12, H2 + math.sin(k * math.pi / 4) * 8)], cr, 1.4)
    g = arr(d.im.resize((w * 2, h * 2), Image.BOX).resize((w * SS, h * SS), Image.NEAREST))       # a nudos
    g = g * 0.65 + desenfoca(d.a(), 1.5) * 0.35
    H, W = h * SS, w * SS
    ab = ruido(H, W, 60, rng, 3, ax=12, ay=0.35)                                         # abrash: bandas del tinte
    g = g * (1 + 0.05 * ab)[..., None]
    us = suave(ruido(H, W, 170, rng, 4), 0.2, 2.2)
    g = mezcla(g, g.mean(-1, keepdims=True) * f('#e6d6b8') * 1.25, us * 0.40)
    g = _nudos(g, rng, 6.5, 5.5, 0.22, 0.06)
    g = _flecos(_flecos(g, rng, 'i', 40), rng, 'd', 40)
    return mugre(g, rng, '#5a4a38', 0.30, 130)


@celda('alfombra_b')
def _jarapa(w, h, rng):
    """Jarapa de tiras de trapo: franjas a lo ancho, flecos arriba y abajo."""
    H, W = h * SS, w * SS
    pal = ('#c9b893', '#8a3f34', '#3f5f7a', '#c9963c', '#5a6b4a', '#2f3a48', '#a8674a', '#d8cbaa', '#7a5a6a')
    x, y = malla(H, W)
    y2 = y + 2.2 * ruido(H, W, 90, rng, 2, ax=3)
    a = np.zeros((H, W, 3), F32) + f(pal[0])
    yy = 9 * SS
    k = 0
    gr = []
    while yy < H / 2:
        an = float(rng.choice([4, 6, 6, 10, 16, 22])) * SS
        gr.append((yy, yy + an, pal[(k * 4 + int(rng.integers(0, 3))) % 9] if k % 2 else pal[(0, 7)[k // 2 % 2]]))
        yy += an
        k += 1
    for a0, a1, c in gr:
        for z0, z1 in ((a0, a1), (H - a1, H - a0)):
            a = np.where(((y2 >= z0) & (y2 < z1))[..., None], f(c), a)
    ps = 9.0                                                                           # pasada de trama: tiras de 9 px de trabajo
    fila = np.floor(y2 / ps)
    tr = np.random.default_rng(11).random((int(H / ps) + 4, 64)).astype(F32)
    seg = np.floor((x + fila * 97) / 74).astype(np.int64) % 64
    v = tr[np.clip(fila, 0, tr.shape[0] - 1).astype(np.int64), seg]
    a = a * (0.86 + 0.28 * v)[..., None]
    a = np.where((v > 0.95)[..., None], a * 0.45 + f('#d8cdb2') * 0.5, np.where((v < 0.04)[..., None], a * 0.6 + f('#4a4a52') * 0.3, a))
    urd = 26.0
    cruz = np.sin((x / urd + (fila % 2) * 0.5) * 2 * math.pi)
    lomo = np.sin((y2 / ps % 1) * math.pi) ** 0.6
    a = a * (0.62 + 0.42 * lomo)[..., None] * (1 + 0.13 * cruz * lomo)[..., None]
    a = a * (1 + 0.05 * ruido(H, W, 3, rng, 1))[..., None]
    a = _flecos(_flecos(a, rng, 'a', 34, '#cfc09a', paso=13), rng, 'b', 34, '#cfc09a', paso=13)
    us = suave(ruido(H, W, 150, rng, 4), 0.4, 2.4)
    a = mezcla(a, a.mean(-1, keepdims=True) * f('#d8c8a8') * 1.05, us * 0.45)
    return mugre(a, rng, '#5a4a38', 0.35, 120)


def _hilo(alt, base, hueco, rng, k=5.0, umbral=0.22):
    """Ganchillo a partir de un mapa de hilo 0-1: el hueco deja ver lo de debajo."""
    h, w = alt.shape
    x, y = malla(h, w)
    tor = 0.88 + 0.16 * np.sin(x * 1.1 + y * 1.3)
    a = np.zeros((h, w, 3), F32) + f(base)
    a = a * tor[..., None] * (1 + 0.05 * ruido(h, w, 5, rng, 2))[..., None]
    a = ilumina(a, desenfoca(alt, 1.6), k, 0.35, 5)
    m = suave(desenfoca(alt, 0.9), umbral, umbral + 0.25)
    b = np.zeros((h, w, 3), F32) + f(hueco)
    b = b * (1 - 0.45 * desenfoca(np.roll(np.roll(alt, 3, 0), 2, 1), 2))[..., None]
    return mezcla(b, a, m)


@celda('colcha')
def _colcha(w, h, rng):
    n, L = 8, w / 8
    d = Dib(w, h, 70, 'L')
    for j in range(n):
        for i in range(n):
            cx, cy = (i + 0.5) * L, (j + 0.5) * L
            d.rect(cx - L / 2, cy - L / 2, cx + L / 2, cy + L / 2, 190)
            for r in (14.4, 11.4):
                for k in range(-4, 5):                                                  # bastas: hilera de agujeros
                    for s in (-1, 1):
                        q = k * r / 4.5
                        d.elipse(cx + q, cy + s * r, 0.75, 0.75, 0).elipse(cx + s * r, cy + q, 0.75, 0.75, 0)
            d.elipse(cx, cy, 9.6, 9.6, 20)
            for k in range(8):
                t = k * math.pi / 4 + ((i + j) % 2) * math.pi / 8
                u = _pol(cx, cy, 6.2, t)
                d.elipse(u[0], u[1], 2.7, 2.7, 235)
                d.linea([(cx, cy), u], 200, 1.0)
            d.elipse(cx, cy, 2.6, 2.6, 255)
            for sx in (-1, 1):
                for sy in (-1, 1):
                    d.elipse(cx + sx * 9.6, cy + sy * 9.6, 1.9, 1.9, 250)
    for k in range(n + 1):
        d.linea([(k * L, 0), (k * L, h)], 235, 1.5, False).linea([(0, k * L), (w, k * L)], 235, 1.5, False)
    a = _hilo(ondula(d.a(), rng, 60, 2.2), '#f3ead2', '#a8987a', rng, 3.6)
    a = a * (1 + 0.045 * ruido(h * SS, w * SS, 200, rng, 3))[..., None]                    # pliegues blandos
    return solera(np.clip(a * 1.06, 0, 1), rng, '#dcc18a', 0.24, 0.6, 0.1, 160)


@celda('tapete')
def _tapete(w, h, rng):
    c = w / 2
    d = Dib(w, h, 0, 'L')
    for r0, n, r1 in ((0, 12, 13), (14, 24, 25), (27, 24, 38), (40, 36, 50)):
        d.elipse(c, c, r1, r1, None, 215, 2.0)
        for k in range(n):
            t = 2 * math.pi * k / n
            d.linea([_pol(c, c, r0, t), _pol(c, c, r1, t)], 190, 1.0)
    for k in range(12):
        t = 2 * math.pi * k / 12
        for s in (-1, 1):
            d.elipse(*_pol(c, c, 32, t + s * 0.06), 2.4, 2.4, 245)
        d.elipse(*_pol(c, c, 20, t + math.pi / 12), 1.9, 1.9, 235)
    for k in range(18):
        t = 2 * math.pi * k / 18
        d.elipse(*_pol(c, c, 55, t), 6.6, 6.6, None, 225, 1.8)
        for j in range(5):
            d.linea([_pol(c, c, 50, t), _pol(*_pol(c, c, 55, t), 6.2, t + (j - 2) * 0.62)], 200, 0.8)
        d.elipse(*_pol(c, c, 45, t + math.pi / 18), 2.6, 2.6, 240)
    d.elipse(c, c, 4.6, 4.6, 255)
    a = _hilo(ondula(d.a(), rng, 50, 1.6), '#e2d8c0', '#5a3a22', rng)
    return solera(a, rng, '#d8c090', 0.12, 0.6, 0.0, 120)


def _cuadros(w, h, n, c, base='#e9e4d6', trama=True):
    """Vichy: n cuadros por lado (par, para que case al repetirse)."""
    x, y = malla(h * SS, w * SS)
    p = w * SS / n
    u, v = np.floor(x / p) % 2, np.floor(y / p) % 2
    k = (u + v) / 2
    if trama:                                                                         # las franjas mixtas, a rayitas en diagonal
        k = np.where(u + v == 1, 0.5 + 0.28 * np.sign(np.sin((x + y) * 2 * math.pi / 8)), k)
    a = f(base) * (1 - k)[..., None] + f(c) * k[..., None]
    return a


@celda('hule')
def _hule(w, h, rng):
    a = _cuadros(w, h, 8, '#a8322a')
    d = Dib(w, h, a)
    for i, j in ((0, 0), (4, 4), (4, 0), (0, 4)):
        x, y = (i + 0.5) * 16, (j + 0.5) * 16
        if (i + j) % 8 == 0:
            d.elipse(x, y + 0.5, 5.6, 4.6, '#d9b23a').elipse(x + 5, y - 1, 1.6, 1.3, '#d9b23a').poli([(x - 1, y - 4), (x + 6, y - 8), (x + 4, y - 3)], '#4a6a3a').elipse(x - 1.6, y - 1, 1.8, 1.0, '#efe0a0')
        else:
            d.elipse(x - 2, y + 1, 3.2, 3.2, '#8f2a30').elipse(x + 3, y + 2.4, 3.2, 3.2, '#8f2a30').linea([(x - 2, y - 1), (x + 1, y - 7), (x + 3, y)], '#4a6a3a', 0.9)
    a = d.a()
    H, W = h * SS, w * SS
    x, y = malla(H, W)
    a = a * (1 + 0.020 * np.sin(x * 2 * math.pi / 4) * np.sin(y * 2 * math.pi / 4))[..., None]
    for _ in range(7):                                                                # cercos de vaso y cortes
        cx, cy, r = rng.uniform(14, w - 14) * SS, rng.uniform(14, h - 14) * SS, rng.uniform(9, 12) * SS
        q = np.hypot(x - cx, y - cy) - r
        a = a * (1 - 0.10 * np.exp(-(q / 3) ** 2) * suave(ruido(H, W, 40, rng, 2), -0.6, 1.2))[..., None]
    return rasguños(a, rng, 14, '#e6dcc8', 0.3, 50)


@celda('papel_cuadros')
def _papelc(w, h, rng):
    a = _cuadros(w, h, 16, '#3f6a9a', '#ece8da', False)
    H, W = h * SS, w * SS
    alt = sum(np.abs(ruido(H, W, e, rng, 2)) * k for e, k in ((150, 1.0), (80, 0.6), (40, 0.25)))       # arrugas
    bor = np.minimum(np.minimum(malla(H, W)[0], W - malla(H, W)[0]), np.minimum(malla(H, W)[1], H - malla(H, W)[1]))
    q = suave(bor, 0, 40)
    return ilumina(a, -desenfoca(alt.astype(F32), 1.5) * q, 1.9, 0.0)


@celda('cojin')
def _cojin(w, h, rng):
    H, W = h * SS, w * SS
    d = Dib(w, h, '#7a3a2e')
    c = w / 2
    for k, (r, co) in enumerate(((54, '#d2c096'), (50, '#7a3a2e'), (44, '#c9963c'), (40, '#26405a'), (30, '#d2c096'), (26, '#7a3a2e'), (14, '#c9963c'), (8, '#26405a'))):
        n = 12
        p = []
        for (x0, y0), (x1, y1) in (((0, -r), (r, 0)), ((r, 0), (0, r)), ((0, r), (-r, 0)), ((-r, 0), (0, -r))):
            for j in range(n):                                                        # rombos escalonados, de telar
                p += [(c + round((x0 + (x1 - x0) * j / n) / 2) * 2, c + round((y0 + (y1 - y0) * j / n) / 2) * 2), (c + round((x0 + (x1 - x0) * (j + 1) / n) / 2) * 2, c + round((y0 + (y1 - y0) * j / n) / 2) * 2)]
        d.poli(p, co)
    for sx in (-1, 1):
        for sy in (-1, 1):
            x, y = c + sx * 46, c + sy * 46
            for r, co in ((13, '#d2c096'), (9, '#26405a'), (4, '#c9963c')):
                d.poli([(x - r, y), (x, y - r), (x + r, y), (x, y + r)], co)
    a = _nudos(d.a(), rng, 8, 6, 0.26, 0.05)
    x, y = malla(H, W)
    u, v = x / W * 2 - 1, y / H * 2 - 1
    alt = (np.clip(1 - np.abs(u) ** 3.2, 0, 1) * np.clip(1 - np.abs(v) ** 3.2, 0, 1)) ** 0.5
    plg = np.exp(-(1 - np.maximum(np.abs(u), np.abs(v))) * 9) * np.sin(np.arctan2(v, u) * 26 + 2 * ruido(H, W, 90, rng, 2)) * 0.05
    a = ilumina(a, alt * 0.9 + plg + 0.010 * ruido(H, W, 90, rng, 2), 34, 0.0)
    viv = suave(np.maximum(np.abs(u), np.abs(v)), 0.955, 0.965)                          # vivo cosido
    a = mezcla(a, f('#c9b893') * (0.75 + 0.25 * np.sin((x + y) * 0.9))[..., None], viv)
    return mugre(a, rng, '#5a4a38', 0.25, 80)


# ------------------------------------------------------------------------------------------------ libros
def _estante(w, h, rng, serie):
    H, W = h * SS, w * SS
    d = Dib(w, h, '#1d1712')
    d.im = img(degradado(H, W, '#2a2018', '#120d0a'))
    d = Dib(w, h, arr(d.im))
    alt = Dib(w, h, 0, 'L')
    tit = ('LA CASA DEL LIMONAR', 'El faro apagado', 'COCINA DE SIEMPRE', 'Los días de sal', 'Manual del pescador', 'EL TREN DE LEVANTE', 'Cuentos del patio', 'La sombra del olivar', 'HISTORIA DEL PUERTO', 'Amor en agosto',
           'Plantas del monte', 'EL ÚLTIMO TRANVÍA', 'Ajedrez en 30 días', 'Bordado y ganchillo', 'LA MALETA VERDE', 'Nadie en la playa', 'Diccionario', 'CORTE Y CONFECCIÓN', 'Un verano largo', 'Vidas del barrio', 'El reloj parado', 'MAREA BAJA')
    pal = (('#6a2a22', '#2c3a4a', '#3f4a34', '#8a6a3c', '#4a2f24', '#5a4a5a', '#7a4a2a', '#2a2826') if serie else
           ('#c9b48a', '#b8452e', '#3f6a86', '#d9cfb4', '#d8a23c', '#4f6b4a', '#8a3a4a', '#e6e0d0', '#26364a', '#a8674a', '#5f8a86', '#1f1d1c'))
    x, i = 2.0, 0
    ns = list(rng.permutation(len(tit)))
    tono = {}
    while x < w - 6:
        if serie and x > 60 and 'tomos' not in tono:                                                    # enciclopedia en piel, 14 tomos iguales
            for k in range(14):
                an, al, y0 = 13.6, 76, h - 77
                falta = k == 9
                if not falta:
                    d.rect(x, y0, x + an - 0.5, h, '#4a2318' if k != 4 else '#54291c')
                    alt.rect(x + 0.6, y0, x + an - 1.1, h, 200, r=1)
                    for yy, g in ((y0 + 5, 1.2), (y0 + 8, 0.6), (y0 + 34, 0.6), (y0 + 60, 0.6), (y0 + 64, 1.2)):
                        d.rect(x + 0.4, yy, x + an - 0.9, yy + g, '#c9a04a')
                    d.rect(x + 1.2, y0 + 12, x + an - 1.7, y0 + 31, '#7a1f1a').txt(x + an / 2, y0 + 21.5, 'SABER', 'serif', 6.6, '#d8b45c', giro=90)
                    d.txt(x + an / 2, y0 + 47, str(k + 1), 'serif', 8, '#c9a04a')
                x += an
            tono['tomos'] = 1
            i += 1
            continue
        an, al = rng.uniform(9, 22), rng.uniform(56, 84)
        if not serie and rng.random() < 0.07 and x < w - 90:                            # montón tumbado
            y, L = h, rng.uniform(56, 74)
            for _ in range(int(rng.integers(3, 5))):
                g, l2, c = rng.uniform(9, 14), L * rng.uniform(0.8, 1), pal[int(rng.integers(len(pal)))]
                d.rect(x, y - g, x + l2, y - 0.6, c)
                alt.rect(x, y - g + 0.8, x + l2, y - 1.2, 200, r=1)
                cl = sum(rgb(c)) > 380
                d.txt(x + l2 / 2, y - g / 2, tit[ns[i % len(tit)]], ('estrecha', 'serif')[i % 2], min(7.5, g * 0.72), '#24201c' if cl else '#e6dcc4', ancho=l2 - 8)
                y -= g
                i += 1
            x += L + 2
            continue
        if rng.random() < 0.07:
            x += rng.uniform(4, 12)                                                    # hueco: alguien se llevó alguno
            continue
        c = pal[int(rng.integers(len(pal)))]
        cl = sum(rgb(c)) > 380
        y0 = h - al
        tinta = ('#24201c', '#6a2a22')[i % 2] if cl else ('#e6dcc4', '#d8b45c')[i % 2]
        d.rect(x, y0, x + an - 0.5, h, c)
        alt.rect(x + 0.7, y0, x + an - 1.2, h, 200, r=1)
        est = int(rng.integers(4))
        if est == 0:
            d.rect(x, y0 + al * 0.80, x + an - 0.5, y0 + al * 0.90, tinta)
        elif est == 1:
            d.rect(x, y0 + 4, x + an - 0.5, y0 + 5, tinta).rect(x, h - 7, x + an - 0.5, h - 6, tinta)
        elif est == 2:
            d.rect(x, y0, x + an - 0.5, y0 + al * 0.18, pal[(i * 5 + 2) % len(pal)])
        d.txt(x + an / 2, y0 + al * 0.46, tit[ns[i % len(tit)]], ('estrecha', 'serif', 'gotica', 'siglo')[int(rng.integers(4))], min(9.5, an * 0.62), tinta, giro=90 if i % 5 else -90, ancho=al * 0.62)
        d.elipse(x + an / 2, h - 11, min(1.6, an * 0.12), min(1.6, an * 0.12), tinta)
        tono[i] = c
        x += an
        i += 1
    a = d.a()
    m = suave(desenfoca(alt.a(), 0.8), 0.2, 0.5)
    a = ilumina(a, desenfoca(alt.a(), 3.2), 7, 0.8, 8)
    yy = np.linspace(0, 1, H)[:, None]
    a = a * (0.80 + 0.20 * suave(yy, 0.0, 0.5))[..., None]
    a = np.where((m > 0.4)[..., None], solera(a, rng, '#d2b480', 0.22, 0.8, 0.0, 60), a)
    a = a * (1 + 0.05 * ruido(H, W, 6, rng, 3, ax=0.5, ay=4) * m)[..., None]
    a = mezcla(a, f('#d8cbb0'), suave(ruido(H, W, 4, rng, 3), 2.0, 2.8) * m * 0.4)          # lomos pelados
    return a * (1 - 0.35 * np.exp(-(1 - yy) * 30))[..., None]


@celda('libros_a')
def _libros_a(w, h, rng):
    return _estante(w, h, rng, True)


@celda('libros_b')
def _libros_b(w, h, rng):
    return _estante(w, h, rng, False)


# ------------------------------------------------------------------------------------------------ cartón, sacos, latas y botes
def _carton(w, h, rng, c='#b08a5c'):
    H, W = h * SS, w * SS
    x, y = malla(H, W)
    a = np.zeros((H, W, 3), F32) + f(c)
    a = a * (1 + 0.025 * np.sin(x * 2 * math.pi / 13) + 0.035 * ruido(H, W, 2.6, rng, 2, ax=0.7, ay=5) + 0.045 * ruido(H, W, 140, rng, 4))[..., None]
    return a


def _golpes(a, rng, n=5, k=0.5):
    """Bollos, esquinas chafadas y arañazos que levantan el papel."""
    h, w = a.shape[:2]
    alt = np.zeros((h, w), F32)
    x, y = malla(h, w)
    for _ in range(n):
        cx, cy = rng.random() * w, (0.06 if rng.random() < 0.5 else 0.94) * h if rng.random() < 0.6 else rng.random() * h
        r, t = rng.uniform(26, 70), rng.random() * 3.14
        u, v = (x - cx) * math.cos(t) + (y - cy) * math.sin(t), -(x - cx) * math.sin(t) + (y - cy) * math.cos(t)
        alt -= np.exp(-(u / r) ** 2 - (v / (r * 0.35)) ** 2) * rng.uniform(0.5, 1)
    a = ilumina(a, alt + 0.03 * ruido(h, w, 90, rng, 2), 15 * k, 0)
    for qx, qy in ((0, 0), (w, 0), (0, h), (w, h)):                                      # esquinas
        r = np.hypot(x - qx, y - qy)
        m = suave(-r + rng.uniform(14, 40) + 7 * ruido(h, w, 16, rng, 2), 0, 14)
        a = mezcla(a, f('#cdaf84'), m * 0.55)
    a = rasguños(a, rng, 9, '#d8bd92', 0.55, 70, 2.2)
    a = rasguños(a, rng, 6, '#7a5a38', 0.45, 50, 1.4)
    e = np.minimum(np.minimum(x, w - x), np.minimum(y, h - y))
    return a * (1 - 0.22 * np.exp(-e / 7))[..., None]


def _estampa(a, m, c, rng, k=0.86):
    """Impresión barata de una tinta sobre cartón o arpillera: con calvas."""
    h, w = m.shape
    q = m * suave(ruido(h, w, 5, rng, 3) + 0.5 * ruido(h, w, 60, rng, 2), -2.0, -0.2) * k
    return a * (1 - np.clip(q, 0, 1)[..., None] * (1 - f(c)))


def _cinta(a, rng, y0=None, x0=None, an=30, c='#c9a46a', alfa=0.62):
    """Precinto marrón brillante a lo ancho (y0) o a lo alto (x0), en px de trabajo."""
    h, w = a.shape[:2]
    x, y = malla(h, w)
    u, v = (y - y0, x) if y0 is not None else (x - x0, y)
    m = suave(an - np.abs(u) + 0.8 * ruido(h, w, 5, rng, 2), 0, 1.5)
    ar = ruido(h, w, 60, rng, 3, ax=4 if y0 is not None else 0.6, ay=0.6 if y0 is not None else 4)
    t = a * (1 - alfa) + f(c) * alfa * (0.86 + 0.06 * ar)[..., None]
    t = t + (0.13 * np.exp(-((u + an * 0.4) / (an * 0.16)) ** 2) * suave(ar, -0.8, 1.2))[..., None]
    a = a * (1 - 0.25 * np.exp(-np.abs(np.abs(u) - an) / 2.2))[..., None]
    return mezcla(a, t, m)


@celda('carton_a')
def _carton_a(w, h, rng):
    a = _carton(w, h, rng)
    g, r = Dib(w, h, 0, 'L'), Dib(w, h, 0, 'L')
    g.txt(w / 2, 50, 'FRUTAS', 'estrecha', 40, 255, ancho=150, entre=1).txt(w / 2, 80, 'HERMANOS GIL', 'estrecha', 23, 255, ancho=170)
    g.linea([(34, 95), (206, 95)], 255, 1.6).txt(w / 2, 106, 'CAT. I · ORIGEN: LEVANTE · 10 KG', 'estrechar', 11, 255, ancho=170)
    r.elipse(120, 141, 17, 16, 255).elipse(120, 141, 14.4, 13.4, 0)
    for k in range(8):
        r.quesito(120, 141, 12.6, k * 45 + 4, k * 45 + 41, 255)
    g.poli([(134, 124), (150, 117), (156, 124), (144, 130)], 255)
    for x in (24, 198):                                                               # este lado hacia arriba
        g.poli([(x, 128), (x + 9, 114), (x + 18, 128), (x + 12.5, 128), (x + 12.5, 146), (x + 5.5, 146), (x + 5.5, 128)], 255).rect(x, 150, x + 18, 152.5, 255)
    a = _estampa(a, g.a(), '#2f5a34', rng)
    a = _estampa(a, r.a(), '#b8562a', rng)
    asa = mascara(w, h, lambda q: q.rect(94, 9, 146, 22, 255, r=6.5))
    a = ilumina(mezcla(a, f('#2a1f16'), asa), -desenfoca(asa, 2), 2.5, 0)
    return mugre(_golpes(_cinta(a, rng, y0=1, an=26), rng, 6), rng, '#6a4a2c', 0.25, 80, 0.2)


@celda('carton_b')
def _carton_b(w, h, rng):
    a = _carton(w, h, rng, '#a98256')
    g, r = Dib(w, h, 0, 'L'), Dib(w, h, 0, 'L')
    r.rect(14, 20, w - 14, 74, 255).txt(w / 2, 47, 'ESPIGÓN', 'gordai', 41, 0, ancho=190)
    g.txt(14, 86, 'CONSERVAS DE PESCADO', 'estrecha', 14, 255, 'lm', 140).txt(14, 100, '48 latas × 120 g', 'estrechar', 12, 255, 'lm').txt(14, 113, 'Consumir pref.: ver lateral', 'estrechar', 9.5, 255, 'lm')
    g.rect(170, 82, 226, 118, None, borde=255, g=1.2)                                     # copa y paraguas
    g.poli([(178, 88), (194, 88), (191.5, 99), (180.5, 99)], 255).rect(185, 99, 187, 108, 255).rect(180, 108, 192, 110, 255)
    g.quesito(212, 102, 10, 180, 360, 255).linea([(212, 102), (212, 110), (215, 111)], 255, 1.4)
    for k in range(4):
        g.linea([(204 + k * 5, 86), (203 + k * 5, 89)], 255, 1.0)
    for k in range(40):
        g.rect(14 + k * 2.0, 126, 14 + k * 2.0 + rng.uniform(0.5, 1.5), 148, 255)
    g.txt(54, 153.5, '8 470000 118 205', 'mono', 8, 255, ancho=78)
    a = _estampa(a, g.a(), '#26303c', rng)
    a = _estampa(a, r.a(), '#9a2f26', rng)
    m = Dib(w, h, 0, 'L')
    mano(m, 112, 146, 'COCINA', 17, rng, 2.6, sube=0.04)
    mano(m, 122, 165, '(frágil!!)', 10, rng, 1.6, sube=0.04)
    a = rotulador(a, m.a(), '#1f1d1c', rng, 0.9)
    a = _cinta(a, rng, y0=2, an=30)
    return mugre(_golpes(a, rng, 7), rng, '#5a3f26', 0.28, 80, 0.25)


@celda('carton_tapa')
def _carton_t(w, h, rng):
    a = _carton(w, h, rng, '#b48e60')
    H, W = h * SS, w * SS
    x, y = malla(H, W)
    j = np.abs(y - H / 2 + 1.5 * ruido(H, W, 200, rng, 2))
    a = a * (1 - 0.8 * np.exp(-(j / 2.2) ** 2))[..., None]
    a = a + (0.07 * np.exp(-((j - 6) / 3) ** 2))[..., None]
    a = _cinta(a, rng, y0=H / 2, an=44)
    d = Dib(w, h, a)
    d.poli([(150, 18), (222, 15), (224, 62), (152, 65)], '#ebe6d8')
    d.txt(187, 25, 'TRANSPORTES GALERNA', 'estrecha', 8, '#24221f', giro=2.4, ancho=66).txt(188, 34, 'Cervecería La Parra', 'sansb', 6.4, '#24221f', giro=2.4).txt(188, 42, 'Calle del Sol, 3 · bajo', 'estrechar', 7.6, '#24221f', giro=2.4)
    for k in range(30):
        q = 158 + k * 2.0
        d.rect(q, 47.5 - k * 0.08, q + rng.uniform(0.5, 1.5), 58 - k * 0.08, '#24221f')
    a = d.a()
    m = Dib(w, h, 0, 'L')
    mano(m, 20, 47, 'VASOS', 20, rng, 2.8, sube=-0.02)
    mano(m, 24, 146, 'abrir por aquí', 9, rng, 1.3)
    a = rotulador(a, m.a(), '#1f1d1c', rng, 0.9)
    a = churretes(a, rng, 2, '#7a5a34', 0.2, ancho=10)
    ce = np.abs(np.hypot(x / SS - 72, y / SS - 126) - 15)                                # cerco de un vaso
    a = a * (1 - 0.32 * np.exp(-(ce / 0.9) ** 2) * suave(ruido(H, W, 40, rng, 2), -0.8, 0.8))[..., None]
    return mugre(_golpes(a, rng, 6), rng, '#5a3f26', 0.25, 80)


def _yute(w, h, rng, c, p=6.0, hueco=0.55, var=0.16):
    """Trama de saco: hilos gruesos y desiguales, por encima y por debajo."""
    H, W = h * SS, w * SS
    x, y = malla(H, W)
    x2, y2 = x + 1.6 * ruido(H, W, 40, rng, 3), y + 1.6 * ruido(H, W, 40, rng, 3)
    i, j = np.floor(x2 / p), np.floor(y2 / p)
    u, v = (x2 / p) % 1 - 0.5, (y2 / p) % 1 - 0.5
    ver = ((i + j) % 2) == 0
    lu, lv = np.clip(np.cos(u * math.pi), 0, 1), np.clip(np.cos(v * math.pi), 0, 1)
    t = np.where(ver, lu ** 0.6 * (0.7 + 0.3 * lv), lv ** 0.6 * (0.7 + 0.3 * lu))
    q = np.random.default_rng(int(rng.integers(1 << 30))).normal(0, 1, (4, 2048)).astype(F32)
    ho = np.where(ver, q[0][i.astype(np.int64) % 2048] + 0.6 * q[1][(j.astype(np.int64) // 9 + i.astype(np.int64) * 7) % 2048], q[2][j.astype(np.int64) % 2048] + 0.6 * q[3][(i.astype(np.int64) // 9 + j.astype(np.int64) * 7) % 2048])
    return f(c) * (hueco + (1 - hueco) * t)[..., None] * (1 + var * 0.6 * ho)[..., None] * (1 + 0.05 * ruido(H, W, 160, rng, 3))[..., None]


def _abomba(a, rng, k=1.0, bultos=0.0, tam=70):
    """Volumen de saco lleno: hombros, arrugas que salen de la boca y, si toca, bultos de lo que lleva dentro."""
    h, w = a.shape[:2]
    x, y = malla(h, w)
    u, v = x / w * 2 - 1, y / h * 2 - 1
    alt = (np.clip(1 - np.abs(u) ** 3, 0, 1) * np.clip(1 - np.abs(v) ** 4, 0, 1)) ** 0.5
    pl = np.sin(u * 17 + 2.0 * ruido(h, w, 120, rng, 2)) * np.exp(-(v + 1) * 4.5) * 0.10 + np.sin(u * 13 + 1.6 * ruido(h, w, 110, rng, 2) + 1) * np.exp(-(1 - v) * 7) * 0.07
    if bultos:
        b, _ = celdillas(h, w, tam, rng)
        alt = alt + desenfoca(np.clip(b / (tam * 0.42), 0, 1) ** 0.5, 7) * bultos
    return ilumina(a, alt * 0.8 + pl + 0.02 * ruido(h, w, 90, rng, 2), 24 * k, 0.0)


@celda('saco_harina')
def _harina(w, h, rng):
    a = _yute(w, h, rng, '#e2dac6', 4.0, 0.80, 0.06)
    az, ro = Dib(w, h, 0, 'L'), Dib(w, h, 0, 'L')
    c = w / 2
    az.rect(16, 40, w - 16, 43, 255).rect(16, 46, w - 16, 47.4, 255)
    ro.txt(c, 66, 'MARZALEJO', 'gorda', 26, 255, ancho=140)
    az.txt(c, 84, 'FÁBRICA DE HARINAS', 'estrecha', 11.5, 255, ancho=130, entre=0.8)
    az.elipse(c, 129, 36, 34, None, 255, 1.6).elipse(c, 129, 32.6, 30.6, None, 255, 0.6)
    for s in (-1, 0, 1):                                                                # tres espigas
        for k in range(8):
            t = k / 7
            x, y = c + s * (4 + 15 * t), 150 - 38 * t
            for q in (-1, 1):
                g = q * 0.6 + s * 0.35
                az.poli([(x, y), (x + math.sin(g) * 5 + q * 1.6, y - 4), (x + math.sin(g) * 6.4, y - 9)], 255)
        az.linea([(c + s * 2, 157), (c + s * 4, 150), (c + s * 19, 112)], 255, 0.9)
    ro.txt(c, 178, 'HARINA DE TRIGO', 'estrecha', 17, 255, ancho=136)
    az.txt(c, 193, 'PANIFICABLE · FUERZA MEDIA', 'estrechar', 9.5, 255, ancho=130)
    ro.txt(c, 212, '25 KG', 'estrecha', 20, 255)
    a = _estampa(a, az.a(), '#2c4670', rng, 0.80)
    a = _estampa(a, ro.a(), '#a8362a', rng, 0.80)
    d = Dib(w, h, a)
    for k in range(27):                                                                 # cosido de la boca
        d.linea([(4 + k * 6.4, 11 + rng.normal(0, 0.4)), (8 + k * 6.4, 11 + rng.normal(0, 0.4))], '#8a6a4a', 1.2)
    a = _abomba(d.a(), rng, 0.85)
    H, W = h * SS, w * SS
    a = mezcla(a, f('#f4f0e6'), suave(ruido(H, W, 60, rng, 5), 0.6, 2.6) * 0.6)              # harina suelta
    return mugre(a, rng, '#8a7450', 0.22, 80, 0.12)


@celda('saco_patatas')
def _patatas(w, h, rng):
    a = _yute(w, h, rng, '#b08c5c', 7.0, 0.42, 0.16)
    ve, ro = Dib(w, h, 0, 'L'), Dib(w, h, 0, 'L')
    c = w / 2
    ve.txt(c, 52, 'CERRO PARDO', 'estrecha', 27, 255, ancho=142)
    ro.rect(16, 68, w - 16, 71, 255).txt(c, 86, 'PATATA NUEVA', 'estrecha', 20, 255, ancho=136).rect(16, 100, w - 16, 103, 255)
    for x, y, r, g in ((c - 22, 138, 21, 0.3), (c + 20, 132, 19, -0.4), (c + 2, 154, 20, 0.1)):
        p = [(x + math.cos(t) * r * (1 + 0.08 * math.sin(3 * t)) * math.cos(g) - math.sin(t) * r * 0.68 * math.sin(g), y + math.cos(t) * r * math.sin(g) + math.sin(t) * r * 0.68 * math.cos(g)) for t in np.linspace(0, 6.283, 40)]
        ve.poli(p, 0)
        ve.linea(p, 255, 2.0)
        for q in range(4):
            ve.arco(x + rng.uniform(-0.5, 0.5) * r, y + rng.uniform(-0.3, 0.3) * r, 2.6, 1.6, 20, 170, 255, 1.0)
    ve.txt(c, 193, 'COSECHA PROPIA · LAVADA', 'estrechar', 11, 255, ancho=132)
    ro.txt(c, 214, '25 KG', 'estrecha', 24, 255)
    a = _estampa(a, ve.a(), '#24402c', rng, 0.86)
    a = _estampa(a, ro.a(), '#8a2f22', rng, 0.86)
    a = _abomba(a, rng, 0.9, 0.20, 105)
    d = Dib(w, h, a)
    for k in range(20):                                                                 # hebras sueltas
        x, y = rng.uniform(8, w - 8), rng.uniform(8, h - 8)
        d.linea([(x, y), (x + rng.normal(0, 5), y + rng.normal(0, 5)), (x + rng.normal(0, 9), y + rng.normal(0, 9))], '#d2b080', 0.5)
    for k in range(15):
        d.linea([(4 + k * 11.8, 12), (12 + k * 11.8, 9), (15.8 + k * 11.8, 14)], '#d8c49a', 1.3)
    return mugre(d.a(), rng, '#4a3420', 0.35, 90, 0.3)


def _fila(w, h, rng, anchos, pinta_, hueco=1.2):
    """Fila de recipientes cilíndricos de frente: pinta_(d, alt, x, an, i) dibuja uno; el volumen lo pone la luz del cilindro."""
    H, W = h * SS, w * SS
    d = Dib(w, h, '#15110e')
    alt = Dib(w, h, 0, 'L')
    cil = np.zeros((H, W), F32)                                                         # coordenada -1…1 dentro de cada uno
    den = np.zeros((H, W), F32)
    xs = np.arange(W, dtype=F32) / SS
    x = (w - sum(anchos) - hueco * (len(anchos) - 1)) / 2
    for i, an in enumerate(anchos):
        y0 = pinta_(d, alt, x, an, i)
        for ya, yb, x0, x1 in y0:
            u = (xs - (x0 + x1) / 2) / ((x1 - x0) / 2)
            m = np.abs(u) < 1
            cil[int(ya * SS):int(yb * SS), m] = u[m]
            den[int(ya * SS):int(yb * SS), m] = 1
        x += an + hueco
    a = d.a()
    luz = 0.34 + 0.72 * np.clip(np.cos(cil * 1.45 + 0.42), 0, 1)
    a = np.where((den > 0)[..., None], a * luz[..., None], a)
    a = a + (den * (0.26 * np.exp(-((cil + 0.38) / 0.085) ** 2) + 0.07 * np.exp(-((cil - 0.62) / 0.06) ** 2)))[..., None]
    a = ilumina(a, desenfoca(alt.a(), 1.2), 2.6, 0.55, 6)
    a = np.where((den > 0)[..., None], a, f('#15110e') * (0.7 + 0.8 * np.linspace(0, 1, H, dtype=F32)[:, None, None]))
    a = a * (1 - 0.45 * np.exp(-(np.linspace(1, 0, H, dtype=F32)[:, None]) * 26))[..., None]
    return mugre(a, rng, '#4a3a28', 0.22, 50)


ETI = (('TOMATE', 'La Tía Engracia', '#b3322a', '#f0e6cc', 0), ('PIMIENTO', 'Marzalejo', '#8a2a20', '#e9c65a', 1), ('GARBANZO', 'Cerro Pardo', '#d0a040', '#4a2418', 2), ('GUISANTE', 'Vega Honda', '#3f6a3c', '#f0e6cc', 3),
       ('MAÍZ', 'Vega Honda', '#2f6a7a', '#f0d468', 2), ('ALUBIA', 'Cerro Pardo', '#e6dcc0', '#7a2a22', 2), ('MELOCOTÓN', 'La Tía Engracia', '#d8843a', '#fbf0d8', 4), ('ESPÁRRAGO', 'Ribera Alta', '#e0dcc4', '#3f5a34', 5))


def _dibujo_lata(d, cx, cy, s, n, c2):
    if n in (0, 4):
        d.elipse(cx, cy, 6.6 * s, 5.8 * s, '#c23a28' if n == 0 else '#e8a83c').elipse(cx - 2 * s, cy - 2 * s, 1.8 * s, 1.2 * s, (255, 240, 220, 170)).poli([(cx - 4 * s, cy - 6 * s), (cx + 4 * s, cy - 6 * s), (cx, cy - 3 * s)], '#4a6a34')
    elif n == 1:
        d.poli([(cx - 5 * s, cy - 4 * s), (cx + 4 * s, cy - 5 * s), (cx + 5 * s, cy), (cx, cy + 7 * s), (cx - 4 * s, cy + 3 * s)], '#d8402c').linea([(cx, cy - 4 * s), (cx + 2 * s, cy - 8 * s)], '#4a6a34', 1.4 * s)
    elif n == 5:
        for k in range(4):
            d.linea([(cx - 5 * s + k * 3.4 * s, cy + 6 * s), (cx - 4.4 * s + k * 3 * s, cy - 6 * s)], '#6a8a4a' if k % 2 else '#8aa060', 2.0 * s)
    else:
        for k in range(9):
            d.elipse(cx + (k % 3 - 1) * 4.4 * s, cy + (k // 3 - 1) * 3.8 * s, 2.3 * s, 2.1 * s, {2: '#e6cf98', 3: '#86a850'}[n]).elipse(cx + (k % 3 - 1) * 4.4 * s - 0.7 * s, cy + (k // 3 - 1) * 3.8 * s - 0.6 * s, 0.7 * s, 0.6 * s, (255, 250, 230, 150))


@celda('latas_a')
def _latas_a(w, h, rng):
    """Conserva de kilo con etiqueta de papel: ocho latas a paso fijo (un octavo de celda = una lata)."""
    orden = (0, 0, 3, 5, 7, 6, 2, 1)

    def lata(d, alt, x, an, i):
        y0, y1 = 1.5, h - 1
        n, m, c1, c2, q = ETI[orden[i]]
        cx = x + an / 2 + rng.normal(0, 2.4)
        d.rect(x, y0, x + an, y1, '#b9b7ae').rect(x, y0 + 5, x + an, y1 - 4.5, c1).rect(x, y0 + 5, x + an, y0 + 7, c2).rect(x, y1 - 8, x + an, y1 - 6.4, c2)
        d.txt(cx, y0 + 17, n, 'estrecha', 15.5, c2, ancho=an - 15).txt(cx, y0 + 28, m, 'serifi', 8.6, c2, ancho=an - 18)
        d.elipse(cx, y0 + 47, 18.5, 13.5, c2)
        _dibujo_lata(d, cx, y0 + 47, 1.45, q, c1)
        d.txt(cx, y0 + 65, '780 g', 'estrecha', 7.4, c2)
        alt.rect(x, y0, x + an, y1, 150).rect(x, y0, x + an, y0 + 2.4, 255).rect(x, y1 - 2.4, x + an, y1, 255).rect(x, y0 + 5, x + an, y1 - 4.5, 175)
        return [(y0, y1, x, x + an)]
    return _fila(w, h, rng, [62.6] * 8, lata, 1.4)


@celda('latas_b')
def _latas_b(w, h, rng):
    """Latas bajas de pescado, de tres en tres, y una alta de aceite: ocho columnas a paso fijo."""
    fam = (('SARDINAS', '#c9402e', '#f0e6cc'), ('ATÚN', '#24507a', '#f0d468'), ('MEJILLONES', '#d8a232', '#4a2418'), ('CABALLA', '#3f7a6a', '#f0e6cc'), ('ANCHOAS', '#e6dcc0', '#8a2a24'), ('CALAMARES', '#5a3a5a', '#e9dcc0'))
    pila = ((1, 1, 1), (0, 0, 2), (3, 3, 3), None, (4, 4, 0), (2, 2, 2), (5, 3, 5), (1, 0, 0))

    def lata(d, alt, x, an, i):
        c = x + an / 2
        if pila[i] is None:                                                             # aceite de litro
            y0, y1 = 1.5, h - 1
            d.rect(x, y0, x + an, y1, '#4f6a34').rect(x, y0 + 17, x + an, y1 - 12, '#d8c68a').txt(c, y0 + 9.4, 'Ribera Alta', 'serifi', 10, '#e6dcb8', ancho=an - 14)
            d.txt(c, y0 + 27, 'ACEITE', 'estrecha', 15, '#3f4a24', ancho=an - 16).txt(c, y0 + 38, 'de oliva', 'serifi', 9.6, '#3f4a24', ancho=an - 18)
            for a_, b_, q in ((-7, 53, '#4a5a2c'), (6, 55, '#6a7a3c')):
                d.elipse(c + a_, y0 + b_, 6, 7.4, q).elipse(c + a_ - 2, y0 + b_ - 2.6, 1.4, 2, (255, 255, 235, 120))
            alt.rect(x, y0, x + an, y1, 170).rect(x, y0, x + an, y0 + 2.2, 255).rect(x, y1 - 2.2, x + an, y1, 255)
            return [(y0, y1, x, x + an)]
        out = []
        for k, q in enumerate(pila[i]):
            t, c1, c2 = fam[q]
            y1 = h - 1 - k * 26.3
            y0, dx, g = y1 - 25.5, rng.normal(0, 0.5) * (k > 0), rng.normal(0, 3.4)
            d.rect(x + dx, y0, x + an + dx, y1, '#c9b98a').rect(x + dx, y0 + 3, x + an + dx, y1 - 2.8, c1).rect(x + dx, y0 + 18.4, x + an + dx, y0 + 19.6, c2)
            d.txt(c + dx + g, y0 + 11, t, 'estrecha', 11.5, c2, ancho=an - 17)
            alt.rect(x + dx, y0, x + an + dx, y1, 150).rect(x + dx, y0, x + an + dx, y0 + 1.9, 255).rect(x + dx, y1 - 1.7, x + an + dx, y1, 235)
            out.append((y0, y1, max(0, x + dx), min(w, x + an + dx)))
        return out
    return _fila(w, h, rng, [62.6] * 8, lata, 1.4)


@celda('botes')
def _botes(w, h, rng):
    """Tarros de cristal: encurtidos, legumbre, miel, tomate de casa."""
    gen = (('ACEITUNAS', '#4a5624', '#8a9a44', 10, 0), ('GARBANZOS', '#a87c42', '#dcb878', 6, 0), ('PIMIENTOS', '#8f2418', '#d2502c', 19, 0), ('MIEL', '#a8661a', '#c98422', 0, 0), ('TOMATE', '#94301c', '#c84a30', 15, 0),
           ('PEPINILLOS', '#46602e', '#8a9a4c', 11, 0), ('LENTEJAS', '#6a4a2a', '#8f6a3c', 3, 0), ('ALTRAMUCES', '#b8963a', '#ecd486', 7, 0), ('CEBOLLETAS', '#b9b290', '#efe9d2', 10, 0))
    orden = (0, 4, 1, 5, 3, 2, 7, 8)

    def bote(d, alt, x, an, i):
        n, c1, c2, r, _ = gen[orden[i]]
        y1, y0 = h - 1, 1.5 + (i % 3) * 0.7
        d.rect(x, y0 + 9, x + an, y1, c1, r=4)
        nivel = y0 + rng.uniform(15, 20)
        for _ in range(int(an * h / (r * r) * 1.9) if r else 0):
            X, Y, q, v = x + rng.uniform(1.5, an - 1.5), rng.uniform(nivel + r * 0.4, y1 - 1), r * rng.uniform(0.8, 1.12) * 0.5, rng.uniform(0.62, 1.1)
            rx, ry = (q * 0.62, q * 1.7) if orden[i] == 5 else (q, q * rng.uniform(0.85, 1))
            cc = np.array(rgb(c2), float) * v
            d.elipse(X, Y, rx, ry, tuple(cc * 0.62)).elipse(X - rx * 0.10, Y - ry * 0.12, rx * 0.84, ry * 0.84, tuple(np.minimum(cc, 255))).elipse(X - rx * 0.35, Y - ry * 0.4, rx * 0.26, ry * 0.2, (255, 250, 225, 95))
        d.rect(x, y0 + 9, x + an, nivel, (206, 212, 202, 105)).rect(x, nivel - 0.7, x + an, nivel + 0.5, (255, 255, 245, 90))
        d.rect(x + 1.5, y0, x + an - 1.5, y0 + 10.5, ('#c9a23a', '#d8d4c8', '#a8322a', '#3f5f7a')[(i * 3) % 4], r=1.5)
        for k in range(int((an - 4) / 2.6)):
            d.rect(x + 2.5 + k * 2.6, y0 + 3, x + 3.4 + k * 2.6, y0 + 9.4, (0, 0, 0, 45))
        if i not in (2, 6):
            ey = y0 + 31
            ca = orden[i] in (3, 4)                                                     # etiqueta de casa, a mano
            d.rect(x + 9, ey, x + an - 9, ey + 24, '#ece5cf' if ca else '#e6dcc0', borde=None if ca else '#8a2a24', g=0.8)
            if ca:
                m = Dib(w, h, 0, 'L')
                mano(m, x + an / 2, ey + 16, n.capitalize(), 9.4, rng, 1.2, anc='m', ancho=an - 24)
                d.im = img(rotulador(d.a(), m.a(), '#2a3a78', rng))
                d.d = ImageDraw.Draw(d.im, 'RGBA')
            else:
                d.txt(x + an / 2, ey + 8.6, n, 'estrecha', 10.5, '#4a2418', ancho=an - 23).txt(x + an / 2, ey + 18, 'El Tonel', 'serifi', 8.4, '#8a2a24', ancho=an - 24)
        alt.rect(x, y0 + 9, x + an, y1, 150, r=4).rect(x + 1.5, y0, x + an - 1.5, y0 + 10.5, 230, r=1.5)
        return [(y0, y1, x, x + an)]
    return _fila(w, h, rng, [62.6] * 8, bote, 1.4)


@celda('garrafa')
def _garrafa(w, h, rng):
    """Etiqueta de la garrafa de aceite de cinco litros, a sangre."""
    d = Dib(w, h, '#d9c98f')
    d.rect(0, 0, w, 40, '#3f4f28').rect(0, 40, w, 42.4, '#c9a23a').rect(0, h - 26, w, h, '#3f4f28').rect(0, h - 28.4, w, h - 26, '#c9a23a')
    d.txt(w / 2, 14, 'La Tía Engracia', 'gordai', 15, '#ead9a4', ancho=100).txt(w / 2, 30, 'ALMAZARA DE LA SIERRA', 'estrecha', 8, '#d8c68a', ancho=92, entre=0.5)
    d.linea([(18, 88), (36, 74), (58, 68), (84, 60), (98, 48)], '#6a5030', 2.0)
    for k in range(11):
        t = k / 10
        x, y = 22 + 74 * t, 85 - 34 * t
        for s in (-1, 1):
            g = -0.5 + s * 0.95
            d.poli([(x, y), (x + math.cos(g) * 8 - math.sin(g) * 2.2, y + math.sin(g) * 8 + math.cos(g) * 2.2), (x + math.cos(g) * 15, y + math.sin(g) * 15), (x + math.cos(g) * 8 + math.sin(g) * 2.2, y + math.sin(g) * 8 - math.cos(g) * 2.2)], '#6a7f3c' if (k + s) % 3 else '#4a5f2c')
    for x, y, c in ((40, 82, '#4a5a24'), (56, 76, '#5f3a4a'), (73, 71, '#6a7a30'), (86, 68, '#4a5a24')):
        d.elipse(x, y, 5, 6.6, c).elipse(x - 1.6, y - 2.4, 1.3, 1.9, (255, 255, 235, 130))
    d.txt(w / 2, 97, 'ACEITE DE OLIVA', 'serif', 12.5, '#3a2f1a', ancho=100).txt(w / 2, 108, 'VIRGEN EXTRA', 'serif', 9.5, '#7a2a1c', ancho=90)
    d.txt(8, h - 13, 'Primera prensada en frío', 'estrechar', 7.4, '#ead9a4', 'lm', 66).txt(w - 7, h - 13, '5 L', 'serif', 16, '#ead9a4', 'rm')
    a = solera(d.a(), rng, '#c9a24a', 0.15, 0.8, 0.3, 80)
    x, y = malla(h * SS, w * SS)
    a = mezcla(a, f('#8a7a2c'), suave(ruido(h * SS, w * SS, 90, rng, 3) - 0.6 * (y / SS / h), 0.9, 1.3) * 0.28)       # manchas de aceite
    a = rozaduras(a, rng, '#e6dfc8', 0.6, 5, 2.5, borde=3)
    return mugre(a, rng, '#4a3a1c', 0.25, 60)


@celda('bidon')
def _bidon(w, h, rng):
    """Desarrollo del bidón (0,90 m de vuelta): casa por los lados."""
    H, W = h * SS, w * SS
    x, y = malla(H, W)
    d = Dib(w, h, '#2f5a78')
    d.rect(0, 0, w, 5, '#26485f').rect(0, h - 5, w, h, '#26485f')
    d.rect(66, 57, 174, 87, '#e6dfca').rect(66, 57, 174, 87, None, borde='#8a2a24', g=1.2)
    d.txt(120, 67.5, 'ACEITUNA MANZANILLA', 'estrecha', 12, '#8a2a24', ancho=100).txt(120, 79.5, 'EN SALMUERA · 30 KG', 'estrecha', 10, '#24221f', ancho=96)
    d.txt(120, 26, 'EL TONEL', 'gorda', 23, '#e6dfca', ancho=104).txt(120, 116, 'ENCURTIDOS · LEVANTE', 'estrecha', 11, '#e6dfca', ancho=108)
    for x0 in (14, 196):
        d.txt(x0 + 15, 72, '30', 'estrecha', 30, (230, 223, 202, 190))
    a = d.a()
    aro = np.zeros((H, W), F32)
    for c, r in ((0.035, 3.0), (0.335, 3.4), (0.655, 3.4), (0.965, 3.0)):
        aro += np.exp(-((y / H - c) * h / r) ** 2)
    per = lambda e, o=4: _periodico_x(H, W, e, rng, o)
    a = ilumina(a, aro * 0.5 + 0.02 * per(80, 2), 9, 0)
    he = suave(per(26, 5) + 1.2 * np.exp(-((y / H - 0.97) / 0.05) ** 2) + 0.8 * aro, 1.9, 2.4)            # óxido y golpes
    a = mezcla(a, f('#7a4426') * (1 + 0.2 * per(8, 3))[..., None], he)
    a = a * (1 - 0.30 * np.exp(-((suave(per(26, 5), 1.0, 2.0) - 0.5) / 0.2) ** 2) * 0.4)[..., None]
    ro = suave(per(40, 3), 1.3, 2.0) * aro
    a = mezcla(a, f('#b9b7ae'), ro * 0.6)
    g = np.zeros((H, W), F32)
    for _ in range(9):
        cx, y0, L = rng.uniform(40, W - 40), rng.uniform(0, 0.5) * H, rng.uniform(0.15, 0.5) * H
        t = (y - y0) / L
        g += np.exp(-((x - cx) / rng.uniform(3, 8)) ** 2) * np.where(t < 0, 0, np.exp(-t * 2))
    a = a * (1 - np.clip(g * 0.35, 0, 1)[..., None] * (1 - f('#6a4a2a')))
    return a * (1 + 0.05 * per(120, 3) - 0.18 * (y / H) ** 5)[..., None]


def _periodico_x(h, w, esc, rng, oct=4):
    """Ruido que casa por los lados (y, con np.roll, también vale para repetir en vertical)."""
    n = ruido(h, w * 2, esc, rng, oct)
    t = np.linspace(0, 1, w, dtype=F32)[None, :]
    return (n[:, :w] * t + n[:, w:] * (1 - t)) / np.sqrt(t ** 2 + (1 - t) ** 2)


# ------------------------------------------------------------------------------------------------ mercado
def _rotulo(w, h, rng, fondo, borde, letra, som, titulo, sub, fu, dib, tinta2=None, xt=None, an=300):
    """Rótulo de puesto pintado a mano sobre tabla: filete, letra con sombra de rotulista y una figura a cada lado."""
    H, W = h * SS, w * SS
    a = np.zeros((H, W, 3), F32) + f(fondo)
    x, y = malla(H, W)
    a = a * (1 + 0.035 * ruido(H, W, 60, rng, 4, ax=8, ay=0.35))[..., None]                 # pasadas de brocha
    d = Dib(w, h, a)
    d.rect(5, 5, w - 5, h - 5, None, r=6, borde=borde, g=2.4).rect(9.4, 9.4, w - 9.4, h - 9.4, None, r=4, borde=borde, g=0.8)
    xt = w / 2 if xt is None else xt
    yt = 45 if sub else 56
    for k in range(7, 0, -1):                                                           # sombra corrida, como la da el pincel
        d.txt(xt + k * 0.55, yt + k * 0.55, titulo, fu, 58, som, ancho=an)
    d.txt(xt, yt, titulo, fu, 58, letra, ancho=an)
    if sub:
        d.txt(xt, 90, sub, 'gotica', 15.5, tinta2 or letra, ancho=an - 30, entre=1.6)
        L = d.d.textlength(sub, font=fuente('gotica', 15.5 * SS)) / SS / 2 + 26
        for s in (-1, 1):
            q = xt + s * min(L, an / 2 + 6)
            d.poli([(q - 5, 90), (q, 86.5), (q + 5, 90), (q, 93.5)], borde)
    dib(d)
    a = ondula(d.a(), rng, 60, 1.6)                                                      # pulso
    a = a * (1 + 0.05 * ruido(H, W, 10, rng, 3, ax=4))[..., None]
    alt = np.zeros((H, W), F32)
    for k in (1, 2):
        j = np.abs(y - H * k / 3 + 1.5 * ruido(H, W, 300, rng, 2, ax=3))
        a = a * (1 - 0.55 * np.exp(-(j / 1.9) ** 2))[..., None]
        alt -= np.exp(-(j / 5) ** 2)
    a = ilumina(a, alt * 0.3, 3, 0)
    ve = ruido(H, W, 16, rng, 5, ax=7, ay=0.5) + 0.5 * ruido(H, W, 120, rng, 2)
    e = np.minimum(np.minimum(x, W - x), np.minimum(y, H - y))
    s = suave(ve + 1.5 * np.exp(-e / 12), 2.0, 2.5)
    a = mezcla(a, f('#8a7256') * (1 + 0.12 * ruido(H, W, 12, rng, 3, ax=9, ay=0.4))[..., None], s * 0.85)
    a = rozaduras(a, rng, '#8a7256', 0.8, 7, 2.6)
    a = churretes(a, rng, 14, '#6a5236', 0.22, largo=0.7, ancho=4)
    a = solera(a, rng, '#d8c08a', 0.12, 0.7, 0.3, 160)
    return mugre(a, rng, '#4a3a26', 0.3, 90)


def _pez(d, x, y, s, c1, c2, c3='#1d2a34'):
    n = np.linspace(0, math.pi, 22)
    arr_ = [(x - s * 34 * math.cos(t), y - s * 12.5 * math.sin(t) ** 0.8) for t in n]
    aba = [(x - s * 34 * math.cos(t), y + s * 11.5 * math.sin(t) ** 0.9) for t in n]
    c = 1 if s > 0 else -1
    s = abs(s)
    d.poli([(x + c * 30 * s, y), (x + c * 48 * s, y - 13 * s), (x + c * 43 * s, y), (x + c * 48 * s, y + 13 * s)], c1)
    d.poli([(x - c * 4 * s, y - 11 * s), (x + c * 6 * s, y - 20 * s), (x + c * 20 * s, y - 8 * s)], c1)
    d.poli(arr_ + aba[::-1], c1)
    d.poli([(x - c * 33 * s, y + 1 * s)] + [(px, py) for px, py in aba] + [(x + c * 30 * s, y + 2 * s)], c2)
    d.elipse(x - c * 23 * s, y - 2.6 * s, 3.4 * s, 3.4 * s, '#f0e8d0').elipse(x - c * 23 * s, y - 2.6 * s, 1.7 * s, 1.7 * s, c3)
    d.arco(x - c * 15 * s, y, 6 * s, 10 * s, -80 if c > 0 else 100, 80 if c > 0 else 260, c3, 1.0)
    for k in range(4):
        d.arco(x - c * (4 - k * 8) * s, y - 1 * s, 4.5 * s, 6 * s, -70 if c > 0 else 110, 70 if c > 0 else 250, c3, 0.8)
    d.linea([(x - c * 33 * s, y + 1 * s), (x - c * 28 * s, y + 3.6 * s)], c3, 0.9)


@celda('puesto_pescaderia')
def _p_pescado(w, h, rng):
    def dib(d):
        _pez(d, 56, 48, 0.86, '#7fa9bd', '#dfe3d8')
        _pez(d, w - 56, 50, -0.86, '#d9826a', '#f0ddc8')
        for q in (56, w - 56):
            for k in range(3):
                d.linea([(q - 34 + t * 4, 76 + k * 6 + 1.8 * math.sin(t * 0.9 + k)) for t in range(18)], '#cfe0dc', 1.3)
    return _rotulo(w, h, rng, '#1f5470', '#e0c77c', '#f0ead6', '#0f2c3e', 'Pescados El Cantil', 'DEL MAR A LA MESA', 'gordai', dib, '#e0c77c', an=292)


@celda('puesto_carniceria')
def _p_carne(w, h, rng):
    def jamon(d, x, y, s):
        d.poli([(x - s * 30, y + 16), (x - s * 26, y - 6), (x - s * 8, y - 19), (x + s * 10, y - 14), (x + s * 22, y - 20), (x + s * 40, y - 25), (x + s * 42, y - 19), (x + s * 26, y - 10), (x + s * 14, y + 6), (x - s * 4, y + 20), (x - s * 20, y + 23)], '#8a3a24')
        d.elipse(x - s * 13, y + 5, 15, 15, '#e9d2b4').elipse(x - s * 13, y + 5, 12, 12, '#b8483a').elipse(x - s * 11, y + 4, 3.8, 3.4, '#efe6d0').linea([(x - s * 21, y - 1), (x - s * 14, y - 4), (x - s * 5, y - 2)], '#e2a08c', 1.1).linea([(x - s * 21, y + 11), (x - s * 12, y + 13)], '#e2a08c', 1.1)
        d.linea([(x + s * 40, y - 22), (x + s * 48, y - 28)], '#e6dcc4', 3.4)

    def dib(d):
        jamon(d, 54, 58, 1)
        jamon(d, w - 54, 58, -1)
    return _rotulo(w, h, rng, '#efe4cc', '#8f2a22', '#a02c22', '#4a1814', 'Carnes Montiel', 'TERNERA · CORDERO · EMBUTIDO CASERO', 'gorda', dib, '#4a2418', an=300)


@celda('puesto_fruteria')
def _p_fruta(w, h, rng):
    def fruta(d, x, y, r, c, hoja=True):
        q = rgb(c)
        d.elipse(x, y, r, r, tuple(int(v * 0.72) for v in q)).elipse(x - r * 0.12, y - r * 0.12, r * 0.86, r * 0.86, c).elipse(x - r * 0.36, y - r * 0.4, r * 0.26, r * 0.18, (255, 246, 220, 170))
        if hoja:
            d.poli([(x, y - r), (x + r * 0.6, y - r * 1.55), (x + r * 1.05, y - r * 1.1)], '#3f6a34').linea([(x, y - r * 0.8), (x + 1, y - r * 1.3)], '#5a3a1c', 1.2)

    def dib(d):
        for m in (0, 1):
            X = lambda v: v if m == 0 else w - v
            for x, y, r, c, ho in ((36, 58, 15, '#d8432c', True), (66, 56, 14, '#e0922c', True), (51, 76, 13.5, '#e6bc3a', False), (27, 80, 11, '#7f9f3c', False), (76, 80, 11.5, '#b83a4a', False)):
                fruta(d, X(x), y, r, c, ho)
            for k in range(8):
                d.elipse(X(90 + (k % 3) * 6 - (k // 3) * 1), 70 + (k // 3) * 6, 3.7, 3.7, '#6a3a5a' if k % 2 else '#7d4a6c')
    return _rotulo(w, h, rng, '#2f5f38', '#e6c35a', '#f0d468', '#16301c', 'Frutas Encarna', 'FRUTA Y VERDURA DE LA HUERTA', 'gordai', dib, '#efe6cc', an=286)


@celda('puesto_encurtidos')
def _p_encurtido(w, h, rng):
    def dib(d):
        for m in (0, 1):
            X = lambda v: v if m == 0 else w - v
            x0, x1 = sorted((X(26), X(82)))
            c = (x0 + x1) / 2
            d.poli([(x0 + 5, 28), (x1 - 5, 28), (x1 + 3, 58), (x1 - 5, 90), (x0 + 5, 90), (x0 - 3, 58)], '#9a6432')              # tonel
            for k in range(1, 6):
                t = k / 6
                d.linea([(x0 + 5 + (x1 - x0 - 10) * t, 28), (x0 - 3 + (x1 - x0 + 6) * t, 58), (x0 + 5 + (x1 - x0 - 10) * t, 90)], '#6a4220', 1.0)
            for y, e in ((38, 1.6), (80, 1.6)):
                d.rect(x0 - e, y - 2.6, x1 + e, y + 2.6, '#3a3e44')
            d.elipse(c, 28, 24, 6, '#5a3a1c')
            for k in range(13):
                d.elipse(c - 19 + (k % 7) * 6.2 + (k // 7) * 3, 26 - (k // 7) * 4.4, 3.9, 3.2, '#7f8f3a' if k % 3 else '#4a3a4a').elipse(c - 20 + (k % 7) * 6.2 + (k // 7) * 3, 25 - (k // 7) * 4.4, 1.0, 0.8, (255, 250, 220, 170))
            d.poli([(c - 10, 58), (c, 50), (c + 10, 58), (c, 66)], '#e6c35a')
    return _rotulo(w, h, rng, '#d9b45a', '#4a3018', '#5a2a1a', '#e9d8a4', 'Encurtidos El Tonel', 'ACEITUNAS · ALTRAMUCES · VARIANTES', 'gorda', dib, '#33502c', an=300)


@celda('puesto_panaderia')
def _p_pan(w, h, rng):
    def dib(d):
        for m in (0, 1):
            X = lambda v: v if m == 0 else w - v
            s = 1 if m == 0 else -1
            for k in range(9):                                                          # espiga
                t = k / 8
                x, y = X(22 + 10 * t), 88 - 58 * t
                for q in (-1, 1):
                    d.poli([(x, y), (x + q * 7, y - 5), (x + q * 4.6 + s * 1.5, y - 13)], '#d8a83c')
            d.linea([(X(20), 98), (X(32), 26)], '#b8862c', 1.4)
            d.elipse(X(68), 66, 27, 17, '#a8622c').elipse(X(68), 63, 25, 14.6, '#cf8f48')
            for k in range(3):
                d.linea([(X(54 + k * 13), 54), (X(61 + k * 13), 71)], '#f0dcb0', 3.0)
    return _rotulo(w, h, rng, '#7a3f24', '#e2bd6a', '#f3e2b8', '#3a1a10', 'Horno de Rosario', 'PAN DE LEÑA · BOLLERÍA · EMPANADAS', 'sigloi', dib, '#e2bd6a', an=290)


@celda('puesto_quesos')
def _p_queso(w, h, rng):
    def dib(d):
        for m in (0, 1):
            X = lambda v: v if m == 0 else w - v
            d.rect(*sorted((X(20), X(84)))[0:1], 56, sorted((X(20), X(84)))[1], 84, '#b9812c')
            d.elipse(X(52), 84, 32, 8.5, '#b9812c').elipse(X(52), 56, 32, 9.5, '#e6bc58')
            for k in range(12):                                                         # marca de la pleita
                q = 24 + k * 5.1
                d.linea([(X(q), 66), (X(q + 2.6), 72), (X(q), 78), (X(q + 2.6), 84)], '#8a5a1c', 0.9)
            d.poli([(X(52), 56), (X(78), 61.4), (X(62), 65.4)], '#f3e0a0').poli([(X(52), 56), (X(62), 65.4), (X(62), 92.4), (X(52), 84)], '#f0d890').poli([(X(62), 65.4), (X(78), 61.4), (X(78), 89.6), (X(62), 92.4)], '#5a4a34')
            for x, y, r in ((55, 66, 1.4), (58.5, 76, 1.9), (55.6, 82, 1.2), (59, 86, 1.1)):
                d.elipse(X(x), y, r, r * 1.2, '#c9a04a')
            d.poli([(X(24), 43), (X(27), 38), (X(66), 34), (X(80), 37), (X(66), 41)], '#8f9aa0').poli([(X(12), 41), (X(27), 38), (X(26), 44), (X(13), 47)], '#5a3a22')
    return _rotulo(w, h, rng, '#e9dcb8', '#3f5a6a', '#24465c', '#b9a878', 'Quesos Majada Alta', 'OVEJA · CABRA · MANTEQUILLA', 'gorda', dib, '#8a4a24', an=296)


@celda('precios')
def _precios(w, h, rng):
    """Cuatro por cuatro cartelitos de 64 px. Sin nombre de producto: el nivel los clava al azar en cualquier género."""
    T = (('Hoy', '1,95', 'kg'), ('Del país', '1,20', 'kg'), ('', '1,50', 'kg'), ('Extra', '2,80', 'kg'), ('', '2,30', 'kg'), ('Rico', '0,95', 'kg'), ('Barato', '0,70', 'kg'), ('De aquí', '1,10', 'kg'),
         ('Fresco', '4,90', 'kg'), ('Selecto', '6,50', 'kg'), ('', '3,95', 'kg'), ('Primera', '5,90', 'kg'), ('Del día', '3,60', 'kg'), ('', '2,60', 'kg'), ('De casa', '2,40', 'ud'), ('OFERTA', '1 €', ''))
    F_ = ('#e9d565', '#ece7d8', '#e6a94a', '#ece7d8', '#ece7d8', '#d9e08a', '#e9d565', '#e8b0a4', '#cfe0e6', '#ece7d8', '#e9d565', '#ece7d8', '#ece7d8', '#d9e08a', '#e6a94a', '#d8483a')
    out = np.zeros((h * SS, w * SS, 3), F32)
    L = 64
    for i, ((n, p, u), c) in enumerate(zip(T, F_)):
        d = Dib(L, L, c)
        ne, ro = Dib(L, L, 0, 'L'), Dib(L, L, 0, 'L')
        if n == 'OFERTA':
            m = Dib(L, L, 0, 'L')
            mano(m, 32, 19, 'OFERTA', 12, rng, 2.2, anc='m', ancho=54)
            mano(m, 32, 53, p, 27, rng, 4.2, anc='m', ancho=48)
            a = mezcla(d.a(), f('#f6efd8'), m.a() * 0.95)
        else:
            borde = i % 5 == 0
            if borde:
                d.rect(2.5, 2.5, L - 2.5, L - 2.5, None, borde='#b3322a', g=1.4)
            if n:
                mano(ne, 32, 17, n, 10.5, rng, 1.7, anc='m', ancho=50)
            mano(ro, 31, 45 if n else 39, p, 20 if n else 24, rng, 3.4 if n else 3.9, anc='m', ancho=54, entre=1.7)
            mano(ne, 58, 58, '€/' + u, 8, rng, 1.3, anc='r')
            if i in (2, 9):
                ne.linea([(10, 21 if n else 47), (54, 20 if n else 46)], 255, 1.2)
            a = rotulador(d.a(), ne.a(), '#24221f', rng)
            a = rotulador(a, ro.a(), '#b02a24' if i % 3 else '#24221f', rng)
        s = L * SS
        a = a * (1 + 0.030 * ruido(s, s, 50, rng, 3) + 0.012 * ruido(s, s, 3, rng, 1))[..., None]
        x, y = malla(s, s)
        for _ in range(int(rng.integers(2, 6))):                                          # gotas de agua secas
            cx, cy, r = rng.random() * s, rng.random() * s, rng.uniform(5, 16)
            q = np.hypot(x - cx, y - cy)
            a = a * (1 - 0.14 * np.exp(-((q - r) / 2) ** 2) - 0.05 * (q < r))[..., None]
        if i % 4 == 1:
            a = dobleces(a, rng, (rng.uniform(0.75, 0.9),), (), 0.10, '#f0eadb', 0.6, 8)
        e = np.minimum(np.minimum(x, s - x), np.minimum(y, s - y))
        a = a * (1 - 0.14 * np.exp(-e / 5))[..., None]
        out[(i // 4) * s:(i // 4 + 1) * s, (i % 4) * s:(i % 4 + 1) * s] = a
    return out


@celda('bascula')
def _bascula(w, h, rng):
    c = w / 2
    d = Dib(w, h, '#a3a49e')                                                              # chapa: va en básculas de varios colores
    d.elipse(c, c, 53, 53, '#77786f').elipse(c, c, 50, 50, '#d6d4ca').elipse(c, c, 46, 46, '#ebe6d6')
    for k in range(100):
        t = math.radians(k * 3.6 - 90)
        g = 1.4 if k % 10 == 0 else 0.45
        d.linea([_pol(c, c, 44, t), _pol(c, c, 37 if k % 10 == 0 else 39.5 if k % 5 == 0 else 41.5, t)], '#24221f', g, False)
        if k % 10 == 0:
            d.txt(*_pol(c, c, 30, t), str(k // 10), 'sansb', 9.5, '#24221f')
    d.txt(c - 15, c - 2, 'kg', 'serifi', 9, '#24221f').txt(c, c + 17.5, 'LA EXACTA', 'estrecha', 6.2, '#a8372c', ancho=27)
    t = math.radians(12 - 90)
    m = Dib(w, h, 0, 'L')
    P = lambda a_, b_: (c + math.cos(t) * a_ - math.sin(t) * b_, c + math.sin(t) * a_ + math.cos(t) * b_)
    m.poli([P(-13, -2), P(0, -2.4), P(40, 0), P(0, 2.4), P(-13, 2)], 255).elipse(c, c, 4.4, 4.4, 255)
    a = mezcla(sombra(d.a(), m.a(), 4, 6, 3, 0.45), f('#b02a24'), m.a())
    d = Dib(w, h, a)
    d.elipse(c, c, 2.2, 2.2, '#d6d4ca')
    alt = alturas(w, h, lambda q: (q.rect(1, 1, w - 1, h - 1, 120, r=6), q.elipse(c, c, 50.5, 50.5, 235), q.elipse(c, c, 46, 46, 90)), 1.8)
    a = ilumina(d.a(), alt, 5, 0.5)
    x, y = malla(h * SS, w * SS)
    r = np.hypot(x / SS - c, y / SS - c)
    a = a + ((r < 46) * 0.12 * suave(-(x + y * 0.9) / SS + 78, 0, 16) * (r > 14))[..., None]
    a = rozaduras(a, rng, '#6f6a60', 0.5, 5, 2.8, borde=3)
    return mugre(solera(a, rng, '#d8c48a', 0.14, 0.7, 0.2, 60), rng, '#4a3426', 0.3, 40)


@celda('hielo')
def _hielo(w, h, rng):
    """Hielo picado; casa por los cuatro lados."""
    H, W = h * SS, w * SS
    a = np.zeros((H, W, 3), F32) + f('#b4c4cc')
    x, y = malla(H, W)
    for tam, k, o in ((44, 1.0, 0.0), (30, 0.9, 0.35), (20, 0.8, 0.7)):
        ny = int(round(H / tam))
        px, py = rng.random((ny, ny)).astype(F32), rng.random((ny, ny)).astype(F32)
        t = H / ny
        X, Y = x + 5 * _per2(H, W, 50, rng), y + 5 * _per2(H, W, 50, rng)
        i, j = np.floor(X / t).astype(np.int64), np.floor(Y / t).astype(np.int64)
        d1, d2 = np.full((H, W), 1e9, F32), np.full((H, W), 1e9, F32)
        idn, vx, vy = np.zeros((H, W), np.int64), np.zeros((H, W), F32), np.zeros((H, W), F32)
        for dj in (-1, 0, 1):
            for di in (-1, 0, 1):
                jj, ii = (j + dj) % ny, (i + di) % ny
                ex, ey = (i + di + px[jj, ii]) * t - X, (j + dj + py[jj, ii]) * t - Y
                q = np.abs(ex) * 0.6 + np.hypot(ex, ey) * 0.6
                me = q < d1
                d2 = np.where(me, d1, np.minimum(d2, q))
                idn, vx, vy, d1 = np.where(me, jj * ny + ii, idn), np.where(me, ex, vx), np.where(me, ey, vy), np.where(me, q, d1)
        n = rng.random((ny * ny, 4)).astype(F32)[idn]
        hay = (n[..., 3] > o).astype(F32) * suave(d2 - d1, 1.2, 3.2)
        cara = np.sign(vx * (n[..., 0] - 0.5) + vy * (n[..., 1] - 0.5) + (n[..., 2] - 0.5) * 6)          # dos facetas por trozo
        lum = 0.80 + 0.24 * n[..., 0] + 0.09 * cara + 0.10 * np.clip(-(vx + vy) / t, -1, 1)
        col = f('#eef4f6') * np.clip(lum, 0.25, 1.15)[..., None] * (1 - 0.10 * n[..., 1:2] * f('#f0b090'))
        col = col + (0.35 * np.exp(-((d2 - d1 - 5) / 2.0) ** 2) * (n[..., 1] > 0.5))[..., None] * 0.6
        a = a * (1 - 0.26 * desenfoca(np.roll(np.roll(hay, 5, 0), 3, 1), 4))[..., None]
        a = mezcla(a, col, hay * k)
    return np.clip(a, 0, 1)


def _per2(h, w, esc, rng):
    """Ruido periódico en las dos direcciones."""
    n = int(round(w / esc))
    g = rng.random((n, n)).astype(F32)
    g = np.pad(g, 3, mode='wrap')
    e = w / n
    im = Image.fromarray(g).resize((int(round((n + 6) * e)), int(round((n + 6) * e))), Image.BICUBIC)
    q = np.asarray(im, F32)[int(3 * e):int(3 * e) + h, int(3 * e):int(3 * e) + w]
    return (q - q.mean()) / max(q.std(), 1e-6)


# ================================================================================================ montaje
NEGRO, BLANCO = 0.170, 0.905             # sRGB: 0,025 y 0,80 en lineal (ni la tinta es negra del todo ni el papel blanco del todo)


def pinta(n):
    """Dibuja la celda y la deja en su tamaño, con el rango y la saturación de una cosa real."""
    w, h = AI.RECT[n][2:]
    a = CELDAS[n](w, h, np.random.default_rng(zlib.crc32(('estancias/' + n).encode())))
    a = baja(np.clip(a, 0, 1), w, h)
    a = np.clip(a + (a - desenfoca(a, 0.9)) * 0.45, 0, 1)
    g = a @ np.array([0.3, 0.59, 0.11], F32)
    a = g[..., None] + (a - g[..., None]) * 0.90
    return n, (NEGRO + a * (BLANCO - NEGRO)).astype(F32)


def monta(at, n, a, k):
    """Pone la celda en el atlas con el borde estirado k px, para que el filtrado no traiga a la vecina."""
    x, y, w, h = AI.RECT[n]
    b = np.pad(a, ((k, k), (k, k), (0, 0)), mode='edge')
    y0, x0, y1, x1 = max(0, y - k), max(0, x - k), min(AI.ATLAS, y + h + k), min(AI.ATLAS, x + w + k)
    at[y0:y1, x0:x1] = b[y0 - y + k:y1 - y + k, x0 - x + k:x1 - x + k]


def main():
    import make_portadas                                       # la franja del pie (portadas del quiosco) es suya
    pide = sys.argv[1:]
    falta = [n for n in AI.CELDAS if n not in CELDAS]
    if falta:
        print('sin dibujar:', ', '.join(falta))
    nombres = [n for n in (pide or AI.CELDAS) if n in CELDAS]
    if len(nombres) > 3:
        from multiprocessing import Pool
        with Pool(4) as p:
            hechas = p.map(pinta, sorted(nombres, key=lambda n: -AI.RECT[n][2] * AI.RECT[n][3]), chunksize=1)
    else:
        hechas = [pinta(n) for n in nombres]
    if pide and os.path.exists(SALIDA):
        at = arr(Image.open(SALIDA).convert('RGB')).copy()
    else:
        at = np.zeros((AI.ATLAS, AI.ATLAS, 3), F32) + f('#6b6257')
    for k in ((AI.HUECO // 2,) if pide else (AI.HUECO, AI.HUECO // 2, 0)):       # el hueco es de dos: la mitad para cada vecina
        for n, a in hechas:
            monta(at, n, a, k)
    os.makedirs(GEN, exist_ok=True)
    im = img(at)
    if not pide:                                               # atlas nuevo: su franja se vuelve a pintar
        im = make_portadas.pinta(im)
    im.save(SALIDA + '.tmp.png', optimize=True)
    os.replace(SALIDA + '.tmp.png', SALIDA)
    print(f'estancias: {len(hechas)} celdas pintadas → {SALIDA}')


if __name__ == '__main__':
    main()
