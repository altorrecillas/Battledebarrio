"""El mar de mp_calas para el motor (src/world/sea.js): no dibuja nada, deja en el JSON del mapa el campo `mar`.

  cota       nivel del mar (0)
  rejilla    lecho, distancia a la orilla, distancia a la roca y pradera en una rejilla que va a 1 m en la cala y se abre hacia fuera
  costa      [[z, x]…] la línea de la orilla alisada: por ella se peina la malla del agua
  malla      [x0, z0, x1, z1] donde el lecho es geometría de verdad (cl_terreno) y se ve a través del agua; fuera, lo pinta el sombreador
  andar      cuánto se anda por el agua: [[hondo en metros, parte de la velocidad]…], como se probó con los bots

Va detrás de todo lo que tenga roca: la espuma alrededor de islotes y rocas sale de la geometría que corta el agua.
  python3 tools/world/blender/lvl_costa/cl_mar.py prueba salida.json       solo con el trazado, sin Blender (banco de pruebas de sea.js)
"""
import base64
import json
import math
import os
import sys

if __name__ == '__main__':
    sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))
    os.environ.setdefault('BDB_MAPA', 'mp_calas')
    __package__ = 'lvl_costa'
import numpy as np  # noqa: E402

from lvl_costa import cl_plano as P  # noqa: E402

ROCAS = ('mp_roca_orilla', 'mp_conglomerado', 'mp_costra', 'mp_hormigon', 'mp_piedra')
MALLA = [-105.0, -12.0, 110.0, 172.0]
ANDAR = [[.10, .80], [.45, .60]]
# ejes de la rejilla: centro, media anchura a paso fijo, paso y lo que tarda en abrirse
EJE_X = dict(c=90.0, h=36.0, p=1.0, L=30.0, menos=70, mas=100)
EJE_Z = dict(c=82.0, h=112.0, p=1.0, L=40.0, menos=125, mas=125)


def nodos(e):
    """Coordenada de cada nodo de un eje: a paso p en el centro y cada vez más abierta fuera (la inversa está en sea.js)."""
    n = round(e['h'] / e['p'])
    k = np.arange(-n - e['menos'], n + e['mas'] + 1)
    a = np.abs(k) * e['p']
    return e['c'] + np.sign(k) * np.where(a <= e['h'], a, e['h'] + e['L'] * (np.exp((a - e['h']) / e['L']) - 1))


def _datos():
    d = np.load(os.path.join(P._DER, 'mp_calas_mar.npz'))
    z = float(d['z0']) + (np.arange(len(d['orilla'])) * 2 + .5) * float(d['paso'])
    ok = np.isfinite(d['orilla'])
    return z[ok], d['orilla'][ok].astype(float), d['pradera'].astype(float) / 100, float(d['x0']), float(d['z0']), float(d['paso'])


PERFIL = np.array([(-400, 40), (-12, 2.4), (-4, 1.0), (0, 0), (6, -.96), (10, -1.2), (15, -1.45), (20, -1.7), (30, -2.3), (50, -2.95), (100, -4.2), (200, -6.3), (570, -14), (2500, -50), (9000, -60)], float)


def costa():
    """(z, x) de la orilla de un extremo a otro: la del trazado en la cala y la de la ortofoto fuera."""
    z1, x1, *_ = _datos()
    z = np.arange(-900.0, 1000.0, 2.0)
    x = np.interp(z, z1, x1)
    a, b = P.AMBITO[1] + 20, P.AMBITO[3] - 20
    w = np.clip(np.minimum(z - a, b - z) / 20, 0, 1)
    return z, x * (1 - w) + (P.orilla(z) + 2.5) * w


def lecho(x, z):
    """Cota del fondo en cualquier sitio: el trazado, el relieve de la región y, más allá, el perfil medio según la distancia a la costa."""
    x, z = np.broadcast_arrays(np.asarray(x, float), np.asarray(z, float))
    cz, cx = costa()
    y = np.interp(x - np.interp(z, cz, cx), PERFIL[:, 0], PERFIL[:, 1])
    a, b, c, d = P.AMBITO
    w = np.clip(np.minimum.reduce([x - a, z - b, d - z]) / 12, 0, 1) * np.clip((190 - x) / 50, 0, 1)
    m = w > 0
    y[m] = y[m] * (1 - w[m]) + P.fondo(x[m], z[m]) * w[m]
    return y


def _contorno(f, x0, z0, x1, z1, p):
    """Puntos del corte con y = 0 de f en una malla de paso p, cada medio paso o menos, y si ahí el fondo cae a pico (roca)."""
    X, Z = np.meshgrid(np.arange(x0, x1 + p, p), np.arange(z0, z1 + p, p))
    Y = f(X, Z)
    out = []
    for A, B, XA, XB, ZA, ZB in ((Y[:, :-1], Y[:, 1:], X[:, :-1], X[:, 1:], Z[:, :-1], Z[:, 1:]), (Y[:-1], Y[1:], X[:-1], X[1:], Z[:-1], Z[1:])):
        m = (A > 0) != (B > 0)
        t = A[m] / (A[m] - B[m])
        out.append(np.stack([XA[m] + (XB[m] - XA[m]) * t, ZA[m] + (ZB[m] - ZA[m]) * t, np.abs(A[m] - B[m]) / p > .75], 1))
    return np.concatenate(out)


def _distancia(x, z, Q, lim=1e9):
    """Distancia de cada punto al más cercano de Q (n, 2)."""
    o = np.full(x.shape, lim)
    if len(Q):
        for a in range(0, len(Q), 400):
            q = Q[a:a + 400]
            o = np.minimum(o, np.sqrt(((x[..., None] - q[:, 0]) ** 2 + (z[..., None] - q[:, 1]) ** 2).min(-1)))
    return o


def _cortes(B, ctx):
    """Puntos donde la roca ya construida corta el agua."""
    Q = []
    for (mat, _modo, _celda), b in B.buckets.items():
        if mat not in ROCAS or not b.npoly:
            continue
        V = np.asarray(b.verts, float).reshape(-1, 3)
        bajo, alto = V[:, 1] < 0, V[:, 1] >= 0
        for p in b.polys:
            i = np.asarray(p)
            if not (bajo[i].any() and alto[i].any()):
                continue
            c = []
            for u, v in zip(p, p[1:] + p[:1]):
                if bajo[u] != bajo[v]:
                    t = V[u, 1] / (V[u, 1] - V[v, 1])
                    c.append(V[u] + (V[v] - V[u]) * t)
            if len(c) >= 2:
                n = max(1, int(np.hypot(*(c[1] - c[0])[[0, 2]]) / .3))
                Q += [(c[0] + (c[1] - c[0]) * k / n)[[0, 2]] for k in range(n + 1)]
    for p in getattr(ctx, 'props', []):                        # rocas sueltas del kit
        if 'roca' not in p.get('id', '') or p['pos'][1] > .05:
            continue
        s = (ctx.kit.get(p['id']) or {}).get('size') or [2, 1, 2]
        if p['pos'][1] + s[1] * p.get('scale', 1) < 0:
            continue
        a, c, si = np.linspace(0, 2 * math.pi, 24), math.cos(p.get('yaw', 0)), math.sin(p.get('yaw', 0))
        u, v = np.cos(a) * s[0] * .42 * p.get('scale', 1), np.sin(a) * s[2] * .42 * p.get('scale', 1)
        Q += [(p['pos'][0] + i * c + j * si, p['pos'][2] - i * si + j * c) for i, j in zip(u, v)]
    return np.asarray(Q, float).reshape(-1, 2)


def _b64(M, t, dif=False):
    """Base 64; con `dif`, cada fila por diferencias, que se comprime mucho mejor."""
    M = np.asarray(M, np.int64)
    if dif:
        M = np.diff(M, axis=1, prepend=0)
    return base64.b64encode(M.astype(np.int64).astype(t, casting='unsafe').tobytes()).decode()


def calcula(f=lecho, roca=None):
    x, z = nodos(EJE_X), nodos(EJE_Z)
    X, Z = np.meshgrid(x, z)
    Y = f(X, Z)
    a, b, c, d = EJE_X['c'] - 45, EJE_Z['c'] - EJE_Z['h'] - 10, EJE_X['c'] + 36, EJE_Z['c'] + EJE_Z['h'] + 10
    K = _contorno(f, a, b, c, d, .5)
    cz, cx = costa()
    m = (cz < b) | (cz > d)
    lejos = np.stack([cx[m], cz[m]], 1)
    S = np.minimum(_distancia(X, Z, K[:, :2]), _distancia(X, Z, lejos)) * np.where(Y < 0, 1, -1)
    R = K[K[:, 2] > 0][:, :2]
    if roca is not None and len(roca):
        R = np.concatenate([R, roca])
    R = _distancia(X, Z, R)
    _, _, pr, px, pz, pp = _datos()
    i, j = (X - px) / pp - .5, (Z - pz) / pp - .5
    dentro = (i > 0) & (i < pr.shape[1] - 1) & (j > 0) & (j < pr.shape[0] - 1)
    i, j = np.clip(i, 0, pr.shape[1] - 1.001), np.clip(j, 0, pr.shape[0] - 1.001)
    i0, j0 = i.astype(int), j.astype(int)
    u, v = i - i0, j - j0
    D = (pr[j0, i0] * (1 - u) + pr[j0, i0 + 1] * u) * (1 - v) + (pr[j0 + 1, i0] * (1 - u) + pr[j0 + 1, i0 + 1] * u) * v
    D = np.where(dentro, D, -1)
    # la costa por la que se peina la malla: la orilla más metida en tierra de cada tramo, alisada
    zf = np.arange(b, d + 1)
    XF, ZF = np.meshgrid(np.arange(a + 10, c, .5), zf)
    YF = f(XF, ZF)
    tierra = np.cumsum((YF > 0)[:, ::-1], 1)[:, ::-1] > 0              # queda tierra más allá
    agua = YF < -.02
    dx = np.where(agua.any(1), XF[0][np.argmax(agua, 1)], np.nan)
    dx = np.interp(zf, zf[np.isfinite(dx)], dx[np.isfinite(dx)])
    dx = np.pad(dx, 6, mode='edge')
    dx = np.array([dx[k:k + 13].min() for k in range(len(zf))])
    del tierra
    zt = np.concatenate([cz[cz < b - 8], zf, cz[cz > d + 8]])
    xt = np.concatenate([cx[cz < b - 8], dx, cx[cz > d + 8]])
    g = np.arange(-900.0, 1000.0, 1.0)
    xg = np.interp(g, zt, xt)
    k = np.exp(-.5 * (np.arange(-24, 25) / 8.0) ** 2)
    xg = np.convolve(np.pad(xg, 24, mode='edge'), k / k.sum(), 'valid')
    fino = (g % 2 == 0) & (g > b - 20) & (g < d + 20) | (g % 20 == 0)
    return dict(cota=0.0, malla=MALLA, andar=ANDAR,
                rejilla=dict(x=EJE_X, z=EJE_Z, nx=len(x), nz=len(z), lecho=_b64(np.clip(np.round(Y * 500), -32000, 32000), '<i2', True),
                             orilla=_b64(np.clip(np.round(S * 100), -32000, 32000), '<i2', True), roca=_b64(np.clip(np.round(R * 20), 0, 255), 'u1'), pradera=_b64(np.round(D * 100), 'i1')),
                costa=[[float(q), round(float(w), 2)] for q, w in zip(g[fino], xg[fino])])


def construir(B, ctx):
    Q = _cortes(B, ctx)
    print(f'[mar] {len(Q)} puntos de roca que corta el agua')
    ctx.extra = {**(getattr(ctx, 'extra', None) or {}), 'mar': calcula(roca=Q)}


if __name__ == '__main__':
    m = calcula()
    if len(sys.argv) > 2 and sys.argv[1] == 'prueba':
        json.dump(m, open(sys.argv[2], 'w'), separators=(',', ':'))
    print(m['rejilla']['nx'], m['rejilla']['nz'], len(json.dumps(m)), 'bytes')
