"""Calcas de Albanchez: atlas `alb_calcas` (tapas, rejilla, chorretones, humedades, desconchones, grietas, remiendos, óxido, verdín, hojas…).

Lo lanza rotulos.py (mismo programa, mismas herramientas). Reparto y medidas: tools/world/decals_albanchez.py.
Todo dibujado aquí; las fotos del pueblo solo se han mirado para el dibujo de las tapas, los tonos y las medidas.

Salida: tools/world/_gen/alb_calcas_{albedo,normal,orm}.png, que recoge process_textures.py (camino `gen`, con transparencia).
"""
import copy
import math
import os
import random

import numpy as np
from PIL import Image

import decals_albanchez as DA
from rotulos import Celda, F, K, MUNDO, difumina, flecha, linea0, lin, mueve, paso, pulso, ruido, srgb8

GEN = os.path.join(MUNDO, '_gen')
TIERRA = '#85776a'


class Calca(Celda):
    """Celda con cobertura: empieza vacía y se le van echando capas."""

    def __init__(self, nombre):
        x0, y0, x1, y1 = DA.RECTS[nombre]
        self.margen = DA.MARGEN * K if nombre in DA.PERIODICAS else 0        # las periódicas se dibujan más cortas y se les repite el principio y el final
        super().__init__((x1 - x0) * K - 2 * self.margen, (y1 - y0) * K, DA.TAM[nombre][0], rug=0.9, a=0.0)
        self.s = 20000 + sum(ord(ch) * (i + 1) for i, ch in enumerate(nombre)) * 7
        self.az = random.Random(self.s)
        self.gira = nombre in DA.PERIODICAS

    def echa(self, m, color, rug=0.9, metal=0.0, sube=0.0):
        """Capa de color con cobertura m por encima de lo que hay."""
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

    def suave(self, lmin, lmax, semilla, **k):
        """Ruido acotado a ±1,5: para mover contornos sin que salten islas."""
        return np.tanh(self.ruido(lmin, lmax, semilla, **k) / 1.5) * 1.5

    def dx(self, x):
        """Distancia horizontal a x; en las periódicas da la vuelta."""
        d = self.x - x
        return (d + self.W / 2) % self.W - self.W / 2 if self.gira else d

    def mancha(self, x, y, r, s, rizo=0.35, borde=0.15, lam=None, beta=1.1):
        """Mancha irregular: 1 dentro, 0 fuera. rizo: cuánto se retuerce el contorno."""
        lam = lam or r
        n = self.ruido(lam * 0.10, lam * 1.2, s, beta=beta)
        d = np.hypot(self.dx(x), self.y - y) / r + n * rizo * 0.5
        return paso(1 + borde, 1 - borde, d)

    def chorro(self, x, y, largo, ancho, s, fuerza=1.0, borde=0.6):
        """Lágrima que baja de (x, y): serpentea, se estrecha y deja el canto más marcado que el centro."""
        az = random.Random(s)
        t = (self.y - y) / largo
        f1, f2, p1, p2 = az.uniform(1.5, 3), az.uniform(4, 8), az.uniform(0, 6), az.uniform(0, 6)
        eje = x + ancho * (0.40 * np.sin(t * f1 + p1) - 0.40 * math.sin(p1) + 0.13 * np.sin(t * f2 + p2))
        a = ancho * 0.5 * (1.05 - 0.45 * np.clip(t, 0, 1) + 0.12 * np.sin(t * 11 + p2))
        u = np.abs(self.dx(0) - eje if not self.gira else (self.x - eje + self.W / 2) % self.W - self.W / 2) / np.maximum(a, 1e-4)
        den = paso(1.15, 0.75, u) * (1 - borde * 0.5) + np.exp(-((u - 0.86) / 0.17) ** 2) * borde * 0.6
        return den * paso(0, 0.02, t) * np.clip(1 - t, 0, 1) ** az.uniform(0.6, 1.3) * fuerza


# ------------------------------------------------------------------------------------------------ hierro
def arco(c, txt, letra, alto, radio, abajo=False, xs=1.0, sep=0.10, centro=None, maximo=None):
    """Renglón curvado sobre un círculo: arriba se lee por fuera y abajo por dentro."""
    x0, y0 = centro or (c.W / 2, c.H / 2)
    x, y = c.x - x0, c.y - y0
    r = np.hypot(x, y)
    s = np.arctan2(x, -y if not abajo else y) * radio
    v = (radio - r) if not abajo else (r - radio)
    L = min(2 * math.pi * radio * 0.98, maximo or 9)
    t = Celda(int(L * c.ppm * 1.5), int(alto * 2.4 * c.ppm * 1.5), L)
    m = t.letras(txt, letra, alto, t.W / 2, t.H / 2, xs=xs, sep=sep, maximo=L * 0.98)
    i, j = np.clip((v + t.H / 2) * t.ppm - 0.5, 0, t.h - 1.01), np.clip((s + t.W / 2) * t.ppm - 0.5, 0, t.w - 1.01)
    a, b = i.astype(int), j.astype(int)
    fi, fj = i - a, j - b
    q = (m[a, b] * (1 - fj) + m[a, b + 1] * fj) * (1 - fi) + (m[a + 1, b] * (1 - fj) + m[a + 1, b + 1] * fj) * fi
    return (q * (np.abs(v) < alto) * (np.abs(s) < L / 2)).astype(F)


def fundicion(c, m, alto, hondo=0.0025, tono='#504e50', cerca=0.007, tierra=1.0, cal=1.0):
    """Hierro colado: lo que pisan las suelas, gris azulado y repasado; la tierra solo aguanta en lo hondo y pegada al relieve.
    m: silueta; alto: 0-1, lo que sobresale; cerca: hasta dónde se agarra la tierra a un canto (m)."""
    s = c.s
    n = c.ruido(0.0025, 0.012, s + 1, beta=0.3)
    g = c.ruido(0.08, 0.5, s + 2)
    h = c.ruido(0.010, 0.07, s + 6)
    c.echa(m, tono, 0.56, 0.10)                                # poco metal: con más, refleja el cielo y sale azul marino
    c.z += (difumina(alto, 1.0) * hondo + n * 0.00005 + h * 0.00005) * m
    c.tine(paso(-1.4, 1.8, n) * 0.22, 0.80)
    c.tine(paso(-1.6, 1.6, g + 0.5 * h) * 0.45, (1.20, 1.10, 0.98))                                # paños más pardos que otros
    c.pinta(alto * paso(0.4, 2.2, -g + 0.5 * h) * 0.35, '#66656a', 0.44, 0.20)                     # brillo de lo pisado
    pega = np.clip(difumina(alto, cerca * c.ppm) * 2.6, 0, 1)
    b = np.clip(1 - 1.2 * alto, 0, 1)
    lleno = b * np.clip(pega * tierra * (0.90 + 0.10 * g + 0.10 * h + 0.06 * n), 0, 1)
    c.pinta(lleno, '#84776c', 0.95, 0.02)
    c.pinta(lleno * paso(-0.9, 1.6, -g + 0.6 * h + 0.3 * n) * 0.68, '#74523d', 0.94, 0.03)         # óxido
    c.pinta(lleno * paso(0.1, 1.7, g + 0.6 * h + 0.3 * n) * 0.75 * cal, '#b3aa9d', 0.96, 0.0)      # cal y polvo de la calle
    borde = np.clip(difumina(1 - alto, 0.0018 * c.ppm) * 2, 0, 1) * alto
    c.pinta(borde * paso(-0.3, 1.8, h + 0.4 * n - 0.4 * g) * 0.55, '#6d4d3b', 0.85, 0.10)          # canto del relieve, oxidado
    q = salpica(c, s + 4, int(55 * c.W * c.H / 0.49), lambda a: (a.uniform(0, c.W), a.uniform(0, c.H)), 0.0011, 0.0065)
    c.pinta(q * m * paso(-1.0, 0.8, n) * 0.70 * cal, '#bdb5a8', 0.93, 0.0)
    f = paso(1.5, 2.6, c.ruido(0.002, 0.010, s + 8, beta=0.2) + 0.9 * paso(0.3, 2.0, c.ruido(0.05, 0.3, s + 9)))
    c.pinta(f * m * 0.50, '#8d7f70', 0.95, 0.0)                                                    # picado: arenilla en los poros


def corros(c, m, s, fuerza, color='#c9c3b7', lmax=0.25):
    """Cal reseca que se ha quedado pegada en un sector."""
    k = paso(1.15, 2.1, c.ruido(0.03, lmax, s, beta=1.4) + 0.55 * c.ruido(0.002, 0.03, s + 1, beta=0.5))
    c.pinta(k * m * fuerza, color, 0.95, 0.0)


def polar(c):
    x, y = c.x - c.W / 2, c.y - c.H / 2
    return np.hypot(x, y), np.arctan2(x, -y)


def cerco(c, r, R0, ancho=0.0038):
    """La junta entre la tapa y su cerco: arenilla clara apelmazada y, a ratos, la ranura negra."""
    b = 1 / c.ppm
    ran = paso(ancho + b, ancho - b, np.abs(r - R0))
    c.pinta(ran, '#7d7062', 0.96, 0.0)
    c.pinta(ran * paso(0.6, 1.8, c.ruido(0.006, 0.20, c.s + 31, beta=1.2)) * 0.85, '#231f1c', 0.95, 0.0)
    c.pinta(paso(ancho * 2.6, ancho, np.abs(r - R0)) * paso(0.2, 1.6, c.ruido(0.006, 0.06, c.s + 32)) * 0.55, '#8b6b50', 0.95, 0.0)
    c.z -= ran * 0.0025
    return ran


def tapa_saneamiento(c):
    """SANEAMIENTO: escalones concéntricos, la palabra en el arco de arriba y fundición gastada en el disco (035)."""
    r, a = polar(c)
    b = 0.7 / c.ppm
    m = paso(0.341 + b, 0.341 - b, r)
    alto = paso(0.311 - b, 0.311 + b, r)
    for r0, r1 in ((0.262, 0.298), (0.236, 0.251), (0.151, 0.167), (0.116, 0.131), (0.090, 0.103)):
        alto = np.maximum(alto, paso(r0 - b, r0 + b, r) * paso(r1 + b, r1 - b, r))
    alto = np.maximum(alto, arco(c, 'SANEAMIENTO', 'palo', 0.046, 0.2015, xs=1.02, sep=0.14, maximo=2 * 0.2015 * math.radians(63)))
    letra = np.maximum(arco(c, 'FUNDICIÓN', 'palo', 0.019, 0.060, sep=0.22), arco(c, 'DÚCTIL', 'palo', 0.019, 0.058, True, sep=0.22))
    alto = np.maximum(alto, letra * paso(-1.6, 0.4, c.ruido(0.02, 0.10, c.s + 21)) * 0.8)
    fundicion(c, m, alto, cerca=0.009, tierra=1.0)
    n, h = c.ruido(0.003, 0.02, c.s + 22, beta=0.5), c.ruido(0.02, 0.2, c.s + 23)
    c.pinta(paso(0.092, 0.084, r) * (1 - alto) * np.clip(0.62 + 0.15 * h + 0.12 * n, 0, 1), '#76604f', 0.93, 0.05)
    # el paño liso de abajo se queda oscuro en medio; por un lado, cal seca en los escalones de fuera
    lado = paso(-0.2, 0.9, np.cos(a - 2.0) + 0.25 * h)
    c.pinta(lado * (1 - alto) * paso(0.226, 0.254, r) * m * np.clip(0.72 + 0.2 * h + 0.12 * n, 0, 1), '#cbc5b9', 0.95, 0.0)
    corros(c, m * paso(0.03, 0.10, r) * (1 - 0.6 * alto), c.s + 24, 0.52)
    cerco(c, r, 0.305, 0.0034)


def suaviza(P, n=2):
    """Redondea un contorno cerrado (Chaikin)."""
    for _ in range(n):
        P = [q for (x0, y0), (x1, y1) in zip(P, P[1:] + P[:1]) for q in ((x0 * .75 + x1 * .25, y0 * .75 + y1 * .25), (x0 * .25 + x1 * .75, y0 * .25 + y1 * .75))]
    return P


def perdiz(c, x0, y0, H):
    """Perdiz de pie, de perfil, mirando a la derecha. Dibujo de aquí: silueta, patas y surcos del ala. H: alto en metros."""
    cuerpo = [(.33, -.40), (.25, -.36), (.23, -.33), (.24, -.25), (.27, -.15), (.27, -.02), (.22, .10), (.12, .20), (-.02, .27), (-.14, .33), (-.25, .43), (-.33, .47),
              (-.33, .40), (-.29, .28), (-.27, .14), (-.21, .00), (-.10, -.12), (.01, -.20), (.07, -.28), (.09, -.38), (.14, -.46), (.21, -.47), (.25, -.44)]
    ala = [[(.10, -.12), (.02, -.02), (-.08, .10), (-.20, .27)], [(.17, -.02), (.10, .10), (-.02, .19), (-.17, .28)], [(.02, -.10), (-.08, .02), (-.17, .15)]]
    e = lambda q, k: [((x0 + x * H) * k, (y0 + y * H) * k) for x, y in q]  # noqa: E731
    pata = lambda x, d: [[(x, .20), (x + .015, .34), (x - .01 + d, .45)], [(x - .01 + d, .45), (x + .10 + d, .47)], [(x - .01 + d, .45), (x + .07 + d, .50)], [(x - .01 + d, .45), (x - .07 + d, .47)]]  # noqa: E731
    m = c.trazo(lambda d, k: (d.polygon(e(suaviza(cuerpo), k), fill=255),
                              [d.line(e(q, k), fill=255, width=max(1, int(.034 * H * k)), joint='curve') for x, w in ((-.02, .02), (.09, .0)) for q in pata(x, w)]))
    s = c.trazo(lambda d, k: ([d.line(e(q, k), fill=255, width=max(1, int(.020 * H * k)), joint='curve') for q in ala], d.ellipse([*e([(.165, -.415)], k)[0], *e([(.195, -.385)], k)[0]], fill=255)))
    return m * (1 - 0.85 * s)


def tapa_agua(c):
    """ALCANTARILLADO / AGUA POTABLE-ALBANCHEZ: paño liso con dos cartelas hundidas, surcos en losange y la perdiz (031, 037)."""
    r, a = polar(c)
    b = 0.7 / c.ppm
    m = paso(0.341 + b, 0.341 - b, r)
    u, v = c.x - c.W / 2, c.y - c.H / 2
    alto = np.ones_like(r)
    hunde = lambda q: np.minimum(alto, 1 - q)  # noqa: E731
    R, letras = 0.243, np.zeros_like(r)
    for abajo, txt, g, xs in ((False, 'ALCANTARILLADO', 47, 0.86), (True, 'AGUA POTABLE-ALBANCHEZ', 66, 0.80)):
        f = np.arctan2(u, -v if not abajo else v)
        d = np.hypot(np.maximum(np.abs(f) - math.radians(g), 0) * R, r - R)
        alto = hunde(paso(0.0345 + b, 0.0345 - b, d))
        letras = np.maximum(letras, arco(c, txt, 'palon', 0.044, R, abajo, xs=xs, sep=0.10, maximo=2 * R * math.radians(g) * 1.10))
    alto = hunde(paso(0.0026 + b, 0.0026 - b, np.abs(r - 0.1935)))
    dentro = paso(0.1935, 0.1915, r)
    for ang, p, d0 in ((-3.0, 0.0375, 0.010), (68.0, 0.0420, 0.004)):                             # dos familias de surcos
        t = math.radians(ang)
        q = (-u * math.sin(t) + v * math.cos(t) + d0) / p
        alto = hunde(paso(0.0021 + b, 0.0021 - b, np.abs(q - np.round(q)) * p) * dentro)
    y0 = 0.010
    alto = hunde(c.marco(c.W / 2 - 0.059, c.H / 2 + y0 - 0.074, c.W / 2 + 0.059, c.H / 2 + y0 + 0.074, 0.002))
    alto = np.maximum(alto, np.maximum(np.clip(letras * 1.25, 0, 1), perdiz(c, c.W / 2 - 0.001, c.H / 2 + y0, 0.122)))
    fundicion(c, m, alto, cerca=0.011, tierra=1.0)
    corros(c, m * paso(0.19, 0.21, r) * alto, c.s + 24, 0.30, lmax=0.12)
    cerco(c, r, 0.3115, 0.0034)


def farola(d, k, x, y, h):
    """Emblema del alumbrado: farola con su resplandor."""
    P = lambda *q: [((x + a * h) * k, (y + b * h) * k) for a, b in q]  # noqa: E731
    w = max(1, int(.07 * h * k))
    d.line(P((0, .50), (0, -.12)), fill=255, width=w)
    d.line(P((-.16, .50), (.16, .50)), fill=255, width=w)
    d.polygon(P((-.15, -.12), (.15, -.12), (.21, -.40), (-.21, -.40)), fill=255)
    for a in (-1, 1):
        for b0, b1 in ((-.30, -.36), (-.18, -.16), (-.06, .03)):
            d.line(P((.30 * a, b0), (.48 * a, b1)), fill=255, width=max(1, int(.05 * h * k)))


def tapa_alumbrado(c):
    """Tapa cuadrada de alumbrado (066): 42 cm de hierro pardo a cuadritos, recibida en una corona de mortero gris cuarteado."""
    b = 0.7 / c.ppm
    s, az = c.s, c.az
    u, v = c.x - c.W / 2, c.y - c.H / 2
    q = np.maximum(np.abs(u), np.abs(v))
    # corona de mortero: a llana, con los cantos rotos
    n = c.suave(0.08, 0.5, s + 41)
    f = c.ruido(0.004, 0.03, s + 42, beta=0.8)
    d = (np.abs(u) ** 5 + np.abs(v) ** 5) ** (1 / 5)
    ext = 0.284 + 0.012 * n + 0.0022 * f
    mor = paso(0.0016, -0.0016, d - ext)
    c.echa(mor, '#a39c92', 0.94)
    c.tine(mor * paso(-1.3, 1.6, c.ruido(0.05, 0.4, s + 43)) * 0.6, (0.82, 0.79, 0.75))
    c.tine(mor * paso(0.3, 1.8, c.ruido(0.003, 0.010, s + 44, beta=0.2)) * 0.5, 0.74)
    c.z += mor * (0.004 * paso(0, 0.02, ext - d) + 0.0007 * c.ruido(0.03, 0.2, s + 45) + 0.00025 * f)
    R = []
    for x, y, g in ((0.11, -0.21, -1.4), (-0.21, -0.12, 3.0), (-0.21, 0.17, 2.7), (0.06, 0.21, 1.7), (0.21, 0.10, 0.2), (0.21, -0.17, -0.5), (-0.10, 0.21, 1.4)):
        R.append((camino(az, c.W / 2 + x, c.H / 2 + y, g, 0.10, 0.45, 0.006), 1.0))
    raja(c, R, 0.0022, mor)
    # la tapa
    T = 0.209
    k = c.ppm
    m = c.marco(c.W / 2 - T, c.H / 2 - T, c.W / 2 + T, c.H / 2 + T, 0.004)
    c.tine(paso(T + 0.010, T, q) * (1 - m) * 0.6, 0.45)
    p = 0.0166
    g = np.maximum(np.abs((u / p + 0.5) % 1 - 0.5), np.abs((v / p + 0.5) % 1 - 0.5)) * p
    alto = np.maximum(paso(0.0056 + b, 0.0056 - b, g) * (q < 0.190), paso(0.196 - b, 0.196 + b, q))
    cart = c.marco(c.W / 2 - 0.058, c.H / 2 - 0.166, c.W / 2 + 0.058, c.H / 2 - 0.066, 0.003)
    pie = c.marco(c.W / 2 - 0.108, c.H / 2 + 0.108, c.W / 2 + 0.108, c.H / 2 + 0.133, 0.002)
    liso = np.maximum(c.marco(c.W / 2 - 0.100, c.H / 2 + 0.034, c.W / 2 + 0.100, c.H / 2 + 0.058, 0.002), c.marco(c.W / 2 - 0.022, c.H / 2 - 0.030, c.W / 2 + 0.022, c.H / 2 + 0.018, 0.004))
    alto = np.maximum(alto * (1 - np.maximum(cart, pie)), liso * 0.9)
    letra = c.trazo(lambda d_, k_: farola(d_, k_, c.W / 2, c.H / 2 - 0.114, 0.050))
    for t, y, h in (('ALUMBRADO', -0.152, 0.0160), ('PÚBLICO', -0.079, 0.0160)):
        letra = np.maximum(letra, c.letras(t, 'palo', h, c.W / 2, c.H / 2 + y, sep=0.10, maximo=0.104))
    letra = np.maximum(letra, c.letras('EN 124  B 125', 'palo', 0.0150, c.W / 2, c.H / 2 + 0.1205, sep=0.18, maximo=0.19))
    alto = np.maximum(alto, letra)
    a0, c0, r0, t0, z0 = (getattr(c, i).copy() for i in ('a', 'c', 'r', 't', 'z'))
    c.z[:] = 0
    fundicion(c, m, alto, 0.0022, '#594b47', 0.004, 0.62, 0.55)
    for i in (-1, 1):                                           # los dos ojos de la llave
        o = c.marco(c.W / 2 + i * 0.009 - 0.0045, c.H / 2 - 0.024, c.W / 2 + i * 0.009 + 0.0045, c.H / 2 + 0.010, 0.004)
        c.pinta(o, '#120f0d', 0.95, 0)
        c.z -= o * 0.003
    cal = paso(0.2, 1.4, c.ruido(0.03, 0.25, s + 46, beta=1.3) + 9 * (-u - 0.13)) * (1 - alto) * (1 - cart)       # cal en los surcos de un lado
    c.pinta(cal * m * 0.65, '#bdb3aa', 0.95, 0.0)
    cerco(c, q, 0.2015, 0.0022)
    for i, x in (('c', c0), ('r', r0), ('t', t0), ('z', z0)):   # fuera de la tapa, el mortero como estaba
        w = m[..., None] if x.ndim == 3 else m
        setattr(c, i, x * (1 - w) + getattr(c, i) * w)
    c.a = np.maximum(a0, m)


def brote(c, x, y, n, largo, s):
    """Hierba verde que asoma por un hueco: hojas estrechas que se abren y caen."""
    az = random.Random(s)
    H = []
    for _ in range(n):
        a, L = az.uniform(0, 2 * math.pi), largo * az.uniform(0.45, 1)
        x0, y0 = x + az.gauss(0, largo * 0.30), y + az.gauss(0, largo * 0.12)
        g = az.uniform(-0.5, 0.5)
        P = [(x0 + math.cos(a + g * t) * L * t, y0 + math.sin(a + g * t) * L * t * 0.62) for t in (0, .25, .5, .75, 1)]
        H.append((P, az.uniform(0.0022, 0.0045), az.randrange(5)))
    todo = np.zeros_like(c.a)
    for q, col in enumerate(('#46602c', '#56713a', '#3a5228', '#6a7f42', '#827f4c')):
        m = c.trazo(lambda d, k: [d.line([(P[i][0] * k, P[i][1] * k), (P[i + 1][0] * k, P[i + 1][1] * k)], fill=255, width=max(1, int(w * k * (1, 1.1, .85, .5)[i]))) for P, w, e in H if e == q for i in range(4)])
        c.tine(np.clip(mueve(difumina(m, 1.6), 2, -3) - m, 0, 1) * 0.55, 0.45)
        c.pinta(m, col, 0.72, 0.0, 0.002)
        c.tine(m * paso(0.0, 1.5, c.ruido(0.003, 0.02, s + q)) * 0.35, 0.72)
        todo = np.maximum(todo, m)
    return todo


def rejilla(c):
    """Un tramo de reja de desagüe (024, 027): cerco de angular oxidado y pletinas lisas de 65 mm cada 98, con la tierra del fondo a la vista."""
    b = 0.7 / c.ppm
    s = c.s
    y = np.minimum(c.y, c.H - c.y)
    n = int(round(c.W / 0.098))
    p = c.W / n
    e = (c.x / p % 1 - 0.5) * p                                 # distancia al eje de la pletina
    g, f, h = c.ruido(0.06, 0.5, s + 2), c.ruido(0.003, 0.02, s + 3, beta=0.4), c.ruido(0.006, 0.05, s + 5, est=8, ang=math.pi / 2)
    c.echa(np.ones_like(c.a), '#35342f', 0.98, 0.0)             # el fondo: tierra gris y chinas, en sombra bajo cada pletina
    c.tine(paso(-1.2, 1.4, c.ruido(0.03, 0.25, s)) * 0.8, 0.55)
    c.pinta(paso(0.5, 2.0, c.ruido(0.004, 0.06, s + 1, beta=0.7)) * 0.8, '#5b564b', 0.98)
    c.pinta(salpica(c, s + 11, 190, lambda a: (a.uniform(0, c.W), a.uniform(0.04, c.H - 0.04)), 0.0022, 0.0085), '#6b665b', 0.95)
    c.tine(paso(0.004, -0.006, np.abs(e) - 0.0425) * 0.62, 0.42)
    for x, yy, m_, L in ((2, 0.30, 26, 0.060), (3, 0.24, 14, 0.045), (7, 0.15, 15, 0.050)):
        brote(c, x * p, yy, m_, L, s + 60 + x)
    lar = paso(0.0165 - b, 0.0165 + b, y) * paso(0.0275 + b, 0.0275 - b, y)                        # el larguero de la reja
    pl = paso(0.5, -0.5, (np.abs(e) - 0.0325) * c.ppm) * paso(0.0165 - b, 0.0165 + b, y)
    ang = paso(0.0100 + b, 0.0100 - b, y)
    alto = np.maximum(np.maximum(pl, lar), ang)
    som = np.clip(mueve(difumina(pl, 0.0025 * c.ppm), 0.006 * c.ppm, 0), 0, 1) * (1 - alto)
    c.tine(som * 0.75, 0.40)
    c.pinta(pl, '#515256', 0.55, 0.10)
    c.tine(pl * paso(-1.5, 1.5, g + 0.4 * h) * 0.55, (1.30, 1.18, 1.05))
    c.pinta(pl * paso(0.6, 2.4, h + 0.4 * f) * 0.40, '#6e6e70', 0.44, 0.20)                        # rozado de las ruedas, a lo largo
    c.pinta(pl * paso(1.0, 2.6, -g + 0.7 * h + 0.6 * f) * 0.45, '#5f554e', 0.80, 0.12)
    c.pinta(pl * np.exp(-((np.abs(e) - 0.0318) / 0.0014) ** 2) * np.clip(0.75 + 0.3 * g + 0.2 * f, 0, 1), '#6b4938', 0.90, 0.10)
    for q, col in ((lar, '#5a4b44'), (ang, '#4e4a48')):
        c.pinta(q, col, 0.80, 0.18)
        c.pinta(q * paso(-0.8, 1.6, c.ruido(0.004, 0.15, s + 12, beta=1.0)) * 0.7, '#6a4938', 0.92, 0.08)
        c.pinta(q * paso(0.8, 2.6, c.ruido(0.004, 0.12, s + 13, beta=0.9)) * 0.5, '#8f8578', 0.95, 0.0)
    ran = paso(0.0100 - b, 0.0100 + b, y) * paso(0.0165 + b, 0.0165 - b, y)
    c.pinta(ran, '#1c1815', 0.97, 0.0)
    c.pinta(ran * paso(0.2, 1.2, c.ruido(0.02, 0.2, s + 14)) * 0.8, '#6f6152', 0.97, 0.0)
    c.z = difumina(alto, 0.8) * 0.0045 + f * alto * 0.00005
    c.z += lar * 0.0006


def sumidero(c):
    b = 0.7 / c.ppm
    u, v = c.x - c.W / 2, c.y - c.H / 2
    q = np.maximum(np.abs(u), np.abs(v))
    m = c.marco(0.004, 0.004, c.W - 0.004, c.H - 0.004, 0.006)
    ran = paso(0.0075 + b, 0.0075 - b, np.abs((u / 0.034) % 1 - 0.5) * 0.034) * (np.abs(v) < 0.105) * (np.abs(u) < 0.103) * (np.abs(v) > 0.010)
    fundicion(c, m, 1 - ran)
    c.pinta(ran, '#1b1815', 0.98, 0.0)
    c.pinta(ran * paso(0.6, 1.6, c.ruido(0.01, 0.10, c.s + 41)) * 0.8, '#4b4337', 0.98, 0.0)
    c.z -= ran * 0.002
    cerco(c, q, 0.1235, 0.0026)


def tapa_contador(c):
    """Arqueta del contador: AGUA, sobre estriado en losange."""
    b = 0.7 / c.ppm
    u, v = c.x - c.W / 2, c.y - c.H / 2
    q = np.maximum(np.abs(u), np.abs(v))
    m = c.marco(0.004, 0.004, c.W - 0.004, c.H - 0.004, 0.006)
    p, t = (u + v) / math.sqrt(2) / 0.020, (u - v) / math.sqrt(2) / 0.020
    alto = paso(0.0026 - b, 0.0026 + b, np.minimum(np.abs(p % 1 - 0.5), np.abs(t % 1 - 0.5)) * 0.020) * (np.maximum(np.abs(u) - .098, np.abs(v) - .036) > 0) * (q < 0.118)
    alto = np.maximum(alto, paso(0.119 - b, 0.119 + b, q))
    alto = np.maximum(alto, c.letras('AGUA', 'palo', 0.044, c.W / 2, c.H / 2, sep=0.16, maximo=0.172))
    fundicion(c, m, alto, cerca=0.006, tierra=0.9)
    cerco(c, q, 0.1245, 0.0026)


def llave_paso(c):
    r, _ = polar(c)
    b = 0.7 / c.ppm
    m = paso(0.074 + b, 0.074 - b, r)
    alto = np.maximum(paso(0.053 - b, 0.053 + b, r), arco(c, 'AGUA', 'palo', 0.018, 0.036, sep=0.25))
    alto = np.maximum(alto, paso(0.0080 + b, 0.0080 - b, r))
    alto = np.maximum(alto, arco(c, 'POTABLE', 'palo', 0.014, 0.037, True, sep=0.2))
    fundicion(c, m, alto, 0.0018, cerca=0.003, tierra=0.9)
    cerco(c, r, 0.0585, 0.0018)


def aro_mortero(c):
    """Corona de mortero con la que se recibe el cerco: clara, alisada a mano, cuarteada y con el canto comido (031, 037)."""
    r, a = polar(c)
    s, az = c.s, c.az
    ext = 0.430 + 0.013 * c.suave(0.12, 0.6, s, beta=1.6) + 0.0030 * c.ruido(0.004, 0.05, s + 1, beta=0.9)
    m = paso(0.0016, -0.0016, r - ext) * paso(-0.002, 0.002, r - 0.338)
    c.echa(paso(0.030, 0.0, r - ext) * 0.35 * paso(-1.0, 1.0, c.ruido(0.004, 0.05, s + 5, beta=0.7)) * paso(0.338, 0.342, r), '#a59b90', 0.96)     # lechada que manchó las piezas
    mortero(c, m, ext - r, s, '#9a8f86')
    R = []
    for i in range(13):
        t = i * 2 * math.pi / 13 + az.uniform(-0.2, 0.2)
        R.append((camino(az, c.W / 2 + 0.340 * math.cos(t), c.H / 2 + 0.340 * math.sin(t), t, az.uniform(0.07, 0.10), 0.5, 0.006), 1.0))
        if az.random() < 0.7:                                   # las que van a lo largo del aro
            q, d = t + 0.10, az.uniform(0.360, 0.405)
            P = [(c.W / 2 + (d + 0.006 * math.sin(k * 1.7) + az.gauss(0, 0.002)) * math.cos(q + k * 0.022), c.H / 2 + (d + 0.006 * math.sin(k * 1.7) + az.gauss(0, 0.002)) * math.sin(q + k * 0.022)) for k in range(az.randint(5, 16))]
            R.append((P, 0.7))
    raja(c, R, 0.0021, m)
    c.tine(paso(0.026, 0.0, r - 0.338) * m * 0.45, (0.74, 0.62, 0.52))


def mortero(c, m, d, s, color, polvo=TIERRA):
    """Mortero o cemento viejo en el suelo: nubes, árido asomando, poros y arenilla. d: metros que faltan hasta el canto."""
    n, f = c.ruido(0.05, 0.6, s + 61, beta=1.3), c.ruido(0.002, 0.03, s + 62, beta=0.7)
    c.echa(m, color, 0.94)
    c.tine(m * paso(-1.6, 1.6, n + 0.3 * f) * 0.7, (0.82, 0.79, 0.76))
    c.tine(m * paso(-0.5, 2.2, f) * 0.40, 0.76)
    c.tine(m * paso(-0.5, 2.2, -f) * 0.30, 1.20)
    c.pinta(m * paso(0.4, 1.9, c.ruido(0.04, 0.5, s + 63) + 0.5 * f) * 0.45, polvo, 0.97)
    k = int(2600 * c.W * c.H)
    q = salpica(c, s + 64, k, lambda a: (a.uniform(0, c.W), a.uniform(0, c.H)), 0.0012, 0.0055) * m
    c.pinta(q * 0.55, '#6d675f', 0.85)
    c.pinta(salpica(c, s + 65, k // 2, lambda a: (a.uniform(0, c.W), a.uniform(0, c.H)), 0.0012, 0.0045) * m * 0.6, '#c3bcb0', 0.9)
    p = salpica(c, s + 66, k // 4, lambda a: (a.uniform(0, c.W), a.uniform(0, c.H)), 0.0012, 0.0040) * m
    c.tine(p * 0.7, 0.40)
    c.tine(m * paso(0.012, 0.0, d) * 0.35, 0.72)                 # el canto, gastado y sucio
    c.z += m * (0.0035 * paso(0, 0.014, d) + 0.0007 * n + 0.00022 * f + 0.0005 * q - 0.0012 * p)


# ------------------------------------------------------------------------------------------------ agua que baja
def alero(c, bocas, s):
    """Chorreo de un tejado de teja (028, 030): manchas anchas ocre anaranjadas, blandas, que se pierden hacia abajo, y un mechón pardo bajo cada boca."""
    az = random.Random(s)
    cero = lambda: np.zeros((c.h, c.w), F)  # noqa: E731
    ancha, hilo, ne = cero(), cero(), cero()
    p = c.W / bocas
    grupo = [az.random() ** 1.5 for _ in range(bocas)]
    for i in range(bocas):
        x = (i + 0.5) * p + az.gauss(0, 0.015)
        w = 0.55 * grupo[i] + 0.45 * grupo[(i + 1) % bocas]     # las que escurren mucho van juntas
        L = 0.60 + 2.3 * w * az.uniform(0.6, 1)
        e = 0.05 + 0.10 * w
        cae = np.clip(1 - c.y / L, 0, 1)
        ancha += (0.30 + 0.70 * w) * np.exp(-(c.dx(x + 0.03 * np.sin(c.y * 1.7 + i)) / (e * (1.25 - 0.35 * cae))) ** 2) * cae ** 1.05
        for _ in range(2):
            hilo = np.maximum(hilo, c.chorro(x + az.gauss(0, p * 0.22), 0.0, L * az.uniform(0.4, 1.0), az.uniform(0.012, 0.040), az.randrange(1 << 30), az.uniform(0.25, 0.8) * (0.4 + 0.6 * w), 0.4))
        t = c.y / (0.07 + 0.26 * w * az.uniform(0.4, 1))
        ne = np.maximum(ne, (0.45 + 0.55 * w) * np.exp(-(c.dx(x) / (0.026 * (1.2 - 0.5 * np.clip(t, 0, 1)))) ** 2) * np.clip(1 - t, 0, 1) ** 1.2)
    n = c.ruido(0.06, 0.8, s + 2, beta=1.2)
    v = c.ruido(0.03, 0.30, s + 1, est=7, ang=math.pi / 2, beta=1.0)
    f = c.ruido(0.011, 0.06, s + 3, beta=0.6)
    velo = paso(1.1, 0.0, c.y + 0.25 * n) * 0.22
    d = np.clip(1 - np.exp(-1.15 * (ancha * (0.95 + 0.28 * v + 0.22 * n) + velo)), 0, 1)
    d = np.clip(d * (1 + 0.10 * f) + 0.45 * difumina(hilo, 1.0) * (0.4 + 0.6 * d), 0, 1) * paso(0.0, 0.30, c.H - c.y)
    c.echa(d * 0.80, '#bb9864', 0.94)
    c.tine(paso(0.35, 0.95, d) * 0.65, (0.80, 0.68, 0.54))
    q = np.clip(ne * (0.9 + 0.2 * f) + 0.28 * paso(0.09, 0.0, c.y + 0.03 * n), 0, 1)
    c.echa(q * 0.72, '#6a5a48', 0.96)


def churrete_alero_a(c):
    alero(c, 12, c.s)


def churrete_alero_b(c):
    alero(c, 12, c.s + 77)


def chorreo(c, x, ancho, largo, color, k=0.8, negro=0.5, n=9):
    """Chorro ancho y sucio hecho de muchos hilos."""
    az = c.az
    m = c.chorro(x, 0.0, largo, ancho, az.randrange(1 << 30), 0.75, 0.5)
    for _ in range(n):
        m = np.maximum(m, c.chorro(x + az.gauss(0, ancho * 0.26), 0.0, largo * az.uniform(0.35, 1.0), ancho * az.uniform(0.10, 0.40), az.randrange(1 << 30), az.uniform(0.3, 0.9), 0.3))
    v = c.ruido(0.015, 0.12, c.s + 1, est=7, ang=math.pi / 2, beta=0.9)
    g = c.ruido(0.008, 0.05, c.s + 3, beta=0.6)
    halo = np.exp(-((c.x - x) / (ancho * 0.62)) ** 2) * np.clip(1 - c.y / largo, 0, 1) ** 1.2
    d = np.clip(difumina(m, 1.8) * 0.55 * (0.92 + 0.2 * v) + 0.45 * halo * (1 + 0.25 * v), 0, 1) * paso(-3.4, 0.0, g + 0.4)
    c.echa(d * k, color, 0.94)
    c.tine(paso(0.35, 0.95, d) * 0.7, (0.70, 0.63, 0.54))
    q = c.chorro(x, 0.0, largo * 0.55, ancho * 0.65, az.randrange(1 << 30), 1, 0.2) * (0.85 + 0.2 * v) * paso(-2.6, 0.4, g)
    c.echa(difumina(q, 1.5) * negro, '#46443a', 0.96)


def churrete_bajante(c):
    chorreo(c, c.W / 2, 0.20, 1.72, '#a78d69', 0.80, 0.60)


def churrete_gargola(c):
    chorreo(c, c.W / 2, 0.30, 2.02, '#9c8767', 0.85, 0.85, 14)
    v = c.chorro(c.W / 2, 0.0, 1.5, 0.13, c.s + 9, 1, 0.1) * paso(-0.5, 1.0, c.ruido(0.01, 0.08, c.s + 8))
    c.echa(v * 0.55, '#565b3a', 0.95)


def alfeizar(c, s):
    """Bajo un alféizar: los dos churretes de las esquinas y un velo desigual entre medias."""
    az = random.Random(s)
    v = c.ruido(0.015, 0.14, s, est=6, ang=math.pi / 2, beta=1.0)
    n = c.ruido(0.05, 0.4, s + 1)
    g = c.ruido(0.006, 0.05, s + 2, beta=0.6)
    m, halo = np.zeros_like(v), np.zeros_like(v)
    for x in (0.10, c.W - 0.10):
        w = az.uniform(0.55, 1)
        for _ in range(3):
            m = np.maximum(m, c.chorro(x + az.gauss(0, 0.020), 0.0, 0.76 * w * az.uniform(0.6, 1), az.uniform(0.02, 0.05), az.randrange(1 << 30), az.uniform(0.6, 1), 0.3))
        cae = np.clip(1 - c.y / (0.80 * w), 0, 1)
        halo = np.maximum(halo, np.exp(-((c.x - x) / (0.045 * (1.3 - 0.4 * cae))) ** 2) * cae ** 1.2)
    for _ in range(9):
        x, L, e = az.uniform(0.14, c.W - 0.14), az.uniform(0.10, 0.50), az.uniform(0.02, 0.06)
        halo = np.maximum(halo, np.exp(-((c.x - x) / e) ** 2) * np.clip(1 - c.y / L, 0, 1) ** 1.2 * az.uniform(0.2, 0.6))
        m = np.maximum(m, c.chorro(x, 0.0, L * az.uniform(0.7, 1.2), az.uniform(0.006, 0.018), az.randrange(1 << 30), az.uniform(0.2, 0.55), 0.3))
    lado = paso(0.03, 0.07, c.x) * paso(0.03, 0.07, c.W - c.x)
    d = np.clip(0.50 * difumina(m, 1.0) + 0.55 * halo * (1 + 0.22 * v) + 0.20 * paso(0.22, 0.0, c.y + 0.08 * n) * (1 + 0.3 * v), 0, 1) * lado * paso(-3.6, -0.2, g)
    c.echa(d * 0.80, '#85765f', 0.95)
    c.tine(paso(0.4, 0.95, d) * 0.8, (0.62, 0.57, 0.50))


def alfeizar_a(c):
    alfeizar(c, c.s)


def alfeizar_b(c):
    alfeizar(c, c.s + 5)


def oxido(c, xs, largo, ancho):
    """Óxido que escurre del empotre de una reja: costra parda en el nacimiento, naranja debajo y té aguado al final."""
    az = c.az
    m, foco, halo = (np.zeros((c.h, c.w), F) for _ in range(3))
    for x in xs:
        L = largo * az.uniform(0.6, 1)
        for q in (1.0, az.uniform(0.35, 0.7), az.uniform(0.2, 0.5)):
            m = np.maximum(m, c.chorro(x + az.gauss(0, ancho * 0.12) * (q < 1), 0.004, L * q, ancho * (0.42 if q == 1 else az.uniform(0.12, 0.35)), az.randrange(1 << 30), 1.0 if q == 1 else az.uniform(0.5, 0.9), 0.35))
        t = np.clip(c.y / L, 0, 1)
        halo = np.maximum(halo, np.exp(-((c.x - x) / (ancho * (0.42 - 0.12 * t))) ** 2) * (1 - t) ** 1.8)
        foco = np.maximum(foco, np.exp(-(np.hypot(c.x - x, (c.y - 0.010) * 0.55) / (ancho * 0.26)) ** 2))
    g = c.ruido(0.002, 0.02, c.s, beta=0.6)
    v = c.ruido(0.006, 0.05, c.s + 1, est=6, ang=math.pi / 2, beta=0.9)
    t = np.clip(c.y / largo, 0, 1)
    d = np.clip(difumina(m, 1.0) * 0.75 * (1 + 0.12 * v) + halo * 0.60 * (1 + 0.2 * v), 0, 1) * paso(-3.6, -0.4, g)
    c.echa(d * 0.92, '#9c6231', 0.93)
    c.c *= 1 + (np.clip(1 - 1.8 * t, 0, 1) * d)[..., None] * (np.array([0.72, 0.58, 0.46], F) - 1)
    c.c += (lin('#b98e5e') - c.c) * (paso(0.35, 0.9, t))[..., None]
    c.echa(np.clip(foco * 1.25 * (1 + 0.10 * g), 0, 1) * 0.92, '#57331d', 0.95, sube=0.0006)


def oxido_a(c):
    oxido(c, (0.055, 0.14, 0.225), 0.80, 0.042)


def oxido_b(c):
    oxido(c, (0.05,), 0.57, 0.040)


def oxido_c(c):
    oxido(c, (0.044, 0.060), 0.50, 0.030)


# ------------------------------------------------------------------------------------------------ humedad, cal y verdín
def humedad(c, s, hasta):
    """Humedad que sube del suelo: mancha parda de borde dentado, orla de sales y la cal caída abajo (047, 030)."""
    n = c.suave(0.10, 1.2, s, beta=1.2)
    f = c.ruido(0.015, 0.12, s + 1)
    g = c.ruido(0.008, 0.02, s + 2, beta=0.2)
    y = c.H - c.y                                              # altura sobre el suelo
    tope = hasta * (1 + 0.42 * n) + 0.022 * f
    e = tope - y
    m = paso(-0.03, 0.10, e)
    c.echa(m * (0.40 + 0.28 * paso(0.7, 0.0, y / hasta)) * (1 + 0.10 * f), '#8c8071', 0.95)
    c.echa(np.exp(-((e - 0.015) / 0.030) ** 2) * paso(-1.0, 0.8, f) * 0.45, '#6f6456', 0.95)   # cerco de la marea
    sal = np.exp(-((e - 0.09) / 0.05) ** 2) * paso(0.1, 1.3, c.ruido(0.010, 0.07, s + 3))
    c.echa(sal * 0.70, '#e4e0d6', 0.98, sube=0.0006)
    # cal caída a placas
    q = (0.40 * hasta * (1 + 0.8 * n) + 0.06 * c.suave(0.05, 0.35, s + 4) - y) / 0.10 + 0.8 * c.suave(0.05, 0.30, s + 5, beta=1.4)
    desconcha(c, paso(0.0, 0.10, q), s + 6)
    b = paso(0.26, 0.0, y + 0.05 * n + 0.02 * f)                 # barro que salpica la lluvia
    c.echa(b * (0.42 + 0.12 * g), '#7d6850', 0.97)
    c.a *= paso(0.0, 0.05, c.y)


def humedad_a(c):
    humedad(c, c.s, 0.52)


def humedad_b(c):
    humedad(c, c.s + 60, 0.36)


def salpica(c, s, n, zona, rmin, rmax):
    """Gotas de cal: redondas las gordas, alargadas las que caen de lado."""
    az = random.Random(s)
    m = np.zeros((c.h, c.w), F)
    P = c.ppm
    for _ in range(n):
        x, y = zona(az)
        r = rmin * (rmax / rmin) ** (az.random() ** 2.2)
        k, a = az.uniform(1, 1.7), az.uniform(0, math.pi)
        R = int(r * 2.2 * P) + 2
        i, j = int(y * P), int(x * P)
        ys, xs = np.arange(i - R, i + R + 1), np.arange(j - R, j + R + 1)
        ok = (ys >= 0) & (ys < c.h)
        if not ok.any():
            continue
        ys = ys[ok]
        u, v = np.meshgrid((xs + 0.5) / P - x, (ys + 0.5) / P - y)
        d = np.hypot((u * math.cos(a) + v * math.sin(a)) / k, -u * math.sin(a) + v * math.cos(a)) / r + 0.10 * np.sin(np.arctan2(v, u) * az.randint(3, 7) + az.random() * 6)
        t = paso(1 + 0.7 / (r * P), 1 - 0.7 / (r * P), d) * min(1, r * P * 1.2)
        if c.gira:
            xs = xs % c.w
        else:
            t = t[:, (xs >= 0) & (xs < c.w)]
            xs = xs[(xs >= 0) & (xs < c.w)]
        m[np.ix_(ys, xs)] = np.maximum(m[np.ix_(ys, xs)], t)
    return m


def cal_suelo(c, s, ancho):
    """Cal que ha ido cayendo al pie de la pared; el canto de arriba de la celda es la pared."""
    n = c.suave(0.08, 0.9, s, beta=1.1)
    f = c.ruido(0.010, 0.07, s + 1, beta=1.1)
    m = paso(0.025, -0.025, c.y - ancho * (0.62 + 0.38 * n) - 0.022 * f) * paso(-2.4, 0.0, f + 0.9 - c.y / ancho * 0.9)
    m = np.maximum(m * 0.82, salpica(c, s + 2, 330, lambda a: (a.uniform(0, c.W), abs(a.gauss(0, c.H * 0.36))), 0.003, 0.020))
    g = paso(-2.6, 0.2, c.ruido(0.006, 0.03, s + 3, beta=0.5))      # gastada por el paso
    c.echa(m * g * 0.80 * paso(0.0, 0.05, c.H - c.y), '#cbc6ba', 0.94, sube=0.0007)
    c.tine(paso(-0.5, 1.8, c.ruido(0.03, 0.4, s + 4)) * 0.5, (0.84, 0.79, 0.71))


def cal_borde(c):
    cal_suelo(c, c.s, 0.17)


def cal_borde_b(c):
    cal_suelo(c, c.s, 0.09)


def cal_gotas(c):
    m = salpica(c, c.s, 190, lambda a: (c.W / 2 + a.gauss(0, 0.13), c.H / 2 + a.gauss(0, 0.13)), 0.002, 0.024)
    m = np.maximum(m, c.mancha(c.W / 2 - 0.05, c.H / 2 + 0.03, 0.07, c.s + 1, 0.9, 0.05) * 0.85)
    c.echa(m * paso(-2.0, 0.2, c.ruido(0.006, 0.02, c.s + 2, beta=0.2) + 0.3) * 0.9 * paso(0, 0.04, c.canto()), '#d6d2c6', 0.94, sube=0.0008)


def verdin(c, d, s):
    """Verdín: costra casi negra en lo más mojado y verde apagado hacia fuera. d: 0-1, cuánta agua le llega."""
    f = c.ruido(0.012, 0.12, s, beta=1.1)
    g = c.ruido(0.005, 0.02, s + 1, beta=0.4)
    m = paso(0.02, 0.85, d + 0.13 * f)
    c.echa(m * 0.62 * paso(-3.0, 0.0, g + 0.4), '#7b785e', 0.92)
    k = paso(0.40, 1.05, d + 0.17 * f + 0.05 * g)
    c.echa(k * 0.80, '#3b3b2d', 0.82)
    c.pinta(paso(0.9, 1.7, c.ruido(0.015, 0.10, s + 2)) * m * 0.45, '#807a5c', 0.93)
    c.z += k * (0.0012 + 0.0006 * g)


def verdin_muro(c):
    n = c.suave(0.10, 1.0, c.s + 5, beta=1.1)
    v = c.ruido(0.02, 0.12, c.s + 6, est=10, ang=math.pi / 2)
    verdin(c, np.clip(1.15 * (1 - (c.H - c.y) / (0.50 * (1 + 0.45 * n))) + 0.12 * v, 0, 1), c.s)
    c.a *= paso(0.0, 0.08, c.y)


def verdin_suelo(c):
    r, _ = polar(c)
    verdin(c, np.clip(1.05 - r / (0.40 * (1 + 0.24 * c.suave(0.12, 0.8, c.s + 5))), 0, 1), c.s)
    c.a *= paso(0.0, 0.06, c.canto())


def musgo_junta(c):
    """Musgo entre piedras: cojines mullidos que siguen las juntas y se juntan en los rincones."""
    r, _ = polar(c)
    f = c.ruido(0.003, 0.03, c.s + 1, beta=0.6)
    n = np.abs(c.ruido(0.10, 0.30, c.s, beta=1.2))
    k = c.ruido(0.04, 0.25, c.s + 2, beta=1.0)
    h = 0.42 + 0.22 * k - n + 0.07 * f - 1.6 * paso(0.12, 0.25, r + 0.02 * k)      # alto del cojín
    m = paso(0.0, 0.10, h)
    c.echa(paso(-0.16, 0.05, h) * 0.35, '#4b4632', 0.96)         # tierra húmeda alrededor
    c.echa(m * 0.96, '#47462f', 0.96)
    c.tine(m * paso(0.0, 1.6, f) * 0.7, (1.40, 1.30, 1.05))
    c.tine(m * paso(0.0, 1.6, -f) * 0.7, 0.45)
    c.pinta(m * paso(0.5, 1.6, -k + 0.3 * f) * 0.6, '#7a7142', 0.95)    # corros secos
    c.z += m * (0.004 * np.sqrt(np.clip(h * 2, 0, 1)) + 0.0006 * f)


# ------------------------------------------------------------------------------------------------ pared rota y remendada
def desconcha(c, m, s, hondo=0.004, piedra=False):
    """Quita la cal donde m: enfoscado pardo con su árido, canto levantado y algún resto de cal dentro."""
    m = np.clip(m, 0, 1)
    f = c.ruido(0.002, 0.04, s, beta=0.75)
    n = c.ruido(0.05, 0.5, s + 1)
    e = difumina(m, 0.010 * c.ppm)
    labio = np.clip(e * 2, 0, 1) * (1 - m)                       # la cal de alrededor, ahuecada
    c.echa(labio * 0.55 * paso(0.0, 0.5, e), '#c9c2b4', 0.95, sube=0.0012)
    c.echa(m, '#94897a', 0.97)
    c.c *= 1 + m[..., None] * (np.clip(1 + 0.13 * f + 0.12 * n, 0.5, 1.5)[..., None] - 1)
    c.pinta(m * paso(0.7, 1.7, n) * 0.6, '#a69a8d', 0.97)
    ch = salpica(c, s + 7, int(1500 * c.W * c.H), lambda a: (a.uniform(0, c.W), a.uniform(0, c.H)), 0.0012, 0.0050) * m      # chinas
    c.pinta(ch * 0.65, '#6a6359', 0.9)
    c.z += ch * 0.0007
    c.z += m * (-hondo + 0.0003 * f + 0.0008 * n)
    if piedra:                                                  # más hondo, la mampostería
        az = np.random.default_rng(s + 3)
        N = int(c.W * c.H / 0.0135)
        P = np.column_stack([az.random(N) * c.W, az.random(N) * c.H, az.uniform(0.75, 1.3, N)])
        wx, wy = c.ruido(0.02, 0.12, s + 8) * 0.004, c.ruido(0.02, 0.12, s + 9) * 0.004
        q = np.stack([np.hypot((c.dx(x) + wx) * 0.80, c.y + wy - y) / g for x, y, g in P])
        cual = q.argmin(0)
        o = np.sort(q, 0)[:2]
        jun = paso(0.006, 0.024, o[1] - o[0] + 0.0012 * f)
        k = paso(0.20, 0.75, n + 1.2 * (e - 0.55)) * paso(0.80, 1.0, e)
        tono = az.uniform(0.72, 1.18, N).astype(F)[cual]
        calido = az.uniform(-0.10, 0.10, N).astype(F)[cual]
        pie = lin('#83796f') * np.stack([tono * (1 + calido), tono, tono * (1 - calido)], -1)
        c.pinta(k * jun, pie, 0.94)
        c.z += k * (np.sqrt(jun) * 0.0075 - 0.0045 + 0.0008 * f * jun)
        c.tine(k * (1 - jun) * 0.7, 0.62)
    r = paso(1.75, 1.95, c.ruido(0.02, 0.25, s + 4, beta=1.7)) * m * paso(0.0, 0.6, c.H - c.y + 0.2)           # islas de cal que aguantan
    c.pinta(r * 0.92, '#d5d0c4', 0.93, sube=hondo * 0.9)
    c.pinta(m * (1 - r) * paso(0.3, 1.9, c.ruido(0.02, 0.3, s + 5) + 0.4 * f) * 0.35, '#bdb4a6', 0.96)          # lechada pegada al enfoscado
    sombra = np.clip(mueve(e, 0, -0.006 * c.ppm) * -1 + 1, 0, 1) * m
    c.tine(sombra * 0.65, 0.55)                                # arriba, el canto da sombra


def bufado(c, s, x0, y0, r, hondo=0.004, piedra=False, n=7):
    """Contorno de desconchón: varias placas redondeadas que se juntan (025)."""
    az = random.Random(s)
    d = np.full((c.h, c.w), 9.0, F)
    wx, wy = c.suave(r * 0.25, r * 1.5, s + 11, beta=1.8) * r * 0.13, c.suave(r * 0.25, r * 1.5, s + 12, beta=1.8) * r * 0.13
    for i in range(n):
        a, q = az.uniform(0, 6.28), r * (0 if i == 0 else az.uniform(0.35, 0.62))
        k = r * (0.55 if i == 0 else az.uniform(0.22, 0.46))
        d = np.minimum(d, np.hypot(c.x + wx - x0 - q * math.cos(a), (c.y + wy - y0 - q * math.sin(a)) * az.uniform(0.85, 1.2)) / k)
    d = d + 0.075 * c.ruido(max(0.003, r * 0.03), r * 0.9, s + 1, beta=1.45)
    m = paso(1.02, 0.98, d) * paso(0.004, 0.012, c.canto())
    c.echa(paso(1.45, 1.0, d) * (1 - m) * 0.20, '#9a8f7e', 0.95)     # cerco sucio
    desconcha(c, m, s + 2, hondo, piedra)


def desconchon_a(c):
    bufado(c, c.s, c.W / 2, c.H / 2, 0.34, 0.005, True, 9)


def desconchon_b(c):
    bufado(c, c.s, c.W / 2, c.H / 2, 0.25, 0.004, False, 6)


def desconchon_c(c):
    bufado(c, c.s, c.W * 0.42, c.H * 0.42, 0.13, 0.003, False, 4)
    bufado(c, c.s + 9, c.W * 0.70, c.H * 0.74, 0.07, 0.003, False, 3)


def desconchon_bajo(c):
    """Zócalo perdido: se ve la mampostería. El canto de abajo de la celda es el suelo."""
    n = c.suave(0.18, 0.9, c.s, beta=1.3)
    f = c.ruido(0.04, 0.2, c.s + 1, beta=1.4)
    m = paso(-0.012, 0.012, 0.52 + 0.16 * n + 0.05 * f - (c.H - c.y) - 3.4 * np.maximum(0, np.abs(c.x - c.W / 2) - 0.21))
    m *= paso(0.004, 0.012, np.minimum(np.minimum(c.x, c.W - c.x), c.y))
    desconcha(c, m, c.s + 2, 0.005, True)
    c.echa(m * paso(0.22, 0.0, c.H - c.y + 0.04 * n) * 0.5, '#75624c', 0.97)


def camino(az, x, y, ang, largo, tuerce, paso_=0.02):
    P = [(x, y)]
    a = ang
    for _ in range(int(largo / paso_)):
        a += az.gauss(0, tuerce)
        a += (ang - a) * 0.12
        x, y = x + math.cos(a) * paso_, y + math.sin(a) * paso_
        P.append((x, y))
    return P


def raja(c, caminos, ancho, dentro=1.0):
    """Grieta: caminos con grosor que se afina en las puntas; labio claro arriba y sombra dentro."""
    def f(d, k):
        for P, w in caminos:
            n = len(P)
            for i in range(n - 1):
                e = ancho * w * min(1, 4 * (i + 1) / n + 0.15, 3 * (n - i) / n) * (0.65 + 0.7 * abs(math.sin(i * 2.399)))
                q = max(1, e * k)
                d.line([(P[i][0] * k, P[i][1] * k), (P[i + 1][0] * k, P[i + 1][1] * k)], fill=int(255 * min(1, e * k)), width=int(round(q)))
    m = pulso(c.trazo(f, 4), 0.8, 10, c.s + 1) * dentro
    c.echa(np.clip(difumina(m, 0.006 * c.ppm) * 1.7, 0, 1) * 0.30, '#7d7364', 0.95)
    c.echa(np.clip(m * 1.35, 0, 1) * 0.92, '#3f3931', 0.98)
    c.z -= difumina(m, 0.7) * 0.0025
    return m


def grieta_a(c):
    az = c.az
    P = camino(az, 0.05, 0.10, 0.72, 1.28, 0.30)
    R = [(P, 1.0)]
    for i in (14, 27, 41, 52):
        if i < len(P):
            R.append((camino(az, *P[i], 0.72 + az.choice([-1, 1]) * az.uniform(0.5, 1.1), az.uniform(0.10, 0.34), 0.35), 0.55))
    raja(c, R, 0.0030)


def grieta_v(c):
    az = c.az
    P = camino(az, c.W / 2, 0.03, math.pi / 2, 2.02, 0.34)
    P = [(c.W / 2 + (x - c.W / 2) * 0.75, y) for x, y in P]
    R = [(P, 1.0)]
    for i in (16, 34, 47, 66, 82):
        R.append((camino(az, *P[i], math.pi / 2 + az.choice([-1, 1]) * az.uniform(0.5, 1.0), az.uniform(0.08, 0.26), 0.35), 0.5))
    raja(c, R, 0.0032)


def grieta_mapa(c):
    """Cuarteado de la cal vieja: celdas de un palmo que se pierden hacia fuera."""
    az = np.random.default_rng(c.s)
    P = az.random((52, 2)) * c.W
    wx, wy = c.ruido(0.05, 0.3, c.s + 1) * 0.012, c.ruido(0.05, 0.3, c.s + 2) * 0.012
    o = np.sort(np.stack([np.hypot(c.x + wx - a, c.y + wy - b) for a, b in P]), 0)[:2]
    r, _ = polar(c)
    e = o[1] - o[0]
    vive = paso(0.15, 0.55, 1.05 - r / 0.42 + 0.35 * c.ruido(0.08, 0.4, c.s + 3))
    gy, gx = np.gradient(e)                                    # grosor parejo: distancia de verdad a la junta
    e = e / np.maximum(np.hypot(gx, gy) * c.ppm, 0.4)
    m = paso(0.0020, 0.0006, e) * vive * paso(-1.6, 0.2, c.ruido(0.02, 0.2, c.s + 6))
    c.echa(np.exp(-e / 0.004) * vive * 0.22, '#7d7364', 0.95)
    c.echa(m * 0.85, '#4a433a', 0.98)
    c.z -= m * 0.0015


def remiendo(c, s, w, h, color):
    """Remiendo de cemento dado a llana: canto fundido, alguna pasada en arco, árido y lechada alrededor."""
    n = c.suave(0.14, 0.8, s, beta=1.6)
    f = c.ruido(0.006, 0.08, s + 1, beta=1.2)
    u, v = np.abs(c.x - c.W / 2) / w, np.abs(c.y - c.H / 2) / h
    d = (u ** 3.2 + v ** 3.2) ** (1 / 3.2) + 0.10 * n + 0.010 * f
    dentro = paso(0.004, 0.012, c.canto())
    m = paso(1.05, 0.90, d + 0.05 * f) * dentro                     # el canto se afina en unos 8 cm y va a mordiscos: a cuchillo parecía pegado con cinta
    c.echa(paso(1.22, 0.96, d + 0.05 * f) * paso(0.004, 0.05, c.canto()) * 0.40, color, 0.95)
    c.echa(m, color, 0.93)
    g = c.ruido(0.002, 0.03, s + 2, beta=0.7)
    N = c.ruido(0.06, 0.6, s + 8, beta=1.3)
    c.tine(m * paso(-1.6, 1.6, N + 0.25 * g) * 0.7, (0.80, 0.79, 0.78))
    c.tine(m * paso(-0.4, 2.2, g) * 0.35, 0.78)
    c.tine(m * paso(-0.4, 2.2, -g) * 0.25, 1.18)
    q = np.hypot(c.x - c.W * 0.15, c.y - c.H * 1.35) + 0.010 * n    # rebabas de la llana: arcos sueltos, no un peinado
    p = np.sin(q / 0.115 * 2 * math.pi)
    reb = paso(0.90, 0.995, p) * paso(0.2, 1.4, c.ruido(0.10, 0.5, s + 3))
    c.tine(m * reb * 0.25, 1.18)
    c.tine(m * np.roll(reb, 3, 0) * 0.25, 0.78)
    c.pinta(m * paso(0.6, 1.9, c.ruido(0.05, 0.4, s + 4) + 0.3 * g) * 0.30, '#b3aca1', 0.95)
    k = int(1100 * c.W * c.H)
    ar = salpica(c, s + 5, k, lambda a: (a.uniform(0, c.W), a.uniform(0, c.H)), 0.0012, 0.0045) * m
    c.pinta(ar * 0.5, '#6f6a63', 0.9)
    po = salpica(c, s + 6, k // 3, lambda a: (a.uniform(0, c.W), a.uniform(0, c.H)), 0.0012, 0.0040) * m
    c.tine(po * 0.7, 0.45)
    c.tine(m * paso(0.93, 1.0, d) * 0.25, 0.80)
    c.z += m * (0.0045 * paso(1.0, 0.86, d) + 0.0008 * N + reb * 0.0006 + g * 0.00018 - po * 0.0010)
    az = random.Random(s + 7)
    raja(c, [(camino(az, c.W / 2 + az.uniform(-w, w) * 0.7, c.H / 2 - h * 0.9, math.pi / 2 + az.uniform(-0.5, 0.5), h * az.uniform(0.7, 1.7), 0.30), 0.8) for _ in range(2)], 0.0022, m)


def remiendo_a(c):
    remiendo(c, c.s, 0.41, 0.37, '#a39d92')


def remiendo_b(c):
    remiendo(c, c.s, 0.29, 0.24, '#aba498')


def remiendo_cal(c):
    """Brochazos de cal nueva para tapar algo: blanco limpio sobre la pared vieja."""
    s, az = c.s, c.az
    n = c.ruido(0.05, 0.4, s)
    m = np.zeros((c.h, c.w), F)
    for i in range(30):                                        # brochazos cruzados, con las cerdas marcadas en las puntas
        g = az.choice([0.10, -0.25, 0.35, 1.45]) + az.gauss(0, 0.16)
        x, y, L, an = c.W / 2 + az.uniform(-0.17, 0.17), c.H / 2 + az.uniform(-0.24, 0.24), az.uniform(0.20, 0.42), az.uniform(0.030, 0.048)
        u, v = (c.x - x) * math.cos(g) + (c.y - y) * math.sin(g), -(c.x - x) * math.sin(g) + (c.y - y) * math.cos(g)
        cer = ruido(c.h, c.w, 3, 14, s + 20 + i, est=20, ang=g, beta=0.2)
        t = L / 2 - np.abs(u) + 0.028 * cer
        m = np.maximum(m, paso(0.006, -0.002, np.abs(v + 0.006 * n) - an) * paso(-0.02, 0.03, t) * (0.90 + 0.05 * cer))
    m *= paso(0.004, 0.03, c.canto())
    c.echa(m * 0.95, '#e3e0d8', 0.90, sube=0.0006)
    b = c.ruido(0.004, 0.02, s + 2, est=8, ang=0.1)
    c.z += b * 0.00018 * m


def parche_suelo(c):
    """Cemento echado en la calle donde faltan adoquines (027, 031): canto vivo, cuarteado a placas y árido a la vista."""
    s = c.s
    n = c.suave(0.16, 0.9, s, beta=1.6)
    f = c.ruido(0.005, 0.08, s + 1, beta=1.1)
    u, v = np.abs(c.x - c.W / 2) / 0.47, np.abs(c.y - c.H / 2) / 0.40
    d = (u ** 2.8 + v ** 2.8) ** (1 / 2.8) + 0.13 * n + 0.010 * f
    m = paso(1.004, 0.996, d) * paso(0.006, 0.012, c.canto())
    c.echa(paso(1.12, 1.0, d + 0.02 * f) * 0.35 * paso(0.006, 0.05, c.canto()) * paso(-1.2, 0.8, f), '#a59d92', 0.95)     # lechada sobre las piezas
    mortero(c, m, np.maximum(1 - d, 0) * 0.42, s, '#9b948a')
    az = np.random.default_rng(s + 3)                           # placas de un palmo y medio, abiertas unas más que otras
    P = az.random((17, 2)) * c.W
    wx, wy = c.ruido(0.03, 0.5, s + 11, beta=1.9) * 0.012, c.ruido(0.03, 0.5, s + 12, beta=1.9) * 0.012
    o = np.sort(np.stack([np.hypot(c.x + wx - a, c.y + wy - b) for a, b in P]), 0)[:2]
    e = o[1] - o[0]
    gy, gx = np.gradient(e)
    e = e / np.maximum(np.hypot(gx, gy) * c.ppm, 0.4)
    abre = paso(-0.9, 1.0, c.ruido(0.15, 0.7, s + 13) + 0.15 * f)
    g = paso(0.0030, 0.0008, e / np.maximum(0.35 + abre, 0.1)) * abre * m
    c.echa(np.exp(-e / 0.008) * abre * m * 0.25, '#6f665a', 0.95)
    c.echa(g * 0.92, '#3b352d', 0.98)
    c.z -= difumina(g, 0.7) * 0.0025


def tacos(c):
    """Agujeros con su taco, y el churretillo de óxido del tornillo que hubo."""
    az = c.az
    for i, (x, y, r) in enumerate(((0.07, 0.05, 0.0040), (0.19, 0.045, 0.0035), (0.32, 0.06, 0.0045), (0.335, 0.15, 0.003), (0.12, 0.15, 0.003))):
        q = np.hypot(c.x - x, c.y - y) + c.ruido(0.004, 0.015, c.s + i) * 0.0014
        c.echa(paso(r * 2.6, r * 1.9, q) * (0.85 if i % 2 else 0.5), '#a59b8b', 0.96)
        c.echa(c.chorro(x, y, az.uniform(0.03, 0.09), 0.010, c.s + 40 + i, 0.7) * (i != 4), '#9a6a42', 0.93)
        c.echa(paso(r * 1.25, r * 0.95, q), '#8d8b86' if i in (0, 3) else '#241e19', 0.7)
        c.echa(paso(r * 0.6, r * 0.4, q), '#17130f', 0.95)
        c.z -= paso(r * 1.25, r * 0.95, q) * 0.002


# ------------------------------------------------------------------------------------------------ suelo
def aceite(c, s, r, fresco):
    m = c.mancha(c.W / 2, c.H / 2, r, s, 0.42, 0.55, beta=2.0)
    f = c.ruido(0.004, 0.05, s + 1, beta=0.8)
    k = c.mancha(c.W / 2 + 0.02, c.H / 2 - 0.01, r * 0.50, s + 2, 0.45, 0.60, beta=2.0)
    g = salpica(c, s + 3, 40, lambda a: (c.W / 2 + a.gauss(0, r * 0.75), c.H / 2 + a.gauss(0, r * 0.75)), 0.002, 0.009)
    d = np.maximum(m * 0.50 * paso(-3.0, 1.0, f), g * 0.50)
    c.echa(d * paso(0.0, 0.03, c.canto()), '#332b21', 0.80)
    c.echa(k * 0.62 * paso(0.0, 0.03, c.canto()), '#1f1811', 0.50 if fresco else 0.68)


def aceite_a(c):
    aceite(c, c.s, 0.22, False)


def aceite_b(c):
    aceite(c, c.s, 0.15, True)


def suelto(c, s, ancho):
    """Tierra y arenilla que se junta al pie de la pared (canto de arriba)."""
    n = c.suave(0.06, 0.7, s, beta=1.2)
    f = c.ruido(0.003, 0.05, s + 1, beta=0.8)
    d = 1 - c.y / (ancho * (1 + 0.55 * n))
    m = paso(-0.25, 0.65, d + 0.11 * f)
    c.echa(m * 0.92, TIERRA, 0.98, sube=0.004)
    c.tine(paso(0.0, 1.8, f) * 0.6, 0.72)
    c.tine(paso(0.0, 1.8, -f) * 0.6, 1.22)
    c.z += m * f * 0.0008
    q = salpica(c, s + 2, 420, lambda a: (a.uniform(0, c.W), abs(a.gauss(0, ancho * 0.75))), 0.0016, 0.0065)      # chinas
    c.tine(np.clip(mueve(difumina(q, 1.5), 2, -2) - q, 0, 1) * 0.7, 0.5)
    c.echa(q * 0.90, '#968b7d', 0.9, sube=0.002)
    c.a *= paso(0.0, 0.03, c.H - c.y)


def tierra_rincon(c):
    suelto(c, c.s, 0.17)


def tierra_rincon_b(c):
    suelto(c, c.s, 0.10)


def hojas(c, sitios, s):
    """Hojas de morera secas: acorazonadas, con nervio, abarquilladas y con su sombra."""
    az = random.Random(s)
    P = c.ppm
    TONO = ['#93805f', '#83704f', '#745d43', '#644f3c', '#8b7450', '#777050', '#574434', '#978160']
    for x, y, L in sitios:
        L *= az.uniform(0.75, 1.15)
        R = int(L * 0.75 * P) + 4
        ang = az.uniform(0, 2 * math.pi)
        i, j = int(y * P), int(x * P)
        ys, xs = np.arange(i - R, i + R + 1), np.arange(j - R, j + R + 1)
        fy = (ys >= 0) & (ys < c.h)
        fx = np.ones(len(xs), bool) if c.gira else (xs >= 0) & (xs < c.w)
        if not fy.any() or not fx.any():
            continue
        ys, xs = ys[fy], xs[fx]
        u, v = np.meshgrid((xs + 0.5) / P - x, (ys + 0.5) / P - y)
        a, b = (u * math.cos(ang) + v * math.sin(ang)) / L, (-u * math.sin(ang) + v * math.cos(ang)) / L        # a: del rabo a la punta
        pliega = az.uniform(0.62, 1.0)
        b = b / pliega + az.uniform(-0.10, 0.10) * a
        t = a + 0.45
        an = 0.43 * np.sin(math.pi * np.clip(t, 0, 1) ** 0.62) ** 0.92 + 0.010 * np.sin(t * 80)
        m = paso(0.8, -0.8, (np.abs(b) - an) * L * P) * (t > 0.0) * (t < 1.0)
        rab = paso(0.9, 0.0, np.abs(b) * L * P - 0.6) * (t < 0.03) * (t > -0.28)
        m = np.maximum(m, rab * 0.9).astype(F)
        sup = np.exp(-((np.abs(b) - 0.0) / 0.016) ** 2)
        for q in range(1, 5):
            sup = np.maximum(sup, np.exp(-((t - 0.02 - q * 0.15 - np.abs(b) * 0.85) / 0.012) ** 2) * 0.6)
        col = lin(az.choice(TONO)) * az.uniform(0.60, 1.0)
        som = az.uniform(0.75, 1.1) + 0.35 * np.sign(az.random() - 0.5) * b * 2
        img = col * (som * (1 + 0.35 * sup))[..., None]
        z = np.ix_(ys, xs % c.w)
        # sombra en el suelo y en las de debajo
        d = np.roll(np.roll(difumina(m, 1.8), 2, 0), -2, 1)
        sh = np.clip(d, 0, 1) * 0.55
        na = sh + c.a[z] * (1 - sh)
        k = np.where(na > 1e-5, sh / np.maximum(na, 1e-5), 0)[..., None]
        c.c[z] = c.c[z] * (1 - k) + lin('#1d1812') * k
        c.a[z] = na
        na = m + c.a[z] * (1 - m)
        k = np.where(na > 1e-5, m / np.maximum(na, 1e-5), 0)
        c.c[z] = c.c[z] * (1 - k[..., None]) + img * k[..., None]
        c.a[z] = na
        c.r[z] = c.r[z] * (1 - m) + 0.72 * m
        c.z[z] = c.z[z] * (1 - m) + m * (c.z[z].mean() + 0.004 + 0.006 * b * b * 4 - 0.0007 * sup)


def hojas_a(c):
    az = c.az
    hojas(c, [(min(max(c.W / 2 + az.gauss(0, 0.24), 0.10), c.W - 0.10), min(max(c.H / 2 + az.gauss(0, 0.24), 0.10), c.H - 0.10), 0.078) for _ in range(38)], c.s + 1)
    c.a *= paso(0.0, 0.02, c.canto())


def hojas_rincon(c):
    az = c.az
    suelto(c, c.s, 0.10)
    hojas(c, [(az.uniform(0, c.W), abs(az.gauss(0, 0.10)) + 0.01, 0.070) for _ in range(120)], c.s + 1)
    c.a *= paso(0.0, 0.03, c.H - c.y)


def linea_pintura(c):
    """Pintura vial gastada (máscara blanca, se tiñe): ocupa la celda entera de canto a canto. Los bordes se los come el árido y por dentro
    asoma el asfalto en las crestas del grano, en roces de rueda y en alguna grieta (003 y 013)."""
    g = c.ruido(0.004, 0.016, c.s, beta=0.3)                      # árido
    f = c.ruido(0.012, 0.09, c.s + 1, beta=0.7)
    n = c.ruido(0.10, 0.9, c.s + 2)
    e = np.minimum(c.y, c.H - c.y)                                # distancia al canto de la raya
    m = paso(-0.001, 0.007, e - 0.004 - 0.0035 * f - 0.0025 * g)
    m *= paso(-1.55, -0.55, 0.75 * g + 0.70 * f + 0.55 * n + 0.10)       # desconchado: más donde coincide el roce
    m *= 1 - 0.75 * paso(0.035, 0.0, np.abs(c.ruido(0.05, 0.5, c.s + 3, beta=1.3))) * paso(-0.4, 0.6, n)      # grietas del firme
    c.echa(m * (0.90 + 0.06 * np.clip(f, -1, 1)), '#ffffff', 0.72, sube=0.0005)
    c.tine(paso(-0.6, 1.8, f + 0.5 * n) * 0.45, (0.72, 0.71, 0.68))


# ------------------------------------------------------------------------------------------------ pintura, cables y cintas
def brocha(c, m, s):
    v = c.ruido(0.0015, 0.010, s, est=9, ang=c.az.uniform(-0.3, 0.3), beta=0.3)
    m = pulso(m, 0.55, 20, s + 1)
    c.echa(np.clip(m * 1.1, 0, 1) * paso(-3.4, -0.9, v + 0.4 * c.ruido(0.01, 0.06, s + 2)), '#ffffff', 0.62)


def pintado(c, n):
    t = str(n)
    x = c.W / 2 + c.az.gauss(0, 0.002)
    m = c.letras(t, 'palon', 0.080, x, c.H / 2, xs=1.0 if len(t) == 1 else 0.90, maximo=0.120, gordo=0.035, giro=c.az.uniform(-4, 4))
    brocha(c, m, c.s)
    if c.az.random() < 0.4:                                     # se corrió una gota
        c.echa(c.chorro(x + c.az.uniform(-0.02, 0.02), c.H / 2 + 0.030, c.az.uniform(0.02, 0.035), 0.005, c.s + 5, 1, 0) * 0.9, '#ffffff', 0.6)


def flecha_pintada(c):
    m = c.trazo(lambda d, k: flecha(d, k, [(0.03, 0.082), (0.12, 0.072), (0.27, 0.075)], 0.020, 0.062))
    brocha(c, m, c.s)


def mancha_goteo(c):
    """Goterones de pintura (máscara blanca: se tiñe)."""
    az = c.az
    m = np.zeros((c.h, c.w), F)
    for i in range(7):
        x = 0.03 + i * 0.04 + az.uniform(-0.01, 0.01)
        m = np.maximum(m, c.chorro(x, 0.004, az.uniform(0.04, 0.14), az.uniform(0.006, 0.013), c.s + i, 1.4, 0))
    c.echa(np.clip(m, 0, 1), '#ffffff', 0.5)


def grapas_linea(c):
    """Grapas de cable clavadas cada palmo largo: la grapa, el clavo y su sombra; el cable es geometría."""
    for i in range(4):
        x, y = 0.15 + i * 0.30, c.H / 2
        u, v = c.dx(x), c.y - y
        som = paso(0.010, 0.0, np.hypot(np.maximum(np.abs(u - 0.002) - 0.005, 0), np.maximum(np.abs(v - 0.004) - 0.012, 0)))
        c.echa(som * 0.45, '#4a4136', 0.95)
        m = paso(0.5, -0.5, (np.hypot(np.maximum(np.abs(u) - 0.003, 0), np.maximum(np.abs(v) - 0.010, 0)) - 0.0035) * c.ppm)
        c.echa(m, '#c4c0b4' if i % 3 else '#75736e', 0.5, sube=0.004)
        n = c.redondo(x, y - 0.0085, 0.0030)
        c.echa(n, '#6d5c4d', 0.45, 0.6, 0.0015)
        c.echa(c.chorro(x, y - 0.006, 0.05, 0.006, c.s + i, 0.6) * (1 - m), '#9c6b44', 0.93)


def cable_marca(c):
    """La huella de un cable que ya no está: raya limpia entre polvo, con los agujeros de las grapas."""
    n = c.ruido(0.10, 0.6, c.s)
    f = c.ruido(0.006, 0.04, c.s + 1)
    e = np.abs(c.y - c.H / 2 - 0.004 * n)
    c.echa(np.exp(-((e - 0.008) / 0.007) ** 2) * (0.40 + 0.12 * f), '#81776a', 0.95)
    c.echa(paso(0.0055, 0.0040, e) * 0.55, '#d8d4c9', 0.93)
    for i in range(4):
        q = np.hypot(c.dx(0.12 + i * 0.30), c.y - c.H / 2 + 0.010) + 0.0006 * f
        c.echa(paso(0.0065, 0.0050, q) * 0.7, '#9a8f7e', 0.96)
        c.echa(paso(0.0028, 0.0018, q), '#1f1a15', 0.95)


def cinta(c, k):
    """Restos de cinta: la de embalar, la de carrocero, un trozo de baliza y la aislante."""
    col, al, a = {'a': ('#8a6238', 0.88, 0.048), 'b': ('#c9b98c', 0.92, 0.030), 'c': ('#d9d5cc', 0.97, 0.062), 'd': ('#1b1b1c', 0.97, 0.019)}[k]
    n = c.ruido(0.004, 0.05, c.s)
    x0, x1 = 0.020 + 0.004 * n, c.W - 0.018 - 0.006 * n * (2 if k in 'bc' else 0.4)
    y = c.H / 2 + 0.004 * np.sin(c.x * 20 + ord(k))
    m = paso(0.5, -0.5, np.maximum(np.abs(c.y - y) - a / 2, np.maximum(x0 - c.x, c.x - x1)) * c.ppm)
    c.echa(mueve(difumina(m, 3), -2, -3) * 0.35, '#2c261f', 0.95)
    c.echa(m * al, col, 0.32 if k != 'b' else 0.75)
    if k == 'c':
        c.pinta(m * (((c.x + (c.y - c.H / 2)) / 0.075) % 1 < 0.5), '#b33a30', 0.35)
    ar = c.ruido(0.004, 0.05, c.s + 1, est=3, ang=1.3)
    c.z += m * (0.0004 + ar * 0.00035)
    c.tine(m * paso(0.4, 1.8, ar) * 0.4, 0.75)
    c.tine(m * paso(0.4, 1.8, -ar) * 0.3, 1.3)


# ------------------------------------------------------------------------------------------------ lo que deja la gente y lo que gotea
def pie_comido(c):
    """La cal del pie del muro, bufada por la humedad: escamas sueltas arriba que abajo se juntan en calvas, y polvo de sales."""
    s, y = c.s, c.H - c.y
    n, f = c.suave(0.10, 0.8, s, beta=1.2), c.ruido(0.006, 0.07, s + 1, beta=1.0)
    e = (0.20 * (1 + 0.75 * n) - y) / 0.17 + 0.95 * c.suave(0.018, 0.16, s + 2, beta=1.3) + 0.16 * f
    m = paso(-0.02, 0.06, e) * paso(0.50, 0.38, y)
    c.echa(paso(0.46, 0.05, y + 0.07 * n) * (0.30 + 0.10 * f) * paso(0.0, 0.05, c.y), '#a0917c', 0.96)       # velo de humedad
    sal = paso(0.4, 1.7, c.ruido(0.008, 0.06, s + 4, beta=0.7) + 0.9 * n) * paso(0.46, 0.20, y)
    c.echa(sal * 0.65, '#e9e6de', 0.98, sube=0.0005)
    # antes de llegar al mortero se ven las manos de cal de debajo, cada una más vieja y más parda: sin ellas parece pintura de camuflaje
    c.echa(paso(-0.62, -0.52, e + 0.10 * c.suave(0.02, 0.2, s + 8)) * paso(0.52, 0.40, y) * 0.80, '#cfc6b5', 0.97, sube=-0.0006)
    c.echa(paso(-0.27, -0.19, e) * paso(0.51, 0.39, y) * 0.85, '#b5aa98', 0.97, sube=-0.0008)
    desconcha(c, m, s + 6, 0.0025)
    c.echa(m * paso(-0.9, 1.3, c.suave(0.015, 0.22, s + 9, beta=1.1) + 0.35 * f) * 0.62, '#c4baa9', 0.97)          # lechada que aún agarra
    b = paso(0.12, 0.0, y + 0.03 * n + 0.012 * f)
    c.echa(b * 0.45, '#75624c', 0.97)
    c.a *= paso(0.0, 0.05, c.y)


def aire_chorro(c):
    """Goteo de años de un aparato de aire: dos o tres hilos casi negros con su halo verdoso."""
    az = c.az
    v = c.ruido(0.012, 0.10, c.s, est=7, ang=math.pi / 2, beta=0.9)
    g = c.ruido(0.005, 0.04, c.s + 1, beta=0.6)
    m, halo = np.zeros((c.h, c.w), F), np.zeros((c.h, c.w), F)
    for x, L, a in ((0.36, 0.84, 0.055), (0.47, 0.66, 0.035), (0.27, 0.45, 0.028), (0.55, 0.30, 0.020)):
        m = np.maximum(m, c.chorro(x, 0.0, L, a, az.randrange(1 << 30), 1.0, 0.3))
        halo = np.maximum(halo, np.exp(-((c.x - x) / (a * 1.5)) ** 2) * np.clip(1 - c.y / L, 0, 1) ** 1.1)
    velo = paso(0.30, 0.0, c.y + 0.06 * v) * paso(0.06, 0.20, c.x) * paso(0.06, 0.20, c.W - c.x)
    c.echa(np.clip(halo * 0.55 * (1 + 0.25 * v) + velo * 0.30, 0, 1) * paso(-3.2, -0.2, g), '#7d7a68', 0.95)
    c.echa(difumina(m, 1.2) * 0.72 * (1 + 0.15 * v) * paso(-3.0, 0.1, g), '#454539', 0.92)
    c.a *= paso(0.0, 0.03, c.canto())


def pieza(c, x, y, a, b, ang, forma=6.0):
    """(m, u, v): máscara de una cosa de a × b metros tirada en (x, y), y sus coordenadas propias de −1 a 1."""
    u, v = c.x - x, c.y - y
    u, v = (u * math.cos(ang) + v * math.sin(ang)) / (a / 2), (-u * math.sin(ang) + v * math.cos(ang)) / (b / 2)
    d = (np.abs(u) ** forma + np.abs(v) ** forma) ** (1 / forma)
    k = min(a, b) / 2 * c.ppm
    return paso(0.6, -0.6, (d - 1) * k).astype(F), u, v


def sombrea(c, m, dx, fuerza=0.55, blando=1.2):
    c.echa(np.clip(mueve(difumina(m, blando), dx, -dx), 0, 1) * fuerza, '#1d1812', 0.96)


def colillas(c):
    """Al pie de un banco o de una puerta: colillas pisadas, cáscaras de pipas y dos chicles."""
    az = c.az
    cx, cy = c.W / 2, c.H / 2
    donde = lambda q: (min(max(cx + az.gauss(0, q), 0.03), c.W - 0.03), min(max(cy + az.gauss(0, q), 0.03), c.H - 0.03))  # noqa: E731
    for _ in range(3):
        x, y = donde(0.12)
        m = c.mancha(x, y, az.uniform(0.009, 0.014), az.randrange(1 << 20), 0.35, 0.25)
        c.echa(m * 0.85, az.choice(['#4a4641', '#625c55', '#8d877d']), 0.75)
    for _ in range(46):                                         # pipas: media cáscara, clara por fuera y parda por dentro
        x, y = donde(0.105)
        m, u, v = pieza(c, x, y, az.uniform(0.009, 0.013), az.uniform(0.0045, 0.006), az.uniform(0, 6.28), 2.0)
        sombrea(c, m, 1.5, 0.45, 0.8)
        c.echa(m, az.choice(['#b7ab96', '#a4957d', '#8a7a64', '#cfc6b4', '#5f5446']), 0.85, sube=0.0015)
        c.tine(m * (np.abs(u) < 0.25) * 0.4, 0.6)
    for _ in range(8):
        x, y = donde(0.12)
        L, an, g = az.uniform(0.018, 0.031), az.uniform(0.0072, 0.0092), az.uniform(0, 6.28)
        m, u, v = pieza(c, x, y, L, an, g)
        sombrea(c, m, 2, 0.6)
        c.echa(m, '#cfc9bd', 0.85, sube=0.006)
        c.pinta(m * (u > 1 - 2 * 0.017 / L * az.uniform(0.7, 1)), az.choice(['#a9783f', '#b58a55', '#c9c2b5']), 0.8)
        c.pinta(m * (u < -0.72), '#2b2622', 0.95)
        c.tine(m * np.clip(np.abs(v), 0, 1) ** 2 * 0.55, 0.45)
    c.a *= paso(0.0, 0.012, c.canto())


def chicles(c):
    """Chicles y gotas negras pegados al suelo."""
    az = c.az
    for _ in range(17):
        x, y, r = az.uniform(0.03, c.W - 0.03), az.uniform(0.03, c.H - 0.03), az.uniform(0.006, 0.015)
        m = c.mancha(x, y, r, az.randrange(1 << 20), 0.30, 0.22)
        c.echa(m * az.uniform(0.55, 0.9), az.choice(['#3f3b36', '#4e4943', '#6a645b', '#2f2b27']), 0.7)


def papel(c, x, y, a, b_, ang, color, s, dobla):
    """Papel arrugado: plano con facetas, canto que se levanta y su sombra."""
    az = random.Random(s)
    m, u, v = pieza(c, x, y, a, b_, ang, 9.0)
    m = m * paso(-0.02, 0.02, 1.35 + 0.4 * c.ruido(0.02, 0.10, s) - np.abs(u) - np.abs(v))
    sombrea(c, m, 3, 0.65, 2.0)
    P = np.random.default_rng(s).random((dobla, 2)) * 2 - 1
    q = np.stack([(u - p) ** 2 * (a / b_) ** 2 + (v - k) ** 2 for p, k in P])
    cual = q.argmin(0)
    o = np.sort(q, 0)[:2]
    gx = np.random.default_rng(s + 1).uniform(-1, 1, (dobla, 2)).astype(F)
    luz = 1 + 0.16 * (gx[cual, 0] * 0.8 - gx[cual, 1] * 0.6)
    raya = np.exp(-((np.sqrt(o[1]) - np.sqrt(o[0])) / 0.045) ** 2)
    c.echa(m, color, 0.75, sube=0.004)
    c.tine(m, luz[..., None] if luz.ndim == 2 else luz)
    c.tine(m * raya * 0.35, 0.72)
    c.tine(m * paso(0.2, 1.6, c.ruido(0.01, 0.12, s + 3)) * 0.35, (0.82, 0.74, 0.60))
    c.z += m * (gx[cual, 0] * u + gx[cual, 1] * v) * 0.0022
    return m, u, v


def papeles(c):
    m, u, v = papel(c, 0.21, 0.23, 0.105, 0.075, 0.5, '#d9d6cd', c.s, 13)            # servilleta
    m, u, v = papel(c, 0.41, 0.36, 0.115, 0.052, -0.85, '#e4e2dc', c.s + 5, 7)       # tique: renglones borrados, sin letra ninguna
    c.tine(m * (np.abs(u) < 0.8) * (np.abs(v) < 0.75) * (np.sin(u * 34) > 0.35) * paso(-0.8, 0.8, c.ruido(0.004, 0.02, c.s + 6)) * 0.30, 0.55)
    m, u, v = papel(c, 0.22, 0.43, 0.050, 0.026, 1.9, '#8d2f26', c.s + 9, 6)         # envoltorio de caramelo
    c.pinta(m * (np.abs(u) > 0.62) * 0.8, '#c9c6bd', 0.35)
    hojas(c, [(0.36, 0.17, 0.055), (0.12, 0.36, 0.05), (0.44, 0.22, 0.045)], c.s + 3)
    c.a *= paso(0.0, 0.012, c.canto())


def hierba(c, s, n):
    """Mala hierba que nace en la junta de la pared: matas ralas y verdes, y otras ya secas; tierra debajo."""
    az = random.Random(s)
    f, k = c.ruido(0.003, 0.04, s, beta=0.8), c.suave(0.05, 0.5, s + 1, beta=1.2)
    t = paso(0.0, 0.5, (0.035 * (1 + 0.8 * k) - c.y) / 0.035 + 0.25 * f)
    c.echa(t * 0.80, '#5c5140', 0.97, sube=0.002)
    c.tine(t * paso(0, 1.8, f) * 0.5, 0.65)
    c.pinta(t * paso(0.3, 1.5, k + 0.25 * f) * 0.7, '#4b4a30', 0.96)
    hechas = []
    for _ in range(n):
        x = az.uniform(0.09, c.W - 0.09)
        if any(abs(x - q) < 0.05 for q in hechas):
            continue
        hechas.append(x)
        c.a = np.maximum(c.a, np.clip(brote(c, x, az.uniform(0.004, 0.018), az.randint(9, 22), az.uniform(0.035, 0.105), az.randrange(1 << 20)), 0, 1))
    c.a *= paso(0.0, 0.01, c.H - c.y)


def hierba_pie(c):
    hierba(c, c.s, 19)


def hierba_pie_b(c):
    hierba(c, c.s + 31, 11)


def oxido_linea(c):
    az = c.az
    oxido(c, [0.08 + 1.44 * (i + az.uniform(0.2, 0.8)) / 14 for i in range(14)], 0.19, 0.026)
    c.a *= paso(0.0, 0.02, c.H - c.y)


# ------------------------------------------------------------------------------------------------ atlas
def dibuja(nombre):
    c = Calca(nombre)
    t, _, q = nombre.partition('_')
    if t == 'pintado':
        pintado(c, int(q))
    elif t == 'cinta':
        cinta(c, q)
    else:
        globals()[nombre](c)
    return c


def reduce(a):
    return a.reshape(a.shape[0] // K, K, a.shape[1] // K, K, *a.shape[2:]).mean((1, 3))


def sangra(rgb, a):
    """Rellena de color lo transparente a partir de lo que tiene alrededor, para que no asomen orlas al alejarse."""
    out, w = rgb * a[..., None], a.copy()
    niveles = [(out, w)]
    while min(niveles[-1][1].shape) > 1:
        o, q = niveles[-1]
        h, k = o.shape[0] // 2 * 2, o.shape[1] // 2 * 2
        niveles.append((o[:h, :k].reshape(h // 2, 2, k // 2, 2, 3).mean((1, 3)), q[:h, :k].reshape(h // 2, 2, k // 2, 2).mean((1, 3))))
        if h < 2 or k < 2:
            break
    base = niveles[-1][0] / np.maximum(niveles[-1][1], 1e-6)[..., None]
    for o, q in reversed(niveles[:-1]):
        h, k = q.shape
        up = np.repeat(np.repeat(base, 2, 0), 2, 1)
        up = np.pad(up, ((0, max(0, h - up.shape[0])), (0, max(0, k - up.shape[1])), (0, 0)), mode='edge')[:h, :k]
        p = np.clip(q * 8, 0, 1)[..., None]
        base = (o / np.maximum(q, 1e-6)[..., None]) * p + up * (1 - p)
    return base


MEZCLA = {'churrete_alero_b': 'churrete_alero_a', 'humedad_b': 'humedad_a', 'tierra_rincon_b': 'tierra_rincon', 'hierba_pie_b': 'hierba_pie'}


def construye(ver=None):
    hechas = {}
    N = DA.ATLAS
    col, alf = np.full((N, N, 3), 0.25, F), np.zeros((N, N), F)
    nor = np.zeros((N, N, 3), F)
    nor[..., 2] = 1
    orm = np.zeros((N, N, 3), F)
    orm[..., 0], orm[..., 1] = 1, 0.92
    for nombre, (x0, y0, x1, y1) in DA.RECTS.items():
        c = dibuja(nombre)
        gemela = MEZCLA.get(nombre)
        if gemela:                                             # los extremos, iguales a los de su gemela: se pueden alternar
            k = paso(0.0, 0.14 * c.W, np.minimum(c.x, c.W - c.x))
            a = hechas[gemela]
            na = a.a * (1 - k) + c.a * k
            c.c = (a.c * (a.a * (1 - k))[..., None] + c.c * (c.a * k)[..., None]) / np.maximum(na, 1e-5)[..., None]
            c.r, c.t, c.z, c.a = a.r * (1 - k) + c.r * k, a.t * (1 - k) + c.t * k, a.z * (1 - k) + c.z * k, na
        if nombre in MEZCLA.values():
            hechas[nombre] = copy.copy(c)
        if c.margen:
            q = c.margen
            for k in ('c', 'a', 'r', 't', 'z'):
                v = getattr(c, k)
                setattr(c, k, np.pad(v, ((0, 0), (q, q)) + ((0, 0),) * (v.ndim - 2), mode='wrap'))
        n, ao = c.relieve()
        a = np.clip(c.a, 0, 1)
        a = np.where(a < 0.012, 0, a)
        A = reduce(a)
        w = np.maximum(A, 1e-6)[..., None]
        z = np.s_[y0:y1, x0:x1]
        col[z] = sangra(reduce(c.c * a[..., None]) / w, A)
        alf[z] = A
        n = reduce((n * 2 - 1) * a[..., None]) + np.array([0, 0, 1], F) * (1 - A)[..., None] * 0.5
        nor[z] = n / np.linalg.norm(n, axis=-1, keepdims=True)
        orm[z] = np.where(A[..., None] > 0.004, reduce(np.stack([ao, np.clip(c.r, 0.08, 1), c.t], -1) * a[..., None]) / w, [1, 0.92, 0])
    al8 = (alf * 255 + 0.5).astype(np.uint8)
    al8 = np.where((al8 > 3) & (al8 < 252), (al8.astype(np.int32) + 1) // 3 * 3, np.where(al8 <= 3, 0, 255)).astype(np.uint8)   # escalones de 3: comprime mejor y no se nota
    rgb = srgb8(np.clip(col, 0, 1))
    white = [DA.RECTS[k] for k in DA.RECTS if k.startswith('pintado') or k in ('flecha_pintada', 'mancha_goteo')]
    for x0, y0, x1, y1 in white:
        rgb[y0:y1, x0:x1] = 255
    os.makedirs(GEN, exist_ok=True)
    im = Image.fromarray(np.dstack([rgb, al8]))
    im.save(os.path.join(GEN, 'alb_calcas_albedo.png'))
    Image.fromarray(((nor * 0.5 + 0.5) * 255 + 0.5).clip(0, 255).astype(np.uint8)).save(os.path.join(GEN, 'alb_calcas_normal.png'))
    Image.fromarray((np.clip(orm, 0, 1) * 255 + 0.5).astype(np.uint8)).resize((N // 2, N // 2), Image.BOX).save(os.path.join(GEN, 'alb_calcas_orm.png'))
    if ver:
        f = Image.new('RGB', im.size, (205, 202, 194))
        f.paste(Image.new('RGB', (N, 384), (120, 104, 96)), (0, 512))
        f.paste(im, (0, 0), im)
        f.save(os.path.join(ver, 'calcas.jpg'), quality=92)
    print('calcas →', GEN)
