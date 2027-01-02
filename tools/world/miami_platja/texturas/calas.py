#!/usr/bin/env python3
"""Arena y roca de la cala (mp_arena, mp_conglomerado, mp_costra, mp_roca_orilla): originales, hechas por cálculo, sin descargas ni fotos dentro.

    OMP_NUM_THREADS=3 nice -n 10 python3 -P tools/world/miami_platja/texturas/calas.py [mp_arena …] [--rapido]   fuente, compresión y ficha
      --ficha      solo la ficha
      MP_TEX_FUENTE=<carpeta de los PNG>   MP_TEX_SALIDA=<borrador>/assets/env/textures

Escribe en la salida los archivos de cada material, `detail/mp_arena.jpg` (grano de arena a 1.700 px/m) y `materials.mas.R.json`.
Las fichas están aquí (FICHAS) y se reconocen por `fase2`: la superficie de pasos e impactos la lee lvl_costa/level.py de ellas.
"""
import io
import json
import os
import sys

import numpy as np
from PIL import Image, ImageFile

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import lienzo  # noqa: E402
from lienzo import F, TAU, Lienzo, guarda, lin, mezcla, paso, smax, srgb  # noqa: E402
from muros import chorretones  # noqa: E402
from suelos import paleta  # noqa: E402

C = lambda *v: np.array(v, F)  # noqa: E731
SAL = os.environ.get('MP_TEX_SALIDA', os.path.join(lienzo.TALLER, '..', 'calas', 'borrador', 'assets', 'env', 'textures'))
ImageFile.MAXBLOCK = 1 << 26   # un JPEG progresivo grande no cabe en el búfer de serie
RGB = dict(subsampling=0, optimize=True, progressive=True, keep_rgb=True)

# luminancia, contraste y viraje finales (lienzo.revela), ajustados en el banco de materiales con el sol del juego
lienzo.TONOS.update({
    'mp_arena': (0.390, 1.0, (0.985, 1.0, 1.08)),
    'mp_conglomerado': (0.225, 1.06, (0.985, 1.0, 1.04)),
    'mp_costra': (0.400, 1.05, (1.0, 1.0, 1.0)),
    'mp_roca_orilla': (0.050, 1.0, (0.90, 1.0, 1.10)),
})

FICHAS = {
    # arena seca y pisada. COLOR_0.a = 1 seca … 0 mojada (`moja`, en materials.js): más oscura, lisa y brillante, y las pisadas se borran
    'mp_arena': dict(antitile=True, tile=3.0, surface='dirt', ground=True, tint=True, rough=1.0, normal=0.55, like='dirt', pom=0.022, pomSombra=[0.2, 3.5],
                     moja=dict(color=(0.57, 0.505, 0.44), rough=0.26, liso=0.82), detail='mp_arena', detailTile=0.30, detailStrength=0.5),
    # cantos rodados en masa ocre. Sin juntas ni dirección: vale en paredes, en techos de visera y proyectada en cajas. U en horizontal
    'mp_conglomerado': dict(antitile=True, tile=3.0, surface='stone', tint=True, rough=1.0, normal=1.0, like='stone', contrast=1.0, pom=0.040, pomVc=True,
                            marea=dict(alto=0.85, ruido=0.85, color=(0.21, 0.28, 0.41), verdin=(0.052, 0.074, 0.022), rough=0.30),      # por debajo de `alto` sobre el mar: manchada, con verdín y mojada (materials.js)
                            arena='mp_arena', wear=dict(dirt=0.45, streak=0.5, damp=0.6, salt=0.15), detail='mp_arena', detailTile=0.34, detailStrength=0.55),
    'mp_costra': dict(antitile=True, tile=2.0, surface='stone', tint=True, rough=1.0, normal=1.0, like='stone', contrast=1.0, pom=0.014, pomVc=True,
                      marea=dict(alto=0.85, ruido=0.85, color=(0.17, 0.17, 0.18), verdin=(0.052, 0.074, 0.022), rough=0.30),
                      arena='mp_arena', wear=dict(dirt=0.45, streak=0.6, damp=0.5, salt=0.1), detail='mp_stone', detailTile=0.33, detailStrength=0.7),
    'mp_roca_orilla': dict(antitile=True, tile=2.0, surface='stone', tint=True, rough=1.0, normal=1.0, like='stone', contrast=1.0, pom=0.022, pomVc=True,
                           arena='mp_arena', wear=dict(dirt=0.1, streak=0.0, damp=0.0, salt=0.0), detail='mp_stone', detailTile=0.33, detailStrength=0.6),
}
# (píxeles, color, normal, ORM, lado del ORM)
CALIDAD = {'mp_arena': (1536, 76, 65, 68, 768), 'mp_conglomerado': (1536, 75, 43, 52, 768), 'mp_costra': (1024, 80, 66, 68, 512), 'mp_roca_orilla': (1024, 82, 66, 72, 512)}


# ------------------------------------------------------------------------------------------------ arena
def reposo(h, px, tope=0.62, vueltas=90):
    """Deja caer la arena: ninguna ladera queda más empinada que `tope` (tangente del ángulo de reposo, unos 32°)."""
    lim = tope * px
    for _ in range(vueltas):
        d = np.zeros_like(h)
        for ej in (0, 1):
            g = np.roll(h, -1, ej) - h
            e = np.sign(g) * np.maximum(np.abs(g) - lim, 0) * 0.23
            d += e - np.roll(e, 1, ej)
        h = h + d
    return h


def pisadas(L, n, cuantas):
    """Arena revuelta de una playa a media mañana, a n × n: cada pie hunde, empuja un reborde y borra un poco lo que había debajo."""
    az, px = L.az, L.lado / n
    M = Lienzo(L.lado, n, int(az.integers(1 << 30)))
    h = 0.0050 * M.ruido(0.10, 0.45, 1.8) + 0.0035 * M.ruido(0.30, 1.0, 2.0)
    huella = np.zeros_like(h)
    x0, y0, g, pie, quedan = 0, 0, 0, 1, 0
    for p_ in range(cuantas):
        if p_ == int(cuantas * 0.72):                                      # lo viejo: la noche y el viento lo han ido borrando
            h = M.difumina(reposo(h, px, 0.50), 0.022) * 1.15 + 0.0016 * M.ruido(0.03, 0.16, 1.5)
            huella *= 0.3
        if quedan <= 0:                                                    # otro paseante: rumbo nuevo y sus 4-9 pasos
            x0, y0, g, quedan = az.uniform(0, L.lado), az.uniform(0, L.lado), az.uniform(0, TAU), az.integers(3, 9)
            zan, fuerza, desc = az.uniform(0.60, 0.78), az.uniform(0.6, 1.25), az.random() < 0.6
        quedan -= 1
        pie = -pie
        g += az.normal(0, 0.10)
        x0, y0 = x0 + np.cos(g) * zan, y0 + np.sin(g) * zan
        cx, cy = x0 - np.sin(g) * 0.085 * pie, y0 + np.cos(g) * 0.085 * pie
        r = g + pie * az.uniform(0.02, 0.22)
        ix, X, Y = M.ventana(cx % L.lado, cy % L.lado, 0.30)
        u, v = X * np.cos(r) + Y * np.sin(r), -X * np.sin(r) + Y * np.cos(r)
        l, a = az.uniform(0.118, 0.142), az.uniform(0.046, 0.058)
        v = v - 0.012 * pie * np.cos(u / l * 1.6)                          # el arco del pie
        d = np.sqrt((u / (l + 0.02)) ** 2 + (v / (a + 0.012 * np.tanh(u / 0.05) + 0.014)) ** 2)
        tal, pun = np.exp(-((u + l * 0.62) / 0.045) ** 2 - (v / 0.040) ** 2), np.exp(-((u - l * 0.48) / 0.055) ** 2 - (v / 0.048) ** 2)
        hondo = fuerza * (0.011 * paso(1.05, 0.55, d) + 0.013 * tal + 0.016 * pun)
        reb = fuerza * 0.0055 * np.exp(-((d - 1.28) / 0.26) ** 2) * (1 + 0.6 * np.cos(np.arctan2(v, u) - np.pi))
        w = paso(1.35, 0.7, d) * 0.62
        h[ix] = h[ix] * (1 - w) + w * float(h.mean()) - hondo + reb
        huella[ix] = np.maximum(huella[ix] * (1 - w), paso(1.0, 0.5, d))
        if desc:                                                           # descalzo: los dedos
            for k in range(5):
                du, dv = l * (1.02 - 0.035 * k * k * 0.35), pie * (-0.038 + 0.019 * k)
                h[ix] -= 0.006 * fuerza * np.exp(-((u - du) ** 2 + (v - dv) ** 2) / (0.0085 * (1.25 - 0.1 * k)) ** 2)
    for _ in range(70):                                                    # talonazos, manos, castillos deshechos: montones y hoyos sin forma
        ix, X, Y = M.ventana(*az.uniform(0, L.lado, 2), 0.32)
        s, r = az.uniform(0.035, 0.11), az.uniform(0.6, 1.5)
        h[ix] += az.choice([-1, 1]) * az.uniform(0.10, 0.20) * s * np.exp(-((X * r) ** 2 + (Y / r) ** 2) / s ** 2)
    return M.difumina(reposo(h, px, 0.56), 0.0045), huella


def sube(a, n):
    """campo periódico a n × n, cúbico"""
    k = n // a.shape[0]
    if k == 1:
        return a.astype(F)
    m = a.shape[0]
    t = (np.arange(n) + 0.5) / k - 0.5
    i, f = np.floor(t).astype(int), (t - np.floor(t)).astype(F)
    w = [((-0.5 * f + 1) * f - 0.5) * f, (1.5 * f - 2.5) * f * f + 1, ((-1.5 * f + 2) * f + 0.5) * f, (0.5 * f - 0.5) * f * f]
    b = sum(a[(i + j - 1) % m, :] * w[j][:, None] for j in range(4))
    return sum(b[:, (i + j - 1) % m] * w[j][None, :] for j in range(4)).astype(F)


def conchas(L, cuantas):
    """Medias conchas de 5 a 26 mm con sus costillas, casi siempre rotas o medio tapadas. Z (−1 donde no hay) y tono."""
    az, Z, T = L.az, L.cero(-1), L.cero()
    for _ in range(cuantas):
        r = np.clip(az.lognormal(np.log(0.0052), 0.42), 0.0026, 0.0125)
        ix, X, Y = L.ventana(*az.uniform(0, L.lado, 2), r * 1.3)
        g = az.uniform(0, TAU)
        u, v = X * np.cos(g) + Y * np.sin(g), -X * np.sin(g) + Y * np.cos(g)
        a = np.arctan2(v, u + r * 0.8)
        d = np.hypot((u + r * 0.05) / r, v / (r * 1.12))
        rot = (u * np.cos(g * 3) + v * np.sin(g * 3)) < r * az.uniform(-0.1, 1.0)
        z = np.sqrt(np.maximum(1 - d * d, 0)) * r * az.uniform(0.35, 0.6) + 0.00022 * np.cos(a * 26) * (r / 0.006)
        m = (d < 1) & rot & (z > Z[ix])
        Z[ix] = np.where(m, z, Z[ix])
        T[ix] = np.where(m, az.uniform(0, 1) * 0.8 + 0.2 * (0.5 + 0.5 * np.cos(d * 22)), T[ix])
    return Z, T


def arena(k):
    L = Lienzo(3.0, 1536 * k, 7312)
    az = L.az
    h0, hue = pisadas(L, 768, 260)
    h = sube(h0, L.n)
    hue = np.clip(sube(hue, L.n), 0, 1)
    med, fina, micro = L.ruido(0.012, 0.06, 1.3), L.ruido(0.0036, 0.014, 0.6), L.ruido(0.0020, 0.0045, 0.1)
    gx, gy = L.grad(L.difumina(h, 0.004))
    pend = np.hypot(gx, gy)
    # terrones donde la arena de debajo, algo húmeda, se ha roto al pisar; y el grano grueso, que rueda al fondo
    bajo = L.rango(L.difumina(h, 0.006) - L.difumina(h, 0.08))
    terr = np.maximum(L.ruido(0.007, 0.028, 1.1), 0) * paso(0.16, 0.42, pend)
    h = h + 0.00085 * med + 0.00042 * fina + 0.0017 * terr
    base = L.difumina(h, 0.003)
    onda = L.rango(L.ruido(0.12, 0.9, 1.6) + 0.25 * med)
    col = mezcla(C(0.580, 0.440, 0.258), C(0.720, 0.575, 0.372), onda)
    col = mezcla(col, C(0.455, 0.340, 0.200), paso(0.34, 0.03, bajo) * 0.30)                        # en los hoyos asoma la de debajo, más oscura
    col = mezcla(col, C(0.760, 0.645, 0.465), paso(0.74, 1.0, bajo) * 0.16)
    col = col * (1 + 0.030 * med + 0.060 * fina + 0.105 * micro)[..., None]
    rug = L.cero(0.93)
    # granillo de 2 a 12 mm: cuarzo, caliza gris, rosados y trocitos de concha
    gama = [(0.62, 0.55, 0.44), (0.42, 0.37, 0.31), (0.72, 0.68, 0.60), (0.52, 0.33, 0.235), (0.25, 0.225, 0.20), (0.80, 0.74, 0.66), (0.44, 0.26, 0.17)]
    corro = L.rango(L.ruido(0.15, 1.1, 1.8) + 0.3 * med)
    for sep, am, sg, frac, hun in ((0.0058, 0.00150, 0.30, 0.60, (0.35, 0.9)), (0.030, 0.0042, 0.42, 0.42, (0.35, 0.95))):
        x, y = L.reparto(sep, 0.49)
        i, j = (x / L.px).astype(int) % L.n, (y / L.px).astype(int) % L.n
        ok = az.random(len(x)) < frac * (0.10 + 1.2 * corro[j, i] ** 2.2 + 0.5 * paso(0.3, 0.05, bajo[j, i]))
        x, y, i, j = x[ok], y[ok], i[ok], j[ok]
        a = np.clip(az.lognormal(np.log(am), sg, len(x)), am * 0.5, am * 2.6)
        al = a * az.uniform(0.6, 0.95, len(x))
        Z, ID, _ = L.granos(x, y, a, a * az.uniform(0.6, 0.95, len(x)), az.uniform(0, TAU, len(x)), al, base[j, i] + 1 - al * az.uniform(*hun, len(x)), 0, 2.1)
        cp = paleta(az, len(x), gama, [30, 20, 16, 12, 7, 8, 7], 0.12)
        g = (Z - 1 > h) & (ID >= 0)
        col = np.where(g[..., None], mezcla(cp[np.maximum(ID, 0)] * (1 + 0.05 * fina)[..., None], C(0.60, 0.48, 0.32), 0.18 + 0.35 * paso(0.0009, 0.0, Z - 1 - h)), col)
        rug = np.where(g, 0.72, rug)
        h = np.where(g, Z - 1, h)
    Z, T = conchas(L, 300)
    base = L.difumina(h, 0.004)
    g = (Z > 0) & (Z - 0.0012 > h - base)
    col = np.where(g[..., None], mezcla(C(0.80, 0.72, 0.62), C(0.62, 0.385, 0.285), paso(0.45, 1.0, T)), col)
    rug = np.where(g, 0.50, rug)
    h = np.where(g, base + Z - 0.0012, h)
    # hebras secas de posidonia, sueltas
    for _ in range(95):
        l, r, x, y = az.uniform(0.012, 0.055), az.uniform(0, TAU), *az.uniform(0, L.lado, 2)
        ix, X, Y = L.ventana(x, y, l / 2 + 0.006)
        u, v = X * np.cos(r) + Y * np.sin(r), -X * np.sin(r) + Y * np.cos(r)
        d = np.maximum(np.abs(v - az.normal(0, 3.0) * (u * u - l * l / 12)) - az.uniform(0.0014, 0.0026), np.abs(u) - l / 2)
        m = paso(0.0007, -0.0003, d)
        t = az.uniform(0, 1)
        col[ix] = mezcla(col[ix], (1 - t) * C(0.150, 0.082, 0.040) + t * C(0.330, 0.215, 0.120), m * 0.92)
        h[ix] += 0.0011 * m
        rug[ix] = rug[ix] * (1 - m) + 0.7 * m
    guarda('mp_arena', L, 1536, h.astype(F), col, rug, disp=L.difumina(h, 0.0025), suave=0.6, liso=0.0030, cielo=0.10)


def detalle_arena():
    """Grano de arena de 0,35 a 1,1 mm, uno a uno, en una tesela de 30 cm a 512 px. Mismo formato que make_detail.py: RG micronormal, B cresta/cavidad."""
    L = Lienzo(0.30, 1024, 7390)
    az = L.az
    x, y = L.reparto(0.00074, 0.5)
    a = np.clip(az.lognormal(np.log(0.00047), 0.34, len(x)), 0.00028, 0.0013)
    al = a * az.uniform(0.6, 1.0, len(x))
    Z, ID, Q = L.granos(x, y, a, a * az.uniform(0.62, 0.95, len(x)), az.uniform(0, TAU, len(x)), al, 1 + az.uniform(-0.00035, 0.0003, len(x)), 6, 2.4, 0.22)
    onda = L.ruido(0.004, 0.03, 1.5)
    Z = np.where(ID >= 0, Z - 1, -0.0006) + 0.00022 * onda
    Z = L.difumina(Z.astype(F), 0.00016)
    gx, gy = L.grad(Z)
    k = 0.62
    nx, ny = -gx * k, gy * k
    w = 1 / np.sqrt(1 + nx * nx + ny * ny)
    tono = az.normal(0, 1, len(x)).astype(F)
    clar = (az.random(len(x)) < 0.06).astype(F) * 2.2 - (az.random(len(x)) < 0.07).astype(F) * 2.6
    b = np.where(ID >= 0, 0.13 * tono[np.maximum(ID, 0)] + 0.15 * clar[np.maximum(ID, 0)], 0) + 0.16 * L.rango(Z) * 2 - 0.16
    b = b - b.mean()
    im = np.stack([(nx * w) - (nx * w).mean(), (ny * w) - (ny * w).mean(), b], -1) * 0.5 + 0.5
    im = Image.fromarray((np.clip(im, 0, 1) * 255 + 0.5).astype(np.uint8))
    escribe('detail/mp_arena.jpg', jpg(im.resize((512, 512), Image.LANCZOS), 84))


# ------------------------------------------------------------------------------------------------ conglomerado
CANTOS = [(0.330, 0.300, 0.262), (0.255, 0.238, 0.215), (0.430, 0.392, 0.338), (0.395, 0.268, 0.205), (0.330, 0.195, 0.142), (0.500, 0.465, 0.410), (0.160, 0.145, 0.134), (0.290, 0.155, 0.098), (0.440, 0.335, 0.220)]
PESOS = [22, 16, 16, 14, 9, 6, 6, 6, 5]


def conglomerado(k):
    """Cantos rodados de 1,5 a 16 cm trabados en arena ocre. Se modela como se gasta: la masa se deshace antes que el canto, así que los cantos
    asoman y cada uno deja un anillo comido alrededor; de algunos solo queda el molde."""
    L = Lienzo(3.0, 1536 * k, 8127)
    az = L.az
    onda, bulto = L.ruido(0.30, 1.1, 2.0, 0.0, 2.2), L.ruido(0.05, 0.28, 1.8, 0.0, 1.5)
    med, fina, micro = L.ruido(0.010, 0.05, 1.3), L.ruido(0.0030, 0.012, 0.6), L.ruido(0.0020, 0.0045, 0.1)
    alve = paso(0.5, 2.0, L.ruido(0.016, 0.07, 1.1, 0.0, 1.4))                                   # huecos que el agua y la sal van comiendo
    surco = L.ruido(0.012, 0.09, 1.3, np.pi / 2, 5.0)                                            # lavado vertical
    m = 0.0060 * onda + 0.0050 * bulto + 0.0017 * med + 0.00050 * fina - 0.0085 * alve - 0.0014 * np.maximum(surco, 0)
    # cantos, de mayor a menor, tumbados
    lechos = L.rango(L.ruido(0.25, 1.0, 1.6, 0.0, 3.0))
    ta = np.sort(np.concatenate([az.uniform(0.055, 0.086, 26), az.uniform(0.034, 0.055, 105), az.uniform(0.020, 0.034, 330), az.uniform(0.012, 0.020, 560)]))[::-1]
    P = L.empaqueta([(a, a * az.uniform(0.52, 0.90)) for a in ta], 0.007, 0.38, intentos=90)
    i, j = (P[:, 0] / L.px).astype(int) % L.n, (P[:, 1] / L.px).astype(int) % L.n
    P = P[(az.random(len(P)) < 0.52 + 0.60 * lechos[j, i]) | (P[:, 2] > 0.050)]
    K = len(P)
    f1, _, q, U, V = L.reparte(P, 2.25, 1.9, 0.0045 * L.ruido(0.05, 0.2, 2.0), 0.0045 * L.ruido(0.05, 0.2, 2.0))
    A, B = P[:, 2][q], P[:, 3][q]
    den = np.clip(-f1 / B, 0, 1)
    vuelo = az.beta(1.7, 1.5, K).astype(F)                                                        # 0 casi enterrado, 1 a punto de caerse
    molde = (az.random(K) < 0.13) & (P[:, 2] < 0.055)
    domo = np.sqrt(np.clip(1 - (1 - den) ** 2.3, 0, 1))
    inc = az.normal(0, 0.16, (K, 2)).astype(F)
    faceta = L.cero()                                                                            # dos o tres caras gastadas por canto
    for _ in range(3):
        g, o, mm = az.uniform(0, TAU, K), az.uniform(0.0, 0.7, K), az.uniform(0.0, 0.30, K)
        faceta -= np.maximum(U * np.cos(g).astype(F)[q] + V * np.sin(g).astype(F)[q] - (o * P[:, 3]).astype(F)[q], 0) * mm.astype(F)[q]
    hunde = m[(P[:, 1] / L.px).astype(int) % L.n, (P[:, 0] / L.px).astype(int) % L.n]
    grue = B * 0.78
    zc = hunde[q] + grue * (domo - 1 + 0.18 + 0.62 * vuelo[q]) + inc[q, 0] * U + inc[q, 1] * V + np.maximum(faceta, -0.02)
    zc += 0.00045 * L.por_pieza(q, L.ruido(0.004, 0.03, 1.2), K) + 0.0009 * L.por_pieza(q, L.ruido(0.03, 0.12, 1.8), K)
    hoyo = np.minimum(1, paso(0.055, 0.0, f1 / np.maximum(A, 0.02) * 0.055 / 0.9))
    m = m - hoyo * (0.10 + 0.22 * vuelo[q]) * B * (f1 > -0.004)                                   # el anillo comido
    mo = molde[q] & (f1 < 0)
    zc = np.where(mo, hunde[q] - grue * 0.75 * domo + 0.0006 * med, zc)
    es = (f1 < 0) & ((zc > m) | mo)
    e0 = L.difumina(es.astype(F), 0.0012)
    h = np.where(es, zc, m).astype(F)
    base = L.difumina(m, 0.006)
    # color de la masa: ocre anaranjado, con lechos más claros y vetas de hierro
    t1, t2 = L.rango(L.ruido(0.10, 1.2, 1.5, 0.0, 2.5) + 0.3 * med), L.rango(L.ruido(0.05, 0.5, 1.5))
    col = mezcla(C(0.400, 0.176, 0.070), C(0.545, 0.290, 0.128), t1)
    col = mezcla(col, C(0.620, 0.430, 0.255), paso(0.74, 1.0, t2) * 0.50)
    col = mezcla(col, C(0.285, 0.098, 0.040), paso(0.22, 0.0, t2) * 0.45)
    col = col * (1 + 0.060 * med + 0.075 * fina + 0.085 * micro)[..., None]
    col = mezcla(col, C(0.215, 0.098, 0.048), np.clip(alve * 0.55 + 0.35 * hoyo * (f1 > 0), 0, 0.7))
    rug = L.cero(0.94)
    # gravilla suelta dentro de la masa
    gama = [(0.44, 0.36, 0.27), (0.33, 0.29, 0.25), (0.52, 0.46, 0.38), (0.40, 0.25, 0.17), (0.24, 0.21, 0.19)]
    for sep, am, frac in ((0.0090, 0.0023, 0.55), (0.023, 0.0060, 0.62)):
        x, y = L.reparto(sep, 0.49)
        i, j = (x / L.px).astype(int) % L.n, (y / L.px).astype(int) % L.n
        ok = (az.random(len(x)) < frac * (0.35 + 0.75 * lechos[j, i])) & ~es[j, i]
        x, y, i, j = x[ok], y[ok], i[ok], j[ok]
        a = np.clip(az.lognormal(np.log(am), 0.36, len(x)), am * 0.5, am * 2.0)
        Z, ID, _ = L.granos(x, y, a, a * az.uniform(0.55, 0.95, len(x)), az.normal(0, 0.5, len(x)), a * 0.8, base[j, i] + 1 - a * az.uniform(0.05, 0.6, len(x)), 0, 2.1)
        cp = paleta(az, len(x), gama, [26, 24, 16, 20, 10], 0.14)
        g = (Z - 1 > h) & (ID >= 0) & ~es
        col = np.where(g[..., None], mezcla(cp[np.maximum(ID, 0)] * (1 + 0.06 * fina)[..., None], C(0.46, 0.235, 0.105), 0.30 + 0.5 * paso(0.0016, 0.0, Z - 1 - h)), col)
        rug = np.where(g, 0.84, rug)
        h = np.where(g, Z - 1, h)
    # color de los cantos: casi todos grises, bastantes rosados; cada uno con su veta, y barro donde no lo ha lavado la lluvia
    cp = paleta(az, K, CANTOS, PESOS, 0.13, 0.025)
    veta = L.por_pieza(q, L.ruido(0.006, 0.10, 1.5, 0.5, 2.5), K)
    hilo = paso(0.11, 0.02, np.abs(L.por_pieza(q, L.ruido(0.05, 0.22, 1.9), K))) * (az.random(K) < 0.22)[q]
    cc = cp[q] * (1 + 0.085 * veta + 0.055 * fina + 0.045 * micro)[..., None]
    cc = mezcla(cc, C(0.62, 0.58, 0.52), hilo * 0.5)
    barro = np.clip(paso(0.34, 0.02, den) * 0.75 + paso(0.55, 1.0, L.rango(L.ruido(0.02, 0.16, 1.5) + 0.5 * bulto)) * 0.55 * (1 - 0.6 * vuelo[q]), 0, 0.9)
    cc = mezcla(cc, C(0.480, 0.262, 0.125) * (1 + 0.08 * fina)[..., None], barro)
    cm = C(0.335, 0.150, 0.066) * (1 + 0.08 * med + 0.06 * fina)[..., None]
    col = np.where(es[..., None], np.where(mo[..., None], cm, cc), col)
    rug = np.where(es & ~mo, 0.70 + 0.20 * barro + 0.03 * fina, rug)
    junta = np.clip(4 * e0 * (1 - e0), 0, 1) * (f1 > -0.006)
    col = mezcla(col, C(0.130, 0.062, 0.032), junta * 0.42)
    ch = chorretones(L, 46, (0.3, 1.5), (0.008, 0.05))
    col = mezcla(col, C(0.560, 0.390, 0.230), ch * 0.22)                                          # regueros de barro claro
    guarda('mp_conglomerado', L, 1536, h, col, rug, disp=L.difumina(h, 0.0014), suave=0.6, liso=0.0022, cielo=0.12)


# ------------------------------------------------------------------------------------------------ costra
def costra(k):
    """Costra caliza clara que remata cada capa: nodulosa, picada, con grietas, algún canto preso y líquenes."""
    L = Lienzo(2.0, 1024 * k, 8213)
    az = L.az
    onda, bulto = L.ruido(0.20, 0.9, 2.0, 0.0, 1.8), L.ruido(0.030, 0.16, 1.5, 0.0, 1.4)
    med, fina, micro = L.ruido(0.010, 0.05, 1.3), L.ruido(0.0032, 0.014, 0.6), L.ruido(0.0022, 0.0048, 0.1)
    x, y = L.reparto(0.042, 0.46)
    r = L.reparte(np.stack([x, y, np.full(len(x), 0.022), np.full(len(x), 0.018), az.normal(0, 0.4, len(x))], 1), 2.0, 2.6, 0.010 * bulto, 0.010 * L.ruido(0.03, 0.14, 1.5))
    nod = np.sqrt(np.clip((r[1] - r[0]) / 0.030, 0, 1)) * paso(0.25, 0.75, L.rango(L.ruido(0.15, 0.8, 1.7)))      # nódulos
    lam = L.ruido(0.006, 0.08, 1.4, 0.0, 7.0)                                                     # láminas
    pica = paso(1.15, 2.1, L.ruido(0.006, 0.024, 0.9)) * paso(0.15, 0.7, L.rango(L.ruido(0.1, 0.6, 1.6)))
    hueco = paso(1.5, 2.1, L.ruido(0.03, 0.10, 1.2, 0.0, 1.7))
    grietas = []
    for _ in range(13):
        grietas += L.camino(*az.uniform(0, 2, 2), az.choice([0, np.pi / 2]) + az.normal(0, 0.5), az.uniform(0.25, 1.1), 0.55, 0.004, 1.6)
    d = L.distancia(grietas, 0.0022, 0.012)
    gr = paso(0.0008, -0.0008, d)
    h = 0.0046 * onda + 0.0034 * bulto + 0.0042 * nod + 0.0010 * lam + 0.0007 * med + 0.0004 * fina + 0.0002 * micro - 0.0052 * pica - 0.011 * hueco - 0.0060 * gr
    base = L.difumina(h, 0.005)
    col = mezcla(C(0.565, 0.430, 0.320), C(0.735, 0.640, 0.530), L.rango(L.ruido(0.03, 0.9, 1.5) + 0.5 * nod))
    col = mezcla(col, C(0.560, 0.310, 0.160), paso(0.72, 1.0, L.rango(L.ruido(0.06, 0.7, 1.7, 0.0, 2.2))) * 0.50)
    col = col * (1 + 0.040 * med + 0.050 * fina + 0.050 * micro + 0.045 * lam)[..., None]
    col = mezcla(col, C(0.330, 0.200, 0.118), np.clip(0.65 * pica + 0.72 * hueco + 0.75 * gr, 0, 0.85))
    rug = L.cero(0.90)
    x, y = L.reparto(0.075, 0.48)
    ok = az.random(len(x)) < 0.42
    x, y = x[ok], y[ok]
    i, j = (x / L.px).astype(int) % L.n, (y / L.px).astype(int) % L.n
    a = np.clip(az.lognormal(np.log(0.0115), 0.45, len(x)), 0.005, 0.034)
    Z, ID, Q = L.granos(x, y, a, a * az.uniform(0.55, 0.9, len(x)), az.normal(0, 0.5, len(x)), a * 0.7, base[j, i] + 1 - a * az.uniform(0.15, 0.55, len(x)), 0, 2.2)
    cp = paleta(az, len(x), CANTOS, PESOS, 0.12)
    g = (Z - 1 > h) & (ID >= 0)
    col = np.where(g[..., None], mezcla(cp[np.maximum(ID, 0)] * (1 + 0.07 * fina)[..., None], C(0.62, 0.50, 0.38), 0.25 + 0.6 * paso(0.72, 1.0, Q)), col)
    rug = np.where(g, 0.78, rug)
    h = np.where(g, Z - 1, h)
    zona = paso(0.55, 0.95, L.rango(L.ruido(0.15, 0.9, 1.9)))
    liq = paso(1.1, 1.7, L.ruido(0.010, 0.05, 1.0)) * zona
    col = mezcla(col, C(0.185, 0.178, 0.160), liq * 0.62)                                         # líquen gris
    nar = paso(2.1, 2.5, L.ruido(0.010, 0.04, 1.0)) * (1 - zona)
    col = mezcla(col, C(0.600, 0.300, 0.060), nar * 0.5)
    ch = chorretones(L, 30, (0.2, 0.9), (0.008, 0.05))
    col = mezcla(col, C(0.400, 0.250, 0.150), ch * 0.35)
    guarda('mp_costra', L, 1024, h.astype(F), col, rug, disp=L.difumina(h, 0.0015), suave=0.6, liso=0.0025, cielo=0.07)


# ------------------------------------------------------------------------------------------------ roca de la orilla
def roca_orilla(k):
    """La misma roca donde la bate el mar: parda violácea casi negra, mojada, comida a hoyos de aristas finas; verdín en lo alto de la marea,
    lapas y percebillos. La rugosidad dice dónde hay agua."""
    L = Lienzo(2.0, 1024 * k, 8339)
    az = L.az
    onda, bulto = L.ruido(0.25, 0.9, 2.0), L.ruido(0.05, 0.24, 1.7)
    med, fina, micro = L.ruido(0.010, 0.05, 1.3), L.ruido(0.0032, 0.014, 0.7), L.ruido(0.0022, 0.0048, 0.1)
    pozo = L.cero()
    for sep, rad, hon in ((0.21, 0.100, 0.030), (0.088, 0.043, 0.014), (0.036, 0.017, 0.0048)):  # cubetas que se tocan: entre ellas quedan crestas
        x, y = L.reparto(sep, 0.5)
        a = az.uniform(0.75, 1.35, len(x)) * rad
        r = L.reparte(np.stack([x, y, a, a * az.uniform(0.6, 1, len(x)), az.uniform(0, TAU, len(x))], 1), 2.0, 2.4, 0.16 * rad * med + 0.25 * rad * bulto, 0.25 * rad * L.ruido(0.05, 0.2, 1.7))
        prof = np.clip(-r[0] / rad, 0, 1)
        pozo -= hon * (az.random(len(x)) < 0.72).astype(F)[r[2]] * np.sqrt(prof) * paso(-0.2, 0.9, bulto + 0.6)
    h = 0.0080 * onda + 0.0048 * bulto + pozo + 0.0012 * med + 0.00055 * fina
    base = L.difumina(h, 0.005)
    alto = L.rango(L.difumina(h, 0.010) - L.difumina(h, 0.12))
    col = mezcla(C(0.060, 0.034, 0.029), C(0.105, 0.062, 0.050), L.rango(L.ruido(0.03, 0.7, 1.5) + 0.35 * med))
    col = mezcla(col, C(0.175, 0.098, 0.062), paso(0.70, 1.0, L.rango(L.ruido(0.05, 0.4, 1.6))) * 0.55)
    # cantos presos, pulidos
    x, y = L.reparto(0.062, 0.48)
    ok = az.random(len(x)) < 0.50
    x, y = x[ok], y[ok]
    i, j = (x / L.px).astype(int) % L.n, (y / L.px).astype(int) % L.n
    a = np.clip(az.lognormal(np.log(0.013), 0.45, len(x)), 0.006, 0.040)
    Z, ID, Q = L.granos(x, y, a, a * az.uniform(0.6, 0.95, len(x)), az.uniform(0, TAU, len(x)), a * 0.6, base[j, i] + 1 - a * az.uniform(0.25, 0.62, len(x)), 0, 2.3)
    cp = paleta(az, len(x), [(0.105, 0.088, 0.078), (0.068, 0.058, 0.054), (0.160, 0.130, 0.110), (0.130, 0.072, 0.054), (0.052, 0.046, 0.046)], [26, 26, 14, 18, 16], 0.14)
    g = (Z - 1 > h) & (ID >= 0)
    col = np.where(g[..., None], cp[np.maximum(ID, 0)], col)
    h = np.where(g, Z - 1, h)
    col = col * (1 + 0.07 * med + 0.08 * fina + 0.05 * micro)[..., None]
    # verdín: tapiz en lo alto y hebras
    za = L.rango(L.ruido(0.12, 0.9, 1.7) + 0.35 * bulto)
    ver = paso(0.70, 0.98, za + 0.13 * med + 0.16 * (alto - 0.5)) * paso(0.15, 0.5, alto)
    pelo = L.ruido(0.0035, 0.03, 0.9, 1.1, 4.0)
    col = mezcla(col, mezcla(C(0.034, 0.039, 0.013), C(0.110, 0.112, 0.038), paso(-1.2, 1.4, pelo + 0.5 * med)), ver * 0.82)
    h = h + ver * (0.0012 + 0.0009 * pelo)
    par = paso(0.72, 0.9, L.rango(L.ruido(0.08, 0.5, 1.6))) * (1 - ver)                           # alga parda y costra rosada
    col = mezcla(col, C(0.215, 0.100, 0.085), par * paso(0.3, 1.6, L.ruido(0.008, 0.05, 1.1)) * 0.55)
    agua = paso(0.62, 0.15, alto)
    rug = 0.46 - 0.26 * agua + 0.05 * fina + 0.20 * ver * (alto > 0.5)
    # lapas: conos bajos con costillas, a corros; y costra de percebillo blanco
    corro = L.rango(L.ruido(0.15, 0.7, 1.8))
    for cuantas, r0, sg, blanco in ((105, 0.0088, 0.30, 0), (760, 0.0027, 0.30, 1)):
        for _ in range(cuantas):
            for _ in range(25):
                cx, cy = az.uniform(0, L.lado, 2)
                if az.random() < corro[int(cy / L.px) % L.n, int(cx / L.px) % L.n] ** 3:
                    break
            r = np.clip(az.lognormal(np.log(r0), sg), r0 * 0.5, r0 * 2)
            ix, X, Y = L.ventana(cx, cy, r * 1.3)
            g_ = az.uniform(0, TAU)
            an = np.arctan2(Y, X)
            d = np.hypot(X * np.cos(g_) + Y * np.sin(g_), (-X * np.sin(g_) + Y * np.cos(g_)) * 1.18) / (r * (1 + 0.05 * np.cos(an * 13 + g_)))
            m = paso(1.02, 0.94, d)
            c0 = float(np.median(h[ix]))
            con = c0 + r * 0.62 * np.clip(1 - d, 0, 1) ** 0.85 + 0.00035 * np.cos(an * 26) * m
            if blanco:
                con = np.where(d < 0.38, c0 + r * 0.15, con)                                     # la boca
            h[ix] = np.where(m > 0.5, np.maximum(con, h[ix] * 0.2 + con * 0.8), h[ix])
            t = az.uniform(0.75, 1.15)
            cl = C(0.42, 0.37, 0.30) * t if blanco else mezcla(C(0.23, 0.18, 0.13) * t, C(0.37, 0.32, 0.25) * t, paso(0.45, 0.0, d) + 0.25 * np.cos(an * 26) * 0.5)
            col[ix] = mezcla(col[ix], cl, m * (0.85 if blanco else 0.9))
            rug[ix] = rug[ix] * (1 - m) + 0.62 * m
    guarda('mp_roca_orilla', L, 1024, h.astype(F), col, np.clip(rug, 0.14, 0.95), disp=L.difumina(h, 0.0015), suave=0.6, liso=0.0022, cielo=0.07)


# ------------------------------------------------------------------------------------------------ salida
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
    return len(datos)


def comprime(mat):
    res, qa, qn, qo, ro = CALIDAD[mat]
    f = lambda k: os.path.join(lienzo.FUENTE, f'{mat}_{k}.png')  # noqa: E731
    n = np.asarray(Image.open(f('nor')).convert('RGB')).copy()
    n[..., 2] = 255                                                       # la Z la rehace el motor
    s = io.BytesIO()
    Image.open(f('diff')).save(s, 'WEBP', quality=qa, method=6)
    t = [escribe(f'{mat}/albedo.webp', s.getvalue()), escribe(f'{mat}/normal.jpg', jpg(Image.fromarray(n), qn)),
         escribe(f'{mat}/orm.jpg', jpg(Image.open(f('orm')).resize((ro, ro), Image.BOX), qo))]
    print(f'  {mat}: {sum(t) / 1e6:.2f} MB (color {t[0] / 1e6:.2f}, normal {t[1] / 1e6:.2f}, ORM {t[2] / 1e6:.2f})', flush=True)


def fichas():
    out = {}
    for m, v in FICHAS.items():
        r = lambda k: os.path.join(SAL, m, k)  # noqa: B023,E731
        if not os.path.exists(r('orm.jpg')):
            continue
        a = np.asarray(Image.open(r('albedo.webp')).convert('RGB').resize((256, 256), Image.BOX), np.float64) / 255
        a = np.where(a <= 0.04045, a / 12.92, ((a + 0.055) / 1.055) ** 2.4)
        o = np.asarray(Image.open(r('orm.jpg')).convert('RGB'), F) / 255
        out[m] = dict(v, fase2=True, avg=[round(float(x), 4) for x in a.mean((0, 1))], avgRough=round(float(o[..., 1].mean()), 3), avgMetal=0, ormB='height',
                      maps=['albedo', 'normal', 'orm'], files=dict(albedo='albedo.webp', normal='normal.jpg', orm='orm.jpg'), src='propio', res=CALIDAD[m][0])
    escribe('materials.mas.R.json', json.dumps(out, indent=1, ensure_ascii=False).encode())
    print('materials.mas.R.json:', {k: v['avg'] for k, v in out.items()})


TODO = {'mp_arena': arena, 'mp_conglomerado': conglomerado, 'mp_costra': costra, 'mp_roca_orilla': roca_orilla}

if __name__ == '__main__':
    a = [v for v in sys.argv[1:] if not v.startswith('--')]
    malos = [v for v in a if v not in TODO and v != 'detalle']
    if malos:
        sys.exit(f'{__doc__}\nno conozco: {malos}; hay: {" ".join(TODO)} detalle')
    if '--ficha' not in sys.argv:
        for v in a or [*TODO, 'detalle']:
            if v == 'detalle':
                detalle_arena()
                continue
            TODO[v](1 if '--rapido' in sys.argv else 2)
            comprime(v)
    fichas()
