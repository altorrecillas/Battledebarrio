#!/usr/bin/env python3
"""Suelos de los mapas de costa (mp_*): originales, hechos por cálculo (numpy + Pillow), sin descargas ni fotos dentro.

    OMP_NUM_THREADS=3 nice -n 10 python3 -P tools/world/miami_platja/texturas/suelos.py [mp_panot mp_rojo …] [--rapido]
    python3 -P tools/world/miami_platja/texturas/procesa.py                       comprime y escribe la ficha del borrador

Cada suelo se modela pieza a pieza o piedra a piedra en metros (lienzo.py). Los colores de partida son los de la ficha
docs/maps/miami_platja/ZONA_1_PLAZA.md §4, bajados a albedos creíbles (un «#c9c4bb» visto al sol no es un albedo de 0,55).
"""
import os
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from lienzo import F, TAU, Lienzo, guarda, mezcla, paso, principal  # noqa: E402

C = lambda *v: np.array(v, F)


def paleta(az, k, gama, prob, var=0.12, tinte=0.02):
    """color por piedra: k filas"""
    g = np.array(gama, F)
    t = az.choice(len(g), k, p=np.array(prob) / np.sum(prob))
    return (g[t] * np.exp(az.normal(0, var, k))[:, None] * (1 + az.normal(0, tinte, (k, 3)))).astype(F)


def agujas(L, cuantas, donde=None, largo=(0.045, 0.085), ancho=0.00055):
    """Agujas de pino caídas (de dos en dos, unidas por la vaina). Devuelve máscara 0..1, altura y tono 0..1."""
    az, m, z, t = L.az, L.cero(), L.cero(), L.cero(0.5)
    p = 0
    while p < cuantas:
        x, y = az.uniform(0, L.lado, 2)
        if donde is not None and az.random() > donde[int(y / L.px) % L.n, int(x / L.px) % L.n]:
            continue
        p += 1
        g, l, tono = az.uniform(0, TAU), az.uniform(*largo), az.uniform(0, 1)
        for s in (1, -1):
            ap, cur = g + s * az.uniform(0.02, 0.22), az.normal(0, 2.2)
            cx, cy = x + np.cos(ap) * l / 2, y + np.sin(ap) * l / 2
            ix, X, Y = L.ventana(cx, cy, l / 2 + 0.003)
            u, v = X * np.cos(ap) + Y * np.sin(ap), -X * np.sin(ap) + Y * np.cos(ap)
            v = v - cur * (u * u - l * l / 4)
            w = ancho * np.clip((l / 2 - u) / 0.008, 0.25, 1)
            q = paso(w + 0.6 * L.px, w - 0.4 * L.px, np.abs(v)) * (np.abs(u) < l / 2)
            m[ix] = np.maximum(m[ix], q)
            z[ix] = np.maximum(z[ix], q * 0.0011)
            t[ix] = np.where(q > 0.3, tono, t[ix])
    return m, z, t


# ------------------------------------------------------------------------------------------------ asfaltos
def asfalto_viejo(k):
    """Rodadura vieja: árido calizo claro de 6 a 20 mm pulido por las ruedas, el betún comido entre piedra y piedra, calvas donde ya se
    han soltado, y grietas: unas largas y una malla de piel de cocodrilo a corros."""
    L = Lienzo(3.0, 1536 * k, 4101)
    az = L.az
    med, fina = L.ruido(0.02, 0.15, 1.6), L.ruido(0.0025, 0.012, 0.6)
    comido = L.rango(L.ruido(0.06, 0.9, 1.8) + 0.35 * med)
    # --- grietas
    cam = []
    for x, y, g, l in ((0.3, 0.15, 0.10, 2.3), (1.9, 1.35, 1.45, 1.7), (0.9, 2.2, -0.35, 1.9), (2.5, 2.6, 2.2, 0.9)):
        cam += L.camino(x, y, g, l, 0.42, 0.005, 0.7)
    D = L.distancia(cam, 0.0026, 0.05) + fina * 0.0005
    px_, py_ = L.reparto(0.135, 0.40)
    red = L.reparte(np.stack([px_, py_, np.full(len(px_), 0.07), np.full(len(px_), 0.07), np.zeros(len(px_))], 1), 2.0, 2.3,
                    L.ruido(0.02, 0.12, 1.8) * 0.006, L.ruido(0.02, 0.12, 1.8) * 0.006)
    corro = L.rango(L.ruido(0.35, 1.4, 2.2))
    D2 = (red[1] - red[0]) / 2 - 0.0021 * paso(0.70, 0.95, corro) + 0.004 * paso(0.76, 0.62, corro) + fina * 0.0005
    D = np.minimum(D, D2)
    raja = paso(0.0007, -0.0004, D)
    orilla = paso(0.016, 0.0, D)                                          # el borde de la grieta se desgrana
    # --- piedra a piedra
    x, y = L.reparto(0.0100, 0.45)
    a = np.clip(az.lognormal(np.log(0.0058), 0.30, len(x)), 0.0032, 0.0115)
    b = a * az.uniform(0.62, 0.95, len(x))
    i, j = (x / L.px).astype(int) % L.n, (y / L.px).astype(int) % L.n
    suelta = az.random(len(x)) < 0.05 + 0.26 * comido[j, i] ** 2 + 0.45 * orilla[j, i]
    hunde = np.where(suelta, -0.0032, az.normal(0, 0.00035, len(x)) - 0.0004 * comido[j, i])
    Z, ID, Q = L.granos(x, y, a, b, az.uniform(0, TAU, len(x)), 0.0036, hunde - 0.0036, 6, 5.0, 0.30)
    xf, yf = L.reparto(0.0050, 0.45)
    af = np.clip(az.lognormal(np.log(0.0021), 0.25, len(xf)), 0.0011, 0.0036)
    Zf, IDf, _ = L.granos(xf, yf, af, af * az.uniform(0.6, 1, len(xf)), az.uniform(0, TAU, len(xf)), 0.0016, az.normal(-0.0029, 0.0004, len(xf)), 5, 3.0, 0.3)
    betun = -0.0016 - 0.0011 * comido + 0.00022 * fina + 0.0002 * med
    es_p, es_f = (Z > betun) & (Z >= Zf) & (ID >= 0), (Zf > betun) & (IDf >= 0)
    h0 = np.maximum(np.maximum(Z, Zf), betun)
    h = h0 + med * 0.00035 + L.ruido(0.25, 1.2, 2.0) * 0.0011
    fondo = -0.0072 + 0.0008 * med + 0.0004 * fina
    h = mezcla(h, np.minimum(h, fondo), raja).astype(F)
    # --- color
    gama = [(0.330, 0.316, 0.288), (0.268, 0.260, 0.243), (0.400, 0.382, 0.346), (0.215, 0.211, 0.203), (0.318, 0.270, 0.205), (0.135, 0.136, 0.138), (0.470, 0.455, 0.420)]
    cp = paleta(az, len(x), gama, [28, 26, 16, 12, 8, 6, 4], 0.13)
    tapada = az.random(len(x)) < 0.17                                       # todavía con su película de betún
    cp[tapada] = cp[tapada] * 0.42 + 0.028
    cf = paleta(az, len(xf), gama, [26, 26, 12, 18, 8, 8, 2], 0.16) * 0.86
    sucio = L.rango(L.ruido(0.03, 0.8, 1.7) + 0.3 * med)
    cb = mezcla(C(0.118, 0.113, 0.106), C(0.176, 0.163, 0.143), paso(0.2, 0.95, sucio)) * (1 + 0.10 * fina)[..., None]
    col = np.where(es_p[..., None], cp[np.maximum(ID, 0)] * (1 + 0.055 * fina)[..., None], np.where(es_f[..., None], cf[np.maximum(IDf, 0)], cb))
    bajo = paso(0.0002, -0.0026, h0)
    col = mezcla(col, cb * 0.92, bajo * 0.50)
    col = mezcla(col, C(0.268, 0.236, 0.190), 0.05 + 0.15 * paso(0.5, 1, sucio) * (0.4 + 0.6 * bajo))      # polvo
    tierra = mezcla(C(0.070, 0.060, 0.050), C(0.205, 0.168, 0.122), paso(-0.8, 1.2, med + 0.5 * fina))
    col = mezcla(col, tierra, raja * 0.94)
    col = col * (1 - 0.24 * orilla * (1 - raja))[..., None]
    aceite = paso(2.15, 2.75, L.ruido(0.05, 0.22, 2.2) + 0.12 * fina)
    col = mezcla(col, C(0.066, 0.061, 0.056), aceite * 0.42)
    col = col * (1 + 0.055 * L.ruido(0.12, 1.2, 2.0))[..., None]
    rug = np.where(es_p, 0.70 + 0.07 * paso(0.5, 1, Q), 0.90) + 0.02 * fina + 0.05 * bajo - 0.14 * aceite
    guarda('mp_asfalto_viejo', L, 1536, h, col, rug, disp=h - 0, suave=0.55, liso=0.0011, cielo=0.03)


def asfalto_parche(k):
    """Aglomerado más nuevo de los parches y del carril interior: árido fino de 3 a 9 mm con su betún, casi cerrado, gris oscuro."""
    L = Lienzo(2.0, 1024 * k, 4202)
    az = L.az
    med, fina = L.ruido(0.02, 0.14, 1.6), L.ruido(0.0022, 0.010, 0.5)
    cierre = L.rango(L.ruido(0.05, 0.7, 1.9) + 0.4 * med)                    # 1 = superficie cerrada y algo sudada
    x, y = L.reparto(0.0066, 0.46)
    a = np.clip(az.lognormal(np.log(0.0036), 0.28, len(x)), 0.0019, 0.0068)
    i, j = (x / L.px).astype(int) % L.n, (y / L.px).astype(int) % L.n
    base = az.normal(-0.0026, 0.00030, len(x)) - 0.0022 * (az.random(len(x)) < 0.10 * (1.2 - cierre[j, i]))
    Z, ID, Q = L.granos(x, y, a, a * az.uniform(0.62, 0.95, len(x)), az.uniform(0, TAU, len(x)), 0.0026, base, 6, 4.0, 0.28)
    betun = -0.0021 + 0.0011 * cierre + 0.00015 * fina
    es_p = Z > betun
    h0 = np.maximum(Z, betun)
    D = L.distancia(L.camino(0.2, 1.4, -0.3, 1.5, 0.45, 0.005, 0.5) + L.camino(1.5, 0.1, 1.2, 0.8, 0.5, 0.005, 0.0), 0.0012, 0.03) + 0.0004 * fina
    raja = paso(0.0006, -0.0004, D)
    h = (h0 + med * 0.0003 + L.ruido(0.3, 1.0, 2) * 0.0008 - raja * 0.0040).astype(F)
    gama = [(0.092, 0.093, 0.096), (0.074, 0.075, 0.078), (0.122, 0.121, 0.120), (0.165, 0.160, 0.150), (0.225, 0.215, 0.195), (0.140, 0.120, 0.098)]
    cp = paleta(az, len(x), gama, [36, 28, 18, 10, 4, 4], 0.11)
    sucio = L.rango(L.ruido(0.04, 0.7, 1.7) + 0.3 * med)
    cb = C(0.052, 0.052, 0.054) * (1 + 0.12 * fina)[..., None]
    col = np.where(es_p[..., None], cp[np.maximum(ID, 0)] * (1 + 0.07 * fina)[..., None], cb)
    col = mezcla(col, C(0.215, 0.196, 0.165), 0.05 + 0.22 * paso(0.45, 1, sucio) * paso(0.0, -0.0018, h0))
    col = mezcla(col, C(0.098, 0.089, 0.078), raja * 0.8)
    col = col * (1 + 0.06 * L.ruido(0.1, 0.9, 2.0) - 0.06 * (cierre - 0.5))[..., None]
    rug = np.where(es_p, 0.76, 0.86) - 0.12 * paso(0.6, 1, cierre) + 0.02 * fina + 0.06 * paso(0.5, 1, sucio)
    guarda('mp_asfalto_parche', L, 1024, h, col, rug, suave=0.55, liso=0.0010, cielo=0.02)


def rojo(k):
    """Pavimento continuo pigmentado de rojo: mortero con arena de 1 a 4 mm, rosado por el sol a nubes, el grano alto ya sin color,
    calvas que enseñan el gris de debajo, fisuras y rozaduras de rueda."""
    L = Lienzo(3.0, 1536 * k, 4303)
    az = L.az
    med, fina = L.ruido(0.02, 0.15, 1.7), L.ruido(0.0022, 0.010, 0.5)
    sol = 0.5 + 0.17 * L.ruido(0.25, 1.6, 2.1) + 0.025 * med                      # 1 = quemado por el sol
    x, y = L.reparto(0.0040, 0.47)
    a = np.clip(az.lognormal(np.log(0.00185), 0.33, len(x)), 0.0010, 0.0046)
    Z, ID, Q = L.granos(x, y, a, a * az.uniform(0.62, 1, len(x)), az.uniform(0, TAU, len(x)), 0.0015, az.normal(-0.0012, 0.00028, len(x)), 0, 2.6)
    pasta = -0.00035 + 0.00022 * fina + 0.0003 * med
    es_g = Z > pasta
    h0 = np.maximum(Z, pasta)
    alto = L.rango(L.difumina(h0, 0.0008))
    gasta = L.rango(L.ruido(0.05, 0.8, 1.9) + 0.35 * med)
    calva = paso(0.0, 0.05, gasta - 0.968 + 0.055 * (alto - 0.5) + 0.006 * fina)
    pelado = paso(0.66, 0.95, alto) * (0.30 + 0.60 * paso(0.25, 0.95, gasta))
    cam = L.camino(0.4, 0.2, 1.25, 2.4, 0.35, 0.005, 0.45) + L.camino(1.7, 2.5, 0.12, 1.6, 0.4, 0.005, 0.4) + L.camino(2.4, 0.9, 2.6, 0.8, 0.4, 0.005, 0.0)
    D = L.distancia(cam, 0.0009, 0.04) + 0.0003 * fina
    raja = paso(0.0006, -0.0003, D)
    h = (h0 + med * 0.00035 + L.ruido(0.25, 1.2, 2) * 0.0010 - calva * 0.0016 - raja * 0.0035).astype(F)
    vivo, rosa, polvo = C(0.345, 0.094, 0.062), C(0.440, 0.188, 0.140), C(0.470, 0.285, 0.222)
    col = mezcla(vivo, rosa, np.clip(sol, 0, 1)) * (1 + 0.018 * med + 0.05 * fina)[..., None]
    col = col * np.exp(az.normal(0, 0.11, len(x)))[np.maximum(ID, 0)][..., None]
    arena = paleta(az, len(x), [(0.44, 0.33, 0.26), (0.36, 0.27, 0.22), (0.52, 0.44, 0.37), (0.24, 0.20, 0.18)], [4, 4, 2, 2], 0.12)
    col = mezcla(col, arena[np.maximum(ID, 0)], pelado * es_g * 0.62)
    gris = np.where((alto > 0.45)[..., None], arena[np.maximum(ID, 0)] * C(0.66, 0.60, 0.55), C(0.125, 0.108, 0.096))
    col = mezcla(col, gris, calva * 0.88)
    col = mezcla(col, polvo, 0.05 + 0.22 * paso(0.5, 1, L.rango(L.ruido(0.04, 0.6, 1.8) + 0.3 * med)) * paso(0.7, 0.2, alto))
    col = mezcla(col, C(0.120, 0.062, 0.048), raja * 0.85 + 0.20 * paso(0.012, 0.0, D) * (1 - raja))
    goma = L.cero()                                                       # rodadas de goma, tenues
    for _ in range(4):
        R, x0, y0, t0, dt = az.uniform(1.2, 3.5), *az.uniform(0, 3, 2), az.uniform(0, TAU), az.uniform(0.15, 0.4)
        s = np.linspace(-dt, dt, 60)
        px_, py_ = x0 + R * (np.cos(t0 + s) - np.cos(t0)), y0 + R * (np.sin(t0 + s) - np.sin(t0))
        d = L.distancia([(px_, py_, np.ones(60) * np.minimum(1, 4 * (1 - np.abs(s) / dt)))], 0.022, 0.012)
        goma = np.maximum(goma, paso(0.008, -0.008, d))
    col = col * (1 - 0.34 * goma * paso(0.25, 0.85, alto) * paso(-0.8, 0.8, med))[..., None]
    rug = 0.86 - 0.06 * paso(0.6, 1, alto) + 0.02 * fina + 0.04 * calva - 0.08 * goma
    guarda('mp_rojo', L, 1536, h, col, rug, suave=0.55, liso=0.0011, cielo=0.02)


# ------------------------------------------------------------------------------------------------ piezas
def junta_arena(L, az, med, fina):
    """nivel (0 vacía … 1 a ras) y color de lo que llena una junta de acera"""
    llena = L.rango(L.ruido(0.05, 0.7, 1.7) + 0.3 * med)
    c = mezcla(C(0.066, 0.058, 0.049), C(0.255, 0.222, 0.176), paso(0.15, 0.9, llena + 0.06 * fina)) * (1 + 0.10 * fina)[..., None]
    return llena, c


def losa(k):
    """Losa de hormigón gris clara de 60 × 40 a rompejuntas, granallada: arena fina a la vista, canto biselado, junta de 4 mm. Cada pieza
    con su tono; cercos de agua, alguna esquina saltada y una losa partida."""
    L = Lienzo(2.4, 1536 * k, 4404)
    az, nu, nv = L.az, 4, 6
    K = nu * nv
    med, fina, micro = L.ruido(0.012, 0.09, 1.6), L.ruido(0.0022, 0.010, 0.5), L.ruido(0.0016, 0.004, 0.2)
    q, U, V, B = L.trama(nu, nv, 0.5, 0.0016, 0.0005)
    esq = np.hypot(np.maximum(np.abs(U) - 0.262, 0), np.maximum(np.abs(V) - 0.162, 0))
    salta = paso(0.030, 0.052, esq + 0.010 * L.ruido(0.01, 0.05, 1.4)) * (az.random((K, 4)) < 0.10)[q, (U > 0) * 1 + (V > 0) * 2]
    mella = paso(2.0, 2.9, L.ruido(0.008, 0.035, 1.1)) * 0.0045
    e = B - 0.0021 + 0.00025 * fina - mella - salta * 0.030
    top = (az.normal(0, 0.0004, K) - 0.0016 * (az.random(K) < 0.08))[q] + U * az.normal(0, 0.0012, K)[q] + V * az.normal(0, 0.0018, K)[q]
    bisel = 0.0021 * np.clip(1 - e / 0.0050, 0, 1) ** 1.6
    par = 13                                                                 # la partida
    ang = 0.62
    rot = (U * np.sin(ang) - V * np.cos(ang)) + 0.010 * L.ruido(0.05, 0.3, 1.8) + 0.0012 * fina - 0.02
    rota = paso(0.0014, 0.0003, np.abs(rot)) * (q == par)
    top = top - (q == par) * paso(-0.0008, 0.0008, rot) * 0.0011
    poro = paso(2.0, 2.7, L.ruido(0.0022, 0.0065, 0.4))
    cara = top - bisel + 0.00016 * fina + 0.00010 * micro + 0.00016 * med - poro * 0.0006 - rota * 0.0030
    llena, cj = junta_arena(L, az, med, fina)
    arena = top - 0.0016 - 0.0032 * (1 - llena) ** 1.5 + 0.00020 * fina
    es_j = (e < 0) | (arena > cara)
    h = np.where(es_j, np.minimum(arena, np.where(e < 0, 9, arena)), cara).astype(F)
    # --- color
    tono = np.clip(az.normal(0, 1, K), -1.6, 1.4)
    base = mezcla(C(0.392, 0.373, 0.338), C(0.440, 0.424, 0.392), paso(-1.3, 1.3, tono[q])) * (1 + az.normal(0, 0.012, (K, 3)))[q]
    nube = L.por_pieza(q, L.ruido(0.02, 0.35, 1.9), K)
    col = base * (1 + 0.045 * nube + 0.028 * med + 0.050 * fina + 0.045 * micro)[..., None]
    col = mezcla(col, C(0.165, 0.160, 0.150), paso(1.55, 2.2, L.ruido(0.0019, 0.0046, 0.2)) * 0.62)          # árido oscuro
    col = mezcla(col, C(0.62, 0.60, 0.55), paso(1.75, 2.4, L.ruido(0.0019, 0.0046, 0.2)) * 0.50)            # y claro
    pisa = L.rango(L.ruido(0.05, 1.0, 1.9) + 0.35 * med)
    col = mezcla(col, C(0.240, 0.218, 0.186), 0.08 + 0.34 * paso(0.40, 1.0, pisa))                          # película de calle
    m = L.ruido(0.05, 0.35, 2.1) + 0.06 * fina                              # cercos de agua seca
    col = col * (1 - 0.11 * np.exp(-((m - 1.55) / 0.055) ** 2) - 0.05 * paso(1.5, 1.7, m))[..., None]
    gota = paso(2.45, 2.9, L.ruido(0.010, 0.060, 1.8))
    col = mezcla(col, C(0.120, 0.094, 0.072), gota * 0.55)
    col = mezcla(col, C(0.190, 0.166, 0.136), np.clip(1 - e / 0.0060, 0, 1) * 0.42 + poro * 0.5)
    col = mezcla(col, C(0.47, 0.45, 0.41) * (1 + 0.12 * fina)[..., None], salta * 0.30)
    col = np.where(es_j[..., None], cj, col)
    col = mezcla(col, C(0.090, 0.078, 0.066), rota * 0.9)
    rug = np.where(es_j, 0.95, 0.80 + 0.03 * fina - 0.10 * paso(0.6, 1, pisa) - 0.10 * gota)
    guarda('mp_losa', L, 1536, h, col, rug, disp=h, suave=0.45, liso=0.0009, cielo=0.018)


def panot(k):
    """Panot de 20 × 20 de nueve tacos: canto romo por el paso, ranuras con mugre o arena, piezas hundidas y vencidas, alguna partida,
    alguna repuesta más clara. Los tacos altos, lijados por los zapatos."""
    L = Lienzo(2.4, 1536 * k, 4505)
    az, n = L.az, 12
    K = n * n
    med, fina, micro = L.ruido(0.010, 0.07, 1.5), L.ruido(0.0020, 0.009, 0.5), L.ruido(0.0016, 0.004, 0.2)
    q, U, V, B = L.trama(n, n, 0.0, 0.0050, 0.0007)
    paso_t = 0.200 / 3
    du = np.minimum(np.abs(np.abs(U) - paso_t / 2), 9)
    dv = np.minimum(np.abs(np.abs(V) - paso_t / 2), 9)
    G = np.minimum(du, dv)                                                  # metros hasta el eje de la ranura
    gasto = L.rango(L.ruido(0.10, 1.0, 2.0) + 0.30 * med)
    e = B - 0.0016 + 0.0003 * fina - paso(1.7, 2.7, L.ruido(0.006, 0.030, 1.1)) * 0.0050
    g = G + 0.00035 * fina - paso(2.0, 2.9, L.ruido(0.006, 0.022, 1.0)) * 0.0030
    romo = 0.0034 + 0.0030 * gasto
    perfil = lambda d, w0: np.clip((d - w0) / romo, 0, 1)
    ran = 0.0030 * (1 - np.sqrt(np.clip(1 - (1 - perfil(g, 0.0015)) ** 2, 0, 1)))
    can = 0.0062 * (1 - np.sqrt(np.clip(1 - (1 - perfil(e, 0.0014)) ** 2, 0, 1)))
    # asiento: ondula, algunas hundidas y otras vencidas hacia un lado
    suelo = L.ruido(0.35, 1.4, 2.2) * 0.0011
    hund = az.normal(0, 0.0005, K)
    for i in az.choice(K, 9, replace=False):
        hund[i] -= az.uniform(0.0022, 0.0050)
    tu, tv = az.normal(0, 0.0028, K), az.normal(0, 0.0028, K)
    for i in az.choice(K, 10, replace=False):
        tu[i], tv[i] = az.normal(0, 0.017, 2)
    top = suelo + hund[q] + U * tu[q] + V * tv[q]
    # partidas en diagonal o en cruz
    rota = L.cero()
    vaga = L.ruido(0.02, 0.12, 1.7) * 0.004 + 0.0010 * fina
    for i in az.choice(K, 4, replace=False):
        a, o = az.uniform(0, np.pi), az.uniform(-0.03, 0.03)
        rota = np.maximum(rota, paso(0.0013, 0.0003, np.abs(U * np.cos(a) + V * np.sin(a) - o + vaga)) * (q == i))
    poro = paso(1.8, 2.6, L.ruido(0.0020, 0.0070, 0.4))
    cara = top - np.maximum(ran, can) + (0.00020 * fina + 0.00012 * micro) * (1.25 - gasto) - poro * 0.0007 - rota * 0.0038 - 0.0007 * gasto
    llena, cj = junta_arena(L, az, med, fina)
    arena = top - 0.0030 - 0.0034 * (1 - llena) ** 1.3 + 0.00022 * fina
    es_j = arena > cara
    h = np.where(es_j, arena, cara).astype(F)
    # --- color
    tono = np.clip(az.normal(0, 0.125, K), -0.30, 0.24)
    nuevas = az.choice(K, 9, replace=False)
    tono[nuevas] += 0.20
    base = C(0.372, 0.346, 0.300) * np.exp(tono)[q][..., None] * (1 + az.normal(0, 0.009, (K, 3)))[q]
    nube = L.por_pieza(q, L.ruido(0.015, 0.2, 1.8), K)
    col = base * (1 + 0.050 * nube + 0.03 * med + 0.055 * fina + 0.045 * micro)[..., None]
    alto = paso(0.0016, 0.0, np.maximum(ran, can))
    grano = paso(1.35, 2.0, L.ruido(0.0020, 0.0055, 0.2))
    col = mezcla(col, C(0.200, 0.190, 0.175), grano * alto * (0.20 + 0.45 * gasto))                         # el árido asoma en lo lijado
    col = mezcla(col, C(0.50, 0.475, 0.42), paso(1.6, 2.2, L.ruido(0.0020, 0.0050, 0.2)) * alto * 0.40)
    pisa = L.rango(L.ruido(0.05, 0.9, 1.9) + 0.35 * med)
    col = mezcla(col, C(0.212, 0.192, 0.163), 0.06 + 0.30 * paso(0.45, 1.0, pisa))
    hondo = np.clip((top - h) / 0.0042, 0, 1)
    mugre = mezcla(C(0.072, 0.062, 0.052), C(0.235, 0.203, 0.160), paso(0.35, 0.95, llena))
    col = mezcla(col, mugre, paso(0.10, 0.85, hondo + 0.10 * med) * np.where(can > ran, 0.95, 0.72))
    col = np.where(es_j[..., None], cj, col)
    col = mezcla(col, C(0.085, 0.073, 0.060), np.maximum(rota * 0.9, poro * 0.45))
    musgo = paso(0.72, 0.95, L.rango(L.ruido(0.05, 0.5, 1.9))) * paso(0.45, 1.0, hondo) * paso(-0.5, 0.9, fina + med)
    col = mezcla(col, C(0.076, 0.088, 0.040), musgo * 0.62)
    ag, za, ta = agujas(L, 42, paso(0.4, 1.0, hondo) * 0.9 + 0.1)
    col = mezcla(col, mezcla(C(0.245, 0.145, 0.066), C(0.40, 0.285, 0.150), ta), ag * 0.92)
    rug = np.where(es_j, 0.95, 0.84 - 0.12 * gasto * alto + 0.03 * fina + 0.06 * hondo)
    guarda('mp_panot', L, 1536, h + za, col, rug, suave=0.45, liso=0.0010, cielo=0.02)


def rosada(k):
    """Baldosa salmón de 40 × 40 de los paseos: micrograno lavado rosa, blanco y gris; cada pieza se ha ido de color a su manera. Bajo los
    pinos: manchas de resina con el polvo pegado, goterones y agujas metidas en las juntas."""
    L = Lienzo(2.4, 1536 * k, 4606)
    az, n = L.az, 6
    K = n * n
    med, fina, micro = L.ruido(0.012, 0.09, 1.6), L.ruido(0.0022, 0.010, 0.5), L.ruido(0.0016, 0.004, 0.2)
    q, U, V, B = L.trama(n, n, 0.0, 0.0018, 0.0007)
    x, y = L.reparto(0.0043, 0.47)
    a = np.clip(az.lognormal(np.log(0.0019), 0.33, len(x)), 0.0010, 0.0046)
    Z, ID, Q = L.granos(x, y, a, a * az.uniform(0.6, 1, len(x)), az.uniform(0, TAU, len(x)), 0.0012, az.normal(-0.00105, 0.00022, len(x)), 5, 3.5, 0.25)
    gasto = L.rango(L.ruido(0.10, 1.0, 2.0) + 0.3 * med)
    pasta = -0.00020 - 0.00030 * gasto + 0.00012 * fina
    es_g = Z > pasta
    grano = np.maximum(Z, pasta)
    e = B - 0.0022 + 0.0003 * fina - paso(1.9, 2.8, L.ruido(0.007, 0.035, 1.1)) * 0.0050
    bisel = 0.0026 * np.clip(1 - e / 0.0055, 0, 1) ** 1.6
    hund = az.normal(0, 0.0005, K)
    hund[az.choice(K, 3, replace=False)] -= 0.0028
    top = L.ruido(0.4, 1.4, 2.2) * 0.0009 + hund[q] + U * az.normal(0, 0.0022, K)[q] + V * az.normal(0, 0.0022, K)[q]
    vaga = L.ruido(0.03, 0.2, 1.7) * 0.006 + 0.0012 * fina
    rota = L.cero()
    for i in az.choice(K, 2, replace=False):
        t, o = az.uniform(0, np.pi), az.uniform(-0.05, 0.05)
        rota = np.maximum(rota, paso(0.0013, 0.0003, np.abs(U * np.cos(t) + V * np.sin(t) - o + vaga)) * (q == i))
    llena, cj = junta_arena(L, az, med, fina)
    cara = top - bisel + grano * 0.7 + 0.00012 * med - rota * 0.0035
    arena = top - 0.0022 - 0.0034 * (1 - llena) ** 1.4 + 0.00022 * fina
    es_j = (e < 0) | (arena > cara)
    h = np.where(es_j, arena, cara).astype(F)
    # --- color
    tono = np.clip(az.normal(0, 1, K), -1.7, 1.5)
    base = mezcla(C(0.412, 0.226, 0.174), C(0.492, 0.330, 0.272), paso(-1.4, 1.4, tono[q] + 0.35 * L.por_pieza(q, L.ruido(0.05, 0.4, 2.0), K)))
    base = base * (1 + az.normal(0, 0.014, (K, 3)))[q]
    gama = [(0.480, 0.262, 0.205), (0.400, 0.205, 0.160), (0.60, 0.56, 0.50), (0.300, 0.255, 0.235), (0.53, 0.40, 0.31), (0.165, 0.140, 0.132)]
    cg = paleta(az, len(x), gama, [30, 22, 14, 12, 14, 8], 0.10)
    col = base * (1 + 0.035 * med + 0.050 * fina + 0.03 * micro)[..., None]
    col = mezcla(col, cg[np.maximum(ID, 0)], es_g * (0.34 + 0.34 * gasto))
    pisa = L.rango(L.ruido(0.05, 0.9, 1.9) + 0.35 * med)
    col = mezcla(col, C(0.268, 0.218, 0.180), 0.05 + 0.26 * paso(0.45, 1.0, pisa))
    col = mezcla(col, C(0.215, 0.168, 0.135), np.clip(1 - e / 0.0070, 0, 1) * 0.45)
    # resina: goterones redondos en corros bajo las ramas; el centro brilla, el borde se come el polvo
    zona = paso(0.55, 0.95, L.rango(L.ruido(0.4, 1.6, 2.2)))
    res, cerca = L.cero(), L.cero()
    vag = L.ruido(0.008, 0.05, 1.5)
    p = 0
    while p < 150:
        cx, cy = az.uniform(0, L.lado, 2)
        if az.random() > 0.10 + 0.90 * zona[int(cy / L.px) % L.n, int(cx / L.px) % L.n]:
            continue
        p += 1
        r = float(np.clip(az.lognormal(np.log(0.0055), 0.75), 0.002, 0.042))
        ix, X, Y = L.ventana(cx, cy, r * 2.6 + 0.004)
        th = np.arctan2(Y, X)
        d = np.hypot(X, Y * az.uniform(0.75, 1.0)) * (1 + sum(az.uniform(0, 0.13) * np.cos(m * th + az.uniform(0, TAU)) for m in (2, 3, 4))) + vag[ix] * 0.0004
        f = az.uniform(0.55, 1.0) if r > 0.004 else 1.0
        res[ix] = np.maximum(res[ix], paso(r * 1.05, r * 0.88, d) * f)
        cerca[ix] = np.maximum(cerca[ix], paso(r * 2.4, r * 0.9, d) * f)
    col = mezcla(col, C(0.232, 0.158, 0.108), cerca * 0.34)
    col = mezcla(col, mezcla(C(0.086, 0.050, 0.028), C(0.040, 0.032, 0.027), paso(-0.8, 1.0, med)), res * 0.92)
    col = np.where(es_j[..., None], cj * C(1.0, 0.90, 0.80), col)
    col = mezcla(col, C(0.090, 0.070, 0.055), rota * 0.9)
    ag, za, ta = agujas(L, 125, paso(0.004, 0.0, e) * 0.92 + 0.10 * zona + 0.02)
    col = mezcla(col, mezcla(C(0.235, 0.132, 0.058), C(0.415, 0.290, 0.150), ta), ag * 0.94)
    rug = np.where(es_j, 0.95, 0.80 - 0.10 * gasto + 0.03 * fina)
    rug = rug * (1 - res * 0.36) + 0.10 * ag
    guarda('mp_rosada', L, 1536, h + za + res * 0.00035, col, rug, suave=0.45, liso=0.0009, cielo=0.018)


def bordillo(k):
    """Bordillo de hormigón, sin juntas entre piezas (cada pieza de 1 m es malla). La textura son 6 bandas de 1/3 m y el desgaste sigue
    el desarrollo del canto que usa la geometría: v = 0 rigola … 0,15 arista … 0,32 trasera de la tapa. El tercer canal es el orden en
    que se gasta la pintura amarilla (1 = lo último que se va), que pone el sombreador con COLOR_0.a."""
    L = Lienzo(2.0, 1024 * k, 4707)
    az = L.az
    med, fina, micro = L.ruido(0.012, 0.10, 1.6), L.ruido(0.0024, 0.011, 0.5), L.ruido(0.0020, 0.005, 0.2)
    s = 1 / 3 - (L.y % (1 / 3)) + np.zeros((L.n, L.n), F)                       # metros desde la rigola, hacia arriba
    vag = 0.006 * L.ruido(0.03, 0.3, 1.8)
    arista = np.exp(-((s - 0.150 + 0.4 * vag) / 0.017) ** 2)
    cara, tapa = paso(0.148, 0.128, s) * paso(0.015, 0.035, s), paso(0.158, 0.175, s)
    gasto = L.rango(L.ruido(0.05, 0.6, 1.9) + 0.4 * med)
    # golpes de la arista: enseñan el árido
    dc = L.ruido(0.012, 0.09, 1.5) + 0.22 * fina + 1.55 * arista
    golpe = L.corte(dc, 2.35, 0.0025)
    roza = paso(0.80, 0.97, L.rango(L.ruido(0.006, 0.35, 1.4, 0.0, 9.0) + 0.9 * cara - 0.8 * tapa))       # llantas, a lo largo de la cara
    arido = np.maximum(paso(0.85, 1.6, L.ruido(0.0055, 0.014, 0.4)) * paso(0.55, 0.95, gasto + 0.25 * arista), paso(0.0, 1.1, L.ruido(0.0060, 0.015, 0.4)) * golpe)
    poro = paso(1.8, 2.5, L.ruido(0.0030, 0.010, 0.5)) * (1 - golpe)
    h = (0.0006 * med + 0.00025 * fina + 0.0010 * arido - 0.0010 * poro - golpe * (0.0042 + 0.0006 * fina) - 0.0005 * roza).astype(F)
    col = C(0.345, 0.325, 0.288) * (1 + 0.05 * med + 0.05 * fina + 0.05 * micro)[..., None]
    ca = L.rango(L.ruido(0.010, 0.024, 0.5))[..., None]
    ca = np.where(ca < 0.5, C(0.255, 0.245, 0.228), np.where(ca < 0.8, C(0.330, 0.275, 0.205), C(0.46, 0.44, 0.40)))
    col = mezcla(col, C(0.385, 0.360, 0.315) * (1 + 0.09 * fina)[..., None], golpe * 0.65)
    col = mezcla(col, ca, arido * 0.70)
    sucio = L.rango(L.ruido(0.04, 0.7, 1.8) + 0.35 * med)
    col = mezcla(col, C(0.165, 0.147, 0.123), 0.07 + 0.34 * paso(0.40, 1.0, sucio))
    pie = paso(0.050, 0.004, s + 1.6 * vag)                               # la rigola: barro, hollín y arena pegada
    col = mezcla(col, mezcla(C(0.085, 0.074, 0.062), C(0.215, 0.180, 0.134), paso(-0.3, 1.2, med)), pie * 0.80)
    col = mezcla(col, C(0.120, 0.103, 0.084), paso(0.300, 0.325, s + vag) * 0.55)
    col = mezcla(col, C(0.110, 0.094, 0.078), poro * 0.55)
    goma = roza * paso(-0.9, 0.5, fina + med)
    col = mezcla(col, C(0.062, 0.060, 0.058), goma * 0.55)
    roce = (0.42 * gasto + 0.20 * L.rango(L.ruido(0.006, 0.035, 1.2)) + 0.14 * L.rango(fina) + 0.16 * arido + 0.75 * golpe + 0.62 * arista
            + 0.34 * roza + 0.22 * pie + 0.14 * tapa * L.rango(L.ruido(0.05, 0.4, 1.9)) - 0.16 * poro)
    rug = 0.85 + 0.03 * fina - 0.06 * arido - 0.10 * goma + 0.05 * pie
    guarda('mp_bordillo', L, 1024, h, col, rug, tercero=1 - L.rango(L.difumina(roce, 0.0007)), suave=0.45, cielo=0.02)


def tierra(k):
    """Tierra arenosa clara de la medialuna: arena gruesa apisonada, china de 3 a 15 mm, costra cuarteada donde hubo charco, pisadas
    medio borradas, agujas y alguna ramita."""
    L = Lienzo(3.0, 1536 * k, 4808)
    az = L.az
    onda, bulto = L.ruido(0.25, 1.2, 2.2), L.ruido(0.04, 0.22, 2.0)
    med, fina, micro = L.ruido(0.010, 0.05, 1.4), L.ruido(0.0025, 0.012, 0.6), L.ruido(0.0018, 0.0045, 0.2)
    suelta = L.rango(L.ruido(0.10, 1.0, 1.9) + 0.3 * med)
    h = 0.0034 * onda + 0.0016 * bulto + 0.00065 * med * (0.4 + suelta) + 0.00035 * fina * (0.4 + suelta)
    # pisadas: huella ovalada con su reborde, muy gastada
    for _ in range(15):
        x, y, g, s = *az.uniform(0, 3, 2), az.uniform(0, TAU), az.uniform(0.25, 0.9)
        ix, X, Y = L.ventana(x, y, 0.22)
        u, v = X * np.cos(g) + Y * np.sin(g), -X * np.sin(g) + Y * np.cos(g)
        anc = 0.043 + 0.010 * np.tanh((u - 0.02) / 0.05)
        d = np.hypot(np.maximum(np.abs(u) - 0.10, 0), v) - anc + 0.006 * med[ix]
        hue = paso(0.010, -0.012, d)
        lab = np.exp(-((d - 0.012) / 0.010) ** 2)
        dib = 0.5 + 0.5 * np.cos(u * TAU / 0.021)
        h[ix] = h[ix] + s * (-0.0040 * hue + 0.0016 * lab + 0.0009 * hue * dib)
    # costra de charco seco
    costra = paso(0.80, 0.93, L.rango(L.ruido(0.25, 1.2, 2.2)))
    cx, cy = L.reparto(0.055, 0.42)
    r = L.reparte(np.stack([cx, cy, np.full(len(cx), 0.03), np.full(len(cx), 0.03), np.zeros(len(cx))], 1), 2.0, 2.2, 0.004 * med, 0.004 * L.ruido(0.01, 0.05, 1.4))
    cu = paso(0.0016, 0.0002, (r[1] - r[0]) / 2 + 0.0004 * fina) * costra
    h = h * (1 - 0.35 * costra) - cu * 0.0032
    base = L.difumina(h, 0.004)
    # china en dos tamaños, medio enterrada
    gama = [(0.44, 0.37, 0.275), (0.36, 0.30, 0.225), (0.52, 0.47, 0.385), (0.29, 0.255, 0.21), (0.42, 0.285, 0.185), (0.60, 0.56, 0.49), (0.225, 0.205, 0.180)]
    capas = []
    for sep, am, sg, alt, frac in ((0.0062, 0.0021, 0.32, 0.0022, 0.85), (0.021, 0.0052, 0.40, 0.0062, 0.62)):
        x, y = L.reparto(sep, 0.48)
        i, j = (x / L.px).astype(int) % L.n, (y / L.px).astype(int) % L.n
        ok = az.random(len(x)) < frac * (0.25 + 0.95 * suelta[j, i]) * (1 - 0.7 * costra[j, i])
        x, y, i, j = x[ok], y[ok], i[ok], j[ok]
        a = np.clip(az.lognormal(np.log(am), sg, len(x)), am * 0.45, am * 2.6)
        al = a * az.uniform(0.7, 1.05, len(x))
        Z, ID, Q = L.granos(x, y, a, a * az.uniform(0.6, 0.95, len(x)), az.uniform(0, TAU, len(x)), al, base[j, i] - al * az.uniform(0.25, 0.7, len(x)) + 0.02, 7, 2.6, 0.22)
        capas.append((Z - 0.02, ID, paleta(az, len(x), gama, [26, 22, 14, 12, 12, 7, 7], 0.14)))
    col = mezcla(C(0.452, 0.360, 0.243), C(0.352, 0.268, 0.172), 0.85 * L.rango(L.ruido(0.02, 1.2, 1.5) + 0.35 * med))
    col = mezcla(col, C(0.520, 0.440, 0.322), paso(0.55, 1.0, L.rango(L.ruido(0.05, 1.0, 1.8))) * 0.55)
    col = col * (1 + 0.05 * med + 0.085 * fina + 0.085 * micro)[..., None]
    col = mezcla(col, C(0.545, 0.470, 0.355), costra * 0.40)
    rug = L.cero(0.94)
    for Z, ID, cp in capas:
        g = (Z > h) & (ID >= 0)
        polvo = np.clip(0.18 + 0.5 * paso(0.0016, 0.0, Z - h), 0, 0.85)
        col = np.where(g[..., None], mezcla(cp[np.maximum(ID, 0)] * (1 + 0.05 * fina)[..., None], C(0.44, 0.355, 0.245), polvo), col)
        rug = np.where(g, 0.78, rug)
        h = np.where(g, Z, h)
    col = mezcla(col, C(0.155, 0.118, 0.078), cu * 0.75)
    ag, za, ta = agujas(L, 230, paso(0.35, 1.0, L.rango(L.ruido(0.3, 1.2, 2.0))) * 0.9 + 0.08)
    col = mezcla(col, mezcla(C(0.230, 0.140, 0.066), C(0.440, 0.325, 0.185), ta), ag * 0.92)
    h = (h + za).astype(F)
    guarda('mp_tierra', L, 1536, h, col, rug, disp=h - 0.0034 * onda, suave=0.6, liso=0.0012, cielo=0.04)


def cesped(k):
    """Césped ralo de verano: brizna a brizna, corto, con mechones verdes, paja seca y calvas de tierra arenosa."""
    L = Lienzo(2.0, 1024 * k, 5010)
    az = L.az
    onda, med, fina = L.ruido(0.2, 1.2, 2.1), L.ruido(0.010, 0.06, 1.4), L.ruido(0.0045, 0.014, 0.5)
    calva = L.rango(L.ruido(0.035, 1.1, 1.6) + 0.45 * med)                    # 1 = tierra pelada
    suelo = 0.0035 * onda + 0.0013 * med + 0.0004 * fina
    ct = mezcla(C(0.330, 0.255, 0.165), C(0.225, 0.168, 0.105), paso(-0.8, 1.2, med)) * (1 + 0.10 * fina)[..., None]
    x, y = L.reparto(0.0088, 0.5)
    i, j = (x / L.px).astype(int) % L.n, (y / L.px).astype(int) % L.n
    ok = az.random(len(x)) < 1.05 - 0.96 * paso(0.66, 1.0, calva[j, i])
    x, y, i, j = x[ok], y[ok], i[ok], j[ok]
    m = len(x)
    a, b = az.uniform(0.010, 0.028, m), az.uniform(0.0013, 0.0025, m)
    peina = 1.2 * L.ruido(0.15, 0.8, 2.0)                                  # el viento y las pisadas la tumban a corros
    alt = az.uniform(0.0, 0.020, m) * (1.15 - calva[j, i]) + 0.004
    Z, ID, Q = L.granos(x, y, a, b, az.normal(0, 0.9, m) + peina[j, i], 0.0016, alt, 0, 2.0)
    seca = L.rango(L.ruido(0.05, 1.0, 1.6) + 0.3 * med)[j, i] * 0.42 + 0.35 * calva[j, i] + 0.16 + az.normal(0, 0.22, m)
    t = az.random((m, 1)).astype(F)
    verde = C(0.098, 0.165, 0.034) * (1 - t) + C(0.185, 0.240, 0.062) * t
    paja = C(0.330, 0.265, 0.130) * (1 - t) + C(0.440, 0.375, 0.215) * t
    cb = verde + (paja - verde) * paso(0.45, 0.85, seca)[:, None].astype(F)
    cb = cb * (0.42 + 0.58 * np.clip(alt / 0.018, 0, 1))[:, None] * np.exp(az.normal(0, 0.10, m))[:, None]
    es = (ID >= 0) & (Z > suelo)
    h = np.where(es, Z, suelo).astype(F)
    col = np.where(es[..., None], cb[np.maximum(ID, 0)].astype(F), ct * 0.88)
    rug = np.where(es, 0.72, 0.95)
    guarda('mp_cesped', L, 1024, h * 0.45, col, rug, disp=L.difumina(h, 0.004), suave=1.1, cielo=0.03)


def pintura(k):
    """Pintura vial blanca sobre aglomerado: el alfa es el desgaste (0 ya no hay pintura). Se cuartea, se va antes por los altos del árido
    y la cruzan rodadas. El juego la pone como calca sobre el asfalto, y COLOR_0.a la gasta más."""
    L = Lienzo(2.0, 1024 * k, 4909)
    az = L.az
    med, fina = L.ruido(0.012, 0.10, 1.6), L.ruido(0.0022, 0.010, 0.5)
    x, y = L.reparto(0.0072, 0.46)
    a = np.clip(az.lognormal(np.log(0.0040), 0.28, len(x)), 0.0021, 0.0075)
    Z, ID, Q = L.granos(x, y, a, a * az.uniform(0.62, 0.95, len(x)), az.uniform(0, TAU, len(x)), 0.0020, az.normal(-0.0020, 0.0003, len(x)), 6, 3.0, 0.28)
    base = np.maximum(Z, -0.0016)
    alto = L.rango(L.difumina(base, 0.0007))
    cx, cy = L.reparto(0.034, 0.44)
    r = L.reparte(np.stack([cx, cy, np.full(len(cx), 0.018), np.full(len(cx), 0.018), np.zeros(len(cx))], 1), 2.0, 2.3, 0.004 * med, 0.004 * L.ruido(0.01, 0.06, 1.4))
    cuart = paso(0.0011, 0.0001, (r[1] - r[0]) / 2 + 0.0004 * fina) * paso(0.35, 0.8, L.rango(L.ruido(0.1, 0.9, 2)))
    zona = L.rango(L.ruido(0.10, 1.2, 2.0) + 0.35 * med)
    gasto = 0.52 * zona + 0.30 * alto + 0.16 * L.rango(L.ruido(0.004, 0.03, 1.0)) + 0.55 * cuart
    W = 1 - L.rango(gasto)                                              # 1 = lo último que se va
    alfa = L.rango(L.difumina(W, 0.0024))                                 # repartido por igual: COLOR_0.a es la fracción que queda
    sucio = L.rango(L.ruido(0.03, 0.8, 1.8) + 0.3 * med)
    col = C(0.66, 0.655, 0.63) * (1 + 0.025 * med + 0.03 * fina)[..., None]
    col = mezcla(col, C(0.300, 0.282, 0.252), 0.08 + 0.42 * paso(0.35, 1.0, sucio))
    goma = paso(0.72, 0.97, L.rango(L.ruido(0.03, 0.6, 1.6, 0.0, 6.0)))
    col = mezcla(col, C(0.130, 0.126, 0.122), goma * 0.40)
    col = mezcla(col, C(0.250, 0.238, 0.220), paso(0.30, 0.0, alfa) * 0.35 + cuart * 0.3)
    h = (0.8 * L.difumina(base, 0.0009) + 0.0008 * alfa + 0.0002 * med).astype(F)
    guarda('mp_pintura', L, 1024, h, col, 0.66 + 0.10 * paso(0.4, 1, sucio) + 0.03 * fina, alfa=alfa, suave=0.55, cielo=0.02)


TODO = {f'mp_{f.__name__}': f for f in (asfalto_viejo, asfalto_parche, rojo, losa, panot, rosada, bordillo, tierra, cesped, pintura)}
if __name__ == '__main__':
    principal(TODO, __doc__)
