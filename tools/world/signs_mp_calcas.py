"""Calcas de la costa (atlas mp_calcas): carteles de la revetlla inventada, papeles rotos, pegatinas, vinilos, pintadas, chorretones, óxido y suelo sucio.
Las dibuja signs_mp_dibujo.py; reparto y medidas en signs_mp.py. El alfa es la cobertura; todas las celdas se apagan antes del borde."""
import math
import random

import numpy as np

from signs_mp_dibujo import Lapiz, F, bezier, cucurucho, difumina, medusa, mueve, paso, pelota, pulso  # noqa: F401

PI = math.pi


def chorro(c, x, y, largo, ancho, s, borde=0.5):
    """Lágrima que baja de (x, y): serpentea, se afina y deja el canto más marcado que el centro."""
    az = random.Random(s)
    t = (c.y - y) / largo
    p1, p2 = az.uniform(0, 6), az.uniform(0, 6)
    eje = x + ancho * (0.40 * np.sin(t * az.uniform(1.5, 3) + p1) - 0.40 * math.sin(p1) + 0.13 * np.sin(t * az.uniform(4, 8) + p2))
    a = ancho * 0.5 * (1.05 - 0.45 * np.clip(t, 0, 1) + 0.12 * np.sin(t * 11 + p2))
    u = np.abs(c.x - eje) / np.maximum(a, 1e-4)
    den = paso(1.15, 0.75, u) * (1 - borde * 0.5) + np.exp(-((u - 0.86) / 0.17) ** 2) * borde * 0.6
    return den * paso(0, 0.02, t) * np.clip(1 - t, 0, 1) ** az.uniform(0.6, 1.3)


def salpica(c, s, n, donde, r0, r1):
    """n gotas de radio r0 a r1 metros."""
    az = random.Random(s)
    G = [(*donde(az), r0 + (r1 - r0) * az.random() ** 2.5) for _ in range(n)]
    return c.trazo(lambda d, k: [d.ellipse([(x - r) * k, (y - r) * k, (x + r) * k, (y + r) * k], fill=255) for x, y, r in G])


# ------------------------------------------------------------------------------------------------ papel
def hoja(c, margen, dib, roto=0.0, sol=0.25, giro=0.0, fondo='#f6f1e2', arruga=0.6, celo=0):
    """Una hoja pegada: el dibujo, el papel viejo y el contorno (roto: 0 entera … 1 a jirones)."""
    c.estampa(dib, fondo=fondo)
    c.r[:] = 0.85
    x, y = c.x - c.W / 2, c.y - c.H / 2
    u, v = x * math.cos(giro) + y * math.sin(giro), -x * math.sin(giro) + y * math.cos(giro)
    d = np.minimum(c.W / 2 - margen - np.abs(u), c.H / 2 - margen - np.abs(v))
    n = c.ruido(0.004, 0.05, c.s + 1, beta=1.0)
    m = paso(0, 0.0012, d + n * 0.0003)
    if roto:
        g = c.ruido(0.05, 0.35, c.s + 2, beta=1.7) + 0.10 * n
        esq = np.minimum(np.abs(u - (c.W / 2 - margen)), 9) + np.abs(v - (c.H / 2 - margen))          # la esquina de abajo, la primera
        q = g + 1.6 * np.exp(-esq / 0.10) + 0.9 * np.exp(-d / 0.02)
        falta = paso(2.35 - 2.1 * roto, 2.39 - 2.1 * roto, q)
        canto = np.clip(difumina(falta, 0.0035 * c.ppm) * 2.2, 0, 1) * (1 - falta)
        c.pinta(canto * 0.85, '#efeae0', 0.95)                       # el alma blanca del papel en el rasgón
        m = m * (1 - falta)
    c.papel(c.s + 3, sol, arruga)
    if celo:
        for sx in (-1, 1):
            for sy in (-1, 1):
                q = c.marco(c.W / 2 + sx * (c.W / 2 - margen) - 0.022, c.H / 2 + sy * (c.H / 2 - margen) - 0.008, c.W / 2 + sx * (c.W / 2 - margen) + 0.022, c.H / 2 + sy * (c.H / 2 - margen) + 0.008, 0.001)
                c.pinta(q * 0.55, '#d8c48e', 0.25)
                m = np.maximum(m, q * 0.55 * paso(0.0, 0.004, c.canto()))
    c.a = m * paso(0.0, 0.002, c.canto())
    c.z += 0.0006 * difumina(m, 1.5)


def _revetlla(D):
    """Cartel de la verbena inventada: hoguera, farolillos y cohetes."""
    W, H = D.W, D.H
    D.degradado(0, 0, W, H * 0.62, '#14163c', '#5a2a5e')
    D.degradado(0, H * 0.62, W, H, '#5a2a5e', '#1a1230')
    for _ in range(70):
        D.elipse(D.az.uniform(0, W), D.az.uniform(0, H * 0.42), D.az.uniform(0.0005, 0.0014), None, '#f5e9c0')
    for x, y, r, col in ((0.105, 0.185, 0.052, '#ffd34d'), (0.395, 0.215, 0.044, '#ff7a5c'), (0.285, 0.165, 0.026, '#8fe0ff')):      # cohetes
        for i in range(18):
            a = 2 * PI * i / 18
            r1 = r * (1 if i % 2 else 0.72)
            D.linea([(x + r * 0.22 * math.cos(a), y + r * 0.22 * math.sin(a)), (x + r1 * math.cos(a), y + r1 * math.sin(a) + 0.004)], col, 0.0019)
            D.elipse(x + r1 * math.cos(a), y + r1 * math.sin(a) + 0.004, 0.0023, None, '#fff6d8')
    D.poli([(0, H * 0.655), (W, H * 0.635), (W, H * 0.72), (0, H * 0.72)], '#24457e')                                         # mar y arena
    for i in range(5):
        D.onda(0, W, H * (0.660 + 0.012 * i), 0.0014, 0.05 + 0.01 * i, '#e8944a' if i % 2 else '#4a78b0', 0.0014, i)
    D.poli([(0, H * 0.72), (W, H * 0.705), (W, H), (0, H)], '#2a1c30')
    x0, y0 = W / 2, H * 0.755                                                                                              # la foguera
    for a in (-0.9, -0.5, 0.0, 0.5, 0.95):
        D.linea([(x0 - 0.085 * math.sin(a), y0 + 0.018), (x0 + 0.07 * math.sin(a), y0 - 0.055 * math.cos(a))], '#5a3218', 0.011)
    for col, k, s in (('#d8301c', 0.70, 0.0), ('#f2711c', 0.54, 0.7), ('#ffc22e', 0.37, 1.4), ('#fff3b8', 0.20, 2.0)):
        P = [(x0 - 0.092 * k, y0), (x0 - 0.100 * k, y0 - 0.055 * k), (x0 - 0.060 * k, y0 - 0.135 * k), (x0 - 0.045 * k, y0 - 0.085 * k), (x0 - 0.010 * k, y0 - 0.215 * k), (x0 + 0.026 * k, y0 - 0.115 * k),
             (x0 + 0.060 * k, y0 - 0.160 * k), (x0 + 0.098 * k, y0 - 0.050 * k), (x0 + 0.086 * k, y0), (x0, y0 + 0.012 * k)]
        D.poli(bezier([(a + 0.006 * math.sin(s + i), b) for i, (a, b) in enumerate(P)] + [P[0]], 10), col)
    for i in range(24):
        D.elipse(x0 + D.az.gauss(0, 0.07), y0 - D.az.uniform(0.08, 0.15), D.az.uniform(0.0008, 0.0021), None, '#ffb13c')
    for k, (ya, yb) in enumerate(((0.012, 0.055), (0.030, 0.085))):                                                         # guirnaldas de farolillos
        P = [(W * t, ya + (yb - ya) * 4 * t * (1 - t)) for t in np.linspace(0, 1, 40)]
        D.linea(P, '#e9d9b0', 0.0012)
        for i in range(3 + k * 5, 40, 7):
            x, y = P[i]
            col = ('#e8483a', '#f5c23a', '#3aa6c8', '#6cb04a', '#e87ab0')[(i + k) % 5]
            D.elipse(x, y + 0.012, 0.0088, 0.0105, col)
            for q in (-0.35, 0.35):
                D.linea([(x + 0.0088 * q, y + 0.003), (x + 0.0088 * q, y + 0.021)], '#ffffff', 0.0006)
    D.texto('Revetlla de', 'mano', 0.027, W / 2, 0.262, '#ffe9b8', maximo=0.30)
    D.texto('SANT JOAN', 'gotica', 0.049, W / 2, 0.320, '#ffffff', maximo=0.445)
    D.texto('dimecres 23 de juny · a la plaça', 'gotica', 0.0135, W / 2, 0.369, '#ffd34d', maximo=0.42)
    y = 0.578
    for h, t in (('20.00', 'Arribada de la flama i lectura del manifest'), ('21.30', 'Sopar de germanor (porteu la cadira)'), ('22.30', 'Foguera i focs de colors a la sorra'), ('23.30', 'Ball amb l’orquestra Sal i Brasa')):
        D.texto(h, 'gotica', 0.0098, 0.050, y, '#ffd34d', 'i')
        D.texto(t, 'goticaf', 0.0098, 0.118, y, '#ffffff', 'i', maximo=0.345)
        y += 0.0235
    D.caja(0, H - 0.038, W, H, '#ffd34d')
    D.texto('Coca i cava per a tothom · Verbena de San Juan · entrada lliure', 'gotica', 0.0088, W / 2, H - 0.019, '#1a1230', maximo=0.46)


def revetlla(c):
    hoja(c, 0.006, _revetlla, 0.0, 0.10, arruga=0.5, celo=1)


def revetlla_rota(c):
    hoja(c, 0.008, _revetlla, 0.62, 0.34, 0.012, arruga=1.0)


def _havaneres(D):
    W, H = D.W, D.H
    D.degradado(0, 0, W, H, '#f7e3b2', '#f2a65a')
    D.elipse(W / 2, 0.245, 0.105, None, '#e2572e')
    for i, col in enumerate(('#2b6f8e', '#1f5876', '#17435c')):
        D.poli([(0, 0.275 + 0.030 * i)] + [(x, 0.275 + 0.030 * i + 0.0075 * math.sin(x * 42 + i * 1.8)) for x in np.linspace(0, W, 60)] + [(W, 0.40), (0, 0.40)], col)
    D.poli([(0.135, 0.275), (0.290, 0.275), (0.265, 0.306), (0.158, 0.306)], '#3a1d14')
    D.linea([(0.212, 0.275), (0.212, 0.150)], '#3a1d14', 0.004)
    D.poli([(0.206, 0.150), (0.206, 0.262), (0.140, 0.262)], '#fbf4e0')
    D.poli([(0.218, 0.165), (0.218, 0.262), (0.275, 0.262)], '#fbf4e0')
    D.caja(0, 0.385, W, H, '#17435c')
    D.texto('Cantada', 'mano', 0.026, W / 2, 0.050, '#17435c')
    D.texto('D’HAVANERES', 'gotica', 0.036, W / 2, 0.104, '#a3301c', maximo=0.37)
    D.texto('i rom cremat', 'mano', 0.020, W / 2, 0.420, '#f7e3b2')
    for i, t in enumerate(('Dissabte 17 de juliol · 22 h', 'Passeig, davant del mar', 'Grup Mar de Fons Quiet')):
        D.texto(t, 'goticaf', 0.0115, W / 2, 0.465 + i * 0.030, '#ffffff', maximo=0.35)


def havaneres(c):
    hoja(c, 0.006, _havaneres, 0.30, 0.42, -0.010, arruga=0.9)


def _correfoc(D):
    W, H = D.W, D.H
    D.caja(0, 0, W, H, '#c41f1a')
    for i in range(22):
        a = 2 * PI * i / 22
        D.poli([(W / 2, 0.255), (W / 2 + 0.5 * math.cos(a), 0.255 + 0.5 * math.sin(a)), (W / 2 + 0.5 * math.cos(a + 0.14), 0.255 + 0.5 * math.sin(a + 0.14))], '#e2401f')
    x, y = W / 2, 0.275                                               # diable
    n = '#160f12'
    D.poli(bezier([(x - 0.062, y - 0.060), (x - 0.085, y - 0.120), (x - 0.060, y - 0.150), (x - 0.056, y - 0.105), (x - 0.030, y - 0.090), (x + 0.030, y - 0.090), (x + 0.056, y - 0.105), (x + 0.060, y - 0.150), (x + 0.085, y - 0.120),
                   (x + 0.062, y - 0.060), (x + 0.066, y + 0.010), (x + 0.030, y + 0.060), (x, y + 0.090), (x - 0.030, y + 0.060), (x - 0.066, y + 0.010), (x - 0.062, y - 0.060)], 8), n)
    for s in (-1, 1):
        D.poli([(x + s * 0.012, y - 0.022), (x + s * 0.048, y - 0.042), (x + s * 0.042, y - 0.012)], '#ffd34d')
        D.linea(bezier([(x + s * 0.004, y + 0.022), (x + s * 0.026, y + 0.030), (x + s * 0.044, y + 0.014)], 8), '#ffd34d', 0.0045)
    for s, L in ((-1, 0.17), (1, 0.17)):                              # forca y chispas
        D.linea([(x + s * 0.135, y + 0.125), (x + s * 0.100, y - 0.125)], n, 0.007)
        for q in (-0.022, 0, 0.022):
            D.linea([(x + s * 0.100 + q, y - 0.125), (x + s * 0.097 + q, y - 0.158)], n, 0.005)
        for i in range(16):
            a = D.az.uniform(0, 2 * PI)
            r = D.az.uniform(0.02, 0.05)
            D.linea([(x + s * 0.097 + 0.010 * math.cos(a), y - 0.165 + 0.010 * math.sin(a)), (x + s * 0.097 + r * math.cos(a), y - 0.165 + r * math.sin(a))], '#ffd34d', 0.0018)
    D.texto('CORREFOC', 'gotica', 0.046, W / 2, 0.050, '#ffffff', maximo=0.37)
    D.texto('Colla dels Brasers', 'mano', 0.020, W / 2, 0.425, '#ffd34d', maximo=0.34)
    for i, t in enumerate(('Roba de cotó, barret i ulleres', 'Festa major · 11 de setembre, 22 h')):
        D.texto(t, 'goticaf', 0.0110, W / 2, 0.470 + i * 0.030, '#ffffff', maximo=0.36)


def correfoc(c):
    hoja(c, 0.006, _correfoc, 0.18, 0.30, 0.018, arruga=0.8)


def restes(c):
    """Lo que queda de años de pegar carteles: capas de cola y tiras."""
    n = c.ruido(0.03, 0.25, c.s, beta=1.5)
    f = c.ruido(0.003, 0.03, c.s + 1, beta=0.8)
    e = paso(0.0, 0.05, c.canto())
    c.echa(paso(-0.3, 1.2, n + 0.2 * f) * 0.55 * e, '#b7ab93', 0.8)
    for i, (col, x, y, w, h, g) in enumerate((('#e4dcc6', 0.17, 0.14, 0.11, 0.09, 0.06), ('#a83a2c', 0.40, 0.17, 0.13, 0.12, -0.05), ('#dfe3e0', 0.30, 0.30, 0.17, 0.08, 0.03), ('#29506e', 0.14, 0.31, 0.09, 0.07, -0.08), ('#e8d9a8', 0.47, 0.32, 0.07, 0.06, 0.10))):
        u, v = c.x - x, c.y - y
        u, v = u * math.cos(g) + v * math.sin(g), -u * math.sin(g) + v * math.cos(g)
        d = np.minimum(w - np.abs(u), h - np.abs(v))
        q = c.ruido(0.02, 0.14, c.s + 10 + i, beta=1.4) + 0.15 * f
        m = paso(0, 0.0012, d) * paso(0.15, 0.19, q + 0.4)
        c.echa(np.clip(difumina(m, 0.003 * c.ppm) * 1.8, 0, 1) * paso(0, 0.0012, d) * 0.9 * e, '#efeadd', 0.95)
        c.echa(m * e, col, 0.9, sube=0.0005)
    c.papel(c.s + 30, 0.35, 0.8)
    c.a *= paso(0, 0.004, c.canto())


def _full(D, a, b, L, col):
    D.texto(a, 'sans', 0.017, D.W / 2, 0.030, col, maximo=0.18)
    D.texto(b, 'sansn', 0.0085, D.W / 2, 0.054, '#222', maximo=0.18) if b else None
    y = 0.080
    for t in L:
        D.texto(t, 'sansn', 0.0072, D.W / 2, y, '#26262a', maximo=0.18)
        y += 0.0165


def full_a(c):
    def dib(D):
        _full(D, 'GAT PERDUT', 'atén per «Bigoti»', (), '#b3261f')
        x, y = D.W / 2, 0.145                                          # dibujo del gato, no foto
        g = '#6a625c'
        D.elipse(x, y + 0.040, 0.034, 0.045, g)
        D.elipse(x, y - 0.018, 0.029, 0.025, g)
        for s in (-1, 1):
            D.poli([(x + s * 0.027, y - 0.026), (x + s * 0.025, y - 0.056), (x + s * 0.008, y - 0.040)], g)
            D.elipse(x + s * 0.011, y - 0.022, 0.0052, 0.0062, '#c8d84a')
            D.elipse(x + s * 0.011, y - 0.022, 0.0016, 0.0056, '#111')
            for k in (-0.002, 0.002):
                D.linea([(x + s * 0.008, y - 0.010 + k), (x + s * 0.034, y - 0.012 + 3 * k)], '#e8e4dc', 0.0008)
        D.poli([(x - 0.003, y - 0.014), (x + 0.003, y - 0.014), (x, y - 0.010)], '#e8a0a0')
        for i, t in enumerate(('Es va espantar amb els petards.', 'Si el veieu, aviseu al bazar.', 'Gratificació: una sípia sencera')):
            D.texto(t, 'sansn', 0.0074, D.W / 2, 0.247 + i * 0.0155, '#26262a', maximo=0.19)
    hoja(c, 0.004, dib, 0.10, 0.18, -0.02, '#fbfaf6', 0.7, celo=1)


def full_b(c):
    hoja(c, 0.004, lambda D: _full(D, 'PLATGES NETES', 'recollida popular', ('', 'Diumenge 20, a les 9 del matí', 'Punt de trobada: la plaça', 'Porteu guants i aigua', '', 'Domingo 20 a las 9', 'Quedamos en la plaza', '', 'Al final, vermut'), '#1c6fb4'), 0.25, 0.30, 0.015, '#d9f0c8', 0.8)


def adhesius(c):
    """Pegatinas sueltas de farola: redondas, cuadradas, medio arrancadas."""
    def pega(m, dib, rasca):
        c0, r0 = c.c.copy(), c.a.copy()
        c.c[:] = 1
        c.estampa(dib, fondo='#ffffff')
        n = c.ruido(0.004, 0.06, c.s + int(rasca * 1000), beta=1.0)
        q = m * (1 - paso(2.0 - 1.6 * rasca, 2.15 - 1.6 * rasca, n))
        d = c.c
        c.c, c.a = c0, r0
        c.echa(m * 0.8, '#e9e5da', 0.7)
        c.echa(q, d, 0.4, sube=0.0002)
    pega(c.redondo(0.070, 0.070, 0.055), lambda D: (D.elipse(0.07, 0.07, 0.06, None, '#1c1c22'), D.elipse(0.07, 0.07, 0.049, None, '#f5c417'), D.texto('SALITRE', 'gotica', 0.013, 0.07, 0.062, '#1c1c22', maximo=0.08), D.texto('surf club', 'mano', 0.011, 0.07, 0.086, '#1c1c22')), 0.25)
    pega(c.marco(0.140, 0.022, 0.250, 0.092, 0.004), lambda D: (D.caja(0.13, 0.01, 0.26, 0.10, '#e8483a'), D.texto('MENYS', 'estrecha', 0.021, 0.195, 0.043, '#ffffff'), D.texto('COTXES', 'estrecha', 0.021, 0.195, 0.071, '#ffffff')), 0.5)
    pega(c.redondo(0.330, 0.075, 0.047), lambda D: (D.elipse(0.33, 0.075, 0.05, None, '#2f9fd6'), medusa(D, 0.33, 0.070, 0.022)), 0.1)
    pega(c.marco(0.030, 0.150, 0.160, 0.240, 0.010), lambda D: (D.caja(0.02, 0.14, 0.17, 0.25, '#f4f1e6'), cucurucho(D, 0.055, 0.232, 0.075, ('#f7a6b8',)), D.texto('SAL', 'gotica', 0.020, 0.115, 0.180, '#17427f'), D.texto('I BRASA', 'gotica', 0.014, 0.115, 0.212, '#c8302c')), 0.35)
    pega(c.marco(0.200, 0.140, 0.390, 0.200, 0.002), lambda D: (D.caja(0.19, 0.13, 0.40, 0.21, '#2c7d46'), D.texto('LA PLAÇA ÉS NOSTRA', 'estrecha', 0.017, 0.295, 0.170, '#ffffff', maximo=0.17)), 0.55)
    pega(c.redondo(0.250, 0.238, 0.026), lambda D: (D.elipse(0.25, 0.238, 0.03, None, '#ffffff'), D.elipse(0.25, 0.238, 0.022, None, '#c8302c'), D.elipse(0.25, 0.238, 0.012, None, '#ffffff')), 0.2)
    pega(c.marco(0.310, 0.220, 0.395, 0.262, 0.002), lambda D: (D.caja(0.30, 0.21, 0.40, 0.27, '#ffffff'), D.texto('PA I PLATJA', 'maquina', 0.010, 0.352, 0.241, '#1a1a1a')), 0.45)
    c.papel(c.s + 9, 0.22, 0.25)
    c.a *= paso(0, 0.004, c.canto())


# ------------------------------------------------------------------------------------------------ vinilos y pintadas
def vinilo(c, L, color='#f2f2ee', gasta=0.12):
    f = paso(1.9 - gasta * 4, 2.2 - gasta * 4, c.ruido(0.002, 0.04, c.s, beta=0.7))
    for t, letra, al, x, y, an in L:
        c.echa(c.letras(t, letra, al, x, y, maximo=an) * (1 - f), color, 0.35)


def vinil_horari(c):
    vinilo(c, [('horari', 'mano', 0.030, 0.18, 0.040, 0.3), ('dimarts a dissabte', 'goticaf', 0.0145, 0.18, 0.115, 0.33), ('10 – 14 h', 'gotica', 0.020, 0.18, 0.155, 0.3), ('17 – 21 h', 'gotica', 0.020, 0.18, 0.200, 0.3),
               ('a l’estiu, també diumenges', 'goticaf', 0.0125, 0.18, 0.260, 0.33), ('no deixem entrar gelats', 'goticaf', 0.0095, 0.18, 0.330, 0.3), ('(els gossos, sí)', 'goticaf', 0.0095, 0.18, 0.358, 0.3)])


def vinil_rebaixes(c):
    m = c.marco(0.01, 0.01, c.W - 0.01, c.H - 0.01, 0.006)
    c.echa(m, '#c8302c', 0.35)
    q = c.letras('REBAIXES', 'gotica', 0.175, 0.53, 0.165, maximo=0.92)
    c.pinta(q, '#ffffff')
    c.pinta(c.letras('REBAJAS', 'goticaf', 0.050, 0.53, 0.330, sep=0.5, maximo=0.8), '#ffffff')
    c.pinta(c.redondo(1.26, c.H / 2, 0.165), '#ffffff')
    c.pinta(c.letras('−50%', 'gotica', 0.095, 1.26, c.H / 2, maximo=0.28, giro=10), '#c8302c')
    f = paso(2.0, 2.2, c.ruido(0.004, 0.05, c.s, beta=0.9))
    c.a *= 1 - f * 0.9


def vinil_salabror(c):
    vinilo(c, [('salabror', 'hilo', 0.075, c.W / 2, 0.085, 0.72), ('roba de lli i de cotó', 'goticaf', 0.018, c.W / 2, 0.180, 0.6)], '#2a2a2c', 0.05)


def pintada(c, P, color, an, gotas=()):
    """Trazo de spray: núcleo tapado, borde pulverizado y chorretones."""
    m = c.trazo(lambda d, k: [d.line([(a * k, b * k) for a, b in L], fill=255, width=int(an * k), joint='curve') for L in P] + [d.ellipse([(a - an / 2) * k, (b - an / 2) * k, (a + an / 2) * k, (b + an / 2) * k], fill=255) for L in P for a, b in (L[0], L[-1])])
    s = difumina(m, an * 0.22 * c.ppm)
    g = c.ruido(0.0015, 0.006, c.s + 5, beta=0.1)
    d = np.maximum(np.clip(s * 1.6 - 0.25, 0, 1), paso(0.2, 1.6, g + 6.5 * difumina(m, an * 0.7 * c.ppm) - 3.4) * 0.7)
    for x, y, L in gotas:
        d = np.maximum(d, chorro(c, x, y, L, an * 0.30, c.s + int(x * 1000), 0.0))
    c.echa(d * (0.90 + 0.06 * c.ruido(0.05, 0.4, c.s)) * paso(0, 0.02, c.canto()), color, 0.6)


def pintada_a(c):
    """Una ola que muerde un sol: firma sin letras."""
    P = [bezier([(0.10, 0.50), (0.30, 0.22), (0.55, 0.13), (0.78, 0.22), (0.80, 0.36), (0.68, 0.42), (0.60, 0.35)], 12), bezier([(0.10, 0.50), (0.32, 0.56), (0.60, 0.60), (0.95, 0.52), (1.20, 0.60), (1.50, 0.54)], 12),
         [(1.10 + 0.13 * math.cos(t), 0.27 + 0.13 * math.sin(t)) for t in np.linspace(0, 2 * PI, 30)]]
    P += [[(1.10 + 0.17 * math.cos(a), 0.27 + 0.17 * math.sin(a)), (1.10 + 0.22 * math.cos(a), 0.27 + 0.22 * math.sin(a))] for a in np.linspace(0.3, 2 * PI, 9)[:-1]]
    pintada(c, P, '#1d6f8a', 0.030, ((0.55, 0.60, 0.10), (0.79, 0.34, 0.16), (1.20, 0.60, 0.09)))


def pintada_b(c):
    P = [bezier([(0.12, 0.42), (0.20, 0.14), (0.28, 0.42), (0.36, 0.14), (0.44, 0.42)], 10), bezier([(0.70, 0.18), (0.55, 0.16), (0.55, 0.42), (0.74, 0.40), (0.72, 0.28), (0.62, 0.29)], 10), [(0.10, 0.50), (0.86, 0.47)], [(0.80, 0.14), (0.90, 0.24)], [(0.90, 0.14), (0.80, 0.24)]]
    pintada(c, P, '#1b1b1f', 0.020, ((0.40, 0.49, 0.05), (0.62, 0.42, 0.06)))


# ------------------------------------------------------------------------------------------------ agua, sol y óxido
def _chorreo(c, bocas, largo, negro=0.6):
    """Cortina de suciedad bajo una cornisa: velo continuo arriba, hilos sueltos y mechones negros."""
    az = random.Random(c.s)
    v = c.ruido(0.010, 0.14, c.s + 1, est=16, ang=PI / 2, beta=0.7)
    n = c.ruido(0.06, 0.9, c.s + 2, beta=1.3)
    lar = largo * (0.45 + 0.55 * paso(-1.4, 1.6, c.ruido(0.10, 1.2, c.s + 3, est=0.2, ang=0)))
    velo = np.clip(1 - c.y / np.maximum(0.10 + 0.40 * paso(-1.2, 1.6, n), 0.02), 0, 1) ** 1.3
    cort = np.clip(1 - c.y / lar, 0, 1) ** 1.2 * paso(-0.6, 1.9, v + 0.5 * n)
    hil = np.zeros_like(c.x)
    for i in range(bocas):
        x = az.uniform(0.05, c.W - 0.05)
        hil = np.maximum(hil, chorro(c, x, -0.02, largo * az.uniform(0.3, 1.0), az.uniform(0.012, 0.05), az.randrange(1 << 30), 0.35) * az.uniform(0.35, 1))
    e = paso(0.0, 0.18, np.minimum(c.x, c.W - c.x)) * paso(0.0, 0.10, c.H - c.y)
    c.echa(np.clip(0.42 * velo + 0.52 * cort, 0, 1) * 0.62 * e, '#7d7362', 0.96)
    c.echa(np.clip(difumina(hil, 1.4) * negro + 0.30 * velo ** 3 * paso(0, 1.5, v), 0, 1) * e, '#4a443a', 0.96)


def xorro_a(c):
    _chorreo(c, 26, 0.85)


def xorro_b(c):
    _chorreo(c, 15, 0.62, 0.45)


def xorro_ampit(c):
    _chorreo(c, 9, 0.55)


def xorro_baixant(c):
    az = random.Random(c.s)
    v = c.ruido(0.01, 0.12, c.s, est=9, ang=PI / 2)
    m = np.zeros_like(c.x)
    for _ in range(5):
        m = np.maximum(m, chorro(c, c.W / 2 + az.gauss(0, 0.05), -0.02, c.H * az.uniform(0.6, 1.0), az.uniform(0.03, 0.09), az.randrange(1 << 30), 0.4))
    e = paso(0, 0.06, np.minimum(c.x, c.W - c.x)) * paso(0, 0.12, c.H - c.y)
    c.echa(np.exp(-((c.x - c.W / 2) / 0.09) ** 2) * np.clip(1 - c.y / c.H, 0, 1) * (0.45 + 0.12 * v) * e, '#6f6a55', 0.95)
    c.echa(m * 0.7 * e, '#4a4a36', 0.9)


def _oxido(c, bocas, largo):
    az = random.Random(c.s)
    v = c.ruido(0.004, 0.05, c.s + 1, est=8, ang=PI / 2, beta=0.8)
    e = paso(0, 0.02, np.minimum(c.x, c.W - c.x)) * paso(0, 0.04, c.H - c.y)
    m = np.zeros_like(c.x)
    for x, w, L in bocas:
        for _ in range(4):
            m = np.maximum(m, chorro(c, x + az.gauss(0, w * 0.35), 0.0, L * az.uniform(0.45, 1.0) * largo, w * az.uniform(0.35, 0.9), az.randrange(1 << 30), 0.4) * az.uniform(0.5, 1))
        c.echa(np.exp(-((c.x - x) / (w * 1.1)) ** 2) * np.clip(1 - c.y / (L * largo * 0.8), 0, 1) ** 1.4 * (0.42 + 0.1 * v) * e, '#b0703a', 0.95)
    c.echa(np.clip(m * (0.75 + 0.15 * v), 0, 1) * e, '#8a4a20', 0.93)
    c.echa(np.clip(m * 1.3 - 0.75, 0, 1) * paso(0.10, 0.0, c.y) * e, '#4e2712', 0.9)


def ovell_a(c):
    _oxido(c, ((0.10, 0.030, 0.9), (0.21, 0.045, 1.0)), 0.44)


def ovell_b(c):
    _oxido(c, ((0.085, 0.022, 1.0),), 0.30)


def ovell_linia(c):
    az = random.Random(c.s)
    _oxido(c, [(az.uniform(0.08, 1.32), az.uniform(0.012, 0.035), az.uniform(0.3, 1.0)) for _ in range(13)], 0.22)
    b = paso(0.016, 0.0, c.y + 0.006 * c.ruido(0.01, 0.1, c.s + 8)) * paso(0, 0.06, np.minimum(c.x, c.W - c.x))
    c.echa(b * 0.8, '#7a3f1c', 0.93)


def humitat(c):
    """Humedad que sube del suelo: cerco de sales arriba, pared oscurecida y algún desconchón. El canto de abajo es el suelo."""
    n = c.ruido(0.10, 0.9, c.s, beta=1.5)
    f = c.ruido(0.008, 0.09, c.s + 1, beta=1.0)
    y = c.H - c.y
    h = 0.24 + 0.075 * n + 0.015 * f
    e = paso(0, 0.16, np.minimum(c.x, c.W - c.x)) * paso(0.0, 0.03, c.y)
    m = paso(0.10, -0.02, y - h)
    c.echa(m * (0.34 + 0.16 * paso(0.25, 0.0, y)) * e, '#6b5f4c', 0.92)
    c.echa(np.exp(-((y - h) / 0.018) ** 2) * paso(-1.2, 0.8, f) * 0.55 * e, '#d8d2c4', 0.97)
    c.echa(paso(0.10, 0.0, y + 0.02 * f) * 0.50 * e, '#3f3a2c', 0.95)
    c.echa(paso(1.3, 2.2, f + 1.0 * paso(0.16, 0.0, y)) * 0.6 * e * m, '#4c5230', 0.95)


def esquitx(c):
    """Salpicadura de la lluvia en el zócalo: gotas de tierra, más espesas abajo."""
    y = c.H - c.y
    n = c.ruido(0.05, 0.5, c.s)
    e = paso(0, 0.12, np.minimum(c.x, c.W - c.x))
    g = salpica(c, c.s, 1500, lambda a: (a.uniform(0, c.W), c.H - abs(a.gauss(0, 0.075))), 0.0008, 0.0050)
    c.echa(paso(0.11, 0.0, y + 0.02 * n) * 0.42 * e, '#7a6650', 0.97)
    c.echa(g * 0.55 * e, '#6a543c', 0.97)


def aire_negre(c):
    """Lo que deja en la pared la salida de un aparato de aire: halo oscuro y goteo."""
    az = random.Random(c.s)
    n = c.ruido(0.03, 0.4, c.s)
    r = np.hypot((c.x - c.W / 2) / 0.30, (c.y - 0.24) / 0.22)
    c.echa(paso(1.05, 0.2, r + 0.14 * n) * 0.38, '#5a554a', 0.95)
    m = np.zeros_like(c.x)
    for x, L in ((0.26, 0.60), (0.37, 0.50), (0.45, 0.34)):
        m = np.maximum(m, chorro(c, x, 0.22, L, 0.035, az.randrange(1 << 30), 0.4))
    c.echa(m * 0.65 * paso(0, 0.05, c.canto()), '#474836', 0.9)


def esquerda_a(c):
    az = random.Random(c.s)
    def camino(x, y, a, L, t):
        P, g = [(x, y)], a
        for _ in range(int(L / 0.014)):
            g += az.gauss(0, t)
            g += (a - g) * 0.12
            x, y = x + math.cos(g) * 0.014, y + math.sin(g) * 0.014
            P.append((x, y))
        return P
    P = camino(0.05, 0.13, 0.12, 1.12, 0.34)
    R = [(P, 1.0)] + [(camino(*P[i], az.choice((-1, 1)) * az.uniform(0.5, 1.1), az.uniform(0.06, 0.16), 0.36), 0.55) for i in (12, 26, 41, 55, 66)]
    def f(d, k):
        for Q, w in R:
            n = len(Q)
            for i in range(n - 1):
                g = 0.0030 * w * min(1, 4 * (i + 1) / n + 0.15, 3 * (n - i) / n) * (0.65 + 0.7 * abs(math.sin(i * 2.4)))
                d.line([(Q[i][0] * k, Q[i][1] * k), (Q[i + 1][0] * k, Q[i + 1][1] * k)], fill=int(255 * min(1, g * k)), width=max(1, int(round(g * k))))
    m = pulso(c.trazo(f, 4), 0.8, 10, c.s + 1)
    c.echa(np.clip(difumina(m, 0.006 * c.ppm) * 1.7, 0, 1) * 0.30, '#7d7364', 0.95)
    c.echa(np.clip(m * 1.35, 0, 1) * 0.92, '#3f3931', 0.98)
    c.z -= difumina(m, 0.7) * 0.0025


def escrostonat(c):
    """Desconchón del enfoscado: mortero pardo a la vista con el canto levantado."""
    az = random.Random(c.s)
    d = np.full_like(c.x, 9.0)
    wx, wy = c.ruido(0.05, 0.3, c.s + 1, beta=1.7) * 0.022, c.ruido(0.05, 0.3, c.s + 2, beta=1.7) * 0.022
    for i in range(7):
        a, q, k = az.uniform(0, 6.28), 0 if i == 0 else az.uniform(0.05, 0.11), 0.10 if i == 0 else az.uniform(0.04, 0.08)
        d = np.minimum(d, np.hypot(c.x + wx - c.W / 2 - q * math.cos(a), c.y + wy - c.H / 2 - q * math.sin(a)) / k)
    f, n = c.ruido(0.002, 0.03, c.s + 3, beta=0.7), c.ruido(0.03, 0.3, c.s + 4)
    d = d + 0.05 * f
    m = paso(1.02, 0.98, d) * paso(0.004, 0.012, c.canto())
    c.echa(paso(1.5, 1.0, d) * (1 - m) * 0.25 * paso(0, 0.04, c.canto()), '#9a8f7e', 0.95)
    c.echa(paso(1.06, 1.0, d) * (1 - m) * 0.6, '#d8d2c6', 0.95, sube=0.0012)
    c.echa(m, '#968a7a', 0.97)
    c.tine(m * paso(-1.5, 1.8, f + n) * 0.5, 0.72)
    c.pinta(salpica(c, c.s + 5, 320, lambda a: (a.uniform(0, c.W), a.uniform(0, c.H)), 0.0010, 0.0045) * m * 0.7, '#5f584e', 0.9)
    c.tine(np.clip(difumina(m, 4) - mueve(difumina(m, 4), 0, -0.006 * c.ppm), 0, 1) * m, 0.45)
    c.z += m * (-0.004 + 0.0003 * f)


def fregat(c):
    """Roces negros de zapatos y cajas, para rodapiés y pilares."""
    az = random.Random(c.s)
    m = np.zeros_like(c.x)
    for _ in range(26):
        x, y, L, g = az.uniform(0.06, c.W - 0.06), c.H * az.betavariate(2.2, 2.0), az.uniform(0.03, 0.16), az.gauss(0, 0.25)
        u, v = (c.x - x) * math.cos(g) + (c.y - y) * math.sin(g), -(c.x - x) * math.sin(g) + (c.y - y) * math.cos(g)
        m = np.maximum(m, np.exp(-(v / az.uniform(0.0012, 0.0045)) ** 2) * paso(L / 2, L / 3, np.abs(u)) * az.uniform(0.3, 1))
    m *= paso(-1.6, 0.6, c.ruido(0.002, 0.02, c.s + 1, beta=0.4)) * paso(0, 0.03, c.canto())
    c.echa(m * 0.75, '#2c2926', 0.7)


def vidre_brut(c):
    """Cristal de escaparate: huellas, churretes de limpiar mal y polvo en las esquinas."""
    az = random.Random(c.s)
    a = c.ruido(0.01, 0.25, c.s, est=9, ang=0.5, beta=0.9)
    e = paso(0, 0.05, c.canto())
    m = paso(0.3, 2.4, a) * 0.16
    for _ in range(9):
        x, y, r = az.uniform(0.1, c.W - 0.1), az.uniform(0.15, c.H - 0.1), az.uniform(0.008, 0.012)
        for k in range(4):
            q = np.hypot((c.x - x - k * 0.021) / r, (c.y - y + 0.010 * math.sin(k * 1.3)) / (r * 1.35))
            m = np.maximum(m, paso(1.0, 0.7, q) * (0.35 + 0.25 * np.sin(q * 26)))
    c.echa(m * e, '#d8d6cf', 0.75)


# ------------------------------------------------------------------------------------------------ suelo
def _grasa(c, r, fuerza):
    n = c.ruido(0.02, 0.35, c.s, beta=1.6)
    f = c.ruido(0.003, 0.03, c.s + 1, beta=0.6)
    d = np.hypot(c.x - c.W / 2, c.y - c.H / 2) / r + 0.20 * n
    c.echa(paso(1.15, 0.35, d + 0.05 * f) * fuerza * paso(0, 0.05, c.canto()), '#3a332b', 0.55)
    c.echa(salpica(c, c.s + 2, 26, lambda a: (c.W / 2 + a.gauss(0, r * 0.55), c.H / 2 + a.gauss(0, r * 0.55)), 0.002, 0.010) * 0.5 * paso(0, 0.02, c.canto()), '#2e2822', 0.5)


def greix_a(c):
    _grasa(c, 0.21, 0.55)


def greix_b(c):
    _grasa(c, 0.15, 0.42)


def xiclets(c):
    """Chicles de años: discos negros pisados y alguno más nuevo."""
    az = random.Random(c.s)
    P = []
    for i in range(26):
        x, y, r = az.uniform(0.04, 0.76), az.uniform(0.04, 0.76), az.uniform(0.007, 0.014)
        if any(math.hypot(x - a, y - b) < r + q for a, b, q in P):
            continue
        P.append((x, y, r))
        d = np.hypot((c.x - x) * az.uniform(0.85, 1.15), c.y - y) + c.ruido(0.01, 0.05, c.s + i, beta=1.5) * 0.0012
        m = paso(r, r - 0.0012, d)
        c.echa(m * 0.85, az.choice(('#2f2c28', '#3a3631', '#2a2724', '#8a6f6c')), 0.5, sube=0.0008)


def burilles(c):
    az = random.Random(c.s)
    for i in range(9):
        x, y, g, L = az.uniform(0.05, 0.45), az.uniform(0.05, 0.45), az.uniform(0, PI), az.uniform(0.020, 0.030)
        u, v = (c.x - x) * math.cos(g) + (c.y - y) * math.sin(g), -(c.x - x) * math.sin(g) + (c.y - y) * math.cos(g)
        m = paso(0.0006, -0.0006, np.maximum(np.abs(u) - L / 2, np.abs(v) - 0.0038))
        c.echa(np.clip(mueve(difumina(m, 3), 2.5, -2.5), 0, 1) * 0.5, '#1d1812', 0.95)
        c.echa(m, '#e9e4d8', 0.8, sube=0.002)
        c.pinta(m * paso(L * 0.06, L * 0.02, -u + L * 0.05), '#c98a4a', 0.8)
        c.pinta(m * paso(L * 0.46, L * 0.49, -u) * 1.0, '#3a332c', 0.9)
        c.tine(m * paso(0.0015, 0.0038, v) * 0.5, 0.55)


def gelat_caigut(c):
    """Bola de helado derretida en el suelo."""
    n = c.ruido(0.02, 0.15, c.s, beta=1.7)
    d = np.hypot(c.x - 0.13, c.y - 0.13) / 0.075 + 0.22 * n
    m = paso(1.05, 0.95, d)
    c.echa(paso(1.35, 1.0, d) * 0.35, '#8a6a5a', 0.4)
    c.echa(m * 0.95, '#efa9ba', 0.25, sube=0.002)
    c.pinta(m * paso(0.55, 0.25, d), '#f7c4cf', 0.2)
    c.z += m * 0.003 * np.clip(1 - d, 0, 1)


def pinassa(c):
    """Agujas de pino barridas por el viento contra un rincón (canto de abajo)."""
    az = random.Random(c.s)
    for q, col in enumerate(('#7a5a34', '#93703f', '#5e4526', '#a88350')):
        L = []
        for _ in range(230):
            x, y = az.uniform(0.02, c.W - 0.02), c.H - 0.012 - abs(az.gauss(0, 0.10))
            g, l = az.gauss(0, 0.6) + (0 if az.random() < 0.7 else PI / 2), az.uniform(0.05, 0.10)
            L.append(((x, y), (x + l * math.cos(g), y + l * math.sin(g))))
        m = c.trazo(lambda d, k: [d.line([(a * k, b * k), (e * k, f * k)], fill=255, width=max(1, int(0.0016 * k))) for (a, b), (e, f) in L])
        c.echa(np.clip(mueve(difumina(m, 1.2), 1.5, -1.5) * 0.45, 0, 1), '#1d1812', 0.95)
        c.echa(m, col, 0.85, sube=0.0015)
    c.echa(paso(0.10, 0.0, c.H - c.y + 0.03 * c.ruido(0.03, 0.3, c.s)) * 0.35, '#7a6650', 0.97)
    c.a *= paso(0, 0.02, np.minimum(np.minimum(c.x, c.W - c.x), c.y))


def cinta_groga(c):
    """Banda antideslizante gastada del canto de los escalones."""
    f = c.ruido(0.003, 0.05, c.s, beta=0.8)
    n = c.ruido(0.05, 0.5, c.s + 1)
    m = c.marco(0.01, 0.022, c.W - 0.01, c.H - 0.022, 0.002)
    c.echa(m * (1 - paso(0.2, 1.1, 0.7 * f + 0.9 * n - 0.1)) * 0.9, '#c9a227', 0.9)
    c.tine(m * paso(-0.5, 1.5, f) * 0.4, 0.6)


# ------------------------------------------------------------------------------------------------ restos sueltos de la calle
def _fulla(x, y, r, g, az):
    """Contorno de una hoja de plátano seca: palma ancha de cinco lóbulos con dientes, algo encogida, y sus nervios."""
    lob = [(-2.05 * az.uniform(.92, 1.08), .60), (-1.02, .84), (0.0, 1.0), (1.02, .86), (2.05 * az.uniform(.92, 1.08), .58)]
    lob = [(a, k * az.uniform(.80, 1.08)) for a, k in lob]
    e, rizo, n = az.uniform(.50, 1.0), az.uniform(-.35, .35), 56      # vista de canto y enroscada: ninguna queda plana al secarse
    f = lambda a, k: (x + r * k * (math.cos(a + rizo * k) * math.cos(g) - math.sin(a + rizo * k) * e * math.sin(g)), y + r * k * (math.cos(a + rizo * k) * math.sin(g) + math.sin(a + rizo * k) * e * math.cos(g)))  # noqa: E731
    P = []
    for i in range(n):
        a = -PI + 2 * PI * i / n
        k = .46 + max(.54 * q * math.exp(-((a - b) / .40) ** 2) for b, q in lob) * (1 if i % 2 else .86)
        k = min(k, .30 + .55 * (PI - abs(a)))                                  # la muesca del rabillo
        P.append(f(a, k * (1 + .05 * math.sin(a * 9 + g))))
    return P, [(f(a, .84 * k), f(PI, .10)) for a, k in lob] + [(f(PI, .10), f(PI, az.uniform(.7, 1.05)))]


def fulles(c):
    """Hojas secas sueltas: más juntas hacia el centro, ninguna corta el borde."""
    az = random.Random(c.s)
    for col, n in (('#6f5433', 7), ('#84673c', 7), ('#54402a', 7), ('#97794a', 4), ('#6d6640', 3), ('#7a5835', 6)):
        H = [_fulla(min(max(az.gauss(c.W / 2, c.W * .24), .10), c.W - .10), min(max(az.gauss(c.H / 2, c.H * .24), .10), c.H - .10), az.uniform(.026, .056), az.uniform(0, 6.28), az) for _ in range(n)]
        m = c.trazo(lambda d, k: [d.polygon([(a * k, b * k) for a, b in P], fill=255) for P, _ in H])
        v = c.trazo(lambda d, k: [d.line([(a[0] * k, a[1] * k), (b[0] * k, b[1] * k)], fill=255, width=max(1, int(.0011 * k))) for _, N in H for a, b in N])
        c.echa(np.clip(mueve(difumina(m, 2.6), 2.6, -2.6), 0, 1) * .55, '#15120d', .95)
        c.echa(np.maximum(m, v), col, .80, sube=.004)
        c.tine(m * paso(.2, 1.4, c.ruido(.004, .04, c.s + n, beta=1.2)) * .45, .55)
        c.pinta(v * m * .45, '#a58c5c', .85)
    f = c.trazo(lambda d, k: [d.polygon([((x + r * math.cos(t)) * k, (y + r * math.sin(t)) * k) for t in (0, 1.9, 4.1)], fill=255) for x, y, r in ((az.gauss(c.W / 2, c.W * .22), az.gauss(c.H / 2, c.H * .22), az.uniform(.002, .007)) for _ in range(130))])
    c.echa(f * .9, '#6b5232', .9, sube=.001)
    c.a *= paso(0, .02, c.canto())


def agulles(c):
    """Pinocha suelta por el suelo: pares de agujas que se amontonan a corros y se aclaran hacia el borde."""
    az = random.Random(c.s)
    corros = [(az.uniform(.25, .75) * c.W, az.uniform(.25, .75) * c.H, az.uniform(.06, .16)) for _ in range(6)]
    for col in ('#7d5f38', '#94743f', '#644b2b', '#a78a55'):
        L = []
        for _ in range(210):
            if az.random() < .62:
                a, b_, s_ = az.choice(corros)
                x, y = az.gauss(a, s_), az.gauss(b_, s_ * .8)
            else:
                x, y = az.gauss(c.W / 2, c.W * .22), az.gauss(c.H / 2, c.H * .22)
            g, l = az.uniform(0, PI), az.uniform(.045, .085)
            for q in (0, az.uniform(.06, .30)):
                L.append(((x, y), (x + l * math.cos(g + q) * .5, y + l * math.sin(g + q) * .5), (x + l * math.cos(g + q * 1.6), y + l * math.sin(g + q * 1.6))))
        m = c.trazo(lambda d, k: [d.line([(a * k, b * k) for a, b in P], fill=255, width=max(1, int(.0015 * k))) for P in L])
        c.echa(np.clip(mueve(difumina(m, 1.3), 1.5, -1.5) * .42, 0, 1), '#17130e', .95)
        c.echa(m, col, .85, sube=.0015)
    c.a *= paso(0, .05, c.canto())


def confeti(c):
    """Lo que queda de la verbena: papelillos, serpentinas pisadas y alguna chapa."""
    az = random.Random(c.s)
    cen = lambda k=.21: (min(max(az.gauss(c.W / 2, c.W * k), .03), c.W - .03), min(max(az.gauss(c.H / 2, c.H * k), .03), c.H - .03))  # noqa: E731
    for col in ('#d8433a', '#2f7fb8', '#e7b830', '#4e9a57', '#e9e2d2', '#d86f9c'):
        P = []
        for _ in range(34):
            x, y = cen()
            r, g, e = az.uniform(.0035, .0065), az.uniform(0, 6.28), az.uniform(.45, 1)
            P.append([(x + r * math.cos(t) * math.cos(g) - r * e * math.sin(t) * math.sin(g), y + r * math.cos(t) * math.sin(g) + r * e * math.sin(t) * math.cos(g)) for t in np.linspace(0, 6.28, 9)])
        m = c.trazo(lambda d, k: [d.polygon([(a * k, b * k) for a, b in q], fill=255) for q in P])
        c.echa(np.clip(mueve(difumina(m, 1.2), 1.2, -1.2), 0, 1) * .4, '#15120d', .95)
        c.echa(m, col, .75, sube=.0008)
        x, y = cen(.16)                                    # una serpentina de cada color
        g, w = az.uniform(0, 6.28), az.uniform(.05, .11)
        S = [(x + t * .30 * math.cos(g) + w * math.sin(t * 9 + g) * (1 - .4 * t), y + t * .30 * math.sin(g) + w * .7 * math.cos(t * 7.3 + g)) for t in np.linspace(-.5, .5, 60)]
        if az.random() < .6:
            m = c.trazo(lambda d, k: d.line([(a * k, b * k) for a, b in S], fill=255, width=max(2, int(.006 * k)), joint='curve'))
            c.echa(np.clip(mueve(difumina(m, 2), 2, -2), 0, 1) * .45, '#15120d', .95)
            c.echa(m, col, .7, sube=.002)
            c.tine(m * paso(-.3, 1.2, c.ruido(.01, .05, c.s + len(col), beta=1.0)) * .4, .6)
    for _ in range(3):
        x, y = cen(.18)
        c.echa(c.redondo(x + .002, y + .002, .0155) * .5, '#15120d', .95)
        c.echa(c.redondo(x, y, .0145), az.choice(('#b8322c', '#c9a03a', '#33648f')), .35, .6, sube=.004)
        c.pinta(c.redondo(x, y, .0098) * .5, '#d8d4c8', .35)
    c.a *= paso(0, .02, c.canto())


def papers(c):
    """Servilletas, un tique, un folleto pisado y palos de helado."""
    az = random.Random(c.s)

    def suelta(x, y, w, h, g, col, dibujo=None):
        u, v = (c.x - x) * math.cos(g) + (c.y - y) * math.sin(g), -(c.x - x) * math.sin(g) + (c.y - y) * math.cos(g)
        n = c.ruido(.006, .05, c.s + int(x * 999), beta=1.2)
        m = paso(.001, -.001, np.maximum(np.abs(u) - w / 2, np.abs(v) - h / 2) + n * .0016)
        c.echa(np.clip(mueve(difumina(m, 4), 3, -3), 0, 1) * .5, '#15120d', .95)
        c.echa(m, col, .85, sube=.003 if w > .04 else .002)
        c.tine(m * paso(-.6, 1.3, c.ruido(.004, .05, c.s + int(y * 777), beta=1.4)) * .30, .62)
        if dibujo:
            dibujo(m, u, v)
    suelta(.26, .30, .165, .150, .5, '#e9e4d8')
    suelta(.68, .22, .120, .150, -.35, '#ece8de', lambda m, u, v: c.pinta(m * paso(.004, .001, np.abs(v)) * .5, '#b9b2a2', .9))
    suelta(.52, .62, .055, .130, 1.1, '#efece4', lambda m, u, v: c.pinta(m * (np.sin(v * 700) > .2) * (np.abs(u) < .020) * .6, '#5a5750', .9))
    suelta(.24, .74, .105, .148, 2.3, '#2d6a8f', lambda m, u, v: (c.pinta(m * paso(.030, .026, np.hypot(u, v + .02)), '#e8c04a', .8), c.pinta(m * (np.abs(v - .045) < .006) * (np.abs(u) < .035), '#eee8da', .8)))
    for x, y, g in ((.78, .70, .4), (.60, .40, 2.0), (.40, .50, 1.3)):
        suelta(x, y, .094, .0095, g, '#cda873')
    for _ in range(9):
        x, y = az.uniform(.1, .9) * c.W, az.uniform(.1, .9) * c.H
        suelta(x, y, az.uniform(.008, .022), az.uniform(.006, .014), az.uniform(0, 3), az.choice(('#e6e0d2', '#c94b40', '#d9c27a')))
    c.a *= paso(0, .01, c.canto())


def taca(c):
    """Cerco grande de agua o de refresco seco: borde más marcado que el centro."""
    n, f = c.ruido(.08, 1.0, c.s, beta=1.7), c.ruido(.01, .08, c.s + 1, beta=.9)
    d = np.hypot((c.x - c.W / 2) * .92, c.y - c.H / 2) / (c.W * .33) + .17 * n + .02 * f
    c.echa(paso(1.06, .90, d) * (.30 + .10 * np.clip(f, -1, 1)), '#3d372e', .62)
    c.echa(np.exp(-((d - .97) / .045) ** 2) * .30, '#2c261f', .6)
    c.echa(salpica(c, c.s + 3, 40, lambda a: (c.W / 2 + a.gauss(0, c.W * .26), c.H / 2 + a.gauss(0, c.H * .26)), .004, .020) * .35, '#312b23', .6)
    c.a *= paso(0, .08, c.canto())


def regalim(c):
    """Líquido que salió de un contenedor o de una maceta y corrió hacia la calle (de arriba abajo)."""
    a = np.zeros_like(c.x)
    az = random.Random(c.s)
    for i in range(5):
        a = np.maximum(a, chorro(c, c.W * az.uniform(.32, .68), .03, c.H * az.uniform(.55, .95), az.uniform(.05, .15), c.s + i, .7) * az.uniform(.6, 1))
    n = c.ruido(.02, .2, c.s + 9, beta=1.5)
    a = np.maximum(a, paso(1.1, .6, np.hypot((c.x - c.W / 2) / (c.W * .30), (c.y - .09) / .10) + .2 * n))
    c.echa(np.clip(a, 0, 1) * .50, '#2f2a22', .50)
    c.a *= paso(0, .03, np.minimum(np.minimum(c.x, c.W - c.x), c.H - c.y)) * paso(0, .012, c.y)


def rodada(c):
    """Frenazo: dos bandas de goma con el dibujo del neumático, más negras al final."""
    t = c.x / c.W
    f = c.ruido(.004, .04, c.s, beta=.7, est=5.0)
    v = np.abs(c.y - c.H / 2) / (c.H * .5)
    m = paso(.74, .62, v) * (.55 + .45 * (np.cos(v * 17) > -.2)) * paso(.0, .55, t) * paso(1.0, .93, t)
    c.echa(m * np.clip(.55 + .22 * f, 0, .8), '#1c1b1a', .75)


def opac(c):
    c.echa(np.ones_like(c.x), '#ffffff', 0.9)


CALCAS = {n: globals()[n] for n in ('revetlla revetlla_rota havaneres correfoc restes full_a full_b adhesius vinil_horari vinil_rebaixes vinil_salabror pintada_a pintada_b xorro_a xorro_b xorro_baixant '
                                    'xorro_ampit ovell_a ovell_b ovell_linia humitat esquitx aire_negre esquerda_a escrostonat fregat vidre_brut greix_a greix_b xiclets burilles gelat_caigut pinassa cinta_groga opac fulles agulles confeti papers taca regalim rodada').split()}
