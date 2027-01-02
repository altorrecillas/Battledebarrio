"""Dibuja el atlas común de los coches (color, normal y ORM). Python del sistema (numpy + PIL): nada descargado, todo dibujado aquí.
   python3 -m costa_veh.laminas <carpeta de salida>"""
import os
import sys

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

from . import atlas_plan as A

L = A.LADO
rng = np.random.default_rng(71)
FU = "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf"
FE = "/usr/share/fonts/truetype/liberation/LiberationSansNarrow-Bold.ttf"


def fuente(t, estrecha=False):
    for f in ((FE, FU) if estrecha else (FU, FE)):
        if os.path.exists(f):
            return ImageFont.truetype(f, t)
    return ImageFont.load_default()


def ruido(h, w, esc, oct_=4, p=0.55):
    """Ruido suave que se repite en los bordes, 0-1 aprox., esc = tamaño de la mancha mayor en px."""
    fy, fx = np.fft.fftfreq(h)[:, None], np.fft.rfftfreq(w)[None]
    f = np.hypot(fy, fx)
    amp = np.zeros_like(f)
    for i in range(oct_):
        c = 2 ** i / esc
        amp += p ** i * np.exp(-((f - c) / (0.45 * c)) ** 2) / np.sqrt(c * c * w * h)
    q = np.fft.irfft2(np.fft.rfft2(rng.standard_normal((h, w))) * amp, s=(h, w))
    q = (q - q.mean()) / q.std()
    return np.clip(0.5 + q * 0.22, 0, 1)


def des(a, r):
    if r <= 0:
        return a
    k = np.arange(-int(3 * r) - 1, int(3 * r) + 2)
    g = np.exp(-k * k / (2 * r * r)); g /= g.sum()
    n = len(k) // 2
    b = np.pad(a, ((n, n), (n, n)), mode="edge")
    b = np.apply_along_axis(lambda m: np.convolve(m, g, "valid"), 0, b)
    return np.apply_along_axis(lambda m: np.convolve(m, g, "valid"), 1, b)


def mezcla(a, b, m):
    m = np.asarray(m, float)
    if np.ndim(a) == 3 or np.ndim(b) > 0 and np.shape(b) == (3,):
        m = m[..., None]
    return a * (1 - m) + np.asarray(b, float) * m


def paso(a, b, x):
    t = np.clip((x - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


class Lam:
    """Trozo de atlas: C color lineal, H altura en píxeles, G rugosidad, M metal, O oclusión pintada."""

    def __init__(self, n, c=(0.03, 0.03, 0.03), g=0.6, m=0.0):
        self.n = n
        self.x, self.y, self.w, self.h = A.R[n]
        s = (self.h, self.w)
        self.C = np.broadcast_to(np.array(c, float), (*s, 3)).copy()
        self.H, self.G, self.M, self.O = np.zeros(s), np.full(s, float(g)), np.full(s, float(m)), np.ones(s)
        self.U, self.V = np.meshgrid((np.arange(self.w) + 0.5) / self.w, 1 - (np.arange(self.h) + 0.5) / self.h)

    def masc(self, f, blando=0.0, q=3):
        """Máscara dibujada con PIL a q veces el tamaño. f(d, S) dibuja; S pasa de (u, v) a píxeles."""
        im = Image.new("L", (self.w * q, self.h * q), 0)
        d = ImageDraw.Draw(im)
        f(d, lambda u, v: (u * self.w * q, (1 - v) * self.h * q))
        a = np.asarray(im.resize((self.w, self.h), Image.BOX), float) / 255
        return des(a, blando)

    def caja(self, u0, v0, u1, v1, r=6, blando=0.0):
        q = 3
        return self.masc(lambda d, S: d.rounded_rectangle([*S(u0, v1), *S(u1, v0)], r * q, fill=255), blando, q)

    def texto(self, t, u, v, tam, estrecha=False, ancho=None, blando=0.0):
        q = 3
        f = fuente(int(tam * q), estrecha)
        im = Image.new("L", (self.w * q, self.h * q), 0)
        w = f.getlength(t)
        tm = Image.new("L", (int(w) + 8, int(tam * q * 1.5)), 0)
        ImageDraw.Draw(tm).text((4, 0), t, 255, font=f)
        if ancho:
            tm = tm.resize((int(ancho * self.w * q), tm.height))
        im.paste(tm, (int(u * self.w * q - tm.width / 2), int((1 - v) * self.h * q - tam * q * 0.68)))
        return des(np.asarray(im.resize((self.w, self.h), Image.BOX), float) / 255, blando)

    def pinta(self, m, c=None, g=None, met=None, h=None):
        if c is not None:
            self.C = mezcla(self.C, np.array(c, float), m)
        if g is not None:
            self.G = mezcla(self.G, g, m)
        if met is not None:
            self.M = mezcla(self.M, met, m)
        if h is not None:
            self.H = self.H + h * m
        return self

    def surco(self, m, hondo=1.5, osc=0.45):
        """Línea hundida: altura, oclusión y polvo dentro."""
        self.H -= hondo * m
        self.O *= 1 - osc * m
        return self

    def grano(self, cuanto=0.35, esc=5, dg=0.04):
        n = ruido(self.h, self.w, esc, 2)
        self.H += (paso(0.35, 0.65, n) - 0.5) * cuanto
        self.G += (n - 0.5) * dg
        self.C *= (1 + (ruido(self.h, self.w, 90, 3) - 0.5) * 0.18)[..., None]
        return self

    def tejido(self, paso_=4, cuanto=0.5):
        y, x = np.mgrid[0:self.h, 0:self.w]
        t = np.where(((x // paso_) + (y // paso_)) % 2 == 0, np.sin(np.pi * (x % paso_ + 0.5) / paso_), np.sin(np.pi * (y % paso_ + 0.5) / paso_))
        self.H += t * cuanto
        self.C *= (0.80 + 0.28 * t)[..., None]
        return self

    def polvo(self, k, c=(0.36, 0.29, 0.21)):
        n = ruido(self.h, self.w, 60, 5)
        m = np.clip(k * (0.4 + 1.2 * n), 0, 1)
        self.C = mezcla(self.C, np.array(c), m)
        self.G = mezcla(self.G, 0.92, m)
        self.M = mezcla(self.M, 0.0, m)
        return self


def rodadura():
    t = Lam("rodadura", (0.022, 0.022, 0.023), 0.88)
    y, x = np.mgrid[0:t.h, 0:t.w]
    v = (y + 0.5) / t.h
    can = np.zeros_like(v)
    for c, a in ((0.245, 0.030), (0.42, 0.034), (0.60, 0.034), (0.775, 0.028)):
        can = np.maximum(can, 1 - paso(a * 0.75, a * 1.05, np.abs(v - c)))
    lam = np.zeros_like(v)
    # tacos: láminas oblicuas; en los hombros, cortes más anchos
    for p, inc, an, v0, v1 in ((64, 40, 2.2, 0.27, 0.40), (64, -34, 1.6, 0.44, 0.58), (64, 46, 2.2, 0.62, 0.76), (64, 10, 4.2, 0.0, 0.215), (64, -12, 4.0, 0.805, 1.0), (32, 14, 1.2, 0.03, 0.20), (32, -16, 1.2, 0.82, 0.97)):
        f = (x + inc * np.sin((v - v0) / (v1 - v0) * 1.5) + 16 * (p == 32)) % p
        d = np.minimum(f, p - f)
        lam = np.maximum(lam, (1 - paso(an * 0.6, an * 1.1, d)) * ((v > v0) & (v < v1)))
    s = np.maximum(can, lam * 0.85)
    t.H -= 4.5 * can + 2.6 * lam * (1 - can)
    t.O *= 1 - 0.72 * s
    n = ruido(t.h, t.w, 40, 5)
    t.C *= (0.85 + 0.4 * n)[..., None]
    t.pinta(np.clip(s * 0.35 + 0.09 * n * n * (1 - s), 0, 1), (0.21, 0.17, 0.125), 0.95)
    t.G += (n - 0.5) * 0.1
    return t


def flanco():
    t = Lam("flanco", (0.020, 0.020, 0.021), 0.72)
    v = t.V
    for c, a, h in ((0.05, 0.02, 1.8), (0.115, 0.008, 1.0), (0.30, 0.006, 0.8), (0.68, 0.006, 0.8), (0.80, 0.010, 1.2), (0.835, 0.006, 1.0), (0.93, 0.03, 1.0)):
        t.H += h * (1 - paso(a * 0.6, a, np.abs(v - c)))
    dientes = paso(0.84, 0.87, v) * (np.sin(t.U * 2 * np.pi * 128) > 0.2)
    t.H -= dientes * 1.6
    t.O *= 1 - dientes * 0.35
    for k in range(2):
        # dos tramos de estrías radiales donde iría el nombre: goma sin marca
        for u, an in ((0.12, 0.17), (0.335, 0.075)):
            d = np.abs((t.U - u - 0.5 * k + 0.5) % 1 - 0.5)
            m = (1 - paso(an / 2 - 0.002, an / 2, d)) * (1 - paso(0.055, 0.065, np.abs(v - 0.49))) * (np.sin(t.U * 2 * np.pi * 220) > 0)
            t.H += m * 1.6
        for tx, u, vv, tam in (("195/60 R15 88H", 0.235, 0.56, 15), ("RADIAL · SIN CÁMARA", 0.235, 0.40, 11), ("TWI", 0.42, 0.72, 10), ("PRESIÓN MÁX. 340 kPa", 0.43, 0.50, 10), ("GIRO →", 0.03, 0.70, 11)):
            t.H += t.texto(tx, (u + 0.5 * k) % 1, vv, tam, blando=0.4) * 1.8
    n = ruido(t.h, t.w, 50, 5)
    t.grano(0.25, 3)
    t.pinta(np.clip(0.015 + 0.10 * n ** 3 + 0.16 * (1 - paso(0.0, 0.18, v)) * n + 0.10 * paso(0.86, 1, v), 0, 0.6), (0.24, 0.195, 0.145), 0.93)
    # roce del bordillo
    m = paso(0.62, 0.75, ruido(t.h, t.w, 26, 3)) * (1 - paso(0.03, 0.09, np.abs(v - 0.70))) * paso(0.4, 0.6, ruido(t.h, t.w, 300, 1))
    t.pinta(m * 0.6, (0.12, 0.12, 0.118), 0.95)
    return t


def asiento():
    t = Lam("asiento", (0.030, 0.031, 0.034), 0.92)
    t.tejido(3, 0.45)
    U, V = t.U, t.V
    c = np.abs(U - 0.5)
    # paño del centro, más claro y con dibujo de rombos bordados
    cen = (1 - paso(0.262, 0.272, c)) * ((V < 0.385) | ((V > 0.475) & (V < 0.80)))
    t.pinta(cen, (0.088, 0.092, 0.100))
    r1, r2 = np.abs(((U * 14 + V * 14) % 1) - 0.5), np.abs(((U * 14 - V * 14) % 1) - 0.5)
    rom = (1 - paso(0.02, 0.06, np.minimum(r1, r2))) * cen
    t.pinta(rom, (0.16, 0.17, 0.185), h=0.5)
    # canales y costuras
    for a in (0.267,):
        t.surco((1 - paso(0.004, 0.010, np.abs(c - a))), 2.2)
        for sg in (-1, 1):
            pes = (1 - paso(0.0012, 0.0026, np.abs(c - a - sg * 0.016))) * (np.sin(V * 512 * 0.62) > -0.3)
            t.pinta(pes, (0.20, 0.20, 0.21), h=0.7)
    for a in (0.12, 0.25, 0.385, 0.475, 0.62, 0.80):
        t.surco((1 - paso(0.003, 0.008, np.abs(V - a))) * (c < 0.267 if a not in (0.385, 0.475, 0.80) else 1), 1.8)
    n = ruido(t.h, t.w, 120, 5)
    t.C *= (0.82 + 0.36 * n)[..., None]
    t.pinta(paso(0.35, 1.0, n) * 0.07, (0.30, 0.25, 0.19), 0.95)         # arena de la playa en la banqueta
    t.H += (ruido(t.h, t.w, 70, 2) - 0.5) * 3.0
    return t


def tela(n="asiento_tras", c=(0.034, 0.035, 0.038), p=3):
    t = Lam(n, c, 0.94)
    t.tejido(p, 0.4)
    q = ruido(t.h, t.w, 110, 5)
    t.C *= (0.78 + 0.44 * q)[..., None]
    t.H += (ruido(t.h, t.w, 60, 2) - 0.5) * 1.6
    return t


def panel_puerta():
    """Puerta por dentro: u de delante a atrás, v de abajo al marco (el paño útil llega a v ≈ 0,58)."""
    t = Lam("panel_puerta", (0.034, 0.034, 0.036), 0.62)
    t.grano(0.5, 4)
    ins = t.caja(0.20, 0.36, 0.93, 0.53, 26, 1.2)
    u = Lam("panel_puerta", (0.082, 0.086, 0.094), 0.93); u.tejido(3, 0.5)
    t.C, t.G, t.H = mezcla(t.C, u.C, ins[..., None] if False else ins) if False else t.C * (1 - ins[..., None]) + u.C * ins[..., None], mezcla(t.G, u.G, ins), t.H * (1 - ins) + u.H * ins - ins * 1.5
    t.surco(np.abs(np.gradient(des(ins, 1.5))[0]) * 2 + np.abs(np.gradient(des(ins, 1.5))[1]) * 2, 1.0)
    # bolsa de abajo y altavoz
    bol = t.caja(0.30, 0.05, 0.96, 0.17, 22, 1.5)
    t.H -= bol * 5; t.O *= 1 - bol * 0.55
    bor = np.clip(t.caja(0.285, 0.035, 0.975, 0.185, 28, 1.0) - t.caja(0.30, 0.05, 0.96, 0.17, 22, 1.0), 0, 1)
    t.H += bor * 2.5
    r = np.hypot((t.U - 0.155) * t.w, (t.V - 0.185) * t.h)
    alt = 1 - paso(62, 64, r)
    x, y = (t.U * t.w), (t.V * t.h)
    q = np.hypot((x + 4 * (np.floor(y / 7) % 2)) % 8 - 4, y % 7 - 3.5)
    ag = (1 - paso(1.6, 2.4, q)) * alt
    t.H += (1 - paso(2, 5, np.abs(r - 66))) * 2.2
    t.pinta(ag, (0.004, 0.004, 0.004), 0.9, h=-2.0)
    t.O *= 1 - ag * 0.6
    # línea de plástico claro y tirador
    tr = t.caja(0.06, 0.545, 0.97, 0.572, 6, 0.6)
    t.pinta(tr, (0.24, 0.245, 0.25), 0.34, 0.6, 1.8)
    t.polvo(0.015)
    t.pinta((1 - paso(0.0, 0.10, t.V)) * ruido(t.h, t.w, 30, 4) * 0.25, (0.20, 0.17, 0.13), 0.95)
    return t


def llanta(n, tipo):
    t = Lam(n, (0.012, 0.012, 0.012), 0.7)
    x, y = (t.U - 0.5) * 2.04, (t.V - 0.5) * 2.04
    r, a = np.hypot(x, y), np.arctan2(y, x)
    if tipo == "c":                                            # rueda de chapa pintada de gris aluminio, con ventanas, pestaña y óxido en los cantos
        t.C[:] = (0.235, 0.238, 0.245); t.G[:] = 0.42; t.M[:] = 0.35
        f = ((a + np.pi / 2) / (2 * np.pi) * 10) % 1 - 0.5
        q = np.hypot(f * 2 * np.pi * 0.68 / 10 / 0.120, (r - 0.68) / 0.088)
        ag = 1 - paso(0.86, 1.0, q)
        cerco = np.exp(-((q - 1.16) / 0.13) ** 2)              # labio embutido alrededor de cada ventana
        t.H += cerco * 2.2
        t.pinta(ag, (0.003, 0.003, 0.003), 0.95, 0.0, h=-6); t.O *= 1 - ag * 0.85
        t.O *= 1 - 0.55 * np.exp(-((r - 0.865) / 0.030) ** 2)  # encuentro del disco con el aro
        t.O *= 1 - 0.35 * np.exp(-((r - 0.43) / 0.03) ** 2)
        t.H += 2.0 * np.exp(-((r - 0.955) / 0.022) ** 2)
        n_ = ruido(t.h, t.w, 18, 5)
        t.pinta(paso(0.66, 0.84, n_) * np.clip(cerco * 0.5 + np.exp(-((r - 0.865) / 0.04) ** 2) * 0.7, 0, 1), (0.15, 0.062, 0.026), 0.95, 0.0)
        t.pinta(np.clip(0.10 + n_ * 0.30 * paso(0.3, 0.95, r), 0, 1), (0.13, 0.11, 0.088), 0.9, 0.0)
        return t
    m = (r < 0.17) * 1.0
    N, dob, an = (5, 0.11, 0.055) if tipo == "a" else (10, 0.0, 0.062)
    for i in range(N):
        for sg in ((-1, 1) if dob else (0,)):
            c = 2 * np.pi * i / N + np.pi / 2
            d = np.abs(x * np.sin(c) - y * np.cos(c) - sg * dob * (0.5 + 0.5 * r)) + 9 * ((x * np.cos(c) + y * np.sin(c)) < 0)
            m = np.maximum(m, (1 - paso(an - 0.012, an + 0.012, d)) * (r > 0.1) * (r < 0.95))
    m = np.maximum(m, paso(0.89, 0.92, r) * (r < 1.0))
    t.pinta(m, (0.46, 0.46, 0.47) if tipo == "a" else (0.30, 0.30, 0.31), 0.35, 0.7)
    t.O *= 0.35 + 0.65 * m
    return t


def salpicadero():
    t = Lam("salpicadero", (0.030, 0.030, 0.032), 0.60)
    t.grano(0.55, 4)
    U, V = t.U, t.V
    # moldura clara de lado a lado
    mo = t.caja(0.02, 0.665, 0.98, 0.745, 10, 0.8)
    t.pinta(mo, (0.135, 0.14, 0.15), 0.36, 0.2, 1.6)
    t.surco(np.clip(t.caja(0.017, 0.655, 0.983, 0.755, 12, 0.6) - t.caja(0.02, 0.665, 0.98, 0.745, 10, 0.6), 0, 1), 1.5)
    # aireadores
    for u0, u1, v0, v1 in ((0.020, 0.105, 0.72, 0.93), (0.895, 0.980, 0.72, 0.93), (0.405, 0.478, 0.785, 0.95), (0.522, 0.595, 0.785, 0.95)):
        m = t.caja(u0, v0, u1, v1, 14, 0.6)
        b = np.clip(t.caja(u0 - 0.004, v0 - 0.018, u1 + 0.004, v1 + 0.018, 18, 0.6) - m, 0, 1)
        t.pinta(b, (0.10, 0.10, 0.105), 0.35, 0.3, 2.0)
        lam = (np.sin((V - v0) * t.h * 2 * np.pi / 13) * 0.5 + 0.5)
        t.C = t.C * (1 - m[..., None]) + m[..., None] * (0.004 + 0.030 * lam[..., None])
        t.H += m * (lam * 3 - 5); t.O *= 1 - m * (0.65 - 0.4 * lam)
        uc = (u0 + u1) / 2
        t.pinta(t.caja(uc - 0.004, (v0 + v1) / 2 - 0.03, uc + 0.004, (v0 + v1) / 2 + 0.03, 4, 0.5), (0.05, 0.05, 0.052), 0.4, h=5)
    # consola: tres mandos y teclas
    co = t.caja(0.395, 0.16, 0.605, 0.64, 16, 0.8)
    t.pinta(co, (0.012, 0.012, 0.013), 0.30, 0.0, 1.5)
    asp = t.w / t.h
    for i, uc in enumerate((0.428, 0.5, 0.572)):
        r = np.hypot((U - uc) * asp, V - 0.36)
        t.pinta(1 - paso(0.098, 0.104, r), (0.16, 0.16, 0.165), 0.33, 0.6, 3.0)
        t.pinta(1 - paso(0.080, 0.086, r), (0.020, 0.020, 0.021), 0.5, 0.0, 2.0)
        a = np.arctan2(V - 0.36, (U - uc) * asp)
        t.H += ((r > 0.076) & (r < 0.104)) * np.sign(np.sin(a * 36)) * 0.6
        t.pinta(t.masc(lambda d, S, uc=uc: d.line([S(uc, 0.38), S(uc, 0.435)], fill=255, width=9), 0.3), (0.75, 0.75, 0.74), 0.5)
        for k in range(9):
            an = np.pi * (1.25 - 1.5 * k / 8)
            uu, vv = uc + np.cos(an) * 0.127 / asp, 0.36 + np.sin(an) * 0.127
            t.pinta(1 - paso(0.004, 0.007, np.hypot((U - uu) * asp, V - vv)), (0.55, 0.55, 0.54) if i else ((0.12, 0.25, 0.60) if k < 4 else (0.55, 0.12, 0.08)), 0.5)
    for i in range(6):
        uc = 0.418 + i * 0.0328
        t.pinta(t.caja(uc - 0.0135, 0.555, uc + 0.0135, 0.615, 5, 0.5), (0.035, 0.035, 0.037), 0.45, h=2.0)
        t.pinta(t.caja(uc - 0.005, 0.578, uc + 0.005, 0.592, 1), (0.6, 0.6, 0.58), 0.5)
    t.pinta(t.masc(lambda d, S: d.polygon([S(0.5, 0.607), S(0.4945, 0.563), S(0.5055, 0.563)], outline=255, width=6), 0.3), (0.6, 0.03, 0.02), 0.4)
    # guantera
    g = np.clip(t.caja(0.675, 0.12, 0.945, 0.61, 24, 0.7) - t.caja(0.6785, 0.133, 0.9415, 0.597, 20, 0.7), 0, 1)
    t.surco(g, 3.5, 0.8)
    t.pinta(t.caja(0.785, 0.50, 0.835, 0.56, 8, 0.8), (0.012, 0.012, 0.012), 0.5, h=-3)
    # hueco bajo el volante y contacto
    t.surco(np.clip(t.caja(0.105, 0.06, 0.375, 0.52, 20, 0.7) - t.caja(0.1085, 0.073, 0.3715, 0.507, 17, 0.7), 0, 1), 2.4, 0.7)
    r = np.hypot((U - 0.345) * asp, V - 0.60)
    t.pinta(1 - paso(0.03, 0.034, r), (0.35, 0.35, 0.34), 0.35, 0.8, 1.5)
    t.pinta(t.caja(0.3438, 0.58, 0.3462, 0.62, 1), (0.0, 0.0, 0.0), 0.8)
    t.polvo(0.018)
    t.pinta(ruido(t.h, t.w, 40, 4) * paso(0.93, 1.0, V) * 0.12, (0.33, 0.27, 0.20), 0.95)
    return t


def cuadro():
    t = Lam("cuadro", (0.008, 0.008, 0.009), 0.18)
    asp = t.w / t.h
    for uc, n, top in ((0.24, 13, "240"), (0.76, 9, "8")):
        r = np.hypot((t.U - uc) * asp, t.V - 0.47)
        t.pinta(1 - paso(0.004, 0.012, np.abs(r - 0.445)), (0.30, 0.30, 0.31), 0.3, 0.8, 1.5)
        for k in range((n - 1) * 2 + 1):
            an = np.pi * (1.22 - 1.44 * k / ((n - 1) * 2))
            l0 = 0.35 if k % 2 == 0 else 0.385
            m = t.masc(lambda d, S, a=an, l=l0: d.line([S(uc + np.cos(a) * l / asp, 0.47 + np.sin(a) * l), S(uc + np.cos(a) * 0.415 / asp, 0.47 + np.sin(a) * 0.415)], fill=255, width=5 if k % 2 == 0 else 3))
            t.pinta(m, (0.62, 0.62, 0.60), 0.4)
            if k % 2 == 0:
                tx = str(k // 2 * 20) if n == 13 else str(k // 2)
                t.pinta(t.texto(tx, uc + np.cos(an) * 0.285 / asp, 0.47 + np.sin(an) * 0.285, 13 if n == 13 else 17), (0.62, 0.62, 0.60), 0.4)
        a0 = np.pi * 1.22
        t.pinta(t.masc(lambda d, S: d.line([S(uc, 0.47), S(uc + np.cos(a0) * 0.37 / asp, 0.47 + np.sin(a0) * 0.37)], fill=255, width=9)), (0.62, 0.05, 0.02), 0.4, h=1)
        t.pinta(1 - paso(0.055, 0.065, r), (0.02, 0.02, 0.02), 0.4, h=1.5)
    t.pinta(t.caja(0.43, 0.22, 0.57, 0.72, 8, 0.5), (0.030, 0.036, 0.032), 0.12)
    return t


def pantalla():
    t = Lam("pantalla", (0.004, 0.004, 0.005), 0.07)
    n = ruido(t.h, t.w, 50, 5)
    t.G += paso(0.5, 0.75, n) * 0.22                               # huellas de dedos
    for i in range(4):
        t.pinta(t.caja(0.025, 0.20 + i * 0.17, 0.055, 0.25 + i * 0.17, 2), (0.30, 0.30, 0.30), 0.4)
    return t.polvo(0.01)


def disco():
    t = Lam("disco", (0.30, 0.30, 0.30), 0.32, 1.0)
    x, y = (t.U - 0.5) * 0.29, (t.V - 0.5) * 0.29
    r = np.hypot(x, y)
    an = ruido(1, 512, 6, 5)[0]
    t.H += np.interp(r, np.linspace(0, 0.21, 512), an) * 2.0
    t.G += (np.interp(r, np.linspace(0, 0.21, 512), ruido(1, 512, 10, 4)[0]) - 0.5) * 0.5
    ox = (1 - paso(0.078, 0.082, r)) + paso(0.132, 0.136, r)
    t.pinta(np.clip(ox, 0, 1) * (0.6 + 0.4 * ruido(t.h, t.w, 20, 4)), (0.10, 0.042, 0.018), 0.92, 0.1)
    return t


def aro_luz():
    return Lam("aro_luz", (0.6, 0.6, 0.6), 0.2, 1.0)


def bajos():
    t = Lam("bajos", (0.035, 0.034, 0.033), 0.85)
    for v in (0.10, 0.30, 0.52):
        t.pinta(t.caja(0.22, v, 0.80, v + 0.09, 14, 3), h=6)
    t.pinta(t.caja(0.30, 0.02, 0.92, 0.07, 10, 2), (0.10, 0.095, 0.09), 0.6, 0.5, 8)      # tubo de escape
    t.pinta(t.caja(0.02, 0.0, 0.16, 1.0, 10, 2), (0.05, 0.05, 0.05), 0.6, 0.2, 7)
    t.H += (ruido(t.h, t.w, 40, 4) - 0.5) * 3
    return t.polvo(0.16, (0.20, 0.16, 0.12))


def moqueta(n="moqueta", c=(0.028, 0.028, 0.030)):
    t = Lam(n, c, 0.97)
    a = ruido(t.h, t.w, 3, 1)
    t.H += (a - 0.5) * 3
    t.C *= (0.5 + a)[..., None]
    t.pinta(paso(0.35, 1.0, ruido(t.h, t.w, 90, 5)) * 0.16 * (0.4 + a), (0.38, 0.31, 0.22), 0.97)
    return t


def techo_int():
    t = Lam("techo_int", (0.40, 0.395, 0.375), 0.95)
    a = ruido(t.h, t.w, 3, 2)
    t.H += (a - 0.5) * 1.0
    t.C *= (0.86 + 0.28 * a)[..., None]
    t.C *= (0.93 + 0.14 * ruido(t.h, t.w, 130, 4))[..., None]
    return t


def plastico(n="plastico", c=(0.025, 0.025, 0.026), g=0.75, lav=0.35):
    """Plástico granulado; el de fuera, blanqueado por el sol a manchas."""
    t = Lam(n, c, g)
    t.grano(0.7, 4, 0.08)
    q = ruido(t.h, t.w, 150, 5)
    t.pinta(paso(0.25, 0.95, q) * lav * 0.45, (0.075, 0.074, 0.071), 0.76)
    t.pinta(ruido(t.h, t.w, 40, 5) ** 2 * 0.10 * lav, (0.27, 0.225, 0.165), 0.93)
    return t


def chapa_neg():
    t = Lam("chapa_neg", (0.02, 0.02, 0.021), 0.5)
    y, x = np.mgrid[0:t.h, 0:t.w]
    t.H += np.abs((x % 6) - 3) * 1.0
    t.C *= (0.4 + 0.3 * np.abs((x % 6) - 3))[..., None]
    t.pinta(ruido(t.h, t.w, 30, 4) * 0.4, (0.16, 0.13, 0.10), 0.95)
    return t


def faro_lejos():
    """El faro visto de lejos: mascarilla negra, dos bocas claras, la ámbar y la tira de luz de día. u de dentro afuera."""
    t = Lam("faro_lejos", (0.020, 0.020, 0.022), 0.30)
    x, y = t.U * 2, t.V
    for c, ro, col in ((0.52, 0.30, (0.62, 0.63, 0.65)), (1.06, 0.30, (0.52, 0.53, 0.55)), (1.60, 0.19, (0.50, 0.20, 0.03))):
        d = np.hypot(x - c, (y - 0.54) * 1.0)
        t.pinta(1 - paso(ro - 0.03, ro + 0.03, d), col, 0.14, 0.8)
        t.pinta(1 - paso(ro * 0.5, ro * 0.62, d), (0.10, 0.10, 0.11), 0.10, 0.3)
    t.pinta(t.caja(0.03, 0.07, 0.97, 0.15, 5, 0.6), (0.72, 0.73, 0.72), 0.3)
    return t


def reflector():
    """Parábola facetada, vista de frente: el centro de la lámina es el de la bombilla."""
    t = Lam("reflector", (0.80, 0.81, 0.83), 0.12, 1.0)
    x, y = (t.U - 0.5) * 2, (t.V - 0.5) * 2
    r, a = np.hypot(x, y), np.arctan2(y, x)
    f = np.abs((x * 5.5) % 1 - 0.5) * 2                          # husos verticales
    t.H += (1 - f ** 2) * 3.0 * paso(0.25, 0.45, r)
    t.O *= 0.55 + 0.45 * paso(0.0, 0.75, r)
    t.C *= (0.45 + 0.55 * paso(0.05, 0.85, r))[..., None]
    t.pinta(1 - paso(0.10, 0.20, r), (0.05, 0.05, 0.05), 0.4, 0.2)
    return t


def faro_fondo():
    """Mascarilla de dentro del faro: plástico negro satinado con nervios finos y un filete claro que la cruza."""
    t = Lam("faro_fondo", (0.026, 0.026, 0.028), 0.30)
    U, V = t.U, t.V
    t.H += np.sin(V * 2 * np.pi * 40) * 0.5
    t.C *= (1 + 0.14 * np.sin(V * 2 * np.pi * 40))[..., None]
    lis = t.caja(0.0, 0.78, 1.0, 1.0, 8, 1.0)
    t.H *= 1 - lis
    t.pinta(lis, (0.040, 0.040, 0.043), 0.20, 0.0, 2)
    t.pinta(t.caja(0.02, 0.735, 0.98, 0.765, 3, 0.5), (0.45, 0.455, 0.46), 0.22, 0.8, 2)
    return t.polvo(0.02)


def piloto_fondo():
    t = Lam("piloto_fondo", (0.30, 0.010, 0.006), 0.22, 0.35)
    U, V = t.U, t.V
    x, y = U * 40, V * 25
    pr = np.minimum(1 - (np.abs(x % 1 - 0.5) * 2) ** 2, 1 - (np.abs(y % 1 - 0.5) * 2) ** 2)
    t.H += pr * 3.5
    b = t.caja(0.42, 0.10, 0.93, 0.36, 18, 0.8)                   # marcha atrás e intermitente
    t.pinta(b, (0.80, 0.80, 0.79), 0.15, 0.7)
    i = t.caja(0.42, 0.66, 0.93, 0.92, 18, 0.8)
    t.pinta(i, (0.72, 0.30, 0.05), 0.15, 0.6)
    for m in (b, i):
        g = np.hypot(*np.gradient(des(m, 1.0)))
        t.pinta(np.clip(g * 3, 0, 1), (0.03, 0.004, 0.003), 0.3, 0.0, -2)
    return t


def placa():
    """Placa lisa: sin letras, números ni distintivo. Chapa blanca con su filete embutido, dos tornillos y el barro que la tapa a medias."""
    t = Lam("placa", (0.60, 0.60, 0.575), 0.42)
    t.pinta(1 - t.caja(0.006, 0.03, 0.994, 0.97, 6, 0.3), (0.010, 0.010, 0.010), 0.5)
    fil = np.clip(t.caja(0.014, 0.065, 0.986, 0.935, 7, 0.4) - t.caja(0.019, 0.090, 0.981, 0.910, 6, 0.4), 0, 1)
    t.pinta(fil, (0.30, 0.30, 0.29), 0.45, h=1.6)
    asp = t.w / t.h
    for u in (0.17, 0.83):
        r = np.hypot((t.U - u) * asp, t.V - 0.80)
        t.pinta(1 - paso(0.030, 0.040, r), (0.16, 0.155, 0.15), 0.45, 0.6, 2.0)
    g, f = ruido(t.h, t.w, 260, 5), ruido(t.h, t.w, 26, 4)
    barro = np.clip(paso(1.15, 0.0, t.V + (g - 0.5) * 0.35) * 0.80 + 0.16 * f + 0.04, 0, 0.92)      # de abajo arriba, sin manchas que de lejos parezcan letras
    t.pinta(barro, (0.225, 0.185, 0.140), 0.93)
    sal = paso(0.72, 0.88, ruido(t.h, t.w, 9, 3)) * paso(1.1, 0.2, t.V)
    t.pinta(sal * 0.35, (0.13, 0.105, 0.080), 0.95)
    return t.polvo(0.10)


def rejilla():
    """Malla de la parrilla: rombos de plástico negro con el hueco hondo detrás."""
    t = Lam("rejilla", (0.030, 0.030, 0.031), 0.55)
    y, x = np.mgrid[0:t.h, 0:t.w]
    a, b = x / 16.0, y / 11.0
    bar = paso(0.52, 0.80, np.maximum(np.abs(((a + b) % 1) - 0.5), np.abs(((a - b) % 1) - 0.5)) * 2)
    t.C = t.C * (0.10 + 0.90 * bar)[..., None]
    t.H += bar * 5
    t.O *= 0.25 + 0.75 * bar
    t.polvo(0.10)
    t.C *= (0.25 + 0.75 * bar)[..., None]
    return t


def altavoz():
    return plastico("altavoz")


def muestras():
    t = Lam("muestras")
    V = dict(negro=((0.004,) * 3, 0.9, 0), goma_n=((0.020,) * 3, 0.78, 0), plast_osc=((0.024, 0.024, 0.025), 0.52, 0), plast_gris=((0.10, 0.10, 0.105), 0.5, 0),
             plast_claro=((0.34, 0.34, 0.33), 0.55, 0), acero=((0.42, 0.41, 0.40), 0.35, 1), aluminio=((0.58, 0.585, 0.60), 0.30, 0.85), cromo=((0.80, 0.80, 0.81), 0.08, 1),
             espejo=((0.86, 0.87, 0.88), 0.035, 1), blanco=((0.72, 0.72, 0.70), 0.4, 0), rojo=((0.46, 0.010, 0.006), 0.16, 0), rojo_osc=((0.10, 0.004, 0.003), 0.3, 0),
             ambar=((0.75, 0.27, 0.02), 0.2, 0), blanco_led=((0.82, 0.83, 0.82), 0.25, 0), gris_met=((0.11, 0.112, 0.118), 0.33, 0.6), bronce=((0.25, 0.16, 0.09), 0.4, 0.8),
             pinza=((0.16, 0.155, 0.15), 0.6, 0.5), tierra=((0.28, 0.22, 0.16), 0.95, 0), cinturon=((0.018, 0.018, 0.019), 0.75, 0), laton=((0.5, 0.36, 0.14), 0.4, 1),
             vidrio_neg=((0.012, 0.013, 0.018), 0.03, 0), tapiz_claro=((0.34, 0.33, 0.31), 0.95, 0), madera=((0.2, 0.12, 0.06), 0.6, 0), lupa=((0.16, 0.175, 0.20), 0.03, 0.55),
             negro_brillo=((0.007, 0.007, 0.008), 0.12, 0), oxido=((0.13, 0.056, 0.024), 0.93, 0.1), escape=((0.17, 0.155, 0.14), 0.55, 0.8), caja_filtro=((0.03,) * 3, 0.7, 0),
             cable=((0.02,) * 3, 0.7, 0), papel=((0.7, 0.7, 0.67), 0.8, 0))
    for i, n in enumerate(A.MUESTRAS):
        c, g, m = V[n]
        s = (slice((i // 6) * 64, (i // 6) * 64 + 64), slice((i % 6) * 64, (i % 6) * 64 + 64))
        t.C[s], t.G[s], t.M[s] = c, g, m
    return t


def detalle(salida, n=1024):
    """Baldosa de medio metro para la suciedad de chapa y cristal: R motas de polvo, G gotas secas con sal, B ruido de los copos."""
    m = ruido(n, n, 40, 6, 0.9)
    pun = (rng.random((n, n)) < 0.02) * rng.random((n, n))
    motas = np.clip(m * 0.75 + des(pun.astype(float), 0.7) * 3.0, 0, 1)
    q = 2
    g = np.zeros((n, n))
    for _ in range(1500):
        x, y, rr = rng.random() * n, rng.random() * n, 1.6 + 7.5 * rng.random() ** 3.2
        al = 0.35 + 0.65 * rng.random()
        r0 = int(rr * 1.6 + 3)
        iy, ix = np.mgrid[-r0:r0 + 1, -r0:r0 + 1]
        an = np.arctan2(iy, ix)
        rad = rr * (1 + 0.10 * np.sin(an * 2 + x) + 0.06 * np.sin(an * 5 + y))
        d = np.hypot(iy, ix)
        an_ = np.exp(-((d - rad) / (0.55 + rr * 0.07)) ** 2) + 0.28 * (d < rad)
        yy, xx = (int(y) + iy) % n, (int(x) + ix) % n
        g[yy, xx] = np.maximum(g[yy, xx], np.clip(an_, 0, 1) * al)
    im = Image.fromarray((np.stack([motas, g, rng.random((n, n))], -1) * 255).astype(np.uint8))
    im.save(os.path.join(salida, "mp_coches_detalle.webp"), quality=70, method=6)
    im.save(os.path.join(salida, "mp_coches_detalle.png"))


def todo(salida):
    os.makedirs(salida, exist_ok=True)
    detalle(salida)
    col, alt = np.zeros((L, L, 3)), np.zeros((L, L))
    orm = np.zeros((L, L, 3)); orm[..., 0] = 1; orm[..., 1] = 0.7
    nor = np.zeros((L, L, 3)); nor[..., 2] = 1
    piezas = [rodadura(), flanco(), asiento(), tela(), panel_puerta(), llanta("llanta_a", "a"), llanta("llanta_b", "b"), llanta("llanta_c", "c"), altavoz(),
              tela("tela", (0.09, 0.09, 0.1)), plastico("goma", (0.02,) * 3, 0.8), plastico("cuero", (0.022, 0.022, 0.023), 0.5, 0.25), salpicadero(), cuadro(), pantalla(), disco(), aro_luz(),
              bajos(), moqueta(), techo_int(), plastico(), plastico("plastico_int", (0.028, 0.028, 0.030), 0.76, 0.2), faro_lejos(), reflector(), chapa_neg(), faro_fondo(), piloto_fondo(),
              placa(), rejilla(), muestras()]
    for t in piezas:
        s = (slice(t.y, t.y + t.h), slice(t.x, t.x + t.w))
        col[s] = t.C
        per = t.n in ("rodadura", "flanco")
        h = np.pad(t.H, 1, mode="wrap") if per else np.pad(t.H, 1, mode="edge")
        k = 0.40
        n = np.stack([(h[1:-1, :-2] - h[1:-1, 2:]) * 0.5 * k, (h[2:, 1:-1] - h[:-2, 1:-1]) * 0.5 * k, np.ones_like(t.H)], -1)
        nor[s] = n / np.linalg.norm(n, axis=-1, keepdims=True)
        cav = np.clip((des(t.H, 4) - t.H) * 0.10, 0, 0.5)
        orm[s] = np.stack([np.clip(t.O * (1 - cav), 0, 1), np.clip(t.G, 0.03, 1), np.clip(t.M, 0, 1)], -1)
    c = np.clip(col, 0, 1)
    srgb = np.where(c <= 0.0031308, c * 12.92, 1.055 * c ** (1 / 2.4) - 0.055)
    # la verde del normal hacia arriba (glTF): v baja en la imagen, así que se cambia de signo
    nor[..., 1] *= 1
    for n, a, q in (("color", srgb, 86), ("normal", nor * 0.5 + 0.5, 78), ("orm", orm, 81)):
        im = Image.fromarray((np.clip(a, 0, 1) * 255 + 0.5).astype(np.uint8))
        im.save(os.path.join(salida, f"mp_coches_{n}.png"))
        im.save(os.path.join(salida, f"mp_coches_{n}.webp"), quality=q, method=6)
        print(n, os.path.getsize(os.path.join(salida, f"mp_coches_{n}.webp")) // 1024, "KB")


if __name__ == "__main__":
    todo(sys.argv[1])
