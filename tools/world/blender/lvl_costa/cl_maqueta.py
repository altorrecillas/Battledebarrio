"""Suplente de las calas: pone en volúmenes lisos lo que todavía no ha hecho su módulo, para poder andar, medir y jugar el mapa desde el primer día.

Lo llama cl_juego.py. Cada trozo desaparece solo en cuanto existe el archivo del módulo que lo hace de verdad (FALTA): con todos hechos, no dibuja nada.
COSTA_MAQUETA=1 con --only cl_juego saca el mapa entero de maqueta en diez segundos: el trazado pelado, para separar un fallo suyo de uno de los módulos.
"""
import math
import os

import numpy as np

from . import base as b
from . import cl_plano as P

# módulo que lo hará → tipos de pieza del trazado que pone en su lugar
FALTA = {
    'cl_tapias': ('tapia', 'muro', 'muro de contención', 'muro de bancal', 'murete', 'parterre', 'celosía', 'seto'),
    'cl_edificios': ('edificio',),
    'cl_paseo': ('panel', 'jardinera'),
    'cl_terreno': ('cresta de roca',),
}
MATERIAL = {'parterre': 'mp_piedra', 'muro de contención': 'mp_piedra', 'muro de bancal': 'mp_piedra', 'celosía': 'mp_tabla', 'panel': 'mp_tabla', 'jardinera': 'mp_hormigon', 'seto': 'mp_roca', 'cresta de roca': 'mp_roca'}


def suelo(B, ctx):
    """El trazado a medio metro en lo que se pisa y a dos metros alrededor."""
    x0, z0, x1, z1 = -105.0, -12.0, 110.0, 172.0
    for paso, baja in ((.5, 0.0), (2.0, .06)):
        X, Z = np.meshgrid(np.arange(x0, x1 + .01, paso), np.arange(z0, z1 + .01, paso))
        dentro = P.dentro(P.LIMITE, X, Z)
        for _ in range(4 if paso < 1 else 0):
            dentro[1:-1, 1:-1] |= dentro[:-2, 1:-1] | dentro[2:, 1:-1] | dentro[1:-1, :-2] | dentro[1:-1, 2:]
        Y = ctx.suelo(X, Z) - baja
        c = dentro[:-1, :-1] & dentro[1:, :-1] & dentro[:-1, 1:] & dentro[1:, 1:]
        J, I = np.nonzero(c if paso < 1 else ~c)
        n = X.shape[1]
        for bj in range(0, X.shape[0], int(48 / paso)):    # en trozos de 48 m, como todo lo demás
            for bi in range(0, n, int(48 / paso)):
                m = (J >= bj) & (J < bj + int(48 / paso)) & (I >= bi) & (I < bi + int(48 / paso))
                if not m.any():
                    continue
                k = J[m] * n + I[m]
                T = np.concatenate([np.stack([k, k + n, k + 1], 1), np.stack([k + 1, k + n, k + n + 1], 1)])
                u, inv = np.unique(T, return_inverse=True)
                V = np.stack([X.ravel()[u], Y.ravel()[u], Z.ravel()[u]], 1)
                arena = float(np.median(V[:, 1])) < 6
                b.malla(B, 'mp_tierra', [tuple(map(float, v)) for v in V], [tuple(map(int, t)) for t in inv.reshape(-1, 3)], [(float(v[0]), float(-v[2])) for v in V], (1.15, 1.1, .95, 1) if arena else (.9, .9, .9, 1), 'vc', True)


def _murete(B, p, alto=None):
    a, e, c, d = p['poligono'][:4]
    if math.dist(a, e) < math.dist(e, c):
        a, e, c, d = e, c, d, a
    S, T = P.rejilla('suelo'), P.rejilla('tapa')
    f, g, ancho = ((a[0] + d[0]) / 2, (a[1] + d[1]) / 2), ((e[0] + c[0]) / 2, (e[1] + c[1]) / 2), math.dist(e, c)
    L = math.dist(f, g)
    m = max(1, int(L / 2 + .5))
    yaw = math.atan2(g[0] - f[0], g[1] - f[1])
    mat = MATERIAL.get(p['tipo'], 'mp_enfoscado')
    for k in range(m):
        q = [(f[0] + (g[0] - f[0]) * t, f[1] + (g[1] - f[1]) * t) for t in ((k + .25) / m, (k + .5) / m, (k + .75) / m)]
        j, i = P.casilla([v[0] for v in q], [v[1] for v in q])
        y0, y1 = float(S[j, i].min()) - .6, float(T[j, i].max())
        if y1 - y0 < .9:
            continue
        x, z = q[1]
        B.obox(mat, (x, y0, z), (ancho, y1 - y0, L / m + .02), yaw, (1, 1, 1, 1), 'vc')
        B.collider_obox((round(x, 3), round(y0, 3), round(z, 3)), (round(ancho, 3), round(y1 - y0, 3), round(L / m + .02, 3)), round(yaw, 5), 'concrete')


def _cajas(M, lo, hi, tol):
    """Casillas contiguas con el mismo remate, juntas en rectángulos."""
    M, H = M.copy(), np.round(hi / tol).astype(int)
    for j, i in np.argwhere(M):
        if not M[j, i]:
            continue
        h, e, d = H[j, i], i, j
        while e + 1 < P.NX and M[j, e + 1] and H[j, e + 1] == h:
            e += 1
        while d + 1 < P.NZ and M[d + 1, i:e + 1].all() and (H[d + 1, i:e + 1] == h).all():
            d += 1
        M[j:d + 1, i:e + 1] = False
        r = (slice(j, d + 1), slice(i, e + 1))
        yield [P.X0 + i * P.PASO, float(lo[r].min()), P.Z0 + j * P.PASO], [P.X0 + (e + 1) * P.PASO, float(hi[r].max()), P.Z0 + (d + 1) * P.PASO]


def edificios(B):
    """Bloques macizos a menos de 20 m de lo jugable y los forjados de las dos salas en las que se entra."""
    S, T, t0, t1 = (P.rejilla(k).astype(float) for k in ('suelo', 'tapa', 'techo0', 'techo1'))
    Z, X = np.meshgrid(P.Z0 + (np.arange(P.NZ) + .5) * P.PASO, P.X0 + (np.arange(P.NX) + .5) * P.PASO, indexing='ij')
    cerca = P.dentro(P.LIMITE, X, Z)
    for _ in range(40):
        cerca[1:-1, 1:-1] |= cerca[:-2, 1:-1] | cerca[2:, 1:-1] | cerca[1:-1, :-2] | cerca[1:-1, 2:]
    sala = np.zeros(S.shape, bool)
    for p in P.de_tipo('interior'):
        sala |= P.dentro(p['poligono'], X, Z)
    for a, c in [*_cajas(cerca & (T - S > 4.3), S - .6, T, .5), *_cajas(sala & (t1 > -90), t0, t1, .25)]:
        B.box('mp_enfoscado', a, c, (1, 1, 1, 1), 'vc')
        B.collider_box(a, c)


def arcos(B):
    """Los tres arcos, casilla a casilla: por debajo siguen la cuesta de la escalera; con la cota del centro, arriba no cabría una persona."""
    t0, t1 = P.rejilla('techo0').astype(float), P.rejilla('techo1').astype(float)
    for p in P.de_tipo('techo'):
        Q = p['poligono']
        M = np.zeros(t0.shape, bool)
        (j0, i0), (j1, i1) = P.casilla(min(q[0] for q in Q), min(q[1] for q in Q)), P.casilla(max(q[0] for q in Q), max(q[1] for q in Q))
        r = (slice(int(j0) - 1, int(j1) + 2), slice(int(i0) - 1, int(i1) + 2))
        M[r] = (t0[r] < 900) & (t1[r] - t0[r] > .1)
        tramo = np.round(t0 / .35)
        for v in np.unique(tramo[M]):
            for lo, hi in _cajas(M & (tramo == v), t0, t1, .1):
                B.box('mp_piedra', lo, hi, (1, 1, 1, 1), 'vc')
                B.collider_box(lo, hi, 'concrete')


def construir(B, ctx):
    falta = list(FALTA) if os.environ.get('COSTA_MAQUETA') else [m for m in FALTA if m not in ctx.modulos or not hasattr(ctx.modulos[m], 'construir')]
    if not falta:
        return
    print('[maqueta] volúmenes lisos en lugar de: ' + ', '.join(falta))
    if 'cl_terreno' in falta:
        suelo(B, ctx)
        if not hasattr(ctx, 'cota'):
            ctx.cota = ctx.suelo
    if 'cl_edificios' in falta:
        edificios(B)
    if 'cl_tapias' in falta:
        arcos(B)
    for m in falta:
        for p in P.de_tipo(*FALTA[m]):
            if p['altura'] < 4.3:
                _murete(B, p)
