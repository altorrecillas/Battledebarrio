#!/usr/bin/env python3
"""Hoja de follaje propia de las calas: `mp_calas_hojas_*` (2048 × 1024): pino carrasco en manojos, abanicos de palmito y romero.

    bash gpu.sh blender -P costa_calas_hojas.py -- hojas [celdas…]   celdas modeladas en 3D y fotografiadas de frente (Cycles)
    python3 costa_calas_hojas.py atlas                               las junta y mide la cobertura de cada mipmap

Por qué no basta la hoja de la costa: allí cada penacho lleva unas 180 agujas sueltas de 2 mm. A un metro es perfecto; de cinco metros en adelante el mipmap
las funde y cada ramita se lee como una hoja de arce. Aquí las agujas van en manojos con aire entre medias, como nacen de verdad, y el hueco entre manojos
(8-15 mm) sobrevive tres mipmaps: la copa sigue siendo de agujas a media distancia.
Entorno: MP_OBRA_CALAS (celdas intermedias), MP_SALIDA (donde va la hoja).  Todo es de creación propia.
"""
import json
import math
import os
import sys
from contextlib import contextmanager

import numpy as np

AQUI = os.path.dirname(os.path.abspath(__file__))
if AQUI not in sys.path:
    sys.path.insert(0, AQUI)
import costa_pinos as P  # noqa: E402

OBRA = os.environ.get('MP_OBRA_CALAS', os.path.join(P.CORTE, '..', 'calas', 'R', 'hojas'))
NOMBRE, ANCHO, ALTO = 'mp_calas_hojas', 2048, 1024
CELDA = {
    'pino_1': (0, 0, 512, 512, .60), 'pino_2': (512, 0, 512, 512, .60), 'pino_3': (0, 512, 512, 512, .60), 'pino_4': (512, 512, 512, 512, .60),
    'abanico_1': (1024, 0, 512, 512, .84), 'abanico_seco': (1536, 0, 512, 512, .84), 'romero_1': (1536, 512, 512, 512, .36),
    'roseta_1': (1024, 512, 256, 256, .26), 'roseta_2': (1280, 512, 256, 256, .26), 'seca': (1024, 768, 256, 256, .6), 'pina': (1280, 768, 256, 128, 0.0),
}
VERDE = np.array(((.132, .172, .052), (.165, .200, .066), (.100, .140, .046), (.185, .205, .078)))


def uv_celda(nombre, s, t, margen=3):
    x, y, w, h, _ = CELDA[nombre]
    return np.stack([(x + margen + np.asarray(s) * (w - 2 * margen)) / ANCHO, (y + margen + (1 - np.asarray(t)) * (h - 2 * margen)) / ALTO], -1)


@contextmanager
def puesta():
    """Los generadores de costa_pinos.py, con esta hoja en vez de la de la costa."""
    antes = {k: getattr(P, k) for k in ('CELDA', 'uv_celda', 'HOJAS', 'cob_media')}
    P.CELDA, P.uv_celda, P.HOJAS = CELDA, uv_celda, NOMBRE
    P.cob_media = lambda q: np.mean([json.load(open(os.path.join(OBRA, 'cobertura.json')))[k][:2] for k in q], 0).round(4).tolist()
    try:
        yield
    finally:
        for k, v in antes.items():
            setattr(P, k, v)


# ------------------------------------------------------------------------------------------------------------------- pino
def manojos(m, eje, n, por, largo, ang, r=.00115, limite=None, secas=.03, claro=1.0, abre=4.5, brote=.95):
    """n manojos de `por` agujas alrededor de la punta del eje: cada uno, un pincel que se abre poco, con aire hasta el de al lado."""
    rng = m.rng
    eje = np.asarray(eje, float)
    k = len(eje)
    f = 1 - brote * (np.arange(n) + rng.random(n)) / n             # de la punta hacia atrás, sin amontonarse
    az = np.arange(n) * 2.399963 + rng.normal(0, .25, n)
    fi = f * (k - 1)
    i = np.minimum(fi.astype(int), k - 2)
    p = eje[i] + (eje[i + 1] - eje[i]) * (fi - i)[:, None]
    t = P.unit(eje[i + 1] - eje[i])
    a = P.unit(np.cross(t, (0, 0, 1.0)))
    b = np.cross(t, a)
    al = np.radians(rng.uniform(*ang, n)) * (1 - .72 * np.clip((f - .72) / .28, 0, 1))
    tono = VERDE[rng.integers(0, len(VERDE), n)] * rng.uniform(.70, 1.28, (n, 1)) * claro
    seco = rng.random(n) < secas * (1.8 - f)
    tono[seco] = P.PARDO_PINO[rng.integers(0, 3, seco.sum())]
    L0 = rng.uniform(*largo, n) * (.80 + .20 * f)
    j = np.repeat(np.arange(n), por)
    N = len(j)
    sa = math.radians(abre)
    al2, az2 = al[j] + rng.normal(0, sa, N), az[j] + rng.normal(0, sa, N) / np.maximum(np.sin(al[j]), .25)
    lado = np.cos(az2)[:, None] * a[j] + np.sin(az2)[:, None] * b[j]
    d = np.cos(al2)[:, None] * t[j] + np.sin(al2)[:, None] * lado
    L = L0[j] * rng.uniform(.78, 1.06, N)
    s = np.linspace(0, 1, 5)
    cur = (rng.normal(.04, .05, n))[j]
    X = p[j][:, None] + rng.normal(0, .0012, (N, 1, 3)) + (L[:, None] * s)[..., None] * d[:, None] + ((L * cur)[:, None] * s ** 2)[..., None] * lado[:, None]
    X[:, :, 1] -= (L * .05)[:, None] * s ** 2
    if limite:
        x0, x1, y0, y1 = limite
        u = X[:, -1]
        ok = (u[:, 0] > x0) & (u[:, 0] < x1) & (u[:, 1] > y0) & (u[:, 1] < y1)
        X, j = X[ok], j[ok]
        N = len(X)
    c = tono[j] * rng.uniform(.88, 1.12, (N, 1))
    c = np.repeat(c[:, None], 5, 1) * np.linspace(.66, 1.16, 5)[None, :, None]
    c[:, 0] = c[:, 0] * .6 + np.array((.17, .12, .06)) * .4
    m.hebras(X, c, r * rng.uniform(.9, 1.15, N), .5, rug=.5)


def celda_pino(m, W, H, var):
    """Una ramita gris, partida en brotes que se ven uno a uno, y en la punta de cada brote su pincel de manojos."""
    rng = m.rng
    lim = (-W / 2 + .006, W / 2 - .006, .002, H - .006)
    madre = P.curva(rng, (0, -.01, 0), rng.uniform(-.14, .14), H * (.78, .70, .80, .72)[var], 12, .2, .01, .26)
    m.rama(madre, .0058, .0028, (.185, .145, .108), 6)
    br = [(madre[-5:], 1.0)]
    nl = (7, 8, 7, 8)[var]
    for j in range(nl):
        t = .10 + .74 * (j + rng.uniform(0, .45)) / nl
        i = int(t * 11)
        lado = 1 if (j + var) % 2 else -1
        L = (.30 - .15 * t) * rng.uniform(.78, 1.18)
        r = P.curva(rng, madre[i], lado * math.radians(rng.uniform(44, 76)), L, 9, .55, rng.uniform(-.25, .35), .2)
        r = r[np.abs(r[:, 0]) < W / 2 - .055]
        if len(r) < 5:
            continue
        m.rama(r, .0036, .0020, (.20, .155, .11), 5)
        br.append((r[-5:], .9))
        if L > .19 and rng.random() < .75:
            r2 = P.curva(rng, r[4], -lado * math.radians(rng.uniform(2, 26)), L * .52, 7, .4, rng.uniform(-.2, .35), .15)
            if np.abs(r2[:, 0]).max() < W / 2 - .05:
                m.rama(r2, .0027, .0018, (.20, .155, .11), 5)
                br.append((r2[-4:], .78))
    for e, k in br:
        e = e[e[:, 1] < H - .05]
        if len(e) < 3:
            continue
        manojos(m, e, int(rng.integers(19, 25) * k), 7, (.062, .092), (26, 62), limite=lim, claro=rng.uniform(.9, 1.12))


def celda_roseta(m, W, H, var):
    """El mismo pincel, mirado de punta: una estrella de manojos."""
    c = np.array((0, H / 2, 0.0))
    eje = np.linspace(c - (.004, .006, .07), c, 6)
    m.rama(eje, .004, .0025, (.2, .155, .11))
    manojos(m, eje, 25 + 3 * var, 7, (.080, .118), (38, 88), limite=(-W / 2 + .004, W / 2 - .004, .004, H - .004), claro=1.05)


# ------------------------------------------------------------------------------------------------------------------- palmito
def celda_abanico(m, W, H, var, seco=False):
    """Un abanico de palmito de frente: pecíolo con sus púas y unos 24 segmentos rígidos, unidos hasta la mitad y partidos en dos en la punta."""
    rng = m.rng
    cubo = np.array((0, .30, 0.0))
    pal = (.34, .25, .13) if seco else (.20, .24, .095)
    m.rama(np.linspace((0, -.01, 0), cubo + (0, .02, .004), 9), .0058, .0046, pal, 6, rug=.6)
    for j in range(20):
        y, sd = .01 + .27 * j / 20, 1 if j % 2 else -1
        m.rama(np.array(((sd * .005, y, 0), (sd * .010, y + .003, 0), (sd * .016, y + .009, 0))), .0016, .0004, np.array(pal) * .8, 4)
    n = 25
    an = np.linspace(-2.12, 2.12, n) + rng.normal(0, .018, n)
    R = .405 * (1 - .24 * (np.abs(an) / 2.12) ** 2) * rng.uniform(.93, 1.05, n)
    paso = 4.24 / (n - 1)
    for j in range(n):
        d = np.array((math.sin(an[j]), math.cos(an[j]), .0))
        cae = rng.uniform(.02, .09) + (rng.uniform(.1, .35) if seco else 0)
        union = rng.uniform(.40, .54)
        tono = rng.uniform(.82, 1.16)
        haz = np.array(((.34, .25, .135) if seco else (.155, .200, .088))) * tono
        enves = np.array(((.38, .30, .18) if seco else (.205, .235, .135))) * tono
        w = 2 * R[j] * union * math.tan(paso / 2) * 1.05
        for sd in (-1, 1):                                      # dos mitades: se separan en el último tramo
            g = sd * paso * .16
            d2 = np.array((math.sin(an[j] + g * .30), math.cos(an[j] + g * .30), 0))
            forma = lambda t, u=union: np.where(t < u, t / u, np.clip((1 - t) / (1 - u), 0, 1) ** .72) * np.where(t < u, 1, .96)  # noqa: E731
            m.hoja(cubo + (0, 0, rng.uniform(-.002, .002)), d2 * (1, 1, 0) + (0, 0, .02 * (j % 2)), (sd * math.cos(an[j]) * .42, -sd * math.sin(an[j]) * .42, 1), R[j] * rng.uniform(.96, 1.02), w * (.98 if sd < 0 else .94), forma,
                   haz, enves, pliegue=.55, curva=cae, nervio=haz * 1.35, nervios=1, abre=.0, nt=22, ns=2, rug=.55, onda=0, mancha=.05)


def celda_seco(m, W, H, var):
    celda_abanico(m, W, H, var, True)


# ------------------------------------------------------------------------------------------------------------------- romero
def celda_romero(m, W, H, var):
    """Mata de tallos leñosos derechos, cada uno un cepillo de hojas en aguja: verde oscuro por arriba, blanquecinas por debajo."""
    rng = m.rng
    for j in range(8):
        x0 = (j - 3.5) * .010
        a = (j - 3.5) / 3.5 * .62 + rng.normal(0, .06)
        L = H * rng.uniform(.70, .98) * (1 - .22 * abs(a))
        tallo = P.curva(rng, (x0, -.01, rng.uniform(-.02, .02)), a, L, 16, .75, rng.uniform(-.1, .1), .22)
        tallo = tallo[(np.abs(tallo[:, 0]) < W / 2 - .02) & (tallo[:, 1] < H - .02)]
        if len(tallo) < 6:
            continue
        m.rama(tallo, .0034, .0012, (.20, .155, .115), 5)
        k = len(tallo)
        for h in range(3 if L > .2 else 2):                     # ramitas laterales cortas
            i = int(rng.uniform(.25, .7) * k)
            s = 1 if h % 2 else -1
            lat = P.curva(rng, tallo[i], a + s * rng.uniform(.35, .7), L * rng.uniform(.22, .36), 8, .7, rng.uniform(-.2, .2), .15)
            lat = lat[(np.abs(lat[:, 0]) < W / 2 - .02) & (lat[:, 1] < H - .02)]
            if len(lat) > 4:
                m.rama(lat, .0018, .0009, (.20, .165, .115), 4)
                _cepillo(m, lat, int(len(lat) * 9), .10)
        _cepillo(m, tallo, int(k * 11), .22)


def _cepillo(m, eje, n, desde):
    rng = m.rng
    k = len(eje)
    f = desde + (1 - desde) * rng.random(n) ** .8
    fi = f * (k - 1)
    i = np.minimum(fi.astype(int), k - 2)
    p = eje[i] + (eje[i + 1] - eje[i]) * (fi - i)[:, None]
    t = P.unit(eje[i + 1] - eje[i])
    a = P.unit(np.cross(t, (0, 0, 1.0)))
    b = np.cross(t, a)
    az = rng.uniform(0, 6.283, n)
    al = np.radians(rng.uniform(28, 68, n))
    lado = np.cos(az)[:, None] * a + np.sin(az)[:, None] * b
    d = np.cos(al)[:, None] * t + np.sin(al)[:, None] * lado
    L = rng.uniform(.014, .026, n) * (1.1 - .45 * f)
    s = np.linspace(0, 1, 4)
    X = p[:, None] + (L[:, None] * s)[..., None] * d[:, None] + ((L * .12)[:, None] * s ** 2)[..., None] * lado[:, None]
    dorso = rng.random(n) < .30
    c = np.where(dorso[:, None], (.245, .262, .185), (.105, .138, .062)) * rng.uniform(.75, 1.25, (n, 1))
    m.hebras(X, np.repeat(c[:, None], 4, 1) * np.linspace(.8, 1.12, 4)[None, :, None], .00125 * rng.uniform(.85, 1.2, n), .55, rug=.6)


HACE = {**{f'pino_{k + 1}': (celda_pino, k) for k in range(4)}, 'roseta_1': (celda_roseta, 0), 'roseta_2': (celda_roseta, 1), 'seca': (P.celda_seca, 0),
        'abanico_1': (celda_abanico, 0), 'abanico_seco': (celda_seco, 0), 'romero_1': (celda_romero, 0)}
CLARO = {'pino': 1.42, 'roseta': 1.42, 'seca': 1.2, 'abanico': 1.34, 'romero': 1.38}


def celdas(nombres):
    P.HACE, P.CELDA, P.OBRA = HACE, CELDA, OBRA
    P.hojas_blender(nombres)


def atlas():
    from PIL import Image
    import impostores as imp
    C, N, O = np.zeros((ALTO, ANCHO, 4), np.float32), np.zeros((ALTO, ANCHO, 3), np.float32), np.zeros((ALTO, ANCHO, 3), np.float32)
    N[...], O[...] = (.5, .5, 1), (1, .7, 0)
    for nom, (x, y, w, h, _) in CELDA.items():
        s = np.s_[y:y + h, x:x + w]
        if nom == 'pina':
            c, n, o = P.celda_pina(h, w)
            C[s], N[s], O[s][..., :2] = c, n, o
            continue
        d = np.load(os.path.join(OBRA, 'celdas', nom + '.npz'))
        c, n, o = (d[k].astype(np.float32) for k in ('color', 'normal', 'aux'))
        a = np.clip(c[..., 3], 0, 1)
        lim = lambda p: imp.rellena(np.where(a[..., None] > 1e-3, p / np.maximum(a, 1e-3)[..., None], 0), np.where(a > .04, a, 0))  # noqa: B023,E731
        col, nor, aux = lim(c[..., :3]), lim(n[..., :3]), lim(o[..., :3])
        ao = np.clip(aux[..., 0], 0, 1)
        col = np.clip(col * CLARO[nom.split('_')[0]], 0, .92) * (.42 + .58 * ao)[..., None]
        C[s] = np.concatenate([col, np.clip(a * 1.14 - .02, 0, 1)[..., None]], -1)
        nor = P.unit(nor * 2 - 1)
        N[s] = nor * .5 + .5
        O[s] = np.stack([.35 + .65 * ao, np.clip(aux[..., 1], 0, 1), np.zeros_like(ao)], -1)
        q = C[y:y + h, x:x + w, 3]
        q[:2] = q[-2:] = 0
        q[:, :2] = q[:, -2:] = 0
        q[-2:] = a[-2:]                                         # el tallo llega hasta el borde de abajo
    srgb = np.where(C[..., :3] <= .0031308, C[..., :3] * 12.92, 1.055 * np.maximum(C[..., :3], 1e-8) ** (1 / 2.4) - .055)
    P.guarda(NOMBRE + '_color', np.concatenate([srgb, C[..., 3:]], -1), quality=84, alpha_quality=82)
    red = lambda q: q.reshape(ALTO // 2, 2, ANCHO // 2, 2, 3).mean((1, 3))  # noqa: E731
    P.guarda(NOMBRE + '_normal', P.unit(red(N) * 2 - 1) * .5 + .5, quality=84, use_sharp_yuv=True)
    P.guarda(NOMBRE + '_orm', red(O), quality=80)
    cob = {}
    for nom, (x, y, w, h, _) in CELDA.items():
        if nom == 'pina':
            continue
        f = imp.cobertura(C[y:y + h, x:x + w, 3], 7 if min(w, h) >= 512 else 6)
        k = np.arange(1, min(6, len(f)))
        cob[nom] = [round(float(v), 4) for v in np.linalg.lstsq(np.stack([k, k ** 2], 1).astype(float), np.array(f)[k] - 1, rcond=None)[0]] + [round(v, 2) for v in f]
        print('[atlas] cobertura', nom, cob[nom])
    json.dump(cob, open(os.path.join(OBRA, 'cobertura.json'), 'w'))


if __name__ == '__main__':
    orden, resto = P.args()
    if orden == 'hojas':
        celdas(resto or list(HACE))
    elif orden == 'atlas':
        atlas()
