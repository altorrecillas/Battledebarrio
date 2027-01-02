#!/usr/bin/env python3
"""Las tres texturas de muro de las calas: pintura de fachada, bloque pintado y cañizo (fichas en matlib_mp_calas_muros.py).

    OMP_NUM_THREADS=3 python3 -P calas_muros.py [mp_pintado …] [--rapido] [--salida carpeta] [--ficha]

La salida por defecto es $BDB_BORRADOR/assets/env/textures; los PNG intermedios van a la carpeta MP_TEX_FUENTE (lienzo.py)."""
import io  # noqa: F401
import json
import os
import sys

import numpy as np

AQUI = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [AQUI, os.path.abspath(os.path.join(AQUI, '..', '..'))]
from lienzo import F, FUENTE, TAU, Lienzo, guarda, lin, mezcla, paso  # noqa: E402
from matlib_mp_calas_muros import MATERIALS  # noqa: E402

C = lambda *v: np.array(v, F)  # noqa: E731


def centra(col, media):
    """Lleva la media del color a la que se pide, canal a canal."""
    return np.clip(col * (C(*media) / col.mean((0, 1), dtype=np.float64)), 0, 1)


def pintado(k):
    """Revoco fino pintado a rodillo: grano de arena tapado por la pintura, aguas del fratás y un lavado de lluvia que apenas se nota. Nada que se reconozca al repetirse."""
    L = Lienzo(3.0, 1536 * k, 8123)
    onda, med = L.ruido(0.35, 1.4, 2.0), L.ruido(0.02, 0.16, 1.6)
    fina, micro = L.ruido(0.0030, 0.011, 0.5), L.ruido(0.0019, 0.005, 0.2)
    arena = paso(0.5, 1.9, L.ruido(0.0030, 0.0075, 0.3))
    poro = paso(2.1, 2.9, L.ruido(0.0035, 0.010, 0.6))
    rod = L.ruido(0.006, 0.030, 0.9, np.pi / 2, 2.2)                         # piel de naranja del rodillo, algo estirada en vertical
    aguas = L.ruido(0.012, 0.22, 1.5, 0.35, 3.0)
    cx, cy = L.reparto(0.13, 0.42)
    r = L.reparte(np.stack([cx, cy, np.full(len(cx), 0.07), np.full(len(cx), 0.07), np.zeros(len(cx))], 1), 2.0, 2.3, 0.010 * med, 0.010 * L.ruido(0.02, 0.15, 1.6))
    zona = paso(0.70, 0.95, L.rango(L.ruido(0.3, 1.2, 2.0)))
    pelo = paso(0.0007, 0.0001, (r[1] - r[0]) / 2 + 0.00025 * fina) * zona * paso(-0.6, 0.8, med)
    h = 0.0016 * onda + 0.00042 * med + 0.00016 * aguas + 0.00013 * rod + 0.00026 * arena + 0.00010 * fina - 0.00045 * poro - 0.0006 * pelo
    col = C(0.72, 0.715, 0.70) * (1 + 0.010 * med + 0.012 * fina + 0.008 * rod + 0.008 * micro + 0.010 * aguas)[..., None]
    capa = L.rango(L.ruido(0.35, 1.5, 1.9) + 0.2 * med)
    col = col * (0.965 + 0.055 * capa)[..., None]
    velo = L.rango(L.ruido(0.03, 0.45, 1.5, np.pi / 2, 7.0))                 # lavado vertical, muy suave y por todas partes
    col = mezcla(col, col * C(0.80, 0.785, 0.755), 0.34 * paso(0.55, 1.0, velo) * (0.5 + 0.5 * paso(-1, 1, fina)))
    col = mezcla(col, C(0.46, 0.42, 0.36), 0.10 * paso(0.6, 1.0, L.rango(L.ruido(0.05, 0.7, 1.8) + 0.5 * med)) + 0.28 * poro)
    col = mezcla(col, C(0.27, 0.25, 0.22), pelo * 0.42)
    col = centra(col, (0.6688, 0.6638, 0.6488))
    rug = 0.84 + 0.02 * fina - 0.05 * paso(0.5, 1, capa) + 0.04 * velo
    guarda('mp_pintado', L, 1536, h.astype(F), col.astype(F), rug, disp=(h - 0.0016 * onda).astype(F), suave=0.5, liso=0.0010, cielo=0.02)


def bloque(k):
    """Bloque de hormigón vibrado de 40 × 20, junta rehundida de 1 cm y dos manos de pintura: la cara sigue porosa y la junta se marca."""
    L = Lienzo(2.0, 1024 * k, 8311)
    az, n = L.az, L.n
    X, Y = np.broadcast_to(L.x, (n, n)), np.broadcast_to(L.y, (n, n))
    fila = np.floor(Y / 0.2).astype(np.int32)
    med, fina, micro = L.ruido(0.02, 0.2, 1.6), L.ruido(0.0035, 0.012, 0.5), L.ruido(0.003, 0.007, 0.2)
    tx, ty = 0.0016 * L.ruido(0.02, 0.10, 1.2), 0.0016 * L.ruido(0.02, 0.10, 1.2)
    xx = X + 0.2 * (fila % 2)
    u, v = (xx % 0.4) - 0.2 + tx, (Y % 0.2) - 0.1 + ty
    cel = (np.floor(xx / 0.4).astype(np.int32) % 5) + 5 * (fila % 10)
    borde = np.minimum(0.1945 - np.abs(u), 0.0945 - np.abs(v)) + 0.0007 * fina
    cara = paso(-0.0005, 0.0035, borde)
    por = lambda a: a.astype(F)[cel]  # noqa: E731
    nivel, alabeo, giro = por(az.normal(0, 0.0009, 50)), por(az.normal(0, 0.006, 50)), por(az.normal(0, 0.010, 50))
    poro = paso(1.15, 2.1, L.ruido(0.004, 0.013, 0.7))
    arido = paso(0.3, 1.8, L.ruido(0.0045, 0.012, 0.4))
    falta = L.corte(L.ruido(0.012, 0.09, 1.9) + 1.5 * paso(0.014, 0.0, borde), 3.35, 0.002) * cara      # cantos picados
    junta = -0.0052 + 0.0008 * med + 0.0004 * fina
    h = cara * (nivel + alabeo * u + giro * v * 0.6 + 0.0005 * arido - 0.0012 * poro + 0.0002 * fina) + (1 - cara) * junta - 0.0028 * falta
    tono = por(az.normal(0, 0.030, 50))
    col = C(0.70, 0.69, 0.665) * (1 + tono * cara + 0.018 * med + 0.020 * fina + 0.014 * micro)[..., None]
    col = mezcla(col, C(0.40, 0.375, 0.335), (1 - cara) * 0.34 + 0.34 * poro * cara)
    velo = L.rango(L.ruido(0.03, 0.5, 1.5, np.pi / 2, 6.0))
    col = mezcla(col, col * C(0.72, 0.70, 0.665), 0.45 * paso(0.5, 1.0, velo))
    col = mezcla(col, C(0.36, 0.34, 0.31) * (1 + 0.1 * fina)[..., None], falta * 0.85)
    col = centra(col, (0.58, 0.571, 0.55))
    rug = 0.86 + 0.02 * fina + 0.05 * falta
    guarda('mp_bloque_pintado', L, 1024, h.astype(F), col.astype(F), rug, suave=0.5, liso=0.0008, cielo=0.03)


def canizo(k):
    """Cañizo de caña pelada: una caña cada 11 mm, con sus nudos, cosidas con alambre cada 40 cm. Unas doradas, otras ya grises del sol y la sal."""
    L = Lienzo(2.4, 1536 * k, 8527)
    az, n = L.az, L.n
    N = 214
    an = az.lognormal(0, 0.20, N)
    an = an / an.sum() * 2.4
    eje0 = np.concatenate([[0], np.cumsum(an)])
    # cada caña serpentea un poco y todas juntas bastante menos
    g = 0.0035 * L.ruido(0.5, 2.0, 1.5, np.pi / 2, 2.0) + 0.0011 * L.ruido(0.15, 0.6, 1.5, np.pi / 2, 5.0)
    X = (np.broadcast_to(L.x, (n, n)) + g) % 2.4
    i = np.clip(np.searchsorted(eje0, X, side='right') - 1, 0, N - 1)
    de = lambda a: np.asarray(a, F)[i]  # noqa: E731
    R = de(an / 2)
    y = np.broadcast_to(L.y, (n, n))
    w = (X - de((eje0[:-1] + eje0[1:]) / 2)) / (R * de(az.uniform(0.80, 0.99, N)))         # −1…1 dentro de la caña
    dentro = paso(1.03, 0.93, np.abs(w))
    tubo = np.sqrt(np.clip(1 - w * w, 0, 1)) * R
    # nudos: 26 a 40 cm, cada caña a su altura
    pn = np.array([2.4 / q for q in az.integers(6, 10, N)])
    dn = (y + de(az.uniform(0, 2.4, N))) % de(pn)
    dn = np.minimum(dn, de(pn) - dn)
    nudo = np.exp(-np.square(dn / 0.0035))
    vaina = paso(0.05, 0.0, dn) * de(az.random(N) < 0.45)
    fibra = L.ruido(0.0022, 0.007, 0.4, np.pi / 2, 30.0)
    med, fina = L.ruido(0.02, 0.3, 1.5), L.ruido(0.003, 0.012, 0.5)
    raja = paso(1.9, 2.5, L.ruido(0.003, 0.010, 0.6, np.pi / 2, 40.0)) * dentro
    alambre, hilo = L.cero(), L.cero()
    for j in range(6):
        y0 = 0.2 + 0.4 * j
        ox = az.uniform(0, 9)
        d = np.abs(y - y0 - 0.0022 * np.sin(X * TAU / 0.030 + ox) - 0.004 * np.sin(X * TAU / 2.4 + ox))
        hilo = np.maximum(hilo, paso(0.0022, 0.0010, d))
        alambre = np.maximum(alambre, paso(0.020, 0.0, d))
    h = dentro * (0.0008 + tubo * 0.85 + nudo * 0.0007 + 0.00005 * fibra + de(az.normal(0, 0.0007, N))) - (1 - dentro) * 0.0035 - raja * 0.0006
    h = h + hilo * 0.0016
    sol = np.clip(de(az.beta(1.5, 1.6, N)) + 0.16 * med, 0, 1)
    dorada, gris, parda = mezcla(lin('#d3b077'), lin('#b98f55'), L.rango(fibra)), mezcla(lin('#b7a98e'), lin('#92866f'), L.rango(fibra)), lin('#8a6238')
    col = mezcla(dorada, gris, paso(0.25, 0.85, sol))
    col = mezcla(col, parda, de(az.random(N) < 0.11) * 0.65)
    col = col * (1 + 0.07 * fina + de(az.normal(0, 0.09, N)))[..., None]
    col = mezcla(col, lin('#e0c896'), vaina * 0.35)
    col = mezcla(col, lin('#5f4526'), nudo * 0.62)
    col = mezcla(col, lin('#3a2a18'), raja * 0.6 + 0.35 * paso(0.72, 1.0, np.abs(w)) * dentro)
    col = mezcla(col, lin('#1a130b'), (1 - dentro) * 0.92)
    col = mezcla(col, lin('#7a4a28'), 0.16 * alambre * dentro)
    col = mezcla(col, lin('#6d655c'), hilo * 0.85)
    rug = np.clip(0.62 + 0.14 * sol + 0.05 * fina + 0.15 * (1 - dentro) - 0.1 * hilo, 0, 1)
    guarda('mp_canizo_viejo', L, 1536, h.astype(F), np.clip(col, 0, 1).astype(F), rug, suave=0.4, liso=0.0006, cielo=0.02)


HACE = {'mp_pintado': pintado, 'mp_bloque_pintado': bloque, 'mp_canizo_viejo': canizo}


def empaqueta(mat, salida, solo_ficha=False):
    from PIL import Image
    import procesa as P
    ruta = lambda q: os.path.join(FUENTE, f'{mat}_{q}')  # noqa: E731
    with open(ruta('info.json')) as f:
        info = json.load(f)
    diff, nor, orm = (Image.open(ruta(f'{q}.png')) for q in ('diff', 'nor', 'orm'))
    m = MATERIALS[mat]
    fi = P.ficha(mat, m, info, diff, orm)
    if not solo_ficha:
        a = np.asarray(nor.convert('RGB')).copy()
        a[..., 2] = 255
        o2 = orm.resize((m['res'] // 2,) * 2, Image.BOX)
        for qa, qn, qo in P.ESCALA:
            d = dict(albedo=P.codifica(diff, 'WEBP', quality=qa, method=6, exact=True), normal=P.codifica(Image.fromarray(a), 'JPEG', quality=qn, **P.RGB), orm=P.codifica(o2, 'JPEG', quality=qo, **P.RGB))
            if sum(map(len, d.values())) <= P.TOPE[m['res']]:
                break
        os.makedirs(os.path.join(salida, mat), exist_ok=True)
        for q, v in d.items():
            P.escribe(os.path.join(salida, mat, fi['files'][q]), v)
        print(f'{mat}: {sum(map(len, d.values())) / 1e6:.2f} MB, calidad {qa}/{qn}/{qo}')
    print('ficha:', {q: fi.get(q) for q in ('avg', 'avgRough', 'tile', 'pom')})
    return fi


if __name__ == '__main__':
    a = sys.argv[1:]
    destino = a[a.index('--salida') + 1] if '--salida' in a else os.path.join(os.environ['BDB_BORRADOR'], 'assets', 'env', 'textures')
    import procesa
    fichero = os.path.join(destino, 'materials.mas.E.json')
    fichas = json.load(open(fichero)) if os.path.exists(fichero) else {}
    for mat in [q for q in a if q in HACE] or list(HACE):
        if '--ficha' not in a:
            HACE[mat](1 if '--rapido' in a else 2)
        fichas[mat] = empaqueta(mat, destino, '--ficha' in a)
    procesa.escribe(fichero, json.dumps(fichas, indent=1, ensure_ascii=False).encode())
