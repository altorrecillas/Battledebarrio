#!/usr/bin/env python3
"""Muros, piezas y telas de los mapas de costa (mp_*): originales, hechos por cálculo (numpy + Pillow), sin descargas ni fotos dentro.

    OMP_NUM_THREADS=3 nice -n 10 python3 -P tools/world/miami_platja/texturas/muros.py [mp_enfoscado mp_terrazo …] [--rapido]
    python3 -P tools/world/miami_platja/texturas/procesa.py                       comprime y escribe la ficha del borrador

V crece hacia abajo: los chorretones caen en V. Los teñibles (enfoscado, azulejo, metal, lona) van casi blancos y sin color:
tinte de COLOR_0 = color buscado / media de la ficha, los dos en lineal.
"""
import os
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from lienzo import F, TAU, Lienzo, guarda, mezcla, paso, principal, smax  # noqa: E402
from suelos import C, paleta  # noqa: E402


def chorretones(L, cuantos, largo=(0.3, 1.6), ancho=(0.004, 0.030), nace=None):
    """Regueros de agua sucia que bajan (+V) desde un punto, se abren en hilos y se apagan. 0..1"""
    az, m = L.az, L.cero()
    vag = L.ruido(0.06, 0.5, 1.9, np.pi / 2, 5.0)
    hilo = L.ruido(0.0035, 0.018, 0.9, np.pi / 2, 26.0)
    for _ in range(cuantos):
        x, y = az.uniform(0, L.lado, 2)
        if nace is not None:
            y = nace[az.integers(len(nace))] + az.normal(0, 0.004)
        l, w, f = az.uniform(*largo), float(np.exp(az.uniform(np.log(ancho[0]), np.log(ancho[1])))), az.uniform(0.35, 1.0)
        l = min(l, L.lado * 0.85)
        ix, X, Y = L.ventana(x, y + l / 2, w * 3 + 0.02, l / 2 + 0.02)
        t = np.clip(Y / l + 0.5, 0, 1)
        d = np.abs(X + 0.006 * vag[ix]) / (w * (0.75 + 0.55 * t))
        r = f * np.exp(-d ** 2.4) * paso(0.0, 0.03, t) * (1 - t) ** 0.8 * paso(-1.5, 0.9, hilo[ix])
        m[ix] = np.maximum(m[ix], r)
    return m


def enfoscado(k):
    """Enfoscado fratasado y pintado de los años setenta (teñible): grano de arena, pasadas de fratás, fisuras de mapa, desconchones
    pequeños que enseñan el mortero, y la lluvia bajando en regueros grises."""
    L = Lienzo(3.0, 1536 * k, 5101)
    az = L.az
    onda, med = L.ruido(0.35, 1.5, 2.2), L.ruido(0.015, 0.12, 1.7)
    fina, micro = L.ruido(0.0028, 0.011, 0.5), L.ruido(0.0019, 0.005, 0.2)
    # pasadas de fratás: arcos que peinan el grano
    peine = L.cero()
    for _ in range(150):
        R, w, g = az.uniform(0.15, 0.45), az.uniform(0.09, 0.16), az.uniform(0, TAU)
        x, y = az.uniform(0, L.lado, 2)
        ix, X, Y = L.ventana(x, y, 0.30)
        cx, cy = -R * np.cos(g), -R * np.sin(g)
        rad, th = np.hypot(X - cx, Y - cy), np.angle(np.exp(1j * (np.arctan2(Y - cy, X - cx) - g)))
        m = paso(1.0, 0.80, np.abs(rad - R) / (w / 2)) * paso(0.55, 0.30, np.abs(th))
        ray = np.interp(rad, np.linspace(R - w, R + w, 120), az.normal(0, 1, 120)).astype(F)
        peine[ix] = peine[ix] * (1 - m) + m * ray
    arena = paso(0.6, 1.9, L.ruido(0.0028, 0.0070, 0.3))
    hoyo = paso(1.8, 2.6, L.ruido(0.0035, 0.012, 0.6))
    # fisuras: mapa fino a corros y dos largas
    cx, cy = L.reparto(0.16, 0.42)
    r = L.reparte(np.stack([cx, cy, np.full(len(cx), 0.085), np.full(len(cx), 0.085), np.zeros(len(cx))], 1), 2.0, 2.3, 0.010 * med, 0.010 * L.ruido(0.02, 0.15, 1.6))
    zona = paso(0.66, 0.90, L.rango(L.ruido(0.4, 1.5, 2.2)))
    cu = paso(0.0009, 0.0001, (r[1] - r[0]) / 2 + 0.0003 * fina) * zona * paso(-0.9, 0.5, med)
    lar = L.distancia(L.camino(0.5, 0.3, 1.35, 1.9, 0.30, 0.006, 0.35) + L.camino(2.2, 1.6, 0.20, 1.2, 0.35, 0.006, 0.2), 0.0007, 0.03) + 0.0003 * fina
    raja = np.maximum(cu * 0.75, paso(0.0006, -0.0003, lar))
    # desconchones
    dc = L.ruido(0.030, 0.35, 2.2) + 0.10 * fina + 0.12 * med + 1.1 * paso(0.035, 0.0, lar)
    um = float(np.quantile(dc[::4, ::4], 0.9975))
    falta = L.corte(dc, um, 0.0012)
    labio = paso(um - 0.45, um, dc) * (1 - falta)
    h = 0.0024 * onda + 0.00055 * med + 0.00022 * peine + 0.00034 * arena + 0.00018 * fina - 0.0008 * hoyo - 0.0018 * raja
    h = (h * (1 - 0.4 * falta) - falta * (0.0024 + 0.0005 * fina) + labio * 0.00025).astype(F)
    # --- color
    col = C(0.735, 0.733, 0.722) * (1 + 0.018 * med + 0.020 * fina + 0.012 * peine + 0.012 * micro)[..., None]
    capa = L.rango(L.ruido(0.25, 1.6, 2.1) + 0.25 * med)                       # manos de pintura de distinto año
    col = col * (0.925 + 0.110 * capa)[..., None]
    polvo = L.rango(L.ruido(0.05, 0.9, 1.8) + 0.4 * med)
    col = mezcla(col, C(0.440, 0.410, 0.360), 0.30 * paso(0.45, 1.0, polvo) + 0.25 * hoyo)
    rach = paso(0.35, 0.90, L.rango(L.ruido(0.30, 1.5, 2.0, np.pi / 2, 3.0)))        # los regueros van a rachas: donde escurre un alféizar
    ch = (chorretones(L, 85) * 0.80 + chorretones(L, 22, (0.7, 2.3), (0.02, 0.075)) * 0.90) * (0.32 + 0.68 * rach)
    velo = L.rango(L.ruido(0.02, 0.40, 1.6, np.pi / 2, 9.0))                    # lavado general en vertical
    ch = np.clip(ch * (0.55 + 0.6 * paso(-0.8, 1.0, fina + med)) + 0.26 * paso(0.55, 1.0, velo) * (0.3 + 0.7 * rach), 0, 1)
    col = mezcla(col, col * C(0.40, 0.385, 0.355), ch * 0.80)
    mortero = C(0.372, 0.346, 0.300) * (1 + 0.10 * fina + 0.08 * med + 0.08 * micro)[..., None]
    col = mezcla(col, mortero, falta)
    col = mezcla(col, col * 0.80, labio * 0.35)
    col = mezcla(col, C(0.150, 0.138, 0.122), raja * 0.72)
    col = mezcla(col, col * 0.86, paso(0.010, 0.0, lar) * (1 - raja))
    rug = 0.88 + 0.02 * fina - 0.05 * paso(0.5, 1, capa) + 0.05 * falta - 0.06 * ch
    guarda('mp_enfoscado', L, 1536, h, col, rug, disp=h - 0.0024 * onda, suave=0.55, liso=0.0010, cielo=0.02)


def hormigon(k):
    """Hormigón visto de pilar, murete y banco: piel de encofrado con coqueras, aguas de lechada, un remiendo, y óxido de alguna
    armadura que asoma."""
    L = Lienzo(2.0, 1024 * k, 5202)
    az = L.az
    onda, med = L.ruido(0.25, 1.0, 2.2), L.ruido(0.012, 0.12, 1.7)
    fina, micro = L.ruido(0.0028, 0.012, 0.6), L.ruido(0.0022, 0.005, 0.2)
    veta = L.ruido(0.004, 0.05, 1.2, np.pi / 2, 9.0)
    x, y = L.reparto(0.040, 0.5)
    ok = az.random(len(x)) < 0.55 * (0.3 + L.rango(L.ruido(0.15, 0.9, 1.9)))[(y / L.px).astype(int) % L.n, (x / L.px).astype(int) % L.n]
    x, y = x[ok], y[ok]
    a = np.clip(az.lognormal(np.log(0.0024), 0.55, len(x)), 0.0011, 0.0095)
    Z, ID, Q = L.granos(x, y, a, a * az.uniform(0.6, 1, len(x)), az.uniform(0, TAU, len(x)), np.minimum(a * 1.1, 0.005), 0.0, 0, 2.2)
    coq = np.where(ID >= 0, Z, 0)
    arena = L.rango(L.ruido(0.06, 0.7, 1.9) + 0.4 * med)
    lavado = paso(0.72, 0.98, arena)
    arido = paso(1.0, 1.7, L.ruido(0.0050, 0.013, 0.4)) * lavado
    raja = paso(0.0006, -0.0003, L.distancia(L.camino(0.3, 0.2, 1.5, 1.5, 0.3, 0.005, 0.3) + L.camino(1.4, 1.2, 0.3, 0.7, 0.35, 0.005), 0.0006, 0.02) + 0.0003 * fina)
    salta = L.corte(L.ruido(0.02, 0.18, 1.8) + 0.2 * fina, 2.75, 0.003)
    h = (0.0013 * onda + 0.00040 * med + 0.00016 * fina + 0.00010 * veta - coq - 0.0006 * lavado + 0.0007 * arido - 0.0022 * raja - salta * (0.0040 - 0.0008 * fina)).astype(F)
    nube = 0.5 + 0.13 * L.ruido(0.12, 1.1, 2.0, np.pi / 2, 2.2) + 0.07 * veta + 0.05 * med
    col = mezcla(C(0.300, 0.288, 0.262), C(0.402, 0.388, 0.355), np.clip(nube, 0, 1)) * (1 + 0.035 * med + 0.045 * fina + 0.03 * micro + 0.02 * veta)[..., None]
    lech = paso(0.80, 0.97, L.rango(L.ruido(0.015, 0.45, 1.6, np.pi / 2, 3.0)))
    col = mezcla(col, C(0.50, 0.485, 0.45), lech * 0.30)
    ca = L.rango(L.ruido(0.010, 0.024, 0.5))[..., None]
    col = mezcla(col, np.where(ca < 0.55, C(0.235, 0.228, 0.215), np.where(ca < 0.82, C(0.330, 0.270, 0.200), C(0.47, 0.455, 0.42))), arido * 0.65)
    ch = chorretones(L, 48, (0.25, 1.2), (0.004, 0.035))
    col = mezcla(col, col * C(0.46, 0.45, 0.43), ch * 0.60)
    ox = chorretones(L, 3, (0.15, 0.4), (0.005, 0.014))
    col = mezcla(col, C(0.250, 0.125, 0.052), ox * 0.55)
    col = mezcla(col, C(0.098, 0.090, 0.080), np.clip(coq / 0.0016, 0, 1) * 0.66 + raja * 0.30)
    col = mezcla(col, C(0.415, 0.392, 0.345) * (1 + 0.10 * fina)[..., None], salta * 0.65)
    rug = 0.84 + 0.02 * fina + 0.06 * lavado - 0.06 * paso(0.6, 1, nube)
    guarda('mp_hormigon', L, 1024, h, col, rug, disp=h - 0.0013 * onda, suave=0.5, liso=0.0010, cielo=0.02)


def ladrillo(k):
    """Ladrillo visto marrón de 24 × 5,25 con llaga rehundida de 1 cm: piel arrancada por el cortador, piezas más y menos cocidas, sal."""
    L = Lienzo(2.0, 1024 * k, 5303)
    az, nu, nv = L.az, 8, 32
    K = nu * nv
    med, fina, micro = L.ruido(0.010, 0.08, 1.6), L.ruido(0.0026, 0.010, 0.5), L.ruido(0.0021, 0.005, 0.2)
    q, U, V, B = L.trama(nu, nv, 0.5, 0.0045, 0.0009)
    e = B - 0.0050 + 0.0005 * med + 0.0004 * fina - paso(1.7, 2.7, L.ruido(0.007, 0.03, 1.1)) * 0.0045
    raya = L.por_pieza(q, L.ruido(0.0022, 0.012, 0.9, 0.12, 7.0), K)
    top = (az.normal(0, 0.0008, K))[q] + U * az.normal(0, 0.006, K)[q] + V * az.normal(0, 0.014, K)[q]
    canto = 0.0030 * np.clip(1 - e / 0.0045, 0, 1) ** 1.7
    saltado = L.corte(L.por_pieza(q, L.ruido(0.012, 0.07, 1.6), K) + 0.25 * fina, 2.35, 0.003)
    cara = top - canto + 0.00035 * raya + 0.00025 * fina + 0.0002 * med - saltado * 0.0032
    m = -0.0052 + 0.0011 * med + 0.0004 * fina + 0.0002 * micro - 0.0016 * paso(0.8, 2.2, L.ruido(0.05, 0.4, 1.7))
    es_m = (e < 0) | (m > cara)
    h = np.where(es_m, np.minimum(m, np.where(e < 0, 9, m)), cara).astype(F)
    gama = [(0.292, 0.162, 0.102), (0.238, 0.130, 0.084), (0.340, 0.200, 0.130), (0.190, 0.108, 0.076), (0.360, 0.240, 0.168)]
    cp = paleta(az, K, gama, [36, 24, 20, 10, 8], 0.09, 0.025)
    fuego = L.por_pieza(q, L.ruido(0.02, 0.20, 1.9), K)
    col = cp[q] * (1 + 0.10 * fuego + 0.05 * raya + 0.06 * fina + 0.04 * micro)[..., None]
    col = mezcla(col, C(0.120, 0.080, 0.062), paso(1.6, 2.3, L.ruido(0.0030, 0.009, 0.5)) * 0.5)
    col = mezcla(col, C(0.380, 0.215, 0.135) * (1 + 0.1 * fina)[..., None], saltado * 0.7)
    cm = mezcla(C(0.300, 0.282, 0.250), C(0.395, 0.372, 0.330), paso(-1, 1, med)) * (1 + 0.07 * fina + 0.06 * micro)[..., None]
    col = np.where(es_m[..., None], cm, col)
    col = mezcla(col, C(0.52, 0.49, 0.44), paso(0.80, 1.0, L.rango(L.ruido(0.03, 0.5, 1.7) + 0.3 * fina)) * 0.24)
    ch = chorretones(L, 45, (0.25, 1.1), (0.005, 0.03))
    col = col * (1 - 0.32 * ch)[..., None]
    rug = np.where(es_m, 0.94, 0.82 + 0.03 * fina)
    guarda('mp_ladrillo', L, 1024, h, col, rug, suave=0.5, liso=0.0011, cielo=0.03)


def piedra(k):
    """Mampostería de caliza ocre a cara vista, piedras de 8 a 40 cm medio careadas, tomadas con mortero claro algo rehundido."""
    L = Lienzo(3.0, 1536 * k, 5404)
    az = L.az
    med, fina, micro = L.ruido(0.012, 0.08, 1.6), L.ruido(0.0028, 0.012, 0.6), L.ruido(0.0020, 0.005, 0.2)
    forma, bulto = L.ruido(0.05, 0.22, 2.0), L.ruido(0.025, 0.12, 1.9)
    ta = np.sort(np.concatenate([az.uniform(0.13, 0.20, 34), az.uniform(0.085, 0.13, 90), az.uniform(0.05, 0.085, 150), az.uniform(0.032, 0.05, 110)]))[::-1]
    P = L.empaqueta([(a, a * az.uniform(0.52, 0.88)) for a in ta], 0.016, 0.10)
    P[:, 2:4] *= 1.17
    K = len(P)
    f1, f2, q, U, V = L.reparte(P, 3.6, 1.7, 0.006 * forma + 0.0014 * med, 0.006 * L.ruido(0.05, 0.22, 2.0) + 0.0014 * L.ruido(0.012, 0.08, 1.6))
    e = np.minimum(-f1, (f2 - f1) / 2 - 0.0065 - 0.0022 * bulto) + 0.0012 * med + 0.0004 * fina
    e = L.difumina(e, 0.0022)
    t = np.clip(e / az.uniform(0.012, 0.030, K).astype(F)[q], 0, 1)
    perfil = np.sqrt(np.clip(1 - (1 - t) ** 2.2, 0, 1))
    cara = L.cero()                                                       # tres planos de careado por piedra
    for _ in range(3):
        g, o, m = az.uniform(0, TAU, K), az.uniform(-0.1, 0.5, K), az.uniform(0.04, 0.24, K)
        w = U * np.cos(g).astype(F)[q] + V * np.sin(g).astype(F)[q] - (o * P[:, 3]).astype(F)[q] + 0.0015 * med
        cara -= np.maximum(w, 0) * m.astype(F)[q]
    cara = np.maximum(L.difumina(cara, 0.0012), -0.022)
    pica = L.por_pieza(q, L.ruido(0.006, 0.05, 1.4), K)
    capas = L.por_pieza(q, L.ruido(0.004, 0.05, 1.3, 0.1, 5.0), K)
    poro = paso(1.5, 2.4, L.por_pieza(q, L.ruido(0.0035, 0.014, 0.7), K))
    alto = az.uniform(0.016, 0.034, K).astype(F)[q]
    piedra_ = perfil * alto + (cara + 0.0011 * pica + 0.0006 * capas + 0.0012 * forma) * perfil + 0.00035 * fina - 0.0020 * poro * t
    mort = 0.0060 + 0.0012 * med + 0.0005 * fina + 0.0003 * micro + 0.0022 * bulto
    es_m = (mort > piedra_) | (e < 0)
    h = np.where(es_m, mort, piedra_).astype(F)
    gama = [(0.430, 0.296, 0.165), (0.372, 0.262, 0.158), (0.490, 0.372, 0.235), (0.398, 0.232, 0.112), (0.330, 0.268, 0.195), (0.470, 0.385, 0.270), (0.290, 0.205, 0.130)]
    cp = paleta(az, K, gama, [26, 22, 18, 10, 10, 8, 6], 0.10, 0.02)
    veta = L.por_pieza(q, L.ruido(0.015, 0.16, 1.9), K)
    col = cp[q] * (1 + 0.085 * veta + 0.05 * capas + 0.07 * fina + 0.045 * micro + 0.05 * pica)[..., None]
    col = mezcla(col, C(0.300, 0.150, 0.062), paso(1.1, 2.2, L.por_pieza(q, L.ruido(0.02, 0.12, 1.8), K)) * 0.42)      # hierro
    col = mezcla(col, C(0.170, 0.125, 0.080), poro * 0.55)
    liq = paso(1.9, 2.4, L.ruido(0.007, 0.035, 1.0)) * paso(0.5, 0.95, L.rango(L.ruido(0.1, 0.8, 1.9)))
    col = mezcla(col, C(0.170, 0.165, 0.145), liq * 0.55)
    cm = mezcla(C(0.345, 0.296, 0.225), C(0.450, 0.398, 0.316), paso(-1, 1.2, med + bulto)) * (1 + 0.07 * fina + 0.07 * micro)[..., None]
    col = mezcla(col, cm, paso(0.0035, 0.0, e) * 0.55 * paso(-0.4, 0.8, med))                                             # rebaba
    col = np.where(es_m[..., None], cm, col)
    col = mezcla(col, C(0.200, 0.165, 0.120), paso(0.004, 0.0, np.abs(piedra_ - mort)) * 0.40)
    ch = chorretones(L, 60, (0.3, 1.4), (0.006, 0.05))
    col = col * (1 - 0.30 * ch)[..., None]
    rug = np.where(es_m, 0.95, 0.86 + 0.03 * fina)
    guarda('mp_piedra', L, 1536, h, col, rug, disp=L.difumina(h, 0.0012), suave=0.6, liso=0.0022, cielo=0.08)


def azulejo(k):
    """Azulejo esmaltado de 15 × 15 (teñible): cada pieza con su inclinación y su agua, canto romo, esmalte craquelado y junta gris."""
    L = Lienzo(1.5, 1024 * k, 5505)
    az, n = L.az, 10
    K = n * n
    med, fina = L.ruido(0.012, 0.08, 1.6), L.ruido(0.0024, 0.010, 0.5)
    q, U, V, B = L.trama(n, n, 0.0, 0.0014, 0.0003)
    salta = paso(2.35, 2.55, L.ruido(0.010, 0.045, 1.5) + 1.5 * paso(0.010, 0.0, B)) * (az.random(K) < 0.14)[q]
    e = B - 0.0013 + 0.0001 * fina
    canto = 0.0014 * np.clip(1 - e / 0.0036, 0, 1) ** 2
    agua = L.por_pieza(q, L.ruido(0.03, 0.12, 2.2), K)
    top = az.normal(0, 0.00022, K)[q] + U * az.normal(0, 0.0045, K)[q] + V * az.normal(0, 0.0045, K)[q] + 0.00011 * agua + 0.000012 * med
    j = -0.0014 + 0.00016 * fina + 0.0002 * med
    es_j = e < 0
    h = np.where(es_j, j, top - canto - salta * 0.0011).astype(F)
    cx, cy = L.reparto(0.021, 0.44)
    r = L.reparte(np.stack([cx, cy, np.full(len(cx), 0.011), np.full(len(cx), 0.011), np.zeros(len(cx))], 1), 2.0, 2.3, 0.003 * med, 0.003 * L.ruido(0.01, 0.05, 1.4))
    craq = paso(0.0006, 0.0001, (r[1] - r[0]) / 2) * (az.random(K) < 0.38)[q] * paso(-0.6, 0.7, med)
    col = C(0.760, 0.758, 0.742) * np.exp(np.clip(az.normal(0, 0.030, K), -0.07, 0.06))[q][..., None] * (1 + az.normal(0, 0.006, (K, 3)))[q]
    col = col * (1 + 0.010 * agua + 0.006 * fina)[..., None]
    col = mezcla(col, col * 0.90, np.clip(1 - e / 0.0036, 0, 1) * 0.6)
    col = mezcla(col, C(0.400, 0.370, 0.320), craq * 0.26)
    sucio = L.rango(L.ruido(0.05, 0.8, 1.8) + 0.3 * med)
    cj = mezcla(C(0.200, 0.186, 0.164), C(0.420, 0.402, 0.365), paso(0.1, 0.8, sucio)) * (1 + 0.08 * fina)[..., None]
    col = np.where(es_j[..., None], cj, col)
    col = mezcla(col, C(0.500, 0.340, 0.230) * (1 + 0.08 * fina)[..., None], salta * (1 - es_j))
    ch = chorretones(L, 30, (0.2, 0.9), (0.003, 0.02))
    col = col * (1 - 0.15 * ch)[..., None]
    vaho = paso(0.55, 1.0, sucio)
    rug = np.where(es_j, 0.90, 0.10 + 0.035 * az.random(K)[q] + 0.13 * vaho * paso(-0.5, 0.9, med) + 0.16 * ch + 0.6 * salta + 0.05 * craq)
    guarda('mp_azulejo', L, 1024, h, col, rug, suave=0.3, cielo=0.01)


def terrazo(k):
    """Terrazo pulido de 40 × 40 del podio y del soportal: china de mármol crema, ocre, gris y negra en pasta clara, enrasada; el brillo se
    ha perdido donde se pisa y queda en los rincones. Junta fina y negra."""
    L = Lienzo(2.4, 1536 * k, 5606)
    az, n = L.az, 6
    K = n * n
    med, fina, micro = L.ruido(0.015, 0.12, 1.7), L.ruido(0.0022, 0.009, 0.5), L.ruido(0.0016, 0.004, 0.2)
    q, U, V, B = L.trama(n, n, 0.0, 0.0010, 0.0004)
    gama = [(0.560, 0.520, 0.450), (0.420, 0.325, 0.225), (0.300, 0.282, 0.260), (0.120, 0.112, 0.105), (0.640, 0.615, 0.560), (0.360, 0.205, 0.140), (0.480, 0.420, 0.340)]
    pr = [28, 18, 14, 8, 16, 7, 14]
    capas = []
    for sep, am, sg, lo, hi in ((0.0150, 0.0062, 0.30, 0.0030, 0.0135), (0.0072, 0.0027, 0.30, 0.0013, 0.0050)):
        x, y = L.reparto(sep, 0.48)
        a = np.clip(az.lognormal(np.log(am), sg, len(x)), lo, hi)
        Z, ID, Q = L.granos(x, y, a, a * az.uniform(0.55, 0.95, len(x)), az.uniform(0, TAU, len(x)), 1.0, az.uniform(0, 1, len(x)), 6, 8.0, 0.45)
        capas.append((ID, Q, paleta(az, len(x), gama, pr, 0.10, 0.02)))
    tono = az.normal(0, 0.035, K)
    pasta = C(0.455, 0.415, 0.350) * np.exp(tono)[q][..., None] * (1 + 0.030 * med + 0.035 * fina + 0.03 * micro)[..., None]
    pasta = mezcla(pasta, C(0.250, 0.228, 0.196), paso(1.5, 2.3, L.ruido(0.0018, 0.0045, 0.2)) * 0.5)
    ID, Q, cp = capas[1]
    col = np.where((ID >= 0)[..., None], cp[np.maximum(ID, 0)], pasta)
    ID2, Q2, cp2 = capas[0]
    veta = L.ruido(0.003, 0.02, 1.3)
    col = np.where((ID2 >= 0)[..., None], cp2[np.maximum(ID2, 0)] * (1 + 0.06 * veta)[..., None], col)
    china = (ID >= 0) | (ID2 >= 0)
    # cada pieza se colocó girada: se corta el dibujo en la junta
    oy, ox = az.integers(0, L.n, K), az.integers(0, L.n, K)
    i, j = np.arange(L.n)[None, :], np.arange(L.n)[:, None]
    sel = ((j + oy[q]) % L.n, (i + ox[q]) % L.n)
    col, china = col[sel], china[sel]
    gasto = L.rango(L.ruido(0.15, 1.4, 2.1) + 0.3 * med)
    e = B - 0.0007 + 0.0001 * fina - paso(2.2, 3.0, L.ruido(0.006, 0.025, 1.0)) * 0.0028
    junta = paso(0.0004, -0.0003, e)
    poro = paso(2.1, 2.7, L.ruido(0.0022, 0.0065, 0.4)) * (1 - 0.7 * china)
    raya = paso(1.7, 2.6, L.ruido(0.0020, 0.010, 0.8, 0.35, 14.0)) + paso(1.8, 2.6, L.ruido(0.0020, 0.010, 0.8, -0.8, 14.0))
    top = az.normal(0, 0.00028, K)[q] + U * az.normal(0, 0.0009, K)[q] + V * az.normal(0, 0.0009, K)[q] + L.ruido(0.4, 1.4, 2) * 0.0005
    h = (top - junta * 0.0016 - 0.0005 * np.clip(1 - e / 0.0016, 0, 1) - 0.0006 * poro + 0.00003 * china - 0.00002 * raya + 0.000012 * fina).astype(F)
    pisa = L.rango(L.ruido(0.06, 1.0, 1.9) + 0.3 * med)
    col = mezcla(col, C(0.262, 0.235, 0.196), 0.05 + 0.20 * paso(0.45, 1.0, pisa))
    col = col * (1 - 0.05 * np.clip(raya, 0, 1) * gasto)[..., None]
    col = mezcla(col, C(0.120, 0.104, 0.086), poro * 0.6)
    derr = L.ruido(0.05, 0.3, 2.1) + 0.05 * fina
    col = col * (1 - 0.10 * np.exp(-((derr - 1.7) / 0.05) ** 2) - 0.06 * paso(1.68, 1.85, derr))[..., None]
    col = mezcla(col, C(0.150, 0.130, 0.106), paso(0.004, 0.0, e) * 0.35)
    col = mezcla(col, C(0.055, 0.048, 0.042), junta * 0.9)
    rug = 0.20 + 0.24 * paso(0.2, 1.0, gasto) + 0.10 * paso(0.5, 1, pisa) - 0.03 * china + 0.05 * np.clip(raya, 0, 1) + 0.02 * fina + 0.25 * poro
    rug = np.where(junta > 0.5, 0.92, rug)
    guarda('mp_terrazo', L, 1536, h, col, rug, suave=0.35, cielo=0.008)


def metal_pintado(k):
    """Metal pintado (teñible): piel de naranja, roces, desconchones con imprimación y óxido, polvo bajo los bordes. Tercer canal: metal."""
    L = Lienzo(1.5, 1024 * k, 5707)
    az = L.az
    med, fina = L.ruido(0.012, 0.10, 1.7), L.ruido(0.0022, 0.009, 0.5)
    piel = L.ruido(0.0035, 0.009, 0.5)
    dc = L.ruido(0.010, 0.10, 1.5) + 1.15 * L.ruido(0.15, 0.8, 2.0) + 0.10 * fina
    u = float(np.quantile(dc[::4, ::4], 0.9945))
    falta = L.corte(dc, u, 0.0008)
    impr = L.corte(dc, u - 0.16, 0.0008) * (1 - falta)                     # la mano de debajo asoma alrededor
    ampolla = paso(u - 0.9, u - 0.2, dc) * (1 - falta) * (1 - impr)
    raya = paso(2.0, 2.7, L.ruido(0.0020, 0.012, 0.8, 0.25, 22.0)) + paso(2.1, 2.7, L.ruido(0.0020, 0.012, 0.8, -1.1, 18.0))
    raya = np.clip(raya, 0, 1) * paso(0.3, 0.9, L.rango(L.ruido(0.1, 0.7, 1.9)))
    oxi = falta * paso(-1.0, 0.3, med + 0.5 * fina)
    h = (0.00004 * piel + 0.0004 * L.ruido(0.2, 0.8, 2.2) + 0.00016 * ampolla - falta * 0.00042 - impr * 0.00016 + oxi * 0.00022 * (1 + fina) - raya * 0.00006).astype(F)
    col = C(0.780, 0.780, 0.772) * (1 + 0.012 * med + 0.008 * fina)[..., None]
    sol = L.rango(L.ruido(0.2, 1.2, 2.1))
    col = col * (0.95 + 0.07 * sol)[..., None]
    sucio = L.rango(L.ruido(0.03, 0.6, 1.8) + 0.3 * med)
    col = mezcla(col, C(0.400, 0.370, 0.320), 0.28 * paso(0.4, 1.0, sucio))
    ch = chorretones(L, 40, (0.12, 0.7), (0.003, 0.018))
    col = mezcla(col, C(0.330, 0.250, 0.180), ch * 0.34)
    col = mezcla(col, C(0.420, 0.405, 0.385), impr * 0.75)
    ac = mezcla(C(0.330, 0.320, 0.305), mezcla(C(0.300, 0.140, 0.056), C(0.135, 0.062, 0.034), paso(-0.9, 1.1, med)), oxi)
    col = mezcla(col, ac * (1 + 0.09 * fina)[..., None], falta)
    hal = paso(0.0, 0.5, L.difumina(oxi, 0.006, 0.014)) * (1 - falta)
    col = mezcla(col, C(0.420, 0.235, 0.115), hal * 0.35)
    col = mezcla(col, col * 0.78, raya * 0.45)
    metal = falta * (1 - oxi) * 0.85
    rug = 0.42 + 0.02 * piel + 0.14 * paso(0.4, 1, sucio) + 0.08 * sol + 0.10 * raya + 0.12 * ch
    rug = mezcla(rug, 0.50 + 0.38 * oxi, falta)
    guarda('mp_metal_pintado', L, 1024, h, col, rug, metal=metal, suave=0.4, cielo=0.004)


def lona(k):
    """Lona teñible de toldos, sombrillas y paneles: ligamento tafetán de 3,1 mm (tercer canal: luz que deja pasar), hilos desiguales, bolsas, polvo y cercos de lluvia."""
    L = Lienzo(1.0, 1024 * k, 5808)
    az, n = L.az, 320
    med, fina = L.ruido(0.010, 0.09, 1.7), L.ruido(0.0018, 0.006, 0.4)
    p = L.lado / n
    X, Y = L.x + 0.00022 * L.ruido(0.02, 0.2, 1.8), L.y + 0.00022 * L.ruido(0.02, 0.2, 1.8)
    i, j = np.floor(X / p).astype(int), np.floor(Y / p).astype(int)
    u, v = X / p - i - 0.5, Y / p - j - 0.5
    par = ((i + j) % 2) * 2 - 1
    gu, gv = az.normal(1, 0.10, n).astype(F)[i % n], az.normal(1, 0.10, n).astype(F)[j % n]
    c = lambda t: np.sqrt(np.clip(1 - (t / 0.52) ** 2, 0, 1))
    urd = c(u) * gu * (0.62 + 0.38 * par * np.cos(np.pi * v))                 # hilo de urdimbre: pasa por encima y por debajo
    tra = c(v) * gv * (0.62 - 0.38 * par * np.cos(np.pi * u))
    hilo = np.maximum(urd, tra)
    arr = L.ruido(0.05, 0.35, 2.2, 0.5, 2.0)
    h = (0.00022 * hilo + 0.0010 * arr + 0.00025 * med).astype(F)
    tu, tv = az.normal(0, 0.018, n).astype(F)[i % n], az.normal(0, 0.018, n).astype(F)[j % n]
    col = C(0.750, 0.748, 0.735) * ((0.80 + 0.22 * hilo) * (1 + np.where(urd > tra, tu, tv)) * (1 + 0.012 * med + 0.02 * fina))[..., None]
    sucio = L.rango(L.ruido(0.04, 0.6, 1.8) + 0.3 * med)
    col = mezcla(col, C(0.440, 0.405, 0.350), 0.12 * paso(0.45, 1.0, sucio))
    m = L.ruido(0.05, 0.3, 2.1) + 0.05 * fina
    col = col * (1 - 0.05 * np.exp(-((m - 1.5) / 0.06) ** 2))[..., None]
    rug = 0.80 - 0.05 * hilo + 0.03 * fina + 0.05 * paso(0.5, 1, sucio)
    pasa = 1.0 - 0.20 * hilo * (0.9 + 0.2 * np.where(urd > tra, gu, gv)) - 0.05 * paso(0.45, 1.0, sucio) + 0.015 * med
    guarda('mp_lona', L, 1024, h, col, rug, tercero=np.clip(pasa, 0.7, 1), suave=0.3, cielo=0.004)


def madera(k):
    """Listón de madera tropical a la intemperie: la veta corre por U y no lleva juntas (las hace la geometría). Barniz comido, vetas en
    relieve, fendas finas, zonas agrisadas por el sol."""
    L = Lienzo(2.0, 1024 * k, 5909)
    az = L.az
    vag = L.ruido(0.05, 0.6, 2.0, 0.0, 7.0)
    anillo = L.ruido(0.0045, 0.05, 1.1, 0.0, 34.0)                              # agua de la veta
    fib = L.ruido(0.0021, 0.006, 0.4, 0.0, 40.0)
    poro = paso(1.25, 2.0, L.ruido(0.0021, 0.005, 0.3, 0.0, 13.0))
    ban = np.sin((L.y + 0.012 * vag) * TAU / 0.0105 + 2.4 * anillo)
    tarde = paso(0.1, 0.95, ban * 0.6 + 0.4 * anillo)
    fenda = paso(2.35, 2.9, L.ruido(0.0030, 0.03, 1.0, 0.0, 45.0))
    sol = L.rango(L.ruido(0.02, 0.5, 1.7, 0.0, 9.0) + 0.40 * anillo)
    med = L.ruido(0.012, 0.12, 1.7)
    golpe = L.corte(L.ruido(0.012, 0.06, 1.4, 0.0, 2.5), 2.8, 0.003)
    gris = paso(0.30, 1.15, sol)
    h = (0.00025 * tarde * (0.5 + gris) + 0.00010 * fib - 0.00030 * poro - 0.0016 * fenda - 0.0012 * golpe + 0.0005 * L.ruido(0.1, 0.6, 2.2, 0.0, 4.0)).astype(F)
    col = mezcla(C(0.268, 0.152, 0.080), C(0.158, 0.084, 0.043), tarde * 0.80)
    col = mezcla(col, C(0.335, 0.205, 0.112), paso(0.3, 1.6, vag) * 0.45)
    col = col * (1 + 0.075 * fib + 0.04 * med)[..., None]
    col = mezcla(col, mezcla(C(0.335, 0.298, 0.248), C(0.235, 0.200, 0.160), tarde * 0.8) * (1 + 0.09 * fib)[..., None], gris * 0.40)
    col = mezcla(col, C(0.075, 0.046, 0.028), np.maximum(poro * 0.45, fenda * 0.85))
    col = mezcla(col, C(0.180, 0.145, 0.108), 0.22 * paso(0.5, 1, L.rango(L.ruido(0.04, 0.5, 1.8))))
    rug = 0.50 + 0.32 * gris + 0.04 * fib + 0.10 * poro + 0.10 * fenda
    guarda('mp_madera', L, 1024, h, col, rug, suave=0.4, cielo=0.006)


TODO = {f'mp_{f.__name__}': f for f in (enfoscado, hormigon, ladrillo, piedra, azulejo, terrazo, metal_pintado, lona, madera)}
if __name__ == '__main__':
    principal(TODO, __doc__)
