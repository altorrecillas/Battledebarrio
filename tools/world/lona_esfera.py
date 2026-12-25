#!/usr/bin/env python3
"""Lona de la Esfera (cúpula geodésica de Miami Platja): atlas propio de paños triangulares, original y calculado aquí.

  nice -n 10 env OMP_NUM_THREADS=3 python3 -P tools/world/lona_esfera.py [--vista carpeta]

Salida (borrador, no public/): assets/env/textures/mp_esfera_lona/{albedo,normal,orm}.webp y detail/lona.jpg

El atlas mide 4 × 4 m a 512 píxeles por metro: 24 paños distintos en 4 filas de 6, alternando punta arriba y punta abajo.
  fila 0: paños de la cima (casi tumbados: polvo, cercos de agua, resina)     fila 1: hombro
  fila 2: media altura                                                        fila 3: pie (salpicadura, roces, verdín)
Cada paño es un triángulo de tela sujeto por los tres lados: las arrugas salen de resolver la tela (tejido que sobra a lo
largo del borde y va tirante hacia dentro), no de un ruido. ORM: R oclusión, G rugosidad, B luz que deja pasar la tela.
"""
import math
import os
import sys

import numpy as np

try:
    from PIL import Image
except ImportError:                      # dentro de Blender solo hacen falta las medidas del atlas
    Image = None

RAIZ = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..'))
BORRADOR = os.environ.get('BDB_BORRADOR') or os.path.expanduser('~/.local/share/battledebarrio-taller/miami/corte/borrador')
TEX = os.path.join(BORRADOR, 'assets', 'env', 'textures')

LADO, ALTO = 1.02, 1.02 * math.sqrt(3) / 2        # triángulo patrón (m)
ATLAS, FILAS, COLUMNAS = 4.0, 4, 6
PASO_X, X0, Y0, PASO_Y = 0.575, 0.045, 0.055, 0.985     # sitio de cada paño en el atlas (m); los vecinos se encajan punta con punta
N_TELA = 96


def esquinas(fila, col):
    """Las tres esquinas (X, Y) en metros desde la esquina superior izquierda del atlas: base izquierda, base derecha y punta.
    Columnas pares: punta arriba (base abajo); impares: punta abajo."""
    x, y = X0 + col * PASO_X, Y0 + fila * PASO_Y
    if col % 2 == 0:
        return (x, y + ALTO), (x + LADO, y + ALTO), (x + LADO / 2, y)
    return (x, y), (x + LADO, y), (x + LADO / 2, y + ALTO)


# ------------------------------------------------------------------------------------------------ ruido
def espectral(r, forma, beta, fmin=0.0, fmax=None, aniso=(1.0, 1.0)):
    h, w = forma
    F = np.fft.rfft2(r.standard_normal((h, w)).astype(np.float32))
    ky, kx = np.fft.fftfreq(h)[:, None] * h, np.fft.rfftfreq(w)[None, :] * w
    k = np.sqrt((kx * aniso[0]) ** 2 + (ky * aniso[1]) ** 2)
    k[0, 0] = 1
    a = k ** (-beta / 2)
    if fmin:
        a *= 1 - np.exp(-(k / fmin) ** 2)
    if fmax:
        a *= np.exp(-(k / fmax) ** 2)
    a[0, 0] = 0
    f = np.fft.irfft2(F * a, s=(h, w))
    return ((f - f.mean()) / (f.std() + 1e-9)).astype(np.float32)


def borra(a, s):
    ky, kx = np.fft.fftfreq(a.shape[0])[:, None], np.fft.rfftfreq(a.shape[1])[None, :]
    return np.fft.irfft2(np.fft.rfft2(a) * np.exp(-2 * (np.pi * s) ** 2 * (kx ** 2 + ky ** 2)), s=a.shape).astype(np.float32)


def paso(a, b, x):
    t = np.clip((x - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


# ------------------------------------------------------------------------------------------------ la tela
def tela(sem, n=N_TELA):
    """Altura (m) de la tela en una rejilla triangular de n divisiones: H[i, j], con i + j <= n (i hacia la base derecha, j hacia la punta)."""
    r = np.random.default_rng(sem)
    A, B_, C = np.array([0, 0.]), np.array([LADO, 0.]), np.array([LADO / 2, ALTO])
    T = [(B_ - A) / LADO, (C - B_) / LADO, (A - C) / LADO]                      # tangentes de los tres lados
    N = [np.array([-t[1], t[0]]) for t in T]                                    # hacia dentro
    O = [A, B_, C]
    fases = r.uniform(0, 6.28, (3, 6))
    frec = r.uniform(2.0, 9.0, (3, 6))
    fuerza = r.uniform(0.55, 1.25, 3) * np.where(r.random(3) < 0.25, 0.35, 1.0)     # a veces un lado queda casi liso
    diag, k_diag = r.uniform(0, math.pi), r.uniform(0.0, 0.0022)                    # y un tirón cruzado de lado a lado
    tirantez = r.uniform(0.0016, 0.0030)

    def malla(m):
        i, j = np.meshgrid(np.arange(m + 1), np.arange(m + 1), indexing='ij')
        P = A + (B_ - A) * (i / m)[..., None] + (C - A) * (j / m)[..., None]
        return i, j, P, (i + j) <= m

    def reposo(P0, P1):
        d = P1 - P0
        L = np.linalg.norm(d, axis=-1)
        u = d / np.maximum(L, 1e-9)[..., None]
        q = (P0 + P1) / 2
        e = np.zeros(L.shape)
        for k in range(3):
            s = (q - O[k]) @ T[k]
            w = (q - O[k]) @ N[k]
            onda = sum(np.sin(frec[k, m] * s / LADO * 2 * np.pi + fases[k, m]) for m in range(6)) / 3.2
            a = 0.0125 * fuerza[k] * np.clip(0.62 + 0.55 * onda, 0, 1.6)
            v = np.exp(-(np.clip(w, 0, None) / 0.17) ** 1.4)
            e += v * (a * (u @ T[k]) ** 2) - tirantez * (u @ N[k]) ** 2 * (0.4 + 0.6 * v)
        g = np.array([math.cos(diag), math.sin(diag)])
        return L * (1 + e + k_diag * (u @ g) ** 2)

    Z = None
    for m, vueltas in ((24, 500), (48, 700), (n, 1100)):
        i, j, P, ok = malla(m)
        X = np.dstack([P, np.zeros(P.shape[:2])]).astype(np.float64)
        if Z is None:
            z = r.standard_normal((m + 1, m + 1)) * 0.0010
        else:                                                            # de la malla gruesa a la fina
            k = np.arange(m + 1) / 2
            a = np.floor(k).astype(int).clip(0, m // 2 - 1)
            f = k - a
            G = Z.copy()
            for t in range(m // 2 + 1):                                  # al otro lado de la diagonal, el espejo
                for q in range(m // 2 + 1):
                    if t + q > m // 2:
                        G[t, q] = -Z[max(0, m // 2 - q), max(0, m // 2 - t)]
            z = (G[a][:, a] * (1 - f)[None, :] + G[a][:, a + 1] * f[None, :]) * (1 - f)[:, None] + (G[a + 1][:, a] * (1 - f)[None, :] + G[a + 1][:, a + 1] * f[None, :]) * f[:, None]
            z = z + r.standard_normal(z.shape) * 0.0002
        fijo = (i == 0) | (j == 0) | (i + j == m)
        X[..., 2] = np.where(fijo | ~ok, 0, z)
        muelles = []
        for (di, dj, dura) in ((1, 0, 1.0), (0, 1, 1.0), (1, -1, 1.0), (2, 0, .10), (0, 2, .10), (2, -2, .10)):
            if dj < 0:
                s0, s1 = (slice(0, m + 1 - di), slice(-dj, m + 1)), (slice(di, m + 1), slice(0, m + 1 + dj))
            else:
                s0, s1 = (slice(0, m + 1 - di), slice(0, m + 1 - dj)), (slice(di, m + 1), slice(dj, m + 1))
            v = ok[s0] & ok[s1]
            muelles.append((s0, s1, reposo(P[s0], P[s1]), v[..., None] * dura, di + abs(dj) > 2 or di == 2))
        libre = (ok & ~fijo)[..., None]
        V = np.zeros_like(X)
        for it in range(vueltas):
            D, W = np.zeros_like(X), np.zeros(X.shape[:2] + (1,))
            for s0, s1, L, k, dobla in muelles:
                d = X[s1] - X[s0]
                l_ = np.linalg.norm(d, axis=-1, keepdims=True)
                c = (l_ - L[..., None]) / np.maximum(l_, 1e-9)
                if dobla:
                    c = np.minimum(c, 0) * 1.0                           # solo se opone a doblarse
                q = d * c * 0.5 * k
                D[s0] += q
                D[s1] -= q
                W[s0] += k
                W[s1] += k
            paso_ = D / np.maximum(W, 1e-6) * 1.55
            V = V * 0.86 + paso_ * 0.5
            X += V * libre
        Z = X[..., 2]
    return Z


def en_pixeles(Z, U, V):
    """Lee la rejilla de la tela en coordenadas del paño (U a lo largo de la base, V hacia la punta, en metros)."""
    n = Z.shape[0] - 1
    j = np.clip(V / ALTO, 0, 1) * n
    i = np.clip((U - V / ALTO * LADO / 2) / LADO, 0, 1) * n
    s = i + j
    fuera = s > n
    i, j = np.where(fuera, i * n / np.maximum(s, 1e-6), i), np.where(fuera, j * n / np.maximum(s, 1e-6), j)
    a, b = np.floor(i).astype(int).clip(0, n - 1), np.floor(j).astype(int).clip(0, n - 1)
    f, g = (i - a).astype(np.float32), (j - b).astype(np.float32)
    # triángulo inferior o superior de la celda: así la diagonal del paño no lee fuera de la tela
    p = (f + g) <= 1
    z00, z10, z01, z11 = Z[a, b], Z[a + 1, b], Z[a, b + 1], Z[np.minimum(a + 1, n), np.minimum(b + 1, n)]
    return np.where(p, z00 + (z10 - z00) * f + (z01 - z00) * g, z11 + (z01 - z11) * (1 - f) + (z10 - z11) * (1 - g)).astype(np.float32)


# ------------------------------------------------------------------------------------------------ el atlas
def pinta(px=1024, res=2048):
    """px: píxeles por metro al calcular (luego se reduce a `res`)."""
    n = int(ATLAS * px)
    r = np.random.default_rng(4417)
    H = np.zeros((n, n), np.float32)                                    # relieve fino (m)
    alb = np.empty((n, n, 3), np.float32)
    alb[:] = (0.80, 0.70, 0.53)                                         # crema (#e6d9bd, lineal)
    rug = np.full((n, n), 0.60, np.float32)
    luz = np.full((n, n), 0.86, np.float32)
    ao = np.ones((n, n), np.float32)
    yy, xx = np.mgrid[0:n, 0:n].astype(np.float32) / px

    # nubes de la tela y del teñido, comunes a todo el atlas
    tono = espectral(r, (n // 4, n // 4), 2.4, 3)
    fino = espectral(r, (n // 2, n // 2), 1.2, 60, 700)
    sube = lambda a: np.asarray(Image.fromarray(a).resize((n, n), Image.BICUBIC))  # noqa: E731
    tono, fino = sube(tono), sube(fino)
    # veta del recubrimiento: a lo largo del rollo, se ve sobre todo al trasluz
    veta = sube(espectral(r, (n // 4, n // 4), 1.0, 20, 260, (.06, 1.0)))
    luz += 0.022 * tono + 0.018 * veta + 0.012 * fino
    alb *= (1 + 0.018 * tono + 0.008 * fino)[..., None]
    H += (0.00002 * fino + 0.00006 * espectral_medio(r, n, sube))

    churre_a = sube(espectral(r, (n // 4, n // 4), 1.7, 9, 60, (.10, 1.6)))   # vetas verticales del agua
    churre_b = sube(espectral(r, (n // 4, n // 4), 2.0, 3, 40, (.45, 1.3)))
    grano = sube(espectral(r, (n // 2, n // 2), 1.0, 90, 900))
    nube = sube(espectral(r, (n // 8, n // 8), 2.6, 2, 60))

    for f in range(FILAS):
        for c in range(COLUMNAS):
            ea, eb, ec = esquinas(f, c)
            arriba = c % 2 == 0
            x0, x1 = int((ea[0] - .03) * px), int((eb[0] + .03) * px)
            y0, y1 = int((min(ea[1], ec[1]) - .03) * px), int((max(ea[1], ec[1]) + .03) * px)
            x0, y0, x1, y1 = max(0, x0), max(0, y0), min(n, x1), min(n, y1)
            S = np.s_[y0:y1, x0:x1]
            U = xx[S] - ea[0]
            V = (ea[1] - yy[S]) if arriba else (yy[S] - ea[1])            # altura sobre la base, hacia la punta
            # distancia a cada lado (positiva dentro)
            d0 = V
            d1 = ((LADO - U) * ALTO - V * LADO / 2) / LADO               # lado base derecha → punta
            d2 = (U * ALTO - V * LADO / 2) / LADO                        # lado punta → base izquierda
            D = np.minimum(np.minimum(d0, d1), d2)
            m = D > -0.028                                                # se pinta un poco más allá del borde (sangrado)
            sem = 100 + f * 10 + c
            rr = np.random.default_rng(sem)
            h = borra_local(en_pixeles(tela(sem), U, V), px * .0045)      # la rejilla de la tela es de 1 cm: se redondea
            sur = V if arriba else ALTO - V                               # 0 en lo más bajo del paño, ALTO en lo más alto

            # --- confección: dobladillo soldado y dos costuras de pespunte en cada lado, refuerzo en las esquinas
            dob = paso(0.0475, 0.0455, D)
            h = h + 0.0007 * dob
            t_ = np.where(d0 == D, U, np.where(d1 == D, (U * .5 + V * .866), (V * .866 - U * .5)))
            for q in (0.041, 0.0335):
                sur_ = np.exp(-((D - q) / 0.0016) ** 2)
                punto = 0.5 + 0.5 * np.cos(t_ * 2 * np.pi / 0.0042)
                h = h - 0.00055 * sur_ * (0.45 + 0.55 * punto)
                hilo = np.exp(-((D - q) / 0.0008) ** 2) * paso(.35, .6, punto)
                h = h + 0.0004 * hilo
                alb[S] = np.where(m[..., None], alb[S] * (1 + 0.10 * hilo[..., None]) * (1 - 0.12 * (sur_ * (1 - hilo))[..., None]), alb[S])
            pas = np.full(D.shape, 1.0, np.float32)
            pas = pas * (1 - 0.42 * dob)
            esq = np.minimum(np.minimum(np.hypot(U, V), np.hypot(U - LADO, V)), np.hypot(U - LADO / 2, V - ALTO))
            ref = paso(0.150, 0.147, esq)
            h = h + 0.0006 * ref * (1 - dob)
            h = h - 0.0005 * np.exp(-((esq - 0.140) / 0.0016) ** 2) * (0.5 + 0.5 * np.cos(np.arctan2(V, U) * 210))
            pas = pas * (1 - 0.45 * ref * (1 - dob))
            # unión de dos anchos de rollo en uno de cada tres: solape soldado de 28 mm
            if (f * COLUMNAS + c) % 3 == 1:
                a_ = rr.uniform(-.5, .5) * (0.3 if f < 3 else .1) + (0 if rr.random() < .6 else math.pi / 3)
                q = (U - LADO / 2) * -math.sin(a_) + (V - ALTO * rr.uniform(.3, .45)) * math.cos(a_)
                sol = paso(-.0145, -.0135, q) * paso(.0145, .0135, q)
                h = h + 0.0007 * sol
                pas = pas * (1 - 0.50 * sol)
                alb[S] *= (1 - 0.05 * np.exp(-((np.abs(q) - .0145) / .0012) ** 2))[..., None]
            # un parche soldado
            if (f, c) in ((1, 3), (2, 0), (3, 4)):
                px_, py_ = LADO * rr.uniform(.42, .58), ALTO * rr.uniform(.28, .42)
                g_ = rr.uniform(0, 1)
                qx, qy = (U - px_) * math.cos(g_) + (V - py_) * math.sin(g_), -(U - px_) * math.sin(g_) + (V - py_) * math.cos(g_)
                R = np.hypot(np.maximum(np.abs(qx) - .055, 0), np.maximum(np.abs(qy) - .035, 0))
                par = paso(.0225, .0215, R)
                h = h + .0007 * par
                pas = pas * (1 - .55 * par)
                alb[S] = alb[S] * (1 + par[..., None] * np.array([.06, .08, .12], np.float32)) * (1 - .10 * np.exp(-((R - .022) / .0014) ** 2))[..., None]
            luz[S] = np.where(m, luz[S] * pas, luz[S])

            # --- suciedad según dónde va el paño
            zona = [dict(polvo=.62, churre=.16, verdin=.10, pie=.0, cerco=2), dict(polvo=.34, churre=.52, verdin=.16, pie=.05, cerco=1),
                    dict(polvo=.16, churre=.72, verdin=.18, pie=.18, cerco=0), dict(polvo=.14, churre=.46, verdin=.40, pie=.85, cerco=0)][f]
            suc = np.zeros(D.shape, np.float32)
            # el agua se para en el borde de abajo del paño: ahí queda la raya sucia
            if arriba:
                borde_bajo = d0
            else:
                borde_bajo = np.minimum(d1, d2)
            acum = np.exp(-np.clip(borde_bajo - .026, 0, None) / (.020 + .030 * paso(-.5, 1.5, churre_b[S]))) * paso(-1.2, 1.2, nube[S] + .4)
            suc += acum * (.45 + .4 * zona['churre'])
            # churretes que bajan desde el borde de arriba
            arr = np.minimum(d1, d2) if arriba else d0
            baja = np.exp(-np.clip(arr - .02, 0, None) / (.16 + .22 * paso(-.6, 1.4, churre_b[S])))
            suc += paso(.35, 1.9, churre_a[S] + .55 * nube[S]) * (.25 + .75 * baja) * zona['churre'] * .62
            # polvo en las arrugas hondas y por todo lo tumbado
            hondo = np.clip(-(h - borra_local(h, px * .02)) / .0012, 0, 1)
            suc += hondo * .16 + zona['polvo'] * .34 * paso(-1.4, 1.6, nube[S] + .35 * grano[S])
            # pie: salpicadura de tierra y roces
            if zona['pie']:
                sal = paso(.62, .0, sur) * paso(-.9, 1.4, nube[S] * .7 + grano[S] * .5)
                suc += sal * zona['pie'] * .62
            suc = np.clip(suc, 0, 1)
            pardo = np.array([.36, .29, .20], np.float32)
            K = (1 - suc[..., None] * .74 * (1 - pardo))
            # verdín y moho: puntitos agrupados
            mo = paso(1.35, 2.2, grano[S] + .9 * nube[S] + 1.3 * acum) * zona['verdin']
            K = K * (1 - mo[..., None] * (1 - np.array([.24, .26, .19], np.float32)) * .8)
            # cercos de agua secos en los tumbados
            for _ in range(zona['cerco']):
                qx, qy = LADO * rr.uniform(.3, .7), ALTO * rr.uniform(.2, .5)
                R = np.hypot(U - qx, (V - qy) * rr.uniform(.8, 1.3)) + .018 * nube[S]
                for ra in (rr.uniform(.07, .16), rr.uniform(.04, .06)):
                    ani = np.exp(-((R - ra) / .006) ** 2) * .17 * paso(-.8, 1.0, churre_b[S]) + paso(ra, ra * .5, R) * .08
                    K = K * (1 - ani[..., None] * (1 - np.array([.52, .43, .30], np.float32)) * .55)
            # resina de los pinos y excremento de pájaro
            for _ in range([5, 3, 1, 1][f]):
                qx, qy = LADO * rr.uniform(.2, .8), ALTO * rr.uniform(.1, .6)
                R = np.hypot(U - qx, V - qy) * (1 + .25 * grano[S] * .3)
                ra = rr.uniform(.0025, .007)
                go = paso(ra, ra * .6, R)
                if rr.random() < .35:
                    alb[S] = alb[S] * (1 - go[..., None]) + go[..., None] * np.array([.80, .80, .76], np.float32)
                    h = h + go * .0006
                else:
                    K = K * (1 - go[..., None] * np.array([.55, .72, .90], np.float32))
                    h = h + go * .0008
                luz[S] = luz[S] * (1 - .6 * go)
            # el sol come el color en lo que mira arriba
            palido = [.22, .16, .07, .0][f]
            alb[S] = np.where(m[..., None], (alb[S] * (1 - palido) + palido * np.array([.86, .80, .68], np.float32)) * K, alb[S])
            rug[S] = np.where(m, np.clip(rug[S] + .22 * suc + .10 * mo - .05 * dob, .3, .97), rug[S])
            luz[S] = np.where(m, luz[S] * (1 - .55 * suc) * (1 - .6 * mo), luz[S])
            # detrás va el tubo, a 4 cm: tapa luz junto al borde
            luz[S] = np.where(m, luz[S] * (.50 + .50 * paso(.012, .075, D)), luz[S])
            ao[S] = np.where(m, (.55 + .45 * paso(.018, .050, D)) * np.clip(1 - .22 * hondo, 0, 1), ao[S])
            H[S] = np.where(m, H[S] + h, H[S])
        print(f'[lona] fila {f + 1} de {FILAS}', flush=True)

    # normal OpenGL (+Y hacia arriba en la imagen)
    gx = (np.roll(H, -1, 1) - np.roll(H, 1, 1)) * px / 2
    gy = (np.roll(H, -1, 0) - np.roll(H, 1, 0)) * px / 2
    nz = 1 / np.sqrt(gx ** 2 + gy ** 2 + 1)
    nor = np.stack([-gx * nz, gy * nz, nz], -1)
    k = n // res
    red = lambda a: a.reshape(res, k, res, k, -1).mean((1, 3)).squeeze()  # noqa: E731
    nor = red(nor)
    nor /= np.linalg.norm(nor, axis=-1, keepdims=True)
    alb, orm = red(alb), np.stack([red(ao), red(rug), np.clip(red(luz), 0, 1)], -1)
    return np.clip(alb, 0, 1), nor, np.clip(orm, 0, 1), H


def espectral_medio(r, n, sube):
    return sube(espectral(r, (n // 4, n // 4), 2.0, 30, 200))


def borra_local(a, s):
    p = int(s * 3)
    return borra(np.pad(a, p, mode='edge'), s)[p:-p, p:-p]


def srgb(a):
    return np.where(a <= .0031308, a * 12.92, 1.055 * np.power(np.maximum(a, 1e-6), 1 / 2.4) - .055)


def guarda(a, ruta, **k):
    os.makedirs(os.path.dirname(ruta), exist_ok=True)
    im = Image.fromarray((np.clip(a, 0, 1) * 255 + .5).astype(np.uint8))
    im.save(ruta + '.tmp~', format=k.pop('formato', 'WEBP'), **k)
    os.replace(ruta + '.tmp~', ruta)
    print(f'[lona] {ruta} {im.size} {os.path.getsize(ruta) / 1024:.0f} KB')


# ------------------------------------------------------------------------------------------------ detalle cercano
def detalle():
    """detail/lona.jpg: 25 cm de tela recubierta a 0,25 mm por píxel. R, G normal; B cresta (0,5 neutro). Se repite sin costura."""
    n, hilos = 1024, 220                                                 # hilos de 1,1 mm
    r = np.random.default_rng(91)
    y, x = np.mgrid[0:n, 0:n].astype(np.float32) / n * hilos * 2 * np.pi
    on = espectral(r, (n, n), 2.0, 2, 30) * .5
    ur, tr = np.cos(x / 1 + on * .5), np.cos(y + on.T * .5)
    par = (np.floor(x / (2 * np.pi)) + np.floor(y / (2 * np.pi))) % 2
    h = (.5 + .5 * ur) ** .6 * np.where(par > 0, 1, .45) + (.5 + .5 * tr) ** .6 * np.where(par > 0, .45, 1)
    h = borra(h, 1.1)                                                     # el recubrimiento redondea la trama
    h = (h - h.mean()) / h.std()
    h = h * (1 + .25 * espectral(r, (n, n), 1.8, 4, 60)) + .9 * espectral(r, (n, n), 1.4, 12, 220)
    # algunos hilos gordos
    for _ in range(26):
        a = r.integers(0, n)
        L = r.integers(120, 700)
        o = r.integers(0, n)
        v = np.zeros((n, n), np.float32)
        v[(np.arange(L) + o) % n, a] = 1
        h += 26 * borra(v if r.random() < .5 else v.T, 1.8)
    h = (h - h.mean()) / h.std()
    gx, gy = (np.roll(h, -1, 1) - np.roll(h, 1, 1)) * .16, (np.roll(h, -1, 0) - np.roll(h, 1, 0)) * .16
    nz = 1 / np.sqrt(gx ** 2 + gy ** 2 + 1)
    nor = np.stack([-gx * nz, gy * nz], -1)
    nor -= nor.mean((0, 1))
    b = h * .11
    b -= b.mean()
    guarda(np.dstack([nor * .5 + .5, b + .5]), os.path.join(TEX, 'detail', 'lona.jpg'), formato='JPEG', quality=92, subsampling=0)


def main():
    detalle()
    alb, nor, orm, _ = pinta()
    d = os.path.join(TEX, 'mp_esfera_lona')
    guarda(srgb(alb), os.path.join(d, 'albedo.webp'), quality=88, method=6)
    guarda(nor * .5 + .5, os.path.join(d, 'normal.webp'), quality=90, method=6)
    guarda(orm, os.path.join(d, 'orm.webp'), quality=88, method=6)
    print('[lona] color medio lineal', [round(float(v), 4) for v in alb.mean((0, 1))], 'luz media', round(float(orm[..., 2].mean()), 3))


if __name__ == '__main__':
    main()
