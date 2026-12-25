#!/usr/bin/env python3
"""Pinos carrascos de la costa y base común de sus plantas (chopo, palmera, adelfa… en costa_plantas.py).

    python3 costa_pinos.py cortezas                       atlas de cortezas (numpy)
    bash gpu.sh blender -P costa_plantas.py -- hojas [celdas…]   celdas del atlas de hojas (modeladas en 3D, Cycles)
    python3 costa_plantas.py atlas                        junta las celdas en el atlas y mide su cobertura
    python3 costa_plantas.py modelos [ids…]               geometría → GLB y manifiesto

Cómo está hecha una planta
  · Dos atlas de 2048² para todas, FUERA de los GLB (images[].uri): `mp_costa_hojas_*` y `mp_costa_corteza_*`. Así se bajan y se
    suben a la gráfica una sola vez.
  · Esqueleto: tronco y ramas madre a mano (curvas con su vicio de crecimiento) y ramas finas por colonización del espacio hacia
    unas masas de copa irregulares; radio por el modelo de tuberías. Tubos con la corteza en columnas que repiten en vertical; en el
    tronco, además, el relieve de las placas desplaza la malla.
  · Follaje: tarjetas dobladas, orientadas según la ramita que las sostiene. Normal: la de su masa de copa, no la del árbol entero, para
    que la luz modele cada masa. Oclusión por vértice, medida atravesando la densidad de hojas de la propia copa.
  · Atributos de src/world/foliage.js: `_WIND` (tronco, rama, hoja) y `_VEG` (fase, oclusión).
Todo es de creación propia; las cortezas llevan grano de `bark_brown_01` y `bark_willow` (Poly Haven, CC0).
"""
import json
import math
import os
import struct
import sys

import numpy as np

AQUI = os.path.dirname(os.path.abspath(__file__))
if AQUI not in sys.path:
    sys.path.insert(0, AQUI)
RAIZ = os.path.abspath(os.path.join(AQUI, '..', '..', '..'))
CORTE = os.environ.get('MP_CORTE', os.path.expanduser('~/.local/share/battledebarrio-taller/miami/corte'))
OBRA = os.environ.get('MP_OBRA', os.path.join(CORTE, 'plantas'))
SALIDA = os.environ.get('MP_SALIDA', os.path.join(CORTE, 'borrador', 'assets', 'env', 'props'))
CC0 = os.path.join(AQUI, '_cache', 'tex')

LADO = 2048
HOJAS, CORTEZA = 'mp_costa_hojas', 'mp_costa_corteza'

# ----------------------------------------------------------------------------------------------------------------- atlas de cortezas
# columna: x0 y ancho en píxeles, y los metros que mide de ancho. En vertical, los 2048 px repiten.
COLUMNA = {
    'pino': (0, 1024, 1.0), 'chopo': (1024, 512, 0.8), 'palma': (1536, 256, 0.56),
    'ramita_pino': (1792, 128, 0.16), 'ramita_clara': (1920, 128, 0.16),
}


def _malla_px(h, w):
    return np.meshgrid(np.arange(w, dtype=np.float32), np.arange(h, dtype=np.float32))


def ruido(h, w, px, semilla, est=(1.0, 1.0), octavas=1):
    """ruido que repite en los dos sentidos, de media 0 y desviación 1. px: tamaño del grano; est: estirón en x e y."""
    rng = np.random.default_rng(semilla)
    fx = np.fft.rfftfreq(w)[None, :]
    fy = np.fft.fftfreq(h)[:, None]
    out = np.zeros((h, w), np.float32)
    for o in range(octavas):
        p = px / 2 ** o
        f2 = (fx * p * est[0]) ** 2 + (fy * p * est[1]) ** 2
        F = np.fft.rfft2(rng.standard_normal((h, w)).astype(np.float32)) * f2 * np.exp(-f2 * 2.2)
        n = np.fft.irfft2(F, s=(h, w))
        out += (n / n.std() * 0.55 ** o).astype(np.float32)
    return out / out.std()


def lee(a, x, y):
    """a[y, x] bilineal, repitiendo."""
    h, w = a.shape[:2]
    x0, y0 = np.floor(x).astype(int), np.floor(y).astype(int)
    fx, fy = (x - x0), (y - y0)
    if a.ndim == 3:
        fx, fy = fx[..., None], fy[..., None]
    X0, X1, Y0, Y1 = x0 % w, (x0 + 1) % w, y0 % h, (y0 + 1) % h
    return (a[Y0, X0] * (1 - fx) + a[Y0, X1] * fx) * (1 - fy) + (a[Y1, X0] * (1 - fx) + a[Y1, X1] * fx) * fy


def celdas(X, Y, h, w, nx, ny, semilla, azar=0.85, corre=0.5):
    """Voronoi que repite. Devuelve distancia al borde entre celdas (en px), número de celda y su azar."""
    rng = np.random.default_rng(semilla)
    cw, ch = w / nx, h / ny
    jx, jy = rng.uniform(-0.5, 0.5, (2, ny, nx)) * azar
    d1, d2 = np.full(X.shape, 1e9, np.float32), np.full(X.shape, 1e9, np.float32)
    idc = np.zeros(X.shape, np.int32)
    p1x, p1y = np.zeros(X.shape, np.float32), np.zeros(X.shape, np.float32)
    cx, cy = np.floor(X / cw).astype(int), np.floor(Y / ch).astype(int)
    vec = []
    for dy in (-2, -1, 0, 1, 2):
        for dx in (-2, -1, 0, 1, 2):
            iy, ix = cy + dy, cx + dx
            ky = iy % ny
            cor = corre * (ky % 2)
            kx = ix % nx
            px = (ix + 0.5 + cor - corre / 2 + jx[ky, kx]) * cw
            py = (iy + 0.5 + jy[ky, kx]) * ch
            d = (X - px) ** 2 + ((Y - py) * cw / ch) ** 2          # métrica con la proporción de la celda: placas alargadas
            vec.append((d, px, py, ky * nx + kx))
    for d, px, py, k in vec:
        m = d < d1
        d2 = np.where(m, d1, np.minimum(d2, d))
        idc = np.where(m, k, idc)
        p1x, p1y = np.where(m, px, p1x), np.where(m, py, p1y)
        d1 = np.where(m, d, d1)
    r = rng.random((ny * nx, 4)).astype(np.float32)
    return (np.sqrt(d2) - np.sqrt(d1)) * 0.5, idc, r


def suave(a, b, x):
    t = np.clip((x - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


def mezcla(a, b, k):
    k = np.asarray(k)[..., None]
    return np.asarray(a, np.float32) * (1 - k) + np.asarray(b, np.float32) * k


def borroso(a, px):
    """gaussiana que repite."""
    h, w = a.shape
    f2 = np.fft.rfftfreq(w)[None, :] ** 2 + np.fft.fftfreq(h)[:, None] ** 2
    return np.fft.irfft2(np.fft.rfft2(a) * np.exp(-2 * (math.pi * px) ** 2 * f2), s=(h, w)).astype(np.float32)


def grano(nombre, h, w, esc):
    """luminancia sin manchas grandes de una corteza CC0, en ± alrededor de 0, llevada a h × w repitiendo."""
    from PIL import Image
    a = np.asarray(Image.open(os.path.join(CC0, nombre, nombre + '_diff_1k.jpg')).convert('L'), np.float32) / 255
    a = np.log(np.maximum(a, 0.02))
    a = a - borroso(a, 40)
    X, Y = _malla_px(h, w)
    n = max(1, round(w * esc / 1024)) * 1024 / w                     # vueltas enteras para que repita
    m = max(1, round(h * esc / 1024)) * 1024 / h
    return lee(a, X * n, Y * m)


def corteza_pino(h=2048, w=1024, m=1.0):
    """Placas alargadas y gruesas con capas de escamas; grietas hondas pardo rojizas."""
    px = m / w                                                        # metros por píxel
    X, Y = _malla_px(h, w)
    wx = ruido(h, w, 230, 1, (1, 0.6), 2) * 11 + ruido(h, w, 34, 2, octavas=2) * 3.4
    wy = ruido(h, w, 200, 3, (1, 0.7), 3) * 26
    b, ida, r = celdas(X + wx, Y + wy, h, w, 13, 11, 11, azar=1.0)
    b *= px
    ancho = 0.0062 * (1 + 0.5 * np.clip(ruido(h, w, 200, 4), -1.1, 1.3)) + 0.0011 * ruido(h, w, 16, 16, (1, 0.6), 2)
    placa = suave(0.25, 1.0, b / np.maximum(ancho * 1.5, 0.0035))
    fondo = ruido(h, w, 9, 17, (1, 0.25), 2)                          # fibras del fondo de la grieta
    # grietas menores que parten las placas
    b2, idb, r2 = celdas(X + wx * 1.4 + ruido(h, w, 26, 5) * 3, Y + wy * 1.2, h, w, 21, 20, 12, azar=1.0)
    b2 *= px
    fina = 1 - suave(0.0006, 0.0052, b2 + 0.0016 * (ruido(h, w, 60, 6) + 0.3))
    fina *= suave(0.2, 0.7, r2[idb][..., 0] * 0.6 + 0.5 * (ruido(h, w, 150, 7) * 0.4 + 0.5))
    # capas de escamas: curvas de nivel de un ruido alargado; cada escalón, una lámina de 1-2 mm
    t = ruido(h, w, 120, 8, (1, 0.62), 4) * 1.35 + r[ida][..., 0] * 5 + b * 40
    esc = np.floor(t)
    fr = t - esc
    lamina = esc + suave(0.0, 0.16, fr)
    canto = np.exp(-(fr / 0.10) ** 2)                                 # borde levantado de cada lámina
    g = grano('bark_brown_01', h, w, 1.0)
    n1 = ruido(h, w, 7, 9, (1, 0.55), 2)
    alt = (placa * (0.017 + 0.007 * r[ida][..., 1]) + 0.0016 * (lamina % 5) * placa - 0.0045 * fina * placa
           + 0.0005 * n1 + 0.0012 * fondo * (1 - placa) + 0.0016 * np.clip(g, -1, 1) + 0.0022 * ruido(h, w, 110, 10) * placa)
    # color
    gris = mezcla((0.262, 0.215, 0.172), (0.365, 0.302, 0.240), r[ida][..., 2])
    rojo = np.array((0.36, 0.232, 0.150), np.float32)
    nivel = (esc * 0.618 + r[ida][..., 3]) % 1.0
    c = mezcla(gris, rojo, suave(0.55, 0.95, nivel) * 0.62)
    c = mezcla(c, (0.43, 0.30, 0.20), canto * 0.45 * placa)
    c = mezcla(c, (0.165, 0.092, 0.055), (1 - placa) ** 0.8)
    c = mezcla(c, (0.105, 0.062, 0.041), suave(0.45, 1.0, 1 - placa) * 0.55)
    c = mezcla(c, (0.15, 0.095, 0.065), fina * placa * 0.75) * (1 + 0.22 * fondo * (1 - placa))[..., None]
    liq = suave(1.35, 1.75, ruido(h, w, 58, 13, octavas=3)) * placa * suave(-0.2, 0.8, ruido(h, w, 420, 14))
    c = mezcla(c, (0.40, 0.40, 0.31), liq * 0.55)
    c = c * np.exp(np.clip(g, -1.0, 1.0) * 0.42)[..., None] * (1 + 0.075 * n1)[..., None] * (1 + 0.10 * ruido(h, w, 300, 15))[..., None]
    return alt, c, 0.86 + 0.08 * (1 - placa), px


def corteza_chopo(h=2048, w=512, m=0.8):
    """Chopo blanco: arriba lisa, crema grisácea, con filas de rombos negros; la mitad de abajo se va agrietando. La mitad de arriba
    (filas 0-1023, hacia la punta) repite consigo misma."""
    px = m / w
    X, Y = _malla_px(h, w)
    s = np.arange(h, dtype=np.float32)[:, None] / h                   # 0 arriba, 1 abajo del todo
    viejo = suave(0.62, 0.88, s + 0.045 * ruido(h, w, 200, 21, octavas=2)) * suave(1.0, 0.985, s)
    # liso
    H_, h = h, h // 2                                                 # la parte lisa se hace a media altura y se pone dos veces
    X, Y = X[:h], Y[:h]
    n = ruido(h, w, 170, 22, (0.5, 1), 4)
    arr = ruido(h, w, 34, 23, (0.28, 1), 3)
    alt = 0.0009 * arr + 0.0014 * n
    c = mezcla((0.255, 0.232, 0.180), (0.400, 0.368, 0.292), suave(-1.3, 1.3, n))
    c = mezcla(c, (0.165, 0.160, 0.105), suave(0.2, 1.1, ruido(h, w, 120, 24, (0.6, 1), 3)) * 0.70)      # placas viejas, verdosas
    c = c * (1 + 0.05 * arr)[..., None]
    # rombos: lentejuelas negras de 8 a 35 mm, en hileras
    rng = np.random.default_rng(25)
    negro = np.zeros((h, w), np.float32)
    for k in range(84):
        y0 = rng.uniform(0, h)
        fila = rng.choice((1, 1, 2, 3, 6))
        x0, a = rng.uniform(0, w), rng.uniform(3, 9) * (2.0 if rng.random() < 0.16 else 1)
        for j in range(fila):
            cx = x0 + j * a * rng.uniform(1.9, 2.8)
            cy = y0 + rng.normal(0, 4)
            aa = a * rng.uniform(0.55, 1.2)
            dx, dy = np.abs((X - cx + w / 2) % w - w / 2), np.abs((Y - cy + h / 2) % h - h / 2)
            negro = np.maximum(negro, np.clip((1 - dx / aa - dy / (aa * 0.85)) * aa / 1.6, 0, 1))
    negro = np.clip(negro * (0.75 + 0.35 * ruido(h, w, 14, 26)), 0, 1)
    c0, a0 = c, alt
    c = mezcla(c, (0.075, 0.066, 0.055), negro * 0.93)
    alt = alt + 0.0022 * negro
    q = 1 - suave(0.3, 0.8, viejo)
    h, (X, Y) = H_, _malla_px(H_, w)
    dos = lambda a: np.concatenate([a, a])
    c, alt = dos(c0) + (dos(c) - dos(c0)) * q[..., None], dos(a0) + (dos(alt) - dos(a0)) * q
    # agrietado de la base
    wx = ruido(h, w, 170, 27, (1, 0.4), 2) * 8 + ruido(h, w, 24, 31, (1, 0.6), 2) * 2.5
    b, ida, r = celdas(X + wx, Y + ruido(h, w, 200, 28, octavas=2) * 24, h, w, 12, 9, 29, azar=1.0)
    b *= px
    pl = suave(0.001, 0.0125, b + 0.0016 * ruido(h, w, 40, 30, (1, 0.5), 2))
    g = grano('bark_brown_01', h, w, 1.2)
    cv = mezcla((0.085, 0.066, 0.05), (0.325, 0.285, 0.23), pl) * np.exp(np.clip(g, -1, 1) * 0.5)[..., None]
    av = pl * 0.016 + 0.002 * np.clip(g, -1, 1)
    c = mezcla(c, cv, viejo)
    alt = alt * (1 - viejo) + av * viejo
    return alt, c, 0.72 + 0.2 * viejo, px


def corteza_palma(h=2048, w=256, m=0.56):
    """Estípite de palmera canaria: cicatrices de hoja en rombos anchos y al tresbolillo, con su reborde y su haz de fibras."""
    px = m / w
    X, Y = _malla_px(h, w)
    nx, ny = 2, 52                                                    # 28 cm de ancho y 17 de alto por cicatriz
    wx, wy = ruido(h, w, 90, 41, octavas=2) * 4, ruido(h, w, 120, 42, octavas=2) * 5
    x, y = (X + wx) / (w / nx), (Y + wy) / (h / ny)
    a, b = x + y * 0.5, x - y * 0.5                                   # red de rombos (repite cada dos filas)
    ka, kb = np.floor(a), np.floor(b)
    fa, fb = a - ka, b - kb
    fila = (ka - kb).astype(int) % ny
    idr = (fila * 7 + (np.floor((ka + kb) / 2).astype(int) % nx) * 131) % 997
    r = np.random.default_rng(43).random((997, 4)).astype(np.float32)[idr]
    v = (fa + (1 - fb)) * 0.5                                         # 0 arriba … 1 abajo dentro del rombo
    ond = 0.020 * ruido(h, w, 24, 47, octavas=3)
    bajo, alto = np.minimum(1 - fa, fb) + ond, np.minimum(fa, 1 - fb) + ond   # hasta el canto de abajo y hasta el de arriba
    # como tejas: cada cicatriz nace hundida bajo la de encima, sale hacia fuera y se corta en un labio
    labio = suave(-0.005, 0.055, bajo)
    m1, m2 = ruido(h, w, 38, 46, (1, 0.6), 3), ruido(h, w, 300, 48, octavas=2)
    fib = ruido(h, w, 4, 44, (0.45, 1.8), 2)
    g = np.clip(grano('bark_brown_01', h, w, 0.75), -1, 1)
    alt = (0.021 * (0.22 + 0.78 * suave(0.0, 0.85, v)) * labio * (0.8 + 0.4 * r[..., 0]) + 0.0011 * m1 + 0.0005 * fib + 0.0018 * g)
    c = mezcla((0.235, 0.185, 0.135), (0.355, 0.292, 0.222), r[..., 1])
    c = mezcla(c, (0.44, 0.365, 0.275), suave(0.17, 0.05, bajo) * labio * 0.6)     # el labio, comido por el sol
    c = mezcla(c, (0.150, 0.098, 0.062), suave(0.16, 0.0, alto) * 0.75)            # resguardado bajo el de encima
    c = mezcla(c, (0.30, 0.29, 0.21), suave(0.5, 1.5, m2) * 0.35)
    c = 0.86 * c * np.exp(0.11 * m1 + 0.06 * fib + 0.55 * g + 0.08 * m2)[..., None]
    return alt, c, np.full((h, w), 0.9, np.float32), px


def corteza_ramita(h=2048, w=128, m=0.16, clara=False):
    """Ramas finas: pino (parda gris, con las bases de las hojas caídas) y clara (chopo, adelfa)."""
    px = m / w
    s = 60 + 10 * clara
    n, f = ruido(h, w, 70, s, (1, 0.45), 3), ruido(h, w, 11, s + 1, (1, 0.5), 2)
    if clara:
        c = mezcla((0.31, 0.285, 0.215), (0.44, 0.41, 0.32), suave(-1.4, 1.4, n)) * (1 + 0.08 * f)[..., None]
        k = suave(1.5, 2.0, ruido(h, w, 13, s + 2, (0.6, 1)))
        return 0.0006 * f + 0.0008 * n, mezcla(c, (0.16, 0.135, 0.10), k * 0.8), np.full((h, w), 0.78, np.float32), px
    X, Y = _malla_px(h, w)
    b, ida, r = celdas(X + n * 3, Y + f * 2, h, w, 6, 64, s + 3, azar=0.9)
    b = b * px
    pl = suave(0.0, 0.006, b)
    c = mezcla((0.135, 0.092, 0.064), mezcla((0.225, 0.185, 0.150), (0.335, 0.285, 0.235), r[ida][..., 0]), pl) * (1 + 0.12 * f)[..., None]
    return 0.0042 * pl + 0.0006 * f, c, np.full((h, w), 0.88, np.float32), px


def relieve(alt, px, tope=1.5):
    """altura (m) → normal tangente (y hacia arriba, como glTF) y oclusión de las grietas."""
    dx = (np.roll(alt, -1, 1) - np.roll(alt, 1, 1)) / (2 * px)
    dy = (np.roll(alt, -1, 0) - np.roll(alt, 1, 0)) / (2 * px)       # y de imagen, hacia abajo
    n = np.stack([-dx, dy, np.ones_like(dx)], -1)
    k = np.hypot(n[..., 0], n[..., 1])
    lim = tope * np.tanh(k / tope) / np.maximum(k, 1e-6)
    n[..., 0] *= lim
    n[..., 1] *= lim
    n /= np.linalg.norm(n, axis=-1, keepdims=True)
    oc = np.zeros_like(alt)
    for r, p in ((3, 1.0), (9, 1.0), (24, 0.8)):
        oc += p * np.clip((borroso(alt, r) - alt) / (r * px * 1.1), 0, 1.2)
    return n, np.clip(1 - 0.62 * oc, 0.12, 1)


def cortezas():
    from PIL import Image
    os.makedirs(OBRA, exist_ok=True)
    os.makedirs(SALIDA, exist_ok=True)
    C, N, O, A = np.zeros((LADO, LADO, 3), np.float32), np.zeros((LADO, LADO, 3), np.float32), np.zeros((LADO, LADO, 3), np.float32), np.zeros((LADO, LADO), np.float32)
    fn = dict(pino=corteza_pino, chopo=corteza_chopo, palma=corteza_palma, ramita_pino=corteza_ramita,
              ramita_clara=lambda: corteza_ramita(clara=True))
    for k, (x0, w, m) in COLUMNA.items():
        alt, c, rug, px = fn[k]()
        n, oc = relieve(alt, px)
        c = np.clip(c, 0.004, 0.9) * (0.45 + 0.55 * oc)[..., None]    # el sol directo no lleva oclusión: parte de la grieta va en el color
        C[:, x0:x0 + w], N[:, x0:x0 + w], A[:, x0:x0 + w] = c, n * 0.5 + 0.5, alt
        O[:, x0:x0 + w] = np.stack([oc, np.clip(rug, 0, 1), np.zeros_like(oc)], -1)
        print(f'[cortezas] {k}: color medio {np.round(c.mean((0, 1)), 3)}, relieve {alt.max() * 1000 - alt.min() * 1000:.0f} mm', flush=True)
    np.save(os.path.join(OBRA, 'corteza_altura.npy'), A.astype(np.float16))
    srgb = np.where(C <= 0.0031308, C * 12.92, 1.055 * np.maximum(C, 1e-8) ** (1 / 2.4) - 0.055)
    guarda(CORTEZA + '_color', srgb, quality=86)
    guarda(CORTEZA + '_normal', N, quality=72, use_sharp_yuv=True)
    guarda(CORTEZA + '_orm', np.asarray(Image.fromarray((O * 255 + 0.5).astype(np.uint8)).resize((1024, 1024), Image.BOX), np.float32) / 255, quality=84)


def guarda(nombre, a, **op):
    from PIL import Image
    im = Image.fromarray((np.clip(a, 0, 1) * 255 + 0.5).astype(np.uint8), 'RGBA' if a.shape[2] == 4 else 'RGB')
    f = os.path.join(SALIDA, nombre + '.webp')
    im.save(f + '.tmp~', 'WEBP', method=6, exact=True, **op)
    os.replace(f + '.tmp~', f)
    print(f'[atlas] {nombre}.webp {im.size[0]}×{im.size[1]}, {os.path.getsize(f) / 1e6:.2f} MB', flush=True)



# ------------------------------------------------------------------------------------------------------------------ atlas de hojas
# celda: x, y, ancho y alto en píxeles, y los metros que mide de ancho. El brote nace en el centro del borde de abajo y crece hacia arriba
# (las frondas de palmera, del borde izquierdo hacia la derecha).
CELDA = {
    'pino_1': (0, 0, 512, 512, 0.66), 'pino_2': (512, 0, 512, 512, 0.66), 'pino_3': (0, 512, 512, 512, 0.66), 'pino_4': (512, 512, 512, 512, 0.66),
    'chopo_1': (1024, 0, 512, 512, 0.5), 'platano_1': (1536, 0, 512, 512, 0.62), 'chopo_2': (1024, 512, 512, 512, 0.5),
    'adelfa_1': (1536, 512, 512, 512, 0.46), 'adelfa_2': (1024, 1024, 512, 512, 0.46),
    'fronda': (0, 1024, 1024, 384, 4.4), 'fronda_seca': (0, 1408, 1024, 256, 4.4),
    'pinaza': (1536, 1024, 512, 512, 0.55), 'hojarasca': (1536, 1536, 512, 512, 0.7),
    'roseta_1': (0, 1664, 256, 256, 0.27), 'roseta_2': (256, 1664, 256, 256, 0.27), 'seca': (512, 1664, 256, 256, 0.6),
    'pina': (768, 1664, 256, 128, 0.0), 'datiles': (768, 1792, 256, 128, 0.9),
    'flor_1': (1024, 1536, 256, 256, 0.24), 'flor_2': (1280, 1536, 256, 256, 0.24), 'mata_1': (1024, 1792, 256, 256, 0.32), 'mata_2': (1280, 1792, 256, 256, 0.32),
}


def uv_celda(nombre, s, t, margen=3):
    """(s, t) de 0 a 1 dentro de la celda, t hacia arriba → uv del atlas en glTF (v hacia abajo)."""
    x, y, w, h, _ = CELDA[nombre]
    return np.stack([(x + margen + np.asarray(s) * (w - 2 * margen)) / LADO, (y + margen + (1 - np.asarray(t)) * (h - 2 * margen)) / LADO], -1)


class Modelo:
    """piezas de una celda: vértices con color por las dos caras y rugosidad."""

    def __init__(self, semilla):
        self.rng = np.random.default_rng(semilla)
        self.V, self.F, self.C, self.D, self.R, self.n = [], [], [], [], [], 0

    def pon(self, v, f, c, d=None, r=0.6):
        v = np.asarray(v, np.float32).reshape(-1, 3)
        c = np.broadcast_to(np.asarray(c, np.float32), v.shape)
        self.V.append(v), self.F.append(np.asarray(f, np.int64) + self.n), self.C.append(c)
        self.D.append(c if d is None else np.broadcast_to(np.asarray(d, np.float32), v.shape))
        self.R.append(np.full(len(v), r, np.float32))
        self.n += len(v)

    def hebras(self, P, col, r, r1=0.35, d=None, rug=0.55):
        """P (n, k, 3): n hebras de k puntos → tubos de tres caras. col (n, 3) o (n, k, 3)."""
        P = np.asarray(P, np.float32)
        n, k = P.shape[:2]
        t = np.gradient(P, axis=1)
        t /= np.maximum(np.linalg.norm(t, axis=2, keepdims=True), 1e-9)
        a = np.cross(t, np.where(np.abs(t[..., 2:3]) > 0.9, (1.0, 0, 0), (0, 0, 1.0)))
        a /= np.maximum(np.linalg.norm(a, axis=2, keepdims=True), 1e-9)
        b = np.cross(t, a)
        rr = np.broadcast_to(np.asarray(r, np.float32), (n,))[:, None] * np.linspace(1, r1, k)[None]
        an = np.arange(3) * (2 * np.pi / 3) + np.pi / 2
        V = P[:, :, None] + rr[:, :, None, None] * (np.cos(an)[None, None, :, None] * a[:, :, None] + np.sin(an)[None, None, :, None] * b[:, :, None])
        q = np.arange(n * k * 3).reshape(n, k, 3)
        A, B, C_, D_ = q[:, :-1], np.roll(q, -1, 2)[:, :-1], np.roll(q, -1, 2)[:, 1:], q[:, 1:]
        f = np.concatenate([np.stack([A, B, C_], -1).reshape(-1, 3), np.stack([A, C_, D_], -1).reshape(-1, 3)])
        col = np.asarray(col, np.float32)
        if col.ndim == 2:
            col = np.repeat(col[:, None], k, 1)
        self.pon(V, f, np.repeat(col[:, :, None], 3, 2).reshape(-1, 3), r=rug)

    def rama(self, pts, r0, r1, col, lados=6, rug=0.85):
        pts = np.asarray(pts, np.float32)
        k = len(pts)
        t = np.gradient(pts, axis=0)
        t /= np.maximum(np.linalg.norm(t, axis=1, keepdims=True), 1e-9)
        a = np.cross(t, (0, 0, 1.0))
        a /= np.maximum(np.linalg.norm(a, axis=1, keepdims=True), 1e-9)
        b = np.cross(t, a)
        an = np.arange(lados) * 2 * np.pi / lados
        rr = np.linspace(r0, r1, k)[:, None, None] * (1 + 0.1 * self.rng.standard_normal((k, 1, 1)))
        V = pts[:, None] + rr * (np.cos(an)[None, :, None] * a[:, None] + np.sin(an)[None, :, None] * b[:, None])
        q = np.arange(k * lados).reshape(k, lados)
        A, B, C_, D_ = q[:-1], np.roll(q, -1, 1)[:-1], np.roll(q, -1, 1)[1:], q[1:]
        c = np.asarray(col, np.float32) * (1 + 0.16 * self.rng.standard_normal((k * lados, 1)))
        self.pon(V, np.concatenate([np.stack([A, B, C_], -1).reshape(-1, 3), np.stack([A, C_, D_], -1).reshape(-1, 3)]), np.clip(c, 0.01, 1), r=rug)

    def hoja(self, base, d, up, L, W, forma, haz, enves=None, pliegue=0.15, curva=0.1, nervio=None, nervios=7, abre=0.55, nt=18, ns=6, rug=0.45, onda=0.0, mancha=0.10):
        """lámina: forma(t) = semiancho relativo; haz y envés, colores; nervios laterales marcados en color y relieve."""
        rng = self.rng
        d = np.asarray(d, np.float64) / np.linalg.norm(d)
        n = np.asarray(up, np.float64) - d * np.dot(up, d)
        n /= max(np.linalg.norm(n), 1e-9)
        s = np.cross(d, n)
        t = np.linspace(0, 1, nt)[:, None]
        x = np.linspace(-1, 1, 2 * ns + 1)[None, :]
        w = forma(t) * W * 0.5
        lat = np.abs(np.sin((t * nervios - np.abs(x) * abre * nervios * 0.35) * np.pi))   # 0 en cada nervio lateral
        nv = np.maximum(np.exp(-(np.abs(x) / 0.05) ** 2), 0.75 * np.exp(-(lat / 0.22) ** 2) * (1 - 0.5 * np.abs(x)))
        z = pliegue * np.abs(x) * w - curva * L * t ** 2 + 0.012 * W * (1 - nv) * 1.0 + onda * W * np.sin(t * 9 + rng.uniform(0, 6)) * np.abs(x)
        P = np.asarray(base)[None, None] + (t * L)[..., None] * d + (x * w)[..., None] * s + z[..., None] * n
        q = np.arange(nt * (2 * ns + 1)).reshape(nt, -1)
        A, B, C_, D_ = q[:-1, :-1], q[:-1, 1:], q[1:, 1:], q[1:, :-1]
        tono = (1 + mancha * rng.standard_normal()) * (1 + 0.08 * np.sin(t * 5 + rng.uniform(0, 6)) + 0.05 * rng.standard_normal((nt, 2 * ns + 1)))
        nerv = np.asarray(nervio if nervio is not None else np.asarray(haz) * 1.8, np.float32)
        c = (np.asarray(haz) * tono[..., None]) * (1 - 0.7 * nv[..., None]) + nerv * 0.7 * nv[..., None]
        e = c if enves is None else np.asarray(enves) * (0.94 + 0.06 * tono[..., None]) * (1 - 0.10 * nv[..., None])
        self.pon(P, np.concatenate([np.stack([A, B, C_], -1).reshape(-1, 3), np.stack([A, C_, D_], -1).reshape(-1, 3)]), np.clip(c, 0.005, 1).reshape(-1, 3), np.clip(e, 0.005, 1).reshape(-1, 3), r=rug)

    def junta(self):
        return [np.concatenate(k) for k in (self.V, self.F, self.C, self.D, self.R)]


VERDE_PINO = np.array(((0.118, 0.152, 0.052), (0.150, 0.182, 0.066), (0.092, 0.126, 0.044)))
PARDO_PINO = np.array(((0.33, 0.20, 0.095), (0.26, 0.15, 0.075), (0.40, 0.27, 0.14)))


def agujas(m, eje, n, largo, ang, brote=0.75, r=0.00098, limite=None, secas=0.03, colores=VERDE_PINO, claro=1.0):
    """n agujas (de dos en dos) alrededor del eje (k, 3): nacen en su tramo final y se abren en 3D."""
    rng = m.rng
    eje = np.asarray(eje, np.float64)
    k = len(eje)
    # parejas: dos agujas casi con el mismo arranque
    f = np.repeat(1 - brote * rng.random((n + 1) // 2) ** 1.25, 2)[:n]
    az = np.repeat(rng.uniform(0, 2 * np.pi, (n + 1) // 2), 2)[:n] + rng.normal(0, 0.16, n)
    fi = f * (k - 1)
    i = np.minimum(fi.astype(int), k - 2)
    p = eje[i] + (eje[i + 1] - eje[i]) * (fi - i)[:, None]
    t = eje[i + 1] - eje[i]
    t /= np.linalg.norm(t, axis=1, keepdims=True)
    a = np.cross(t, (0, 0, 1.0))
    a /= np.maximum(np.linalg.norm(a, axis=1, keepdims=True), 1e-9)
    b = np.cross(t, a)
    al = np.radians(rng.uniform(*ang, n)) * (1.15 - 0.75 * np.clip((f - 0.75) / 0.25, 0, 1) * rng.random(n) ** 0.5)
    lado = np.cos(az)[:, None] * a + np.sin(az)[:, None] * b
    d = np.cos(al)[:, None] * t + np.sin(al)[:, None] * lado
    L = rng.uniform(*largo, n) * (0.78 + 0.22 * f)
    s = np.linspace(0, 1, 5)
    abre = rng.uniform(-0.10, 0.16, n)
    P = p[:, None] + (L[:, None] * s)[..., None] * d[:, None] + ((L * abre)[:, None] * s ** 2)[..., None] * lado[:, None]
    P[:, :, 1] -= (L * rng.uniform(0, 0.10, n))[:, None] * s ** 2
    if limite:
        x0, x1, y0, y1 = limite
        u = P[:, -1]
        ok = (u[:, 0] > x0) & (u[:, 0] < x1) & (u[:, 1] > y0) & (u[:, 1] < y1)
        P, f = P[ok], f[ok]
        n = len(P)
    c = colores[rng.integers(0, len(colores), n)] * rng.uniform(0.82, 1.2, (n, 1)) * claro * (0.82 + 0.28 * f[:, None])
    sec = rng.random(n) < secas * (1.6 - f)
    c[sec] = PARDO_PINO[rng.integers(0, 3, sec.sum())]
    c = np.repeat(c[:, None], 5, 1) * np.linspace(0.74, 1.12, 5)[None, :, None]
    c[:, 0] = c[:, 0] * 0.6 + np.array((0.17, 0.12, 0.06)) * 0.4          # vaina parda
    m.hebras(P, c, r * rng.uniform(0.85, 1.15, n), 0.45, rug=0.5)


def curva(rng, p, ang, L, k=9, sube=0.35, z=0.0, giro=0.12):
    """polilínea en el plano de la celda; ang desde la vertical; sube: cuánto se endereza."""
    pts = [np.asarray(p, float)]
    a = ang
    for i in range(k - 1):
        a = a * (1 - sube / k) + rng.normal(0, giro / 3)
        pts.append(pts[-1] + np.array((math.sin(a), math.cos(a), z)) * L / (k - 1))
    return np.array(pts)


def celda_pino(m, W, H, var):
    """ramillete: una ramita gris con cuatro a siete brotes; cada brote, un penacho de agujas."""
    rng = m.rng
    lim = (-W / 2 + 0.006, W / 2 - 0.006, 0.002, H - 0.006)
    madre = curva(rng, (0, -0.01, 0), rng.uniform(-0.12, 0.12), H * (0.76 + 0.05 * (var % 2)), 12, 0.2, 0.01, 0.2)
    m.rama(madre, 0.0062, 0.0032, (0.185, 0.145, 0.108), 6)
    brotes = [(madre[-6:], 1.0)]
    nl = (11, 12, 10, 12)[var]
    for j in range(nl):
        t = 0.05 + 0.80 * (j + rng.uniform(0, 0.5)) / nl
        i = int(t * 11)
        lado = 1 if (j + var) % 2 else -1
        L = (0.29 - 0.12 * t) * rng.uniform(0.85, 1.15)
        r = curva(rng, madre[i], lado * math.radians(rng.uniform(48, 72)), L, 9, 0.7, rng.uniform(-0.15, 0.3), 0.18)
        r = r[(np.abs(r[:, 0]) < W / 2 - 0.05)]
        if len(r) < 5:
            continue
        m.rama(r, 0.004, 0.0024, (0.20, 0.155, 0.11), 5)
        brotes.append((r[-6:], 0.85))
        if rng.random() < 0.8:                                        # brote de tercer orden
            r2 = curva(rng, r[4], -lado * math.radians(rng.uniform(5, 30)), L * 0.55, 7, 0.4, rng.uniform(-0.1, 0.3), 0.15)
            if np.abs(r2[:, 0]).max() < W / 2 - 0.05:
                m.rama(r2, 0.003, 0.002, (0.20, 0.155, 0.11), 5)
                brotes.append((r2[-5:], 0.7))
    for e, k in brotes:
        e = e[(e[:, 1] < H - 0.045)]
        if len(e) < 3:
            continue
        agujas(m, e, int(rng.uniform(165, 205) * k), (0.055, 0.088), (12, 44), 0.97, limite=lim, claro=rng.uniform(0.9, 1.12))


def celda_roseta(m, W, H, var):
    """el mismo penacho mirado de punta."""
    c = np.array((0, H / 2, 0.0))
    eje = np.linspace(c - (0.004, 0.006, 0.09), c, 6)
    m.rama(eje, 0.004, 0.0025, (0.2, 0.155, 0.11))
    agujas(m, eje, 210 + 30 * var, (0.075, 0.115), (22, 88), 0.9, limite=(-W / 2 + 0.004, W / 2 - 0.004, 0.004, H - 0.004), claro=1.05)


def celda_seca(m, W, H, var):
    """ramita baja muerta: gris, muy ramificada y con cuatro agujas pardas."""
    rng = m.rng

    def ram(p, a, L, r, n):
        pts = curva(rng, p, a, L, 8, -0.1, rng.uniform(-0.1, 0.1), 0.5)
        pts = pts[(np.abs(pts[:, 0]) < W / 2 - 0.01) & (pts[:, 1] < H - 0.01)]
        if len(pts) < 3:
            return
        m.rama(pts, r, r * 0.5, (0.215, 0.185, 0.155), 5)
        if n:
            for j in range(rng.integers(3, 5)):
                i = min(1 + int((j + rng.random()) * len(pts) / 5), len(pts) - 1)
                ram(pts[i], a + (1 if j % 2 else -1) * math.radians(rng.uniform(28, 62)), L * rng.uniform(0.4, 0.62), r * 0.6, n - 1)
        elif rng.random() < 0.35:
            agujas(m, pts, 14, (0.05, 0.08), (15, 60), 0.8, colores=PARDO_PINO, limite=(-W / 2, W / 2, 0, H))
    ram((0, -0.01, 0), rng.uniform(-0.1, 0.1), H * 0.92, 0.0062, 2)


def celda_pinaza(m, W, H, var):
    """alfombra de agujas caídas: densa en medio y deshilachada en los bordes, con alguna escama y ramita."""
    rng = m.rng
    N = 1500
    p = np.stack([rng.uniform(-W / 2, W / 2, N * 3), rng.uniform(0, H, N * 3)], 1)
    r = np.hypot(p[:, 0] / (W / 2), (p[:, 1] - H / 2) / (H / 2))
    az = np.arctan2(p[:, 1] - H / 2, p[:, 0])
    tope = 0.78 + 0.10 * np.sin(az * 3 + 1.0) + 0.07 * np.sin(az * 5 + 4.0)
    man = ruido(256, 256, 62, 77, octavas=3)[np.clip((p[:, 1] / H * 255).astype(int), 0, 255), np.clip((p[:, 0] / W * 255 + 127).astype(int), 0, 255)]
    p = p[rng.random(N * 3) < np.clip((tope - r) / 0.55, 0, 1) ** 0.9 * (0.10 + 0.9 * suave(-0.55, 0.9, man))][:N]
    n = len(p)
    a = rng.uniform(0, 2 * np.pi, n)
    L = rng.uniform(0.055, 0.095, n)
    s = np.linspace(-0.5, 0.5, 5)
    d, q = np.stack([np.cos(a), np.sin(a)], 1), np.stack([-np.sin(a), np.cos(a)], 1)
    for k in (-1, 1):                                                 # las dos agujas del par, abiertas unos grados
        g = rng.uniform(0.02, 0.10, n) * k
        dd = d * np.cos(g)[:, None] + q * np.sin(g)[:, None]
        P = np.zeros((n, 5, 3))
        P[..., :2] = p[:, None] + ((s + 0.5)[None] * L[:, None])[..., None] * dd[:, None] + ((s ** 2) * (L * rng.uniform(-0.25, 0.25, n))[:, None])[..., None] * q[:, None]
        P[..., 2] = rng.uniform(0, 0.012, n)[:, None] + rng.uniform(-0.003, 0.003, (n, 1)) * s
        ok = (np.abs(P[..., 0]).max(1) < W / 2 - 0.004) & (P[..., 1].min(1) > 0.004) & (P[..., 1].max(1) < H - 0.004)
        c = PARDO_PINO[rng.integers(0, 3, n)] * rng.uniform(0.65, 1.25, (n, 1))
        gris = rng.random(n) < 0.25
        c[gris] = np.array((0.27, 0.225, 0.175)) * rng.uniform(0.7, 1.2, (gris.sum(), 1))
        m.hebras(P[ok], c[ok], 0.00085, 0.6, rug=0.8)
    for j in range(16):
        x, y = rng.uniform(-0.17, 0.17), H / 2 + rng.uniform(-0.17, 0.17)
        L1 = rng.uniform(0.012, 0.034)
        m.hoja((x, y, 0.012), (*rng.normal(size=2), 0.02), (rng.normal(0, 0.2), rng.normal(0, 0.2), 1), L1, L1 * rng.uniform(0.6, 0.9), lambda t: np.sin(np.pi * np.clip(t * 0.94 + 0.03, 0, 1)) ** 0.6,
               np.array((0.30, 0.215, 0.155)) * rng.uniform(0.6, 1.2), nt=7, ns=2, rug=0.85)
    for j in range(3):
        m.rama(curva(rng, (rng.uniform(-0.12, 0.12), H * rng.uniform(0.3, 0.6), 0.012), rng.uniform(0, 6), rng.uniform(0.06, 0.13), 7, 0, 0, 0.6), 0.0024, 0.0015, (0.22, 0.18, 0.145), 5)


HACE = {'pino_1': (celda_pino, 0), 'pino_2': (celda_pino, 1), 'pino_3': (celda_pino, 2), 'pino_4': (celda_pino, 3),
        'roseta_1': (celda_roseta, 0), 'roseta_2': (celda_roseta, 1), 'seca': (celda_seca, 0), 'pinaza': (celda_pinaza, 0)}
AO_D = {'pinaza': 0.01, 'hojarasca': 0.03, 'fronda': 0.10, 'fronda_seca': 0.10}


def hojas_blender(nombres):
    """una celda = una escena vista desde arriba en ortográfica: color por las dos caras, normal de cámara y oclusión."""
    import bpy
    from lib import core
    os.makedirs(os.path.join(OBRA, 'celdas'), exist_ok=True)
    for nom in nombres:
        fn, var = HACE[nom]
        x, y, w, h, W = CELDA[nom]
        H = W * h / w
        m = Modelo(sum(map(ord, nom)) * 7 + 5)
        fn(m, W, H, var)
        V, F, C, D, R = m.junta()
        core.reset()
        core.setup_cycles(int(os.environ.get('MP_MUESTRAS', 128)))
        sc = bpy.context.scene
        me = bpy.data.meshes.new('m')
        me.vertices.add(len(V))
        me.vertices.foreach_set('co', V.astype(np.float32).ravel())
        me.loops.add(F.size)
        me.loops.foreach_set('vertex_index', F.ravel().astype(np.int32))
        me.polygons.add(len(F))
        me.polygons.foreach_set('loop_start', np.arange(0, F.size, 3, dtype=np.int32))
        me.update()
        me.shade_smooth()
        for k, d in (('haz', C), ('enves', D)):
            me.attributes.new(k, 'FLOAT_VECTOR', 'POINT').data.foreach_set('vector', d.astype(np.float32).ravel())
        me.attributes.new('rug', 'FLOAT', 'POINT').data.foreach_set('value', R)
        ob = bpy.data.objects.new('m', me)
        sc.collection.objects.link(ob)
        cam = bpy.data.objects.new('c', bpy.data.cameras.new('c'))
        cam.data.type, cam.data.ortho_scale, cam.data.clip_end = 'ORTHO', max(W, H), 20
        cam.location = (W / 2, H / 2, 5) if nom.startswith('fronda') else (0, H / 2, 5)
        sc.collection.objects.link(cam)
        sc.camera = cam
        r = sc.render
        r.resolution_x, r.resolution_y, r.resolution_percentage, r.film_transparent = w, h, 100, True
        sc.cycles.pixel_filter_type, sc.cycles.filter_width = 'BLACKMAN_HARRIS', 1.35
        sc.cycles.max_bounces = 0
        sc.view_settings.view_transform = 'Raw'
        r.image_settings.file_format, r.image_settings.color_mode, r.image_settings.color_depth = 'OPEN_EXR', 'RGBA', '32'
        sal = []
        for paso in range(3):
            mt = bpy.data.materials.new('p')
            nt = mt.node_tree
            nt.nodes.clear()
            out, em = nt.nodes.new('ShaderNodeOutputMaterial'), nt.nodes.new('ShaderNodeEmission')
            nt.links.new(em.outputs[0], out.inputs[0])
            at = lambda k, s='Vector': next(o for o in _at(nt, k).outputs if o.name == s)
            geo = nt.nodes.new('ShaderNodeNewGeometry')
            if paso == 0:
                mx = nt.nodes.new('ShaderNodeMix')
                mx.data_type = 'VECTOR'
                v = [i for i in mx.inputs if i.type == 'VECTOR']
                nt.links.new(geo.outputs['Backfacing'], mx.inputs[0]), nt.links.new(at('haz'), v[-2]), nt.links.new(at('enves'), v[-1])
                nt.links.new([o for o in mx.outputs if o.type == 'VECTOR'][0], em.inputs[0])
            elif paso == 1:
                ma = nt.nodes.new('ShaderNodeVectorMath')
                ma.operation = 'MULTIPLY_ADD'
                ma.inputs[1].default_value = ma.inputs[2].default_value = (0.5, 0.5, 0.5)
                nt.links.new(geo.outputs['Normal'], ma.inputs[0]), nt.links.new(ma.outputs[0], em.inputs[0])
            else:
                ao, co = nt.nodes.new('ShaderNodeAmbientOcclusion'), nt.nodes.new('ShaderNodeCombineXYZ')
                ao.samples = 8
                ao.inputs['Distance'].default_value = AO_D.get(nom, 0.055)
                nt.links.new(ao.outputs['AO'], co.inputs[0]), nt.links.new(at('rug', 'Factor') if any(o.name == 'Factor' for o in _at(nt, 'rug').outputs) else at('rug', 'Fac'), co.inputs[1])
                nt.links.new(co.outputs[0], em.inputs[0])
            me.materials.clear()
            me.materials.append(mt)
            r.filepath = os.path.join(OBRA, 'celdas', f'_{nom}.exr')
            bpy.ops.render.render(write_still=True)
            im = bpy.data.images.load(r.filepath)
            im.colorspace_settings.name = 'Non-Color'
            a = np.empty(w * h * 4, np.float32)
            im.pixels.foreach_get(a)
            bpy.data.images.remove(im)
            sal.append(a.reshape(h, w, 4)[::-1])
        os.remove(r.filepath)
        np.savez_compressed(os.path.join(OBRA, 'celdas', nom + '.npz'), color=sal[0].astype(np.float16), normal=sal[1].astype(np.float16), aux=sal[2].astype(np.float16))
        a = sal[0][..., 3]
        print(f'[hojas] {nom}: {len(F)} triángulos, cobertura {a.mean():.2f}, color medio {np.round(sal[0][..., :3].sum((0, 1)) / a.sum(), 3)}', flush=True)


def _at(nt, k):
    n = nt.nodes.new('ShaderNodeAttribute')
    n.attribute_name = k
    return n


def celda_pina(h=128, w=256):
    """piña vista desde fuera, desenrollada: escamas en rombo (u, la vuelta; v, del pie a la punta)."""
    X, Y = _malla_px(h, w)
    nx, ny = 8, 9
    x, y = X / w * nx, Y / h * ny
    a, b = x + y * 0.5, x - y * 0.5
    fa, fb = a % 1, b % 1
    bor = np.minimum(np.minimum(fa, 1 - fa), np.minimum(fb, 1 - fb))
    v = (fa + 1 - fb) * 0.5
    alt = suave(0, 0.3, bor) * (0.4 + 0.6 * v)
    c = mezcla((0.075, 0.048, 0.032), (0.30, 0.215, 0.14), alt) * (1 + 0.09 * ruido(h, w, 8, 71))[..., None]
    c = mezcla(c, (0.36, 0.30, 0.235), suave(0.32, 0.45, bor) * 0.6)      # ombligo gris de la escama
    n, oc = relieve(alt * 0.004, 0.16 / w)
    return np.concatenate([c, np.ones((h, w, 1))], -1), n * 0.5 + 0.5, np.stack([oc, np.full((h, w), 0.7)], -1)


# foliage.js apaga el color de las hojas un 14-34 % según el racimo: aquí se compensa, para que salgan con su reflectancia de verdad
CLARO = {'pino': 1.42, 'roseta': 1.42, 'seca': 1.2, 'chopo': 1.25, 'platano': 1.15, 'adelfa': 1.22, 'flor': 1.32, 'fronda': 1.32, 'datiles': 1.3, 'mata': 1.35, 'pinaza': 1.5, 'hojarasca': 1.1}


def atlas_hojas():
    """junta las celdas: color con la oclusión corta metida en parte, extendido fuera del alfa; mide la cobertura por mipmap."""
    from PIL import Image
    import impostores as imp
    C, N, O = np.zeros((LADO, LADO, 4), np.float32), np.zeros((LADO, LADO, 3), np.float32), np.zeros((LADO, LADO, 3), np.float32)
    N[...] = (0.5, 0.5, 1)
    O[...] = (1, 0.7, 0)
    for nom, (x, y, w, h, _) in CELDA.items():
        s = np.s_[y:y + h, x:x + w]
        if nom == 'pina':
            c, n, o = celda_pina(h, w)
            C[s], N[s], O[s][..., :2] = c, n, o
            continue
        f = os.path.join(OBRA, 'celdas', nom + '.npz')
        if not os.path.exists(f):
            print('[atlas] falta la celda', nom)
            continue
        d = np.load(f)
        c, n, o = (d[k].astype(np.float32) for k in ('color', 'normal', 'aux'))
        a = np.clip(c[..., 3], 0, 1)
        lim = lambda p: imp.rellena(np.where(a[..., None] > 1e-3, p / np.maximum(a, 1e-3)[..., None], 0), np.where(a > 0.04, a, 0))
        col, nor, aux = lim(c[..., :3]), lim(n[..., :3]), lim(o[..., :3])
        ao = np.clip(aux[..., 0], 0, 1)
        col = np.clip(col * CLARO.get(nom.split('_')[0], 1.0), 0, 0.92) * (0.50 + 0.50 * ao)[..., None]                       # dentro del ramillete, el sol no llega: esto no lo hace el juego
        C[s] = np.concatenate([col, np.clip(a * 1.12 - 0.02, 0, 1)[..., None]], -1)
        nor = nor * 2 - 1
        N[s] = nor / np.maximum(np.linalg.norm(nor, axis=2, keepdims=True), 1e-6) * 0.5 + 0.5
        O[s] = np.stack([0.35 + 0.65 * ao, np.clip(aux[..., 1], 0, 1), np.zeros_like(ao)], -1)
        borde = np.s_[y:y + h, x:x + w, 3]
        q = C[borde]
        q[:2] = q[-2:] = 0
        q[:, :2] = q[:, -2:] = 0
        if not nom.startswith('fronda'):
            q[-2:] = a[-2:]                                          # la ramita llega hasta el borde de abajo
    srgb = np.where(C[..., :3] <= 0.0031308, C[..., :3] * 12.92, 1.055 * np.maximum(C[..., :3], 1e-8) ** (1 / 2.4) - 0.055)
    guarda(HOJAS + '_color', np.concatenate([srgb, C[..., 3:]], -1), quality=84, alpha_quality=80)
    red = lambda q: q.reshape(LADO // 2, 2, LADO // 2, 2, 3).mean((1, 3))
    n = red(N) * 2 - 1
    guarda(HOJAS + '_normal', n / np.linalg.norm(n, axis=2, keepdims=True) * 0.5 + 0.5, quality=84, use_sharp_yuv=True)
    guarda(HOJAS + '_orm', red(O), quality=80)
    # cobertura: factor del alfa en cada mipmap, ≈ 1 + a·m + b·m² (foliage.js, `cob`)
    cob = {}
    for nom, (x, y, w, h, _) in CELDA.items():
        if nom == 'pina':
            continue
        q = C[y:y + h, x:x + w, 3]
        f = imp.cobertura(q, 7 if min(w, h) >= 512 else 6)
        k = np.arange(1, min(6, len(f)))
        A = np.stack([k, k ** 2], 1).astype(float)
        cob[nom] = [round(float(v), 4) for v in np.linalg.lstsq(A, np.array(f)[k] - 1, rcond=None)[0]] + [round(v, 2) for v in f]
        print('[atlas] cobertura', nom, cob[nom])
    json.dump(cob, open(os.path.join(OBRA, 'cobertura.json'), 'w'))


# --------------------------------------------------------------------------------------------------------------------- esqueleto
# ejes de glTF: y hacia arriba, metros
class Esq:
    def __init__(self):
        self.p, self.a, self.m = [], [], []                            # sitio, padre, masa de copa (-1: tronco y ramas madre)

    def cadena(self, pts, padre=-1, masa=-1):
        out = []
        for q in pts:
            self.p.append(np.asarray(q, float))
            self.a.append(padre)
            self.m.append(masa)
            padre = len(self.p) - 1
            out.append(padre)
        return out

    def cierra(self, r_punta=0.0045, r_tronco=0.28, suaviza=2, fijos=0):
        n = len(self.p)
        P, a = np.array(self.p), np.array(self.a)
        hijos = [[] for _ in range(n)]
        for i in range(n):
            if a[i] >= 0:
                hijos[a[i]].append(i)
        puntas = np.zeros(n)
        largo = np.zeros(n)                                            # hasta la punta más lejana
        for i in range(n - 1, -1, -1):                                 # los hijos van siempre después del padre
            puntas[i] += not hijos[i]
            if a[i] >= 0:
                puntas[a[i]] += puntas[i]
                largo[a[i]] = max(largo[a[i]], largo[i] + np.linalg.norm(P[i] - P[a[i]]))
        for _ in range(suaviza):
            Q = P.copy()
            for i in range(fijos, n):
                if hijos[i] and a[i] >= 0:
                    j = max(hijos[i], key=lambda k: puntas[k])
                    Q[i] = 0.5 * P[i] + 0.25 * (P[a[i]] + P[j])
            P = Q
        e = math.log(r_tronco / r_punta) / math.log(max(puntas[0], 2))
        r = r_punta * puntas ** e
        # las ramas adelgazan hacia la punta aunque no se bifurquen
        r *= np.clip(0.72 + 0.28 * np.minimum(largo / 0.8, 1), 0.7, 1)
        r = np.maximum(r, r_punta + 0.0075 * np.minimum(largo, 1.6))
        self.P, self.pa, self.r, self.hijos, self.puntas, self.largo = P, a, r, hijos, puntas, largo
        d = P - P[np.maximum(a, 0)]
        self.dir = d / np.maximum(np.linalg.norm(d, axis=1, keepdims=True), 1e-9)
        # rama de primer orden a la que pertenece cada nudo: comparte fase de viento y tono
        self.rama = np.zeros(n, int)
        for i in range(n):
            self.rama[i] = i if a[i] < 0 or (r[i] < 0.045 and r[a[i]] >= 0.045) else self.rama[a[i]]
        return self


def coloniza(E, A, masa, rng, di=1.2, dk=0.2, paso=0.17, tropismo=(0, 0.1, 0), vueltas=140, desde=0, ruido_=0.12):
    """ramas finas: crecen hacia los puntos A (m, 3) que tengan cerca hasta alcanzarlos."""
    A, masa = np.asarray(A, float), np.asarray(masa)
    P = np.array(E.p[desde:])
    d2 = np.full(len(A), np.inf)
    cerca = np.zeros(len(A), int)
    for i in range(0, len(P), 400):
        q = ((A[:, None] - P[None, i:i + 400]) ** 2).sum(2)
        k = q.argmin(1)
        v = q[np.arange(len(A)), k]
        m = v < d2
        d2[m], cerca[m] = v[m], k[m] + i + desde
    vivo = np.ones(len(A), bool)
    nh = {}
    trop = np.array(tropismo, float)
    for _ in range(vueltas):
        lim = np.where(d2[vivo].min(initial=np.inf) > di * di, np.inf, di * di)      # si ninguno alcanza, que tire el más próximo
        ok = vivo & (d2 <= (lim if np.isfinite(lim) else d2[vivo].min(initial=0) * 1.3))
        if not ok.any():
            break
        ids = np.where(ok)[0]
        nud, inv = np.unique(cerca[ids], return_inverse=True)
        D = np.zeros((len(nud), 3))
        base = np.array([E.p[k] for k in nud])
        v = A[ids] - base[inv]
        np.add.at(D, inv, v / np.maximum(np.linalg.norm(v, axis=1, keepdims=True), 1e-9))
        D /= np.maximum(np.linalg.norm(D, axis=1, keepdims=True), 1e-9)
        D = D + trop + rng.normal(0, ruido_, D.shape)
        D /= np.linalg.norm(D, axis=1, keepdims=True)
        nuevos = []
        for k, (nu, d) in enumerate(zip(nud, D)):
            if nh.get(nu, 0) >= 3:
                vivo[ids[inv == k]] = False
                continue
            nh[nu] = nh.get(nu, 0) + 1
            j = ids[inv == k][0]
            E.p.append(E.p[nu] + d * paso), E.a.append(int(nu)), E.m.append(int(masa[j]))
            nuevos.append(len(E.p) - 1)
        if not nuevos:
            continue
        Q = np.array([E.p[k] for k in nuevos])
        q = ((A[:, None] - Q[None]) ** 2).sum(2)
        k = q.argmin(1)
        v = q[np.arange(len(A)), k]
        m = v < d2
        d2[m], cerca[m] = v[m], np.array(nuevos)[k[m]]
        vivo &= d2 > dk * dk
    return E


def tiende(E, masas, rng, ntr, desde, di=0.8, sinuoso=0.06, alza=0.12, tope=2.6):
    """rama con curva hasta cada masa que haya quedado lejos: sale de la rama más próxima (del tronco, solo si no hay otra).
    Las que piden una rama más larga que `tope` se descartan: saldría una pértiga pelada. Devuelve las que quedan."""
    quedan = []
    for m, r in sorted(masas, key=lambda q: min(np.linalg.norm(np.asarray(p) - q[0]) for p in E.p[desde:])):
        P = np.array(E.p[desde:])
        d = np.linalg.norm(P - m, axis=1)
        if d.min() > tope:
            continue
        quedan.append((m, r))
        if d.min() < di * max(r[0], 0.5):
            continue
        nota = d + np.where(np.arange(desde, desde + len(P)) < ntr, 0.8, 0.0) + 0.9 * np.maximum(P[:, 1] - m[1], 0)
        i = int(nota.argmin()) + desde
        p0, v = E.p[i], m - E.p[i]
        L = np.linalg.norm(v)
        t = unit(p0 - E.p[E.a[i]]) if E.a[i] >= 0 else np.array((0, 1.0, 0))
        q = bezier([p0, p0 + t * L * 0.25 + v * 0.14, p0 + v * 0.62 + (0, L * alza, 0), m - (0, r[1] * 0.35, 0)], max(5, int(L / 0.18)))
        E.cadena(tuerce(q, rng, sinuoso, 1.7)[1:], i)
    return quedan


def bezier(p, n):
    p = np.array(p, float)
    t = np.linspace(0, 1, n)[:, None]
    while len(p) > 1 and p.ndim == 2:
        p = np.repeat(p[None], n, 0)
        break
    while p.shape[1] > 1:
        p = p[:, :-1] * (1 - t[..., None]) + p[:, 1:] * t[..., None]
    return p[:, 0]


def tuerce(pts, rng, amp, frec=1.0):
    """sinuosidad suave, nula en el arranque."""
    n = len(pts)
    t = np.linspace(0, 1, n)
    out = pts.copy()
    for eje in range(3):
        f = rng.uniform(0, 6.28, 3)
        o = sum(np.sin(t * 2 * np.pi * frec * k + f[k - 1]) / k for k in (1, 2, 3))
        o = (o - o[0]) * np.minimum(1, t * 4)
        out[:, eje] += amp * o * (0.35 if eje == 1 else 1)
    return out


# ------------------------------------------------------------------------------------------------------------------------- mallas
def parte(P, N, T, W, V, I):
    return dict(P=np.asarray(P, np.float32).reshape(-1, 3), N=np.asarray(N, np.float32).reshape(-1, 3), T=np.asarray(T, np.float32).reshape(-1, 2),
                W=np.asarray(W, np.float32).reshape(-1, 3), V=np.asarray(V, np.float32).reshape(-1, 2), I=np.asarray(I, np.int64).reshape(-1, 3))


def junta(ps):
    ps = [p for p in ps if p is not None and len(p['I'])]
    n = np.cumsum([0] + [len(p['P']) for p in ps])
    return {k: np.concatenate([p[k] + (n[i] if k == 'I' else 0) for i, p in enumerate(ps)]) for k in 'PNTWVI'}


_ALT = None


def altura_corteza(col, u, v):
    """relieve (m) de la columna en (u, v) del atlas de cortezas, suavizado al paso de la malla."""
    global _ALT
    if _ALT is None:
        a = np.load(os.path.join(OBRA, 'corteza_altura.npy')).astype(np.float32)
        _ALT = {}
        for k, (x0, w, m) in COLUMNA.items():
            q = borroso(a[:, x0:x0 + w], 0.012 / m * w)
            _ALT[k] = q - q.mean()
    q = _ALT[col]
    x0, w, _ = COLUMNA[col]
    return lee(q, np.asarray(u) * w, np.asarray(v) * LADO)


def tubo(pts, r, col, lados, atrib, vueltas_u=None, relieve_=0.0, forma=None, v0=0.0, semilla=0, salto=None, tapa=False, arriba=None):
    """tubo a lo largo de pts (n, 3) con radios r. atrib(P, i) → (viento (n, 3), fase+oclusión (n, 2)) por anillo.
    vueltas_u: cuántas veces repite la columna alrededor. forma(angulo, i) multiplica el radio. salto=(v_limite, cuanto): la columna del
    chopo solo repite su mitad de arriba."""
    pts, r = np.asarray(pts, float), np.asarray(r, float)
    n = len(pts)
    x0, w, metros = COLUMNA[col]
    per = 2 * np.pi * r.max()
    nu = vueltas_u or max(1, int(round(per / metros)))
    k = max(2 if nu > 1 else 3, int(round(lados / nu)))
    # sistema de ejes sin torsión
    t = np.gradient(pts, axis=0)
    t /= np.maximum(np.linalg.norm(t, axis=1, keepdims=True), 1e-9)
    a = np.cross(t[0], (0.31, 0.2, 0.93))
    a /= np.linalg.norm(a)
    Ax = [a]
    for i in range(1, n):
        a = Ax[-1] - t[i] * np.dot(Ax[-1], t[i])
        Ax.append(a / max(np.linalg.norm(a), 1e-9))
    Ax = np.array(Ax)
    Bx = np.cross(t, Ax)
    # v: tantos metros como mida la columna a ese radio, para que la corteza no se estire
    dl = np.concatenate([[0], np.linalg.norm(np.diff(pts, axis=0), axis=1)])
    esc = (w / LADO) / np.maximum(2 * np.pi * np.maximum(r, r.max() * 0.45) / nu, 1e-6)
    v = v0 - np.cumsum(dl * esc)                                       # la imagen va de arriba abajo: subir es bajar en v
    anillos = list(range(n))
    vv = list(v)
    if salto:                                                          # al pasar el límite se repite el anillo con otra v
        lim, sal = salto
        anillos, vv, acum = [], [], 0.0
        for i in range(n):
            anillos.append(i), vv.append(v[i] + acum)
            if v[i] + acum < lim and i < n - 1:
                acum += sal
                anillos.append(i), vv.append(v[i] + acum)
    idx = np.array(anillos)
    vv = np.array(vv)
    u1 = np.linspace(0, 1, k + 1)
    ang = np.concatenate([(j + u1) / nu for j in range(nu)]) * 2 * np.pi
    U = np.tile(u1, nu)
    na = len(ang)
    dirs = np.cos(ang)[None, :, None] * Ax[idx][:, None] + np.sin(ang)[None, :, None] * Bx[idx][:, None]
    rad = np.repeat(r[idx][:, None], na, 1)
    if forma is not None:
        rad = rad * np.array([forma(ang, i) for i in idx])
    if relieve_:
        rad = rad + relieve_ * altura_corteza(col, np.tile(U, (len(idx), 1)), np.repeat(vv[:, None], na, 1)) * np.minimum(1, r[idx] / 0.1)[:, None]
    X = pts[idx][:, None] + rad[..., None] * dirs
    # normal del tubo sin el relieve (lo lleva el mapa de normales), con la conicidad
    N = dirs
    if forma is not None or n > 2:
        dr = np.gradient(r) / np.maximum(np.gradient(np.cumsum(dl)), 1e-6)
        N = dirs - np.clip(dr[idx], -1.2, 1.2)[:, None, None] * t[idx][:, None]
        N = N / np.linalg.norm(N, axis=2, keepdims=True)
    eps = 1.5 / w
    T = np.stack([np.tile((x0 + (eps + U * (1 - 2 * eps)) * w) / LADO, (len(idx), 1)), np.repeat(vv[:, None], na, 1)], -1)
    W, V = atrib(pts, r)
    W, V = np.repeat(W[idx][:, None], na, 1), np.repeat(V[idx][:, None], na, 1)
    q = np.arange(len(idx) * na).reshape(len(idx), na)
    caras = []
    for i in range(len(idx) - 1):
        if idx[i] == idx[i + 1]:
            continue
        for j in range(na - 1):
            if (j + 1) % (k + 1) == 0:
                continue
            A, B, C, D = q[i, j], q[i, j + 1], q[i + 1, j + 1], q[i + 1, j]
            caras += [(A, B, C), (A, C, D)]
    I = np.array(caras)
    if tapa:                                                           # muñón: cierra la punta
        c = len(X.reshape(-1, 3))
        X2 = np.concatenate([X.reshape(-1, 3), pts[-1:]])
        N2 = np.concatenate([N.reshape(-1, 3), t[-1:]])
        T2 = np.concatenate([T.reshape(-1, 2), T[-1].mean(0)[None]])
        I = np.concatenate([I, [(q[-1, j], q[-1, j + 1], c) for j in range(na - 1) if (j + 1) % (k + 1)]])
        return _gira_caras(parte(X2, N2, T2, np.concatenate([W.reshape(-1, 3), W[-1, :1]]), np.concatenate([V.reshape(-1, 2), V[-1, :1]]), I))
    return _gira_caras(parte(X, N, T, W, V, I))


def _gira_caras(p):
    """sentido de las caras según la normal de sus vértices."""
    P, I = p['P'], p['I']
    f = np.cross(P[I[:, 1]] - P[I[:, 0]], P[I[:, 2]] - P[I[:, 0]])
    m = (f * p['N'][I].sum(1)).sum(1) < 0
    I[m] = I[m][:, ::-1]
    return p


def simplifica(pts, r, tol):
    """Douglas-Peucker sobre sitio y radio: índices que se quedan."""
    n = len(pts)
    q = np.concatenate([pts, r[:, None] * 1.5], 1)
    guarda_ = np.zeros(n, bool)
    guarda_[[0, -1]] = True
    pila = [(0, n - 1)]
    while pila:
        a, b = pila.pop()
        if b - a < 2:
            continue
        d = q[b] - q[a]
        L = np.linalg.norm(d)
        v = q[a + 1:b] - q[a]
        h = np.linalg.norm(v - (v @ d / max(L * L, 1e-12))[:, None] * d, axis=1)
        k = int(h.argmax())
        if h[k] > tol(r[a + 1 + k]):
            guarda_[a + 1 + k] = True
            pila += [(a, a + 1 + k), (a + 1 + k, b)]
    return np.where(guarda_)[0]


def ramas(E, atrib_nudos, r_min, lados, col_grueso, col_fino, salta=(), tol=lambda r: 0.10 * r + 0.012, corte=0.05):
    """todas las cadenas de radio ≥ r_min como tubos. salta: nudos que ya dibuja otro (el tronco)."""
    out, salta = [], set(salta)
    n = len(E.P)
    princ = [max(h, key=lambda k: E.r[k]) if h else -1 for h in E.hijos]
    for i in range(n):
        if i in salta or E.r[i] < r_min:
            continue
        p = E.pa[i]
        if p >= 0 and p not in salta and princ[p] == i and E.r[p] >= r_min:
            continue                                                  # no es arranque de cadena
        ch = [i]
        while princ[ch[-1]] >= 0 and E.r[princ[ch[-1]]] >= r_min:
            ch.append(princ[ch[-1]])
        ids = ([p] if p >= 0 else []) + ch
        if len(ids) < 2:
            continue
        r = E.r[ids].copy()
        if p >= 0:
            r[0] = min(r[0], r[1] * 1.35)                              # arranque algo ensanchado, metido en la madre
        k = simplifica(E.P[ids], r, tol)
        ids = np.array(ids)[k]
        rr = r[k]
        col = col_grueso if rr.max() > corte else col_fino
        out.append(tubo(E.P[ids], rr, col, lados(rr.max()), lambda P, R, ids=ids: atrib_nudos(ids), v0=(i * 0.37) % 1))
    return junta(out) if out else None


# -------------------------------------------------------------------------------------------------------------------- follaje
def tarjetas(celda, B, Y, Z, alto, ancho=None, nu=1, nv=2, cae=0.25, comba=0.25, atrib=None, normales=None, t0=0.0, pie=0.0):
    """n tarjetas de una celda. B: arranque (n, 3); Y: hacia dónde crece; Z: su cara. alto: metros del alto de la celda.
    cae: cuánto se dobla hacia atrás en la punta; comba: cuánto se ahueca a lo ancho; pie: hunde el arranque (fracción del alto)."""
    x, y, w, h, _ = CELDA[celda]
    B, Y, Z = (np.asarray(k, float).reshape(-1, 3) for k in (B, Y, Z))
    n = len(B)
    if not n:
        return None
    Y = Y / np.linalg.norm(Y, axis=1, keepdims=True)
    Z = Z - Y * (Z * Y).sum(1, keepdims=True)
    Z /= np.maximum(np.linalg.norm(Z, axis=1, keepdims=True), 1e-9)
    X = np.cross(Y, Z)
    alto = np.broadcast_to(np.asarray(alto, float), (n,))
    ancho = alto * w / h if ancho is None else np.broadcast_to(np.asarray(ancho, float), (n,))
    cae, comba = np.broadcast_to(cae, (n,)), np.broadcast_to(comba, (n,))
    s, t = np.meshgrid(np.linspace(0, 1, nu + 1), np.linspace(t0, 1, nv + 1))
    s, t = s.ravel(), t.ravel()
    xx = s - 0.5
    P = (B[:, None] + Y[:, None] * ((t - pie)[None, :, None] * alto[:, None, None]) + X[:, None] * (xx[None, :, None] * ancho[:, None, None])
         - Z[:, None] * ((cae[:, None] * t[None] ** 2 * alto[:, None] + comba[:, None] * (4 * xx[None] ** 2) * ancho[:, None] * 0.5)[..., None]))
    # la tarjeta doblada se acorta un poco para no estirarse
    T = np.tile(uv_celda(celda, s, t)[None], (n, 1, 1))
    N = normales(P, Z, t)
    W, V = atrib(P, t)
    q = np.arange((nu + 1) * (nv + 1)).reshape(nv + 1, nu + 1)
    I = np.concatenate([np.stack([q[:-1, :-1], q[:-1, 1:], q[1:, 1:]], -1).reshape(-1, 3), np.stack([q[:-1, :-1], q[1:, 1:], q[1:, :-1]], -1).reshape(-1, 3)])
    I = (I[None] + (np.arange(n) * len(s))[:, None, None])
    return parte(P, N, T, W, V, I)


def unit(a):
    return a / np.maximum(np.linalg.norm(a, axis=-1, keepdims=True), 1e-9)


class Copa:
    """densidad de hojas en una rejilla: da la oclusión de cualquier punto atravesándola en muchas direcciones."""

    def __init__(self, C, area, paso=0.3, k=0.55):
        C = np.asarray(C)
        self.o, self.paso, self.k = C.min(0) - 3 * paso, paso, k
        n = np.ceil((C.max(0) + 3 * paso - self.o) / paso).astype(int) + 1
        self.d = np.zeros(n)
        i = ((C - self.o) / paso).astype(int)
        np.add.at(self.d, tuple(i.T), np.broadcast_to(area, (len(C),)) / paso ** 3)
        for e in range(3):                                             # un poco difuminada
            self.d = 0.25 * np.roll(self.d, 1, e) + 0.5 * self.d + 0.25 * np.roll(self.d, -1, e)

    def en(self, P):
        i = np.rint((P - self.o) / self.paso).astype(int)
        ok = np.all((i >= 0) & (i < self.d.shape), -1)
        i = np.clip(i, 0, np.array(self.d.shape) - 1)
        return self.d[i[..., 0], i[..., 1], i[..., 2]] * ok

    def oclusion(self, P, N=None, suelo=0.32, largo=4.5):
        P = np.asarray(P, float).reshape(-1, 3)
        m = 40
        k = np.arange(m) + 0.5
        y = 1 - 1.55 * k / m                                           # casi toda la esfera, menos la de abajo
        a = k * 2.399963
        D = np.stack([np.sqrt(1 - y * y) * np.cos(a), y, np.sqrt(1 - y * y) * np.sin(a)], 1)
        peso = np.where(y > 0, 1.0, 0.45)
        pasos = np.arange(1, int(largo / self.paso) + 1) * self.paso
        tot, sw = np.zeros(len(P)), np.zeros(len(P))
        for d, p in zip(D, peso):
            tau = self.en(P[:, None] + pasos[None, :, None] * d).sum(1) * self.paso * self.k
            q = p if N is None else p * np.clip(0.35 + (N * d).sum(1), 0, 1.35)
            tot += np.exp(-tau) * q
            sw += q
        return suelo + (1 - suelo) * tot / np.maximum(sw, 1e-6)


# ------------------------------------------------------------------------------------------------------------------------ GLB
def _acc(j, b, datos, tipo, comp, norm=False, destino=34962, minmax=False):
    while len(b) % 4:
        b.append(0)
    raw = datos.tobytes()
    j['bufferViews'].append(dict(buffer=0, byteOffset=len(b), byteLength=len(raw), target=destino, **(dict(byteStride=datos.strides[0]) if destino == 34962 else {})))
    b.extend(raw)
    nc = {'SCALAR': 1, 'VEC2': 2, 'VEC3': 3}[tipo]
    a = dict(bufferView=len(j['bufferViews']) - 1, componentType=comp, count=len(datos), type=tipo)
    if norm:
        a['normalized'] = True
    if minmax:
        a['min'], a['max'] = [float(v) for v in datos.min(0)[:nc]], [float(v) for v in datos.max(0)[:nc]]
    j['accessors'].append(a)
    return len(j['accessors']) - 1


def escribe(pid, lods, colision, extras, follaje, especie='mp_costa', carpeta=None):
    """lods: [{'hojas': parte, 'corteza': parte}, …]; colision: (P, I) o None. Texturas fuera del archivo, compartidas."""
    j = dict(asset=dict(version='2.0', generator='costa_pinos.py'), scene=0, scenes=[dict(nodes=[0])], nodes=[], meshes=[], accessors=[], bufferViews=[], materials=[],
             textures=[], images=[], samplers=[dict(magFilter=9729, minFilter=9987, wrapS=10497, wrapT=10497)], extensionsUsed=['EXT_texture_webp'], extensionsRequired=['EXT_texture_webp'])
    b = bytearray()
    for base in (HOJAS, CORTEZA):
        for k in ('color', 'normal', 'orm'):
            j['images'].append(dict(uri=f'{base}_{k}.webp', mimeType='image/webp', name=f'{base}_{k}'))
            j['textures'].append(dict(sampler=0, extensions=dict(EXT_texture_webp=dict(source=len(j['images']) - 1))))
    usa = {k for l in lods for k, p in l.items() if p is not None and len(p['I'])}
    mats = {}
    if 'hojas' in usa:
        mats['hojas'] = len(j['materials'])
        j['materials'].append(dict(name=especie, alphaMode='MASK', alphaCutoff=0.5, doubleSided=True, extras=dict(foliage=especie, follaje=follaje),
                                   pbrMetallicRoughness=dict(baseColorTexture=dict(index=0), metallicRoughnessTexture=dict(index=2), metallicFactor=0.0, roughnessFactor=1.0),
                                   normalTexture=dict(index=1), occlusionTexture=dict(index=2)))
    if 'corteza' in usa:
        mats['corteza'] = len(j['materials'])
        j['materials'].append(dict(name='mp_costa_corteza', pbrMetallicRoughness=dict(baseColorTexture=dict(index=3), metallicRoughnessTexture=dict(index=5), metallicFactor=0.0, roughnessFactor=1.0),
                                   normalTexture=dict(index=4), occlusionTexture=dict(index=5)))
    j['nodes'].append(dict(name=pid, children=[], extras=dict(prop=pid, category='vegetation', **extras)))
    tris = []
    for l, partes in enumerate(lods):
        prims, nt = [], 0
        for k in ('hojas', 'corteza'):
            p = partes.get(k)
            if p is None or not len(p['I']):
                continue
            n8 = np.zeros((len(p['N']), 4), np.int8)
            n8[:, :3] = np.rint(np.clip(unit(p['N']), -1, 1) * 127)
            w8 = np.zeros((len(p['W']), 4), np.uint8)
            w8[:, :3] = np.rint(np.clip(p['W'], 0, 1) * 255)
            v8 = np.zeros((len(p['V']), 4), np.uint8)
            v8[:, :2] = np.rint(np.clip(p['V'], 0, 1) * 255)
            I = p['I'].astype(np.uint32 if len(p['P']) > 65535 else np.uint16).reshape(-1, 1)
            prims.append(dict(attributes=dict(POSITION=_acc(j, b, p['P'], 'VEC3', 5126, minmax=True), NORMAL=_acc(j, b, n8, 'VEC3', 5120, True), TEXCOORD_0=_acc(j, b, p['T'], 'VEC2', 5126),
                                              _WIND=_acc(j, b, w8, 'VEC3', 5121, True), _VEG=_acc(j, b, v8, 'VEC2', 5121, True)),
                              indices=_acc(j, b, I, 'SCALAR', 5125 if I.dtype == np.uint32 else 5123, destino=34963), material=mats[k]))
            nt += len(p['I'])
        j['meshes'].append(dict(name=f'{pid}_LOD{l}', primitives=prims))
        j['nodes'].append(dict(name=f'{pid}_LOD{l}', mesh=len(j['meshes']) - 1))
        j['nodes'][0]['children'].append(len(j['nodes']) - 1)
        tris.append(nt)
    if colision is not None:
        cp, ci = np.asarray(colision[0], np.float32), np.asarray(colision[1], np.uint16).reshape(-1, 1)
        j['meshes'].append(dict(name=f'{pid}_COL', primitives=[dict(attributes=dict(POSITION=_acc(j, b, cp, 'VEC3', 5126, minmax=True)), indices=_acc(j, b, ci, 'SCALAR', 5123, destino=34963))]))
        j['nodes'].append(dict(name='COL', mesh=len(j['meshes']) - 1, extras=dict(collider=True)))
        j['nodes'][0]['children'].append(len(j['nodes']) - 1)
    while len(b) % 4:
        b.append(0)
    j['buffers'] = [dict(byteLength=len(b))]
    t = json.dumps(j, separators=(',', ':')).encode()
    t += b' ' * (-len(t) % 4)
    ruta = os.path.join(carpeta or SALIDA, pid + '.glb')
    os.makedirs(os.path.dirname(ruta), exist_ok=True)
    with open(ruta + '.tmp~', 'wb') as f:
        f.write(struct.pack('<4sII', b'glTF', 2, 28 + len(t) + len(b)) + struct.pack('<I4s', len(t), b'JSON') + t + struct.pack('<I4s', len(b), b'BIN\0') + b)
    os.replace(ruta + '.tmp~', ruta)
    Q = np.concatenate([p['P'] for p in lods[0].values() if p is not None and len(p['I'])])
    tam = [round(float(v), 3) for v in Q.max(0) - Q.min(0)]
    print(f'[modelos] {pid}: {" / ".join(map(str, tris))} triángulos, {tam[0]:.2f} × {tam[1]:.2f} × {tam[2]:.2f} m, y de {Q[:, 1].min():.2f} a {Q[:, 1].max():.2f}, {os.path.getsize(ruta) / 1024:.0f} KB', flush=True)
    return dict(id=pid, file=pid + '.glb', node=pid, size=tam, tris=tris[0], sizeKB=round(os.path.getsize(ruta) / 1024), surface=extras.get('surface', 'wood'), category='vegetation',
                collider='mesh' if colision is not None else None, colliderNode='COL' if colision is not None else None, lod1=pid + '_LOD1' if len(tris) > 1 else None,
                lod1Tris=tris[1] if len(tris) > 1 else None, materials=[m['name'] for m in j['materials']], pivot='origin')


def ficha(entradas):
    """manifiesto propio del borrador: props_manifest.mas.plantas.json."""
    f = os.path.join(SALIDA, 'props_manifest.mas.plantas.json')
    d = json.load(open(f)) if os.path.exists(f) else {'props': {}}
    d['props'].update({e['id']: e for e in entradas})
    d['props'] = dict(sorted(d['props'].items()))
    json.dump(d, open(f + '.tmp~', 'w'), indent=1, ensure_ascii=False)
    os.replace(f + '.tmp~', f)


def cob_media(celdas_):
    """compensación de cobertura de unas celdas, para `cob` de foliage.js."""
    c = json.load(open(os.path.join(OBRA, 'cobertura.json')))
    return np.mean([c[k][:2] for k in celdas_], 0).round(4).tolist()


def prisma(pts, r, lados=8):
    """colisión de un tronco: tubo cerrado de pocas caras."""
    pts = np.asarray(pts, float)
    a = np.arange(lados) * 2 * np.pi / lados
    V = np.concatenate([p + np.stack([np.cos(a) * q, 0 * a, np.sin(a) * q], 1) for p, q in zip(pts, r)])
    I = []
    for i in range(len(pts) - 1):
        for j in range(lados):
            k = (j + 1) % lados
            A, B, C, D = i * lados + j, i * lados + k, (i + 1) * lados + k, (i + 1) * lados + j
            I += [(A, C, B), (A, D, C)]
    f = (len(pts) - 1) * lados
    I += [(0, k, k + 1) for k in range(1, lados - 1)] + [(f, f + k + 1, f + k) for k in range(1, lados - 1)]
    return V, np.array(I)


# ------------------------------------------------------------------------------------------------------------------------ pinos
def masas_copa(rng, centro, radios, n, alto_min=-0.12, sep=0.5, rx=(0.9, 1.45), ry=(0.42, 0.75), baja=4):
    """masas de copa repartidas sobre una sombrilla irregular, sin que se fundan unas con otras."""
    out = []
    c, R = np.array(centro, float), np.array(radios, float)
    intentos = 0
    while len(out) < n and intentos < 20000:
        intentos += 1
        y = rng.uniform(alto_min, 1.0)
        a = rng.uniform(0, 2 * np.pi)
        q = np.array((math.sqrt(1 - y * y) * math.cos(a), y, math.sqrt(1 - y * y) * math.sin(a)))
        k = rng.uniform(0.72, 1.06)
        p = c + q * R * k
        r = np.array((rng.uniform(*rx), rng.uniform(*ry), rng.uniform(*rx)))
        if all(np.linalg.norm((p - o[0]) / (1.0, 0.62, 1.0)) > sep * (r[0] + o[1][0]) for o in out):
            out.append((p, r))
    for j in range(baja):                                              # ramas bajas largas, sueltas
        a = rng.uniform(0, 2 * np.pi)
        p = c + np.array((math.cos(a) * R[0] * rng.uniform(0.75, 1.0), -R[1] * rng.uniform(0.35, 0.62), math.sin(a) * R[2] * rng.uniform(0.75, 1.0)))
        out.append((p, np.array((rng.uniform(0.6, 0.95), rng.uniform(0.3, 0.45), rng.uniform(0.6, 0.95)))))
    return out


def atractores(rng, masas, por, arriba=0.35):
    A, M = [], []
    for k, (c, r) in enumerate(masas):
        n = int(por * r[0] * r[2] / 1.2)
        q = unit(rng.normal(size=(n, 3))) * (rng.random(n) ** (1 / 2.2))[:, None]
        q[:, 1] = np.where(q[:, 1] < -0.25, -q[:, 1] * arriba, q[:, 1])
        A.append(c + q * r)
        M += [k] * n
    return np.concatenate(A), np.array(M)


class Arbol:
    """viento, fase, oclusión y normales de lo que cuelga de un esqueleto."""

    def __init__(self, E, masas, copa, H, centro, fase, aleteo=0.75, r_rama=0.05):
        self.E, self.copa, self.H, self.centro, self.fase, self.aleteo, self.r_rama = E, copa, H, np.asarray(centro, float), fase, aleteo, r_rama
        self.mc, self.mr, self.ms = np.array([m[0] for m in masas]), np.array([m[1] for m in masas]), np.array(E.m)

    def nudo(self, ids):
        E = self.E
        p = E.P[ids]
        w = np.zeros((len(ids), 3))
        w[:, 0] = np.clip(p[:, 1] / self.H, 0, 1) ** 1.7
        w[:, 1] = np.clip(1 - E.r[ids] / self.r_rama, 0, 1) * 0.55
        return w, np.stack([[self.fase[k] for k in E.rama[ids]], self.copa.oclusion(p, None, 0.3)], 1)

    def atr(self, ids, jit):
        f = np.clip(np.array([self.fase[k] for k in self.E.rama[ids]]) * 0.75 + 0.25 * jit, 0, 1)
        w0 = self.nudo(ids)[0]

        def fn(P, t):
            n_, k = P.shape[:2]
            W, V = np.zeros((n_, k, 3)), np.zeros((n_, k, 2))
            W[..., 0] = np.clip(P[..., 1] / self.H, 0, 1) ** 1.7
            W[..., 1] = w0[:, None, 1] + 0.35 * t
            W[..., 2] = self.aleteo * t ** 1.3
            V[..., 0] = f[:, None]
            V[..., 1] = self.copa.oclusion(P.reshape(-1, 3), None, 0.30).reshape(n_, k)
            return W, V
        return fn

    def nor(self, ids, Yk):
        """la normal de cada tarjeta mira hacia fuera de su masa, con algo de su propia cara para que la copa no quede lisa."""
        cm, rm = self.mc[self.ms[ids]], self.mr[self.ms[ids]]

        def fn(P, Z_, t):
            q = unit((P - cm[:, None]) / rm[:, None])
            g = unit(P - self.centro + (0, 0.8, 0))
            cara = np.where((Z_ * q.mean(1)).sum(1) > 0, 1, -1)[:, None, None] * Z_[:, None]
            return unit(q * 0.60 + g * 0.22 + Yk[:, None] * 0.22 + cara * 0.20 + np.array((0, 0.10, 0)))
        return fn


PINOS = {
    # tronco algo sinuoso, copa ancha de sombrilla irregular
    'mp_pino_01': dict(semilla=11, tronco=[(0, 0, 0), (0.22, 1.7, 0.05), (-0.10, 3.5, 0.30), (0.42, 5.2, 0.12)], r=0.30, copa=((0.5, 7.9, 0.2), (3.6, 2.95, 3.4)), masas=23, ramas=4,
                       sprays=1720, rosetas=230, h=11.6),
    # inclinado sobre la calzada: sale torcido de la acera y se endereza; copa cargada hacia +x
    'mp_pino_02': dict(semilla=29, tronco=[(0, 0, 0), (0.75, 1.5, 0.08), (2.00, 3.2, -0.18), (2.75, 5.3, 0.10)], r=0.29, copa=((3.2, 8.2, 0.1), (3.7, 2.7, 3.2)), masas=20, ramas=4,
                       sprays=1640, rosetas=210, h=11.2),
}
FOLLAJE_PINO = dict(atlas='mp_costa', wrap=0.34, trans=[1.10, 1.06, 0.42], transK=0.75, rough=0.95, normalScale=0.55, albedo=1.0, tone=0.6)


def base_tronco(rng, r0, alto=0.5, n=5, k=0.42):
    """ensanche del pie con sus raíces: multiplica el radio según el ángulo y la cota."""
    f = rng.uniform(0, 6.28, n)
    p = rng.uniform(0.6, 1.0, n)

    def forma(y):
        def g(ang):
            lob = sum(p[i] * np.maximum(0, np.cos(ang - (i * 2 * np.pi / n + f[i] * 0.12))) ** 3 for i in range(n))
            e = math.exp(-max(y, -0.05) / alto)
            return 1 + k * e * (0.45 + 0.85 * lob) + 0.035 * np.sin(ang * 2 + f[0] + y * 0.9) + 0.025 * np.sin(ang * 3 + f[1] - y * 1.7)
        return g
    return forma


def hace_pino(pid):
    c = PINOS[pid]
    rng = np.random.default_rng(c['semilla'])
    E = Esq()
    # ---- tronco y ramas madre
    pts = tuerce(bezier(c['tronco'], 34), rng, 0.045, 1.3)
    pts = np.concatenate([[pts[0] - (pts[1] - pts[0]) / np.linalg.norm(pts[1] - pts[0]) * 0.28], pts])
    tr = E.cadena(pts)
    masas = masas_copa(rng, *c['copa'], c['masas'])
    centro = np.array(c['copa'][0])
    a0 = rng.uniform(0, 6.28)
    n = c['ramas']
    for k in range(n):                                                 # cada una sube hacia una masa alta de su sector
        a = a0 + 2 * np.pi * k / n
        sec = max(masas[:c['masas']], key=lambda m: np.dot(unit((m[0] - centro)[[0, 2]]), (math.cos(a), math.sin(a))) + 0.10 * (m[0][1] - centro[1]) + rng.uniform(0, 0.3))
        i = tr[-1 - (0, 5, 10, 14, 17)[k % 5]]
        p0 = E.p[i]
        d = sec[0] - p0
        tg = unit(E.p[i] - E.p[i - 1])
        L = np.linalg.norm(d)
        q = bezier([p0, p0 + tg * L * 0.22 + d * 0.10, p0 + d * 0.55 + (0, L * 0.06, 0), sec[0] - (0, sec[1][1] * 0.5, 0)], max(6, int(L / 0.19)))
        E.cadena(tuerce(q, rng, 0.07, 1.6)[1:], i)
    masas = tiende(E, masas, rng, len(tr), len(tr) - 16)
    fijos = len(E.p)
    A, M = atractores(rng, masas, 74)
    coloniza(E, A, M, rng, di=1.0, dk=0.20, paso=0.17, tropismo=(0, 0.10, 0), desde=len(tr) - 14)
    E.cierra(r_punta=0.0042, r_tronco=c['r'], suaviza=2, fijos=len(tr))
    # el tronco adelgaza poco a poco, no a saltos en cada rama
    it = np.array(tr)
    y = np.cumsum(np.concatenate([[0], np.linalg.norm(np.diff(E.P[it], axis=0), axis=1)]))
    q = E.r[it]
    sig = 0.38
    peso_ = np.exp(-0.5 * ((y[:, None] - y[None]) / sig) ** 2)
    q = (peso_ * q[None]).sum(1) / peso_.sum(1)                        # el paso de una horquilla a la siguiente, en suave
    q = q / q[0] * c['r'] * (1 - 0.10 * y / y[-1])
    q[-3:] = np.minimum(q[-3:], np.linspace(1.12, 1.0, 3) * max(E.r[k] for k in E.hijos[it[-1]]))
    E.r[it] = np.minimum.accumulate(q)
    H = c['h']
    fase = {k: v for k, v in zip(np.unique(E.rama), np.random.default_rng(5).random(len(np.unique(E.rama))))}

    # ---- ramilletes: en las puntas y en el último tramo de cada ramita
    pu = np.array([i for i in range(fijos, len(E.P)) if E.r[i] < 0.0125 and E.largo[i] < 0.42])
    peso = np.where(E.largo[pu] == 0, 3.0, 1.0)
    ns = c['sprays']
    el = rng.choice(pu, ns, replace=len(pu) < ns, p=peso / peso.sum())
    mc = np.array([m[0] for m in masas])
    mr = np.array([m[1] for m in masas])
    ms = np.array(E.m)
    fuera = unit((E.P[el] - mc[ms[el]]) / mr[ms[el]])
    Y = unit(E.dir[el] * 0.75 + fuera * 0.55 + np.array((0, 0.45, 0)) + rng.normal(0, 0.34, (ns, 3)))
    Z = unit(fuera * 0.6 + np.array((0, 0.7, 0)) + rng.normal(0, 0.65, (ns, 3)))
    alto = 0.66 * rng.uniform(0.86, 1.16, ns)
    B = E.P[el] - Y * (alto * 0.10)[:, None]
    copa = Copa(B + Y * (alto * 0.5)[:, None], 0.22 * alto ** 2 * 1.2, 0.32, 0.9)

    A_ = Arbol(E, masas, copa, H, centro, fase)
    nudo, atr, nor = A_.nudo, A_.atr, A_.nor
    hojas = []
    cual = rng.integers(0, 4, ns)
    jit = rng.random(ns)
    plana = rng.random(ns) < 0.72                                      # el resto se dobla: las planas bastan dentro de la masa
    for k in range(4):
        for nv in (1, 2):
            m = (cual == k) & (plana == (nv == 1))
            hojas.append(tarjetas(f'pino_{k + 1}', B[m], Y[m], Z[m], alto[m], nu=1, nv=nv, cae=rng.uniform(-0.05, 0.30, m.sum()) * (nv - 0.6), comba=0.0, atrib=atr(el[m], jit[m]), normales=nor(el[m], Y[m])))
    nr = c['rosetas']
    punt = pu[E.largo[pu] < 0.2]
    er = rng.choice(punt, nr, replace=len(punt) < nr)
    fr = unit((E.P[er] - mc[ms[er]]) / mr[ms[er]])
    Zr = unit(E.dir[er] * 0.6 + fr * 0.8 + rng.normal(0, 0.3, (nr, 3)) + (0, 0.25, 0))
    Yr = np.cross(Zr, unit(rng.normal(size=(nr, 3))))
    hr = 0.27 * rng.uniform(1.0, 1.35, nr)
    Br = E.P[er] + Zr * rng.uniform(0.02, 0.20, nr)[:, None] + rng.normal(0, 0.06, (nr, 3))
    jr = rng.random(nr)
    for k in range(2):
        m = np.arange(nr) % 2 == k
        hojas.append(tarjetas(f'roseta_{k + 1}', Br[m], Yr[m], Zr[m], hr[m], nu=1, nv=1, cae=0.0, comba=0.0, atrib=atr(er[m], jr[m]), normales=nor(er[m], Zr[m]), pie=0.5))
    # ---- ramas bajas secas: cuelgan del tronco y de las ramas madre
    sec = []
    ns2 = 16
    cand = [i for i in tr if 2.6 < E.P[i][1] < 5.4]
    es = rng.choice(cand, ns2)
    a = rng.uniform(0, 6.28, ns2)
    Ys = unit(np.stack([np.cos(a), rng.uniform(-0.25, 0.35, ns2), np.sin(a)], 1))
    hs = rng.uniform(0.5, 1.05, ns2)
    Bs = E.P[es] + Ys * (E.r[es] * 0.7)[:, None]
    sec.append(tarjetas('seca', Bs, Ys, unit(np.cross(Ys, rng.normal(size=(ns2, 3)))), hs, nu=1, nv=2, cae=0.12, comba=0.0, atrib=atr(es, rng.random(ns2)),
                        normales=lambda P, Z_, t: np.repeat(unit(Ys * 0.4 + (0, 0.6, 0))[:, None], P.shape[1], 1)))
    # ---- piñas: en grupos de una a tres bajo las ramillas
    pinas = []
    gr = np.array([i for i in range(fijos, len(E.P)) if 0.006 < E.r[i] < 0.02])
    for i in rng.choice(gr, 12, replace=False):
        for k in range(rng.integers(1, 4)):
            a = rng.uniform(0, 6.28)
            d = unit(np.array((math.cos(a), -rng.uniform(0.5, 1.6), math.sin(a))))
            pinas.append(pina(E.P[i] + d * 0.02, d, rng.uniform(0.075, 0.10), 6, 3, atr(np.array([i]), np.array([0.5]))))
    foll = junta(hojas + sec + pinas)

    # ---- corteza
    pie = base_tronco(rng, c['r'])

    def tronco(paso, lados, rel):
        yy = y - 0.28
        s = np.concatenate([np.arange(-0.28, 0.45, paso * 0.85), np.arange(0.45, 2.5, paso), np.arange(2.5, yy[-1] - 0.1, paso * 2.6), [yy[-1]]])
        X = np.stack([np.interp(s, yy, E.P[it][:, k]) for k in range(3)], 1)
        R = np.interp(s, yy, E.r[it])
        v = nudo(it)
        vi = np.stack([np.interp(s, yy, v[1][:, 1])], 1)
        suelo = np.clip(0.50 + s / 0.5, 0.45, 1)[:, None]                # contacto con el suelo
        return tubo(X, R, 'pino', lados, lambda P_, r_: (np.stack([np.clip(P_[:, 1] / H, 0, 1) ** 1.7, 0 * s, 0 * s], 1), np.concatenate([np.full((len(s), 1), 0.5), vi * suelo], 1)),
                    vueltas_u=2, relieve_=rel, forma=lambda ang, i: pie(s[i])(ang), v0=0.13)
    lad = lambda r: 12 if r > 0.13 else 8 if r > 0.075 else 6 if r > 0.045 else 4 if r > 0.026 else 3
    cort0 = junta([tronco(0.092, 28, 1.2), ramas(E, nudo, 0.0084, lad, 'pino', 'ramita_pino', salta=tr, tol=lambda r: 0.16 * r + (0.016 if r > 0.02 else 0.034))])
    # ---- nivel 2
    k1 = rng.permutation(ns)[:int(ns * 0.44)]
    h1 = [tarjetas(f'pino_{k + 1}', B[q], Y[q], Z[q], alto[q] * 1.36, nu=1, nv=1, cae=0.06, comba=0.0, atrib=atr(el[q], jit[q]), normales=nor(el[q], Y[q])) for k in range(4) for q in [k1[cual[k1] == k]]]
    lad1 = lambda r: 6 if r > 0.1 else 4 if r > 0.05 else 3
    cort1 = junta([tronco(0.42, 12, 0.8), ramas(E, nudo, 0.026, lad1, 'pino', 'ramita_pino', salta=tr, tol=lambda r: 0.35 * r + 0.03)])
    q = [0, 5, 10, 16, 22, len(tr) - 1]
    col = prisma(E.P[it][q], E.r[it][q] * np.array((1.25, 1.1, 1, 1, 1, 1)))
    fo = dict(FOLLAJE_PINO, cob=cob_media(['pino_1', 'pino_2', 'pino_3', 'pino_4']))
    e = escribe(pid, [dict(hojas=foll, corteza=cort0), dict(hojas=junta(h1), corteza=cort1)], col, dict(surface='wood', wind=1, lod_dist=44, foliage='mp_costa'), fo)
    e['notes'] = 'Pino carrasco adulto. Pivote: centro del tronco a cota de acera (baja 28 cm). COL = tronco. Peana aparte: mp_pino_peana.'
    print(f'    tronco {len(tronco(0.092, 28, 1.2)["I"])}, ramas {len(cort0["I"]) - len(tronco(0.092, 28, 1.2)["I"])}, follaje {len(foll["I"])}; nivel 2: corteza {len(cort1["I"])}, hojas {sum(len(x["I"]) for x in h1 if x)}; nudos {len(E.P)}')
    return e


def pina(p, d, L, lados, an, atrib):
    """piña de pino carrasco: huso con las escamas de la celda `pina`."""
    d = np.asarray(d, float)
    a = unit(np.cross(d, (0.2, 0.1, 0.97)))
    b = np.cross(d, a)
    t = np.linspace(0, 1, an + 2)
    r = 0.215 * L * np.sin(np.pi * np.clip(t * 0.90 + 0.07, 0, 1)) ** 0.7
    r[-1] *= 0.35
    an_ = np.linspace(0, 2 * np.pi, lados + 1)
    D = np.cos(an_)[None, :, None] * a + np.sin(an_)[None, :, None] * b
    X = np.asarray(p) + (t * L)[:, None, None] * d + r[:, None, None] * D
    N = unit(D + ((t - 0.42) * 1.6)[:, None, None] * d)
    T = uv_celda('pina', np.tile(np.linspace(0, 1, lados + 1), (len(t), 1)), np.repeat(1 - t[:, None], lados + 1, 1), 4)
    W, V = atrib(X.reshape(1, -1, 3), np.zeros(X.shape[0] * X.shape[1]))
    W[..., 2] = 0
    q = np.arange(len(t) * (lados + 1)).reshape(len(t), -1)
    I = np.concatenate([np.stack([q[:-1, :-1], q[:-1, 1:], q[1:, 1:]], -1).reshape(-1, 3), np.stack([q[:-1, :-1], q[1:, 1:], q[1:, :-1]], -1).reshape(-1, 3)])
    return _gira_caras(parte(X, N, T, W, V, I))


def peana(pid='mp_pino_peana'):
    """raíces que asoman alrededor del tronco, con pinocha entre ellas: va en el mismo sitio y giro que el pino, sobre la tierra del
    alcorque (cabe en uno de 1,4 m de lado en adelante; las raíces se hunden antes del marco)."""
    rng = np.random.default_rng(77)
    raices, hojas = [], []
    for k in range(7):                                                 # lomos que salen de dentro del tronco y se entierran: sin punta ni corte a la vista
        a = k * 0.8976 + rng.uniform(-0.28, 0.28)
        h0, cae, ancho = rng.uniform(0.09, 0.19), rng.uniform(0.11, 0.19), rng.uniform(0.085, 0.13)
        t = np.linspace(0, 1, 13)
        d = 0.15 + 0.56 * t
        g = a + rng.uniform(-0.40, 0.40) * t ** 1.6 + 0.05 * np.sin(t * 6 + k) * t
        r = ancho * (1 - 0.62 * t)
        lomo = h0 * np.exp(-np.maximum(d - 0.32, -0.08) / cae) - 0.085 * np.maximum(d - 0.34, 0) / 0.37 + 0.007 * np.sin(t * 9 + k * 2)
        X = np.stack([np.cos(g) * d, lomo - r, np.sin(g) * d], 1)
        q = tubo(X, r, 'pino', 14, lambda p, r_: (0 * p, np.stack([0 * r_ + 0.5, np.clip(0.42 + (p[:, 1] + r_) * 3.0, 0.40, 0.85)], 1)), vueltas_u=1, relieve_=0.45,
                 forma=lambda an, i, k=k: 1 + 0.09 * np.sin(an * 2 + k) + 0.05 * np.sin(an * 3 + i * 0.6 + k), v0=k * 0.137 + 0.05)
        q['I'] = q['I'][(q['P'][:, 1][q['I']] > -0.055).any(1)]          # lo enterrado no se guarda
        raices.append(q)
    for k in range(5):                                                 # pinocha acumulada contra el tronco
        a, L = k * 1.257 + 0.5, 0.50 * rng.uniform(0.9, 1.1)
        c, b = np.array((math.cos(a), math.sin(a))) * 0.42, rng.uniform(0, 6.283)
        u, v = np.meshgrid(np.linspace(0, 1, 5), np.linspace(0, 1, 5))
        x, z = (u - 0.5) * L, (0.5 - v) * L
        X = np.stack([c[0] + x * math.cos(b) - z * math.sin(b), 0 * x, c[1] + x * math.sin(b) + z * math.cos(b)], -1)
        d = np.hypot(X[..., 0], X[..., 2])
        X[..., 1] = -0.004 + 0.003 * k + 0.034 * np.exp(-np.maximum(d - 0.33, 0) / 0.05)
        i = np.arange(25).reshape(5, 5)
        I = np.concatenate([np.stack([i[:-1, :-1], i[:-1, 1:], i[1:, 1:]], -1).reshape(-1, 3), np.stack([i[:-1, :-1], i[1:, 1:], i[1:, :-1]], -1).reshape(-1, 3)])
        hojas.append(_gira_caras(parte(X, np.broadcast_to((0.0, 1.0, 0.0), X.shape), uv_celda('pinaza', u, v), 0 * X, np.broadcast_to((rng.random(), 0.8), X.shape[:2] + (2,)), I)))
    fo = dict(FOLLAJE_PINO, transK=0.0, tone=0.4, cob=cob_media(['pinaza']))
    e = escribe(pid, [dict(hojas=junta(hojas), corteza=junta(raices)), dict(hojas=hojas[0], corteza=raices[0])], None, dict(surface='grass', wind=0, lod_dist=30, foliage='mp_costa'), fo)
    e['notes'] = 'Raíces y pinocha del pie de mp_pino_01/02: mismo sitio y giro que el pino. Las losas levantadas de alrededor: costa_pinos.losas_levantadas().'
    return e


def losas_levantadas(altura, x, z, lado=1.5, giro=0.0, marco=0.12, semilla=0, alza=0.055):
    """Losas de 60 × 40 cm levantadas por las raíces en las dos o tres caras más castigadas de un alcorque, para el nivel (material
    mp_losa). altura(x, z) → cota del suelo. Devuelve [(pts, tris, uvs, normales)] en coordenadas del juego: una tupla por losa, lista
    para base.malla(B, 'mp_losa', pts, tris, uvs, normales=normales). Cada losa apoya su borde de fuera a ras del suelo y sube hacia
    el tronco (canto visto de 2 a 6 cm, arista biselada); alguna está partida en dos trozos con distinta inclinación."""
    rng = np.random.default_rng(1000 + semilla)
    cg, sg = math.cos(giro), math.sin(giro)
    mundo = lambda u, w: (x + u * cg - w * sg, z + u * sg + w * cg)
    h, G, out = lado / 2 + marco, 0.05, []
    peor = rng.uniform(0, 6.283)
    for cara in range(4):
        a = cara * math.pi / 2
        f = 0.5 + 0.5 * math.cos(a - peor)                             # cuánto castigan las raíces esta cara
        if f < 0.35:
            continue
        ca, sa = round(math.cos(a)), round(math.sin(a))
        n = int(round(2 * h / 0.6))
        for j in range(n):
            t0 = -h + (2 * h) * j / n
            anc, fondo = 2 * h / n - 0.008, 0.40
            sube = alza * f * rng.uniform(0.45, 1.1) * (1 - 0.35 * abs((j + 0.5) / n - 0.5) * 2)
            if sube < 0.012:
                continue
            trozos = [(0.0, anc, sube, 0.0)]
            if rng.random() < 0.3:
                c = anc * rng.uniform(0.35, 0.65)
                trozos = [(0.0, c - 0.004, sube, rng.uniform(-0.03, 0.03)), (c + 0.004, anc, sube * rng.uniform(0.35, 0.8), rng.uniform(-0.03, 0.03))]
            k = rng.integers(0, 40)
            for a0, a1, s_, lad in trozos:
                bis = 0.007
                aros = []
                for ins, y in ((0.0, -G), (0.0, -bis), (bis * 0.3, -bis * 0.3), (bis, 0.0)):
                    aros.append([(a0 + ins, 0.0 + ins, y), (a1 - ins, 0.0 + ins, y), (a1 - ins, fondo - ins, y), (a0 + ins, fondo - ins, y)])
                P, U = [], []
                for ar in aros:
                    for p, q, y in ar:
                        u, w = ca * (h + q) - sa * (t0 + p), sa * (h + q) + ca * (t0 + p)
                        X, Z = mundo(u, w)
                        P.append((X, float(altura(X, Z)) + 0.002 + s_ * (1 - q / fondo) ** 1.15 + lad * (p / anc - 0.5) + y, Z))
                        U.append((0.6 * (k % 4) + 0.008 + p, 0.4 * (k // 4 % 6) + 0.008 + q * 0.96 - (0.0 if y > -G else 0.045)))
                T = []
                for i in range(3):
                    for e in range(4):
                        A, B, C, D = i * 4 + e, i * 4 + (e + 1) % 4, i * 4 + 4 + (e + 1) % 4, i * 4 + 4 + e
                        T += [(A, B, C), (A, C, D)]
                T += [(12, 13, 14), (12, 14, 15)]
                P, T = np.array(P), np.array(T)
                N = np.zeros_like(P)
                cen = P.mean(0) - (0, 0.05, 0)
                nf = np.cross(P[T[:, 1]] - P[T[:, 0]], P[T[:, 2]] - P[T[:, 0]])
                mal = (nf * (P[T].mean(1) - cen)).sum(1) < 0
                T[mal], nf[mal] = T[mal][:, ::-1], -nf[mal]
                for c in range(3):
                    np.add.at(N, T[:, c], nf)
                N = unit(N)
                N[12:] = unit(nf[-2:].sum(0))
                out.append((P.tolist(), [tuple(int(v) for v in t) for t in T], U, N.tolist()))
    return out


MODELOS = {**{k: hace_pino for k in PINOS}, 'mp_pino_peana': peana}


def modelos(ids):
    ficha([MODELOS[i](i) for i in (ids or MODELOS)])


def args():
    a = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else sys.argv[1:]
    return a[0] if a else '', a[1:]


if __name__ == '__main__':
    orden, resto = args()
    if orden == 'cortezas':
        cortezas()
    elif orden == 'hojas':
        hojas_blender(resto or list(HACE))
    elif orden == 'atlas':
        atlas_hojas()
    elif orden == 'modelos':
        modelos(resto)
