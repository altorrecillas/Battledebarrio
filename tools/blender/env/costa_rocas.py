#!/usr/bin/env python3
"""Rocas de las calas: bloques de conglomerado caídos del acantilado, con sus capas, su costra clara en visera, grietas, huecos y cantos que asoman.

    python3 tools/blender/env/costa_rocas.py [ids…]          GLB y fichas (no necesita Blender; sí Node, para simplificar)

Cada roca es un volumen en una rejilla de 4 cm (planos de rotura + capas + grietas + huecos); se saca su superficie, se le pone la UV en metros de los
materiales mp_conglomerado y mp_costra, los cantos grandes del dibujo se levantan de verdad con la altura de la propia textura, y se simplifica.
Las medidas sobre el suelo son EXACTAS las del trazado (largo en Z, ancho en X) porque son coberturas; COL sale de la misma malla: para la bala y para el
cuerpo la roca es lo que se ve. Pivote en el suelo; baja 45 cm para hundirse en arena o en cuesta.
Las texturas no van dentro: se leen de ../textures/<material>/, las mismas del nivel. COLOR_0 = oclusión y tono de cada capa (extras.tinte en el material).
Entorno: MP_SALIDA (carpeta de props), MP_TEXTURAS (carpeta textures donde está mp_conglomerado).  Todo es de creación propia.
"""
import json
import math
import os
import struct
import subprocess
import sys
import tempfile

import numpy as np

AQUI = os.path.dirname(os.path.abspath(__file__))
RAIZ = os.path.abspath(os.path.join(AQUI, '..', '..', '..'))
SALIDA = os.environ.get('MP_SALIDA', os.path.join(RAIZ, 'public', 'assets', 'env', 'props'))
TEXTURAS = os.environ.get('MP_TEXTURAS', os.path.join(SALIDA, '..', 'textures'))
FICHA = 'props_manifest.mas.R.json'
V = .04                                                    # lado de la casilla
HUNDE = .45
TESELA = {'mp_conglomerado': 3.0, 'mp_costra': 2.0}
CREC = 1.15                                                # cuánto sobresalen los cantos respecto al dibujo

# medidas = largo (Z), ancho (X), alto sobre el suelo. capas: inclinación del estrato al caer. costra: grosor de la visera (0 = sin ella)
ROCAS = {
    'mp_roca_alta_01': dict(medidas=(4.4, 2.8, 3.4), semilla=3, costra=.42, echada=(.10, -.05), esquinas=5, grietas=1, huecos=5, tris=6400, lejos=900, col=420),
    'mp_roca_alta_02': dict(medidas=(4.4, 2.8, 3.4), semilla=17, costra=0, echada=(-.24, .09), esquinas=6, grietas=2, huecos=6, tris=6400, lejos=900, col=420),
    'mp_roca_01': dict(medidas=(3.6, 2.6, 2.6), semilla=29, costra=.36, echada=(.08, .10), esquinas=5, grietas=1, huecos=5, tris=4800, lejos=700, col=340),
    'mp_roca_02': dict(medidas=(3.6, 2.6, 2.6), semilla=41, costra=0, echada=(-.22, .05), esquinas=6, grietas=1, huecos=5, tris=4800, lejos=700, col=340),
    'mp_roca_baja_01': dict(medidas=(2.6, 1.8, 1.2), semilla=53, costra=0, echada=(.10, .12), esquinas=5, grietas=1, huecos=3, tris=2400, lejos=420, col=220),
    'mp_roca_baja_02': dict(medidas=(2.6, 1.8, 1.2), semilla=67, costra=.30, echada=(-.07, -.08), esquinas=4, grietas=1, huecos=3, tris=2400, lejos=420, col=220),
    'mp_roca_baja_03': dict(medidas=(2.6, 1.8, 1.2), semilla=71, costra=0, echada=(.26, -.06), esquinas=6, grietas=1, huecos=3, tris=2400, lejos=420, col=220),
    # bloques pequeños para el pie del acantilado y los cortes (no son coberturas del trazado: los reparte cl_natura)
    'mp_bloque_01': dict(medidas=(1.05, .80, .62), semilla=83, costra=0, echada=(.2, .1), esquinas=5, grietas=0, huecos=1, tris=620, lejos=130, col=90, v=.025, hunde=.22),
    'mp_bloque_02': dict(medidas=(.72, .58, .40), semilla=97, costra=0, echada=(-.3, .2), esquinas=6, grietas=0, huecos=0, tris=420, lejos=90, col=60, v=.02, hunde=.16),
}


# ------------------------------------------------------------------------------------------------------------------------ ruido y volumen
def ruido3(p, lado, semilla):
    """Ruido de valores en el espacio, −1…1, con `lado` metros por celda (uno o tres valores)."""
    rng = np.random.default_rng(semilla)
    T = rng.uniform(-1, 1, (32, 32, 32)).astype(np.float32)
    q = p / np.asarray(lado, np.float32) + rng.uniform(0, 32, 3)
    i = np.floor(q).astype(np.int64)
    f = (q - i).astype(np.float32)
    f = f * f * (3 - 2 * f)
    s = 0
    for a in (0, 1):
        for b in (0, 1):
            for c in (0, 1):
                w = (f[..., 0] if a else 1 - f[..., 0]) * (f[..., 1] if b else 1 - f[..., 1]) * (f[..., 2] if c else 1 - f[..., 2])
                s = s + w * T[(i[..., 0] + a) % 32, (i[..., 1] + b) % 32, (i[..., 2] + c) % 32]
    return s


def smax(a, b, k):
    h = np.clip(.5 + .5 * (a - b) / k, 0, 1)
    return b + (a - b) * h + k * h * (1 - h)


def volumen(c, v):
    """Distancia aproximada (negativa dentro) y altura dentro de los estratos, en la rejilla."""
    L, A, H = c['medidas']
    hun = c.get('hunde', HUNDE)
    rng = np.random.default_rng(c['semilla'])
    e = H / 3.4                                            # todo lo que no son cantos encoge con la roca
    m = .42 * max(e, .5)
    ex = [np.arange(-A / 2 - m, A / 2 + m, v), np.arange(-hun - .12, H + m, v), np.arange(-L / 2 - m, L / 2 + m, v)]
    X = np.stack(np.meshgrid(*ex, indexing='ij'), -1).astype(np.float32)
    s = c['semilla'] * 10
    q = X + np.stack([ruido3(X, 1.1 * e + .25, s + k) for k in range(3)], -1) * (.13 * e + .01)
    x, y, z = q[..., 0], q[..., 1], q[..., 2]
    # planos de rotura: cuatro caras casi a plomo, esquinas quebradas y el lecho de arriba
    caras = [(0, A / 2), (math.pi / 2, L / 2), (math.pi, A / 2), (-math.pi / 2, L / 2)]
    for k in range(c['esquinas']):
        g = (k + rng.uniform(.2, .8)) * 2 * math.pi / c['esquinas'] + .4
        r = 1 / max(abs(math.cos(g)) / (A / 2), abs(math.sin(g)) / (L / 2))
        caras.append((g, r * rng.uniform(.80, .96)))
    d = np.full(x.shape, -9., np.float32)
    for g, r in caras:
        cae = rng.uniform(-.12, .16)                       # alguna cara se echa hacia fuera
        d = smax(d, (x * math.cos(g) + z * math.sin(g)) * math.cos(cae) + (y - H * .45) * math.sin(cae) - r, .05 * e + .015)
    t0, t1 = c['echada']
    ye = y + t0 * z + t1 * x                               # altura dentro del estrato
    techo = H + .02 + abs(t0) * L * .12
    bajo = H < 1.5 and H > 1                               # cobertura baja: lomo llano, que pare el tiro en todo su largo y no solo en la punta
    if bajo:
        techo = H + .02
        ye = np.where(y > H * .75, y + .03 * z - .02 * x + (ye - y) * .12, ye) if not c['costra'] else y + .03 * z - .02 * x
    d = smax(d, ye - techo, .05 * e + .012)
    for k in range(9):                                     # aristas desportilladas
        g, a = rng.uniform(0, 2 * math.pi), rng.uniform(.35, 1.1)
        r = 1 / max(abs(math.cos(g)) / (A / 2), abs(math.sin(g)) / (L / 2))
        n = (math.cos(g) * math.cos(a), math.sin(a), math.sin(g) * math.cos(a))
        h, q_ = H * rng.uniform(.80, 1.0), rng.uniform(.10, .30) * e
        if bajo:
            h, q_ = H, q_ * .35
        d = smax(d, x * n[0] + y * n[1] + z * n[2] - (r * math.cos(a) + h * n[1] - q_), .03)
    if H > 2:                                              # un escalón arriba: falta un trozo del lecho alto
        g = rng.uniform(0, 2 * math.pi)
        d = smax(d, np.minimum(ye - techo + .42 * e, (x * math.cos(g) + z * math.sin(g)) - .25 * A), .08)
    # capas: unas asoman, otras se comen
    yk, off = [-hun - .3], [0.]
    while yk[-1] < techo + .5:
        yk.append(yk[-1] + rng.uniform(.22, .62) * (e * .7 + .3))
        off.append(rng.uniform(.02, .10) if len(yk) % 2 else rng.uniform(-.17, -.04))
    yk, off = np.array(yk), np.array(off) * (e * .75 + .1)
    q_ = None
    if c['costra']:
        q_ = techo - c['costra'] * (1 + .35 * ruido3(X, 1.2 * e, s + 16))
        qm = techo - c['costra']
        n = yk < qm - .12
        yk, off = np.concatenate([yk[n], [qm - .10, qm + .02, techo + 1]]), np.concatenate([off[n], [-.13 * e - .02, .13 * e + .02, .13 * e + .02]])
    yc = ye + .10 * e * ruido3(X, 1.6 * e, s + 11) + .03 * e * ruido3(X, .5 * e, s + 12)
    if c['costra']:
        yc, q_ = yc + (qm - q_) * np.clip((yc - qm + .8) / .5, 0, 1), qm
    k = np.clip(np.searchsorted(yk, yc) - 1, 0, len(yk) - 2)
    f = np.clip((yc - yk[k]) / (yk[k + 1] - yk[k]), 0, 1)
    f = np.clip((f - .5) * 3.2 + .5, 0, 1)
    f = f * f * (3 - 2 * f)
    capa = off[k] * (1 - f) + off[k + 1] * f
    if c['costra']:                                        # la visera no es una tapa de mesa: aquí vuela, allí se ha roto
        capa = np.where(yc > q_ - .05, capa * np.clip(.55 + 1.25 * ruido3(X, (.9 * e, 3, .9 * e), s + 14), -.9, 1.35) - .05 * np.clip(ruido3(X, .28, s + 15) - .1, 0, 1), capa)
    d = d - capa * (.75 + .55 * ruido3(X, (1.3 * e, 9, 1.3 * e), s + 13))
    # grietas casi a plomo que parten el bloque
    for k_ in range(c['grietas']):
        g, r = rng.uniform(0, math.pi), rng.uniform(-.30, .30) * A
        w = .008 + .075 * np.clip((y / H - .25 * k_ - .12) * 1.3, 0, 1)    # se cierra hacia abajo
        p = np.abs(x * math.cos(g) + z * math.sin(g) * (1 if k_ else .35) - r + .30 * ruido3(X, .9, s + 20 + k_) + .10 * ruido3(X, .3, s + 25 + k_) + (y - H / 2) * rng.uniform(-.3, .3))
        d = np.maximum(d, np.minimum((w - p) * 1.0, d + .34 * e))
    # huecos del viento y cantos grandes que se soltaron
    for k_ in range(c['huecos']):
        g = rng.uniform(0, 2 * math.pi)
        r = 1 / max(abs(math.cos(g)) / (A / 2), abs(math.sin(g)) / (L / 2))
        R = rng.uniform(.16, .36) * (e * .8 + .2)
        ctr = np.array((math.cos(g) * r, rng.uniform(.18, .72) * H, math.sin(g) * r)) * (1.02, 1, 1.02)
        b = np.sqrt((((q - ctr) / np.array((1, .62, 1))) ** 2).sum(-1)) - R
        d = smax(d, -b * .8, .07 * e)
    d = d + .040 * ruido3(X, .42, s + 31) * (e * .7 + .3) + .020 * ruido3(X, .17, s + 32)
    blanda = 1 if q_ is None else np.clip((q_ - yc) / .06, 0, 1)
    # picado: la masa se deshace entre los cantos y deja alvéolos, a franjas
    al = np.clip(ruido3(X, (.36, .24, .36), s + 33) + .35 * ruido3(X, (1.3, .5, 1.3), s + 34) - .22, 0, 1)
    al = al * al / (al + .12)
    d = np.maximum(d, np.minimum(d + al * .26 * (e * .5 + .5) * blanda, .2))
    d = d - .16 * e * np.exp(-np.clip(y + .05, 0, None) / (.13 * e))    # el pie se abre un poco
    return ex, d.astype(np.float32), yc, qm if c['costra'] else None


def superficie(d, ex, v):
    """Superficie de nivel cero (redes de superficie): vértices y cuadros → triángulos hacia fuera."""
    o = np.array([e[0] for e in ex])
    s = d < 0
    nx, ny, nz = d.shape
    esq = [(a, b, c) for a in (0, 1) for b in (0, 1) for c in (0, 1)]
    cu = sum(s[a:nx - 1 + a, b:ny - 1 + b, c:nz - 1 + c].astype(np.int8) for a, b, c in esq)
    C = np.argwhere((cu > 0) & (cu < 8))
    num = np.full((nx - 1, ny - 1, nz - 1), -1, np.int64)
    num[tuple(C.T)] = np.arange(len(C))
    S, n = np.zeros((len(C), 3)), np.zeros(len(C))
    for i, p in enumerate(esq):
        for q in esq[i + 1:]:
            if sum(abs(a - b) for a, b in zip(p, q)) != 1:
                continue
            a, b = d[tuple((C + p).T)], d[tuple((C + q).T)]
            m = (a < 0) != (b < 0)
            t = np.where(m, a / np.where(m, a - b, 1), 0)
            S += m[:, None] * (np.array(p) + t[:, None] * (np.array(q) - np.array(p)))
            n += m
    P = o + (C + S / n[:, None]) * v
    T = []
    for e in range(3):
        a, b = [(1, 2), (2, 0), (0, 1)][e]
        sl0, sl1 = [slice(1, -1)] * 3, [slice(1, -1)] * 3
        sl0[e], sl1[e] = slice(0, -1), slice(1, None)
        s0, s1 = s[tuple(sl0)], s[tuple(sl1)]
        E = np.argwhere(s0 != s1)
        b0 = [1, 1, 1]
        b0[e] = 0
        E = E + b0
        dentro = s[tuple(E.T)]
        u, w = np.zeros(3, int), np.zeros(3, int)
        u[a], w[b] = 1, 1
        q = [num[tuple((E - j * u - k * w).T)] for j, k in ((0, 0), (1, 0), (1, 1), (0, 1))]
        q = np.stack(q, 1)
        q = np.where(dentro[:, None], q, q[:, ::-1])
        T += [q[:, [0, 1, 2]], q[:, [0, 2, 3]]]
    return P, np.concatenate(T)


def normales(P, T):
    n = np.cross(P[T[:, 1]] - P[T[:, 0]], P[T[:, 2]] - P[T[:, 0]])
    N = np.zeros_like(P)
    for k in range(3):
        np.add.at(N, T[:, k], n)
    return N / np.maximum(np.linalg.norm(N, axis=1, keepdims=True), 1e-12)


def alisa(P, T, vueltas, k=.5):
    E = np.unique(np.sort(np.concatenate([T[:, [0, 1]], T[:, [1, 2]], T[:, [2, 0]]]), 1), axis=0)
    n = np.bincount(E.ravel(), minlength=len(P))[:, None]
    for _ in range(vueltas):
        S = np.zeros_like(P)
        np.add.at(S, E[:, 0], P[E[:, 1]])
        np.add.at(S, E[:, 1], P[E[:, 0]])
        P = P + (S / np.maximum(n, 1) - P) * k
    return P


def lee3(D, ex, v, P):
    """Lee la rejilla D en los puntos P."""
    q = [np.clip((P[:, k] - ex[k][0]) / v, 0, D.shape[k] - 1.001) for k in range(3)]
    i = [a.astype(int) for a in q]
    f = [a - b for a, b in zip(q, i)]
    s = 0
    for a in (0, 1):
        for b in (0, 1):
            for c in (0, 1):
                s = s + (f[0] if a else 1 - f[0]) * (f[1] if b else 1 - f[1]) * (f[2] if c else 1 - f[2]) * D[i[0] + a, i[1] + b, i[2] + c]
    return s


_ALT = {}


def altura(mat, uv):
    """Relieve del dibujo en metros, con media cero."""
    if mat not in _ALT:
        from PIL import Image
        h = np.asarray(Image.open(os.path.join(TEXTURAS, mat, 'orm.jpg')).convert('RGB'), np.float32)[..., 2] / 255
        h = np.pad(h, 4, 'wrap')
        h = sum(h[4 + a:h.shape[0] - 4 + a, 4 + b:h.shape[1] - 4 + b] for a in range(-3, 4) for b in range(-3, 4)) / 49
        _ALT[mat] = (h - h.mean()) * {'mp_conglomerado': .048, 'mp_costra': .033}[mat]
    A = _ALT[mat]
    n = A.shape[0]
    x, y = np.mod(uv[:, 0], 1) * n - .5, np.mod(uv[:, 1], 1) * n - .5
    i, j = np.floor(x).astype(int), np.floor(y).astype(int)
    f, g = x - i, y - j
    return (A[j % n, i % n] * (1 - f) + A[j % n, (i + 1) % n] * f) * (1 - g) + (A[(j + 1) % n, i % n] * (1 - f) + A[(j + 1) % n, (i + 1) % n] * f) * g


# ------------------------------------------------------------------------------------------------------------------------ una roca
def esculpe(pid):
    c = ROCAS[pid]
    v = c.get('v', V)
    L, A, H = c['medidas']
    ex, d, yc, q0 = volumen(c, v)
    d[:, 0], d[0], d[-1], d[:, :, 0], d[:, :, -1], d[:, -1] = 1, 1, 1, 1, 1, 1
    P0, T = superficie(d, ex, v)
    P0 = alisa(P0, T, 1, .4)
    # solo el trozo grande
    et = np.arange(len(P0))
    while True:
        m = et[T].min(1)
        n = et.copy()
        for k in range(3):
            np.minimum.at(n, T[:, k], m)
        if (n == et).all():
            break
        et = n
    T = T[et[T[:, 0]] == np.bincount(et[T[:, 0]]).argmax()]
    # la medida exacta sobre el suelo
    a = P0[np.unique(T)]
    a = a[a[:, 1] > .04]
    lo, hi = a.min(0), a.max(0)
    k = np.array((A / (hi[0] - lo[0]), (H - .012) / hi[1], L / (hi[2] - lo[2])))
    ctr = np.array(((hi[0] + lo[0]) / 2, 0, (hi[2] + lo[2]) / 2))
    M = (P0 - ctr) * k
    if 1 < H < 1.5:                                        # las bajas: lomo romo, no una punta sola a la altura justa
        y = M[:, 1] * 1.07
        M[:, 1] = np.where(y > H - .14, H - .012 - .128 * np.exp(-(y - H + .14) / .128), y)
    N = normales(alisa(M, T, 3), T)                        # la normal es la de la masa: del canto se encarga el mapa de normales
    # oclusión: cuánto sólido hay delante
    so = (d < 0).astype(np.float32)
    oc = np.zeros(len(M))
    for r, w in ((.10, .25), (.22, .35), (.45, .40)):
        for j in range(7):
            g = np.random.default_rng(j).normal(size=3)
            dd = N + .75 * g / np.linalg.norm(g)
            oc += w / 7 * lee3(so, ex, v, P0 + dd / np.linalg.norm(dd, axis=1, keepdims=True) * r)
    suelo = np.clip(1 - M[:, 1] / (.5 * min(1, H)), 0, 1) * .30
    luz = np.clip(1 - 1.15 * oc - suelo, .22, 1)
    capa = lee3(yc.astype(np.float32), ex, v, P0)
    tono = np.stack([1 + .10 * np.sin(capa * 7.3 + c['semilla']) + .06 * np.sin(capa * 17), 1 + .05 * np.sin(capa * 7.3 + c['semilla']), 1 - .05 * np.sin(capa * 7.3 + c['semilla'])], 1)
    # qué triángulo es costra, y cuál se proyecta desde arriba
    nt = normales(alisa(M, T, 14), T)[T].mean(1)
    cos = (capa[T].mean(1) > q0 - .02) if q0 is not None else np.zeros(len(T), bool)
    # proyección en caja, por la cara que más mira: nunca se estira más de 1,7 veces y los estratos quedan horizontales (V = −altura)
    eje = (np.abs(nt) * (1.15, 1.0, 1.0)).argmax(1)
    grupos = []
    for mat in ('mp_conglomerado', 'mp_costra'):
        te = TESELA[mat]
        for e_ in range(3):
            for sg in (1, -1):
                t = T[(cos == (mat == 'mp_costra')) & (eje == e_) & (nt[:, e_] * sg > 0)]
                if not len(t):
                    continue
                u, w = ((-sg * M[:, 2], -M[:, 1]), (M[:, 0], sg * M[:, 2]), (sg * M[:, 0], -M[:, 1]))[e_]
                W = np.stack([u, w], 1) / te + (c['semilla'] * .137 + .37 * e_ + .21 * sg, c['semilla'] * .071 + .5 * (e_ == 1))
                ids, inv = np.unique(t, return_inverse=True)
                grupos.append((mat, ids, W[ids], inv.reshape(-1, 3)))
    # los cantos grandes salen de verdad; en las costuras, la media de los dos lados
    h, n = np.zeros(len(M)), np.zeros(len(M))
    for mat, ids, uv, _ in grupos:
        np.add.at(h, ids, altura(mat, uv))
        np.add.at(n, ids, 1)
    F = M + N * (h / np.maximum(n, 1))[:, None] * CREC
    return dict(c=c, F=F, T=T, N=N, grupos=grupos, luz=luz, tono=tono)


def simplifica(mallas):
    """mallas: [(P, A|None, T, tris, error)] → índices nuevos."""
    with tempfile.TemporaryDirectory() as d:
        b = [np.int32([len(mallas)]).tobytes()]
        for P, A, T, n, e in mallas:
            b += [np.int32([len(P), len(T), n, A is not None]).tobytes(), np.float32([e]).tobytes(), P.astype(np.float32).tobytes()] + ([A.astype(np.float32).tobytes()] if A is not None else []) + [T.astype(np.int32).tobytes()]
        f, g = os.path.join(d, 'a'), os.path.join(d, 'b')
        open(f, 'wb').write(b''.join(b))
        subprocess.run(['node', os.path.join(AQUI, 'costa_rocas.mjs'), f, g], check=True, cwd=RAIZ)
        r, o, out = open(g, 'rb').read(), 0, []
        for _ in mallas:
            n = struct.unpack_from('<i', r, o)[0]
            out.append(np.frombuffer(r, np.uint32, n * 3, o + 4).reshape(-1, 3).astype(np.int64))
            o += 4 + n * 12
    return out


def compacta(T, *cols):
    i, inv = np.unique(T, return_inverse=True)
    return (inv.reshape(-1, 3), *[c[i] for c in cols])


def a_triangulos(Q, P, T):
    """Distancia de cada punto a la malla (para comprobar que COL y lo que se ve coinciden)."""
    a, b, c = P[T[:, 0]], P[T[:, 1]], P[T[:, 2]]
    out = np.zeros(len(Q))
    ab, ac = b - a, c - a
    n = np.cross(ab, ac)
    nn = (n * n).sum(1)
    for i, q in enumerate(Q):
        ap = q - a
        w = (np.cross(ab, ap) * n).sum(1) / nn
        u = (np.cross(ap, ac) * n).sum(1) / nn
        m = (u >= 0) & (w >= 0) & (u + w <= 1)
        d = np.where(m, np.abs((ap * n).sum(1)) / np.sqrt(nn), 9.)
        for o, e in ((a, ab), (a, ac), (b, c - b)):
            t = np.clip(((q - o) * e).sum(1) / (e * e).sum(1), 0, 1)
            d = np.minimum(d, np.linalg.norm(q - o - t[:, None] * e, axis=1))
        out[i] = d.min()
    return out


# ------------------------------------------------------------------------------------------------------------------------ GLB
class Glb:
    """Escritor mínimo: mallas con varias primitivas, texturas del nivel por dirección."""

    def __init__(self, pid, **extras):
        self.b = bytearray()
        self.j = dict(asset=dict(version='2.0', generator='costa_rocas.py'), scene=0, scenes=[dict(nodes=[0])], nodes=[dict(name=pid, children=[], extras=dict(prop=pid, **extras))], meshes=[], accessors=[],
                      bufferViews=[], materials=[], textures=[], images=[], samplers=[dict(magFilter=9729, minFilter=9987, wrapS=10497, wrapT=10497)], extensionsUsed=['EXT_texture_webp'])
        self.pid, self.im, self.mat = pid, {}, {}

    def textura(self, uri):
        if uri not in self.im:
            self.j['images'].append(dict(uri=uri, mimeType='image/webp' if uri.endswith('webp') else 'image/jpeg', name=uri.replace('../textures/', '').replace('/', '_').rsplit('.', 1)[0]))
            k = len(self.j['images']) - 1
            self.j['textures'].append(dict(sampler=0, **(dict(extensions=dict(EXT_texture_webp=dict(source=k))) if uri.endswith('webp') else dict(source=k))))
            self.im[uri] = len(self.j['textures']) - 1
        return self.im[uri]

    def material(self, nombre, color, normal, orm, **op):
        if nombre not in self.mat:
            t = [dict(index=self.textura(u)) for u in (color, normal, orm)]
            self.j['materials'].append(dict(name=nombre, pbrMetallicRoughness=dict(baseColorTexture=t[0], metallicRoughnessTexture=t[2], metallicFactor=0.0, roughnessFactor=1.0), normalTexture=t[1], occlusionTexture=t[2], **op))
            self.mat[nombre] = len(self.j['materials']) - 1
        return self.mat[nombre]

    def acc(self, a, tipo, comp, norm=False, destino=34962, minmax=False):
        while len(self.b) % 4:
            self.b.append(0)
        a = np.ascontiguousarray(a)
        o = len(self.b)
        self.b += a.tobytes()
        v = dict(buffer=0, byteOffset=o, byteLength=a.nbytes, target=destino)
        if destino == 34962 and a.strides[0] % 4 == 0:
            v['byteStride'] = a.strides[0]
        self.j['bufferViews'].append(v)
        d = dict(bufferView=len(self.j['bufferViews']) - 1, componentType=comp, count=len(a), type=tipo)
        if norm:
            d['normalized'] = True
        if minmax:
            d['min'], d['max'] = a.min(0).astype(float).tolist(), a.max(0).astype(float).tolist()
        self.j['accessors'].append(d)
        return len(self.j['accessors']) - 1

    def indices(self, T, n):
        return self.acc(T.astype(np.uint32 if n > 65535 else np.uint16).reshape(-1, 1), 'SCALAR', 5125 if n > 65535 else 5123, destino=34963)

    def malla(self, nombre, prims, **extras):
        """prims: [(material, P, N, UV, color|None, T)]; con material None, solo posición."""
        q = []
        for m, P, N, UV, C, T in prims:
            at = dict(POSITION=self.acc(P.astype(np.float32), 'VEC3', 5126, minmax=True))
            if m is not None:
                n = np.zeros((len(P), 4), np.int8)
                n[:, :3] = np.rint(np.clip(N, -1, 1) * 127)
                at['NORMAL'] = self.acc(n, 'VEC3', 5120, True)
                at['TEXCOORD_0'] = self.acc(UV.astype(np.float32), 'VEC2', 5126)
                if C is not None:
                    k = np.full((len(P), 4), 255, np.uint8)
                    k[:, :3] = np.rint(np.clip(C, 0, 1) * 255)
                    at['COLOR_0'] = self.acc(k, 'VEC4', 5121, True)
            q.append(dict(attributes=at, indices=self.indices(T, len(P)), **({'material': m} if m is not None else {})))
        self.j['meshes'].append(dict(name=f'{self.pid}_{nombre}', primitives=q))
        self.j['nodes'].append(dict(name=nombre if nombre == 'COL' else f'{self.pid}_{nombre}', mesh=len(self.j['meshes']) - 1, **({'extras': extras} if extras else {})))
        self.j['nodes'][0]['children'].append(len(self.j['nodes']) - 1)

    def guarda(self):
        while len(self.b) % 4:
            self.b.append(0)
        self.j['buffers'] = [dict(byteLength=len(self.b))]
        t = json.dumps(self.j, separators=(',', ':')).encode()
        t += b' ' * (-len(t) % 4)
        f = os.path.join(SALIDA, self.pid + '.glb')
        os.makedirs(SALIDA, exist_ok=True)
        with open(f + '.tmp~', 'wb') as s:
            s.write(struct.pack('<4sII', b'glTF', 2, 28 + len(t) + len(self.b)) + struct.pack('<I4s', len(t), b'JSON') + t + struct.pack('<I4s', len(self.b), b'BIN\0') + self.b)
        os.replace(f + '.tmp~', f)
        return f


def roca(pid):
    e = esculpe(pid)
    c, F = e['c'], e['F']
    # una sola malla con los vértices repetidos en las costuras: así el borde de un material se simplifica igual que el del otro y no se abre ninguna raja
    o = np.cumsum([0] + [len(q[1]) for q in e['grupos']])
    ids = np.concatenate([q[1] for q in e['grupos']])
    uv = np.concatenate([q[2] for q in e['grupos']])
    gr = np.repeat(np.arange(len(e['grupos'])), np.diff(o))
    t = np.concatenate([q[3] + a for q, a in zip(e['grupos'], o)])
    at = np.concatenate([e['N'][ids], uv * np.array([TESELA[q[0]] for q in e['grupos']])[gr][:, None]], 1)
    r = simplifica([(F[ids], at, t, c['tris'], .027), (F[ids], at, t, c['lejos'], .12), (F, None, e['T'], c['col'], .09)])
    g = Glb(pid, category='prop', surface='stone', pivot='bottom', lod_dist=c.get('lod', 26))
    tris, vis = [], []
    for nivel in (0, 1):
        junta = {}
        for k, (mat, *_) in enumerate(e['grupos']):
            t = r[nivel][gr[r[nivel][:, 0]] == k]
            if not len(t):
                continue
            t, i, w = compacta(t, ids, uv)
            C = e['tono'][i] * e['luz'][i][:, None]
            junta.setdefault(mat, []).append((F[i], e['N'][i], w, C, t))
        pr = []
        for mat, ps in junta.items():
            o = np.cumsum([0] + [len(p[0]) for p in ps])
            m = g.material(mat + '_roca', *(f'../textures/{mat}/{k}' for k in ('albedo.webp', 'normal.jpg', 'orm.jpg')), extras=dict(tinte=True))
            pr.append((m, *[np.concatenate([p[k] for p in ps]) for k in range(4)], np.concatenate([p[4] + a for p, a in zip(ps, o)])))
        g.malla(f'LOD{nivel}', pr)
        tris.append(sum(len(p[5]) for p in pr))
        vis.append((np.concatenate([p[1] for p in pr]), pr))
    tc, pc = compacta(r[-1], F)
    g.malla('COL', [(None, pc, None, None, None, tc)], collider=True)
    f = g.guarda()
    v = vis[0][0]
    arriba = v[v[:, 1] > .05]
    dist = a_triangulos(arriba[::3], pc, tc)
    sobre = arriba.max(0) - arriba.min(0)
    alto = float(v[:, 1].max())
    print(f'{pid}: {tris[0]} / {tris[1]} triángulos, COL {len(tc)}; sobre el suelo {sobre[2]:.2f} × {sobre[0]:.2f} × {alto:.2f} m; COL–visible: media {dist.mean() * 100:.1f} cm, 99 % {np.quantile(dist, .99) * 100:.1f} cm, máx. {dist.max() * 100:.1f} cm; {os.path.getsize(f) / 1024:.0f} KB', flush=True)
    return dict(id=pid, file=pid + '.glb', node=pid, size=[round(float(sobre[0]), 3), round(alto, 3), round(float(sobre[2]), 3)], tris=tris[0], sizeKB=round(os.path.getsize(f) / 1024), surface='stone', category='prop', collider='mesh',
                colliderNode='COL', lod1=pid + '_LOD1', lod1Tris=tris[1], materials=[m['name'] for m in g.j['materials']], pivot='bottom',
                notes=f'Bloque de conglomerado. Medida exacta sobre el suelo; baja {c.get("hunde", HUNDE) * 100:.0f} cm para hundirse. COL = lo que se ve.')


def comprime(entradas):
    """Geometría con meshopt (tools/world/miami_platja/plantas/comprime.mjs), en su sitio, y el peso bueno a la ficha."""
    with tempfile.TemporaryDirectory() as d:
        subprocess.run(['node', os.path.join(RAIZ, 'tools', 'world', 'miami_platja', 'plantas', 'comprime.mjs'), d, *[os.path.join(SALIDA, e['file']) for e in entradas]], check=True, cwd=RAIZ, stdout=subprocess.DEVNULL)
        for e in entradas:
            f = os.path.join(SALIDA, e['file'])
            with open(os.path.join(d, e['file']), 'rb') as a, open(f + '.tmp~', 'wb') as b:
                b.write(a.read())
            os.replace(f + '.tmp~', f)
            e['sizeKB'] = round(os.path.getsize(f) / 1024)


def ficha(entradas):
    comprime(entradas)
    f = os.path.join(SALIDA, FICHA)
    d = json.load(open(f)) if os.path.exists(f) else {'props': {}}
    d['props'].update({e['id']: e for e in entradas})
    d['props'] = dict(sorted(d['props'].items()))
    with open(f + '.tmp~', 'w') as s:
        json.dump(d, s, indent=1, ensure_ascii=False)
    os.replace(f + '.tmp~', f)


if __name__ == '__main__':
    ficha([roca(i) for i in (sys.argv[1:] or ROCAS)])
