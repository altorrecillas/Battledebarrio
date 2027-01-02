"""Dibuja las láminas del barrio: color, normal y ORM. Python del sistema (numpy y PIL), nada descargado.

    python3 -m costa_bar.laminas <carpeta> [comun,chapa,obra,glass]

Todo es la mañana después de un temporal: chapa con gotas y regueros, barro salpicado abajo, óxido que llora. Las franjas repiten en U.
"""
import os
import sys

import numpy as np
from PIL import Image, ImageDraw, ImageFont

from . import plan as A

FU = '/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf'
FE = '/usr/share/fonts/truetype/liberation/LiberationSansNarrow-Bold.ttf'
FM = '/usr/share/fonts/truetype/dejavu/DejaVuSans-Oblique.ttf'


def fuente(t, f=FU):
    for q in (f, FU, FE):
        if os.path.exists(q):
            return ImageFont.truetype(q, int(t))
    return ImageFont.load_default()


def hx(s, k=1.0):
    v = [int(s[i:i + 2], 16) / 255 for i in (1, 3, 5)]
    return np.array([k * (c / 12.92 if c <= .04045 else ((c + .055) / 1.055) ** 2.4) for c in v])


def paso(a, b, x):
    t = np.clip((x - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


class Lam:
    """Trozo de lámina. C color lineal, H relieve en píxeles, G rugosidad, M metal, O oclusión, T dónde tiñe la instancia. Repite en los dos sentidos."""

    def __init__(self, n, c, g=.6, m=0.0, semilla=1, tinte=0.0):
        self.n = n
        _, _, self.w, self.h = A.R[A.DE[n]][n]
        s = (self.h, self.w)
        self.r = np.random.default_rng(semilla)
        self.C = np.broadcast_to(np.asarray(c, float), (*s, 3)).astype(np.float32).copy()
        self.H, self.G, self.M, self.O, self.T = (np.full(s, float(v), np.float32) for v in (0, g, m, 1, tinte))
        self.V = (1 - (np.arange(self.h, dtype=np.float32) + .5) / self.h)[:, None] * np.ones((1, self.w), np.float32)      # 0 abajo, 1 arriba
        self.U = ((np.arange(self.w, dtype=np.float32) + .5) / self.w)[None] * np.ones((self.h, 1), np.float32)

    # ---- campos
    def ruido(self, px, est=(1, 1), octavas=4, p=.55):
        """0-1, mancha mayor de px píxeles; est: estirón en x e y."""
        fy, fx = np.fft.fftfreq(self.h)[:, None] * px * est[1], np.fft.rfftfreq(self.w)[None] * px * est[0]
        out = 0
        for o in range(octavas):
            f2 = (fx / 2 ** o) ** 2 + (fy / 2 ** o) ** 2
            q = np.fft.irfft2(np.fft.rfft2(self.r.standard_normal((self.h, self.w))) * f2 * np.exp(-f2 * 2.2), s=(self.h, self.w))
            out = out + q / max(q.std(), 1e-9) * p ** o
        out = out / out.std()
        return np.clip(.5 + out * .2, 0, 1).astype(np.float32)

    def des(self, a, px):
        f2 = np.fft.rfftfreq(self.w)[None] ** 2 + np.fft.fftfreq(self.h)[:, None] ** 2
        return np.fft.irfft2(np.fft.rfft2(a) * np.exp(-2 * (np.pi * px) ** 2 * f2), s=(self.h, self.w)).astype(np.float32)

    def des_v(self, a, px):
        f2 = np.fft.fftfreq(self.h)[:, None] ** 2
        return np.fft.ifft(np.fft.fft(a, axis=0) * np.exp(-2 * (np.pi * px) ** 2 * f2), axis=0).real.astype(np.float32)

    def baja(self, a, largo):
        """lo que escurre hacia abajo desde cada punto de a: cola exponencial de `largo` píxeles."""
        out, q, k = np.zeros_like(a), np.zeros(self.w, np.float32), np.exp(-1.0 / largo)
        for i in range(self.h):
            q = np.maximum(q * k, a[i])
            out[i] = q
        return out

    def masc(self, f, q=2):
        """máscara dibujada con PIL. f(d, S): S pasa de (u, v) a píxeles."""
        im = Image.new('L', (self.w * q, self.h * q), 0)
        f(ImageDraw.Draw(im), lambda u, v: (u * self.w * q, (1 - v) * self.h * q))
        return np.asarray(im.resize((self.w, self.h), Image.BOX), np.float32) / 255

    def texto(self, t, u, v, alto, f=FU, ancho=None, giro=0):
        """texto centrado en (u, v); alto y ancho en píxeles de la lámina."""
        q = 3
        fu = fuente(alto * q * 1.36, f)
        w = int(fu.getlength(t)) + 12
        im = Image.new('L', (w, int(alto * q * 2)), 0)
        ImageDraw.Draw(im).text((6, int(alto * q * .2)), t, 255, font=fu)
        bb = im.getbbox() or (0, 0, 1, 1)
        im = im.crop(bb)
        if ancho:
            im = im.resize((int(ancho * q), im.height))
        if giro:
            im = im.rotate(giro, expand=True, resample=Image.BICUBIC)
        g = Image.new('L', (self.w * q, self.h * q), 0)
        g.paste(im, (int(u * self.w * q - im.width / 2), int((1 - v) * self.h * q - im.height / 2)))
        return np.asarray(g.resize((self.w, self.h), Image.BOX), np.float32) / 255

    # ---- capas
    def pinta(self, m, c=None, g=None, met=None, h=None, t=None):
        m = np.clip(np.asarray(m, np.float32), 0, 1)
        if c is not None:
            self.C = self.C * (1 - m[..., None]) + np.asarray(c, np.float32) * m[..., None]
        for k, v in (('G', g), ('M', met), ('T', t)):
            if v is not None:
                setattr(self, k, getattr(self, k) * (1 - m) + np.asarray(v, np.float32) * m)
        if h is not None:
            self.H = self.H + np.asarray(h, np.float32) * m
        return self

    def tono(self, px=160, k=.16, est=(1, 1)):
        self.C = self.C * (1 + (self.ruido(px, est) - .5) * 2 * k)[..., None]
        return self

    def grano(self, px=4, k=.3, dg=.05):
        n = self.ruido(px, octavas=2)
        self.H += (n - .5) * 2 * k
        self.G += (n - .5) * 2 * dg
        return self

    def rayas(self, n, largo=(30, 160), ang=12, grueso=(1, 2), vert=False):
        """arañazos: máscara."""
        r = self.r

        def f(d, S):
            for _ in range(n):
                x, y, l_ = r.uniform(0, self.w * 2), r.uniform(0, self.h * 2), r.uniform(*largo) * 2
                a = np.radians(r.normal(90 if vert else 0, ang))
                c = r.uniform(-.1, .1) * l_
                p = [(x + np.cos(a) * l_ * t - np.sin(a) * c * np.sin(t * 3.14), y + np.sin(a) * l_ * t + np.cos(a) * c * np.sin(t * 3.14)) for t in np.linspace(0, 1, 6)]
                for dx in (0, -self.w * 2):
                    d.line([(q[0] + dx, q[1]) for q in p], fill=int(r.uniform(90, 255)), width=int(r.integers(grueso[0], grueso[1] + 1)))
        return self.masc(f)

    def oxido(self, k, escala=70, borde=3.0, llora=90, met=.25):
        """k: dónde y cuánto (0-1). Picaduras con la pintura levantada en el borde y churretes que bajan."""
        n = self.ruido(escala, octavas=6, p=.72)
        m = paso(.0, .09, n - (1 - k * .62))
        fino = self.ruido(9, octavas=3, p=.8)
        c = np.array((.20, .075, .028)) * (1 - fino[..., None]) + np.array((.36, .155, .055)) * fino[..., None]
        c = c * (.45 + .8 * self.ruido(26)[..., None])
        halo = np.clip(self.des(m, borde * 2.2) * 1.5 - m, 0, 1)
        ch = self.baja(m * (self.ruido(5, (1, 14)) > .56), llora) * (1 - m) * .8
        ch = self.des(ch, .9)
        self.pinta(ch * .62, (.24, .105, .045), .55, t=.25)
        self.pinta(halo * .5, (.30, .14, .07), .7, t=.35)
        self.pinta(m, c, .86, met, h=-1.1, t=0)
        self.H += m * (fino - .5) * 2.6 + np.clip(halo - .3, 0, 1) * .8
        return m

    def barro(self, hasta, k=.8, c=(.105, .078, .052)):
        """salpicado de barro desde abajo: denso al pie y a motas más arriba (hasta: fracción del alto)."""
        v = np.clip(self.V / hasta, 0, 1.6)
        n, f = self.ruido(70, octavas=5, p=.7), self.ruido(4.5, octavas=2)
        m = paso(.0, 1.5, (1 - v) * 1.15 + (n - .5) * 1.1)
        fl = .55 + .9 * (self.ruido(16, (1, 3.5), 3) - .5) * 2                      # lavado a tiras por la lluvia
        mot = paso(.70, .82, f + np.clip(1.1 - v, 0, 1) * .17 - .06) * np.clip(1.6 - v, 0, 1)
        q = np.clip(m * .62 * k * np.clip(fl, .25, 1.4) + mot * .55 * k, 0, 1)
        self.pinta(q, np.asarray(c) * (1 + (n - .5)[..., None] * .7), None, 0, h=.25, t=0)
        self.G = self.G * (1 - q * .8) + .58 * q * .8
        return q

    def regueros(self, n, largo=(.2, .9), k=.5, c=(.06, .052, .042), grueso=5.0, desde=None):
        """churretones verticales de suciedad que empiezan arriba (o en `desde`) y se van perdiendo."""
        m = np.zeros((self.h, self.w), np.float32)
        x = np.arange(self.w)
        for _ in range(n):
            x0, an, l_ = self.r.uniform(0, self.w), grueso * self.r.uniform(.4, 1.6), self.r.uniform(*largo)
            y0 = self.r.uniform(.9, 1.0) if desde is None else desde[self.r.integers(len(desde))] + self.r.uniform(-.01, .01)
            dx = (x - x0 + self.w / 2) % self.w - self.w / 2
            t = (y0 - self.V[:, 0]) / l_
            pf = np.where((t > 0) & (t < 1), np.clip(1 - t, 0, 1) ** .8 * paso(0, .03, t), 0)
            cen = np.cumsum(self.r.normal(0, .10, self.h))
            g = np.exp(-((dx[None] - cen[:, None]) / an) ** 2)
            m = np.maximum(m, g * pf[:, None] * self.r.uniform(.4, 1))
        m = m * (.5 + self.ruido(14, (1, 5)))
        self.pinta(np.clip(m * k, 0, 1), c, None, t=.3)
        self.G += np.clip(m * k, 0, 1) * .12
        return m

    def gotas(self, n, r=(1.3, 5.2), corre=.03, llena=1.0, osc=.16, techo=False, brillo=.06):
        """gotas de lluvia: casquetes con relieve, lisos y algo más oscuros por dentro; unas pocas han corrido y dejan su surco limpio."""
        B = np.zeros((self.h, self.w), np.float32)
        M = np.zeros_like(B)
        rr = r[0] + (r[1] - r[0]) * self.r.random(n) ** 3.0
        dens = self.ruido(120, octavas=2)
        for R_ in rr:
            x, y = self.r.uniform(0, self.w), self.r.uniform(0, self.h)
            if self.r.random() > .35 + 1.1 * dens[int(y) % self.h, int(x) % self.w]:
                continue
            k = int(R_ * 1.7 + 3)
            iy, ix = np.mgrid[-k:k + 1, -k:k + 1].astype(np.float32)
            est = 1.0 if techo else self.r.uniform(1.0, 1.35)
            an = np.arctan2(iy, ix)
            d = np.hypot(ix, iy / est - (0 if techo else .10 * R_)) / (R_ * (1 + .12 * np.sin(an * 2 + x) + .07 * np.sin(an * 3 + y)))
            q = np.sqrt(np.clip(1 - d * d, 0, 1)) * R_ * .62
            yy, xx = (int(y) + iy.astype(int)) % self.h, (int(x) + ix.astype(int)) % self.w
            B[yy, xx] = np.maximum(B[yy, xx], q)
            M[yy, xx] = np.maximum(M[yy, xx], paso(1.05, .8, d))
            if not techo and R_ > r[1] * .5 and self.r.random() < corre * 10:          # la que ha corrido
                l_ = int(self.r.uniform(25, 150))
                cx = x + np.cumsum(self.r.normal(0, .32, l_))
                for j in range(l_):
                    yj = (int(y) - j - int(R_)) % self.h
                    if yj > y:
                        break
                    for dx in range(-int(R_ * .7), int(R_ * .7) + 1):
                        xj = int(cx[j] + dx) % self.w
                        B[yj, xj] = max(B[yj, xj], .5 * (1 - abs(dx) / (R_ * .7 + 1)) * (1 - j / l_))
                        M[yj, xj] = max(M[yj, xj], .55 * (1 - j / l_))
        self.H += B * llena
        self.C *= (1 - M * osc)[..., None]
        self.G = self.G * (1 - M) + brillo * M
        return M

    def remata(self, k=1.0):
        """normal (glTF, y hacia arriba) y oclusión de los huecos."""
        h = self.H
        dx, dy = (np.roll(h, -1, 1) - np.roll(h, 1, 1)) * .5 * k, (np.roll(h, -1, 0) - np.roll(h, 1, 0)) * .5 * k
        dx[:, 0] = dx[:, 1] if self.w != A.TAM[A.DE[self.n]][0] else dx[:, 0]
        dy[0] = dy[1]
        dy[-1] = dy[-2]
        if self.w != A.TAM[A.DE[self.n]][0]:
            dx[:, -1] = dx[:, -2]
        N = np.stack([-dx, dy, np.ones_like(dx)], -1)
        t = np.hypot(N[..., 0], N[..., 1])
        N[..., :2] *= (1.6 * np.tanh(t / 1.6) / np.maximum(t, 1e-6))[..., None]
        N /= np.linalg.norm(N, axis=-1, keepdims=True)
        cav = np.clip((self.des(h, 5) - h) * .09, 0, .6)
        return N, np.clip(self.O * (1 - cav), 0, 1)


# ------------------------------------------------------------------------------------------------ lámina común
def galva():
    t = Lam('galva', hx('#8f9596'), .44, .78, 11)
    r, (h, w) = t.r, (t.h, t.w)                                              # flor de cinc: celdas angulosas
    k = 900
    px, py, v = r.uniform(0, w, k), r.uniform(0, h, k), r.random(k)
    Y, X = np.mgrid[0:h, 0:w].astype(np.float32)
    d0, q = np.full((h, w), 1e9, np.float32), np.zeros((h, w), np.float32)
    for x, y, c in zip(px, py, v):
        s = 46
        xs, ys = np.arange(int(x) - s, int(x) + s), np.arange(int(y) - s, int(y) + s)
        d = np.abs(xs[None] - x) * (.8 + .4 * c) + np.abs(ys[:, None] - y) * (1.2 - .4 * c) + .35 * np.abs(xs[None] - x + ys[:, None] - y)
        ix = np.ix_(ys % h, xs % w)
        m = d < d0[ix]
        d0[ix] = np.where(m, d, d0[ix])
        q[ix] = np.where(m, c, q[ix])
    q = t.des(q, .8)
    t.C *= (.84 + .32 * q)[..., None]
    t.G += (q - .5) * .16
    t.tono(220, .10).grano(3, .15)
    t.pinta(paso(.62, .95, t.ruido(120, octavas=5, p=.6)) * .55, (.46, .46, .44), .72, .2)          # sales blancas
    t.regueros(46, (.3, 1.0), .5, (.10, .085, .065), 4)
    t.oxido(np.full((h, w), .17, np.float32), 70, 2, 40)
    t.gotas(2600, (1.0, 3.6))
    return t


def azulgris():
    t = Lam('azulgris', hx('#39434c'), .42, .0, 12)
    t.tono(200, .12).grano(3, .12)
    t.pinta(t.rayas(70, (10, 80)) * .5, (.16, .17, .18), .5)
    t.oxido(np.full((t.h, t.w), .12, np.float32), 60, 2, 50)
    t.regueros(40, (.3, 1), .45, (.10, .09, .075), 4)
    t.gotas(1900, (1.0, 3.8))
    return t


def rojo():
    t = Lam('rojo', hx('#a8202a'), .34, 0, 13)
    t.tono(240, .14).grano(3, .10)
    t.pinta(t.ruido(260, octavas=3) * .30, hx('#b04044'), .42)                                  # rojo quemado por el sol
    t.pinta(t.rayas(120, (10, 110)) * .55, hx('#c98a86'), .55)
    m = paso(.80, .83, t.ruido(60, octavas=6, p=.75))                                # desconchones hasta la imprimación
    t.pinta(m, (.30, .29, .27), .62, .1, h=-.9)
    t.oxido(np.full((t.h, t.w), .17, np.float32), 90, 2, 60)
    t.regueros(40, (.3, 1), .4, (.07, .045, .035), 4)
    t.gotas(2600, (1.0, 4.2))
    return t


def madera():
    """poste creosotado y viejo: la fibra corre en U."""
    t = Lam('madera', hx('#6d5b47'), .78, 0, 14)
    v, f = t.ruido(190, (1, .09), 6, .7), t.ruido(60, (1, .05), 4, .8)
    t.C *= (.48 + .75 * v + .30 * f)[..., None]
    t.H += (v - .5) * 3.2 + (f - .5) * 2.2
    gri = paso(.45, .75, t.ruido(260))
    t.pinta(gri * .55, hx('#8b8780') * 1, .85)
    fe = paso(.685, .73, t.ruido(210, (1, .035), 3, .6))                           # fendas largas
    t.pinta(fe, (.014, .010, .008), .95, h=-6)
    t.O *= 1 - fe * .7
    for _ in range(20):                                                             # nudos
        x, y, a = t.r.uniform(0, t.w), t.r.uniform(20, t.h - 20), t.r.uniform(8, 17)
        d = np.hypot(((np.arange(t.w) - x + t.w / 2) % t.w - t.w / 2)[None] / 1.7, np.arange(t.h)[:, None] - y) / a
        t.pinta(np.exp(-d ** 4), (.05, .032, .02), .7, h=1.4)
        t.H += np.sin(np.clip(d, 0, 3) * 9) * np.exp(-d * 1.3) * 1.1
    t.C *= (1 - .32 * paso(.35, .7, t.ruido(300)))[..., None]                       # empapada: más oscura y lisa a manchas
    t.G -= .28 * paso(.4, .7, t.ruido(300))
    return t


def tablero():
    """tableros de mercadillo: tablas de 12 cm de chapa de pino, con lechada de pintura gastada."""
    t = Lam('tablero', hx('#a98a60'), .66, 0, 15)
    n = 4
    k = (t.V * n).astype(int)
    f = t.V * n - k
    v, g = t.ruido(230, (1, .10), 6, .7), t.ruido(50, (1, .05), 4, .8)
    t.C *= (.58 + .55 * v + .25 * g + np.array([.0, .12, -.10, .05])[np.clip(k, 0, 3)])[..., None]
    t.H += (v - .5) * 1.4 + (g - .5) * 1.2
    ca = [hx('#3f6f8c'), None, hx('#b7b2a4'), None]
    des = paso(.36, .60, t.ruido(110, (1, .35), 6, .75))
    for i, c in enumerate(ca):
        if c is not None:
            t.pinta(des * (k == i), c * .9, .5, h=.5)
    j = paso(.045, .02, np.minimum(f, 1 - f))
    t.pinta(j, (.012, .009, .007), .95, h=-5)
    t.O *= 1 - j * .7
    for x in np.arange(0, t.w, 512):                                               # clavos con su lágrima
        for i in range(n):
            for dy in (.28, .72):
                d = np.hypot(np.arange(t.w)[None] - x - 30 - 9 * i, np.arange(t.h)[:, None] - (1 - (i + dy) / n) * t.h)
                t.pinta(paso(4.5, 3, d), (.14, .07, .035), .6, .5, h=.8)
                t.pinta(t.baja(paso(4, 2, d), 12) * .5, (.07, .045, .03))
    t.C *= (1 - .30 * paso(.35, .7, t.ruido(280)))[..., None]
    t.G -= .30 * paso(.4, .7, t.ruido(280))
    t.gotas(900, (1.2, 4.0), techo=True)
    return t


def damero():
    """chapa antideslizante de aluminio: lágrimas cruzadas cada 32 px."""
    t = Lam('damero', hx('#8b8d8e'), .40, .85, 16)
    Y, X = np.mgrid[0:t.h, 0:t.w].astype(np.float32)
    p = 32
    i, j = np.floor(X / p), np.floor(Y / p)
    x, y = (X % p) - p / 2, (Y % p) - p / 2
    s = np.where((i + j) % 2 == 0, 1, -1)
    a, b = (x + s * y) * .7071, (x - s * y) * .7071
    m = paso(1.25, .75, np.hypot(a / 12.5, b / 3.6))
    t.H += m * 3.0
    t.C *= (.82 + .34 * m * t.ruido(70))[..., None]
    t.G -= m * .12
    t.pinta(t.ruido(120, octavas=6, p=.7) * (1 - m) * .75, (.085, .072, .055), .6, .1)
    t.oxido(np.full((t.h, t.w), .22, np.float32), 60, 2, 10)
    t.gotas(1500, (1.2, 4.6), techo=True)
    return t


def gavion():
    """malla de alambre con piedra beige: las piedras, celdas redondeadas con su tono; el alambre va en geometría."""
    t = Lam('gavion', (.085, .070, .050), .9, 0, 17)
    fo = t.ruido(18, octavas=3, p=.7)                                              # piedra menuda del fondo
    t.C *= (.35 + 1.5 * fo)[..., None]
    t.H += (fo - .5) * 7
    r, h, w = t.r, t.h, t.w
    k, pts = 420, []
    for _ in range(26 * k):                                                        # puntos separados
        x, y, q = r.uniform(0, w), r.uniform(0, h), r.uniform(17, 36) if _ % 3 else r.uniform(30, 46)
        if not pts or (np.minimum(abs(x - np.array(pts)[:, 0]), w - abs(x - np.array(pts)[:, 0])) ** 2 + np.minimum(abs(y - np.array(pts)[:, 1]), h - abs(y - np.array(pts)[:, 1])) ** 2 > ((q + np.array(pts)[:, 2]) * .64) ** 2).all():
            pts.append((x, y, q))
    d1, d2, idc = np.full((h, w), 1e9, np.float32), np.full((h, w), 1e9, np.float32), np.zeros((h, w), int)
    wx, wy = (t.ruido(60, octavas=2, p=.35) - .5) * 24, (t.ruido(60, octavas=2, p=.35) - .5) * 24
    Y, X = np.mgrid[0:h, 0:w].astype(np.float32)
    for i, (x, y, q) in enumerate(pts):
        dx, dy = (X + wx - x + w / 2) % w - w / 2, (Y + wy - y + h / 2) % h - h / 2
        a = i * 2.4
        d = np.hypot((dx * np.cos(a) + dy * np.sin(a)) * 1.18, (dy * np.cos(a) - dx * np.sin(a)) * .88) / q
        m = d < d1
        d2 = np.where(m, d1, np.minimum(d2, d))
        idc = np.where(m, i, idc)
        d1 = np.where(m, d, d1)
    b = paso(.03, .24, d2 - d1)
    tono = np.array([hx(c) for c in ('#c7b393', '#b6a48a', '#a8977c', '#d2c3a6', '#97897a', '#bfa985')])[r.integers(0, 6, len(pts))] * r.uniform(.75, 1.12, (len(pts), 1))
    fino, gor = t.ruido(7, octavas=3), t.ruido(50, octavas=4, p=.7)
    c = tono[idc] * (.55 + .55 * fino + .35 * gor)[..., None]
    t.pinta(b, c, .74)
    dom = np.sqrt(np.clip(1 - (d1 / 1.25) ** 2, 0, 1))
    t.H += b * (6 + 12 * dom + (gor - .5) * 10 + (fino - .5) * 2.4)
    t.O *= .42 + .58 * b
    t.pinta(paso(.45, .1, t.V) * b * .55 * t.ruido(60), (.09, .07, .045), .85)       # tierra salpicada abajo
    t.C *= (1 - .28 * paso(.4, .75, t.ruido(200)))[..., None]
    t.G -= .34 * paso(.4, .75, t.ruido(200)) * b
    return t


def oscuro():
    """hormigón ligero gris muy oscuro de los macetones."""
    t = Lam('oscuro', hx('#4b4d4f'), .62, 0, 18)
    t.tono(200, .16).grano(3, .25)
    por = paso(.82, .88, t.ruido(7, octavas=2))
    t.pinta(por, (.018, .018, .018), .9, h=-2.2)
    t.pinta(t.rayas(60, (12, 90), 40) * .5, (.16, .16, .155), .8)
    m = paso(.81, .84, t.ruido(60, octavas=6, p=.75))
    t.pinta(m, (.16, .155, .148), .85, h=-1.8)                                      # golpes que enseñan el árido
    t.regueros(60, (.2, .9), .55, (.24, .225, .195), 7)                              # cal que ha escurrido
    t.C *= (1 - .30 * paso(.4, .7, t.ruido(240, (1, .6))))[..., None]
    t.G -= .26 * paso(.4, .7, t.ruido(240, (1, .6)))
    t.gotas(900, (1.0, 3.4))
    return t


def losa():
    t = Lam('losa', hx('#c9c5ba'), .55, 0, 19)
    t.tono(180, .10).grano(3, .2)
    t.pinta(paso(.73, .79, t.ruido(6, octavas=2)), (.25, .24, .22), .9, h=-1.4)
    t.pinta(t.ruido(140, octavas=5, p=.7) * .55, (.22, .20, .165), .7)
    for x in (0, 1024):                                                             # junta cada 2 m
        t.pinta(paso(4, 2, np.abs((np.arange(t.w) - x + t.w / 2) % t.w - t.w / 2))[None] * np.ones((t.h, 1)), (.05, .045, .04), .9, h=-3)
    t.G -= .25 * paso(.35, .7, t.ruido(260))
    t.gotas(800, (1.3, 4.4), techo=True)
    return t


def vinilo():
    """anuncio que tapa las lunas del lado izquierdo del autobús: acuario inventado, peces de papel y olas."""
    t = Lam('vinilo', hx('#0f5d78'), .30, 0, 20)
    t.C[:] = (hx('#0b4560') * (1 - t.V[..., None]) + hx('#1f93a3') * t.V[..., None])
    u, v = t.U, t.V
    for i, (c, a, b) in enumerate(((hx('#0d6a80'), .52, 5), (hx('#0a5068'), .36, 7), (hx('#083a52'), .20, 9))):
        t.pinta(paso(0, .02, a + .07 * np.sin(u * 6.283 * b + i * 2) + .03 * np.sin(u * 6.283 * (b * 2 + 1)) - v), c)
    r = t.r

    def peces(d, S):
        for _ in range(26):
            x, y, l_ = r.uniform(.02, .98) * t.w * 2, r.uniform(.2, .9) * t.h * 2, r.uniform(26, 70)
            if .03 < x / t.w / 2 < .43 or .62 < x / t.w / 2 < .97 and .22 < y / t.h / 2 < .68:             # el texto, limpio
                y = (.93 if r.random() < .5 else .07) * t.h * 2
                l_ *= .45
            s = r.choice((-1, 1))
            d.ellipse([x - l_, y - l_ * .42, x + l_, y + l_ * .42], fill=255)
            d.polygon([(x - s * l_ * .8, y), (x - s * l_ * 1.5, y - l_ * .5), (x - s * l_ * 1.35, y), (x - s * l_ * 1.5, y + l_ * .5)], fill=255)
    for c in ('#f2913d', '#f5d76a', '#e8efe9'):
        m = t.masc(peces)
        t.pinta(m, hx(c))

    def burbujas(d, S):
        for _ in range(40):
            x, y, q = S(r.normal(.60, .05), 0)[0], r.uniform(.05, .95) * t.h * 2, r.uniform(5, 16)
            d.ellipse([x - q, y - q, x + q, y + q], outline=255, width=3)
    t.pinta(t.masc(burbujas) * .7, hx('#cfeef0'))
    t.pinta(t.texto('FONS BLAU', .22, .60, 84, FU), hx('#f4f7f2'))
    t.pinta(t.texto('acuari de paper · obert cada dia', .22, .24, 26, FE), hx('#f5d76a'))
    t.pinta(t.texto('vine a mullar-te', .80, .55, 46, FM), hx('#f4f7f2'))
    t.C *= .82
    for x in range(0, t.w, 341):                                                   # junta de cada luna, que se adivina debajo
        t.pinta(paso(5, 3, np.abs(np.arange(t.w) - x))[None] * np.ones((t.h, 1)) * .8, (.012, .014, .016), .5, h=-1.2)
    t.regueros(60, (.3, 1), .5, (.10, .09, .075), 4)
    t.barro(.18, .5)
    return t


def mapa():
    """panel de la marquesina: plano de una red de autobuses que no existe."""
    t = Lam('mapa', hx('#e9e6da'), .26, 0, 21)
    L_ = lambda d, S, p, a, c=255: d.line([S(*q) for q in p], fill=c, width=a, joint='curve')     # noqa: E731
    t.pinta(t.masc(lambda d, S: d.rectangle([*S(0, 1), *S(1, .885)], fill=255)), hx('#8e1f2b'))
    t.pinta(t.texto('XARXA DE PLATJA', .40, .945, 30, FE), hx('#f3efe4'))
    t.pinta(t.texto('línies 1 · 4 · 7 · N', .33, .905, 13, FU), hx('#e9c9a0'))
    t.pinta(t.masc(lambda d, S: d.polygon([S(1, .12), S(1, .50), S(.86, .44), S(.74, .36), S(.66, .25), S(.50, .17), S(.44, .12)], fill=255)), hx('#a9ccd3'))
    t.pinta(t.texto('MAR', .87, .25, 24, FE) * .8, hx('#5b8f9d'))

    def calles(d, S):
        r = np.random.default_rng(5)
        for i in range(12):
            a, b = r.uniform(.05, .6), r.uniform(.15, .85)
            L_(d, S, [(a, b), (a + r.uniform(.1, .35), b + r.uniform(-.06, .06))], 5)
            L_(d, S, [(a + .1, b), (a + .1 + r.uniform(-.05, .05), b - r.uniform(.05, .2))], 5)
    t.pinta(t.masc(calles) * .8, hx('#d2cbb9'))
    lin = [('#c43a2f', [(.06, .78), (.24, .78), (.36, .68), (.36, .50), (.52, .36), (.72, .36)], '1'), ('#2c6ea3', [(.08, .24), (.20, .36), (.36, .50), (.56, .62), (.84, .62)], '4'),
           ('#d99a22', [(.14, .84), (.14, .60), (.28, .46), (.28, .22), (.40, .16)], '7'), ('#3b3f6b', [(.52, .84), (.52, .36), (.60, .20)], 'N')]
    for c, p, n in lin:
        t.pinta(t.masc(lambda d, S: L_(d, S, p, 17)), hx(c))
    for c, p, n in lin:
        for a, b in zip(p[:-1], p[1:]):
            m = max(1, int(np.hypot(a[0] - b[0], a[1] - b[1]) / .09))
            for k in range(m + 1):
                q = (a[0] + (b[0] - a[0]) * k / m, a[1] + (b[1] - a[1]) * k / m)
                t.pinta(t.masc(lambda d, S: d.ellipse([S(*q)[0] - 9, S(*q)[1] - 9, S(*q)[0] + 9, S(*q)[1] + 9], fill=255)), hx('#f8f6ee'))
        t.pinta(t.masc(lambda d, S: d.ellipse([S(*p[0])[0] - 30, S(*p[0])[1] - 30, S(*p[0])[0] + 30, S(*p[0])[1] + 30], fill=255)), hx(c))
        t.pinta(t.texto(n, p[0][0], p[0][1], 16), hx('#f8f6ee'))
    for s, u, v in (('el Cràter', .42, .47), ('Torre Blava', .25, .815), ('Pinar', .66, .655), ('Mercat', .15, .195), ('Platja Gran', .78, .395), ('les Moreres', .17, .64), ('Camí Vell', .62, .855)):
        t.pinta(t.texto(s, u, v, 11, FU), hx('#3a3a38'))
    t.pinta(t.masc(lambda d, S: d.ellipse([S(.36, .5)[0] - 24, S(.36, .5)[1] - 24, S(.36, .5)[0] + 24, S(.36, .5)[1] + 24], outline=255, width=7)), hx('#8e1f2b'))
    t.pinta(t.masc(lambda d, S: d.rectangle([*S(0, .115), *S(1, 0)], fill=255)), hx('#d9d5c6'))
    for i in range(4):
        for j in range(9):
            t.pinta(t.texto(f'{7 + j}:{(i * 17 + j * 11) % 60:02d}', .07 + j * .105, .095 - i * .025, 8, FE), hx('#4a4a46'))
    t.pinta(t.texto('SOLNA', .56, .28, 62, FM, giro=24) * .0, (0, 0, 0))
    t.C *= (.80 + .12 * t.ruido(260))[..., None]
    t.pinta(paso(.55, 1.0, t.ruido(220, octavas=3)) * .35, hx('#b9b08f'))                        # humedad que ha entrado
    t.pinta(t.rayas(26, (20, 120), 30) * .4, (.5, .5, .48), .6)
    t.gotas(420, (1.2, 5.0))
    return t


def tierra():
    """tierra mojada con raicillas: el cepellón del pino."""
    t = Lam('tierra', hx('#5a4028'), .82, 0, 22)
    g, f = t.ruido(70, octavas=6, p=.75), t.ruido(9, octavas=3, p=.8)
    t.C *= (.40 + .85 * g + .35 * f)[..., None]
    t.H += (g - .5) * 16 + (f - .5) * 5

    def raices(d, S):
        r = np.random.default_rng(9)
        for _ in range(150):
            p = np.array([r.uniform(0, t.w * 2), r.uniform(0, t.h * 2)])
            a, q = r.uniform(0, 6.28), [tuple(p)]
            for _k in range(r.integers(6, 22)):
                a += r.normal(0, .5)
                p = p + 13 * np.array([np.cos(a), np.sin(a)])
                q.append(tuple(p))
            d.line(q, fill=int(r.uniform(130, 255)), width=int(r.choice([2, 2, 3, 4, 6])))
    m = t.masc(raices)
    t.pinta(m, np.array((.20, .125, .07)) * (.6 + .8 * f[..., None]), .75, h=3.5)
    for _ in range(46):                                                             # cantos sueltos
        x, y, a = t.r.uniform(0, t.w), t.r.uniform(0, t.h), t.r.uniform(4, 13)
        d = np.hypot(np.arange(t.w)[None] - x, (np.arange(t.h)[:, None] - y) * t.r.uniform(1, 1.5)) / a
        t.pinta(paso(1.05, .85, d), hx('#a3937c') * t.r.uniform(.5, 1), .7, h=a * .5)
    t.O *= .45 + .55 * paso(.25, .6, g)
    t.G -= .35 * paso(.45, .75, t.ruido(120))
    return t


def caucho():
    """caucho continuo azul mar: gránulo de 3 mm."""
    t = Lam('caucho', hx('#1f5f92'), .78, 0, 23)
    f, g = t.ruido(5, octavas=2), t.ruido(3.4, octavas=1)
    t.C *= (.62 + .76 * f)[..., None]
    t.pinta(paso(.68, .74, g) * .7, hx('#123a5e'))
    t.pinta(paso(.70, .76, t.ruido(4.2, octavas=1)) * .8, hx('#5b93bd'))
    t.H += (f - .5) * 3.4
    t.tono(120, .12)
    t.G -= .3 * paso(.4, .7, t.ruido(110))
    return t


def asiento():
    """tela de asiento de autobús: rombos azules y granates, con el ribete gastado."""
    t = Lam('asiento', hx('#1c2c44'), .86, 0, 24)
    X, Y = t.U * 10, t.V * 10
    a, b = (X + Y) % 2, (X - Y) % 2
    t.pinta((a < .16) | (b < .16), hx('#7c2733'))
    t.pinta((np.abs(a - 1.08) < .22) & (np.abs(b - 1.08) < .22), hx('#c0a54a'))
    t.H += np.sin(t.U * t.w * 1.57) * np.sin(t.V * t.h * 1.57) * .6
    t.tono(80, .2)
    t.pinta(paso(.6, .8, t.ruido(70)) * .4, (.02, .02, .022))
    return t


def suelo_bus():
    t = Lam('suelo', hx('#33383c'), .55, 0, 25)
    t.pinta(paso(.64, .70, t.ruido(3.5, octavas=1)) * .8, (.17, .18, .19))
    t.tono(90, .25)
    t.H += (np.sin(t.U * t.w * .52) > .2) * 1.0
    t.pinta(paso(.5, .8, t.ruido(80, octavas=5)) * .7, (.085, .068, .05), .4)
    return t


def panel():
    t = Lam('panel', hx('#aeb2b0'), .55, 0, 26)
    t.tono(90, .10).grano(3, .35)
    t.pinta(t.rayas(26, (10, 60), 20) * .4, (.12, .12, .12))
    t.pinta(paso(.4, 0, t.V) * t.ruido(50) * .6, (.10, .085, .07), .7)
    return t


def perforada():
    """chapa perforada pintada: agujeros al tresbolillo de 8 mm cada 14."""
    t = Lam('perforada', hx('#3a3d40'), .42, .2, 27)
    X, Y = t.U * t.w, t.V * t.h
    p = 8.0
    j = np.floor(Y / (p * .866))
    x = (X + (j % 2) * p / 2) % p - p / 2
    y = Y % (p * .866) - p * .433
    m = paso(2.9, 2.1, np.hypot(x, y)) * paso(.05, .07, t.V) * paso(.95, .93, t.V)
    t.tono(100, .15)
    t.pinta(t.rayas(20, (10, 60), 40) * .5, (.2, .2, .2))
    t.pinta(m, (.006, .006, .007), .95, 0, h=-2.6)
    t.O *= 1 - m * .8
    t.oxido(np.full((t.h, t.w), .08, np.float32), 50, 2, 30)
    t.gotas(300, (1.0, 3.0))
    return t


def cartel():
    """papeles sueltos: «averiado» a rotulador, orden del mercado y pegatina de altura."""
    t = Lam('cartel', hx('#d8d3c2'), .72, 0, 28)
    t.pinta(t.masc(lambda d, S: d.rectangle([*S(.0, 1), *S(.62, .50)], fill=255)), hx('#e4e0d2'))
    t.pinta(t.texto('AVARIAT', .31, .84, 30, FE, 170), hx('#20242c'))
    t.pinta(t.texto('no pugeu, gràcies', .31, .64, 15, FM), hx('#20242c'))
    t.pinta(t.masc(lambda d, S: d.rectangle([*S(.66, 1), *S(1, .5)], fill=255)), hx('#e0b52c'))
    t.pinta(t.texto('3,1 m', .83, .76, 24, FE), hx('#17181a'))
    t.pinta(t.masc(lambda d, S: d.rectangle([*S(0, .47), *S(1, 0)], fill=255)), hx('#c8b78e'))
    t.pinta(t.texto('FRUITA', .26, .30, 34, FE), hx('#8f2a22'))
    t.pinta(t.texto('avui no hi ha mercat', .5, .10, 15, FU), hx('#3a342b'))
    t.pinta(t.texto('1,80', .76, .30, 38, FE), hx('#27402c'))
    t.C *= (.72 + .4 * t.ruido(60))[..., None]
    t.H += (t.ruido(40) - .5) * 3
    return t


def destino():
    """rótulo de puntos ámbar, apagado a medias."""
    t = Lam('destino', (.004, .004, .005), .25, 0, 29)
    m = t.texto('FORA DE SERVEI', .5, .5, 30, FU, 290)
    X, Y = (t.U * t.w) % 4 - 2, (t.V * t.h) % 4 - 2
    p = paso(2.0, 1.2, np.hypot(X, Y))
    t.pinta(p * .5, (.03, .024, .012))
    t.pinta(p * m, (.95, .42, .05), .4)
    return t


def tela():
    """ropa mojada: cuadros, rayas y liso."""
    t = Lam('tela', hx('#7e8fa3'), .72, 0, 30)
    u = t.U
    t.pinta((u < .34) * ((t.V * 12) % 1 < .35), hx('#c9ced2'))
    t.pinta((u > .34) & (u < .67), hx('#a4322f'))
    t.pinta(((u > .34) & (u < .67)) * (((u * 40) % 1 < .3) | ((t.V * 14) % 1 < .3)) * .7, hx('#2a2f45'))
    t.pinta(u > .67, hx('#cfc4a4'))
    n = t.ruido(60, (1, .5), 5, .7)
    t.H += (n - .5) * 11
    t.C *= (.40 + .6 * n)[..., None]
    t.G -= .25 * n
    return t


def muestras():
    t = Lam('muestras', (0, 0, 0), .6, 0, 31)
    v = dict(negro=((.008, .008, .009), .6, 0), goma=((.016, .016, .017), .70, 0), plast_osc=((.030, .031, .033), .55, 0), plast_gris=((.14, .145, .15), .55, 0), plast_claro=((.46, .47, .46), .5, 0),
             acero=((.42, .42, .41), .36, .9), aluminio=((.58, .59, .59), .34, .9), cromo=((.72, .72, .72), .12, 1), blanco=((.72, .72, .69), .4, 0), rojo=((.45, .022, .02), .28, 0), rojo_osc=((.16, .010, .010), .22, 0),
             ambar=((.62, .20, .012), .25, 0), ambar_luz=((.85, .33, .02), .2, 0), verde=((.035, .17, .075), .5, 0), azul=((.03, .09, .24), .5, 0), amarillo=((.66, .42, .03), .42, 0),
             hoja_parda=((.13, .066, .030), .34, 0), hoja_ocre=((.33, .19, .055), .36, 0), hoja_verde=((.085, .115, .030), .36, 0), pinocha=((.26, .15, .065), .5, 0), oxido=((.17, .065, .026), .8, .3), papel=((.66, .64, .57), .7, 0),
             carton=((.30, .195, .105), .8, 0), cuerda=((.36, .30, .20), .85, 0), agua=((.030, .034, .032), .04, 0), piel_gris=((.25, .25, .24), .7, 0), naranja=((.64, .15, .018), .45, 0), celeste=((.22, .46, .58), .5, 0),
             crema=((.62, .55, .40), .6, 0), granate=((.19, .028, .034), .45, 0), masa=((.10, .085, .062), .85, 0), vacio=((.002, .002, .002), 1, 0))
    for i, n in enumerate(A.MUESTRAS):
        c, g, m = v[n]
        s = (slice((i // 8) * 64, (i // 8) * 64 + 64), slice((i % 8) * 64, (i % 8) * 64 + 64))
        t.C[s], t.G[s], t.M[s] = c, g, m
    return t


def banda(n, a, b, semilla):
    """reflectante en diagonal."""
    t = Lam(n, hx(a), .32, 0, semilla)
    t.pinta(((t.U * 2 + t.V) * 2) % 1 < .5, hx(b))
    X, Y = (t.U * t.w) % 6 - 3, (t.V * t.h) % 6 - 3
    t.H += paso(3, 1, np.hypot(X, Y)) * .5
    t.pinta(t.ruido(50, octavas=5) * .5, (.09, .075, .055), .6)
    t.pinta(t.rayas(14, (8, 60), 30) * .5, (.2, .2, .2))
    t.gotas(160, (1, 3))
    return t


# ------------------------------------------------------------------------------------------------ láminas teñidas
def chapa():
    """pintura de autobús y de grúa: 4 m de largo por 2 de alto. Barro abajo, limpia en medio, chorretones arriba y gotas por todas partes."""
    t = Lam('chapa', (.93, .93, .93), .17, 0, 41, 1.0)
    t.tono(420, .05)
    t.H += (t.ruido(260) - .5) * 3.5                                                # la chapa nunca es plana del todo
    t.pinta(t.rayas(90, (20, 220), 7) * .35, (.62, .62, .62), .42, t=.5)
    m = paso(.955, .975, t.ruido(30, octavas=5, p=.75))
    t.pinta(m * .9, (.28, .28, .27), .62, .1, h=-.8, t=0)
    t.oxido(np.full((t.h, t.w), .045, np.float32), 70, 2, 90)
    t.regueros(90, (.10, .55), .38, (.085, .075, .060), 5)
    t.regueros(60, (.05, .3), .4, (.085, .075, .060), 3, desde=[.34, .52])
    t.barro(.24, .85)
    t.pinta(paso(.55, .9, t.ruido(160, octavas=6, p=.7)) * .22, (.30, .27, .22), .42, t=.2)
    t.gotas(15000, (1.1, 5.0), corre=.035, osc=.13, brillo=.05)
    t.G = np.maximum(t.G, .05)
    return t


def contenedor():
    """chapa de contenedor pintada a pistola muchas veces: 4 m por 2,6 m (el alto entero)."""
    t = Lam('contenedor', (.80, .80, .80), .40, 0, 42, 1.0)
    t.tono(300, .12).grano(3, .28)
    t.pinta(paso(.35, .8, t.ruido(200, (1, .6), 5, .7)) * .30, (.55, .55, .55), .58, t=.75)      # pintura que se ha ido a tiza
    t.pinta(t.rayas(150, (20, 330), 6, (1, 3)) * .8, (.34, .33, .32), .62, t=.25)
    t.pinta(t.rayas(60, (20, 200), 10, (1, 2), vert=True) * .7, (.30, .29, .28), .62, t=.25)
    k = .10 + .42 * paso(.20, .0, t.V) + .30 * paso(.91, 1.0, t.V) + .42 * paso(.55, .85, t.ruido(420, octavas=2))
    t.oxido(k.astype(np.float32), 90, 3, 150)
    t.regueros(90, (.15, .8), .42, (.10, .078, .055), 6)
    t.barro(.15, .9)
    t.gotas(6500, (1.1, 4.4), corre=.04, osc=.15, brillo=.07)
    return t


def plastico():
    """polietileno de barrera: piel de naranja, roces claros, barro al pie y gotas."""
    t = Lam('plastico', (.84, .84, .84), .46, 0, 43, 1.0)
    t.tono(320, .05)
    n = t.ruido(7, octavas=2)
    t.H += (n - .5) * .45
    t.pinta(t.rayas(170, (15, 170), 14, (1, 3)) * .8, (.95, .95, .94), .62, t=.45)
    t.pinta(paso(.6, 1.0, t.ruido(200, octavas=3, p=.5)) * .22, (.30, .28, .24), .6, t=.4)
    t.pinta(t.rayas(26, (30, 150), 20, (3, 9)) * .7, (.035, .035, .036), .5, t=.05)               # goma de neumático
    t.regueros(46, (.2, .9), .40, (.10, .085, .065), 5)
    t.barro(.34, .85)
    t.gotas(3400, (1.2, 4.8), corre=.04, osc=.12, brillo=.06)
    return t


def _pliegue(t, x0, y0, k, radio, n=7.0, dy=1):
    """tirantez de una lona junto a su amarre: abanico de arrugas que salen del ollado y mueren a un palmo. Solo relieve y un punto de sombra."""
    dx = (np.arange(t.w) - x0 + t.w / 2) % t.w - t.w / 2
    d_ = (np.arange(t.h) - y0) * dy
    X, Y = np.meshgrid(dx, d_)
    r, a = np.hypot(X, Y), np.arctan2(X, Y)
    f0 = t.r.uniform(0, 6.28)
    m = np.exp(-(r / radio) ** 1.3) * paso(7, 17, r) * (Y > -6)
    on = np.sin(a * n + f0) * .7 + np.sin(a * n * 1.7 + f0 * 2.3) * .3
    t.H += on * m * k * np.minimum(1, r / 40)
    t.C *= (1 + .10 * on * m)[..., None]


def _ollado(t, x, y):
    """ollado de latón en su refuerzo, con el agujero oscuro y su lágrima de óxido."""
    dx = (np.arange(t.w) - x + t.w / 2) % t.w - t.w / 2
    r = np.hypot(dx[None], (np.arange(t.h) - y)[:, None])
    t.pinta(paso(17, 15, r), None, h=.9)
    t.pinta(paso(10.5, 9, r), (.34, .30, .21), .52, .7, h=1.5, t=0)
    t.pinta(paso(5.6, 4.6, r), (.012, .012, .012), .9, 0, h=-3, t=0)


def _agua(t, k=1.0):
    """lo que deja el agua sucia al secarse: manchas con el borde cargado por dentro, churretes de arriba abajo."""
    for px, v, c in ((520, .60, (.165, .140, .100)), (300, .66, (.150, .125, .088)), (680, .58, (.20, .18, .145))):
        n = t.ruido(px, octavas=4, p=.42) + (t.ruido(24, octavas=3) - .5) * .035
        d = np.clip((n - v) / .11, 0, 1)
        t.pinta((n > v) * (.05 + .20 * np.exp(-d * 7) * (.4 + .9 * t.ruido(130))) * paso(v, v + .022, n) * k, c, .82, t=.35)
    t.regueros(40, (.15, .85), .26 * k, (.115, .098, .075), 5)
    t.regueros(20, (.25, .95), .20 * k, (.36, .34, .30), 9)


def _salpica(t, hasta, n, k=.8, c=(.115, .088, .060)):
    """barro que ha saltado del suelo: velo desigual al pie y gotas sueltas, más gordas y más juntas cuanto más abajo."""
    v = np.clip(t.V / hasta, 0, 2)
    m = paso(.1, 1.3, (1 - v) * 1.1 + (t.ruido(110, octavas=5, p=.6) - .5) * 1.0)
    t.pinta(m * (.30 + .45 * t.ruido(40, (1, 2.5), 4)) * k, c, .84, 0, t=.1)
    g = np.zeros((t.h, t.w), np.float32)
    for _ in range(n):
        y, x = min(.999, t.r.exponential(hasta * .42)), t.r.uniform(0, t.w)
        R = (.8 + 4.6 * t.r.random() ** 4) * (1.15 - .5 * min(1, y / hasta / 2))
        q = int(R * 2 + 3)
        iy, ix = np.mgrid[-q:q + 1, -q:q + 1].astype(np.float32)
        an = np.arctan2(iy, ix)
        d = np.hypot(ix, iy / t.r.uniform(1.0, 1.7)) / (R * (1 + .10 * np.sin(an * 2 + x) + .09 * np.sin(an * 5 + y * 99)))
        yy, xx = np.clip(int((1 - y) * t.h) + iy.astype(int), 0, t.h - 1), (int(x) + ix.astype(int)) % t.w
        g[yy, xx] = np.maximum(g[yy, xx], paso(1.15, .75, d) * t.r.uniform(.35, .95))
    t.pinta(g * k, c, .86, 0, h=.35, t=.05)


def lona():
    """paño de lona de PVC viejo, 4 × 2 m de una pieza: soldaduras cada 1,33 m, dobladillo con ollado cada medio metro, las dobleces de haber estado plegada, agua sucia y barro.
    Mate de arriba abajo (rugosidad ≥ 0,55: por debajo de 0,45 el juego le pone laca y parece plástico mojado). Arrugas, solo junto a los ollados."""
    t = Lam('lona', (.80, .80, .80), .74, 0, 44, 1.0)
    X, Y = np.meshgrid(np.arange(t.w, dtype=np.float32), np.arange(t.h, dtype=np.float32))
    t.H += (t.ruido(3.2, (5, .6), 2) - .5) * .30 + (t.ruido(3.2, (.6, 5), 2) - .5) * .30                 # trama
    t.H += (t.ruido(330, octavas=3, p=.5) - .5) * 5.0                                                  # no está plana del todo
    so = t.ruido(420, octavas=4, p=.55)
    t.C *= (.90 + .20 * so)[..., None]
    t.pinta(paso(.45, .95, so) * .34, (.93, .92, .89), .80, t=.72)                                      # comida por el sol a rodales
    for i in range(8):                                                                                 # dobleces
        d = np.abs(X - (i * 256 + 128 + t.r.uniform(-14, 14)))
        t.pinta(np.exp(-(d / 2.2) ** 2) * (.05 + .40 * t.ruido(60, (.3, 3))), (.94, .93, .90), .80, h=t.r.choice((-1, 1)) * 1.0, t=.6)
    for i in range(1, 4):
        d = np.abs(Y - (i * 256 + t.r.uniform(-14, 14)))
        t.pinta(np.exp(-(d / 2.2) ** 2) * (.05 + .40 * t.ruido(60, (3, .3))), (.94, .93, .90), .80, h=t.r.choice((-1, 1)) * 1.0, t=.6)
    _agua(t)
    for x in (4, 683, 1365):                                                                           # solape soldado de dos anchos de tela
        d = (X - x) % t.w
        t.pinta((d < 21) * 1.0, t.C * .965, None, h=1.1)
        t.pinta(np.exp(-((d - 22) / 1.6) ** 2) * .55, (.16, .14, .11), .85, t=.3)
        t.pinta(np.exp(-((d - 5) / 1.1) ** 2) * .35 + np.exp(-((d - 16) / 1.1) ** 2) * .35, t.C * .80, None, h=-.7)
    for s in (0, 1):                                                                                   # dobladillos, con su pespunte
        d = Y if s == 0 else t.h - 1 - Y
        t.pinta((d < 42) * 1.0, t.C * .97, None, h=1.3)
        t.pinta(np.exp(-((d - 43) / 1.5) ** 2) * .5, (.15, .13, .10), .85, t=.3)
        for y in (36, 8):
            t.pinta(np.exp(-((d - y) / .9) ** 2) * ((X % 9) < 6), t.C * .62, None, h=-.8)
        for i in range(8):
            x = i * 256 + 128
            _pliegue(t, x, 21 if s == 0 else t.h - 22, 4.2 if s == 0 else 2.4, 92 if s == 0 else 60, t.r.uniform(6, 9), 1 if s == 0 else -1)
    oj = [(i * 256 + 128 + .5) / t.w for i in range(8)]
    for i, u in enumerate(oj):
        x = u * t.w
        d = (X - x + t.w / 2) % t.w - t.w / 2
        y = (Y - 24) / (60 + 110 * t.r.random())
        t.pinta(np.exp(-(d / (3.2 + 2.2 * y.clip(0, 1))) ** 2) * (y > 0) * np.clip(1 - y, 0, 1) * .50, (.19, .092, .042), .84, t=.25)
        _ollado(t, x, 21)
        _ollado(t, x, t.h - 22)
    moho = paso(.66, .80, t.ruido(11, octavas=3, p=.7)) * paso(.52, .80, t.ruido(150)) * paso(.75, .1, t.V)
    t.pinta(moho * .5, (.050, .056, .036), .86, t=.3)
    t.C *= (1 - .20 * paso(.30, .05, t.V + (t.ruido(120) - .5) * .22))[..., None]                         # el bajo sigue húmedo
    _salpica(t, .15, 2600, .80)
    t.G = np.clip(t.G + (t.ruido(40) - .5) * .08, .56, .95)
    t.gotas(420, (1.0, 2.2), corre=.0, osc=.10, brillo=.50, llena=.5)
    return t


def toldo():
    """techo y faldón de mercadillo: 4 m de largo por 1 m de caída (arriba, la cumbrera). Rayas de tres tonos: la del color del puesto, la crema y un filete más oscuro; desteñida de
    arriba abajo, con la balsa de agua sucia y la hojarasca junto al alero."""
    t = Lam('toldo', (.72, .70, .63), .76, 0, 46, 0.0)
    X = np.arange(t.w, dtype=np.float32)[None] * np.ones((t.h, 1), np.float32)
    t.H += (t.ruido(3.2, (5, .6), 2) - .5) * .32 + (t.ruido(3.2, (.6, 5), 2) - .5) * .32 + (t.ruido(300, octavas=3, p=.5) - .5) * 4.0
    so = t.ruido(260, (.7, 1.4), 4, .6)
    t.C *= (.86 + .26 * so)[..., None]
    f = (X / t.w * 8) % 1
    come = np.clip(.22 + .55 * paso(.25, 1.0, t.V) + (t.ruido(200, (.5, 2), 4) - .5) * .7, 0, .80)            # cuánto color ha perdido
    an = paso(.0, .012, f) * paso(.50, .488, f)
    t.pinta(an, np.stack([.92 - .22 * come, .92 - .22 * come, .92 - .24 * come], -1), .76, t=1 - .46 * come)
    fi = paso(.545, .552, f) * paso(.578, .571, f) + paso(.922, .929, f) * paso(.955, .948, f)
    t.pinta(fi, np.stack([.50 + .22 * come] * 3, -1), .76, t=1 - .35 * come)
    for x in (9, 1033):                                                                                # costura de paño a paño
        d = (X - x) % t.w
        t.pinta((d < 15) * 1.0, t.C * .95, None, h=1.0)
        t.pinta(np.exp(-((d - 7) / .9) ** 2) * ((np.arange(t.h)[:, None] % 9) < 6), t.C * .55, None, h=-.8)
    for y in (6, 16):
        t.pinta(np.exp(-((t.h - 1 - np.arange(t.h)[:, None] - y) / .9) ** 2) * ((X % 9) < 6), t.C * .6, None, h=-.8)
    _agua(t, .8)
    n = t.ruido(140, octavas=5, p=.65)
    ba = np.clip(1 - np.abs(t.V - .24) / .22, 0, 1)
    t.pinta(ba * paso(.30, .80, n) * .50, (.145, .120, .083), .84, t=.3)                                    # balsa seca, con el poso en el borde
    t.pinta(paso(.44, .52, n) * paso(.64, .52, n) * ba * .26, (.090, .072, .048), .84, t=.25)
    _salpica(t, .20, 500, .55, (.060, .052, .032))
    t.G = np.clip(t.G, .58, .95)
    t.gotas(300, (1.0, 2.2), corre=0, osc=.10, brillo=.50, llena=.5, techo=True)
    return t


def rotulos():
    """cuatro carteles de medio metro largo (512 × 256): dos del mercado, el de la obra y el de la brigada de jardines. Sin teñir."""
    t = Lam('rotulos', hx('#d9d4c4'), .72, 0, 47, 0.0)
    R_ = lambda a, b, c, d: t.masc(lambda D, S: D.rectangle([*S(a, d), *S(c, b)], fill=255))                                                        # noqa: E731
    FB = '/usr/share/fonts/opentype/urw-base35/URWBookman-DemiItalic.otf'
    FH = '/usr/share/fonts/truetype/freefont/FreeSansBoldOblique.ttf'
    # ropa: cartón fluorescente a rotulador, con el subrayado a pulso
    t.pinta(R_(0, .5, .5, 1), hx('#e8792c'))
    for d in ((0, 0), (.0016, .001)):
        t.pinta(t.texto('ROBA', .15 + d[0], .815 + d[1], 92, FH, 210, 3), hx('#15161b'))
        t.pinta(t.texto('tot a', .36 + d[0], .895 + d[1], 40, FB, 100, 4), hx('#15161b'))
        t.pinta(t.texto('5 €', .385 + d[0], .735 + d[1], 84, FH, 150, 4), hx('#15161b'))
    t.pinta(t.masc(lambda D, S: D.line([S(.05, .635), S(.13, .648), S(.25, .640)], fill=255, width=14)), hx('#15161b'))
    t.pinta(t.texto('3 x 12 €', .15, .565, 30, FH, 150, 2), hx('#8c1d17'))
    # mel: tabla pintada de verde con letra de pincel
    t.pinta(R_(.5, .5, 1, 1), hx('#2f4a35'))
    t.pinta(R_(.512, .522, .988, .978) - R_(.518, .534, .982, .966), hx('#d8cfa9'))
    t.pinta(t.texto('MEL I OLIVES', .75, .835, 52, FB, 410), hx('#e2d9b4'))
    t.pinta(t.texto('del poble', .66, .665, 42, FB, 170), hx('#d9a63a'))
    t.pinta(t.texto('pot 9 €', .87, .655, 36, FB, 140), hx('#e2d9b4'))
    # obra: chapa blanca con ribete rojo
    t.pinta(R_(0, 0, .5, .5), hx('#dcdad2'))
    t.pinta(R_(0, 0, .5, .5) - R_(.010, .022, .490, .478), hx('#b2251d'))
    t.pinta(t.texto('OBRES', .25, .355, 74, FU, 340), hx('#b2251d'))
    t.pinta(t.texto('PERDONEU LES MOLÈSTIES', .25, .215, 26, FE, 400), hx('#1d2024'))
    t.pinta(t.texto('prohibit el pas a la zona d’acopi', .25, .105, 20, FE, 360), hx('#1d2024'))
    # brigada: chapa verde y blanca
    t.pinta(R_(.5, 0, 1, .5), hx('#dfe0d8'))
    t.pinta(R_(.5, .30, 1, .5), hx('#2b6a3c'))
    t.pinta(t.texto('RECOLLIDA DE PODA', .75, .40, 38, FE, 430), hx('#e6e7df'))
    t.pinta(t.texto('no hi llenceu escombraries', .75, .215, 24, FE, 400), hx('#23282a'))
    t.pinta(t.texto('brigada de jardins', .75, .10, 22, FM, 290), hx('#2b6a3c'))
    n = t.ruido(150, octavas=5, p=.65)
    t.C *= (.74 + .42 * n)[..., None]
    t.regueros(22, (.2, .7), .34, (.10, .085, .065), 4)
    t.pinta(t.rayas(46, (10, 90), 40, (1, 2)) * .30, (.50, .48, .43), .8)                                     # roces
    _salpica(t, .9, 260, .45)
    for u in (.012, .488, .512, .988):                                                                # bridas y grapas
        for v in (.03, .47, .53, .97):
            r = np.hypot((t.U - u) * t.w, (t.V - v) * t.h)
            t.pinta(paso(4.5, 3, r), (.02, .02, .02), .7, h=.8)
    t.H += (t.ruido(120) - .5) * 3
    t.G = np.clip(t.G + .05, .56, .9)
    return t


def ladrillo():
    """palé de ladrillo hueco visto por la testa: 2 × 1 m, piezas de 24 × 11,5 cm con ocho huecos, y su fleje. Sin teñir."""
    t = Lam('ladrillo', (.34, .135, .066), .86, 0, 48, 0.0)
    nx, ny = 8, 8
    i, j = np.floor(t.U * nx).astype(int), np.floor(t.V * ny).astype(int)
    fu, fv = t.U * nx - i, t.V * ny - j
    k = t.r.random((ny, nx))[np.clip(j, 0, ny - 1), np.clip(i, 0, nx - 1)]
    t.C *= ((.74 + .55 * k)[..., None] * np.stack([1 + 0 * k, 1 + .25 * (k - .4), 1 + .4 * (k - .4)], -1))
    fino = t.ruido(16, octavas=4, p=.75)
    t.C *= (.80 + .42 * fino)[..., None]
    t.H += (fino - .5) * 1.6 + (k - .5) * 3
    t.pinta(paso(.5, .9, t.ruido(150, octavas=5)) * .30, (.47, .42, .36), .9)                              # eflorescencia
    px, py = fu * t.w / nx, fv * t.h / ny                                                           # píxeles dentro de la pieza (128 × 64)
    for a in range(4):
        for b in range(2):
            x0, y0 = 8 + a * 28.5, 8 + b * 25.5
            d = np.maximum(np.abs(px - x0 - 12.7) - 12.7, np.abs(py - y0 - 11.3) - 11.3)
            m = paso(1.2, -1.2, d)
            t.pinta(m, (.030, .012, .007), .95, h=-6)
            t.O *= 1 - m * .8
    jt = paso(2.6, .8, np.minimum(np.minimum(px, 128 - px), np.minimum(py, 64 - py)))
    t.pinta(jt, (.018, .010, .007), .95, h=-4)
    rot = (k > .93) * paso(.45, .6, t.ruido(30))
    t.pinta(rot * .9, (.055, .024, .014), .95, h=-5)
    for u in (.25, .74):                                                                              # fleje de plástico
        d = np.abs(t.U - u) * t.w
        t.pinta(paso(7, 6, d), (.60, .58, .50), .6, h=2.2)
    t.C *= (1 - .28 * paso(.45, .05, t.V + (t.ruido(70) - .5) * .4))[..., None]
    t.G = np.maximum(t.G, .6)
    return t


def lunas(sal):
    """cristal mojado, 2 × 1 m cada mitad: color con alfa = lo que tapa. Arriba ahumado, abajo claro."""
    out = []
    for n, s in (('ahumado', 51), ('claro', 52)):
        t = Lam(n, (0, 0, 0), .05, 0, s)
        osc = n == 'ahumado'
        C = np.broadcast_to(np.array((.012, .016, .018) if osc else (.05, .065, .06)), (t.h, t.w, 3)).astype(np.float32).copy()
        al = np.full((t.h, t.w), .40 if osc else .07, np.float32)
        pol = np.clip(paso(.45, .85, t.ruido(200, octavas=5)) * .20 + paso(.16, .0, t.V) * .45 * t.ruido(60) + paso(.93, 1, t.V) * .2, 0, 1)          # barrillo en el canto de abajo
        C = C * (1 - pol[..., None]) + np.array((.30, .27, .22)) * pol[..., None]
        al = np.maximum(al, pol * .75)
        M = t.gotas(3400, (1.3, 6.0), corre=.06)
        dy = np.roll(t.H, -1, 0) - np.roll(t.H, 1, 0)
        luz, som = np.clip(-dy * .55, 0, 1) * M, np.clip(dy * .55, 0, 1) * M          # cada gota es una lente: claro abajo y oscuro arriba
        C = C * (1 - luz[..., None] * .9) + np.array((.62, .68, .72)) * luz[..., None] * .9
        C = C * (1 - som[..., None] * .8)
        al = np.clip(np.maximum(al, np.maximum(luz * .62, som * .55)) + M * .05, 0, 1)
        out.append(np.concatenate([C, al[..., None]], -1))
    guarda(sal, 'mp_barrio_lunas', np.concatenate(out, 0), 84, alfa=True)


def srgb(c):
    c = np.clip(c, 0, 1)
    return np.where(c <= .0031308, c * 12.92, 1.055 * np.maximum(c, 1e-9) ** (1 / 2.4) - .055)


def guarda(sal, nombre, a, q, alfa=False, mitad=False, aq=45):
    if alfa:
        a = np.concatenate([srgb(a[..., :3]), a[..., 3:]], -1)
    im = Image.fromarray((np.clip(a, 0, 1) * 255 + .5).astype(np.uint8), 'RGBA' if a.shape[2] == 4 else 'RGB')
    if mitad:
        im = im.resize((im.width // 2, im.height // 2), Image.BOX)
    f = os.path.join(sal, nombre + '.webp')
    im.save(f + '.tmp~', 'WEBP', quality=q, method=5, exact=True, alpha_quality=aq)
    os.replace(f + '.tmp~', f)
    im.save(os.path.join(sal, nombre + '.png'), compress_level=1)
    print(f'{nombre}.webp {im.size[0]}×{im.size[1]}, {os.path.getsize(f) // 1024} KB', flush=True)


HACE = dict(galva=galva, azulgris=azulgris, rojo=rojo, madera=madera, tablero=tablero, damero=damero, gavion=gavion, oscuro=oscuro, losa=losa, vinilo=vinilo, mapa=mapa, tierra=tierra, caucho=caucho,
            asiento=asiento, suelo=suelo_bus, panel=panel, perforada=perforada, cartel=cartel, destino=destino, tela=tela, muestras=muestras, rojiblanco=lambda: banda('rojiblanco', '#d9d8d2', '#b3211f', 32),
            avispa=lambda: banda('avispa', '#dfa812', '#15161a', 33), chapa=chapa, contenedor=contenedor, plastico=plastico, lona=lona, toldo=toldo, rotulos=rotulos, ladrillo=ladrillo)


def lamina(sal, hoja):
    if hoja == 'glass':
        return lunas(sal)
    w, h = A.TAM[hoja]
    C, N, O = np.zeros((h, w, 4), np.float32), np.zeros((h, w, 3), np.float32), np.zeros((h, w, 3), np.float32)
    N[..., 2] = 1
    for n, (x, y, a, b) in A.R[hoja].items():
        t = HACE[n]()
        nn, oc = t.remata(.55 if hoja != 'chapa' else .5)
        s = (slice(y, y + b), slice(x, x + a))
        C[s] = np.concatenate([t.C * (.55 + .45 * oc)[..., None], t.T[..., None]], -1)
        N[s] = nn
        O[s] = np.stack([oc, np.clip(t.G, .04, 1), np.clip(t.M, 0, 1)], -1)
        print('  ', n, 'color medio', np.round(t.C.mean((0, 1)), 3), 'rugosidad', round(float(t.G.mean()), 2), flush=True)
    pre = 'mp_barrio' + ('' if hoja == 'comun' else '_' + hoja)
    if hoja == 'comun':
        guarda(sal, pre + '_color', srgb(C[..., :3]), 80)
    else:
        guarda(sal, pre + '_color', C, 76 if hoja == 'obra' else 74, alfa=True, aq=72 if hoja == 'obra' else 45)
    guarda(sal, pre + '_normal', N * .5 + .5, 76)
    guarda(sal, pre + '_orm', O, 82, mitad=True)


if __name__ == '__main__':
    os.makedirs(sys.argv[1], exist_ok=True)
    for q in (sys.argv[2].split(',') if len(sys.argv) > 2 else ('comun', 'chapa', 'obra', 'glass')):
        lamina(sys.argv[1], q)
