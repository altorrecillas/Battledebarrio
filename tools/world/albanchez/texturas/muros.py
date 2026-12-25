#!/usr/bin/env python3
"""Muros, zócalos, ladrillo, teja, madera, chapa y gunita de Albanchez: texturas propias, hechas por cálculo (numpy + Pillow).

    nice -n 10 python3 -P tools/world/albanchez/texturas/muros.py                 todas
    nice -n 10 python3 -P tools/world/albanchez/texturas/muros.py cal,teja        solo esas
      --ver carpeta     además, una vista rápida iluminada con el sol del mapa sobre un muro al sur
      --n 2048          resolución de trabajo (4096 por defecto; se guarda siempre a 2048)

Cada superficie es un relieve en METROS (nada de ruido sin escala) del que salen la normal, la oclusión y la altura; el color
sale de las mismas máscaras que el relieve (la suciedad está en las grietas porque la grieta existe). Todo es periódico.
Las medidas y los tonos se tomaron mirando las fotos del pueblo, que son solo referencia: aquí no entra ni un píxel suyo.

Salida: tools/world/_cache/tex4k/albm_<nombre>/albm_<nombre>_{diff,nor_gl,arm,disp}_4k.jpg, que recoge process_textures.py.
"""
import os
import sys

import numpy as np
from PIL import Image, ImageDraw

AQUI = os.path.dirname(os.path.abspath(__file__))
SALIDA = os.path.abspath(os.path.join(AQUI, '..', '..', '_cache', 'tex4k'))
F = np.float32
RES = 2048


# ------------------------------------------------------------------------------------------------ herramientas
class Lienzo:
    """Cuadrado periódico de `lado` metros a N × N. x crece a la derecha, y hacia abajo (como la imagen y como la V del glTF)."""

    def __init__(self, lado, n, semilla):
        self.lado, self.n, self.px = lado, n, lado / n
        self.az = np.random.default_rng(semilla)
        k = np.fft.fftfreq(n, 1 / n).astype(F)
        self.ky, self.kx = k[:, None], np.arange(n // 2 + 1, dtype=F)[None, :]
        c = (np.arange(n, dtype=F) + 0.5) * self.px
        self.x, self.y = c[None, :], c[:, None]

    # ---- ruido
    def ruido(self, lmin, lmax, beta=1.0, ang=0.0, est=1.0):
        """Ruido gaussiano de banda (longitudes de onda en metros), media 0 y desviación 1. est > 1 lo estira a lo largo de `ang`
        (radianes; 0 = horizontal, pi/2 = vertical). beta: cuánto pesa lo grande frente a lo pequeño."""
        ca, sa = np.cos(ang), np.sin(ang)
        a = self.kx * ca + self.ky * sa
        b = -self.kx * sa + self.ky * ca
        k = np.sqrt((a * est) ** 2 + b ** 2)
        k[0, 0] = 1
        f = np.log2(np.maximum(k, 1e-3) * (1 / self.lado))            # log2 de ciclos por metro
        lo, hi = np.log2(1 / lmax), np.log2(1 / lmin)
        g = np.exp(-np.square(np.maximum(lo - f, 0) / 0.35)) * np.exp(-np.square(np.maximum(f - hi, 0) / 0.35))
        g *= np.exp2(-beta * (f - lo))
        g[0, 0] = 0
        g[g < 1e-5] = 0
        s = (self.az.standard_normal(k.shape, dtype=F) + 1j * self.az.standard_normal(k.shape, dtype=F)).astype(np.complex64)
        r = np.fft.irfft2(s * g, s=(self.n, self.n)).astype(F)
        return (r - r.mean()) / r.std()

    def difumina(self, a, s):
        """Desenfoque gaussiano periódico, s en metros."""
        k2 = (self.kx ** 2 + self.ky ** 2) * (2 * np.pi / self.lado) ** 2
        return np.fft.irfft2(np.fft.rfft2(a) * np.exp(-0.5 * k2 * s * s), s=a.shape).astype(F)

    # ---- pendientes y contornos
    def grad(self, h):
        gx = (np.roll(h, -1, 1) - np.roll(h, 1, 1)) / (2 * self.px)
        gy = (np.roll(h, -1, 0) - np.roll(h, 1, 0)) / (2 * self.px)
        return gx, gy

    def pend(self, h, s):
        """Escala h (sin unidades) a metros para que su pendiente media cuadrática sea s: así se manda en cómo coge la luz."""
        gx, gy = self.grad(h)
        return h * F(s / np.sqrt(np.mean(gx * gx + gy * gy)))

    def corte(self, n, t, ancho):
        """0/1 donde n > t con un borde de `ancho` metros, igual de nítido en todas partes."""
        gx, gy = self.grad(n)
        g = np.sqrt(gx * gx + gy * gy) + 1e-3
        return paso((n - t) / (g * ancho) + 0.5)

    def cuantil(self, n, q):
        return float(np.quantile(n[::8, ::8], q))

    # ---- sembrados
    def siembra(self, densidad, radio, forma=1.0, mascara=None):
        """Granos sueltos: `densidad` por m², radio en metros (con variación), perfil de casquete. Devuelve altura relativa 0..1."""
        out = np.zeros((self.n, self.n), F)
        for fr, sr in ((0.55, 0.75), (0.3, 1.0), (0.15, 1.45)):
            m = int(densidad * fr * self.lado ** 2)
            imp = np.zeros((self.n, self.n), F)
            iy, ix = self.az.integers(0, self.n, m), self.az.integers(0, self.n, m)
            v = self.az.uniform(0.5, 1.0, m).astype(F) * sr
            if mascara is not None:
                v = v * (self.az.random(m) < mascara[iy, ix])
            np.maximum.at(imp, (iy, ix), v)
            r = radio * sr / self.px
            q = int(np.ceil(r)) + 1
            yy, xx = np.mgrid[-q:q + 1, -q:q + 1].astype(F)
            ker = np.maximum(1 - (xx * xx + yy * yy) / (r * r), 0) ** forma
            K = np.zeros((self.n, self.n), F)
            K[np.ix_((np.arange(-q, q + 1)) % self.n, (np.arange(-q, q + 1)) % self.n)] = ker
            out = np.maximum(out, np.fft.irfft2(np.fft.rfft2(imp) * np.fft.rfft2(K), s=out.shape).astype(F))
        return np.minimum(out, 1.45)

    def ventana(self, cx, cy, mx, my):
        """Índices periódicos de una ventana de ±mx, ±my metros y las distancias (metros) al centro."""
        n, px = self.n, self.px
        ax, ay = int(np.ceil(mx / px)), int(np.ceil(my / px))
        ix = np.arange(int(cx / px) - ax, int(cx / px) + ax + 1)
        iy = np.arange(int(cy / px) - ay, int(cy / px) + ay + 1)
        ix, iy = ix[:n], iy[:n]
        return np.ix_(iy % n, ix % n), ((ix + 0.5) * px - cx).astype(F)[None, :], ((iy + 0.5) * px - cy).astype(F)[:, None]

    def lineas(self, trazos, anchos):
        """Dibuja polilíneas periódicas (metros); devuelve 0..1 con antialias."""
        s = self.n
        im = Image.new('L', (s, s), 0)
        d = ImageDraw.Draw(im)
        for t, w in zip(trazos, anchos):
            q = [(a / self.px, b / self.px) for a, b in t]
            for ox in (-s, 0, s):
                for oy in (-s, 0, s):
                    p = [(a + ox, b + oy) for a, b in q]
                    if max(a for a, _ in p) < 0 or min(a for a, _ in p) > s or max(b for _, b in p) < 0 or min(b for _, b in p) > s:
                        continue
                    d.line(p, fill=255, width=max(1, int(round(w / self.px))), joint='curve')
        return np.asarray(im, F) / 255

    def grieta(self, x, y, ang, largo, vaiven=0.5, paso_m=0.012, ramas=0.05, prof=0):
        """Camino de una fisura: anda a golpes cortos, con rumbo medio `ang`, y a veces se bifurca."""
        az, pts, a = self.az, [(x, y)], ang
        out = []
        for _ in range(int(largo / paso_m)):
            a += az.normal(0, vaiven) * 0.55 + (ang - a) * 0.22
            if az.random() < 0.08:
                a += az.choice([-1, 1]) * az.uniform(0.5, 1.0)
            x += np.cos(a) * paso_m
            y += np.sin(a) * paso_m
            pts.append((x, y))
            if prof < 2 and az.random() < ramas:
                out += self.grieta(x, y, ang + az.choice([-1, 1]) * az.uniform(0.5, 1.1), largo * az.uniform(0.15, 0.4), vaiven, paso_m, ramas, prof + 1)
        return [pts] + out

    # ---- piezas (piedras, lajas): reparto por distancia a cada una
    def empaqueta(self, medidas, junta, giro, intentos=260, cel=0.006):
        """Coloca elipses (semiejes a ≥ b, metros) de mayor a menor sin que se pisen: mampuestos grandes primero y ripio en los
        huecos. Devuelve [n, 5] = x, y, a, b, ángulo."""
        m = int(round(self.lado / cel))
        c = self.lado / m
        ocup = np.zeros((m, m), bool)
        out = []
        for a, b in medidas:
            for _ in range(intentos):
                ix, iy = self.az.integers(0, m, 2)
                if ocup[iy, ix]:
                    continue
                t = self.az.normal(0, giro)
                q = int(np.ceil((a + junta) / c)) + 1
                k = np.arange(-q, q + 1)
                u, v = k[None, :] * c, k[:, None] * c
                uu, vv = u * np.cos(t) + v * np.sin(t), -u * np.sin(t) + v * np.cos(t)
                dentro = (uu / (a + junta / 2)) ** 2 + (vv / (b + junta / 2)) ** 2 < 1
                s = np.ix_((iy + k) % m, (ix + k) % m)
                if (ocup[s] & dentro).any():
                    continue
                ocup[s] |= dentro
                out.append(((ix + 0.5) * c, (iy + 0.5) * c, a, b, t))
                break
        return np.array(out, F)

    def reparte(self, P, exp=2.4, alcance=1.9, wx=0, wy=0):
        """F1 y F2 (metros fuera del borde de la pieza más cercana y de la segunda), índice de pieza y coordenadas locales."""
        n = self.n
        F1, F2 = np.full((n, n), 9, F), np.full((n, n), 9, F)
        ID = np.zeros((n, n), np.int32)
        wx = np.broadcast_to(np.asarray(wx, F), (n, n))
        wy = np.broadcast_to(np.asarray(wy, F), (n, n))
        for i, (cx, cy, a, b, t) in enumerate(P):
            m = a * alcance + 0.03
            s, dx, dy = self.ventana(cx, cy, m, m)
            dx, dy = dx + wx[s], dy + wy[s]
            u, v = dx * np.cos(t) + dy * np.sin(t), -dx * np.sin(t) + dy * np.cos(t)
            q = ((np.abs(u) / a) ** exp + (np.abs(v) / b) ** exp) ** (1 / exp)
            r = np.sqrt(u * u + v * v)
            d = np.where(q > 1e-3, r * (1 - 1 / np.maximum(q, 1e-3)), -b)      # ≈ distancia al borde medida hacia el centro
            f1, f2, idd = F1[s], F2[s], ID[s]
            mejor = d < f1
            F2[s] = np.where(mejor, f1, np.minimum(f2, d))
            F1[s] = np.where(mejor, d, f1)
            ID[s] = np.where(mejor, i, idd)
        return F1, F2, ID

    def local(self, P, ID, wx=0, wy=0):
        """Coordenadas (metros) de cada píxel en los ejes de su pieza."""
        L = self.lado
        dx = (self.x - P[ID, 0] + L / 2) % L - L / 2 + wx
        dy = (self.y - P[ID, 1] + L / 2) % L - L / 2 + wy
        c, s = np.cos(P[ID, 4]), np.sin(P[ID, 4])
        return dx * c + dy * s, -dx * s + dy * c

    def toma(self, img, X, Y):
        """Muestra bilineal periódica de `img` en metros."""
        n = self.n
        fx, fy = X / self.px - 0.5, Y / self.px - 0.5
        ix, iy = np.floor(fx).astype(np.int32), np.floor(fy).astype(np.int32)
        fx, fy = (fx - ix).astype(F), (fy - iy).astype(F)
        ix0, iy0, ix1, iy1 = ix % n, iy % n, (ix + 1) % n, (iy + 1) % n
        return ((img[iy0, ix0] * (1 - fx) + img[iy0, ix1] * fx) * (1 - fy) + (img[iy1, ix0] * (1 - fx) + img[iy1, ix1] * fx) * fy).astype(F)


def hash1(i):
    v = np.sin(np.asarray(i, np.float64) * 12.9898 + 4.1) * 43758.5453
    return (v - np.floor(v)).astype(F)


def paso(t):
    t = np.clip(t, 0, 1)
    return t * t * (3 - 2 * t)


def tramo(a, b, v):
    return paso((v - a) / (b - a))


def mezcla(a, b, m):
    if np.ndim(m) == 2:
        m = m[..., None]
    return a + (np.asarray(b, F) - a) * m


def smax(a, b, k):
    """Máximo suave (radio de encuentro k)."""
    d = np.maximum(k - np.abs(a - b), 0) / k
    return np.maximum(a, b) + d * d * k * 0.25


def tono(c, n):
    return np.broadcast_to(np.array(c, F), (n, n, 3)).copy()


def lin(s):
    """'#rrggbb' o (r, g, b) 0-255 sRGB → lineal."""
    if isinstance(s, str):
        s = [int(s[i:i + 2], 16) for i in (1, 3, 5)]
    c = np.asarray(s, F) / 255
    return np.where(c <= 0.04045, c / 12.92, ((c + 0.055) / 1.055) ** 2.4).astype(F)


def srgb(c):
    c = np.clip(c, 0, 1)
    return np.where(c <= 0.0031308, c * 12.92, 1.055 * np.power(c, 1 / 2.4) - 0.055)


def reduce(a, n):
    k = a.shape[0] // n
    if k <= 1:
        return a
    s = (n, k, n, k) + a.shape[2:]
    return a.reshape(s).mean((1, 3))


def oclusion(h, px, dirs=16, lejos=0.16):
    """Cielo visible desde cada punto del relieve (horizonte en 16 rumbos, coseno ponderado): 1 = nada lo tapa."""
    n = h.shape[0]
    pasos = []
    d = 1.0
    while d * px <= lejos and d < n / 2:
        pasos.append(d)
        d *= 1.55
    ac = np.zeros_like(h)
    for i in range(dirs):
        t = 2 * np.pi * (i + 0.5) / dirs
        hz = np.zeros_like(h)
        for r in pasos:
            ox, oy = int(round(np.cos(t) * r)), int(round(np.sin(t) * r))
            if ox == oy == 0:
                continue
            hz = np.maximum(hz, (np.roll(h, (-oy, -ox), (0, 1)) - h) / (np.hypot(ox, oy) * px))
        ac += 1 / (1 + hz * hz)
    return ac / dirs


def guarda(nombre, L, h, col, rug, ver=None, disp=None, liso=0.0, suave=0.0):
    """h en metros, col lineal, rug 0..1 → los cuatro mapas a 2048 y, si se pide, la vista rápida.
    disp: altura para el parallax si no conviene la completa (la onda grande va en la normal; en el parallax solo gasta profundidad).
    suave: desenfoque (metros) del relieve para la normal: el grano que no cabe en la resolución final lo pone la textura de detalle.
    liso: desenfoque (metros) de esa altura: sin grano y con el canto en rampa, el parallax no deshilacha los bordes vistos de lado."""
    n = min(RES, L.n)
    disp = h if disp is None else disp
    h2, col2, r2 = reduce(L.difumina(h, suave) if suave else h, n), reduce(col, n), reduce(rug, n)
    d2 = reduce(L.difumina(disp, liso) if liso else disp, n)
    px = L.lado / n
    gx = (np.roll(h2, -1, 1) - np.roll(h2, 1, 1)) / (2 * px)
    gy = (np.roll(h2, -1, 0) - np.roll(h2, 1, 0)) / (2 * px)
    nor = np.stack([-gx, gy, np.ones_like(gx)], -1)
    nor /= np.linalg.norm(nor, axis=-1, keepdims=True)
    ao = oclusion(h2, px)
    lo, hi = np.percentile(d2[::2, ::2], [0.5, 99.5])
    d = os.path.join(SALIDA, f'albm_{nombre}')
    os.makedirs(d, exist_ok=True)
    u8 = lambda a: (np.clip(a, 0, 1) * 255 + 0.5).astype(np.uint8)
    q = dict(quality=97, subsampling=0)
    Image.fromarray(u8(srgb(col2))).save(f'{d}/albm_{nombre}_diff_4k.jpg', **q)
    Image.fromarray(u8(nor * 0.5 + 0.5)).save(f'{d}/albm_{nombre}_nor_gl_4k.jpg', **q)
    Image.fromarray(u8(np.stack([ao, r2, np.zeros_like(ao)], -1))).save(f'{d}/albm_{nombre}_arm_4k.jpg', **q)
    Image.fromarray(u8((d2 - lo) / (hi - lo))).save(f'{d}/albm_{nombre}_disp_4k.jpg', quality=97)
    lum = col2 @ np.array([0.2126, 0.7152, 0.0722], F)
    print(f'{nombre}: lado {L.lado} m, relieve {1000 * (hi - lo):.1f} mm, pendiente media {np.sqrt((gx * gx + gy * gy).mean()):.3f}, '
          f'albedo {lum.mean():.3f} ({np.percentile(lum, 2):.3f}-{np.percentile(lum, 98):.3f}) rgb {col2.mean((0, 1)).round(3)}, AO {ao.mean():.3f}', flush=True)
    if ver:
        os.makedirs(ver, exist_ok=True)
        # muro al sur con el sol al OSO a 40°: por la izquierda, desde arriba, muy de lado
        s = np.array([-0.694, 0.643, 0.324])
        s /= np.linalg.norm(s)
        sombra = np.ones_like(h2)
        for i in range(1, 22):                                     # sombra propia
            r = 1.35 ** i * px
            ox, oy = int(round(-s[0] / px * r)), int(round(s[1] / px * r))
            sombra = np.minimum(sombra, 1 - tramo(0, 0.0015 + r * 0.03, np.roll(h2, (oy, ox), (0, 1)) - h2 - s[2] * r))
        luz = 2.9 * np.maximum(nor @ s, 0) * sombra
        amb = 0.42 * ao * (0.75 + 0.25 * nor[..., 1])
        im = col2 * (luz[..., None] * np.array([1.0, 0.93, 0.82]) + amb[..., None] * np.array([0.9, 1.0, 1.15]))
        im = srgb(im / (1 + im * 0.35))
        v = Image.fromarray(u8(im))
        k = int(n * 1.0 / L.lado)
        cer = v.crop((n // 3, n // 3, n // 3 + k, n // 3 + k)).resize((1000, 1000), Image.LANCZOS)      # 1 × 1 m
        ente = v.resize((1000, 1000), Image.LANCZOS)
        p4 = v.resize((500, 500), Image.LANCZOS)
        hoja = Image.new('RGB', (3010, 1000))
        hoja.paste(cer, (0, 0))
        hoja.paste(ente, (1005, 0))
        for i in range(2):
            for j in range(2):
                hoja.paste(p4, (2010 + 500 * i, 500 * j))
        hoja.save(f'{ver}/{nombre}.jpg', quality=92)


# ------------------------------------------------------------------------------------------------ cal
def llana(L, n, sesgo, largo, ancho, alto):
    """Pasadas de llana y de mano: cada una deja un plano algo ladeado con una rebaba en un canto."""
    h = np.zeros((L.n, L.n), F)
    az = L.az
    for _ in range(n):
        t = az.normal(sesgo, 0.35) if az.random() < 0.7 else az.uniform(-1.57, 1.57)
        a, b = az.uniform(*largo) / 2, az.uniform(*ancho) / 2
        cx, cy = az.uniform(0, L.lado, 2)
        s, dx, dy = L.ventana(cx, cy, a + b, a + b)
        k = az.uniform(-1.2, 1.2)                                  # el brazo describe un arco
        u, v = dx * np.cos(t) + dy * np.sin(t), -dx * np.sin(t) + dy * np.cos(t)
        v = v + k * u * u
        w = v / b
        env = paso(1.6 * (1 - np.abs(u) / a))
        fin = 1 - az.uniform(0.12, 0.45)                           # la rebaba va de viva a casi borrada
        rampa = (w * 0.5 + 0.5) * tramo(-1, -0.2, w) * (1 - tramo(fin, 1, w))
        h[s] += F(az.uniform(*alto) * az.choice([1, 1, -0.7])) * env * rampa
    return h * tramo(-1.1, 0.9, L.ruido(0.03, 0.5, 0.7))           # y se interrumpe: la cal de después la fue tapando


def cal(n, ver):
    """Enlucido encalado a mano (fotos 028, 030, 032 y L2-002): paños casi lisos que ondulan sin rumbo, corros de grano, bordes de capas
    viejas repintadas, golpes sueltos y fisuras largas. Lo liso manda: el muro se lee por la onda y por lo poco que lo interrumpe."""
    L = Lienzo(3.0, n, 41)                                         # 1,5 mm por píxel: a medio metro aún se lee el canto de cada costra
    az = L.az
    # 1. el muro no es plano: mampostería debajo y enlucido echado a ojo
    calma = tramo(-0.5, 1.6, L.ruido(0.5, 1.9, 0.6))                                                      # 0 paño bien tendido … 1 mano gruesa
    h = L.pend(L.ruido(0.45, 1.8, 1.0), 0.046) + L.pend(L.ruido(0.10, 0.45, 1.3) * (0.30 + 1.0 * calma), 0.030)
    # 2. llana en todas direcciones: planos grandes, apenas ladeados
    h += llana(L, 112, -0.5, (0.30, 0.85), (0.09, 0.24), (0.0004, 0.0013)) + llana(L, 112, 1.1, (0.18, 0.6), (0.06, 0.16), (0.0003, 0.0009))
    # 3. costras: capas viejas que saltaron y se volvieron a encalar; el borde queda como un escalón redondeado
    zona = L.ruido(0.4, 1.5, 0.5)
    capas = 0
    for lam, q, e, anc in ((0.42, 0.66, 0.0013, 0.0045), (0.22, 0.74, 0.0009, 0.0032), (0.13, 0.80, 0.0006, 0.0028), (0.07, 0.90, 0.0006, 0.0022)):
        c = L.ruido(0.014, lam, 1.75)
        c = L.corte(c, L.cuantil(c, q), anc)
        c = c * tramo(-0.4, 0.9, zona if lam > 0.15 else -zona)
        h -= e * c
        capas = capas + c * 0.33
    # 4. brocha: surcos finos en dos sentidos, solo donde la última mano quedó marcada
    m1, m2 = tramo(0.0, 1.4, L.ruido(0.15, 0.8, 0.5)), tramo(0.2, 1.5, L.ruido(0.15, 0.8, 0.5))
    b1 = L.ruido(0.0035, 0.012, 0.3, ang=np.pi / 2 + 0.12, est=22)
    b2 = L.ruido(0.0035, 0.012, 0.3, ang=-0.35, est=18)
    h += L.pend(b1, 0.034) * m1 + L.pend(b2, 0.030) * m2
    # 5. grano: arena que asoma bajo la cal, a corros, y grumos sueltos
    corro = tramo(-0.1, 1.7, L.ruido(0.14, 1.3, 0.8) + 0.35 * L.ruido(0.02, 0.12, 0.6))
    g = L.siembra(26000, 0.0023, 1.0, 0.04 + 0.96 * corro)
    h += 0.0007 * g + L.pend(L.ruido(0.003, 0.016, 0.7), 0.060) * (0.22 + 0.95 * corro) + L.pend(L.ruido(0.016, 0.07, 0.9), 0.055) * (0.10 + 0.95 * corro)
    h += 0.0015 * L.siembra(120, 0.0040, 0.8) + 0.0009 * L.siembra(420, 0.0021, 0.7, corro)
    # 6. fisuras finas, golpes y desconchones pequeños (el mayor, de tres dedos)
    tr, an = [], []
    for k in range(13):
        q = L.grieta(*az.uniform(0, L.lado, 2), az.normal(np.pi / 2, 0.6), az.uniform(0.35, 1.3) if k < 5 else az.uniform(0.06, 0.25), vaiven=0.62, ramas=0.022)
        tr += q
        an += [az.choice([0.0009, 0.0012, 0.0018])] * len(q)
    fis = np.clip(L.lineas(tr, an), 0, 1)
    cerca = np.minimum(L.difumina(fis, 0.010) * 7, 1)
    fis = np.minimum(L.difumina(fis, 0.0005) * 1.5, 1) * tramo(-1.3, 0.3, L.ruido(0.05, 0.6, 0.4))
    pic = L.ruido(0.006, 0.055, 0.75) + 0.45 * zona
    pic = L.corte(pic, L.cuantil(pic, 0.9990), 0.0016)
    h += 0.0007 * cerca * tramo(-0.8, 0.8, zona)                                                           # la cal se abomba a los lados de la grieta
    h -= 0.0012 * fis + 0.0021 * pic
    # color: cal limpia, con los corros de la última mano y la suciedad en lo hondo
    fino = L.difumina(h, 0.012)
    cav = np.clip((fino - h) / 0.0007, -1, 1)
    c = tono((0.765, 0.752, 0.722), L.n)
    c *= (1 + 0.024 * L.ruido(0.25, 1.6, 0.8) + 0.010 * L.ruido(0.01, 0.12, 0.7))[..., None]
    c = mezcla(c, (0.70, 0.645, 0.555), 0.34 * tramo(0.2, 2.0, L.ruido(0.12, 1.2, 1.1)))      # se transparenta la capa vieja, más crema
    c = mezcla(c, (0.60, 0.555, 0.49), 0.13 * capas)
    chor = L.ruido(0.012, 0.09, 0.6, ang=np.pi / 2, est=16)
    c *= (1 - 0.022 * np.maximum(chor, 0))[..., None]                                                    # lavado de la lluvia
    c *= (1 - 0.12 * np.clip(cav, 0, 1) * (0.45 + 0.75 * corro) + 0.02 * np.clip(-cav, 0, 1))[..., None]
    c = mezcla(c, (0.58, 0.48, 0.36), 0.22 * cerca * tramo(-0.2, 1.2, L.ruido(0.04, 0.5, 0.7)))            # el agua saca barro por la grieta
    c = mezcla(c, (0.33, 0.25, 0.17), 0.72 * fis)
    c = mezcla(c, (0.36, 0.29, 0.215), 0.9 * pic)
    r = 0.90 + 0.05 * np.clip(cav, -1, 1) + 0.03 * pic - 0.04 * m1
    guarda('cal', L, h, c, r.astype(F), ver)


# ------------------------------------------------------------------------------------------------ mampuestos
def mampuestos(L, medidas, junta, giro, deforma=0.012, exp=2.3):
    """Piedras de una mampostería sin hiladas: [piezas, distancia hacia dentro desde el borde (m), índice, u, v locales]."""
    az = L.az
    tam = []
    for cuantas, (a0, a1), (r0, r1) in medidas:                    # cuántas por m², semieje largo, relación corto/largo
        a = np.sort(az.uniform(a0, a1, int(cuantas * L.lado ** 2)))[::-1]
        tam += [(x, x * az.uniform(r0, r1)) for x in a]
    P = L.empaqueta(tam, junta, giro)
    wx = (L.ruido(0.05, 0.3, 1.0) * deforma + L.ruido(0.01, 0.05, 1.0) * deforma * 0.13).astype(F)
    wy = (L.ruido(0.05, 0.3, 1.0) * deforma + L.ruido(0.01, 0.05, 1.0) * deforma * 0.13).astype(F)
    F1, F2, ID = L.reparte(P, exp, 1.7, wx, wy)
    crece = junta * 0.75
    s = np.minimum(crece - F1, (F2 - F1) / 2 - junta * 0.16)
    u, v = L.local(P, ID, wx, wy)
    return P, s.astype(F), ID, u, v


def facetas(L, m, ID, u, v, caras=3, pend=0.22, hondo=0.006):
    """Cara de una piedra partida: unos cuantos planos que se cortan (metros, ≤ 0 respecto a lo más alto de la piedra)."""
    az = L.az
    z = None
    for i in range(caras):
        t = az.uniform(0, 2 * np.pi, m)
        g = np.abs(az.normal(0, pend, m)) * (0.35 if i == 0 else 1.0)
        c = az.uniform(0, hondo, m) * (i > 0)
        q = c.astype(F)[ID] + (g * np.cos(t)).astype(F)[ID] * u + (g * np.sin(t)).astype(F)[ID] * v
        z = q if z is None else np.minimum(z, q)
    return z.astype(F)


def esquisto(n, ver):
    """Mampostería vista de la iglesia y de los muros de contención (fotos 003, 065 y 040): esquisto y cuarcita, mucho mortero claro."""
    L = Lienzo(3.3, n, 77)
    az = L.az
    P, s, ID, u, v = mampuestos(L, ((3.2, (0.13, 0.20), (0.42, 0.70)), (20, (0.075, 0.13), (0.38, 0.70)), (95, (0.03, 0.07), (0.38, 0.75))), 0.013, 0.14, deforma=0.006, exp=2.7)
    m = len(P)
    alto = az.uniform(0.0095, 0.024, m).astype(F) * np.minimum(P[:, 3] / 0.050, 1.25)
    ox, oy = az.uniform(0, L.lado, m).astype(F), az.uniform(0, L.lado, m).astype(F)
    fo = L.toma(L.ruido(0.004, 0.03, 0.8, est=9), u + ox[ID], v + oy[ID])                     # foliación, casi paralela a la hilada
    bu = L.toma(L.ruido(0.012, 0.09, 1.2, est=2.6), u + oy[ID], v + ox[ID])
    fibra = az.uniform(0, 1, m).astype(F)[ID] ** 1.5
    perfil = 1 - np.exp(-np.maximum(s, 0) / 0.0075)
    esp = az.uniform(0.007, 0.016, m).astype(F)[ID]
    nb = (v + 0.0024 * L.toma(L.ruido(0.07, 0.4, 1.3, est=2.6), u + ox[ID], v + oy[ID]) + 0.0005 * fo) / esp
    niv = np.floor(nb)
    fr = nb - niv
    esc = (fr + 0.6 * (hash1(niv + 31 * ID) - 0.5)) * tramo(-0.3, 1.0, L.toma(L.ruido(0.03, 0.2, 0.8, est=3), u + oy[ID], v + ox[ID]))     # láminas partidas, a trechos
    cara = alto[ID] + facetas(L, m, ID, u, v, pend=0.16) + L.pend(bu, 0.06) + 0.0011 * esc * fibra + L.pend(fo, 0.09) * (0.35 + fibra)
    cara += L.pend(L.ruido(0.0028, 0.012, 0.5), 0.085)
    piedra = np.where(s > 0, cara * perfil, s * 1.5)
    # mortero de cal con arena gorda, tendido a paleta y llevado sobre el canto de las piedras
    mor = 0.0070 + 0.0026 * L.ruido(0.08, 0.6, 1.0) + L.pend(L.ruido(0.014, 0.08, 1.2), 0.060) + 0.0008 * L.siembra(26000, 0.0021)
    mor += L.pend(L.ruido(0.0025, 0.008, 0.4), 0.075)
    h = smax(piedra, mor, 0.004)
    ve = tramo(-0.0012, 0.0016, piedra - mor)                     # 1 donde se ve la piedra
    h += L.pend(L.ruido(0.4, 1.6, 0.8), 0.022)
    # color por piedra
    pal = lin_pal(('#877d70', 24), ('#908474', 20), ('#94846d', 12), ('#7e786f', 18), ('#73706a', 12), ('#9a8c76', 8), ('#837263', 8), ('#a0968a', 8), ('#686762', 6))
    cp = pal[az.integers(0, len(pal), m)] * az.uniform(0.66, 1.06, (m, 1)).astype(F)
    c = cp[ID]
    c *= (1 + 0.09 * fo * (0.4 + 0.6 * fibra) + 0.09 * bu + 0.06 * L.ruido(0.003, 0.02, 0.4))[..., None]
    c = mezcla(c, lin('#8f7553'), 0.26 * tramo(0.5, 1.9, L.ruido(0.02, 0.16, 0.9) + 0.4 * bu))                 # óxido del esquisto
    cal_ = L.ruido(0.003, 0.02, 0.5) + 0.5 * L.ruido(0.05, 0.3)
    c = mezcla(c, lin('#d5c8b4'), 0.55 * L.corte(cal_, L.cuantil(cal_, 0.985), 0.0014))                          # salpicaduras de cal
    c = mezcla(c, lin('#b5aa9b'), 0.42 * tramo(0.1, 1.8, L.ruido(0.01, 0.16, 0.9)) + 0.30 * np.exp(-np.maximum(piedra - mor, 0) / 0.0035) * ve)      # velo de mortero, más cerca de la junta
    cm = tono(lin('#b3a99c'), L.n) * (1 + 0.07 * L.ruido(0.05, 0.5, 0.7) + 0.06 * L.ruido(0.003, 0.012, 0.3))[..., None]
    cm = mezcla(cm, lin('#a39787'), 0.4 * tramo(0.3, 1.8, L.ruido(0.08, 0.7, 0.8)))
    c = mezcla(cm, c, ve)
    hon = np.clip((L.difumina(h, 0.02) - h) / 0.007, 0, 1)
    c *= (1 - 0.26 * hon)[..., None]
    c *= (1 - 0.20 * np.exp(-np.square((piedra - mor) / 0.0016)) * (h < L.difumina(h, 0.012)))[..., None]
    r = 0.93 - 0.20 * ve * (0.35 + 0.65 * fibra) - 0.03 * fo * ve
    guarda('esquisto', L, h, c, np.clip(r, 0.5, 1).astype(F), ver, liso=0.0025)


def lin_pal(*t):
    """Paleta con pesos → tabla de colores lineales de la que se saca al azar."""
    return np.concatenate([np.repeat(lin(c)[None], w, 0) for c, w in t])


def mamposteria_cal(n, ver):
    """Mampostería encalada (foto 039): la piedra se adivina, con sus caras y sus aristas, bajo una costra de muchas manos de cal que hace
    escamas de canto vivo; en las grietas finas la cal no entra y asoma el barro. Lo blanco manda: la suciedad va en líneas, no en nubes."""
    L = Lienzo(3.9, n, 90)
    az = L.az
    P, s, ID, u, v = mampuestos(L, ((6.0, (0.12, 0.21), (0.45, 0.72)), (10, (0.07, 0.12), (0.45, 0.75)), (14, (0.035, 0.06), (0.5, 0.85))), 0.020, 0.38, deforma=0.020)
    m = len(P)
    pano = tramo(0.10, 1.15, L.ruido(0.55, 2.4, 0.7) + 0.30 * L.ruido(0.06, 0.3, 0.8))                 # 1 = remendado y liso
    alto = az.uniform(0.004, 0.024, m).astype(F) * np.clip(P[:, 3] / 0.075, 0.3, 1.2)
    perfil = 1 - np.exp(-np.maximum(s, 0) / 0.017)
    base = np.maximum(alto[ID] + facetas(L, m, ID, u, v, 4, 0.20, 0.006), -0.002) * perfil
    gor = np.maximum(tramo(-0.6, 1.2, L.ruido(0.25, 1.4, 0.7)), pano)                                   # dónde hay más manos de cal
    h = mezcla2(L.difumina(base, 0.005), L.difumina(base, 0.014), gor) * (1 - 0.66 * pano)
    onda = L.pend(L.ruido(0.45, 1.8, 1.0), 0.055)
    h += onda + L.pend(L.ruido(0.05, 0.28, 1.2), 0.060) * (1.1 - 0.8 * pano)
    h += llana(L, 190, 0.4, (0.12, 0.5), (0.04, 0.16), (0.0005, 0.0018)) * (0.3 + 0.7 * pano)
    # la costra: escamas de cal, una mano sobre otra. Cada mano salta por su contorno y deja un escalón vivo de uno a tres milímetros
    zona = tramo(-1.4, 1.5, L.ruido(0.25, 1.5, 0.8) - 1.0 * (pano - 0.4))
    falta = 0
    for lam, q, e in ((0.26, 0.60, 0.0024), (0.15, 0.68, 0.0019), (0.085, 0.72, 0.0015), (0.05, 0.78, 0.0011)):
        c_ = L.ruido(0.010, lam, 1.35, ang=az.uniform(-0.5, 0.5), est=1.5)
        c_ = L.corte(c_, L.cuantil(c_, q), 0.0028) * (0.25 + 0.75 * zona)
        h -= e * c_
        falta = falta + c_ * e / 0.0069
    # grietas cortas y quebradas por donde la costra se cuartea. (Salían del paso por cero de un ruido, y de cerca eran garabatos de tinta.)
    tr, an = [], []
    for k in range(46):
        q = L.grieta(*az.uniform(0, L.lado, 2), az.normal(0.35 if k % 3 else np.pi / 2, 0.55), az.uniform(0.25, 0.9) if k < 10 else az.uniform(0.05, 0.22), vaiven=0.70, ramas=0.045)
        tr += q
        an += [az.choice([0.0008, 0.0011, 0.0015])] * len(q)
    gr = np.minimum(L.difumina(np.clip(L.lineas(tr, an), 0, 1), 0.0007) * 1.4, 1) * (0.25 + 0.75 * zona)
    gr *= 1 - 0.8 * pano
    h += 0.0022 * L.difumina(gr, 0.007) * 2.2 - 0.0022 * gr
    # grano: arena y grumos de cal, y la marca de la brocha donde está más cargada
    corro = tramo(-0.6, 1.4, L.ruido(0.10, 1.1, 0.8))
    h += L.pend(L.ruido(0.0035, 0.014, 0.5), 0.070) * (0.45 + 0.55 * corro) * (1 - 0.40 * pano) + L.pend(L.ruido(0.012, 0.05, 0.9), 0.075) * (1.0 - 0.6 * pano)
    h += L.pend(L.ruido(0.0035, 0.012, 0.3, ang=-0.3, est=16), 0.034) * tramo(0.0, 1.4, L.ruido(0.15, 0.8, 0.5))
    h += 0.0008 * L.siembra(20000, 0.0023, 1.0, 0.15 + 0.85 * corro) + 0.0022 * L.siembra(420, 0.0055, 0.8)
    # lo que saltó del todo: pocos sitios, juntos, de un palmo, con migas alrededor y la piedra a la vista
    foco = L.ruido(0.7, 2.6, 0.5)
    a1 = foco + 0.75 * L.ruido(0.05, 0.55, 1.3) + 0.22 * L.ruido(0.010, 0.06, 1.1) + 0.5 * (0.6 - perfil)
    pel = L.corte(a1, L.cuantil(a1, 0.988), 0.0018)
    a2 = foco + 1.1 * L.ruido(0.02, 0.14, 1.1) + 0.25 * L.ruido(0.007, 0.03, 0.9)
    pel = np.maximum(pel, L.corte(a2, L.cuantil(a2, 0.9945), 0.0016)) * (1 - pano)
    h += pel * (-0.0048 + L.pend(L.ruido(0.004, 0.03, 0.8), 0.20))
    # color
    cav = np.clip((L.difumina(h, 0.0045) - h) / 0.0011, -1, 1)
    hon = np.clip((L.difumina(h, 0.020) - h) / 0.0055, 0, 1)
    c = tono((0.765, 0.752, 0.722), L.n) * (1 + 0.025 * L.ruido(0.2, 1.3, 0.7) + 0.012 * L.ruido(0.01, 0.1, 0.7))[..., None]
    c = mezcla(c, (0.70, 0.635, 0.535), 0.34 * tramo(0.2, 2.0, L.ruido(0.09, 0.9, 1.0) + 0.5 * zona))         # manos viejas, más crema
    c = mezcla(c, (0.665, 0.60, 0.505), 0.38 * np.clip(falta, 0, 1))
    c *= (1 - 0.13 * np.clip(cav, 0, 1) - 0.07 * hon + 0.025 * np.clip(-cav, 0, 1))[..., None]
    c = mezcla(c, (0.46, 0.355, 0.235), 0.55 * tramo(0.35, 1.0, np.clip(cav, 0, 1) * hon) * zona)               # polvo en lo hondo, en líneas
    ba = L.difumina(np.maximum(gr, pel), 0.007)
    c = mezcla(c, (0.56, 0.45, 0.32), np.minimum(0.45, 1.2 * ba) * (1 - pel))                                    # el barro tiñe el canto
    barro = tono((0.29, 0.215, 0.14), L.n) * (1 + 0.13 * L.ruido(0.004, 0.05, 0.6) + 0.10 * L.ruido(0.03, 0.2, 0.8))[..., None]
    pal = lin_pal(('#7d7467', 3), ('#857259', 3), ('#6d675f', 3), ('#8c7c64', 2))
    barro = mezcla(barro, pal[az.integers(0, len(pal), m)][ID] * (1 + 0.10 * L.ruido(0.004, 0.03, 0.6, est=3))[..., None], tramo(0.55, 0.8, perfil))
    c = mezcla(c, barro * 0.95, 0.90 * pel)
    c = mezcla(c, (0.27, 0.205, 0.145), 0.50 * gr * (1 - pel))
    guarda('mamposteria_cal', L, h, c, (0.92 + 0.04 * np.clip(cav, 0, 1)).astype(F), ver, disp=h - onda, liso=0.0025)


def mezcla2(a, b, m):
    return a + (b - a) * m


def cal_vieja(n, ver):
    """Cal vieja desconchada (fotos 025 a la derecha, 032 y 055): piel cremosa casi lisa que salta en placas de contorno limpio y deja ver,
    dos o tres milímetros más adentro, un revoco pardo gris y plano. El barro solo asoma en el corazón de alguna placa grande."""
    L = Lienzo(4.3, n, 25)
    az = L.az
    calma = tramo(-0.6, 1.5, L.ruido(0.5, 2.0, 0.6))
    onda = L.pend(L.ruido(0.45, 1.8, 1.0), 0.050) + L.pend(L.ruido(0.10, 0.45, 1.3) * (0.35 + calma), 0.034)
    lluvia = L.ruido(0.45, 2.6, 0.7)
    # lo que ha saltado sale de un solo campo cortado a una altura: islas, penínsulas y migas emparentadas entre sí, sin una forma que se repita
    zona = L.ruido(0.7, 2.6, 0.5)
    a1 = L.ruido(0.10, 1.10, 1.6, ang=-0.45, est=1.35) + 0.16 * L.ruido(0.018, 0.10, 1.3) + 0.55 * zona
    t1 = L.cuantil(a1, 0.942)
    salta = L.corte(a1, t1, 0.0020)
    ch = L.ruido(0.012, 0.075, 1.3) + 0.55 * a1
    salta = np.maximum(salta, L.corte(ch, L.cuantil(ch, 0.9935), 0.0016))                                   # migas alrededor
    a1b = a1 + 0.22 * L.ruido(0.03, 0.25, 1.4)
    media = L.corte(a1b, L.cuantil(a1b, 0.875), 0.0022) * tramo(-0.6, 0.6, L.ruido(0.2, 1.2, 0.6))          # falta solo la última mano
    a2 = a1 + 0.35 * L.ruido(0.05, 0.35, 1.2)
    hondo = L.corte(a2, L.cuantil(a2, 0.9975), 0.006) * salta
    # fondo de barro y piedra
    P, s, ID, u, v = mampuestos(L, ((3, (0.12, 0.18), (0.45, 0.75)), (18, (0.06, 0.12), (0.45, 0.8)), (60, (0.03, 0.06), (0.5, 0.9))), 0.022, 0.3)
    per = 1 - np.exp(-np.maximum(s, 0) / 0.01)
    fondo = -0.012 + 0.009 * per * az.uniform(0.5, 1.2, len(P)).astype(F)[ID] + L.pend(L.ruido(0.006, 0.05, 0.9), 0.14)
    # revoco: fratasado, algo de arena
    rev = -0.0030 + L.pend(L.ruido(0.03, 0.25, 1.1), 0.030) + 0.0005 * L.siembra(26000, 0.0020) + L.pend(L.ruido(0.003, 0.01, 0.4), 0.055)
    # piel de cal: como la de los muros limpios, con más costra y más grano
    corro = tramo(-0.2, 1.6, L.ruido(0.14, 1.3, 0.8) + 0.35 * L.ruido(0.02, 0.12, 0.6))
    piel = llana(L, 190, -0.5, (0.25, 0.8), (0.08, 0.22), (0.0004, 0.0013))
    piel += 0.0006 * L.siembra(24000, 0.0022, 1.0, 0.05 + 0.95 * corro) + L.pend(L.ruido(0.004, 0.02, 0.6), 0.075) * (0.4 + 0.9 * corro) + L.pend(L.ruido(0.016, 0.07, 1.0), 0.065) * (0.3 + corro)
    for lam, q, e in ((0.36, 0.72, 0.0011), (0.16, 0.78, 0.0006)):
        c_ = L.ruido(0.014, lam, 1.75)
        piel -= e * L.corte(c_, L.cuantil(c_, q), 0.005) * tramo(-0.4, 0.9, zona)
    cerca = L.difumina(salta, 0.012) * (1 - salta)
    piel += 0.0016 * cerca * (0.4 + 0.6 * tramo(-0.5, 1, L.ruido(0.03, 0.2, 0.6))) - 0.0008 * media                    # el borde se despega un poco
    h = mezcla2(piel, rev, salta)
    h = mezcla2(h, fondo, hondo)
    tr, an = [], []
    for k in range(24):
        q = L.grieta(*az.uniform(0, L.lado, 2), az.normal(np.pi / 2, 0.7), az.uniform(0.35, 1.5) if k < 9 else az.uniform(0.08, 0.3), vaiven=0.62, ramas=0.03)
        tr += q
        an += [az.choice([0.0010, 0.0014, 0.0020])] * len(q)
    fis = np.minimum(L.difumina(np.clip(L.lineas(tr, an), 0, 1), 0.0007) * 1.5, 1) * (1 - hondo)
    h = h + onda - 0.0014 * fis
    # color
    cav = np.clip((L.difumina(h, 0.012) - h) / 0.0011, -1, 1)
    c = tono((0.660, 0.612, 0.525), L.n) * (1 + 0.03 * L.ruido(0.25, 1.6, 0.7) + 0.012 * L.ruido(0.01, 0.1, 0.7))[..., None]
    c = mezcla(c, (0.70, 0.675, 0.62), 0.55 * tramo(-0.1, 1.4, L.ruido(0.3, 1.8, 0.9)))                       # donde queda la última mano, más blanca
    c = mezcla(c, (0.60, 0.485, 0.335), 0.42 * tramo(0.0, 2.0, L.ruido(0.10, 1.1, 1.0) + 0.3 * a1))            # se tiñe de tierra
    ch_ = L.ruido(0.014, 0.12, 0.8, ang=np.pi / 2, est=11)
    c = mezcla(c, (0.47, 0.35, 0.225), 0.20 * tramo(0.4, 2.4, ch_ + 0.6 * lluvia))                              # churretes ocres
    c = mezcla(c, (0.29, 0.275, 0.25), 0.20 * tramo(1.2, 2.8, L.ruido(0.012, 0.08, 0.7, ang=np.pi / 2, est=7) + 0.8 * lluvia))
    c = mezcla(c, (0.545, 0.485, 0.395), 0.30 * media)
    c *= (1 - 0.13 * np.clip(cav, 0, 1) * (1 - salta) + 0.02 * np.clip(-cav, 0, 1))[..., None]
    gr = tono((0.335, 0.282, 0.226), L.n) * (1 + 0.06 * L.ruido(0.05, 0.6, 0.8) + 0.05 * L.ruido(0.003, 0.012, 0.3))[..., None]
    pol = L.ruido(0.012, 0.16, 1.2)
    gr = mezcla(gr, (0.56, 0.50, 0.42), 0.55 * L.corte(pol, L.cuantil(pol, 0.93), 0.003))                       # lamparones de cal que quedaron pegados
    gr = mezcla(gr, (0.44, 0.38, 0.31), 0.30 * tramo(0, 1.8, L.ruido(0.05, 0.5, 0.9)))
    ba = tono((0.285, 0.205, 0.135), L.n) * (1 + 0.12 * L.ruido(0.004, 0.06, 0.6))[..., None]
    pal = lin_pal(('#7d7467', 3), ('#857259', 3), ('#66635f', 3), ('#8c7c64', 2), ('#6f5b4a', 2))
    pi = pal[az.integers(0, len(pal), len(P))][ID] * (1 + 0.10 * L.ruido(0.004, 0.03, 0.6, est=3))[..., None]
    ba = mezcla(ba, pi, tramo(0.25, 0.6, per))
    c = mezcla(c, gr, salta)
    c = mezcla(c, ba, 0.9 * hondo)
    c = mezcla(c, (0.17, 0.125, 0.085), 0.65 * fis)
    c = mezcla(c, (0.48, 0.41, 0.32), 0.45 * np.clip(2 * cerca, 0, 1))
    guarda('cal_vieja', L, h, c, (0.90 + 0.05 * salta).astype(F), ver, disp=h - onda, liso=0.0022)


# ------------------------------------------------------------------------------------------------ zócalos
def zocalo(n, ver):
    """Cemento proyectado gris (fotos 028, 030 y 032): escamas y pellas de 1 a 3 cm montadas unas sobre otras, claras arriba y con huecos negros."""
    L = Lienzo(2.1, n, 12)
    az = L.az
    dx_, dy_ = 0.0022 * L.ruido(0.007, 0.035, 0.8), 0.0022 * L.ruido(0.007, 0.035, 0.8)
    X_, Y_ = np.broadcast_to(L.x, (L.n, L.n)) + dx_, np.broadcast_to(L.y, (L.n, L.n)) + dy_
    # cada tanda de pellas se levanta por un lado distinto: así queda un canto vivo y una espalda tendida, y no una bolita
    miga = np.zeros((L.n, L.n), F)
    for peso_, dens, rad in ((0.42, 8000, 0.0050), (0.62, 2600, 0.0075), (0.62, 2600, 0.0080), (0.85, 700, 0.0115), (0.85, 700, 0.0120), (1.0, 260, 0.0155)):
        b = L.siembra(dens, rad, 0.7)
        t = az.uniform(0, 2 * np.pi)
        d_ = int(rad * 0.55 / L.lado * L.n)
        b = np.clip(b - 0.55 * np.roll(b, (int(d_ * np.sin(t)), int(d_ * np.cos(t))), (0, 1)), 0, 1) + 0.35 * b
        miga = np.maximum(miga, peso_ * b)
    miga = L.toma(miga, X_, Y_)
    esca = tramo(-0.5, 1.5, L.ruido(0.010, 0.045, 0.9))
    finas = L.ruido(0.0042, 0.011, 0.6)
    carga = tramo(-1.6, 1.6, L.ruido(0.08, 0.7, 0.7))
    h = (0.0105 * miga + 0.0022 * esca) * (0.72 + 0.42 * carga) + L.pend(finas, 0.13) + L.pend(L.ruido(0.009, 0.03, 0.6), 0.08)
    onda = L.pend(L.ruido(0.25, 1.1, 0.9), 0.045)
    mc = L.difumina(h, 0.014)
    rel = np.clip((h - mc) / 0.0036, -1, 1)
    c = tono(lin('#94908a'), L.n)
    c *= (1 + 0.050 * L.ruido(0.15, 1.1, 0.7) + 0.06 * L.ruido(0.004, 0.02, 0.4) + 0.03 * finas)[..., None]
    c = mezcla(c, lin('#978f84'), 0.35 * tramo(-0.2, 1.6, L.ruido(0.15, 0.9, 0.7)))
    c = mezcla(c, lin('#858584'), 0.35 * tramo(-0.2, 1.6, L.ruido(0.15, 0.9, 0.7)))
    c *= (1 + 0.30 * np.clip(rel, 0, 1) + 0.50 * np.clip(rel, -1, 0))[..., None]
    _, gy = L.grad(L.difumina(h, 0.0016))
    repisa = np.clip(gy / (float(gy.std()) * 2.2), 0, 1) * tramo(-1.2, 1.2, L.ruido(0.06, 0.8, 0.8))      # lo que mira arriba junta el polvo de la calle
    c = mezcla(c, lin('#a89a84'), 0.42 * repisa)
    c = mezcla(c, lin('#5f5342'), 0.40 * np.clip(-rel, 0, 1) * tramo(-0.4, 1.4, L.ruido(0.10, 0.9, 0.8)))   # y lo hondo, barro
    corros = tramo(0.2, 1.8, L.ruido(0.15, 0.9, 0.7))
    g = np.maximum(L.siembra(170, 0.0028, 0.6), L.siembra(110, 0.0062, 0.45, corros))
    c = mezcla(c, (0.68, 0.67, 0.64), 0.80 * tramo(0.12, 0.45, g + 0.10 * finas) * (0.55 + 0.45 * tramo(-1, 0.4, rel)))   # gotas de cal del encalado de arriba
    c = c * np.array((0.96, 1.0, 1.05), F)                        # gris neutro: el azulado y el ocre los pone el tinte
    h = L.difumina(h, 0.0011) * 0.72
    guarda('zocalo', L, h + onda, c, (0.95 - 0.05 * np.clip(rel, 0, 1)).astype(F), ver, disp=h, liso=0.0014)


def poligonos(L, P, peso, grupo, wx, wy, alcance, k=1.0):
    """k < 1 estira las piezas a lo alto. Reparto de cantos rectos: distancia (m) al borde de la pieza, índice de la celda. Las celdas de un mismo grupo son una sola laja."""
    n = L.n
    D1, D2 = np.full((n, n), 9, F), np.full((n, n), 9, F)
    I1, I2 = np.zeros((n, n), np.int32), np.zeros((n, n), np.int32)
    for i, (cx, cy) in enumerate(P):
        s, dx, dy = L.ventana(cx, cy, alcance, alcance)
        dx, dy = dx + wx[s], dy + wy[s]
        d = dx * dx + (k * dy) ** 2 - peso[i] ** 2
        d1, d2, i1, i2 = D1[s], D2[s], I1[s], I2[s]
        gana = d < d1
        otro = grupo[i1] != grupo[i]
        baja = gana & otro
        d2n = np.where(baja, d1, np.where(~gana & otro & (d < d2), d, d2))
        i2n = np.where(baja, i1, np.where(~gana & otro & (d < d2), i, i2))
        D1[s], I1[s], D2[s], I2[s] = np.where(gana, d, d1), np.where(gana, i, i1), d2n, i2n
    e = (P[I1] - P[I2] + L.lado / 2) % L.lado - L.lado / 2
    return (D2 - D1) / (2 * np.maximum(np.sqrt(e[..., 0] ** 2 + (k * k * e[..., 1]) ** 2), 1e-3)), I1


def laja(n, ver):
    """Zócalo de lajas de pizarra (fotos L2-002 y 048): piezas de canto recto de 12 a 45 cm, más altas que anchas, gris azulado, con junta
    ocre de tres centímetros que a ratos monta sobre la pieza."""
    L = Lienzo(2.9, n, 53)
    az = L.az
    # semillas con separación mínima
    pts = []
    for sep, k in ((0.27, 46), (0.17, 52), (0.105, 46)):
        for _ in range(k * 40):
            p = az.uniform(0, L.lado, 2)
            if all(np.hypot(*((p - q[:2] + L.lado / 2) % L.lado - L.lado / 2)) > (sep + q[2]) / 2 for q in pts):
                pts.append((p[0], p[1], sep))
                k -= 1
                if k == 0:
                    break
    pts = np.array(pts, F)
    P, peso = pts[:, :2], pts[:, 2] * 0.55
    grupo = np.arange(len(P))
    for i in az.permutation(len(P))[:len(P) // 4]:                 # una de cada cuatro se une a su vecina: piezas largas y con quiebros
        d = np.hypot(*(((P - P[i] + L.lado / 2) % L.lado - L.lado / 2).T))
        d[i] = 9
        j = int(np.argmin(d))
        if (grupo == grupo[i]).sum() == 1 and (grupo == grupo[j]).sum() == 1:
            grupo[i] = grupo[j]
    wx = L.ruido(0.12, 0.5, 1.2) * 0.0055 + L.ruido(0.020, 0.09, 1.4) * 0.0010
    wy = L.ruido(0.12, 0.5, 1.2) * 0.0055 + L.ruido(0.020, 0.09, 1.4) * 0.0010
    d, I = poligonos(L, P, peso, grupo, wx, wy, 0.62, 0.70)
    G = grupo[I]
    m = len(P)
    s = d - (0.0135 + 0.0060 * np.clip(L.ruido(0.08, 0.6, 0.7), -1.3, 2.2))
    s = np.minimum(s, 0.5 * s + 0.0005 * L.ruido(0.004, 0.02, 0.8))
    t = az.uniform(-0.9, 0.9, m).astype(F) + np.where(az.random(m) < 0.65, 1.35, 0.0).astype(F)
    ref = P[G]
    dx = (L.x - ref[..., 0] + L.lado / 2) % L.lado - L.lado / 2
    dy = (L.y - ref[..., 1] + L.lado / 2) % L.lado - L.lado / 2
    u, v = dx * np.cos(t[G]) + dy * np.sin(t[G]), -dx * np.sin(t[G]) + dy * np.cos(t[G])
    ox, oy = az.uniform(0, L.lado, m).astype(F), az.uniform(0, L.lado, m).astype(F)
    fib = L.toma(L.ruido(0.003, 0.03, 0.7, est=14), u + ox[G], v + oy[G])
    lam = L.toma(L.ruido(0.05, 0.30, 1.5, est=4.5) + 0.05 * L.ruido(0.008, 0.04, 0.8, est=5), u + oy[G], v + ox[G])
    q = az.uniform(0.6, 1.7, m).astype(F)[G]
    niv = np.floor(lam * q)
    fr = lam * q - niv
    esc = (niv + tramo(0.90, 1.0, fr)) / q                         # la pizarra salta en láminas: escalones limpios
    alto = az.uniform(0.004, 0.010, m).astype(F)[G]
    ix, iy = az.normal(0, 0.018, m).astype(F)[G], az.normal(0, 0.018, m).astype(F)[G]
    canto = tramo(0, 0.006, s)
    pz = canto * (alto + ix * dx + iy * dy + 0.0013 * esc) + canto * (L.pend(fib, 0.050) + L.pend(L.ruido(0.003, 0.012, 0.5), 0.045))
    mor = 0.0018 + L.pend(L.ruido(0.02, 0.12, 0.9), 0.09) + 0.0008 * L.siembra(26000, 0.0021) + L.pend(L.ruido(0.003, 0.009, 0.4), 0.09)
    mor += 0.0060 * tramo(0.2, 1.9, L.ruido(0.05, 0.35, 0.9)) * np.exp(-np.maximum(s, 0) / 0.009)      # rebabas de mortero sobre el canto
    mor -= 0.004 * tramo(0.014, 0.034, s)
    h = smax(np.where(s > 0, pz, s * 0.8), mor, 0.0018)
    ve = tramo(-0.0006, 0.0010, np.where(s > 0, pz, -1) - mor)
    h += L.pend(L.ruido(0.5, 1.4, 0.8), 0.010)
    pal = lin_pal(('#65696b', 24), ('#575b5e', 22), ('#767978', 14), ('#4b4f52', 12), ('#7a7974', 10), ('#6c625e', 9), ('#84837d', 4), ('#73675a', 5))
    c = (pal[az.integers(0, len(pal), m)] * az.uniform(0.85, 1.18, (m, 1)).astype(F))[G]
    c *= (1 + 0.09 * fib + 0.08 * np.sin(lam * 4 + ox[G] * 9) + 0.05 * L.ruido(0.003, 0.01, 0.3))[..., None]
    ca = az.uniform(0, 1, m).astype(F)[G]
    ox_ = tramo(0.2, 2.0, 1.1 * np.exp(-np.maximum(s, 0) / 0.014) + 0.6 * L.ruido(0.05, 0.4, 1.1) + 1.0 * (ca > 0.86) - 0.45)
    c = mezcla(c, lin('#7d6040'), 0.55 * ox_)                      # pátina de óxido, más en los bordes
    vel = tramo(0.9, 2.2, L.ruido(0.006, 0.12, 0.8, ang=np.pi / 2, est=2.5))
    c = mezcla(c, lin('#a9a59b'), 0.35 * vel)                      # velo de cal
    cm = tono(lin('#8f8475'), L.n) * (1 + 0.08 * L.ruido(0.05, 0.4, 0.7) + 0.07 * L.ruido(0.003, 0.012, 0.3))[..., None]
    cm = mezcla(cm, lin('#7d7061'), 0.50 * tramo(0.2, 1.6, L.ruido(0.06, 0.6, 0.8)))
    c = mezcla(cm, c, ve)
    hon = np.clip((L.difumina(h, 0.008) - h) / 0.0025, 0, 1)
    c *= (1 - 0.28 * hon)[..., None]
    r = mezcla2(np.full_like(h, 0.93), 0.60 + 0.06 * fib + 0.14 * ox_, ve)
    guarda('laja', L, h, c, np.clip(r, 0.42, 1).astype(F), ver, liso=0.0018)


# ------------------------------------------------------------------------------------------------ ladrillo
def ladrillo(n, ver):
    """Ladrillo tosco de la iglesia (fotos 001 a 004, 003 y 065): hiladas de 7 cm = 4,2 de barro + 2,8 de llaga de cal, a tizón y soga."""
    L = Lienzo(2.52, n, 65)
    az = L.az
    hil = 36
    paso_h = L.lado / hil
    wy = L.ruido(0.15, 0.9, 1.1) * 0.0018 + L.ruido(0.014, 0.08, 1.1) * 0.0006
    wx = L.ruido(0.02, 0.12, 1.1) * 0.0008
    s = np.full((L.n, L.n), -0.02, F)
    ID = np.zeros((L.n, L.n), np.int32)
    k = 0
    for j in range(hil):
        x = az.uniform(0, 0.3)
        fin = x + L.lado
        largos = []
        while x < fin - 1e-6:
            largo = az.choice([0.28, 0.275, 0.285, 0.14, 0.20], p=[0.4, 0.2, 0.15, 0.17, 0.08])
            jv = az.uniform(0.004, 0.013)
            if fin - (x + largo + jv) < 0.12:
                largo = fin - x - jv
            largos.append((x, largo))
            x += largo + jv
        for x0, largo in largos:
            k += 1
            cy = (j + 0.5) * paso_h + az.normal(0, 0.0012)
            al = az.uniform(0.0375, 0.0455) / 2
            w, dx, dy = L.ventana(x0 + largo / 2, cy, largo / 2 + 0.01, 0.036)
            dx, dy = dx + wx[w], dy + wy[w] + dx * az.normal(0, 0.006)
            r0 = 0.0035
            qx, qy = np.abs(dx) - (largo / 2 - r0), np.abs(dy) - (al - r0)
            d = r0 - (np.hypot(np.maximum(qx, 0), np.maximum(qy, 0)) + np.minimum(np.maximum(qx, qy), 0))
            m = d > s[w]
            s[w] = np.where(m, d, s[w])
            ID[w] = np.where(m, k, ID[w])
    k += 1
    nuevo = az.random(k) < 0.042                                    # algunos repuestos: canto vivo y rojo
    gas = np.where(nuevo, 0.2, az.uniform(0.7, 1.5, k)).astype(F)[ID]
    # cara comida: el barro se deshace por el canto de abajo
    ero = L.ruido(0.008, 0.07, 0.8, est=1.7)
    s2 = s - 0.0012 * gas * (1 + 0.9 * ero)
    alto = (0.0105 + az.normal(0, 0.0018, k)).astype(F)[ID]
    per = 1 - np.exp(-np.maximum(s2, 0) / 0.0030)
    lad = per * alto + per * (L.pend(L.ruido(0.007, 0.05, 1.0, est=1.6), 0.075) * gas + L.pend(L.ruido(0.0025, 0.008, 0.4), 0.06))
    pica = L.ruido(0.004, 0.022, 0.5)
    lad -= per * 0.0014 * L.corte(pica, L.cuantil(pica, 0.991), 0.003) * gas
    # llaga de cal: llena, algo hundida, con rebabas que montan sobre el ladrillo
    mon = tramo(-0.4, 1.8, L.ruido(0.03, 0.30, 0.7, est=2.5))
    mor = 0.0038 + 0.0036 * mon + L.pend(L.ruido(0.014, 0.10, 1.1, est=2.6), 0.055) + 0.0007 * L.siembra(24000, 0.0020) + L.pend(L.ruido(0.0025, 0.008, 0.4), 0.07)
    lad = np.where(s2 > 0, lad, s2)
    h = smax(lad, mor, 0.0022)
    ve = tramo(-0.0006, 0.0010, lad - mor)
    h += L.pend(L.ruido(0.3, 1.2, 0.9), 0.020)
    pal = lin_pal(('#bd9a84', 24), ('#b68e7a', 22), ('#c2a693', 16), ('#ad8270', 14), ('#ab9685', 12), ('#a37a67', 8), ('#8f7263', 4))
    rojo = lin_pal(('#b06a54', 3), ('#b77660', 3), ('#a2614c', 2))
    cl = np.where(nuevo[:, None], rojo[az.integers(0, len(rojo), k)], pal[az.integers(0, len(pal), k)]) * az.uniform(0.88, 1.12, (k, 1)).astype(F)
    c = cl[ID] * (1 + 0.10 * L.ruido(0.008, 0.08, 0.7, est=1.6) + 0.07 * L.ruido(0.003, 0.012, 0.3))[..., None]
    vel = L.ruido(0.006, 0.09, 0.8) + 0.35 * L.ruido(0.2, 1.0)
    c = mezcla(c, lin('#d5cabb'), (0.46 * tramo(0.1, 1.7, vel) * np.minimum(gas, 1)))                       # velo de cal sobre el barro
    c = mezcla(c, lin('#7c5a44'), 0.30 * tramo(0.9, 2.2, L.ruido(0.01, 0.12, 0.8)))
    mo = L.ruido(0.003, 0.014, 0.4) + 0.45 * L.ruido(0.04, 0.3, 0.7)
    c = mezcla(c, lin('#ddd4c6'), 0.7 * L.corte(mo, L.cuantil(mo, 0.965), 0.0012) * np.minimum(gas, 1))        # motas de cal
    cm = tono(lin('#c8c0b4'), L.n) * (1 + 0.05 * L.ruido(0.05, 0.6, 0.7) + 0.05 * L.ruido(0.003, 0.012, 0.3))[..., None]
    cm = mezcla(cm, lin('#afa496'), 0.45 * tramo(0.3, 1.8, L.ruido(0.05, 0.6, 0.8)))
    c = mezcla(cm, c, ve)
    hon = np.clip((L.difumina(h, 0.010) - h) / 0.0035, 0, 1)
    c *= (1 - 0.30 * hon)[..., None]
    guarda('ladrillo', L, h, c, (0.93 - 0.05 * ve).astype(F), ver, liso=0.0016)


# ------------------------------------------------------------------------------------------------ teja
def teja(n, ver):
    """Teja árabe vieja (fotos 025, 032, 039 y L2-002): 12 calles de 23,5 cm y 8 hiladas vistas de 35 cm; la cumbrera queda arriba."""
    L = Lienzo(2.82, n, 7)
    az = L.az
    calles, filas = 12, 8
    p, e = L.lado / calles, L.lado / filas
    H = np.full((L.n, L.n), -1, F)
    ID = np.zeros((L.n, L.n), np.int32)
    TU, TV = np.zeros((L.n, L.n), F), np.zeros((L.n, L.n), F)
    k = 0
    largo, monte, gr = 0.45, 0.013, 0.05                           # largo de la teja, grueso, cuánto levanta cada una sobre la de abajo
    ondx = L.ruido(0.3, 1.4, 0.8) * 0.004
    borde = L.ruido(0.016, 0.12, 1.2) * 0.0020
    for tipo in (0, 1):                                            # 0 = canal (boca arriba), 1 = cobija (boca abajo)
        for c in range(calles):
            des = az.uniform(-0.05, 0.05)
            for f in range(filas):
                k += 1
                cx = (c + (0.5 if tipo else 0.0)) * p + az.normal(0, 0.006)
                pie = (f + 1) * e + des + az.normal(0, 0.010)      # canto de abajo
                g = az.normal(0, 0.022)
                r_ab, r_ar = (0.093, 0.073) if tipo else (0.082, 0.100)
                r_ab, r_ar = r_ab * az.uniform(0.95, 1.05), r_ar * az.uniform(0.95, 1.05)
                w, dx, dy = L.ventana(cx, pie - largo / 2, 0.14, largo / 2 + 0.03)
                t = (dy + borde[w]) / largo + 0.5                      # 0 arriba, 1 en el pie
                u = dx + ondx[w] + g * dy
                r = r_ar + (r_ab - r_ar) * t
                z0 = (t - 0.5) * (largo * gr) + az.normal(0, 0.0015)
                q = np.maximum(r * r - u * u, 0)
                if tipo:
                    z = np.sqrt(q) * 0.74 + z0 + 0.004
                    ok = (np.abs(u) < r) & (t > 0) & (t < 1)
                else:
                    z = 0.040 - np.sqrt(np.maximum((r * 1.15) ** 2 - u * u, 0)) * 0.62 + z0
                    ok = (np.abs(u) < r * 1.05) & (t > 0) & (t < 1)
                z = np.where(ok, z, -1)
                m = z > H[w]
                H[w] = np.where(m, z, H[w])
                ID[w] = np.where(m, k, ID[w])
                TU[w] = np.where(m, u / r, TU[w])
                TV[w] = np.where(m, t, TV[w])
    k += 1
    cob = (np.arange(k) > calles * filas)[ID]                      # ¿es cobija?
    H = np.maximum(H, -0.045)
    # tierra y musgo que rellenan la canal y el hueco entre tejas
    tie = -0.030 + 0.006 * L.ruido(0.03, 0.4, 0.8) + 0.0015 * L.siembra(9000, 0.004) + L.pend(L.ruido(0.004, 0.03, 0.6), 0.2)
    lleno = tramo(-0.002, 0.003, tie - H)
    h = smax(H, tie, 0.006)
    disp = h.copy()
    h += L.pend(L.ruido(0.016, 0.11, 1.2), 0.024) + L.pend(L.ruido(0.0028, 0.010, 0.4), 0.040)
    # líquenes: costras redondas de grises, blancas y amarillas, sobre todo en lo que asoma
    sol = tramo(-0.02, 0.05, H) * (0.5 + 0.5 * cob)
    l1 = L.ruido(0.010, 0.075, 0.7) + 0.7 * L.ruido(0.2, 1.0, 0.6)
    l2 = L.ruido(0.008, 0.05, 0.6) + 0.8 * L.ruido(0.25, 1.2, 0.6)
    li1 = L.corte(l1, L.cuantil(l1, 0.80), 0.003) * sol
    li2 = L.corte(l2, L.cuantil(l2, 0.93), 0.002) * sol
    h += 0.0003 * li1 + 0.0005 * li2
    pal = lin_pal(('#a58a6d', 18), ('#9a795c', 18), ('#b0997e', 12), ('#8c705a', 14), ('#958673', 14), ('#a67d62', 7), ('#78675a', 10), ('#af8c66', 5), ('#6c5f53', 6))
    cl = pal[az.integers(0, len(pal), k)] * az.uniform(0.82, 1.15, (k, 1)).astype(F)
    c = cl[ID] * (1 + 0.08 * L.ruido(0.03, 0.25, 0.9) + 0.05 * L.ruido(0.003, 0.015, 0.4))[..., None]
    c = mezcla(c, lin('#4f463c'), 0.48 * tramo(-0.2, 1.6, L.ruido(0.02, 0.30, 0.9) + 0.9 * (0.55 - TV)))       # pátina oscura, más arriba de cada teja
    c = mezcla(c, lin('#8d8a7e'), 0.42 * li1)
    c = mezcla(c, lin('#a09060'), 0.42 * li2)
    c *= np.where(cob, 1.0, 0.86)[..., None].astype(F)
    ct = tono(lin('#6b5a45'), L.n) * (1 + 0.14 * L.ruido(0.004, 0.05, 0.6))[..., None]
    ct = mezcla(ct, lin('#56573a'), 0.5 * tramo(0.1, 1.5, L.ruido(0.03, 0.35, 0.8)))                        # musgo seco
    c = mezcla(c, ct, lleno)
    hon = np.clip((L.difumina(h, 0.03) - h) / 0.03, 0, 1)
    c *= (1 - 0.32 * hon)[..., None]
    c = mezcla(c, (c @ np.array((0.2126, 0.7152, 0.0722), F))[..., None], 0.16) * 0.88        # polvo y años: menos naranja
    guarda('teja', L, h, c, (0.90 + 0.05 * lleno - 0.04 * li2).astype(F), ver, disp=disp, liso=0.0050)


# ------------------------------------------------------------------------------------------------ madera
def madera(n, ver):
    """Puerta vieja barnizada (fotos 064, L2-001, 032 y 030): tablas de 22 a 30 cm, veta levantada por el sol, barniz que aguanta a corros."""
    L = Lienzo(2.1, n, 31)
    az = L.az
    an = []
    while sum(an) < L.lado - 0.36:
        an.append(az.uniform(0.22, 0.30))
    an.append(L.lado - sum(an))
    x0 = np.concatenate([[0], np.cumsum(an)]).astype(F)
    X = np.broadcast_to(L.x, (L.n, L.n)) + 0.0012 * L.ruido(0.15, 1.2, 0.9, ang=np.pi / 2, est=3)
    ID = np.clip(np.searchsorted(x0, X[0], 'right') - 1, 0, len(an) - 1)
    ID = np.clip(np.searchsorted(x0, X.ravel(), 'right').reshape(X.shape) - 1, 0, len(an) - 1)
    m = len(an)
    w = np.array(an, F)[ID]
    u = X - x0[ID] - w / 2
    canto = w / 2 - np.abs(u)
    # anillos: la tabla corta el tronco cerca del corazón (picos de catedral) o lejos (veta recta)
    cen, hon, inc = az.uniform(-0.09, 0.09, m).astype(F), az.uniform(0.02, 0.10, m).astype(F), az.uniform(0.010, 0.035, m).astype(F)
    fase = az.uniform(0, 9, m).astype(F)
    y = np.broadcast_to(L.y, (L.n, L.n))
    curva = L.toma(L.ruido(0.25, 1.6, 1.2, ang=np.pi / 2, est=2.2), u + fase[ID], y + 3 * fase[ID] % L.lado)
    bam = 0.5 * np.sin(2 * np.pi * (y / L.lado) + fase[ID])
    R = np.sqrt((u - cen[ID] - 0.006 * curva) ** 2 + (hon[ID] + 0.55 * inc[ID] * bam * 3 + 0.010 * curva) ** 2)
    # nudos
    nud = np.zeros((L.n, L.n), F)
    for _ in range(11):
        i = az.integers(0, m)
        cx, cy, r = x0[i] + an[i] * az.uniform(0.25, 0.75), az.uniform(0, L.lado), az.uniform(0.006, 0.014)
        s, dx, dy = L.ventana(cx, cy, 0.10, 0.22)
        dd = np.sqrt(dx * dx + (dy * 0.55) ** 2)
        R[s] += (0.017 * np.exp(-np.square(dd / 0.035)) * np.where(ID[s] == i, 1, 0)).astype(F)
        nud[s] = np.maximum(nud[s], (1 - tramo(r * 0.8, r * 1.15, dd)) * (ID[s] == i))
    an_ = (R / 0.0036 + 0.35 * L.ruido(0.02, 0.4, 0.9, ang=np.pi / 2, est=6)) % 1
    tarde = tramo(0.35, 0.86, an_) * (1 - tramo(0.90, 1.0, an_))       # madera tardía: dura y oscura, queda en resalte
    fib = L.ruido(0.0012, 0.006, 0.3, ang=np.pi / 2, est=45)
    poro = L.ruido(0.002, 0.007, 0.3, ang=np.pi / 2, est=16)
    poro = L.corte(poro, L.cuantil(poro, 0.93), 0.0012)
    # el barniz aguanta a corros; donde falta, la madera está gris, abierta y con la veta en relieve
    bz = L.ruido(0.12, 1.0, 1.3, ang=np.pi / 2, est=7) + 0.45 * L.ruido(0.004, 0.05, 0.6, ang=np.pi / 2, est=9) - 0.4 * tarde
    gasta = tramo(-0.3, 1.9, bz)
    h = 0.00055 * tarde * (0.35 + 1.2 * gasta) + 0.00010 * fib * (0.5 + gasta) - 0.0004 * poro * (0.3 + gasta)
    raj = L.ruido(0.004, 0.03, 0.4, ang=np.pi / 2, est=70)
    raj = L.corte(raj, L.cuantil(raj, 0.9972), 0.0010)
    h -= 0.0022 * raj
    comba = az.uniform(-1.6, 1.2, m).astype(F)[ID] * 0.001
    h += comba * np.square(2 * u / w) + az.normal(0, 0.0007, m).astype(F)[ID]
    junta = 1 - tramo(0.0008, 0.0042, canto)
    h -= 0.0065 * junta
    h -= 0.0010 * nud * tramo(0.3, 0.9, L.ruido(0.003, 0.02))
    tn = az.uniform(0.86, 1.13, m).astype(F)[ID]
    clara, oscura = lin('#836350'), lin('#5e4435')
    c = mezcla(tono(clara, L.n), oscura, 0.62 * tarde + 0.16 * fib)
    c = c * tn[..., None]
    seca = mezcla(tono(lin('#9c897b'), L.n), lin('#6e594b'), 0.62 * tarde + 0.16 * fib)
    c = mezcla(c, seca, 0.34 * gasta)
    c = mezcla(c, lin('#4a2f20'), 0.26 * tramo(0.2, 2.2, L.ruido(0.10, 0.9, 1.2, ang=np.pi / 2, est=7)) * (1 - gasta))        # barniz espeso
    c = mezcla(c, lin('#3a2114'), 0.75 * nud)
    c = mezcla(c, lin('#24170f'), 0.75 * np.maximum(raj, 0.55 * poro))
    c = mezcla(c, lin('#1a120d'), 0.88 * junta)
    r = 0.46 + 0.34 * gasta + 0.06 * tarde + 0.12 * junta + 0.03 * fib
    guarda('madera', L, h, c, np.clip(r, 0.35, 0.95).astype(F), ver)


# ------------------------------------------------------------------------------------------------ chapa pintada y gunita
def escurre(L, m, largo, freno=1.0):
    """Arrastra una máscara hacia abajo (la V crece hacia abajo), perdiendo fuerza en `largo` metros: el óxido que baja de un desconchón."""
    out, k, q = m.copy(), 1, F(np.exp(-L.px / largo * freno))
    while k * L.px < largo * 3:                                    # duplicando el paso: log2 vueltas en vez de miles
        out = np.maximum(out, np.roll(out, k, 0) * q ** k)
        k *= 2
    return out


def chapa(n, ver):
    """Chapa de portón pintada a brocha y repasada más de una vez: velos verticales de la pintura, roces, polvo pegado y unos pocos saltados con el
    óxido escurrido. Clara y sin color: el tinte es la pintura (los portones salían casi negros con la chapa verde de Calle del Sol)."""
    L = Lienzo(1.9, n, 77)
    az = L.az
    abolla = L.pend(L.ruido(0.18, 0.9, 1.4), 0.010)
    piel = L.pend(L.ruido(0.0028, 0.009, 0.5), 0.030)
    brocha = L.pend(L.ruido(0.003, 0.016, 0.5, ang=np.pi / 2, est=30), 0.030) * tramo(-1.0, 1.0, L.ruido(0.2, 1.0, 0.6))
    # capas: la última mano no llegó a todas partes y su borde es un escalón de décimas
    a = L.ruido(0.010, 0.55, 1.6, ang=np.pi / 2, est=1.6)
    capa = L.corte(a, L.cuantil(a, 0.72), 0.004)
    # saltados: pocos, a corros y con el contorno anguloso; alrededor, la pintura levantada
    zona = L.ruido(0.3, 1.2, 0.6)
    s = L.ruido(0.005, 0.10, 1.25) + 0.75 * zona
    salta = L.corte(s, L.cuantil(s, 0.9965), 0.0013)
    impr = L.corte(s + 0.20 * L.ruido(0.004, 0.03, 0.8), L.cuantil(s, 0.9925), 0.0016)       # donde aún queda la imprimación
    cerca = np.minimum(L.difumina(salta, 0.004) * 2, 1) * (1 - salta)
    # roces y arañazos, casi todos tumbados: a la altura de las manos y de los parachoques
    tr, an = [], []
    for _ in range(46):
        x, y, g, l = *az.uniform(0, L.lado, 2), az.normal(0, 0.35) if az.random() < 0.7 else az.uniform(-1.5, 1.5), az.uniform(0.03, 0.30)
        tr.append([(x + np.cos(g + 0.05 * k) * l * k / 4, y + np.sin(g + 0.05 * k) * l * k / 4) for k in range(5)])
        an.append(az.choice([0.0010, 0.0010, 0.0020]))
    roce = L.lineas(tr, an) * tramo(-0.6, 0.9, L.ruido(0.01, 0.08, 0.5))
    ox = np.clip(salta * tramo(-1.4, 0.4, L.ruido(0.004, 0.05, 0.8)) + 0.5 * cerca, 0, 1)
    baja = escurre(L, L.difumina(ox, 0.0016), 0.11) * tramo(-0.8, 1.2, L.ruido(0.003, 0.03, 0.6, ang=np.pi / 2, est=14))
    baja = np.clip(L.difumina(baja, 0.0012), 0, 1) * (1 - salta)
    h = abolla + piel + brocha + 0.00012 * capa - 0.00030 * salta + 0.00016 * cerca - 0.00006 * roce
    h = h + L.pend(L.ruido(0.0022, 0.012, 0.6), 0.16) * salta
    c = tono((0.800, 0.800, 0.790), L.n)
    c *= (1 + 0.045 * L.ruido(0.25, 1.3, 0.8) + 0.018 * L.ruido(0.003, 0.03, 0.6, ang=np.pi / 2, est=20) + 0.012 * L.ruido(0.003, 0.02, 0.4))[..., None]
    c = mezcla(c, (0.88, 0.88, 0.87), 0.55 * capa)
    c = mezcla(c, (0.62, 0.585, 0.53), 0.30 * tramo(0.0, 2.2, L.ruido(0.02, 0.35, 0.9, ang=np.pi / 2, est=5) + 0.6 * zona))      # polvo que la lluvia reparte en vertical
    mota = L.siembra(700, 0.0022, 0.6)
    c = mezcla(c, (0.52, 0.46, 0.39), 0.35 * tramo(0.35, 0.9, mota))
    c = mezcla(c, (0.93, 0.92, 0.90), 0.55 * roce)
    c = mezcla(c, (0.60, 0.42, 0.28), 0.62 * baja)
    c = mezcla(c, (0.50, 0.27, 0.19), 0.85 * impr)
    orin = tono((0.215, 0.105, 0.055), L.n) * (1 + 0.32 * L.ruido(0.003, 0.03, 0.7))[..., None]
    c = mezcla(c, orin, salta)
    r = 0.50 + 0.09 * tramo(-1, 1.5, L.ruido(0.1, 0.9, 0.7)) + 0.03 * L.ruido(0.004, 0.03, 0.5) + 0.36 * salta + 0.22 * baja + 0.10 * tramo(0, 2.2, zona) - 0.05 * capa
    guarda('chapa', L, h, c, np.clip(r, 0.32, 0.97).astype(F), ver)


def gunita(n, ver):
    """Hormigón proyectado del muro de la carretera (fotos 040 y 055): pardo y áspero, con el árido asomando y coqueras, y encima lenguas claras
    de la última pasada, tendidas en diagonal, que se han ido cayendo a escamas y dejan un canto que da sombra."""
    L = Lienzo(3.3, n, 93)
    az = L.az
    onda = L.pend(L.ruido(0.5, 1.6, 1.0), 0.085)
    bulto = L.pend(L.ruido(0.06, 0.40, 1.1), 0.12)
    aspero = L.pend(L.ruido(0.010, 0.05, 0.8), 0.17) + L.pend(L.ruido(0.0045, 0.014, 0.7), 0.09)
    ar1, ar2 = L.siembra(3600, 0.0065, 0.7), L.siembra(900, 0.0110, 0.7)
    carga = tramo(-1.2, 1.4, L.ruido(0.10, 0.9, 0.7))
    # el rebote: pellas montadas unas sobre otras, con el canto hacia abajo
    d = int(0.006 / L.px)
    pella = np.clip(ar2 - 0.5 * np.roll(ar2, (-d, d), (0, 1)), 0, 1)
    h = 0.0042 * ar1 * (0.35 + 0.8 * carga) + 0.0080 * pella + bulto + aspero * (0.6 + 0.6 * carga)
    coq = L.ruido(0.010, 0.055, 0.9) + 0.5 * L.ruido(0.3, 1.2, 0.6)
    coq = L.corte(coq, L.cuantil(coq, 0.9945), 0.0045)
    h -= 0.009 * coq
    # lenguas: un campo estirado en diagonal cortado a dos alturas; el borde de abajo, vivo, y el de arriba, tendido
    u = L.ruido(0.022, 0.55, 1.25, ang=-0.42, est=4.0)
    vx, vy = 0.05 * L.ruido(0.7, 1.7, 1.2) + 0.006 * L.ruido(0.03, 0.2, 1.0), 0.05 * L.ruido(0.7, 1.7, 1.2) + 0.006 * L.ruido(0.03, 0.2, 1.0)
    u = L.toma(u, L.x + vx, L.y + vy)                              # sin esto iban todas al mismo hilo, como peinadas
    u = u + 0.55 * L.ruido(0.25, 1.3, 0.6) + 0.12 * L.ruido(0.006, 0.05, 0.8)
    t1 = L.cuantil(u, 0.80)
    len1 = L.corte(u, t1, 0.0035)
    len2 = L.corte(u, L.cuantil(u, 0.925), 0.004)
    sube = tramo(0, 1.1, (u - t1) / max(1e-3, float(u.std())))
    liso = L.pend(L.ruido(0.010, 0.09, 1.0), 0.055) + 0.0010 * ar1
    h = h * (1 - 0.72 * len1) + len1 * (0.0055 + 0.0050 * sube + liso) + 0.0020 * len2
    tr, an = [], []
    for k in range(9):
        q = L.grieta(*az.uniform(0, L.lado, 2), az.normal(1.2, 0.5), az.uniform(0.4, 1.6) if k < 4 else az.uniform(0.1, 0.4), vaiven=0.6, ramas=0.03)
        tr += q
        an += [az.choice([0.0016, 0.0026])] * len(q)
    fis = np.minimum(L.difumina(np.clip(L.lineas(tr, an), 0, 1), 0.0009) * 1.5, 1)
    h -= 0.005 * fis
    borde = np.clip(L.difumina(len1, 0.006) - len1, 0, 1) * 2                               # al pie del canto se junta polvo y sombra
    fino = L.difumina(h, 0.014)
    rel = np.clip((h - fino) / 0.0035, -1, 1)
    c = tono((0.430, 0.350, 0.262), L.n)
    c *= (1 + 0.10 * L.ruido(0.25, 1.6, 0.8) + 0.05 * L.ruido(0.004, 0.03, 0.5))[..., None]
    c = mezcla(c, (0.385, 0.352, 0.312), 0.55 * tramo(-0.2, 1.7, L.ruido(0.15, 1.2, 0.9)))      # corros grises, del cemento limpio
    c = mezcla(c, (0.560, 0.400, 0.245), 0.45 * tramo(0.1, 2.0, L.ruido(0.12, 1.2, 0.9)))       # y anaranjados, de la tierra que escurre
    pal = lin_pal(('#8a7a66', 3), ('#6d6358', 3), ('#a39480', 2), ('#5a5049', 2))
    gr = L.siembra(3600, 0.0052, 0.8)
    pz = pal[(np.floor(hash1((L.x // 0.011) * 131 + (L.y // 0.011)) * len(pal))).astype(int) % len(pal)]
    c = mezcla(c, pz, 0.40 * tramo(0.45, 0.8, gr))
    cl = tono((0.755, 0.655, 0.515), L.n) * (1 + 0.05 * L.ruido(0.03, 0.4, 0.8) + 0.03 * L.ruido(0.004, 0.02, 0.4))[..., None]
    c = mezcla(c, cl, len1 * (0.55 + 0.45 * tramo(0, 0.7, sube)) * tramo(-1.6, 0.2, L.ruido(0.05, 0.5, 0.7)))
    c *= (1 + 0.16 * np.clip(rel, 0, 1) + 0.42 * np.clip(rel, -1, 0))[..., None]
    c = mezcla(c, (0.235, 0.180, 0.130), np.clip(0.55 * borde * (1 - len1) + 0.75 * coq + 0.8 * fis, 0, 0.9))
    chor = L.ruido(0.02, 0.16, 0.8, ang=np.pi / 2, est=9)
    c = mezcla(c, (0.26, 0.225, 0.185), 0.28 * tramo(0.8, 2.6, chor))
    guarda('gunita', L, h + onda, c, (0.95 - 0.04 * len1).astype(F), ver, disp=h, liso=0.0022, suave=0.0026)


HACE = dict(chapa=chapa, gunita=gunita, cal=cal, cal_vieja=cal_vieja, mamposteria_cal=mamposteria_cal, zocalo=zocalo, laja=laja, esquisto=esquisto,
            ladrillo=ladrillo, teja=teja, madera=madera)


def main():
    a = sys.argv[1:]
    ver = a[a.index('--ver') + 1] if '--ver' in a else None
    n = int(a[a.index('--n') + 1]) if '--n' in a else 4096
    quien = a[0].split(',') if a and not a[0].startswith('--') else list(HACE)
    for q in quien:
        HACE[q](n, ver)


if __name__ == '__main__':
    main()
