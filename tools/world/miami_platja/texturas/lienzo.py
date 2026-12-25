"""Herramientas comunes de las texturas propias de la costa (suelos.py y muros.py).

Un `Lienzo` es un cuadrado periódico de `lado` metros a n × n píxeles. Todo se modela en METROS: un campo de alturas del que salen la
normal, la oclusión y la altura del parallax; el color sale de las mismas máscaras que el relieve (la mugre está en la junta porque la
junta existe). x crece a la derecha e y hacia abajo, como la imagen y como la V del glTF.

`guarda()` deja las tres imágenes sin pérdidas en FUENTE; procesa.py las comprime y escribe la ficha que lee el juego.
"""
import json
import os

import numpy as np
from PIL import Image

F = np.float32
TAU = 2 * np.pi
TALLER = os.path.expanduser('~/.local/share/battledebarrio-taller/miami/corte')
FUENTE = os.environ.get('MP_TEX_FUENTE', os.path.join(TALLER, 'texturas', 'fuente'))
LUMA = np.array([0.2126, 0.7152, 0.0722], F)


# ------------------------------------------------------------------------------------------------ curvas y color
def paso(a, b, x):
    """smoothstep de a a b (a puede ser mayor que b)"""
    t = np.clip((x - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


def mezcla(a, b, m):
    a, b, m = np.asarray(a, F), np.asarray(b, F), np.asarray(m, F)
    if m.ndim == 2 and (a.ndim in (1, 3) or b.ndim in (1, 3)):
        m = m[..., None]
    return a + (b - a) * m


def smax(a, b, k):
    """máximo suavizado: redondea la arista k metros"""
    d = np.maximum(k - np.abs(a - b), 0) / k
    return np.maximum(a, b) + d * d * k * 0.25


def smin(a, b, k):
    return -smax(-a, -b, k)


def lin(s):
    """'#rrggbb' → lineal"""
    c = np.array([int(s[i:i + 2], 16) for i in (1, 3, 5)], F) / 255
    return np.where(c <= 0.04045, c / 12.92, ((c + 0.055) / 1.055) ** 2.4).astype(F)


def srgb(c):
    c = np.clip(c, 0, 1)
    return np.where(c <= 0.0031308, c * 12.92, 1.055 * np.power(np.maximum(c, 1e-9), 1 / 2.4) - 0.055)


def reduce(a, n):
    k = a.shape[0] // n
    if k <= 1:
        return a
    return a.reshape((n, k, n, k) + a.shape[2:]).mean((1, 3))


# ------------------------------------------------------------------------------------------------ lienzo
class Lienzo:
    def __init__(self, lado, n, semilla):
        self.lado, self.n, self.px = float(lado), n, lado / n
        self.az = np.random.default_rng(semilla)
        k = np.fft.fftfreq(n, 1 / n).astype(F)
        self.ky, self.kx = k[:, None], np.arange(n // 2 + 1, dtype=F)[None, :]
        c = ((np.arange(n) + 0.5) * self.px).astype(F)
        self.x, self.y = c[None, :], c[:, None]

    def cero(self, v=0.0):
        return np.full((self.n, self.n), v, F)

    # ---- ruido y filtros
    def ruido(self, lmin, lmax, beta=1.0, ang=0.0, est=1.0):
        """Ruido de banda (longitudes de onda en metros), media 0 y desviación 1. est > 1 lo estira a lo largo de `ang` (0 = horizontal,
        pi/2 = vertical). beta: cuánto pesa lo grande frente a lo pequeño."""
        ca, sa = np.cos(ang), np.sin(ang)
        a, b = self.kx * ca + self.ky * sa, -self.kx * sa + self.ky * ca
        k = np.sqrt((a * est) ** 2 + b ** 2)
        k[0, 0] = 1
        f = np.log2(np.maximum(k, 1e-3) / F(self.lado))
        lo, hi = np.log2(1 / lmax), np.log2(1 / lmin)
        g = np.exp(-np.square(np.maximum(lo - f, 0) / 0.35) - np.square(np.maximum(f - hi, 0) / 0.35)) * np.exp2(-beta * (f - lo))
        g[0, 0] = 0
        g[g < 1e-5] = 0
        s = (self.az.standard_normal(k.shape, dtype=F) + 1j * self.az.standard_normal(k.shape, dtype=F)).astype(np.complex64)
        r = np.fft.irfft2(s * g, s=(self.n, self.n)).astype(F)
        return (r - r.mean()) / r.std()

    def difumina(self, a, s, sy=None):
        """Desenfoque gaussiano periódico, s en metros (sy: distinto en vertical)."""
        q = (TAU / self.lado) ** 2 * 0.5
        sy = s if sy is None else sy
        return np.fft.irfft2(np.fft.rfft2(a) * np.exp(-q * ((self.kx * s) ** 2 + (self.ky * sy) ** 2)), s=a.shape).astype(F)

    def rango(self, a):
        """a → percentil 0..1 (un umbral es entonces una fracción de superficie)"""
        q = np.quantile(a[::4, ::4], np.linspace(0, 1, 513))
        return np.interp(a, q, np.linspace(0, 1, 513)).astype(F)

    def grad(self, h):
        return (np.roll(h, -1, 1) - np.roll(h, 1, 1)) / (2 * self.px), (np.roll(h, -1, 0) - np.roll(h, 1, 0)) / (2 * self.px)

    def corte(self, a, t, ancho):
        """0/1 donde a > t con un borde de `ancho` metros, igual de nítido en todas partes"""
        gx, gy = self.grad(a)
        return paso(0, 1, (a - t) / ((np.sqrt(gx * gx + gy * gy) + 1e-3) * ancho) + 0.5)

    def toma(self, img, X, Y):
        """muestra bilineal periódica de img en metros"""
        n = self.n
        fx, fy = np.asarray(X) / self.px - 0.5, np.asarray(Y) / self.px - 0.5
        ix, iy = np.floor(fx).astype(np.int32), np.floor(fy).astype(np.int32)
        fx, fy = (fx - ix).astype(F), (fy - iy).astype(F)
        a, b, c, d = ix % n, iy % n, (ix + 1) % n, (iy + 1) % n
        return ((img[b, a] * (1 - fx) + img[b, c] * fx) * (1 - fy) + (img[d, a] * (1 - fx) + img[d, c] * fx) * fy).astype(F)

    def ventana(self, x, y, rx, ry=None):
        """recorte periódico centrado en (x, y): índices y coordenadas locales (metros)"""
        ry = rx if ry is None else ry
        n, px = self.n, self.px
        i = np.arange(int(np.floor((x - rx) / px)), int(np.ceil((x + rx) / px)) + 1)[:n]
        j = np.arange(int(np.floor((y - ry) / px)), int(np.ceil((y + ry) / px)) + 1)[:n]
        X, Y = np.meshgrid(((i + 0.5) * px - x).astype(F), ((j + 0.5) * px - y).astype(F))
        return np.ix_(j % n, i % n), X, Y

    # ---- piedras y granos
    def granos(self, x, y, a, b, ang, alto, base=0.0, caras=0, romo=2.0, mella=0.25):
        """Miles de piedras sueltas con z-buffer. x, y, a ≥ b (semiejes), ang: arrays en metros. caras > 0: polígono de cantos vivos
        (machaqueo); 0: canto rodado. romo: exponente del perfil (2 = redondo, 6 = meseta). Devuelve Z (metros, −1 donde no hay),
        ID (−1 donde no hay) y Q (0 centro … 1 borde)."""
        n, px, az = self.n, self.px, self.az
        k_ = len(x)
        alto, base = np.broadcast_to(np.asarray(alto, F), k_), np.broadcast_to(np.asarray(base, F), k_)
        Z, ID, Q = np.full(n * n, -1.0, F), np.full(n * n, -1, np.int32), np.ones(n * n, F)
        s = np.ceil(np.maximum(a, b) / px).astype(int) + 1
        if caras:
            tj = (np.arange(caras)[None] + az.uniform(-0.3, 0.3, (k_, caras))) * TAU / caras
            nx, ny = np.cos(tj).astype(F), np.sin(tj).astype(F)
            rj = (np.hypot(a[:, None] * nx, b[:, None] * ny) * az.uniform(1 - mella, 1.0, (k_, caras))).astype(F)
        for q_ in np.unique(s):
            todos = np.flatnonzero(s == q_)
            w = 2 * q_ + 1
            lote = max(1, int(6e6 / (w * w * max(caras, 1))))
            k = np.arange(-q_, q_ + 1)
            for c0 in range(0, len(todos), lote):
                p = todos[c0:c0 + lote]
                ix, iy = np.floor(x[p] / px).astype(int), np.floor(y[p] / px).astype(int)
                dx = ((ix[:, None] + k + 0.5) * px - x[p][:, None]).astype(F)[:, None, :]
                dy = ((iy[:, None] + k + 0.5) * px - y[p][:, None]).astype(F)[:, :, None]
                ca, sa = np.cos(ang[p]).astype(F)[:, None, None], np.sin(ang[p]).astype(F)[:, None, None]
                u, v = dx * ca + dy * sa, -dx * sa + dy * ca
                if caras:
                    q = np.max((u[..., None] * nx[p][:, None, None] + v[..., None] * ny[p][:, None, None]) / rj[p][:, None, None], -1)
                else:
                    q = np.sqrt((u / a[p].astype(F)[:, None, None]) ** 2 + (v / b[p].astype(F)[:, None, None]) ** 2)
                m = q < 1
                z = base[p][:, None, None] + alto[p][:, None, None] * np.power(np.maximum(1 - np.power(np.clip(q, 0, 1), romo), 0), 1 / 2.0)
                idx = (((iy[:, None] + k) % n)[:, :, None] * n + ((ix[:, None] + k) % n)[:, None, :])
                idx = np.broadcast_to(idx, q.shape)[m]
                zz, qq, pp = z[m].astype(F), q[m], np.broadcast_to(p[:, None, None], q.shape)[m]
                np.maximum.at(Z, idx, zz)
                g = zz >= Z[idx]
                ID[idx[g]], Q[idx[g]] = pp[g], np.maximum(qq[g], 0)
        r = (n, n)
        return Z.reshape(r), ID.reshape(r), Q.reshape(r)

    def reparto(self, sep, holgura=0.42):
        """puntos bien repartidos, uno por celda de `sep` metros con vaivén"""
        m = max(1, int(round(self.lado / sep)))
        c = self.lado / m
        j, i = np.meshgrid(np.arange(m), np.arange(m), indexing='ij')
        x = (i + 0.5 + (j % 2) * 0.5 + self.az.uniform(-holgura, holgura, (m, m))) * c
        y = (j + 0.5 + self.az.uniform(-holgura, holgura, (m, m))) * c
        o = self.az.permutation(m * m)
        return (x.ravel() % self.lado)[o], (y.ravel() % self.lado)[o]

    # ---- grietas y trazos
    def camino(self, x, y, ang, largo, vaiven=0.5, paso_m=0.004, ramas=0.0, prof=0):
        """Fisura que anda a golpes cortos con rumbo medio `ang` y a veces se bifurca. Lista de (x[], y[], grosor[] 0..1)."""
        az, a, m = self.az, ang, 0.0
        n = max(3, int(largo / paso_m))
        P, out = np.zeros((n, 2)), []
        for i in range(n):
            m = 0.86 * m + az.normal(0, vaiven) * 0.35
            if az.random() < 0.02:
                m += az.choice([-1, 1]) * az.uniform(0.3, 0.9)
            a = ang + m
            x, y = x + np.cos(a) * paso_m, y + np.sin(a) * paso_m
            P[i] = x, y
            if prof < 2 and az.random() < ramas * paso_m:
                out += self.camino(x, y, a + az.choice([-1, 1]) * az.uniform(0.6, 1.4), largo * az.uniform(0.15, 0.45), vaiven, paso_m, ramas, prof + 1)
        t = np.linspace(0, 1, n)
        g = (0.55 ** prof) * np.minimum(1, np.minimum(t * 7 + (0.25 if prof == 0 else 1), (1 - t) * 3 + 0.12))
        return [(P[:, 0], P[:, 1], g)] + out

    def distancia(self, caminos, ancho, tope):
        """Distancia con signo (metros) al borde de los caminos: < 0 dentro. ancho = semiancho donde el grosor es 1. Tope exterior."""
        D = self.cero(tope)
        for xs, ys, g in caminos:
            w = ancho * np.asarray(g)
            for i in range(len(xs) - 1):
                x0, y0, x1, y1 = xs[i], ys[i], xs[i + 1], ys[i + 1]
                l2 = (x1 - x0) ** 2 + (y1 - y0) ** 2 + 1e-12
                ix, X, Y = self.ventana((x0 + x1) / 2, (y0 + y1) / 2, tope + ancho + np.sqrt(l2) / 2)
                X, Y = X + (x1 - x0) / 2, Y + (y1 - y0) / 2
                t = np.clip((X * (x1 - x0) + Y * (y1 - y0)) / l2, 0, 1)
                d = np.hypot(X - t * (x1 - x0), Y - t * (y1 - y0)) - (w[i] + (w[i + 1] - w[i]) * t)
                D[ix] = np.minimum(D[ix], d)
        return D

    # ---- piezas en trama
    def trama(self, nu, nv, desfase=0.0, girar=0.0, mover=0.0):
        """Piezas rectangulares en trama. desfase: fracción de pieza que se corre cada hilada impar. Devuelve id, U, V (metros desde el
        centro de la pieza, ya con su giro y su descuadre) y B (metros hasta el borde nominal de la pieza)."""
        w, a = self.lado / nu, self.lado / nv
        j = np.floor(self.y / a).astype(np.int32)
        X = self.x - (j % 2) * desfase * w
        i = np.floor(X / w).astype(np.int32)
        U, V = X - (i + 0.5) * w, np.broadcast_to(self.y - (j + 0.5) * a, (self.n, self.n))
        q = (j % nv) * nu + i % nu
        k = nu * nv
        B = np.minimum(w / 2 - np.abs(U), a / 2 - np.abs(V))
        if girar or mover:
            t, dx, dy = self.az.normal(0, girar, k), self.az.normal(0, mover, k), self.az.normal(0, mover, k)
            U, V = U - dx[q] + V * t[q], V - dy[q] - U * t[q]
            B = np.minimum(w / 2 - np.abs(U), a / 2 - np.abs(V))
        return q, U.astype(F), V.astype(F), B.astype(F)

    def por_pieza(self, q, campo, k):
        """cada pieza lee otro trozo del campo (y a veces del revés): nada continúa de una a la siguiente"""
        n = self.n
        ox, oy = self.az.integers(0, n, k), self.az.integers(0, n, k)
        s = self.az.choice([-1, 1], (k, 2))
        i, j = np.arange(n)[None, :], np.arange(n)[:, None]
        return campo[(j * s[q, 1] + oy[q]) % n, (i * s[q, 0] + ox[q]) % n]

    # ---- mampuestos
    def empaqueta(self, medidas, junta, giro, intentos=260, cel=0.006):
        """Coloca elipses (semiejes a ≥ b) de mayor a menor sin que se pisen. [n, 5] = x, y, a, b, ángulo."""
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
                den = (np.abs(uu) / (a + junta / 2)) ** 2.6 + (np.abs(vv) / (b + junta / 2)) ** 2.6 < 1
                s = np.ix_((iy + k) % m, (ix + k) % m)
                if (ocup[s] & den).any():
                    continue
                ocup[s] |= den
                out.append(((ix + 0.5) * c, (iy + 0.5) * c, a, b, t))
                break
        return np.array(out, F)

    def reparte(self, P, exp=2.8, alcance=1.9, wx=0, wy=0):
        """F1 y F2 (metros fuera del borde de la pieza más cercana y de la segunda), id y coordenadas locales U, V."""
        n = self.n
        F1, F2, ID = self.cero(9), self.cero(9), np.zeros((n, n), np.int32)
        U, V = self.cero(), self.cero()
        wx, wy = np.broadcast_to(np.asarray(wx, F), (n, n)), np.broadcast_to(np.asarray(wy, F), (n, n))
        for i, (cx, cy, a, b, t) in enumerate(P):
            s, dx, dy = self.ventana(cx, cy, a * alcance + 0.03)
            dx, dy = dx + wx[s], dy + wy[s]
            u, v = dx * np.cos(t) + dy * np.sin(t), -dx * np.sin(t) + dy * np.cos(t)
            q = ((np.abs(u) / a) ** exp + (np.abs(v) / b) ** exp) ** (1 / exp)
            d = np.where(q > 1e-3, np.sqrt(u * u + v * v) * (1 - 1 / np.maximum(q, 1e-3)), -b)
            f1, f2 = F1[s], F2[s]
            g = d < f1
            F2[s] = np.where(g, f1, np.minimum(f2, d))
            F1[s] = np.where(g, d, f1)
            for A, w in ((ID, i), (U, u), (V, v)):
                A[s] = np.where(g, w, A[s])
        return F1, F2, ID, U, V


def oclusion(h, px, dirs=16, lejos=0.10):
    """Cielo visible desde cada punto del relieve (horizonte en varios rumbos, peso coseno): 1 = nada lo tapa."""
    pasos, d = [], 1.0
    while d * px <= lejos and d < h.shape[0] / 2:
        pasos.append(d)
        d *= 1.5
    ac = np.zeros_like(h)
    for i in range(dirs):
        t = TAU * (i + 0.5) / dirs
        hz = np.zeros_like(h)
        for r in pasos:
            ox, oy = int(round(np.cos(t) * r)), int(round(np.sin(t) * r))
            if ox or oy:
                hz = np.maximum(hz, (np.roll(h, (-oy, -ox), (0, 1)) - h) / (np.hypot(ox, oy) * px))
        ac += 1 / (1 + hz * hz)
    return ac / dirs


u8 = lambda a: (np.clip(a, 0, 1) * 255 + 0.5).astype(np.uint8)


# Revelado final del color, ajustado mirando cada material en el motor al sol: (luminancia media, contraste, viraje por canal). Los que
# se tiñen con COLOR_0 (enfoscado, azulejo, metal pintado, lona) no están: son neutros y claros a propósito.
TONOS = {
    'mp_asfalto_viejo': (0.138, 1.12, (0.975, 1.0, 1.045)),
    'mp_asfalto_parche': (0.074, 1.05, (1.0, 1.0, 1.0)),
    'mp_rojo': (0.130, 1.0, (0.96, 1.0, 1.02)),
    'mp_losa': (0.262, 1.18, (0.985, 1.0, 1.02)),
    'mp_panot': (0.212, 1.12, (0.975, 1.0, 1.045)),
    'mp_rosada': (0.232, 1.08, (1.0, 1.0, 1.0)),
    'mp_bordillo': (0.218, 1.08, (0.985, 1.0, 1.02)),
    'mp_tierra': (0.285, 1.0, (1.0, 1.0, 1.0)),
    'mp_cesped': (0.150, 1.0, (1.0, 1.0, 1.0)),
    'mp_hormigon': (0.255, 1.0, (1.0, 1.0, 1.0)),
    'mp_ladrillo': (0.172, 1.0, (1.0, 1.0, 1.0)),
    'mp_piedra': (0.262, 1.08, (1.0, 1.0, 1.0)),
    'mp_terrazo': (0.345, 1.05, (1.0, 1.0, 1.0)),
    'mp_madera': (0.150, 1.05, (1.0, 1.0, 1.0)),
}


def revela(c, lum, gamma, viraje):
    m = c.mean((0, 1))
    c = m * np.power(np.maximum(c, 1e-4) / m, gamma) * np.asarray(viraje, F)
    return np.clip(c * (lum / float((c @ LUMA).mean())), 0, 1).astype(F)


def guarda(mat, L, res, h, col, rug, disp=None, metal=None, alfa=None, tercero=None, suave=0.35, liso=0.0, cielo=0.05, capa=None):
    """h en metros, col lineal, rug 0..1.
    disp   altura para el parallax si no conviene h (la onda grande va en la normal: en el parallax solo gasta profundidad)
    liso   desenfoque (m) de esa altura, para que el parallax no deshilache los cantos
    metal  si se da, el tercer canal del ORM es metal en vez de altura; `tercero`: valor 0..1 ya hecho para ese canal
    suave  desenfoque de la normal en píxeles de salida: el grano que no cabe lo pone la textura de detalle"""
    disp = h if disp is None else disp
    px = L.lado / res
    h2 = reduce(L.difumina(h, suave * px) if suave else h, res)
    c2, r2 = reduce(np.clip(col, 0, 1), res), reduce(np.broadcast_to(rug, h.shape), res)
    if mat in TONOS:
        c2 = revela(c2, *TONOS[mat])
    gx, gy = (np.roll(h2, -1, 1) - np.roll(h2, 1, 1)) / (2 * px), (np.roll(h2, -1, 0) - np.roll(h2, 1, 0)) / (2 * px)
    nor = np.stack([-gx, gy, np.ones_like(gx)], -1)
    nor /= np.linalg.norm(nor, axis=-1, keepdims=True)
    ao = oclusion(reduce(h, res), px, lejos=cielo)
    d2 = reduce(L.difumina(disp, liso) if liso else disp, res)
    lo, hi = np.percentile(d2[::2, ::2], [0.4, 99.6])
    b = reduce(metal, res) if metal is not None else (reduce(tercero, res) if tercero is not None else (d2 - lo) / max(hi - lo, 1e-9))
    os.makedirs(FUENTE, exist_ok=True)
    f = lambda k: os.path.join(FUENTE, f'{mat}_{k}.png')
    diff = u8(srgb(c2))
    if alfa is not None:
        diff = np.concatenate([diff, u8(reduce(alfa, res))[..., None]], -1)
    for k, im in (('diff', diff), ('nor', u8(nor * 0.5 + 0.5)), ('orm', u8(np.stack([ao, r2, b], -1)))):
        Image.fromarray(im).save(f(k) + '.tmp~', 'PNG', compress_level=2)
        os.replace(f(k) + '.tmp~', f(k))
    lum = c2 @ LUMA
    info = dict(lado=L.lado, res=res, relieve_mm=round(1000 * float(hi - lo), 2), media=[round(float(v), 4) for v in c2.mean((0, 1))],
                lum=round(float(lum.mean()), 4), lum_p2_p98=[round(float(v), 3) for v in np.percentile(lum, [2, 98])],
                rug=round(float(r2.mean()), 3), pendiente=round(float(np.sqrt((gx * gx + gy * gy).mean())), 3), ao=round(float(ao.mean()), 3),
                ormB='metal' if metal is not None else 'height', alfa=alfa is not None)
    with open(f('info')[:-4] + '.json', 'w') as fh:
        json.dump(info, fh, indent=1)
    print(f"{mat}: {info}", flush=True)


def principal(todo, doc):
    """línea de órdenes común: suelos.py [mat …] [--rapido]   (--rapido: sin supermuestreo, para probar)"""
    import sys
    import time
    a = [v for v in sys.argv[1:] if not v.startswith('--')]
    k = 1 if '--rapido' in sys.argv else 2
    malos = [v for v in a if v not in todo]
    if malos:
        sys.exit(f'{doc}\nno conozco: {malos}; hay: {" ".join(todo)}')
    for v in a or todo:
        t = time.time()
        todo[v](k)
        print(f'  {v}: {time.time() - t:.0f} s', flush=True)
