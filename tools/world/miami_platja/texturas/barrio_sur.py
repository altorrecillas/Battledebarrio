#!/usr/bin/env python3
"""Tapias pobres del barrio: bloque de hormigón visto (`mp_bloque`) y cañizo (`mp_canizo`). Propias, por cálculo, sin descargas ni fotos dentro.

    OMP_NUM_THREADS=3 python3 -P barrio_sur.py [mp_bloque mp_canizo] [--rapido] [--salida carpeta] [--ficha]

MP_TEX_FUENTE: dónde quedan los PNG sin pérdidas. El bloque se baraja por piezas en el motor (`celdas`), así que ninguna mancha pasa de un bloque
a otro: churretes, humedades y pintadas van encima, en el color de vértice y en calcas.
"""
import io
import json
import os
import sys

import numpy as np

AQUI = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [AQUI, os.path.abspath(os.path.join(AQUI, '..', '..'))]
from lienzo import F, FUENTE, TAU, TONOS, Lienzo, guarda, lin, mezcla, paso  # noqa: E402
from barrio_pintadas import pintadas  # noqa: E402
from matlib_mp_barrio_sur import MATERIALS  # noqa: E402

TONOS['mp_bloque'] = (0.300, 1.0, (1.0, 1.0, 1.0))
TONOS['mp_canizo'] = (0.235, 1.0, (1.0, 1.0, 1.0))


def bloque(k):
    """40 × 20 con junta de 1 cm: piel porosa de hormigón vibrado (grano de 3-6 mm y huecos), cantos comidos, junta rehundida a dedo con rebabas
    que manchan el bloque, y cada pieza de una amasada distinta."""
    L = Lienzo(2.4, 1536 * k, 6301)
    az, nu, nv = L.az, 6, 12
    K = nu * nv
    med, fina, micro = L.ruido(0.012, 0.10, 1.6), L.ruido(0.0030, 0.012, 0.5), L.ruido(0.0024, 0.005, 0.2)
    q, U, V, B = L.trama(nu, nv, 0.5, 0.0040, 0.0013)
    come = np.maximum(paso(1.5, 2.8, L.ruido(0.010, 0.05, 1.3)) * 0.0075, 0)
    e = B - 0.0052 + 0.0008 * med + 0.0006 * fina - come
    # esquinas saltadas en uno de cada cinco
    du, dv = 0.2 - np.abs(U), 0.1 - np.abs(V)
    roto = (az.random(K) < 0.20)[q] & (np.sign(U) == az.choice([-1, 1], K)[q]) & (np.sign(V) == az.choice([-1, 1], K)[q])
    e = np.where(roto, np.minimum(e, (du * 0.8 + dv) - az.uniform(0.016, 0.040, K).astype(F)[q] + 0.004 * med), e)
    grano = L.por_pieza(q, L.ruido(0.0034, 0.0085, 0.25), K)
    poro = L.por_pieza(q, L.ruido(0.0038, 0.011, 0.5), K)
    zona = L.por_pieza(q, L.ruido(0.05, 0.4, 1.8), K)
    abierto = az.uniform(0.0, 1.0, K).astype(F)[q]                            # unos salieron del molde más cerrados que otros
    hueco = paso(1.25 + 0.5 * (1 - abierto), 2.3 + 0.4 * (1 - abierto), poro + 0.25 * zona)
    arido = paso(0.9, 1.7, grano)
    plano = az.normal(0, 0.0011, K).astype(F)[q] + U * az.normal(0, 0.007, K).astype(F)[q] + V * az.normal(0, 0.010, K).astype(F)[q]
    canto = 0.0042 * np.clip(1 - e / 0.0060, 0, 1) ** 1.8
    top = plano + 0.00055 * arido + 0.00030 * fina - 0.0026 * hueco + 0.0003 * med - canto
    pieza = paso(-0.0005, 0.0006, e)
    # junta: rehundida unos 5 mm, repasada a dedo; donde rebosó, queda a ras o por encima y tizna la pieza
    rebosa = L.rango(L.ruido(0.05, 0.55, 1.5))
    lleno = paso(0.60, 0.90, rebosa)
    fondo = -0.0058 + 0.0054 * lleno + 0.0006 * med + 0.00035 * fina - 0.0012 * paso(1.6, 2.6, poro)
    h = np.where(pieza > 0.5, top, fondo)
    h = h * 1.0 + 0.0
    h = np.maximum(h, np.where((e < 0.006) & (lleno > 0.55), fondo * 0.4 + 0.0008 * med, -1)).astype(F)
    tizna = lleno * paso(0.030 + 0.02 * med.clip(-1, 1), 0.0, e) * paso(-0.6, 0.8, med + 0.5 * fina) * pieza
    # ---- color
    tono = az.normal(0, 0.105, K).astype(F)[q]
    calor = az.normal(0, 0.030, K).astype(F)[q]
    col = mezcla(lin('#8d8a83'), lin('#a19e95'), np.clip(0.5 + 0.26 * zona + 0.10 * med, 0, 1))
    col = col * (1 + tono + 0.050 * fina + 0.040 * micro + 0.035 * med)[..., None] * np.stack([1 + calor, np.ones_like(calor), 1 - calor], -1)
    ca = L.rango(L.por_pieza(q, L.ruido(0.006, 0.014, 0.4), K))[..., None]
    col = mezcla(col, np.where(ca < 0.45, lin('#77736c'), np.where(ca < 0.8, lin('#a59a86'), lin('#c2beb4'))), arido * 0.42)
    col = mezcla(col, lin('#4a4742'), hueco * 0.72)
    sal = L.rango(L.por_pieza(q, L.ruido(0.03, 0.25, 1.7), K) + 0.3 * med)
    col = mezcla(col, lin('#c9c6be'), 0.42 * paso(0.84, 1.0, sal) * (az.random(K) < 0.35).astype(F)[q])
    col = mezcla(col, lin('#b9b2a4') * (1 + 0.08 * fina)[..., None], tizna * 0.55)
    mort = mezcla(lin('#8b867b'), lin('#a8a292'), np.clip(0.5 + 0.25 * med + 0.4 * (lleno - 0.5), 0, 1)) * (1 + 0.09 * fina + 0.06 * micro)[..., None]
    mort = mezcla(mort, lin('#5b574e'), 0.50 * (1 - lleno) * paso(0.006, 0.0, B + 0.001 * med))
    col = mezcla(mort, col, pieza)
    col = mezcla(col, lin('#8f8a80') * (1 + 0.14 * grano)[..., None], paso(0.004, -0.004, e) * roto * 0.6)
    rug = np.clip(0.90 + 0.03 * fina + 0.05 * hueco - 0.03 * tizna, 0, 1)
    guarda('mp_bloque', L, 1536, h, col, rug, suave=0.45, liso=0.0010, cielo=0.03)


def canizo(k):
    """Caña partida y entera, puesta de pie y cosida con alambre: capa de delante (con huecos) y otra detrás; nudos, cañas rotas, gris de sol."""
    L = Lienzo(2.0, 1024 * k, 6407)
    az, n = L.az, L.n
    med, fina = L.ruido(0.010, 0.10, 1.5), L.ruido(0.0030, 0.012, 0.5)
    vag = L.ruido(0.25, 1.9, 2.4, np.pi / 2, 4.0)
    veta = L.ruido(0.0028, 0.010, 0.6, np.pi / 2, 30.0)
    humed = L.ruido(0.008, 0.10, 1.5, np.pi / 2, 11.0)
    h, col, rug = L.cero(-0.011), np.broadcast_to(lin('#2b241a'), (n, n, 3)).copy(), L.cero(0.95)
    X = np.broadcast_to(L.x, (n, n))
    for capa, (z0, cubre) in enumerate(((-0.0075, 0.96), (0.0, 0.90))):
        x, cana = 0.0, []
        while x < L.lado - 0.004:
            d = float(np.clip(az.normal(0.0105, 0.0022), 0.006, 0.017))
            if x + d > L.lado:
                d = L.lado - x
            if az.random() < cubre:
                cana.append((x + d / 2, d / 2))
            x += d + az.uniform(0.0, 0.0016)
        for c, r in cana:
            m = int(np.ceil((r + 0.010) / L.px))
            i0 = int(round(c / L.px))
            ix = np.arange(i0 - m, i0 + m + 1) % n
            incl = az.normal(0, 0.0022)
            u = ((ix * L.px + L.px / 2 - c + L.lado / 2) % L.lado - L.lado / 2)[None, :] - 0.0045 * vag[:, ix] * 0.35 - incl * np.sin(TAU * L.y / L.lado)
            t = u / r
            dentro = np.abs(t) < 1
            perfil = np.sqrt(np.clip(1 - t * t, 0, 1))
            pn = az.uniform(0, 0.3)                                            # nudos cada 24-38 cm
            paso_n = L.lado / az.integers(5, 9)
            dn = np.abs((L.y - pn + paso_n / 2) % paso_n - paso_n / 2)
            nudo = np.exp(-np.square(dn / 0.0038))
            z = z0 + r * 0.95 * (perfil - 0.55) + az.normal(0, 0.0011) + 0.0010 * nudo * perfil - 0.0006 * np.exp(-np.square((dn - 0.007) / 0.003))
            if az.random() < 0.16:                                              # partida: enseña la canal
                z = z - 0.0035 * paso(0.75, 0.25, np.abs(t + az.normal(0, 0.15))) * paso(0.0, 0.4, np.sin(TAU * L.y / L.lado + az.uniform(0, 6)) + 0.6)
            edad = np.clip(az.beta(2.2, 1.6) + 0.10 * vag[:, ix], 0, 1)
            base = mezcla(mezcla(lin('#c2a46a'), lin('#a8854c'), az.random()), mezcla(lin('#978b76'), lin('#77705f'), az.random()), edad)
            base = base * (1 + az.normal(0, 0.09) + 0.10 * veta[:, ix] + 0.05 * fina[:, ix])[..., None]
            base = mezcla(base, lin('#5a4a30'), 0.55 * nudo + 0.20 * paso(0.5, 1.0, np.abs(t)))
            moho = paso(0.7, 2.4, humed[:, ix] + az.normal(0, 0.8))
            base = mezcla(base, lin('#3d372b'), 0.45 * moho)
            if capa == 0:
                base = base * 0.42
            gana = dentro & (z > h[:, ix])
            h[:, ix] = np.where(gana, z, h[:, ix])
            col[:, ix] = np.where(gana[..., None], base, col[:, ix])
            rug[:, ix] = np.where(gana, 0.62 + 0.16 * edad + 0.05 * veta[:, ix], rug[:, ix])
    for f in range(4):                                                         # alambre galvanizado, cosido: pasa por delante y por detrás
        y0 = (f + 0.5) * 0.5
        for fase, s in ((0.0, 1), (np.pi, -1)):
            yy = y0 + 0.0016 * np.sin(X * TAU / (L.lado / 90) + fase) + 0.006 * np.sin(X * TAU / L.lado * 2 + f) + 0.0012 * med
            d = np.abs((L.y - yy + 1.0) % 2.0 - 1.0)
            w = paso(0.0016, 0.0008, d)
            z = 0.0062 + 0.0022 * np.sin(X * TAU / (L.lado / 90) + fase) + 0.0006 * np.sqrt(np.clip(1 - np.square(d / 0.0014), 0, 1))
            g = (w > 0.5) & (z > h)
            h = np.where(g, z, h)
            col = np.where(g[..., None], lin('#6d6a64') * (1 + 0.25 * fina)[..., None], col)
            rug = np.where(g, 0.5, rug)
    guarda('mp_canizo', L, 1024, h.astype(F), col.astype(F), rug.astype(F), suave=0.35, liso=0.0008, cielo=0.03)


TODO = {'mp_bloque': bloque, 'mp_canizo': canizo, 'mp_pintadas': pintadas}


def empaqueta(salida, solo_ficha=False):
    from PIL import Image
    import procesa as P
    fichas = {}
    hoja = os.path.join(FUENTE, 'mp_pintadas.png')
    if os.path.exists(hoja):                                                   # solo color y alfa: el relieve es el del muro
        im = Image.open(hoja)
        os.makedirs(os.path.join(salida, 'mp_pintadas'), exist_ok=True)
        d = P.codifica(im, 'WEBP', quality=86, method=6, alpha_quality=70)
        P.escribe(os.path.join(salida, 'mp_pintadas', 'albedo.webp'), d)
        m = MATERIALS['mp_pintadas']
        fichas['mp_pintadas'] = dict(tile=1, surface='concrete', tint=True, rough=.72, normal=1.0, like='decals', avg=[.25, .2, .2], avgRough=.72, avgMetal=0, maps=['albedo'], files=dict(albedo='albedo.webp'), alpha=True, src='propio', res=m['res'], fase2=True)
        print(f'mp_pintadas: {len(d) / 1e6:.2f} MB')
    for mat, m in MATERIALS.items():
        ruta = lambda q: os.path.join(FUENTE, f'{mat}_{q}')  # noqa: E731,B023
        if not os.path.exists(ruta('info.json')):
            continue
        with open(ruta('info.json')) as f:
            info = json.load(f)
        diff, nor, orm = (Image.open(ruta(f'{q}.png')) for q in ('diff', 'nor', 'orm'))
        fi = fichas[mat] = P.ficha(mat, m, info, diff, orm)
        if solo_ficha:
            continue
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
        print(f'{mat}: {sum(map(len, d.values())) / 1e6:.2f} MB, calidad {qa}/{qn}/{qo}, media {fi["avg"]}')
    P.escribe(os.path.join(salida, 'materials.mas.4.json'), json.dumps(fichas, indent=1, ensure_ascii=False).encode())


if __name__ == '__main__':
    a = sys.argv[1:]
    destino = a[a.index('--salida') + 1] if '--salida' in a else os.path.join(os.environ.get('BDB_BORRADOR', ''), 'assets', 'env', 'textures')
    quiero = [v for v in a if v in TODO] or list(TODO)
    if '--ficha' not in a:
        for v in quiero:
            TODO[v](1 if '--rapido' in a else 2)
    empaqueta(destino, '--ficha' in a)
