#!/usr/bin/env python3
"""Lo que se ve alrededor de mp_calas, en ejes de juego: derived/mp_calas_lejania.npz. Lo lee lvl_costa/cl_fondo.py.

  python3 tools/world/miami_platja/cielos/lejania.py

Relieve, cubiertas y colores: ICGC (CC BY 4.0), por horizonte.Terreno; edificios: Catastro. Solo se guardan los edificios que se ven desde la zona
jugable (con el relieve y los propios edificios como estorbo, sin contar los árboles, que es lo prudente) y los pinos, uno a uno.

  cota (cm, int16), color (sRGB, uint8), vista (0…255, desde cuánta zona jugable se ve): rejilla de 4 m con esquina en x0, z0
  clase: rejilla de 1 m de la caja `cerca`: 0 pavimento claro, 1 asfalto, 2 arena, 3 verde, 4 tierra, 5 roca, 6 agua, 7 teja
  casas: [x, z, suelo, alto, plantas, teja, ini, n, r, g, b] y anillos [(x, z)…]; pinos: [x, z, alto]
"""
import json
import math
import os
import sys

import numpy as np
from PIL import Image, ImageDraw

AQUI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, AQUI)
import horizonte as H                                                          # noqa: E402

DER = os.path.join(AQUI, '..', 'derived')
CAJA, PASO, CERCA = (-800, -1540, 440, 1540), 4, (-175, -240, 190, 340)


def a_juego(E, N):
    b = math.radians(H.GIRO)
    e, n = np.asarray(E, float) - H.EC, np.asarray(N, float) - H.NC
    return e * math.sin(b) + n * math.cos(b), e * math.cos(b) - n * math.sin(b)


def miradores():
    """Puntos de ojos repartidos por lo que se pisa, uno cada 9 m."""
    with np.load(os.path.join(DER, 'mp_calas_trazado.npz')) as t:
        S, anda, p, x0, z0 = t['suelo'], t['anda'] > 0, float(t['paso']), float(t['x0']), float(t['z0'])
    j, i = np.nonzero(anda)
    P = np.c_[x0 + (i + .5) * p, S[j, i], z0 + (j + .5) * p]
    return P[np.unique((P[:, [0, 2]] // 9).astype(int), axis=0, return_index=True)[1]]


def visto(G, x0, z0, P, alto=3.0, n=4096):
    """Cuántos miradores ven cada casilla de 1 m de G."""
    a = (np.arange(n) + .5) / n * 2 * math.pi
    d = np.concatenate([np.arange(3, 300, 1.), 300 * 1.0035 ** np.arange(0, 490)])
    V = np.zeros(G.shape, np.uint16)
    for q in P:
        px, pz = q[0] + np.cos(a)[:, None] * d, q[2] + np.sin(a)[:, None] * d
        u, v = np.floor(px - x0).astype(int), np.floor(pz - z0).astype(int)
        m = (u >= 0) & (v >= 0) & (u < G.shape[1]) & (v < G.shape[0])
        u, v = np.clip(u, 0, G.shape[1] - 1), np.clip(v, 0, G.shape[0] - 1)
        t = np.where(m, (G[v, u] - q[1] - alto) / d, -9)
        mx = np.maximum.accumulate(t, 1)
        s = (t >= np.concatenate([np.full((n, 1), -9.), mx[:, :-1]], 1)) & m
        b = np.zeros(G.shape, bool)
        b[v[s], u[s]] = True
        V += b
    return V


def main():
    H.EC, H.NC, H.GIRO = 327463.0, 4542290.0, 127.0
    T = H.Terreno()
    agua = T.sue_fino < .5
    num = np.where(agua, 0, T.num)
    x0, z0, x1, z1 = CAJA
    X, Z = np.meshgrid(np.arange(x0, x1) + .5, np.arange(z0, z1) + .5)
    E, N = H.a_mapa(X, Z)
    i, j = np.floor((4543200 - N) * 2).astype(int), np.floor((E - 325200) * 2).astype(int)
    ok = (i >= 0) & (j >= 0) & (i < T.cer.shape[0]) & (j < T.cer.shape[1])
    i, j = np.clip(i, 0, T.cer.shape[0] - 1), np.clip(j, 0, T.cer.shape[1] - 1)
    fuera = T.z(E, N, False)
    S = np.where(ok, np.where(agua[i, j], 0, T.sue_fino[i, j]), fuera).astype(np.float32)
    num = np.where(ok, num[i, j], 0)
    G = np.where(num > 0, T.cer[i, j], S)
    col = np.where(ok[..., None], T.oc[np.clip((4543272 - N).astype(int), 0, 3071), np.clip((E - 325200).astype(int), 0, 3199)],
                   T.ol[np.clip((4550000 - N).astype(int) // 5, 0, 3199), np.clip((E - 319000).astype(int) // 5, 0, 3199)])
    # copas: lo alto y oscuro del modelo de superficie (la ortofoto es cálida y el pinar no sale verde)
    d = np.load(os.path.join(H.RAW, 'icgc', 'mds_territorial_1m.npz'))
    mds = np.nan_to_num(d['z'].astype(np.float32), nan=0.0)
    alto = mds[np.clip(i // 2, 0, mds.shape[0] - 1), np.clip(j // 2, 0, mds.shape[1] - 1)] - S
    luz = col.mean(-1)
    copa = np.where(ok & (num == 0) & (S > .8) & (alto > 1.5) & (alto < 19) & (luz < .24), alto, 0).astype(np.float32)
    suave = copa.copy()
    for _ in range(2):
        suave = sum(np.roll(suave, (a, b), (0, 1)) for a in (-1, 0, 1) for b in (-1, 0, 1)) / 9
    copa = np.where(suave > 1.0, suave * 1.1, 0)
    V = visto(G, x0, z0, miradores())
    # el lecho baja poco a poco desde la orilla (4 m de paso): bajo el agua tampoco hay vacío
    mar = S[::4, ::4] < .3
    hondo_, d = np.zeros(mar.shape, np.float32), ~mar
    for q in range(1, 90):
        n = d | np.roll(d, 1, 0) | np.roll(d, -1, 0) | np.roll(d, 1, 1) | np.roll(d, -1, 1)
        hondo_[n & ~d] = q * 4
        d = n
    hondo_[~d] = 360
    lecho = np.repeat(np.repeat(-np.minimum(.3 + .18 * hondo_, 9), 4, 0), 4, 1)
    S = np.where(S < .3, lecho, S)
    k = PASO
    bl = lambda a: a.reshape(a.shape[0] // k, k, a.shape[1] // k, k, *a.shape[2:]).mean((1, 3))    # noqa: E731
    vis = np.clip(V.reshape(V.shape[0] // k, k, V.shape[1] // k, k).max((1, 3)), 0, 255).astype(np.uint8)
    srgb = lambda a: (np.clip(a, 0, 1) ** (1 / 2.2) * 255 + .5).astype(np.uint8)                   # noqa: E731
    # clases de cerca
    cx0, cz0, cx1, cz1 = CERCA
    s = (slice(cz0 - z0, cz1 - z0), slice(cx0 - x0, cx1 - x0))
    c, y = col[s], S[s]
    gy, gx = np.gradient(y)
    pend, luz = np.hypot(gx, gy), c.mean(-1)
    rojo, verde = c[..., 0] / np.maximum(c[..., 2], 1e-3), c[..., 1] / np.maximum(c[..., 0], 1e-3)
    K = np.where(luz > .30, 0, 1)
    K = np.where((luz > .2) & (rojo > 1.55), 4, K)
    K = np.where((luz > .30) & (y < 6) & (X[s] > 25), 2, K)
    K = np.where((luz < .20) & (rojo > 1.45) | (copa[s] > 1.2), 3, K)
    K = np.where((rojo > 2.4) & (luz < .45) & (verde < .75), 7, K)
    K = np.where((pend > .75) & (y > .5), 5, K)
    K = np.where(y < .25, 6, K).astype(np.uint8)
    for _ in range(2):                                                          # moda de 3 × 3, para quitar motas
        P = np.stack([np.roll(K, (a, b), (0, 1)) for a in (-1, 0, 1) for b in (-1, 0, 1)])
        K = np.argmax(np.stack([(P == q).sum(0) for q in range(8)]), 0).astype(np.uint8)
    # edificios que se ven (o que están a menos de 12 m de algo que se ve)
    gen = json.load(open(os.path.join(AQUI, '..', '..', '_gen', 'mp_horizonte_edificios.json')))
    W = V > 0
    for _ in range(3):
        W = W | np.roll(W, 2, 0) | np.roll(W, -2, 0) | np.roll(W, 2, 1) | np.roll(W, -2, 1)
    ids = np.unique(num[W])
    casas, an = [], []
    for q in ids[ids > 0]:
        pl, *R = gen[q - 1]
        r = [p for f, p in R if f][0]
        rx, rz = a_juego([p[0] for p in r], [p[1] for p in r])
        rx, rz = rx[:-1], rz[:-1]
        a = .5 * abs(np.dot(rx, np.roll(rz, 1)) - np.dot(rz, np.roll(rx, 1)))
        if a < 14:
            continue
        m = num == q
        su, al = float(np.median(S[m])), float(T.cer[i[m], j[m]].max() - np.median(S[m]))
        co = np.median(col[m], 0)
        teja = co[0] / max(co[2], 1e-3) > 1.75
        casas.append([rx.mean(), rz.mean(), su, al, pl, teja, sum(len(t) for t in an), len(rx), *co])
        an.append(np.c_[rx, rz])
    # pinos: máximos de la copa
    cp, pinos = copa.copy(), []
    hondo = np.zeros(cp.shape, bool)
    W[s] = True                                                                # de cerca, todos
    for y_, x_ in sorted(zip(*np.nonzero((cp > 2.2) & W)), key=lambda p: -cp[p]):
        if hondo[y_, x_]:
            continue
        h = cp[y_, x_]
        r = int(max(3, round(1.4 + h * .33)))
        hondo[max(0, y_ - r):y_ + r + 1, max(0, x_ - r):x_ + r + 1] = True
        pinos.append((x0 + x_ + .5, z0 + y_ + .5, h))
    out = dict(x0=x0, z0=z0, paso=k, cota=np.round(bl(S) * 100).astype(np.int16), color=srgb(bl(col)), vista=vis, cerca=np.array(CERCA), clase=K,
               casas=np.array(casas, np.float32), anillos=np.concatenate(an).astype(np.float32), pinos=np.array(pinos, np.float32))
    # lo que no trae el Catastro: bloques que solo salen en el modelo de superficie
    p = os.path.join(DER, 'mp_calas_lejania.npz')
    np.savez_compressed(p + '.tmp~.npz', **out)
    os.replace(p + '.tmp~.npz', p)
    print(f'{len(casas)} edificios, {len(pinos)} pinos, {os.path.getsize(p) / 1e6:.2f} MB; se ve el {(V > 0).mean() * 100:.1f} % de la caja')


if __name__ == '__main__':
    main()
