#!/usr/bin/env python3
"""Lo que se ve alrededor de mp_jaen, en ejes de juego: derived/mp_jaen_lejania.npz. Lo lee lvl_costa/ja_fondo.py.

  python3 -P tools/world/miami_platja/barrio/lejania.py

Relieve, cubiertas y copas: ICGC (CC BY 4.0), por cielos/horizonte.Terreno; edificios: Catastro. Con el trazado, las casas y el relieve como estorbo (sin
contar árboles ni piezas sueltas, que es lo prudente) se calcula desde qué altura se ve cada sitio: lo que no llega a esa altura no se construye.

  cota     (cm, int16), de 4 m: suelo, con la esquina en x0, z0
  bajo     (cm sobre el mar, int16), de 4 m: a partir de qué cota se ve algo ahí desde la zona jugable; 32000, nunca
  sombra   (uint8), de 2 m en la caja `cerca`: luz de sol que llega al suelo (0 a 255) el 14 de febrero a las 11:00
  casas    [x, z, suelo, alero, plantas, teja, ini, n, r, g, b, visto]: visto = metros de alzado que asoman; anillos [(x, z)…]
  arboles  [x, z, alto, pino]: copas que se ven, una a una
"""
import json
import math
import os
import sys

import numpy as np

AQUI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(AQUI, '..', 'cielos'))
import horizonte as H                                                          # noqa: E402

DER = os.path.join(AQUI, '..', 'derived')
CAJA, PASO = (-760, -1000, 560, 840), 4
SOL = (.8516, .4730, .2257)                                                    # hacia el sol, ejes de juego
OJO = 2.15                                                                     # 1,65 de pie y medio metro de salto
NUNCA = 320.0


def a_juego(E, N):
    b = math.radians(H.GIRO)
    e, n = np.asarray(E, float) - H.EC, np.asarray(N, float) - H.NC
    return e * math.sin(b) + n * math.cos(b), e * math.cos(b) - n * math.sin(b)


def dentro(anillo, x, z):
    s = np.zeros(np.shape(x), bool)
    for i, (a, b) in enumerate(anillo):
        c, d = anillo[i - 1]
        if b != d:
            s ^= ((b > z) != (d > z)) & (x < (c - a) * (z - b) / (d - b) + a)
    return s


def trazado():
    """Lo que tapa en la zona jugable (metros sobre el suelo, a 50 cm, sin las piezas sueltas) y los ojos: uno cada 6 m, la torre y el borde del cráter."""
    with np.load(os.path.join(DER, 'mp_jaen_trazado.npz')) as t:
        tapa, anda, arriba = t['tapa'].astype(np.float32), t['anda'], t['anda_arriba']
        p, x0, z0 = float(t['paso']), float(t['x0']), float(t['z0'])
    J = json.load(open(os.path.join(DER, 'mp_jaen_trazado.json')))
    X, Z = np.meshgrid(x0 + (np.arange(tapa.shape[1]) + .5) * p, z0 + (np.arange(tapa.shape[0]) + .5) * p)
    for q in J['piezas']:
        if q['tipo'] == 'pieza':
            tapa[dentro([tuple(v) for v in q['poli']], X, Z)] = 0
    ojos = []
    for m, sube in ((anda, 0), (arriba, 1)):
        j, i = np.nonzero(m)
        P = np.c_[X[j, i], Z[j, i]]
        u = np.unique((P // (6 if not sube else 2.5)).astype(int), axis=0, return_index=True)[1]
        ojos += [(*P[k], sube) for k in u]
    return tapa, p, x0, z0, ojos


def visto(G, x0, z0, P, n=5400):
    """Cota a partir de la cual se ve cada casilla de 1 m, la más baja de todos los ojos."""
    a = (np.arange(n) + .5) / n * 2 * math.pi
    d = np.concatenate([np.arange(2, 320, .8), 320 * 1.0028 ** np.arange(0, 480)])
    R = np.full(G.shape, NUNCA, np.float32)
    for q in P:
        px, pz = q[0] + np.cos(a)[:, None] * d, q[2] + np.sin(a)[:, None] * d
        u, v = np.floor(px - x0).astype(int), np.floor(pz - z0).astype(int)
        m = (u >= 0) & (v >= 0) & (u < G.shape[1]) & (v < G.shape[0])
        t = np.where(m, (G[np.clip(v, 0, G.shape[0] - 1), np.clip(u, 0, G.shape[1] - 1)] - q[1]) / d, -9)
        mx = np.maximum.accumulate(t, 1)
        y = q[1] + np.concatenate([np.full((n, 1), -9.), mx[:, :-1]], 1) * d
        np.minimum.at(R, (v[m], u[m]), y[m].astype(np.float32))
    return R


def main():
    H.EC, H.NC, H.GIRO = 326013.0, 4541009.0, 130.0
    T = H.Terreno()
    x0, z0, x1, z1 = CAJA
    X, Z = np.meshgrid(np.arange(x0, x1) + .5, np.arange(z0, z1) + .5)
    E, N = H.a_mapa(X, Z)
    i, j = np.floor((4543200 - N) * 2).astype(int), np.floor((E - 325200) * 2).astype(int)
    ok = (i >= 0) & (j >= 0) & (i < T.cer.shape[0]) & (j < T.cer.shape[1])
    i, j = np.clip(i, 0, T.cer.shape[0] - 1), np.clip(j, 0, T.cer.shape[1] - 1)
    S = np.where(ok, T.sue_fino[i, j], T.z(E, N, False)).astype(np.float32)
    num = np.where(ok, T.num[i, j], 0)
    cima = np.where(num > 0, T.cer[i, j] - .5, S)
    col = np.where(ok[..., None], T.oc[np.clip((4543272 - N).astype(int), 0, 3071), np.clip((E - 325200).astype(int), 0, 3199)], .12)
    # en la zona jugable manda el trazado: el más bajo de los cuatro medios metros de cada casilla, para no tapar de más
    tapa, p, tx, tz, ojos = trazado()
    k = tapa[:tapa.shape[0] // 2 * 2, :tapa.shape[1] // 2 * 2]
    k = k.reshape(k.shape[0] // 2, 2, k.shape[1] // 2, 2)
    k = np.sort(k.transpose(0, 2, 1, 3).reshape(k.shape[0], k.shape[2], 4), -1)[..., 1]      # el segundo: un muro de un solo medio metro sigue contando
    G = cima.copy()
    a, c = int(tz - z0), int(tx - x0)
    s = (slice(a, a + k.shape[0]), slice(c, c + k.shape[1]))
    G[s] = S[s] + k
    with np.load(os.path.join(DER, 'mp_jaen_trazado.npz')) as t:
        pisa = (t['anda'] | t['anda_arriba'])
    en = lambda x, z: float(S[int(z - z0), int(x - x0)])                        # noqa: E731
    P = [(x, (28.47 if sube else en(x, z)) + OJO, z) for x, z, sube in ojos]
    bajo = visto(G, x0, z0, P)
    for _ in range(2):                                                          # los rayos dejan casillas sin tocar a lo lejos: la más baja de alrededor
        bajo = np.min([np.roll(bajo, (u, v), (0, 1)) for u in (-1, 0, 1) for v in (-1, 0, 1)], 0)
    q = PASO
    bl = lambda a, f: f(a.reshape(a.shape[0] // q, q, a.shape[1] // q, q), (1, 3))   # noqa: E731
    # edificios que asoman por encima de lo que tienen delante
    gen = json.load(open(os.path.join(AQUI, '..', '..', '_gen', 'mp_horizonte_edificios.json')))
    casas, an = [], []
    orden = np.argsort(num.ravel(), kind='stable')
    nn = num.ravel()[orden]
    for u in np.unique(nn[nn > 0]):
        m = orden[np.searchsorted(nn, u):np.searchsorted(nn, u, 'right')]
        pl, *R = gen[u - 1]
        r = [w for f, w in R if f][0]
        rx, rz = a_juego([w[0] for w in r], [w[1] for w in r])
        rx, rz = rx[:-1], rz[:-1]
        ar = .5 * abs(np.dot(rx, np.roll(rz, 1)) - np.dot(rz, np.roll(rx, 1)))
        if ar < 12 or len(m) < 8:
            continue
        su, al = float(np.median(S.ravel()[m])), float(cima.ravel()[m].max() + .5 - np.median(S.ravel()[m]))
        asoma = su + al + 1.2 - float(bajo.ravel()[m].min())
        if al < 2 or asoma < 0:
            continue
        co = np.median(col.reshape(-1, 3)[m], 0)
        casas.append([rx.mean(), rz.mean(), su, al, pl, co[0] / max(co[2], 1e-3) > 1.75, sum(len(w) for w in an), len(rx), *co, min(asoma, al + 1.2)])
        an.append(np.c_[rx, rz])
    # copas: lo alto y verde del modelo de superficie
    d = np.load(os.path.join(H.RAW, 'icgc', 'mds_territorial_1m.npz'))
    mds = np.nan_to_num(d['z'].astype(np.float32), nan=0.0)
    alto = mds[np.clip(i // 2, 0, mds.shape[0] - 1), np.clip(j // 2, 0, mds.shape[1] - 1)] - S
    junto = num > 0
    junto = np.any([np.roll(junto, (u, v), (0, 1)) for u in (-1, 0, 1) for v in (-1, 0, 1)], 0)
    luz = col.mean(-1)
    copa = np.where(ok & ~junto & (alto > 1.8) & (alto < 22) & (luz < .26), alto, 0).astype(np.float32)
    suave = copa.copy()
    for _ in range(2):
        suave = sum(np.roll(suave, (u, v), (0, 1)) for u in (-1, 0, 1) for v in (-1, 0, 1)) / 9
    copa = np.where(suave > 1.0, suave * 1.1, 0)
    arboles, ya = [], np.zeros(copa.shape, bool)
    for y_, x_ in sorted(zip(*np.nonzero((copa > 2.4) & (S + copa + .8 > bajo))), key=lambda w: -copa[w]):
        if ya[y_, x_]:
            continue
        h = float(copa[y_, x_])
        r = int(max(3, round(1.6 + h * .36)))
        ya[max(0, y_ - r):y_ + r + 1, max(0, x_ - r):x_ + r + 1] = True
        c_ = col[y_, x_]
        arboles.append((x0 + x_ + .5, z0 + y_ + .5, h, c_.mean() < .13))
    # sombra del sol sobre el suelo, de casas y copas
    alto_ = np.maximum(cima, S + copa * .9)
    h = math.hypot(SOL[0], SOL[2])
    tapado = np.zeros(S.shape, np.float32)
    for t in np.arange(1.0, 34, 1.0):
        u, v = int(round(SOL[0] / h * t)), int(round(SOL[2] / h * t))
        tapado = np.maximum(tapado, np.roll(alto_, (-v, -u), (0, 1)) - (S + t * SOL[1] / h))
    sombra = 1 - np.clip(tapado / 1.2, 0, 1)
    out = dict(x0=x0, z0=z0, paso=q, cota=np.round(bl(S, np.mean) * 100).astype(np.int16), bajo=np.round(np.minimum(bl(bajo, np.min), NUNCA) * 100).astype(np.int16),
               sombra=(sombra.reshape(S.shape[0] // 2, 2, S.shape[1] // 2, 2).mean((1, 3)) * 255).astype(np.uint8), color=(np.clip(bl(col.transpose(2, 0, 1)[0], np.mean)[..., None] * 0 + np.stack([bl(col[..., w], np.mean) for w in range(3)], -1), 0, 1) ** (1 / 2.2) * 255).astype(np.uint8),
               casas=np.array(casas, np.float32), anillos=np.concatenate(an).astype(np.float32), arboles=np.array(arboles, np.float32))
    f = os.path.join(DER, 'mp_jaen_lejania.npz')
    np.savez_compressed(f + '.tmp~.npz', **out)
    os.replace(f + '.tmp~.npz', f)
    print(f'{len(P)} ojos; {len(casas)} edificios, {len(arboles)} copas, {os.path.getsize(f) / 1e6:.2f} MB')


if __name__ == '__main__':
    main()
