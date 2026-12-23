#!/usr/bin/env python3
"""Suelos de Albanchez (originales, hechos por script): adoquín en forma de cerradura, canto rodado, travertino,
hormigón, cemento, tierra de esquisto y piedra seca de bancal.

    nice -n 10 python3 -P tools/world/albanchez/texturas/suelos.py [adoquin canto losa …] [--n 4096]
    python3 -P tools/world/process_textures.py --force --only alb_adoquin,alb_canto

Ojo con --only: compara por prefijo, y una coma al final (o un hueco entre comas) vale por «todos los materiales».

Cada material es un campo de alturas en METROS modelado pieza a pieza (contorno, bisel, inclinación, desconchones,
grano) del que salen la normal, la oclusión y el desplazamiento; el color se decide con la misma información (polvo en
lo hondo, pulido en lo alto). Todo es periódico. Salida: tools/world/_cache/tex4k/<src>/<src>_{diff,nor_gl,arm,disp}_4k.jpg
e info.json con la profundidad real del relieve (el `pom` de matlib_alb_suelos.py es algo menor, a propósito).

Medidas tomadas de las fotos (docs/maps/albanchez/MATERIALES.md): son referencia visual, ninguna foto entra en la textura.
"""
import json
import os
import sys
import time

import numpy as np
from PIL import Image

AQUI = os.path.dirname(os.path.abspath(__file__))
MUNDO = os.path.abspath(os.path.join(AQUI, '..', '..'))
SALIDA = os.path.join(MUNDO, '_cache', 'tex4k')
N = 4096
F = np.float32
TAU = 2 * np.pi
SUAVE = 0.62          # píxeles a 2048


# ------------------------------------------------------------------------------------------------ utilidades
def lin2srgb(c):
    c = np.clip(c, 0, 1)
    return np.where(c <= 0.0031308, c * 12.92, 1.055 * np.power(c, 1 / 2.4) - 0.055)


def paso(a, b, x):
    """smoothstep"""
    t = np.clip((x - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


def mezcla(a, b, t):
    if np.ndim(a) == 1 or np.ndim(b) == 1 or (np.ndim(a) == 3 or np.ndim(b) == 3):
        t = np.asarray(t)[..., None]
    return a + (b - a) * t


def smax(a, b, k):
    """máximo suavizado (redondea la arista k metros)"""
    h = np.clip(0.5 + 0.5 * (a - b) / k, 0, 1)
    return b + (a - b) * h + k * h * (1 - h)


class Lienzo:
    """Tesela cuadrada de `T` metros y n píxeles por lado, periódica."""

    def __init__(self, T, semilla, n=None):
        self.T, self.n = T, n or N
        self.px = T / self.n                       # metros por píxel
        self.rng = np.random.default_rng(semilla)
        fy = np.fft.fftfreq(self.n, self.px).astype(F)[:, None]
        fx = np.fft.rfftfreq(self.n, self.px).astype(F)[None, :]
        self.fx, self.fy = fx, fy                  # ciclos por metro

    def ruido(self, lmin, lmax, beta=2.0, eje=None, estira=1.0):
        """Ruido espectral periódico de media 0 y desviación 1 con longitudes de onda entre lmin y lmax (metros).
        beta: caída 1/f^beta (0 blanco … 3 suave). eje (radianes) y estira: vetas alargadas `estira` veces en esa dirección."""
        w = self.rng.standard_normal((self.n, self.n), dtype=F)
        fx, fy = self.fx, self.fy
        if eje is not None:
            c, s = np.cos(eje), np.sin(eje)
            u, v = fx * c + fy * s, -fx * s + fy * c
            k = np.sqrt((u * estira) ** 2 + v ** 2)
        else:
            k = np.sqrt(fx ** 2 + fy ** 2)
        k = np.maximum(k, 1e-6)
        a = k ** (-beta / 2) * np.exp(-(k * lmin) ** 2 * 0.7) * (1 - np.exp(-(k * lmax) ** 2 * 1.4))
        a[0, 0] = 0
        f = np.fft.irfft2(np.fft.rfft2(w) * a, s=w.shape).astype(F)
        return (f - f.mean()) / (f.std() + 1e-12)

    def borroso(self, a, s):
        """gaussiana periódica de sigma s metros"""
        g = np.exp(-2 * (np.pi * s) ** 2 * (self.fx ** 2 + self.fy ** 2)).astype(F)
        return np.fft.irfft2(np.fft.rfft2(a.astype(F)) * g, s=a.shape).astype(F)

    def rango(self, a):
        """a → percentil [0, 1] (umbral = fracción de superficie)"""
        m = a[::4, ::4].ravel()
        q = np.quantile(m, np.linspace(0, 1, 513))
        return np.interp(a, q, np.linspace(0, 1, 513)).astype(F)

    def ventana(self, x, y, rx, ry=None):
        """Recorte periódico centrado en (x, y) metros: índices para leer/escribir y coordenadas locales (metros)."""
        ry = rx if ry is None else ry
        i0, i1 = int(np.floor((x - rx) / self.px)), int(np.ceil((x + rx) / self.px))
        j0, j1 = int(np.floor((y - ry) / self.px)), int(np.ceil((y + ry) / self.px))
        i, j = np.arange(i0, i1), np.arange(j0, j1)
        X, Y = np.meshgrid(((i + 0.5) * self.px - x).astype(F), ((j + 0.5) * self.px - y).astype(F))
        return np.ix_(j % self.n, i % self.n), X, Y

    # ---- salida
    def normal(self, h):
        dx = (np.roll(h, -1, 1) - np.roll(h, 1, 1)) / (2 * self.px)
        dy = (np.roll(h, -1, 0) - np.roll(h, 1, 0)) / (2 * self.px)     # y hacia abajo en la imagen
        z = 1 / np.sqrt(1 + dx * dx + dy * dy)
        return np.stack([-dx * z, dy * z, z], -1)                       # OpenGL: +Y arriba

    def oclusion(self, h, radio=0.05, dirs=12):
        """Horizonte en `dirs` direcciones: fracción de cielo visible con peso coseno."""
        k = 2 if self.n > 2048 else 1
        H = h.reshape(self.n // k, k, self.n // k, k).mean((1, 3)) if k > 1 else h
        px = self.px * k
        rs, r = [], 1.0
        while r * px < radio:
            rs.append(r)
            r = max(r + 1, r * 1.45)
        out = np.zeros_like(H)
        for a in np.arange(dirs) * TAU / dirs:
            t = np.zeros_like(H)
            for r in rs:
                di, dj = int(round(r * np.cos(a))), int(round(r * np.sin(a)))
                d = np.hypot(di, dj) * px
                if d > 0:
                    np.maximum(t, (np.roll(H, (-dj, -di), (0, 1)) - H) / d, out=t)
            out += 1 / (1 + t * t)
        out /= dirs
        if k > 1:
            out = np.asarray(Image.fromarray(out).resize((self.n, self.n), Image.BILINEAR))
        return out


def guardar(nombre, L, color, h, rough, ao=None, disp=None, suave=SUAVE, nota=''):
    """color lineal (n, n, 3), altura en metros, rugosidad 0-1. disp: altura para el parallax si no conviene la completa
    (la ondulación grande va en la normal; en el parallax solo gastaría profundidad)."""
    d = os.path.join(SALIDA, nombre)
    os.makedirs(d, exist_ok=True)
    ao = L.oclusion(h) if ao is None else ao
    disp = h if disp is None else disp
    lo, hi = np.quantile(disp[::3, ::3], [0.005, 0.995])
    disp = np.clip(disp, lo - 0.1 * (hi - lo), hi + 0.1 * (hi - lo))
    u8 = lambda a: (np.clip(a, 0, 1) * 255 + 0.5).astype(np.uint8)
    f = lambda k: os.path.join(d, f'{nombre}_{k}_4k.jpg')
    Image.fromarray(u8(lin2srgb(color))).save(f('diff'), quality=95, subsampling=0)
    # la normal, sin lo que no cabe a 2048 (ese grano lo pone la textura de detalle): se ve igual y pesa la mitad
    Image.fromarray(u8(L.normal(L.borroso(h, suave * L.T / 2048)) * 0.5 + 0.5)).save(f('nor_gl'), quality=95, subsampling=0)
    Image.fromarray(np.stack([u8(ao), u8(rough), np.zeros(h.shape, np.uint8)], -1)).save(f('arm'), quality=95, subsampling=0)
    m0, m1 = float(disp.min()), float(disp.max())
    Image.fromarray(u8((disp - m0) / (m1 - m0))).save(f('disp'), quality=96)
    c = color.reshape(-1, 3)[::17].mean(0)
    info = dict(autor='Battle de Barrio (tools/world/albanchez/texturas/suelos.py)', licencia='original del proyecto', nota=nota,
                tile_m=L.T, px_por_m=round(L.n / L.T), relieve_m=round(float(hi - lo), 4), media_lineal=[round(float(x), 3) for x in c],
                luminancia=round(float(c @ [0.2126, 0.7152, 0.0722]), 3))
    with open(os.path.join(d, 'info.json'), 'w') as fh:
        json.dump(info, fh, indent=1, ensure_ascii=False)
    print(f"  {nombre}: tile {L.T} m, relieve p0,5-99,5 = {info['relieve_m'] * 1000:.1f} mm, media {info['media_lineal']} Y {info['luminancia']}", flush=True)


def separados(rng, pts, T, k):
    """k índices de pts bien repartidos (mejor candidato en el toro): sin corros que canten al repetirse."""
    pts = np.asarray(pts)
    s = [int(rng.integers(len(pts)))]
    while len(s) < k:
        c = rng.choice(len(pts), 14, replace=False)
        d = np.abs(pts[c][:, None] - pts[s][None])
        d = np.minimum(d, T - d)
        s.append(int(c[np.argmax((d ** 2).sum(-1).min(1))]))
    return s


# ------------------------------------------------------------------------------------------------ adoquín octógono + cuadrado
# Paso 225 mm (medido con las tapas de saneamiento de 60 cm en 031, 035 y 037): octógono de 137 mm entre caras, cuadrado de
# 88 mm unido a él por una cara. La unión lleva una ranura falsa; las demás caras son juntas de verdad.
PASO = 0.225
OCT = 0.137
CUA = PASO - OCT
DIAG = PASO / (2 * np.sqrt(2))


def pon(A, ix, donde, v):
    """escribe v en el recorte ix de A solo donde manda"""
    w = A[ix]
    w[donde] = v[donde] if np.ndim(v) else v
    A[ix] = w


def geometria_adoquin(k=12):
    """Trama común del rojo y del gris: misma semilla, mismas alturas, misma fase."""
    L = Lienzo(PASO * k, 2407)
    r, n = L.rng, L.n
    ondul = L.ruido(0.22, 0.8, 2.2) * 0.0016                          # asiento del firme: 20-80 cm
    base = L.borroso(ondul, 0.05)
    gx = (np.roll(base, -1, 1) - np.roll(base, 1, 1)) / (2 * L.px)
    gy = (np.roll(base, -1, 0) - np.roll(base, 1, 0)) / (2 * L.px)
    E = np.full((n, n), -1.0, F)       # distancia hacia dentro desde el borde de la celda (elige la pieza)
    R = np.full((n, n), -1.0, F)       # lo mismo solo hasta las juntas de verdad
    G = np.full((n, n), 1.0, F)        # distancia a la ranura falsa que une octógono y cuadrado
    top = np.zeros((n, n), F)
    idp = np.zeros((n, n), np.int16)
    cen = []
    for j in range(2 * k):
        for i in range(k):
            x, y = i * PASO + (j % 2) * PASO / 2 + PASO / 4, (j + 0.5) * PASO / 2
            dx, dy = r.normal(0, 0.0007, 2)
            if r.random() < 0.14:                                       # piezas corridas: abren la junta
                dx, dy = dx + r.normal(0, 0.0017), dy + r.normal(0, 0.0017)
            th = r.normal(0, 0.006)
            alza = r.normal(0, 0.0006) - (0.0024 * r.random() if r.random() < 0.1 else 0)
            ix, X, Y = L.ventana(x + dx + PASO / 4, y + dy, 0.145, 0.083)
            X = X + PASO / 4
            c, s = np.cos(th), np.sin(th)
            U, V = X * c + Y * s, -X * s + Y * c
            a, b = OCT / 2, CUA / 2
            ro = smax(smax(-U - a, np.abs(V) - a, 0.004), (np.abs(U) + np.abs(V)) / np.sqrt(2) - DIAG, 0.004)
            rc = smax(U - PASO / 2 - b, np.abs(V) - b, 0.004)
            eo, ec = -np.maximum(ro, U - a), -np.maximum(rc, a - U)
            es_c = ec > eo
            e = np.where(es_c, ec, eo)
            jj, ii = min(n - 1, int(y / L.px)), int(x / L.px) % n
            t = alza + ondul[jj, ii] + U * (gx[jj, ii] + r.normal(0, 0.0035)) + V * (gy[jj, ii] + r.normal(0, 0.0035))
            gana = e > E[ix]
            pon(E, ix, gana, e)
            pon(R, ix, gana, np.where(es_c, -rc, -ro))
            pon(G, ix, gana, np.abs(U - a))
            pon(top, ix, gana, t.astype(F))
            pon(idp, ix, gana, len(cen))
            cen.append((x, y))
    return L, dict(R=R, G=G, top=top, id=idp, cen=np.array(cen))


def adoquin():
    L, g = geometria_adoquin()
    r, n = L.rng, L.n
    R, G, top, idp = g['R'], g['G'], g['top'], g['id']
    np_ = len(g['cen'])
    # --- relieve
    roce = L.ruido(0.003, 0.02, 1.4)
    mella = paso(2.2, 3.2, L.ruido(0.009, 0.035, 1.0))                   # desconchones de canto, sueltos
    R = R + roce * 0.00012 - mella * 0.003
    J, BIS, HB = 0.0016, 0.0062, 0.0034                                # media junta, ancho y alto del bisel
    t = np.clip((R - J) / BIS, 0, 1)
    bisel = HB * (1 - t) ** 1.7
    tg = np.clip((G + roce * 0.0003) / 0.0062, 0, 1)
    ranura = 0.0036 * (1 - tg) ** 1.5
    grano = L.ruido(0.0016, 0.006, 0.6)
    poro = paso(1.7, 2.6, L.ruido(0.0022, 0.006, 0.4))
    arido = paso(1.55, 2.3, L.ruido(0.0024, 0.007, 0.3))
    gasto = L.rango(L.ruido(0.05, 0.4, 1.8))                            # 0 poco pisado … 1 pulido
    pieza = top - np.maximum(bisel, ranura) + grano * 0.00004 * (1.35 - gasto) - poro * 0.0003 + arido * 0.00007
    pieza = pieza + L.ruido(0.012, 0.06, 1.8) * 0.00022
    muro = np.where(R < J, -(J - R) * 5.0, 0)
    pieza = pieza + muro
    # arena de la junta: rasa y clara en unas zonas, vaciada en otras
    llena = L.rango(L.ruido(0.05, 0.6, 1.5) + 0.35 * L.ruido(0.01, 0.05, 1.0))
    a_grano = L.ruido(0.0015, 0.005, 0.3)
    arena = top - (0.0027 + 0.0048 * (1 - llena) ** 1.8) + a_grano * 0.00012 + L.ruido(0.004, 0.02, 1.2) * 0.0002
    es_arena = arena > pieza
    h = np.maximum(pieza, arena).astype(F)
    hondo = np.clip(top - h, 0, 0.02)
    disp = L.borroso(h - top, 0.0022)                                    # sin grano: el parallax no deshilacha los cantos
    ao = L.oclusion(h, 0.035)
    # --- color común
    polvo_c = np.array([0.318, 0.283, 0.232], F)                         # arena seca de la junta
    barro_c = np.array([0.105, 0.088, 0.068], F)                         # junta vacía: tierra oscura
    canto = 1 - paso(0.0, 0.012, np.minimum(R - J, G))                 # cerca de la arista
    nube = L.ruido(0.02, 0.16, 2.0)
    nube2 = L.ruido(0.004, 0.02, 1.0)
    fino = L.ruido(0.0015, 0.007, 0.5)
    mota = paso(1.8, 2.5, L.ruido(0.0026, 0.007, 0.3))
    motao = paso(1.9, 2.6, L.ruido(0.0026, 0.008, 0.3))
    gota = paso(3.0, 3.35, L.ruido(0.006, 0.02, 0.8))                    # salpicaduras de cal
    mugre = L.rango(L.ruido(0.02, 0.35, 1.7))
    acum = paso(0.0003, 0.0019, hondo + nube2 * 0.0003) * (0.45 + 0.55 * paso(0.1, 0.6, llena))
    velo = L.rango(L.ruido(0.03, 0.3, 1.8))                              # película gris de polvo y roce en las caras
    raja = np.exp(-((R - J - 0.0004 + roce * 0.0005) / 0.0008) ** 2) * paso(0.25, 0.75, L.rango(L.ruido(0.02, 0.12, 1.4)))
    junta = mezcla(barro_c, polvo_c, paso(0.15, 0.62, llena + a_grano * 0.05)) * (1 + 0.08 * a_grano)[..., None]

    def pinta(tono, rojo, gris, brillo, film=(0.172, 0.124, 0.106)):
        """tono: 0 rojo … 1 gris por pieza; rojo y gris: color lineal"""
        m = tono[idp] + nube * 0.17 + nube2 * 0.07 + fino * 0.03 - canto * 0.20 + (gasto - 0.5) * 0.16
        c = mezcla(rojo, gris, paso(0.0, 1.0, m))
        c = mezcla(c, np.array(film, F), (0.06 + 0.36 * velo) * (1 - 0.7 * canto))
        c = c * (brillo[idp] * (1 + 0.085 * fino + 0.05 * nube2 - 0.10 * (mugre - 0.5) - 0.07 * (gasto - 0.5)))[..., None]
        c = mezcla(c, np.array([0.46, 0.44, 0.40], F), mota * 0.5)
        c = mezcla(c, np.array([0.055, 0.052, 0.05], F), np.maximum(motao * 0.35, poro * 0.5))
        c = mezcla(c, polvo_c * 0.92, np.clip(0.04 + 0.66 * acum + 0.05 * (1 - gasto), 0, 1))     # polvo en bisel y ranura
        c = mezcla(c, np.array([0.60, 0.59, 0.56], F), gota * 0.75)
        c = np.where(es_arena[..., None], junta, c)
        c = c * (1 - 0.40 * raja)[..., None]
        return c * (0.62 + 0.38 * paso(0.25, 0.95, ao))[..., None]

    rough = 0.83 - 0.13 * gasto + 0.05 * np.clip(grano, -1.5, 1.5) * (1 - gasto) + 0.08 * acum + 0.05 * poro
    rough = np.where(es_arena, 0.96, rough)
    rojo = np.array([0.212, 0.091, 0.074], F)                             # rojo apagado (024, 025, 048): al sol el cielo ya lo aclara y lo enrosa
    gris = np.array([0.137, 0.128, 0.121], F)
    # rojo: un 10 % de piezas grises, un 32 % a medias, el resto rojas con nubes grises
    tono = np.clip(r.normal(0.20, 0.11, np_), 0, 0.45)
    s = separados(r, g['cen'], L.T, int(np_ * 0.42))
    for k, i in enumerate(s):
        tono[i] = r.uniform(0.75, 1.0) if k < np_ * 0.10 else r.uniform(0.40, 0.72)
    guardar('alb_src_adoquin_rojo', L, pinta(tono, rojo, gris, np.exp(r.normal(0, 0.085, np_))), h, rough, ao, disp)
    # gris: casi todo gris oscuro verdoso o pardo; alguna pieza tira a rojo
    tono = np.clip(r.normal(0.95, 0.10, np_), 0.7, 1.2)
    for i in separados(r, g['cen'], L.T, int(np_ * 0.07)):
        tono[i] = r.uniform(0.5, 0.68)
    gris2 = np.array([0.116, 0.117, 0.113], F)
    guardar('alb_src_adoquin_gris', L, pinta(tono, rojo * 0.92, gris2, np.exp(r.normal(0, 0.10, np_)), (0.150, 0.143, 0.133)), h, rough, ao, disp)


# ------------------------------------------------------------------------------------------------ piedras encajadas
def reparto(L, largo, corto, ang, vueltas=14, m=420):
    """Coloca len(largo) piedras que llenan la tesela: celdas de una distancia elíptica propia de cada una, relajadas
    hacia su centro de masas. Devuelve los centros (metros)."""
    r, T = L.rng, L.T
    k = len(largo)
    lado = int(np.ceil(np.sqrt(k)))
    g = np.stack(np.meshgrid(np.arange(lado), np.arange(lado)), -1).reshape(-1, 2)[r.permutation(lado * lado)[:k]]
    c = (g + 0.5 + r.uniform(-0.45, 0.45, (k, 2))) * T / lado
    px = T / m
    for _ in range(vueltas):
        d1 = np.full((m, m), 9.0, F)
        q = np.zeros((m, m), np.int32)
        DX, DY = np.zeros((m, m), F), np.zeros((m, m), F)
        for p in range(k):
            R = 1.7 * largo[p]
            i = np.arange(int((c[p, 0] - R) / px), int((c[p, 0] + R) / px) + 1)
            j = np.arange(int((c[p, 1] - R) / px), int((c[p, 1] + R) / px) + 1)
            X, Y = np.meshgrid((i + 0.5) * px - c[p, 0], (j + 0.5) * px - c[p, 1])
            ca, sa = np.cos(ang[p]), np.sin(ang[p])
            d = np.hypot((X * ca + Y * sa) / largo[p], (-X * sa + Y * ca) / corto[p]).astype(F)
            ix = np.ix_(j % m, i % m)
            w = d < d1[ix]
            for A, v in ((d1, d), (q, np.full(d.shape, p)), (DX, X), (DY, Y)):
                pon(A, ix, w, v)
        n_ = np.maximum(np.bincount(q.ravel(), minlength=k), 1)
        c[:, 0] += np.bincount(q.ravel(), DX.ravel(), k) / n_
        c[:, 1] += np.bincount(q.ravel(), DY.ravel(), k) / n_
        c %= T
    return c


def encaja(L, c, largo, corto, ang, alcance=1.55):
    """Celdas a resolución completa. id, d (distancia elíptica propia, 1 = borde de la elipse), e (metros hasta la piedra
    vecina) y u, v (coordenadas propias de la piedra, metros)."""
    n = L.n
    d1, d2 = np.full((n, n), 9.0, F), np.full((n, n), 9.0, F)
    g1, g2 = np.full((n, n), 20.0, F), np.full((n, n), 20.0, F)
    q = np.zeros((n, n), np.int32)
    U, V = np.zeros((n, n), F), np.zeros((n, n), F)
    for p in range(len(c)):
        ix, X, Y = L.ventana(c[p, 0], c[p, 1], alcance * largo[p])
        ca, sa = np.cos(ang[p]), np.sin(ang[p])
        u, v = X * ca + Y * sa, -X * sa + Y * ca
        a, b = u / largo[p], v / corto[p]
        d = np.sqrt(a * a + b * b) + 1e-6
        g = np.sqrt((a / largo[p]) ** 2 + (b / corto[p]) ** 2) / d          # |gradiente|: pasa la diferencia a metros
        D1, D2, G1, G2 = d1[ix], d2[ix], g1[ix], g2[ix]
        w = d < D1
        seg = ~w & (d < D2)
        d2[ix] = np.where(w, D1, np.where(seg, d, D2))
        g2[ix] = np.where(w, G1, np.where(seg, g, G2))
        d1[ix] = np.where(w, d, D1)
        g1[ix] = np.where(w, g, G1)
        pon(q, ix, w, p)
        pon(U, ix, w, u)
        pon(V, ix, w, v)
    return q, d1, (d2 - d1) / (g1 + g2), U, V, g1


def sin_islas(L, c, *props, vecinas=3):
    """Quita las piedras que han quedado encerradas dentro de otra (menos de `vecinas` vecinas). Devuelve (c, *props)."""
    while True:
        q = encaja(Lienzo(L.T, 0, 640), c, *props[:3])[0]
        k = len(c)
        pares = np.concatenate([np.stack([q.ravel(), np.roll(q, s, a).ravel()], 1) for s, a in ((1, 0), (1, 1), (-1, 0), (-1, 1))])
        pares = np.unique(pares[pares[:, 0] != pares[:, 1]], axis=0)
        ok = np.bincount(pares[:, 0], minlength=k) >= vecinas
        if ok.all():
            return (c, *props)
        c, props = c[ok], tuple(p[ok] for p in props)


def orientado(L, q, c, radio, ang, hacer, K=10):
    """Campo con dirección (esquistosidad, vetas) girado y desplazado piedra a piedra. hacer(eje) → campo periódico."""
    campos = [hacer(k * np.pi / K) for k in range(K)]
    out = np.zeros((L.n, L.n), F)
    for p in range(len(c)):
        A = campos[int(np.round(ang[p] / (np.pi / K))) % K]
        oy, ox = L.rng.integers(0, L.n, 2)
        ix, X, _ = L.ventana(c[p, 0], c[p, 1], radio[p])
        jj, ii = ix[0].ravel(), ix[1].ravel()
        w = q[ix] == p
        pon(out, ix, w, A[np.ix_((jj + oy) % L.n, (ii + ox) % L.n)])
    return out


def canto():
    """Canto rodado gris azulado de esquisto, de 8 a 18 cm, tomado con mortero (fotos 056 y 061)."""
    L = Lienzo(2.3, 1880)
    r = L.rng
    k = 480
    la = np.clip(r.lognormal(np.log(0.070), 0.26, k), 0.036, 0.105)       # semiejes
    co = la * np.clip(r.normal(0.66, 0.12, k), 0.42, 0.95)
    an = r.vonmises(0.5, 0.7, k) % np.pi
    c, la, co, an = sin_islas(L, reparto(L, la, co, an), la, co, an)
    k = len(c)
    q, d, e, U, V, g = encaja(L, c, la, co, an)
    onda = L.ruido(0.25, 0.9, 2.2) * 0.0022
    forma = L.ruido(0.03, 0.10, 2.0)
    fina = L.ruido(0.004, 0.02, 1.2)
    ell = (1.04 - d) / np.maximum(g, 1e-3)                                  # manda la elipse: canto rodado, y el hueco entre tres lo llena el mortero
    dentro = L.borroso(-smax(-(e - 0.0042), -ell, 0.022), 0.0035) + forma * 0.0013 + fina * 0.00012
    w = (0.013 + 0.012 * r.random(k))[q]
    t = np.clip(dentro / w, 0, 1)
    perfil = np.sqrt(np.clip(1 - (1 - t) ** 2.4, 0, 1))
    alto = np.clip(r.normal(0.0098, 0.0022, k), 0.0045, 0.015)[q]                 # casi a ras: la fuente se pisa (061)
    fol = orientado(L, q, c, la * 1.6, an + r.normal(0, 0.15, k), lambda a: L.ruido(0.005, 0.06, 1.7, a, 3.6))
    hoja = orientado(L, q, c, la * 1.6, an + r.normal(0, 0.2, k), lambda a: L.ruido(0.0026, 0.02, 0.9, a, 2.6))
    lasca = paso(1.15, 1.75, hoja)                                         # surcos de la esquistosidad
    lis = r.random(k)[q]                                                # cantos lisos y cantos hojosos
    tilt = U * r.normal(0, 0.05, k)[q] + V * r.normal(0, 0.05, k)[q]
    piedra = perfil * alto + (tilt + forma * 0.0010) * perfil - lasca * 0.0009 * (0.35 + lis) * t + fol * 0.00018 * t + fina * 0.00010
    m1, m2 = L.ruido(0.0016, 0.006, 0.4), L.ruido(0.006, 0.05, 1.4)
    mort = 0.0032 + m1 * 0.00014 + m2 * 0.0006 + L.ruido(0.08, 0.5, 2) * 0.0011
    es_p = (piedra > mort) & (dentro > 0)
    hloc = np.where(es_p, piedra, mort)
    # encuentro suave: el mortero sube un poco contra la piedra
    hloc = np.maximum(hloc, mort - 0.0006 * paso(0.004, 0.0, np.abs(dentro)))
    h = (hloc + onda).astype(F)
    ao = L.oclusion(h, 0.05)
    # --- color
    gama = np.array([[0.164, 0.186, 0.206], [0.196, 0.217, 0.236], [0.134, 0.151, 0.167], [0.208, 0.214, 0.212],
                     [0.224, 0.198, 0.160], [0.192, 0.172, 0.148], [0.262, 0.264, 0.258]], F)
    tipo = r.choice(len(gama), k, p=[0.30, 0.25, 0.17, 0.13, 0.05, 0.05, 0.05])
    base = gama[tipo] * np.exp(r.normal(0, 0.13, k))[:, None] * (1 + r.normal(0, 0.009, (k, 3)))
    grano = L.ruido(0.0015, 0.006, 0.4)
    cp = base[q] * (1 + 0.090 * fol + 0.060 * hoja + 0.13 * grano + 0.07 * fina + 0.07 * forma)[..., None]
    cp = mezcla(cp, cp * np.array([0.42, 0.42, 0.43], F), lasca * (0.32 + 0.60 * lis))
    cima = paso(0.35, 1.0, perfil)
    sucio = L.rango(L.ruido(0.05, 0.7, 1.7) + 0.3 * fina)
    gris_m, osc_m = np.array([0.215, 0.208, 0.192], F), np.array([0.130, 0.127, 0.119], F)
    cm = mezcla(osc_m, gris_m, paso(0.2, 0.8, sucio + m2 * 0.07)) * (1 + 0.10 * m1 + 0.05 * m2)[..., None]
    cm = mezcla(cm, np.array([0.42, 0.40, 0.36], F), paso(1.9, 2.6, L.ruido(0.0025, 0.008, 0.3)) * 0.45)
    cm = mezcla(cm, np.array([0.400, 0.375, 0.335], F), paso(0.80, 0.90, L.rango(L.ruido(0.012, 0.16, 1.7))) * 0.55)      # lechada clara que no se lavó
    # costra de mortero y polvo en el borde bajo de la piedra
    borde = (1 - cima) * paso(-0.6, 1.4, L.ruido(0.006, 0.05, 1.3) + (sucio - 0.5) * 2.2)
    cp = mezcla(cp, cm * 1.02, borde * 0.75)
    cp = mezcla(cp, np.array([0.200, 0.186, 0.163], F), 0.10 + 0.16 * (sucio > 2))
    col = np.where(es_p[..., None], cp, cm)
    col = col * (0.64 + 0.36 * paso(0.2, 0.92, ao))[..., None]
    rough = np.where(es_p, 0.70 - 0.10 * cima + 0.10 * lasca + 0.06 * lis + 0.03 * grano, 0.94)
    guardar('alb_src_canto', L, col, h, rough, ao, L.borroso(h - onda, 0.0022), 0.8)


def bancal():
    """Piedra seca de esquisto: hiladas torcidas, piedras tumbadas de 10 a 35 cm, ripios y huecos negros (foto 016)."""
    L = Lienzo(4.1, 1571)
    r = L.rng
    ng, nr = 790, 300
    la = np.concatenate([np.clip(r.lognormal(np.log(0.098), 0.34, ng), 0.052, 0.20), np.clip(r.lognormal(np.log(0.040), 0.25, nr), 0.024, 0.06)])
    co = np.concatenate([la[:ng] * np.clip(r.normal(0.55, 0.13, ng), 0.30, 0.90), la[ng:] * np.clip(r.normal(0.6, 0.15, nr), 0.35, 0.95)])
    an = np.concatenate([r.normal(0, 0.24, ng), r.normal(0, 0.6, nr)])
    es_r = np.arange(ng + nr) >= ng
    c, la, co, an, es_r = sin_islas(L, reparto(L, la, co, an, 14, 600), la, co, an, es_r)
    k = len(c)
    q, d, e, U, V, g = encaja(L, c, la, co, an)
    onda = L.ruido(0.35, 1.2, 2.2) * 0.006
    forma, media, fina = L.ruido(0.05, 0.18, 2.2), L.ruido(0.012, 0.05, 1.8), L.ruido(0.003, 0.014, 1.2)
    hueco = np.clip(r.normal(0.0008, 0.0030, k), -0.002, 0.009)[q]                # unas se tocan y otras no
    holgura = np.clip(r.normal(1.00, 0.07, k), 0.86, 1.14)[q]
    ell = (holgura - d) / np.maximum(g, 1e-3)                              # canto rodado por la elipse: el hueco sale entre tres piedras, no como una línea
    dentro = L.borroso(-smax(-(e - hueco), -ell, 0.020), 0.003) + forma * 0.0034 + L.borroso(media, 0.004) * 0.0008 + fina * 0.00008
    romo = np.clip(r.normal(0.028, 0.010, k), 0.010, 0.050)[q]             # cantos vivos o rodados
    t = np.clip(dentro / romo, 0, 1)
    perfil = np.sqrt(np.clip(1 - (1 - t) ** 2.2, 0, 1))
    sale = r.normal(0, 0.0055, k)
    sale[es_r] -= 0.012                                                 # los ripios quedan metidos
    # la cara: tres planos de rotura por piedra, y sobre ellos la esquistosidad
    cara = np.zeros_like(U)
    for _ in range(3):
        a, o, m = r.uniform(0, TAU, k), r.uniform(-0.15, 0.55, k), r.uniform(0.05, 0.30, k)
        w = (U * np.cos(a)[q] + V * np.sin(a)[q]) - (o * co)[q] + media * 0.0012
        cara -= np.maximum(w, 0) * m[q]
    cara = np.maximum(L.borroso(cara, 0.0012), -0.018)
    fol = orientado(L, q, c, la * 1.6, an + r.normal(0, 0.12, k), lambda a: L.ruido(0.007, 0.09, 1.9, a, 3.4), K=12)
    hoja = orientado(L, q, c, la * 1.6, an + r.normal(0, 0.12, k), lambda a: L.ruido(0.003, 0.02, 1.0, a, 2.8), K=12)
    lasca = paso(1.0, 2.3, hoja)
    hoj = r.random(k)[q]
    HP = 0.040
    relieve = (sale[q] + cara + fol * 0.0007 * (0.3 + hoj) + forma * 0.0014 + media * 0.0007 + fina * 0.00016 - lasca * 0.0009 * (0.2 + hoj))
    piedra = -smax(-perfil * HP * 1.25, -(HP + relieve), 0.008)          # el canto redondo no asoma sobre la cara
    # por los huecos se ven las piedras de atrás
    k2 = 1300
    la2 = np.clip(r.lognormal(np.log(0.052), 0.25, k2), 0.03, 0.09)
    co2, an2 = la2 * np.clip(r.normal(0.6, 0.12, k2), 0.35, 0.9), r.normal(0, 0.5, k2)
    q2, _, e2 = encaja(L, reparto(L, la2, co2, an2, 5, 500), la2, co2, an2)[:3]
    atras = 0.014 * np.sqrt(np.clip(1 - (1 - np.clip((e2 - 0.003) / 0.016, 0, 1)) ** 2.2, 0, 1)) * r.uniform(0.35, 1.0, k2)[q2]
    fondo = 0.001 + atras + media * 0.0008
    es_p = piedra > fondo
    hl = np.maximum(piedra, fondo)
    h = (hl + onda).astype(F)
    ao = L.oclusion(h, 0.09)
    gama = np.array([[0.158, 0.146, 0.124], [0.186, 0.170, 0.142], [0.130, 0.125, 0.115], [0.212, 0.178, 0.132],
                     [0.124, 0.123, 0.118], [0.186, 0.146, 0.106], [0.228, 0.210, 0.178]], F)
    tipo = r.choice(len(gama), k, p=[0.28, 0.25, 0.17, 0.11, 0.09, 0.05, 0.05])
    base = gama[tipo] * np.exp(r.normal(0, 0.12, k))[:, None] * (1 + r.normal(0, 0.02, (k, 3)))
    grano = L.ruido(0.0018, 0.008, 0.6)
    cp = base[q] * (1 + 0.065 * fol + 0.045 * hoja + 0.11 * grano + 0.09 * media + 0.06 * forma)[..., None]
    cp = mezcla(cp, cp * 0.5, lasca * (0.25 + 0.5 * hoj))
    pat = L.rango(L.ruido(0.03, 0.4, 1.7) + 0.25 * fina)
    cp = mezcla(cp, np.array([0.232, 0.182, 0.120], F), paso(0.62, 0.97, pat) * 0.42)      # pátina ocre
    cp = mezcla(cp, np.array([0.078, 0.075, 0.068], F), paso(0.70, 0.99, 1 - pat) * 0.42)    # costra oscura
    liq = paso(1.7, 2.3, L.ruido(0.007, 0.03, 1.0)) * paso(0.3, 0.9, L.rango(L.ruido(0.1, 0.6, 1.8)))
    cp = mezcla(cp, np.array([0.32, 0.325, 0.29], F), liq * 0.40 * paso(0.7, 0.95, perfil))                       # liquen
    cp = mezcla(cp, np.array([0.242, 0.204, 0.153], F), paso(0.2, 1.3, fina * 0.4 + (1 - perfil) * 1.4) * 0.30)    # tierra en cantos y repisas
    cf = gama[r.integers(0, len(gama), k2)][q2] * 0.62 * (1 + 0.12 * grano + 0.1 * media)[..., None]
    cf = mezcla(cf, np.array([0.105, 0.084, 0.060], F), 1 - paso(0.002, 0.010, atras))
    col = np.where(es_p[..., None], cp, cf)
    col = col * (0.46 + 0.54 * paso(0.10, 0.80, ao))[..., None]
    rough = np.where(es_p, 0.84 + 0.04 * hoja + 0.03 * grano, 0.97)
    guardar('alb_src_bancal', L, col, h, rough, ao, L.borroso(hl, 0.0035), 0.85)


# ------------------------------------------------------------------------------------------------ travertino
def losa():
    """Travertino apomazado beige-miel de la plaza: hiladas de 30 cm, largo libre de 40 a 75 cm a rompejuntas, junta a
    hueso de 2 mm, nubes y vetas alargadas en el sentido de la losa, poros abiertos y tapados (fotos 049, 050 y 007)."""
    HIL, NH = 0.30, 13
    L = Lienzo(HIL * NH, 3311)
    r, n = L.rng, L.n
    nube = L.ruido(0.03, 0.5, 2.3, 0.0, 2.4)                             # nubes grandes
    veta = L.ruido(0.007, 0.15, 1.8, 0.02, 8.0)                           # bandas de crecimiento
    veta2 = L.ruido(0.003, 0.03, 1.2, -0.02, 4.0)
    humo = L.ruido(0.02, 0.25, 2.0, 0.05, 3.0)                            # nubes grises
    poroso = L.ruido(0.02, 0.2, 1.8, 0.0, 3.5)
    agujero = L.ruido(0.0030, 0.016, 0.8, 0.0, 2.0)
    campos = [nube, veta, veta2, humo, poroso, agujero]
    sal = [np.zeros((n, n), F) for _ in campos]
    B = np.full((n, n), 1.0, F)                                          # distancia al borde de la losa
    U, V = np.zeros((n, n), F), np.zeros((n, n), F)
    q = np.zeros((n, n), np.int16)
    x = (np.arange(n) + 0.5) * L.px
    k, prev = 0, np.array([])
    for f in range(NH):
        y0, y1 = f * HIL, (f + 1) * HIL
        j = np.arange(int(np.ceil(y0 / L.px - 0.5)), int(np.ceil(y1 / L.px - 0.5)))
        for _ in range(400):                                             # juntas a más de 10 cm de las de la hilada anterior
            w = r.uniform(0.40, 0.75, 7)
            w *= L.T / w.sum()
            c = (r.uniform(0, L.T) + np.cumsum(w)) % L.T
            d = np.abs(c[:, None] - prev[None]) if len(prev) else np.ones((1, 1))
            if w.min() > 0.37 and np.minimum(d, L.T - d).min() > 0.10:
                break
        prev = c
        for a, w_ in zip(np.roll(c, 1), w):
            i = np.arange(int(np.ceil(a / L.px - 0.5)), int(np.ceil((a + w_) / L.px - 0.5)))
            ix = np.ix_(j % n, i % n)
            X, Y = np.meshgrid(((i + 0.5) * L.px - a).astype(F), ((j + 0.5) * L.px - y0).astype(F))
            B[ix] = np.minimum(np.minimum(X, w_ - X), np.minimum(Y, HIL - Y))
            U[ix], V[ix] = X - w_ / 2, Y - HIL / 2
            q[ix] = k
            oy, ox = r.integers(0, n, 2)
            jj, ii = (j * r.choice([-1, 1]) + oy) % n, (i * r.choice([-1, 1]) + ox) % n
            for S, C in zip(sal, campos):
                S[ix] = C[np.ix_(jj, ii)]
            k += 1
    nube, veta, veta2, humo, poroso, agujero = sal
    fina, med = L.ruido(0.002, 0.008, 0.6), L.ruido(0.01, 0.06, 1.6)
    # --- color
    crema, beige, miel = (np.array(c, F) for c in ((0.610, 0.498, 0.395), (0.492, 0.366, 0.270), (0.452, 0.300, 0.196)))
    greda, humo_c = np.array([0.372, 0.296, 0.236], F), np.array([0.335, 0.300, 0.255], F)
    tono = np.clip(r.normal(0, 0.95, k), -1.2, 1.35)[q] + 0.38 * nube + 0.42 * veta + 0.12 * veta2      # acotado: una losa única delata la repetición
    col = mezcla(beige, crema, paso(-0.1, 1.7, tono))
    col = mezcla(col, miel, paso(0.2, 1.9, -tono + 0.3 * veta) * 0.75)
    col = mezcla(col, greda, paso(0.4, 1.8, np.clip(r.normal(0, 0.9, k), -1.5, 1.15)[q] + 0.38 * humo) * 0.62)
    col = mezcla(col, humo_c, paso(1.0, 2.6, humo + 0.5 * veta + 0.2 * nube) * 0.45)
    col = col * (np.exp(np.clip(r.normal(0, 0.055, k), -0.07, 0.09))[q] * (1 + 0.030 * veta2 + 0.022 * fina))[..., None]
    # --- poros
    am = 1.95 - 0.42 * poroso - 0.12 * veta
    por = paso(0.0, 0.35, agujero - am)
    halo = paso(-0.9, 0.1, agujero - am)
    tapado = paso(-0.1, 0.25, med + 0.35)                                 # dos de cada tres, tapados con resina o cal
    col = mezcla(col, col * np.array([0.84, 0.74, 0.62], F), halo * 0.38)
    col = mezcla(col, np.array([0.500, 0.420, 0.320], F), por * tapado * 0.75)
    hueco = por * (1 - tapado)
    col = mezcla(col, np.array([0.155, 0.112, 0.074], F), hueco * 0.85)
    # --- junta y suciedad de pisar
    borde = B + 0.0003 * med
    junta = 1 - paso(0.0008, 0.0019, borde)
    sucio = L.rango(L.ruido(0.03, 1.3, 1.7) + 0.25 * veta2)
    col = mezcla(col, col * np.array([0.80, 0.77, 0.73], F), (1 - paso(0.0, 0.010, B)) * 0.30)
    col = mezcla(col, np.array([0.285, 0.238, 0.180], F), junta * 0.72)
    col = mezcla(col, np.array([0.255, 0.212, 0.168], F), 0.10 + 0.34 * paso(0.35, 1.0, sucio))
    mota = paso(2.7, 3.2, L.ruido(0.003, 0.010, 0.4))
    col = mezcla(col, np.array([0.12, 0.09, 0.06], F), mota * 0.6)            # polvillo y hojarasca pisada
    # --- relieve
    top = r.normal(0, 0.00035, k)[q] + U * r.normal(0, 0.0011, k)[q] + V * r.normal(0, 0.0016, k)[q]
    bis = 0.0011 * (1 - np.clip(borde / 0.0028, 0, 1)) ** 1.6
    h = top + L.ruido(0.25, 0.9, 2.2) * 0.0006 + med * 0.00004 + veta * 0.00003 - hueco * 0.0014 - por * tapado * 0.00015 - bis - junta * 0.0008
    ao = L.oclusion(h, 0.012, 8)
    rough = 0.44 + 0.10 * (sucio - 0.3) + 0.04 * (tono < 0) + 0.03 * fina + 0.40 * hueco + 0.12 * por * tapado + 0.38 * junta
    guardar('alb_src_losa', L, col, h.astype(F), rough, ao)


# ------------------------------------------------------------------------------------------------ hormigón y cemento
def grietas(L, cuantas, largo, giro=0.35, ramas=0.35):
    """Grietas finas: caminos que vagan. Devuelve la distancia (metros, tope 2 cm) a la grieta más cercana, ya modulada."""
    r = L.rng
    D = np.full((L.n, L.n), 0.02, F)
    cola = [(r.uniform(0, L.T), r.uniform(0, L.T), r.uniform(0, TAU), largo * r.uniform(0.5, 1.4), 1.0) for _ in range(cuantas)]
    while cola:
        x, y, a, l, f = cola.pop()
        ds, m = 0.004, 0.0
        n = int(l / ds)
        for i in range(n):
            m = 0.9 * m + r.normal(0, giro) * 0.3
            a += m * 0.25
            x, y = x + np.cos(a) * ds, y + np.sin(a) * ds
            grueso = f * min(1, (n - i) / (0.4 * n)) * (0.75 + 0.5 * r.random())
            ix, X, Y = L.ventana(x, y, 0.008)
            D[ix] = np.minimum(D[ix], np.hypot(X, Y) + 0.0018 * (1 - grueso))
            if f > 0.6 and r.random() < ramas * ds / 0.25:
                cola.append((x, y, a + r.choice([-1, 1]) * r.uniform(0.6, 1.3), l * r.uniform(0.2, 0.5), f * 0.6))
    return D


def descascara(L, parte, lam=0.5, ancho=0.035):
    """(saltado, canto): donde la piel del cemento se ha ido a escamas y asoma el árido, y el reborde que queda alrededor."""
    q = L.ruido(0.007, lam, 1.75) + 0.45 * L.ruido(0.3, 1.5, 2.0)
    a = float(np.quantile(q[::4, ::4], 1 - parte))
    m = paso(a, a + ancho, q)
    return m, paso(a - 0.16, a, q) * (1 - m)


def cercos(L, parte, lam=0.45):
    """(dentro, orilla) de manchas secas: el agua o el aceite se fue y quedó la marea en el borde."""
    q = L.ruido(0.02, lam, 2.1) + 0.05 * L.ruido(0.004, 0.02, 1.0)
    a = float(np.quantile(q[::4, ::4], 1 - parte))
    return paso(a - 0.02, a + 0.10, q), np.exp(-((q - a) / 0.045) ** 2)


def hormigon():
    """Hormigón de rampas y pistas: árido asomando, rombos impresos con malla (antideslizante) medio borrados por el paso,
    junta transversal, grietas finas (fotos 024, 027 y 035)."""
    L = Lienzo(3.7, 2024)
    r, n = L.rng, L.n
    onda, med = L.ruido(0.2, 0.9, 2.2), L.ruido(0.02, 0.12, 1.8)
    fina, grano = L.ruido(0.004, 0.02, 1.2), L.ruido(0.0018, 0.007, 0.5)
    gasto = L.rango(L.ruido(0.12, 1.1, 2.0) + 0.25 * med)
    t = (np.arange(n) + 0.5) * L.px
    X, Y = np.meshgrid(t.astype(F), t.astype(F))
    # malla: rombos de 62 × 31 mm
    a, b = round(L.T / 0.062) / L.T, round(L.T / 0.031) / L.T
    wx, wy = L.ruido(0.1, 0.7, 2.0) * 0.0035, L.ruido(0.1, 0.7, 2.0) * 0.0035
    dist = np.full((n, n), 1.0, F)
    for s in (1, -1):
        f = (X + wx) * a + s * (Y + wy) * b
        dist = np.minimum(dist, np.abs(f - np.round(f)) / np.hypot(a, b))
    honda = paso(0.48, 1.0, 1 - gasto + 0.10 * L.ruido(0.05, 0.3, 1.8)) * (0.55 + 0.45 * paso(-1, 1, med))
    surco = np.exp(-(dist / 0.0024) ** 2) * honda
    labio = np.exp(-((dist - 0.0052) / 0.0022) ** 2) * honda
    # junta transversal, centrada en la tesela
    dj = np.abs(Y - L.T / 2 + 0.0016 * L.ruido(0.05, 0.6, 1.8) + fina * 0.0004)
    mella = paso(1.7, 3.0, L.ruido(0.01, 0.05, 1.2)) * 0.005
    junta = 1 - paso(0.0014, 0.0034, dj - mella)                          # corte fino de llaguero, no un cordón
    D = grietas(L, 5, 1.3)
    raja = 1 - paso(0.0002, 0.0020, D)
    arido = paso(1.15, 1.75, L.ruido(0.0040, 0.012, 0.5)) * (0.25 + 0.75 * paso(0.15, 0.8, gasto))
    arido2 = paso(1.35, 1.9, L.ruido(0.0046, 0.013, 0.3)) * (0.45 + 0.55 * gasto)
    poro = paso(1.9, 2.7, L.ruido(0.0028, 0.010, 0.5))
    pasta = 1 - np.maximum(arido, arido2)
    h = onda * 0.0016 + med * 0.00045 + fina * 0.00016 * pasta + grano * 0.00006 - surco * 0.0021 + labio * 0.0005 + arido * 0.00025 - poro * 0.0008
    # donde más se pisa y rueda, la lechada se ha ido y queda el árido gordo, redondo y de colores
    salt, reb = descascara(L, 0.13, 0.7)
    gordo = L.ruido(0.007, 0.018, 0.4)
    china = paso(0.55, 1.25, gordo) * salt
    h = h * (1 - 0.6 * salt) - salt * 0.0016 + china * 0.0021 + reb * 0.0003
    h = (h - junta * 0.0040 - raja * 0.0024).astype(F)
    ao = L.oclusion(h, 0.02, 8)
    claro, oscuro = np.array([0.366, 0.352, 0.325], F), np.array([0.268, 0.257, 0.236], F)
    mancha = L.rango(L.ruido(0.05, 1.4, 1.8) + 0.25 * fina)
    col = mezcla(claro, oscuro, paso(0.20, 1.0, mancha) * 0.42)
    col = mezcla(col, np.array([0.345, 0.302, 0.245], F), paso(0.55, 1.0, L.rango(L.ruido(0.12, 1.0, 1.8))) * 0.24)      # barro seco
    col = col * (1 + 0.045 * med + 0.05 * fina + 0.06 * grano)[..., None]
    tipo = L.rango(L.ruido(0.012, 0.03, 0.5))[..., None]
    ca = np.where(tipo < 0.55, np.array([0.150, 0.150, 0.148], F), np.where(tipo < 0.82, np.array([0.235, 0.205, 0.165], F), np.array([0.46, 0.45, 0.42], F)))
    col = mezcla(col, ca * (1 + 0.1 * grano)[..., None], arido * 0.62)
    col = mezcla(col, np.array([0.120, 0.118, 0.114], F), arido2 * 0.80)
    col = mezcla(col, np.array([0.170, 0.148, 0.118], F), np.clip(surco * 0.55 + raja * 0.70 + poro * 0.45, 0, 0.9))
    col = mezcla(col, np.array([0.262, 0.236, 0.200], F), salt * 0.70)
    cg = L.rango(L.ruido(0.016, 0.040, 0.5))[..., None]
    cg = np.where(cg < 0.45, np.array([0.205, 0.200, 0.192], F), np.where(cg < 0.75, np.array([0.300, 0.250, 0.190], F), np.array([0.47, 0.455, 0.42], F)))
    col = mezcla(col, cg * (1 + 0.08 * grano)[..., None], china * 0.80)
    col = mezcla(col, np.array([0.120, 0.102, 0.080], F), salt * paso(0.35, -0.5, gordo) * 0.55)             # tierra entre las chinas
    col = mezcla(col, claro * 1.10, reb * 0.20)
    den, ori = cercos(L, 0.10)
    col = col * (1 - 0.13 * den - 0.11 * ori)[..., None]
    den, ori = cercos(L, 0.035, 0.22)                                      # goterones de aceite
    col = mezcla(col, np.array([0.105, 0.092, 0.078], F), 0.50 * den)
    col = mezcla(col, np.array([0.62, 0.61, 0.58], F), paso(2.7, 3.1, L.ruido(0.006, 0.030, 1.0)) * 0.55)     # cal y pintura
    col = mezcla(col, np.array([0.085, 0.074, 0.060], F), junta * 0.85)
    col = mezcla(col, claro * 1.12, labio * 0.22 * gasto)
    col = col * (0.7 + 0.3 * paso(0.3, 0.95, ao))[..., None]
    rough = 0.88 - 0.12 * paso(0.5, 1.0, gasto) * (1 - salt) + 0.03 * grano + 0.05 * surco - 0.10 * arido - 0.12 * china
    guardar('alb_src_hormigon', L, col, h, rough, ao, suave=0.75)


def cemento():
    """Cemento fratasado de escalones, umbrales y rampas de acceso: pasadas de llana en arco, cuarteado fino, arena que
    asoma donde se pisa."""
    L = Lienzo(2.2, 6063)
    r, n = L.rng, L.n
    onda, med = L.ruido(0.15, 0.7, 2.2), L.ruido(0.015, 0.09, 1.8)
    fina, grano = L.ruido(0.003, 0.014, 1.1), L.ruido(0.0014, 0.005, 0.5)
    llana, tl = np.zeros((n, n), F), np.zeros((n, n), F)
    estr = [L.ruido(0.0022, 0.02, 1.0, e, 1.0) for e in (0.0,)][0]
    for _ in range(95):                                                  # pasadas de llana
        R, an, w = r.uniform(0.22, 0.55), r.uniform(0.08, 0.14), r.uniform(0.5, 1.3)
        x, y, a0 = r.uniform(0, L.T), r.uniform(0, L.T), r.uniform(0, TAU)
        ix, X, Y = L.ventana(x, y, 0.36)
        cx, cy = -R * np.cos(a0), -R * np.sin(a0)
        rad, th = np.hypot(X - cx, Y - cy), np.arctan2(Y - cy, X - cx)
        dth = np.angle(np.exp(1j * (th - a0)))
        u = (rad - R) / (an / 2)
        m = paso(1.0, 0.86, np.abs(u)) * paso(w * 0.5, w * 0.5 - 0.25, np.abs(dth))
        t = r.normal(0, 1)
        ray = np.interp(rad, np.linspace(R - an, R + an, 90), r.normal(0, 1, 90)).astype(F)      # rayas finas de la llana
        llana[ix] = llana[ix] * (1 - m) + m * (u * 0.5 * r.choice([-1, 1]) + ray * 0.35 + 0.9 * np.exp(-((np.abs(u) - 0.93) / 0.05) ** 2))
        tl[ix] = tl[ix] * (1 - m) + m * (t * 0.5 + ray * 0.4)
    gasto = L.rango(L.ruido(0.08, 0.7, 2.0) + 0.3 * med)
    asoma = paso(0.55, 0.95, gasto)
    # cuarteado: celdas de 6-14 cm, solo a ratos
    k = 330
    la = r.uniform(0.045, 0.085, k)
    co = la * r.uniform(0.6, 1.0, k)
    an_ = r.uniform(0, np.pi, k)
    e = encaja(L, reparto(L, la, co, an_, 5), la, co, an_, 2.4)[2] + 0.0014 * L.ruido(0.006, 0.05, 1.5)
    cuart = (1 - paso(0.0002, 0.0013, np.abs(e))) * paso(0.45, 0.85, L.rango(L.ruido(0.1, 0.7, 2.0)))
    raja = 1 - paso(0.0002, 0.0017, grietas(L, 3, 1.1))
    poro = paso(1.9, 2.7, L.ruido(0.0022, 0.010, 0.6))
    arena = paso(1.0, 1.9, L.ruido(0.0022, 0.006, 0.3))
    h = onda * 0.0011 + med * 0.00030 + llana * 0.00036 * (1 - 0.6 * asoma) + fina * 0.00007 + grano * 0.00003 * (1 + 2 * asoma)
    # la piel fratasada salta a escamas de un palmo: debajo, mortero con su árido fino y un canto de milímetro y medio
    salt, reb = descascara(L, 0.085, 0.45)
    gordo = L.ruido(0.0038, 0.0105, 0.4)
    china = paso(0.6, 1.4, gordo) * salt
    h = h * (1 - 0.5 * salt) - salt * 0.0014 + china * 0.0010 + reb * 0.00035
    h = (h - poro * 0.0009 - cuart * 0.0008 - raja * 0.0020 - asoma * 0.0004 + asoma * arena * 0.00045).astype(F)
    ao = L.oclusion(h, 0.015, 8)
    claro, oscuro = np.array([0.312, 0.302, 0.282], F), np.array([0.178, 0.170, 0.157], F)
    mancha = L.rango(L.ruido(0.05, 1.3, 1.9) + 0.2 * fina)
    col = mezcla(claro, oscuro, paso(0.15, 1.0, mancha) * 0.26)
    zona = L.rango(L.ruido(0.25, 1.6, 2.2) + 0.15 * med)                  # amasadas de tono distinto y rodales de humedad
    cerco = np.exp(-((zona - 0.66) / 0.022) ** 2)
    col = col * (1.03 - 0.11 * paso(0.2, 0.9, zona) - 0.035 * cerco)[..., None]
    col = col * (1 + 0.070 * tl * (1 - 0.6 * asoma) + 0.018 * med + 0.03 * fina + 0.035 * grano)[..., None]
    col = mezcla(col, np.array([0.272, 0.250, 0.216], F), asoma * 0.32)
    col = mezcla(col, np.array([0.170, 0.160, 0.142], F), asoma * arena * 0.35)
    col = mezcla(col, np.array([0.238, 0.216, 0.184], F) * (1 + 0.07 * fina)[..., None], salt * 0.85)
    cg = L.rango(L.ruido(0.010, 0.030, 0.5))[..., None]
    cg = np.where(cg < 0.5, np.array([0.150, 0.146, 0.138], F), np.where(cg < 0.8, np.array([0.265, 0.215, 0.160], F), np.array([0.43, 0.415, 0.385], F)))
    col = mezcla(col, cg, china * 0.75)
    col = mezcla(col, claro * 1.12, reb * 0.25)
    den, ori = cercos(L, 0.09)
    col = col * (1 - 0.12 * den - 0.13 * ori)[..., None]
    den, ori = cercos(L, 0.02, 0.16)
    col = mezcla(col, np.array([0.110, 0.098, 0.082], F), 0.42 * den)
    halo = L.borroso(raja, 0.006)
    col = col * (1 - 0.35 * np.clip(halo * 3, 0, 1))[..., None]               # la tierra se cría a los lados de la raja
    col = mezcla(col, np.array([0.115, 0.100, 0.080], F), np.clip(cuart * 0.75 + raja * 0.90 + poro * 0.6, 0, 0.92))
    col = mezcla(col, np.array([0.55, 0.54, 0.51], F), paso(2.6, 3.0, L.ruido(0.006, 0.025, 1.0)) * 0.5)      # gotas de cal
    rough = 0.72 + 0.16 * asoma + 0.17 * salt * (1 - asoma) + 0.05 * (mancha - 0.5) + 0.03 * np.clip(tl, -1, 1) + 0.02 * grano + 0.1 * cuart
    guardar('alb_src_cemento', L, col, h, rough, ao)


# ------------------------------------------------------------------------------------------------ tierra
def tierra():
    """Tierra parda de esquisto: costra seca, china y lajas sueltas medio enterradas, paja y hierba seca (fotos 010, 053, 061)."""
    L = Lienzo(3.6, 1492)
    r, n = L.rng, L.n
    onda, bulto = L.ruido(0.25, 1.2, 2.2), L.ruido(0.04, 0.25, 2.0)
    terron, fina, grano = L.ruido(0.010, 0.05, 1.4), L.ruido(0.003, 0.014, 0.9), L.ruido(0.0018, 0.006, 0.4)
    suelta = L.rango(L.ruido(0.08, 0.9, 1.8) + 0.3 * terron)                # 0 costra pisada … 1 tierra suelta con china
    h = onda * 0.0050 + bulto * 0.0022 + terron * 0.0010 * (0.35 + suelta) + fina * 0.00022 * (0.4 + suelta) + grano * 0.00003
    suelo = h.copy()
    seca, umbra, clara = np.array([0.262, 0.202, 0.142], F), np.array([0.172, 0.130, 0.090], F), np.array([0.325, 0.266, 0.196], F)
    tono = L.rango(L.ruido(0.012, 1.3, 1.6) + 0.35 * terron)
    col = mezcla(seca, umbra, paso(0.45, 1.0, tono) * 0.75)
    col = mezcla(col, clara, paso(0.4, 1.0, 1 - tono) * 0.55)
    col = col * (0.90 + 0.09 * terron + 0.12 * fina + 0.08 * grano)[..., None]
    rough = np.full((n, n), 0.95, F)
    gama = np.array([[0.182, 0.170, 0.150], [0.222, 0.200, 0.166], [0.150, 0.138, 0.119], [0.240, 0.193, 0.138], [0.300, 0.276, 0.232], [0.196, 0.150, 0.106]], F)
    gp = [0.26, 0.26, 0.16, 0.16, 0.08, 0.08]
    hoja = L.ruido(0.004, 0.03, 1.2)

    def piedra(x, y, a, b, alto, enterrada, laja):
        nonlocal h, col
        ix, X, Y = L.ventana(x, y, a * 1.25)
        t = r.uniform(0, TAU)
        ct, st = np.cos(t), np.sin(t)
        u, v = X * ct + Y * st, -X * st + Y * ct
        jj, ii = int(y / L.px) % n, int(x / L.px) % n
        base = L_base[jj, ii]
        oy, ox = r.integers(0, n, 2)
        f = hoja[np.ix_((ix[0].ravel() + oy) % n, (ix[1].ravel() + ox) % n)]
        if laja:                                                         # polígono irregular de canto vivo
            m = int(r.integers(5, 8))
            d = np.full(X.shape, -1.0, F)
            for q in range(m):
                w = (q + r.uniform(-0.28, 0.28)) * TAU / m
                nx, ny = np.cos(w), np.sin(w)
                d = np.maximum(d, u * nx + v * ny - np.hypot(a * nx, b * ny) * r.uniform(0.74, 1.0))
            d = d + f * 0.0010
            top = np.clip(-d / 0.0045, 0, 1) ** 0.6 * alto + f * 0.0007 + u * r.normal(0, 0.05) + v * r.normal(0, 0.06)
        else:
            q = (np.abs(u / a) ** 2.3 + np.abs(v / b) ** 2.3)
            top = np.sqrt(np.clip(1.0 - q + f * 0.05, 0, 1)) * alto
            d = np.where(q < 1.05, -1.0, 1.0)
        z = base + top - enterrada * alto
        H = h[ix]
        g = (d < 0) & (z > H)
        if not g.any():
            return
        c = gama[r.choice(6, p=gp)] * np.exp(r.normal(0, 0.20))
        polvo = np.clip(0.12 + 0.62 * paso(0.004, 0.0, z - H) + 0.10 * f, 0, 0.9)[..., None]
        C = col[ix]
        cc = c * (1 + 0.09 * f)[..., None]
        C[g] = (cc * (1 - polvo) + seca * polvo)[g]
        col[ix] = C
        H[g] = z[g]
        h[ix] = H
        R = rough[ix]
        R[g] = 0.80
        rough[ix] = R

    L_base = L.borroso(suelo, 0.01)
    for _ in range(11000):                                                 # china
        x, y = r.uniform(0, L.T, 2)
        if suelta[int(y / L.px) % n, int(x / L.px) % n] < r.uniform(0.1, 1.0):
            continue
        a = min(0.020, 0.0042 * np.exp(abs(r.normal(0, 0.6))))
        piedra(x, y, a, a * r.uniform(0.55, 0.95), a * r.uniform(0.7, 1.1), r.uniform(0.2, 0.6), False)
    for _ in range(620):                                                  # guijarros
        x, y = r.uniform(0, L.T, 2)
        a = r.uniform(0.012, 0.028)
        piedra(x, y, a, a * r.uniform(0.6, 0.95), a * r.uniform(0.6, 0.9), r.uniform(0.3, 0.7), False)
    for _ in range(290):                                                  # lajas de esquisto
        x, y = r.uniform(0, L.T, 2)
        a = np.clip(r.lognormal(np.log(0.034), 0.45), 0.018, 0.085)
        piedra(x, y, a, a * r.uniform(0.45, 0.85), r.uniform(0.005, 0.012), r.uniform(0.15, 0.6), True)
    # paja y hierba seca: matojos aplastados y briznas sueltas
    mata = paso(0.50, 0.92, L.rango(L.ruido(0.10, 0.7, 1.9)))
    puestas = 0
    while puestas < 5200:
        x, y = r.uniform(0, L.T, 2)
        m = mata[int(y / L.px) % n, int(x / L.px) % n]
        if r.random() > 0.06 + 0.94 * m:
            continue
        puestas += 1
        l, w = r.uniform(0.010, 0.030) if r.random() < 0.55 else r.uniform(0.03, 0.095), r.uniform(0.0008, 0.0015)
        ix, X, Y = L.ventana(x, y, l / 2 + 0.003)
        t, cur = r.uniform(0, TAU), r.normal(0, 3.0)
        u, v = X * np.cos(t) + Y * np.sin(t), -X * np.sin(t) + Y * np.cos(t)
        v = v - cur * (u * u - l * l / 12)
        g = (np.abs(v) < w) & (np.abs(u) < l / 2)
        c = np.array([0.470, 0.385, 0.235], F) * np.exp(r.normal(0, 0.18)) * np.array([1, r.uniform(0.92, 1.03), r.uniform(0.8, 1.05)], F)
        C = col[ix]
        C[g] = c * (0.82 + 0.3 * (1 - np.abs(v[g]) / w))[:, None]
        col[ix] = C
        H = h[ix]
        H[g] = H[g] + 0.0011 * np.sqrt(np.clip(1 - (v[g] / w) ** 2, 0, 1)) + 0.0004
        h[ix] = H
    ao = L.oclusion(h, 0.04)
    col = col * (0.52 + 0.48 * paso(0.3, 0.97, ao))[..., None]
    guardar('alb_src_tierra', L, col, h, rough, ao, L.borroso(h - onda * 0.0050, 0.0012), 0.8)


TODO = dict(adoquin=adoquin, canto=canto, bancal=bancal, losa=losa, hormigon=hormigon, cemento=cemento, tierra=tierra)


def main():
    global N
    a = sys.argv[1:]
    if '--n' in a:
        i = a.index('--n')
        N = int(a[i + 1])
        del a[i:i + 2]
    for k in a or TODO:
        t = time.time()
        TODO[k]()
        print(f'{k}: {time.time() - t:.0f} s', flush=True)


if __name__ == '__main__':
    main()
