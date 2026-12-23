#!/usr/bin/env python3
"""Texturas de DETALLE del mapa (originales, generadas por procedimiento, repetibles sin costura).

    python3 -P tools/world/make_detail.py [familia ...]

Salida: public/assets/env/textures/detail/<familia>.jpg (RGB 1024², JPEG 4:4:4 calidad 94)
  R, G  normal tangente de micro-relieve (convención OpenGL, +Y hacia arriba en la imagen)
  B     "cresta/cavidad" (0,5 = neutro): >0,5 grano que asoma (más claro y más liso), <0,5 poro o
        cavidad (más oscuro y más áspero). El sombreador lo aplica al albedo y a la rugosidad.
Cada canal tiene media exacta neutra: en los mips lejanos el detalle desaparece solo (no oscurece ni aclara).
El sombreador (src/world/materials.js) lo repite cada `detailTile` metros (0,3-0,5 m → 2000-3400 px/m) y lo
mezcla con el material base hasta ~12 m; da el grano de 1-20 mm que una textura de 2K no tiene a 1 m.

Familias: plaster (enlucido/revoco), stone (piedra/adoquín/granito), concrete (hormigón/baldosa de
cemento), asphalt (árido en betún), clay (ladrillo/terracota/baldosa), wood (fibra de madera).
Además: grunge.jpg (ruido de rotura del mapa de desgaste, ver grunge()).
"""
import os
import sys

import numpy as np
from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, '..', '..'))
OUT = os.path.join(ROOT, 'public', 'assets', 'env', 'textures', 'detail')
N = 1024


# ----------------------------------------------------------------------------- utilidades periódicas
def spectral(rng, beta, fmin=0.0, fmax=None, aniso=(1.0, 1.0), n=N):
    """Ruido de espectro 1/f^beta, periódico (síntesis FFT), media 0 y desviación 1.
    fmin / fmax en ciclos por tesela; aniso estira las frecuencias (fibras)."""
    w = rng.standard_normal((n, n))
    F = np.fft.rfft2(w)
    ky = np.fft.fftfreq(n)[:, None] * n
    kx = np.fft.rfftfreq(n)[None, :] * n
    k = np.sqrt((kx * aniso[0]) ** 2 + (ky * aniso[1]) ** 2)
    k[0, 0] = 1.0
    amp = k ** (-beta / 2.0)
    if fmin:
        amp *= 1.0 - np.exp(-(k / fmin) ** 2)
    if fmax:
        amp *= np.exp(-(k / fmax) ** 2)
    amp[0, 0] = 0.0
    f = np.fft.irfft2(F * amp, s=(n, n))
    return (f - f.mean()) / (f.std() + 1e-12)


def blur(a, sigma):
    """Desenfoque gaussiano periódico (FFT)."""
    n = a.shape[0]
    ky = np.fft.fftfreq(n)[:, None]
    kx = np.fft.rfftfreq(n)[None, :]
    g = np.exp(-2 * (np.pi * sigma) ** 2 * (kx ** 2 + ky ** 2))
    return np.fft.irfft2(np.fft.rfft2(a) * g, s=a.shape)


def stamps(rng, count, rmin, rmax, profile='cap', n=N, height=(0.6, 1.0), squash=(1.0, 1.0)):
    """Suma (con envoltura) de `count` sellos radiales de radio rmin..rmax px.
    profile: 'cap' (casquete redondeado, piedrecitas/granos), 'pit' (cráter), 'cone'."""
    out = np.zeros((n, n))
    idx = np.zeros((n, n))
    for i in range(count):
        r = rng.uniform(rmin, rmax)
        R = int(np.ceil(r * max(squash))) + 1
        cy, cx = rng.integers(0, n, 2)
        yy, xx = np.mgrid[-R:R + 1, -R:R + 1].astype(np.float64)
        ang = rng.uniform(0, np.pi)
        ca, sa = np.cos(ang), np.sin(ang)
        u = (xx * ca + yy * sa) / squash[0]
        v = (-xx * sa + yy * ca) / squash[1]
        sx = rng.uniform(0.75, 1.25)
        d = np.sqrt((u * sx) ** 2 + (v / sx) ** 2) / r
        if profile == 'cap':
            k = np.clip(1 - d * d, 0, None) ** 0.5
        elif profile == 'pit':
            k = -np.clip(1 - d * d, 0, None) ** 0.8
        else:
            k = np.clip(1 - d, 0, None)
        k *= rng.uniform(*height)
        ys = (np.arange(cy - R, cy + R + 1)) % n
        xs = (np.arange(cx - R, cx + R + 1)) % n
        blk = out[np.ix_(ys, xs)]
        if profile == 'cap':
            # las piedras no se suman: la de encima tapa (max), así quedan juntas definidas
            np.maximum(blk, k, out=blk)
            ib = idx[np.ix_(ys, xs)]
            ib[k > 0.02] = i + 1
            idx[np.ix_(ys, xs)] = ib
        else:
            blk += k
        out[np.ix_(ys, xs)] = blk
    return out, idx


def normal_from_height(h, strength):
    """Normal tangente OpenGL (x a la derecha, +Y hacia arriba en la imagen) desde altura (en px)."""
    dx = (np.roll(h, -1, 1) - np.roll(h, 1, 1)) * 0.5
    dr = (np.roll(h, -1, 0) - np.roll(h, 1, 0)) * 0.5      # derivada hacia abajo (filas)
    nx = -dx * strength
    ny = dr * strength                                     # +Y arriba: dH/dY = -dH/dfila
    nz = np.ones_like(h)
    l = np.sqrt(nx * nx + ny * ny + nz * nz)
    return nx / l, ny / l, nz / l


def norm01(a, lo=0.5, hi=99.5):
    p0, p1 = np.percentile(a, [lo, hi])
    return np.clip((a - p0) / (p1 - p0 + 1e-12), 0, 1)


def pack(h, strength, rough, albedo, name):
    """h: altura (unidades arbitrarias, se escala por `strength`); albedo: modulación con signo
    (cresta +, cavidad -). `rough` solo se usa para el informe: la rugosidad sale de B en el sombreador."""
    nx, ny, nz = normal_from_height(h, strength)
    # media exacta neutra (mips lejanos = sin efecto)
    nx -= nx.mean()
    ny -= ny.mean()
    albedo = albedo - albedo.mean()
    R = np.clip(nx * 0.5 + 0.5, 0, 1)
    G = np.clip(ny * 0.5 + 0.5, 0, 1)
    B = np.clip(albedo * 0.5 + 0.5, 0, 1)
    img8 = (np.stack([R, G, B], -1) * 255 + 0.5).astype(np.uint8)
    os.makedirs(OUT, exist_ok=True)
    path = os.path.join(OUT, f'{name}.jpg')
    Image.fromarray(img8, 'RGB').save(path, 'JPEG', quality=94, subsampling=0, optimize=True)
    old = os.path.join(OUT, f'{name}.webp')
    if os.path.exists(old):
        os.remove(old)
    ang = np.degrees(np.arccos(np.clip(nz, -1, 1)))
    print(f'  {name:9s} {os.path.getsize(path) / 1e6:5.2f} MB  pendiente media {ang.mean():4.1f}°  p95 {np.percentile(ang, 95):4.1f}°'
          f'  cresta/cavidad ±{np.abs(albedo).mean():.3f}')
    return path


# ----------------------------------------------------------------------------- familias
def plaster(rng):
    # enlucido a la llana: mesetas aplanadas (la llana aplasta las crestas) + arena fina + poros
    blobs = spectral(rng, 2.4, fmin=3, fmax=70)
    plate = np.tanh(blobs * 1.6) * 0.5                     # crestas aplanadas
    sand = blur(rng.standard_normal((N, N)), 0.7)
    sand = sand / sand.std()
    swirl = spectral(rng, 1.6, fmin=8, fmax=160, aniso=(1.0, 2.6))   # pasadas de llana
    pores, _ = stamps(rng, 2600, 0.8, 2.4, 'pit', height=(0.5, 1.0))
    h = plate * 3.0 + swirl * 0.55 + sand * 0.22 + pores * 1.4
    top = norm01(blur(blobs, 1.0))
    rough = -(top - 0.5) * 0.45 + sand * 0.05 - pores * 0.25       # crestas bruñidas, poros ásperos
    alb = (top - 0.5) * 0.16 + sand * 0.035 + pores * 0.42
    return h, 0.42, rough, alb


def stone(rng):
    # piedra granular (arenisca/granito): granos minerales, picado de cantero, poros
    grains, gid = stamps(rng, 9000, 1.5, 5.5, 'cap', height=(0.3, 1.0))
    base = spectral(rng, 2.0, fmin=2, fmax=90)
    pick, _ = stamps(rng, 900, 2.0, 7.0, 'pit', height=(0.4, 1.0))
    fine = blur(rng.standard_normal((N, N)), 0.6)
    fine /= fine.std()
    h = base * 2.2 + grains * 1.1 + pick * 2.0 + fine * 0.18
    mineral = np.where(gid > 0, (np.sin(gid * 12.9898) * 43758.5453) % 1.0, 0.5)   # color por grano
    rough = -grains * 0.18 + pick * -0.3 + fine * 0.04
    alb = (mineral - 0.5) * 0.30 * (grains > 0.05) + pick * 0.35 + fine * 0.03 + base * 0.02
    return h, 0.5, rough, alb


def concrete(rng):
    # hormigón / baldosa de cemento: coqueras (burbujas de aire), arena, árido fino asomando
    base = spectral(rng, 2.2, fmin=2, fmax=60)
    sand = blur(rng.standard_normal((N, N)), 0.8)
    sand /= sand.std()
    bubbles, _ = stamps(rng, 1400, 1.0, 5.0, 'pit', height=(0.6, 1.0))
    agg, gid = stamps(rng, 1800, 2.0, 6.0, 'cap', height=(0.15, 0.45))
    h = base * 1.6 + sand * 0.3 + bubbles * 2.4 + agg * 0.8
    tone = np.where(gid > 0, (np.sin(gid * 78.233) * 43758.5453) % 1.0, 0.5)
    rough = sand * 0.05 - bubbles * 0.35 - agg * 0.1
    alb = bubbles * 0.5 + (tone - 0.5) * 0.12 * (agg > 0.05) + sand * 0.03 + base * 0.03
    return h, 0.45, rough, alb


def asphalt(rng):
    # árido de 4-14 mm en betún: piedras redondeadas que asoman (pulidas por el tráfico) y betún entre ellas
    stones, gid = stamps(rng, 5200, 4.0, 13.0, 'cap', height=(0.5, 1.0), squash=(1.15, 0.9))
    sand = blur(rng.standard_normal((N, N)), 0.9)
    sand /= sand.std()
    binder = spectral(rng, 2.0, fmin=4, fmax=120) * 0.25
    h = stones * 2.6 + binder + sand * 0.22
    tone = np.where(gid > 0, (np.sin(gid * 12.9898 + 4.1) * 43758.5453) % 1.0, 0.5)
    top = np.clip(stones, 0, 1)
    rough = -top * 0.55 + sand * 0.05                       # cantos pulidos más lisos
    alb = (top > 0.05) * (0.12 + (tone - 0.5) * 0.5) * top ** 0.5 + sand * 0.04 - (top <= 0.05) * 0.10
    return h, 0.55, rough, alb


def clay(rng):
    # arcilla cocida: poros finos, desconchones pequeños, arena de la cocción
    base = spectral(rng, 2.3, fmin=2, fmax=60)
    pores, _ = stamps(rng, 4200, 0.7, 2.2, 'pit', height=(0.5, 1.0))
    chips, _ = stamps(rng, 260, 3.0, 9.0, 'pit', height=(0.3, 0.8))
    sand = blur(rng.standard_normal((N, N)), 0.7)
    sand /= sand.std()
    h = base * 1.6 + pores * 1.3 + chips * 2.2 + sand * 0.2
    rough = sand * 0.04 - pores * 0.2 + chips * 0.15
    alb = pores * 0.45 + chips * 0.25 + sand * 0.04 + base * 0.04
    return h, 0.42, rough, alb


def wood(rng):
    # fibra de madera (vertical en la imagen) + poros alargados + arañazos cortos
    fiber = spectral(rng, 1.4, fmin=6, fmax=420, aniso=(1.0, 0.035))
    rings = spectral(rng, 2.0, fmin=2, fmax=40, aniso=(1.0, 0.08))
    pores, _ = stamps(rng, 1600, 0.8, 1.6, 'pit', height=(0.5, 1.0), squash=(1.0, 6.0))
    h = fiber * 0.9 + rings * 1.4 + pores * 1.0
    scr = np.zeros((N, N))
    for _ in range(70):     # arañazos finos
        x0, y0 = rng.uniform(0, N, 2)
        a = rng.uniform(0, np.pi)
        L = rng.uniform(30, 160)
        t = np.linspace(0, L, int(L * 2))
        xs = (x0 + np.cos(a) * t).astype(int) % N
        ys = (y0 + np.sin(a) * t).astype(int) % N
        scr[ys, xs] -= rng.uniform(0.4, 1.0)
    scr = blur(scr, 0.6)
    h += scr * 2.0
    rough = fiber * 0.05 - pores * 0.2 - scr * 0.6
    alb = rings * 0.05 + fiber * 0.04 + pores * 0.35 + scr * -0.4
    return h, 0.24, rough, alb


FAMILIES = {'plaster': plaster, 'stone': stone, 'concrete': concrete, 'asphalt': asphalt, 'clay': clay, 'wood': wood}


def equalize(a):
    """Rango → distribución uniforme en [0, 1]: un umbral t del sombreador cubre exactamente la fracción 1 - t."""
    r = np.empty(a.size)
    r[np.argsort(a, axis=None, kind='stable')] = np.arange(a.size)
    return (r / (a.size - 1)).reshape(a.shape)


def grunge(rng):
    """Ruido de ROTURA del mapa de desgaste (detail/grunge.jpg, se repite cada ~2 m: ≈ 2 mm/px).
    R manchas isótropas (suciedad, humedad, charcos), G estrías verticales (chorretones), B moteado fino (polvo).
    Cada canal está ecualizado: el sombreador compara la máscara de baja resolución con este ruido y el borde sale
    nítido e irregular a cualquier distancia (mezcla por umbral, como una mezcla por altura)."""
    big = spectral(rng, 2.6, fmin=1.5)
    mid = spectral(rng, 1.8, fmin=6.0)
    fine = spectral(rng, 1.2, fmin=40.0)
    st, _ = stamps(rng, 260, 6, 60, profile='cone', height=(0.3, 1.0), squash=(1.0, 1.6))
    st = (st - st.mean()) / (st.std() + 1e-9)
    R = equalize(big * 1.0 + mid * 0.55 + fine * 0.18 + st * 0.35)
    # estrías: varía sobre todo a lo largo de X (columnas finas), poco en Y; la intensidad a lo largo de la columna
    # cambia despacio (cada chorretón termina a una altura distinta)
    cols = spectral(rng, 1.8, fmin=10.0, fmax=150.0, aniso=(1.0, 30.0))
    cols2 = spectral(rng, 2.2, fmin=3.0, fmax=60.0, aniso=(1.0, 12.0))
    along = spectral(rng, 3.0, fmin=0.8, aniso=(3.0, 1.0))
    G = equalize(cols * 0.85 + cols2 * 0.6 + along * 0.3 + fine * 0.06)
    sp, _ = stamps(rng, 2600, 1.0, 4.5, profile='cap', height=(0.4, 1.0))
    sp = (sp - sp.mean()) / (sp.std() + 1e-9)
    Bc = equalize(fine * 0.6 + sp * 0.8 + mid * 0.3)
    img8 = (np.stack([R, G, Bc], -1) * 255 + 0.5).astype(np.uint8)
    os.makedirs(OUT, exist_ok=True)
    path = os.path.join(OUT, 'grunge.jpg')
    # sin optimize: con tanta entropía libjpeg se queda sin búfer («Suspension not allowed here»)
    Image.fromarray(img8, 'RGB').save(path, 'JPEG', quality=94, subsampling=0)
    print(f'  grunge    {os.path.getsize(path) / 1e6:5.2f} MB  (R manchas, G estrías, B moteado; ecualizados)')
    return path


def main():
    names = sys.argv[1:] or list(FAMILIES) + ['grunge']
    for i, name in enumerate(FAMILIES):
        if name not in names:
            continue
        rng = np.random.default_rng(9100 + i * 17)
        h, strength, rough, alb = FAMILIES[name](rng)
        pack(h, strength, rough, alb, name)
    if 'grunge' in names:
        grunge(np.random.default_rng(9333))
    print('hecho')


if __name__ == '__main__':
    main()
