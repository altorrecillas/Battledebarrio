"""Género impreso del bazar de playa (atlas mp_bazar): toallas, postales ilustradas, cartelas, cajas, latas, revistas, tejidos.
Lo dibuja signs_mp_dibujo.py; reparto y medidas en signs_mp.py. Todo inventado y dibujado aquí: ni fotos, ni marcas, ni retratos."""
import math

import numpy as np

from signs_mp_dibujo import F, bezier, cucurucho, difumina, linea_tejido, medusa, paso, pelota, polo

PI = math.pi


def rizo(c, k=1.0):
    """Rizo de toalla: bucles de milímetro y pico, algo de sombra entre ellos."""
    n = c.ruido(0.0030, 0.011, c.s + 70, beta=0.2)
    g = c.ruido(0.05, 0.5, c.s + 71)
    c.tine(paso(0.2, 1.8, -n) * 0.30 * k, 0.62)
    c.tine(paso(0.3, 2.0, n) * 0.18 * k, 1.25)
    c.tine(paso(-1, 2, g) * 0.12, 0.85)
    c.z += n * 0.00045 * k
    c.r[:] = 0.96


def cenefa(c, col, n=2):
    """Dobladillo liso en las dos cabeceras."""
    y = np.minimum(c.y, c.H - c.y)
    c.pinta(paso(0.030, 0.028, y), col, 0.9)
    for i in range(n):
        c.pinta(paso(0.004, 0.0025, np.abs(y - 0.050 - i * 0.022)), col, 0.9)


def palmera(D, x, y, h, tronco='#5a3a22', hoja='#1f7a4a', cae=0.1):
    P = [(x + cae * h * t * t, y - h * 0.72 * t) for t in np.linspace(0, 1, 14)]
    for i in range(13):
        D.linea([P[i], P[i + 1]], tronco, h * (0.055 - 0.022 * i / 13))
    x1, y1 = P[-1]
    for a in (-2.9, -2.35, -1.8, -1.25, -0.7, -0.15, 0.35, 2.85):
        L = h * 0.40
        R = [(x1 + L * t * math.cos(a), y1 + L * t * math.sin(a) + L * 0.75 * t * t) for t in np.linspace(0, 1, 10)]
        for i, t in enumerate(np.linspace(0.12, 1, 9)):
            q = R[i]
            w = L * 0.30 * math.sin(PI * min(1, t * 0.9 + 0.08))
            D.poli([q, (q[0] + w * 0.35, q[1] + w), (R[i + 1][0], R[i + 1][1])], hoja)
            D.poli([q, (q[0] - w * 0.35, q[1] + w * 0.9), (R[i + 1][0], R[i + 1][1])], hoja)
        D.linea(R, hoja, h * 0.014)
    for a in (-0.03, 0.03):
        D.elipse(x1 + a * h, y1 + 0.03 * h, h * 0.022, None, '#7a4a22')


def flamenco(D, x, y, h, col='#f2789a', osc='#d94f78'):
    P = lambda q: [(x + a * h, y + b * h) for a, b in q]  # noqa: E731
    D.linea(P([(.02, .06), (.03, .48)]), osc, h * 0.018)
    D.linea(P([(-.05, .05), (-.02, .24), (.03, .28)]), osc, h * 0.018)
    D.poli(P(bezier([(.24, -.06), (.10, -.16), (-.10, -.12), (-.20, .02), (-.02, .10), (.16, .06), (.24, -.06)], 8)), col)
    D.poli(P(bezier([(.27, -.06), (.10, -.08), (-.04, -.04), (.04, .05), (.18, .03), (.27, -.06)], 8)), osc)
    D.linea(P(bezier([(-.16, .00), (-.26, -.14), (-.12, -.27), (-.20, -.42), (-.31, -.40)], 12)), col, h * 0.052)
    D.elipse(*P([(-.315, -.40)])[0], h * 0.048, h * 0.038, col)
    D.poli(P([(-.34, -.42), (-.41, -.36), (-.39, -.30), (-.35, -.35)]), '#f7e6d8')
    D.poli(P([(-.41, -.36), (-.40, -.29), (-.375, -.325)]), '#2a2226')
    D.elipse(*P([(-.305, -.41)])[0], h * 0.008, None, '#2a2226')


# ------------------------------------------------------------------------------------------------ toallas (0,75 × 1,52 m)
def tovallola_0(c):
    """Rayas marineras."""
    k = c.y / c.H * 19
    c.c[:] = np.where((np.floor(k) % 2 == 0)[..., None], np.array([0.80, 0.80, 0.76], F), np.array([0.013, 0.070, 0.21], F))
    c.pinta(paso(0.075, 0.074, np.abs(c.y - c.H / 2)), '#e33b33')
    cenefa(c, '#f3f1e8', 0)
    rizo(c)


def tovallola_1(c):
    """Atardecer con palmeras."""
    def dib(D):
        D.degradado(0, 0, D.W, D.H * 0.66, '#ff5a5f', '#ffd166')
        D.elipse(D.W / 2, 0.72, 0.23, None, '#fff0b0')
        for i in range(5):
            D.caja(0, 0.74 + i * 0.045, D.W, 0.752 + i * 0.045 + 0.004 * i, '#ffc96a')
        D.poli([(0, D.H * 0.66)] + [(x, D.H * 0.66 + 0.012 * math.sin(x * 21)) for x in np.linspace(0, D.W, 50)] + [(D.W, D.H), (0, D.H)], '#1e6f9f')
        for i in range(11):
            D.onda(0, D.W, 1.05 + i * 0.040, 0.007, 0.16, '#3f9cc4' if i % 2 else '#155276', 0.007, i * 1.1)
        palmera(D, 0.12, 1.24, 0.98, '#2a1f33', '#1d1730', 0.16)
        palmera(D, 0.66, 1.20, 0.66, '#2a1f33', '#1d1730', -0.12)
    c.estampa(dib, fondo='#ff5a5f')
    cenefa(c, '#7a1f4a', 1)
    rizo(c)


def tovallola_2(c):
    """La medusa del bazar."""
    def dib(D):
        for i in range(60):
            D.elipse(D.az.uniform(0, D.W), D.az.uniform(0, D.H), D.az.uniform(0.004, 0.018), None, D.az.choice(('#9fe3ea', '#7fd4e0', '#c9f3f5')))
        medusa(D, D.W / 2, 0.55, 0.26)
        D.texto('NO PICA', 'gotica', 0.070, D.W / 2, 1.26, '#ffffff', maximo=0.56)
        D.texto('(gaire)', 'mano', 0.050, D.W / 2, 1.37, '#ffe08a')
    c.estampa(dib, fondo='#26a6b8')
    cenefa(c, '#0e6f84', 2)
    rizo(c)


def tovallola_3(c):
    """Rodajas de sandía."""
    def dib(D):
        for i in range(9):
            for j in range(5):
                x, y, g = (j + 0.5 * (i % 2)) * 0.185, 0.07 + i * 0.172, D.az.uniform(-0.5, 0.5)
                for r, col in ((0.080, '#2c8a4a'), (0.071, '#e9f5d8'), (0.064, '#ef4056')):
                    D.poli([(x + r * math.cos(t + g), y + r * math.sin(t + g)) for t in np.linspace(0, PI, 24)], col)
                for t, q in ((0.6, .038), (1.2, .045), (1.9, .042), (2.5, .036), (1.55, .020)):
                    D.elipse(x + q * math.cos(t + g), y + q * math.sin(t + g), 0.0042, 0.0070, '#2a1a1a', t + g - PI / 2)
    c.estampa(dib, fondo='#ffd7dc')
    cenefa(c, '#2c8a4a', 1)
    rizo(c)


def tovallola_4(c):
    """Rombos y soles en turquesa."""
    def dib(D):
        for i in range(-1, 12):
            for j in range(-1, 6):
                x, y = (j + 0.5 * (i % 2)) * 0.1875, i * 0.140
                D.poli([(x, y - 0.13), (x + 0.088, y), (x, y + 0.13), (x - 0.088, y)], ('#f5b81f', '#e8653a', '#ffffff')[(i + j) % 3])
                D.poli([(x, y - 0.078), (x + 0.053, y), (x, y + 0.078), (x - 0.053, y)], '#0f7f8c')
                D.elipse(x, y, 0.018, None, '#ffffff')
    c.estampa(dib, fondo='#12939f')
    cenefa(c, '#f5b81f', 2)
    rizo(c)


def tovallola_5(c):
    """Flamencos."""
    def dib(D):
        for i in range(5):
            for j in range(3):
                flamenco(D, 0.16 + (j + 0.5 * (i % 2)) * 0.30, 0.18 + i * 0.29, 0.25)
        for _ in range(26):
            x, y = D.az.uniform(0, D.W), D.az.uniform(0, D.H)
            for a in range(5):
                D.elipse(x + 0.013 * math.cos(a * 1.257), y + 0.013 * math.sin(a * 1.257), 0.008, None, '#ffffff')
            D.elipse(x, y, 0.006, None, '#f5b81f')
    c.estampa(dib, fondo='#8fd6cf')
    cenefa(c, '#ffffff', 1)
    rizo(c)


# ------------------------------------------------------------------------------------------------ papel y cartón
def postals(c):
    """16 postales ilustradas, 4 × 4 (0,15 × 0,107 m)."""
    c.r[:] = 0.28
    def dib(D):
        w, h = D.W / 4, D.H / 4
        T = ('Records de la costa', 'Bon dia, mar', 'La plaça', 'Hola desde la playa', 'Pins i sal', 'Cala del Pop', 'Estic de vacances', 'Fa calor', 'Vermut!', 'Bon viatge', 'Sol i ombra', 'Nit de foc', 'Platja Gran', 'Saludos', 'Punta del Garbí', 'Tornarem')
        cielos = (('#6ec3ea', '#e8f6fb'), ('#ff8a5c', '#ffe3a0'), ('#2a2f6a', '#c65a7a'), ('#8fe0ff', '#ffffff'))
        for n in range(16):
            i, j = n % 4, n // 4
            x0, y0 = i * w, j * h
            x1, y1 = x0 + w, y0 + h
            a, b = cielos[(n * 7 + j) % 4]
            D.degradado(x0, y0, x1, y1, a, b)
            mar = y0 + h * 0.60
            tipo = (n * 5 + 2) % 6
            if tipo != 3:
                D.caja(x0, mar, x1, y1, ('#1f86b5', '#17648f', '#24457e')[n % 3])
                for q in range(3):
                    D.onda(x0 + 0.002, x1 - 0.002, mar + 0.007 + q * 0.007, 0.0008, 0.018, '#bfe6f2', 0.0008, n + q)
                D.poli([(x0, y0 + h * 0.86)] + [(x0 + w * t, y0 + h * (0.86 + 0.05 * math.sin(t * 5 + n))) for t in np.linspace(0, 1, 20)] + [(x1, y1), (x0, y1)], '#f0d79a')
            if tipo == 0:
                palmera(D, x0 + w * 0.22, y0 + h * 0.90, h * 0.82)
                D.elipse(x0 + w * 0.72, y0 + h * 0.26, 0.010, None, '#ffe08a')
            elif tipo == 1:
                D.poli([(x0 + w * .42, mar + .006), (x0 + w * .72, mar + .006), (x0 + w * .66, mar + .014), (x0 + w * .47, mar + .014)], '#b3261f')
                D.poli([(x0 + w * .56, mar + .004), (x0 + w * .56, y0 + h * .18), (x0 + w * .43, mar + .004)], '#ffffff')
                D.poli([(x0 + w * .58, mar + .004), (x0 + w * .58, y0 + h * .26), (x0 + w * .69, mar + .004)], '#fbe9c8')
            elif tipo == 2:                                       # sombrilla y toalla
                sx, sy = x0 + w * .55, y0 + h * .55
                D.linea([(sx, sy - .020), (sx + .004, y1 - .010)], '#6a5038', 0.0016)
                for q in range(6):
                    D.poli([(sx, sy)] + [(sx + .034 * math.cos(t), sy + .001 + .030 * math.sin(t)) for t in np.linspace(PI + q * PI / 6, PI + (q + 1) * PI / 6, 6)], ('#e33b33', '#ffffff')[q % 2])
                D.poli([(x0 + w * .2, y1 - .012), (x0 + w * .46, y1 - .012), (x0 + w * .40, y1 - .004), (x0 + w * .12, y1 - .004)], '#2a78c8')
            elif tipo == 3:                                       # plaza con pinos y casas blancas
                D.caja(x0, y0 + h * .72, x1, y1, '#d9a07a')
                for q, (hx, hw, hh) in enumerate(((.04, .26, .34), (.32, .20, .42), (.54, .28, .30), (.84, .16, .38))):
                    D.caja(x0 + w * hx, y0 + h * (.72 - hh), x0 + w * min(1, hx + hw), y0 + h * .72, '#f7f4ea' if q % 2 else '#efe4cf')
                    for v in range(2):
                        D.caja(x0 + w * (hx + .05 + v * .10), y0 + h * (.72 - hh + .10), x0 + w * (hx + .09 + v * .10), y0 + h * (.72 - hh + .20), '#3a6f9a')
                for px in (.24, .74):
                    D.linea([(x0 + w * px, y0 + h * .80), (x0 + w * px, y0 + h * .42)], '#6a4a2c', 0.0018)
                    D.elipse(x0 + w * px, y0 + h * .38, 0.018, 0.010, '#3f7a3a')
            elif tipo == 4:
                medusa(D, x0 + w * .5, y0 + h * .46, h * .20)
            else:
                cucurucho(D, x0 + w * .5, y0 + h * .93, h * .74, ('#f7a6b8', '#fff3d6', '#9fd8b8'))
            D.texto(T[n], ('mano', 'libro', 'redonda', 'gotica')[(n + j) % 4], 0.0095, x0 + w / 2, y0 + (h * .15 if tipo in (0, 1, 3) else h * .15), '#ffffff' if (n * 7 + j) % 4 in (1, 2) else '#17427f', maximo=w * 0.86)
            for q in ((x0, y0, x1, y0 + .003), (x0, y1 - .003, x1, y1), (x0, y0, x0 + .003, y1), (x1 - .003, y0, x1, y1)):
                D.caja(*q, '#fdfcf8')
    c.estampa(dib, fondo='#ffffff')


def imants(c):
    """Panel de imanes: 5 × 6 piezas en relieve."""
    c.c[:] = lin_('#dfe4e6')
    c.r[:] = 0.4
    cx, cy = c.W / 5, c.H / 6
    def dib(D):
        for n in range(30):
            x, y, t = (n % 5 + .5) * cx, (n // 5 + .5) * cy, (n * 3 + n // 5 * 2) % 7
            r = 0.028
            if t == 0:
                D.elipse(x, y, r, r * .8, '#2a78c8'), D.texto('MAR', 'gotica', .013, x, y, '#ffffff')
            elif t == 1:
                medusa(D, x, y - .008, .019)
            elif t == 2:
                D.elipse(x, y, r, None, '#e33b33'), D.elipse(x, y, r * .55, None, '#ffffff')
            elif t == 3:                                          # cerámica con sol
                D.caja(x - .026, y - .026, x + .026, y + .026, '#f7f0dc', .003)
                D.elipse(x, y, .012, None, '#f5b81f')
                for a in range(8):
                    D.linea([(x + .015 * math.cos(a * PI / 4), y + .015 * math.sin(a * PI / 4)), (x + .021 * math.cos(a * PI / 4), y + .021 * math.sin(a * PI / 4))], '#f5b81f', .003)
            elif t == 4:                                          # xancleta
                D.elipse(x - .010, y, .010, .026, '#3aa66a', .1), D.elipse(x + .012, y + .002, .010, .026, '#3aa66a', -.1)
            elif t == 5:
                D.caja(x - .028, y - .019, x + .028, y + .019, '#1f86b5', .002), D.poli([(x - .02, y + .010), (x, y - .014), (x + .02, y + .010)], '#ffffff')
            else:                                                 # peix
                D.poli(bezier([(x - .026, y), (x - .006, y - .015), (x + .014, y), (x - .006, y + .015), (x - .026, y)], 8), '#f2711c')
                D.poli([(x + .010, y), (x + .027, y - .012), (x + .027, y + .012)], '#f2711c')
    c0 = c.c.copy()
    c.estampa(dib)
    m = paso(0.004, 0.03, np.abs(c.c - c0).max(-1))
    c.z += difumina(m, 0.0018 * c.ppm) * 0.004
    c.tine(np.clip(np.roll(difumina(m, 5), 6, 0) - m, 0, 1) * 0.6, 0.45)


def ulleres(c):
    """Cartela del expositor de gafas (las gafas van modeladas aparte)."""
    def dib(D):
        D.degradado(0, 0, D.W, D.H, '#ff7a5c', '#ffd166')
        D.elipse(D.W / 2, 0.20, 0.10, None, '#fff3c8')
        for i in range(4):
            D.onda(0, D.W, 0.40 + i * 0.028, 0.006, 0.10, ('#1f86b5', '#2f9fd6')[i % 2], 0.022, i)
        D.texto('ULLERES', 'gotica', 0.046, D.W / 2, 0.175, '#17427f', maximo=0.36)
        D.texto('de sol · 100 % UV', 'goticaf', 0.017, D.W / 2, 0.245, '#17427f')
        D.texto('8,95 €', 'gotica', 0.036, D.W / 2, 0.315, '#d8232a')
    c.r[:] = 0.3
    c.estampa(dib, fondo='#ffd166')


def polseres(c):
    def dib(D):
        D.caja(0, 0, D.W, 0.055, '#17427f')
        D.texto('PULSERES', 'gotica', 0.020, D.W / 2, 0.028, '#ffffff', maximo=0.25)
        for i in range(14):
            y = 0.072 + i * 0.0245
            a, b = D.az.choice(('#e33b33', '#2a78c8', '#3aa66a', '#f5b81f', '#8a4a9a')), D.az.choice(('#ffffff', '#1c1c22', '#f5b81f'))
            D.caja(0.020, y, D.W - 0.020, y + 0.011, a, 0.004)
            for k in range(26):
                D.poli([(0.022 + k * 0.010, y), (0.027 + k * 0.010, y), (0.031 + k * 0.010, y + 0.011), (0.026 + k * 0.010, y + 0.011)], b)
    c.r[:] = 0.7
    c.estampa(dib, fondo='#f2efe6')


def surf_0(c):
    def dib(D):
        for i, col in enumerate(('#0f4f7f', '#1f86b5', '#4fb8d8', '#ffffff', '#f5b81f', '#f2711c', '#d8301c')):
            D.poli([(0, 0.98 - i * 0.12)] + [(x, 0.98 - i * 0.12 + 0.05 * math.sin(x * 8 + i * 0.9)) for x in np.linspace(0, D.W, 30)] + [(D.W, 1.05 - i * 0.12 + 0.12), (0, 1.2 - i * 0.12)], col)
    c.r[:] = 0.35
    c.estampa(dib, fondo='#0b2f4f')


def surf_1(c):
    def dib(D):
        for i in range(16):
            D.linea([(-0.1, 0.1 * i - 0.25), (D.W + 0.1, 0.1 * i + 0.15)], ('#ff7ac0', '#26c0c8')[i % 2], 0.034)
        D.elipse(D.W / 2, 0.42, 0.15, None, '#ffffff')
        pelota(D, D.W / 2, 0.42, 0.13)
    c.r[:] = 0.35
    c.estampa(dib, fondo='#1c1c2e')


def surf_2(c):
    def dib(D):
        D.degradado(0, 0, D.W, D.H, '#ffd166', '#ef476f')
        palmera(D, 0.17, 0.92, 0.86, '#3a1d33', '#2a1530', 0.2)
        D.elipse(0.40, 0.12, 0.07, None, '#fff3c8')
    c.r[:] = 0.35
    c.estampa(dib, fondo='#ffd166')


def _cartela(c, i):
    """Cartela de blíster con su agujero de colgar."""
    t, a, b = (('CUBELL I PALA', '#ffd23c', '#e33b33'), ('ALETES', '#2a78c8', '#ffd23c'), ('MÀSCARA I TUB', '#26a6b8', '#ffffff'), ('RAQUETES', '#ef5a8a', '#ffffff'), ('INFLABLE', '#3aa66a', '#ffd23c'), ('CREMA SOLAR', '#f2711c', '#ffffff'))[i]
    def dib(D):
        D.caja(0, 0, D.W, 0.052, b)
        D.elipse(D.W / 2, 0.012, 0.012, 0.004, '#3a3a3a')
        D.texto(t, 'redonda', 0.013, D.W / 2, 0.034, a, maximo=0.15)
        for k in range(12):
            D.elipse(D.az.uniform(0, D.W), D.az.uniform(0.06, D.H), D.az.uniform(0.006, 0.02), None, b if k % 3 else '#ffffff')
        x, y = D.W / 2, 0.142
        D.elipse(x, y, 0.062, 0.058, '#fbfaf5')
        if i == 0:
            D.poli([(x - .034, y - .020), (x + .020, y - .020), (x + .012, y + .034), (x - .026, y + .034)], '#e33b33'), D.linea([(x + .030, y - .040), (x + .034, y + .034)], '#2a78c8', .008)
        elif i == 1:
            for s in (-1, 1):
                D.poli([(x + s * .010, y - .040), (x + s * .026, y - .040), (x + s * .044, y + .036), (x + s * .006, y + .036)], '#17427f')
        elif i == 2:
            D.caja(x - .040, y - .022, x + .040, y + .018, '#17427f', .014), D.caja(x - .032, y - .015, x + .032, y + .010, '#8fe0ff', .010), D.linea([(x + .050, y - .045), (x + .050, y + .020), (x + .020, y + .032)], '#f2711c', .007)
        elif i == 3:
            for s in (-1, 1):
                D.elipse(x + s * .020, y - .012, .022, .027, '#c98a4a'), D.linea([(x + s * .020, y + .012), (x + s * .026, y + .040)], '#8a5a2c', .009)
        elif i == 4:
            flamenco(D, x + .008, y - .004, .085)
        else:
            D.caja(x - .017, y - .030, x + .017, y + .040, '#f2711c', .005), D.caja(x - .010, y - .044, x + .010, y - .030, '#ffffff', .002), D.elipse(x, y + .004, .011, None, '#ffd23c')
    c.r[:] = 0.3
    c.estampa(dib, fondo=a)
    c.tine(np.exp(-c.canto() / 0.002) * 0.4, 0.8)


def _capsa(c, i):
    def dib(D):
        if i == 0:
            D.caja(0, 0, D.W, D.H, '#e33b33'), D.caja(0, .20, D.W, D.H, '#ffffff'), pelota(D, D.W / 2, .15, .085), D.texto('PILOTA 50 cm', 'redonda', .022, D.W / 2, .262, '#17427f', maximo=.28)
        elif i == 1:
            D.degradado(0, 0, D.W, D.H, '#8fe0ff', '#2a78c8'), flamenco(D, .18, .13, .20), D.texto('FLOTADOR GEGANT', 'redonda', .020, D.W / 2, .285, '#ffffff', maximo=.29)
        elif i == 2:
            D.caja(0, 0, D.W, D.H, '#f5b81f'), palmera(D, .055, .24, .20), D.texto('PARA-SOL', 'gotica', .026, .215, .10, '#17427f', maximo=.20), D.texto('200 cm · UPF 50', 'goticaf', .013, .20, .145, '#17427f', maximo=.20)
        else:
            D.caja(0, 0, D.W, D.H, '#26a6b8'), D.elipse(.16, .13, .085, .075, '#ffffff'), polo(D, .16, .13, .13, '#ef5a8a', '#ffd23c', False), D.texto('MOTLLES DE GEL', 'redonda', .020, D.W / 2, .262, '#ffffff', maximo=.28)
    c.r[:] = 0.5
    c.estampa(dib, fondo='#ffffff')
    q = c.canto() + c.ruido(0.004, 0.03, c.s) * 0.001
    c.pinta(paso(0.0022, 0.0004, q) * 0.7, '#cbb79a', 0.9)


def _samarreta(c, i):
    """Dibujo de camiseta sobre punto liso; el color de fondo es el de la tela."""
    fondo = ('#f4f2ec', '#1f3f6f', '#f5c417', '#e8e4da')[i]
    def dib(D):
        x, y = D.W / 2, D.H / 2
        if i == 0:
            medusa(D, x, y - .040, .056)
        elif i == 1:
            D.elipse(x, y - .010, .075, None, '#f2711c')
            for k in range(4):
                D.caja(x - .08, y + .005 + k * .016, x + .08, y + .010 + k * .016, fondo)
            D.texto('SALITRE', 'gotica', .020, x, y + .090, '#ffffff', maximo=.18)
        elif i == 2:
            D.texto('ESTIC', 'estrecha', .036, x, y - .060, '#17427f'), D.texto('DE PLATJA', 'estrecha', .036, x, y - .008, '#17427f', maximo=.20), D.texto('i no contesto', 'mano', .019, x, y + .046, '#d8232a')
        else:
            palmera(D, x - .02, y + .080, .17, '#3a6a5a', '#2c8a6a'), D.texto('LA PLAÇA', 'libro', .016, x, y + .105, '#3a6a5a')
    c.estampa(dib, fondo=fondo)
    n = linea_tejido(c, 0.0016)
    c.tine(n * 0.16, 0.7)
    c.r[:] = 0.92


def revistes(c):
    """Nueve portadas inventadas."""
    def dib(D):
        w = D.W / 9
        T = ('SAL', 'Vent', 'NUS', 'Xafardeig', 'PESCA', 'Motor', 'CUINA', 'SUDOKUS', 'Còmic')
        for i, t in enumerate(T):
            x0, x1 = i * w, (i + 1) * w
            a, b = D.az.choice((('#ef5a8a', '#ffd23c'), ('#2a78c8', '#bfe6f2'), ('#f7f4ea', '#f7f4ea'), ('#1c1c22', '#5a2a5e'), ('#3aa66a', '#e9f5d8'), ('#f2711c', '#ffe3a0')))
            D.degradado(x0, 0, x1, D.H, a, b)
            n = '#1c1c22' if a == '#f7f4ea' else '#ffffff'
            D.texto(t, ('gotica', 'libro', 'estrecha', 'siglo')[i % 4], 0.022, x0 + w / 2, 0.030, n, maximo=w * 0.88)
            k = i % 5
            if k == 0:
                D.elipse(x0 + w / 2, 0.14, 0.03, None, '#ffd23c')
            elif k == 1:
                D.poli([(x0 + w * .5, .08), (x0 + w * .5, .18), (x0 + w * .2, .18)], '#ffffff')
            elif k == 2:
                medusa(D, x0 + w / 2, 0.13, 0.026)
            elif k == 3:
                for q in range(4):
                    for r in range(4):
                        D.caja(x0 + .016 + q * .016, .09 + r * .016, x0 + .029 + q * .016, .103 + r * .016, '#ffffff' if (q * r) % 3 else '#e33b33')
            else:
                cucurucho(D, x0 + w / 2, .21, .13)
            for q in range(4):
                D.caja(x0 + .008, .218 + q * .012, x0 + D.az.uniform(.04, .08), .223 + q * .012, n)
            D.caja(x1 - 0.0012, 0, x1, D.H, '#30302c')
    c.r[:] = 0.25
    c.estampa(dib, fondo='#ffffff')


def llaunes(c):
    """Ocho latas desarrolladas a lo ancho (cada una 0,105 m, que envuelve media lata a la vista)."""
    def dib(D):
        w = D.W / 8
        for i, (t, a, b) in enumerate((('TARONJA', '#f2711c', '#ffd23c'), ('LLIMONA', '#ffe14a', '#3aa66a'), ('COLA', '#8a1f1c', '#f7f4ea'), ('AIGUA+GAS', '#8fd6f0', '#17427f'), ('TÈ FRED', '#7a4a22', '#ffd23c'), ('POMA', '#7ac943', '#ffffff'), ('SÍNDRIA', '#ef4056', '#2c8a4a'), ('ORXATA', '#f3e6c4', '#7a5a34'))):
            x0 = i * w
            D.caja(x0, 0, x0 + w, D.H, a)
            D.poli([(x0, D.H * .62), (x0 + w, D.H * .34), (x0 + w, D.H * .50), (x0, D.H * .78)], b)
            D.texto(t, 'redonda', 0.020, x0 + w / 2, D.H * .26, b if a not in ('#ffe14a',) else '#2c7d46', maximo=w * .8)
            for k in range(6):
                D.elipse(x0 + D.az.uniform(.01, w - .01), D.az.uniform(D.H * .6, D.H * .95), D.az.uniform(.002, .006), None, b)
            for y in (0, D.H - .010):
                D.caja(x0, y, x0 + w, y + .010, '#b9bcc0')
    c.r[:], c.t[:] = 0.28, 0.35
    c.estampa(dib, fondo='#ffffff')


def ampolles(c):
    """Ocho etiquetas de botella (0,125 × 0,1875/… m)."""
    def dib(D):
        w = D.W / 8
        for i, (t, a, b) in enumerate((('AIGUA', '#ffffff', '#1c6fb4'), ('AIGUA', '#bfe6f2', '#17427f'), ('TARONJADA', '#f2711c', '#ffffff'), ('GASOSA', '#ffffff', '#d8232a'), ('LLIMONADA', '#ffe14a', '#2c7d46'), ('XARRUP', '#ef4056', '#ffffff'), ('ISOTÒNIC', '#17427f', '#7ac943'), ('SUC', '#f7a03c', '#7a1f28'))):
            D.caja(i * w, 0, (i + 1) * w, D.H, a)
            D.onda(i * w, (i + 1) * w, D.H * .80, .008, w, b, .022, i)
            D.texto(t, 'redonda', .032, (i + .5) * w, D.H * .38, b, maximo=w * .84)
    c.r[:] = 0.3
    c.estampa(dib, fondo='#ffffff')


def cremes(c):
    """Cuatro etiquetas de crema solar."""
    def dib(D):
        w = D.W / 4
        for i, (n, a, b) in enumerate((('50', '#f2711c', '#ffffff'), ('30', '#ffd23c', '#d8232a'), ('50+', '#ffffff', '#1c6fb4'), ('SOS', '#3aa66a', '#ffffff'))):
            D.caja(i * w, 0, (i + 1) * w, D.H, a)
            D.elipse((i + .5) * w, D.H * .62, w * .30, None, b)
            D.texto(n, 'gotica', .022, (i + .5) * w, D.H * .62, a, maximo=w * .5)
            D.texto('SOLET', 'redonda', .016, (i + .5) * w, D.H * .18, b, maximo=w * .8)
    c.r[:] = 0.3
    c.estampa(dib, fondo='#ffffff')


def gelats_paper(c):
    """Seis envoltorios de helado, para dentro del arcón."""
    def dib(D):
        w = D.W / 6
        for i, (a, b) in enumerate((('#ef5a8a', '#ffffff'), ('#24508f', '#ffd23c'), ('#5a3320', '#f3e6c4'), ('#7ac943', '#ffffff'), ('#ffd23c', '#e33b33'), ('#8fe0ff', '#24508f'))):
            D.caja(i * w, 0, (i + 1) * w, D.H, a)
            D.poli([(i * w, D.H), ((i + .5) * w, D.H * .55), ((i + 1) * w, D.H)], b)
            D.texto('Fredolics', 'libro', .020, (i + .5) * w, D.H * .28, b, maximo=w * .86)
            for k in (0, 1):
                for q in range(18):
                    D.caja(i * w + q * w / 18, k * (D.H - .008), i * w + (q + .5) * w / 18, k * (D.H - .008) + .008, '#ffffff')
    c.r[:] = 0.22
    c.estampa(dib, fondo='#ffffff')
    c.z += c.ruido(0.01, 0.06, c.s, beta=1.2) * 0.0012


def bosses(c):
    """Cinco bolsas colgadas con su cartón: hinchable plegado dentro."""
    def dib(D):
        w = D.W / 5
        for i, (t, a, b) in enumerate((('FLOTADOR', '#2a78c8', '#ffffff'), ('MANEGUETS', '#f2711c', '#ffe14a'), ('MATALÀS', '#3aa66a', '#ffd23c'), ('BARCA', '#e33b33', '#2a78c8'), ('PISCINETA', '#26a6b8', '#ff7ac0'))):
            x0 = i * w
            D.caja(x0, 0, x0 + w, .070, a)
            D.elipse(x0 + w / 2, .014, .014, .005, '#2c2c2c')
            D.texto(t, 'redonda', .021, x0 + w / 2, .045, '#ffffff', maximo=w * .86)
            D.caja(x0, .070, x0 + w, D.H, '#dfe9ee')
            for k in range(7):
                y = .092 + k * .034
                D.poli([(x0 + .012, y), (x0 + w - .012, y + D.az.uniform(-.006, .006)), (x0 + w - .014, y + .030), (x0 + .014, y + .028)], b if k % 2 else a)
            D.poli([(x0 + .03, .075), (x0 + .05, .075), (x0 + .02, .30), (x0 + .01, .30)], '#f7fbfd')
    c.r[:] = 0.14
    c.estampa(dib, fondo='#ffffff')
    c.z += c.ruido(0.01, 0.08, c.s, beta=1.3) * 0.0022 * (c.y > 0.07)


def _trenza(c, p, col, osc):
    """Trenzado de cestería: pasadas horizontales que van por encima y por debajo."""
    c.c[:] = lin_(col)
    i = np.floor(c.y / p)
    x = c.x / (p * 1.9) + 0.5 * (i % 2)
    u, v = np.abs(x % 1 - 0.5) * 2, np.abs((c.y / p) % 1 - 0.5) * 2
    h = np.sqrt(np.clip(1 - u ** 2.2, 0, 1)) * np.sqrt(np.clip(1 - v ** 2.4, 0, 1))
    c.z += h * p * 0.40
    c.pinta(paso(0.55, 0.05, h), osc, 0.95)
    k = np.sin(np.floor(x) * 12.9898 + i * 78.233) * 43758.5453
    c.tine(np.abs(k - np.floor(k)) * 0.45, 0.72)
    c.tine(paso(-0.5, 2, c.ruido(0.0015, 0.02, c.s, est=9)) * 0.35, 0.75)
    c.r[:] = 0.8


def palla(c):
    _trenza(c, c.H / 32, '#d9b878', '#7a5a2c')


def vimet(c):
    _trenza(c, c.H / 16, '#b98a4e', '#4a3018')


def _pareo(c, i):
    a, b, d = (('#ef5a8a', '#ffd23c', '#ffffff'), ('#17427f', '#4fb8d8', '#ffffff'), ('#f2711c', '#7a1f4a', '#ffe3a0'))[i]
    def dib(D):
        for k in range(26):
            x, y, r = D.az.uniform(0, D.W), D.az.uniform(0, D.H), D.az.uniform(.035, .075)
            for ox in (-D.W, 0, D.W):
                for oy in (-D.H, 0, D.H):
                    for q in range(6):
                        t = q * PI / 3 + k
                        D.elipse(x + ox + r * .55 * math.cos(t), y + oy + r * .55 * math.sin(t), r * .5, r * .24, (b, d)[k % 2], t)
                    D.elipse(x + ox, y + oy, r * .20, None, a)
    c.estampa(dib, fondo=a)
    c.tine(linea_tejido(c, 0.0024) * 0.18, 0.7)
    c.r[:] = 0.9


def preus(c):
    """Ocho etiquetas de precio, 4 × 2."""
    def dib(D):
        w, h = D.W / 4, D.H / 2
        for i, t in enumerate(('1,50', '2,95', '3,50', '4,95', '6,95', '9,95', '12,00', '0,60')):
            x, y = (i % 4) * w, (i // 4) * h
            D.caja(x, y, x + w, y + h, ('#fff200', '#ffffff', '#ffa92e', '#b8f03a')[(i * 3) % 4])
            D.texto(t + ' €', 'gotica', .020, x + w / 2, y + h * .50, '#d01818', maximo=w * .86)
            D.caja(x, y, x + w, y + .0012, '#8a8a80'), D.caja(x, y, x + .0012, y + h, '#8a8a80')
    c.r[:] = 0.6
    c.estampa(dib, fondo='#ffffff')


def carto(c):
    c.c[:] = lin_('#b08a5a')
    c.r[:] = 0.92
    v = c.ruido(0.002, 0.012, c.s, est=20, ang=PI / 2, beta=0.3)
    c.tine(paso(-1, 2, v) * 0.25, 0.8)
    c.tine(paso(-0.5, 2, c.ruido(0.03, 0.3, c.s + 1)) * 0.3, 0.8)
    c.pinta(paso(0.025, 0.0245, np.abs(c.y - c.H / 2)) * 0.75, '#c9ab7c', 0.3)
    c.pinta(paso(0.001, 0.0004, np.abs(c.y - c.H / 2)), '#4a3420')
    c.z += v * 0.0002


def blanc(c):
    c.c[:] = lin_('#f2f2ee')
    c.r[:] = 0.5


def lin_(s):
    from signs_mp_dibujo import lin
    return lin(s)


BAZAR = {n: globals()[n] for n in ('tovallola_0 tovallola_1 tovallola_2 tovallola_3 tovallola_4 tovallola_5 postals imants ulleres polseres surf_0 surf_1 surf_2 revistes llaunes ampolles cremes '
                                   'gelats_paper bosses palla vimet preus carto blanc').split()}
for _i in range(6):
    BAZAR[f'cartela_{_i}'] = lambda c, i=_i: _cartela(c, i)
for _i in range(4):
    BAZAR[f'capsa_{_i}'] = lambda c, i=_i: _capsa(c, i)
    BAZAR[f'samarreta_{_i}'] = lambda c, i=_i: _samarreta(c, i)
for _i in range(3):
    BAZAR[f'pareo_{_i}'] = lambda c, i=_i: _pareo(c, i)
