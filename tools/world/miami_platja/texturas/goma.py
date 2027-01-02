#!/usr/bin/env python3
"""Suelo y piezas de la plaza del barrio (mp_caucho, mp_hormigon_blanco, mp_polietileno): originales, hechos por cálculo, sin descargas ni fotos dentro.

    OMP_NUM_THREADS=3 nice -n 10 python3 -P tools/world/miami_platja/texturas/goma.py [mp_caucho …] [--rapido]   fuente, compresión y ficha
      --ficha      solo la ficha
      MP_TEX_FUENTE=<carpeta de los PNG>   MP_TEX_SALIDA=<borrador>/assets/env/textures

Escribe en la salida los archivos de cada material, `detail/mp_caucho.jpg` (gránulo a 3.400 px/m) y `materials.mas.2.json`.
Las fichas están aquí (FICHAS) y se reconocen por `fase2`: la superficie de pasos e impactos la lee lvl_costa/level.py de ellas.
"""
import io
import json
import os
import sys

import numpy as np
from PIL import Image, ImageFile

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import lienzo  # noqa: E402
from lienzo import F, TAU, Lienzo, guarda, mezcla, paso  # noqa: E402
from muros import chorretones  # noqa: E402

C = lambda *v: np.array(v, F)  # noqa: E731
SAL = os.environ.get('MP_TEX_SALIDA', os.path.join(lienzo.TALLER, '..', 'barrio', 'borrador', 'assets', 'env', 'textures'))
ImageFile.MAXBLOCK = 1 << 26   # un JPEG progresivo grande no cabe en el búfer de serie
RGB = dict(subsampling=0, optimize=True, progressive=True, keep_rgb=True)

# luminancia, contraste y viraje finales (lienzo.revela)
lienzo.TONOS.update({
    'mp_caucho': (0.600, 1.0, (1.0, 1.0, 1.0)),
    'mp_hormigon_blanco': (0.500, 1.0, (1.0, 1.0, 1.0)),
    'mp_polietileno': (0.820, 1.0, (1.0, 1.0, 1.0)),
})

FICHAS = {
    # gránulo continuo (EPDM), neutro y claro: el color lo pone COLOR_0.rgb. COLOR_0.a = 1 limpio; menos, arena entre los granos
    'mp_caucho': dict(antitile=True, tile=2.4, surface='caucho', ground=True, charco=True, tint=True, rough=1.0, normal=1.0, like='concrete_floor', contrast=1.0,
                      wear=dict(dirt=0.80, wet=0.78, gum=0.05), detail='mp_caucho', detailTile=0.30, detailStrength=0.85),
    # encofrado blanco. COLOR_0.a = cuánto lo han pulido (0 áspero … 1 pulido): `capa`, con el orden en el tercer canal del ORM
    'mp_hormigon_blanco': dict(tile=3.0, surface='concrete', ground=True, charco=True, tint=True, rough=1.0, normal=1.0, like='concrete_floor', contrast=1.0,
                               capa=dict(color=(0.500, 0.484, 0.446), rough=0.50), wear=dict(dirt=0.55, wet=0.75, gum=0.03), detail='mp_concrete', detailTile=0.45, detailStrength=0.5),
    # tablero de plástico de los juegos: piel de naranja y arañazos. Teñible
    'mp_polietileno': dict(antitile=True, tile=1.0, surface='plastic', tint=True, rough=1.0, normal=1.0, like='metal_paint', contrast=1.0, wear=dict(dirt=0.55, wet=0, gum=0)),
}
# (píxeles, color, normal, ORM, lado del ORM)
CALIDAD = {'mp_caucho': (1536, 62, 52, 58, 768), 'mp_hormigon_blanco': (1536, 82, 72, 74, 768), 'mp_polietileno': (512, 84, 78, 78, 256)}


# ------------------------------------------------------------------------------------------------ caucho
def caucho(k):
    """Gránulo de 1,5 a 4 mm pegado con resina y extendido a llana: no es liso del todo (pasadas de llana y grumos), en unas zonas está cerrado y
    pulido por el uso y en otras se ha soltado grano y asoma la resina. Cercos blanquecinos de agua seca."""
    L = Lienzo(2.4, 1536 * k, 8201)
    az = L.az
    onda, med = L.ruido(0.25, 1.1, 2.1), L.ruido(0.02, 0.14, 1.6)
    fina = L.ruido(0.004, 0.014, 0.6)
    llana = L.cero()                                                       # pasadas de llana: medias lunas que apenas marcan
    for _ in range(80):
        R, w, g = az.uniform(0.20, 0.50), az.uniform(0.10, 0.18), az.uniform(0, TAU)
        x, y = az.uniform(0, L.lado, 2)
        ix, X, Y = L.ventana(x, y, 0.34)
        d = np.hypot(X + R * np.cos(g), Y + R * np.sin(g)) - R
        an = np.arctan2(Y + R * np.sin(g), X + R * np.cos(g)) - g
        an = (an + np.pi) % TAU - np.pi
        m = paso(w / 2, w / 2 - 0.012, np.abs(d)) * paso(0.34 / R, 0.20 / R, np.abs(an))
        llana[ix] = llana[ix] * (1 - m) + m * (d / w + az.normal(0, 0.25))
    uso = L.rango(L.ruido(0.18, 1.2, 2.0) + 0.25 * med)                    # por donde se pisa: grano cerrado y liso
    suelta = L.rango(L.ruido(0.03, 0.5, 1.5) + 0.3 * fina)                 # por donde se deshace
    x, y = L.reparto(0.00285, 0.48)
    a = np.clip(az.lognormal(np.log(0.00162), 0.26, len(x)), 0.0009, 0.0032)
    i, j = (x / L.px).astype(int) % L.n, (y / L.px).astype(int) % L.n
    falta = az.random(len(x)) < 0.012 + 0.42 * paso(0.90, 0.995, suelta[j, i])
    alto = np.where(falta, 0.0001, 0.00062 - 0.00030 * uso[j, i])
    Z, ID, Q = L.granos(x, y, a, a * az.uniform(0.62, 0.98, len(x)), az.uniform(0, TAU, len(x)), alto, az.uniform(0, 0.00022, len(x)) * (1 - 0.6 * uso[j, i]), 6, 3.0, 0.24)
    hay = (ID >= 0) & ~falta[np.maximum(ID, 0)]
    h0 = np.where(hay, Z, -0.0005).astype(F)
    h = (h0 + 0.0011 * onda + 0.00040 * med + 0.00042 * llana).astype(F)
    # grano suelto perdido del todo: picadas de 4 a 12 mm
    pica = L.corte(L.ruido(0.006, 0.03, 1.2) + 0.9 * paso(0.84, 1.0, suelta) * 2 - 1.1, 2.35, 0.0016)
    h = h - 0.0016 * pica
    # color: neutro. El grano cambia de uno a otro (mezcla de tandas), la resina entre granos es más oscura
    t = np.exp(az.normal(0, 0.125, len(x)))
    clase = az.random(len(x))
    t = np.where(clase < 0.030, t * 1.28, np.where(clase > 0.965, t * 0.62, t)).astype(F)
    tono = (1 + az.normal(0, 0.016, (len(x), 3))).astype(F)
    col = np.where(hay[..., None], (C(0.615, 0.612, 0.605) * t[:, None] * tono)[np.maximum(ID, 0)], C(0.34, 0.335, 0.33))
    col = col * (1 - 0.20 * paso(0.55, 1.0, Q) * hay)[..., None]
    seca = L.rango(L.ruido(0.10, 1.0, 1.9) + 0.25 * med)                   # lavado: más claro; con el cerco de agua seca en el borde
    col = col * (1 + 0.15 * paso(0.55, 0.95, seca))[..., None]
    cerco = np.exp(-np.square((seca - 0.72) / 0.014)) * paso(0.3, 0.8, L.rango(med))
    col = mezcla(col, C(0.84, 0.83, 0.80), 0.26 * cerco)
    roce = paso(1.9, 2.9, L.ruido(0.006, 0.20, 1.2, 0.7, 9.0)) * uso + paso(2.1, 3.0, L.ruido(0.006, 0.20, 1.2, 2.3, 9.0)) * uso      # zapatillas que frenan
    col = mezcla(col, C(0.27, 0.265, 0.26), np.clip(roce, 0, 1) * 0.38)
    col = mezcla(col, C(0.215, 0.205, 0.195), pica * 0.62)
    mugre = paso(0.66, 1.0, L.rango(L.ruido(0.04, 0.7, 1.7) - 0.3 * med))
    col = mezcla(col, C(0.34, 0.325, 0.30), mugre * (0.10 + 0.40 * (~hay)))
    col = col * (1 + 0.035 * onda + 0.03 * med)[..., None]
    rug = 0.90 - 0.20 * paso(0.45, 1.0, uso) * hay + 0.05 * (~hay) + 0.03 * fina
    guarda('mp_caucho', L, 1536, h, col, np.clip(rug, 0.5, 1), disp=h0 + 0.00055 * med - 0.0016 * pica, suave=0.45, liso=0.0009, cielo=0.015)


def detalle_caucho():
    """Gránulo a 3.400 px/m en una tesela de 30 cm. Mismo formato que make_detail.py: RG micronormal, B cresta y cavidad."""
    L = Lienzo(0.30, 1024, 8290)
    az = L.az
    x, y = L.reparto(0.00245, 0.46)
    a = np.clip(az.lognormal(np.log(0.00150), 0.26, len(x)), 0.0008, 0.0030)
    Z, ID, Q = L.granos(x, y, a, a * az.uniform(0.60, 0.96, len(x)), az.uniform(0, TAU, len(x)), a * az.uniform(0.45, 0.72, len(x)), az.uniform(0, 0.0004, len(x)), 6, 3.2, 0.26)
    Z = np.where(ID >= 0, Z, -0.0007) + 0.00007 * L.ruido(0.0006, 0.003, 0.5)
    Z = L.difumina(Z.astype(F), 0.00022)
    gx, gy = L.grad(Z)
    nx, ny = -gx * 0.60, gy * 0.60
    w = 1 / np.sqrt(1 + nx * nx + ny * ny)
    b = np.where(ID >= 0, 0.085 * az.normal(0, 1, len(x)).astype(F)[np.maximum(ID, 0)], 0) + 0.38 * (L.rango(Z) - 0.5)
    b = np.where(ID < 0, b - 0.15, b)
    im = np.stack([(nx * w) - (nx * w).mean(), (ny * w) - (ny * w).mean(), b - b.mean()], -1) * 0.5 + 0.5
    escribe('detail/mp_caucho.jpg', jpg(Image.fromarray((np.clip(im, 0, 1) * 255 + 0.5).astype(np.uint8)), 82))


# ------------------------------------------------------------------------------------------------ hormigón blanco
def hormigon_blanco(k):
    """Hormigón de cemento blanco encofrado con tablero fenólico de 1,50 × 1,00: cada paño salió de un tono, rebaba en las juntas, conos de los
    separadores, coqueras por corros, lechada, fisuras finas, verdín gris y regueros que bajan por V."""
    L = Lienzo(3.0, 1536 * k, 8202)
    az = L.az
    onda, med = L.ruido(0.3, 1.5, 2.2), L.ruido(0.014, 0.12, 1.7)
    fina, micro = L.ruido(0.0030, 0.012, 0.6), L.ruido(0.0022, 0.005, 0.2)
    q, U, V, B = L.trama(2, 3)
    B = B + 0.0010 * L.ruido(0.05, 0.6, 1.8) + 0.00035 * fina
    rebaba = np.exp(-np.square(B / 0.0016)) * paso(0.15, 0.6, L.rango(L.ruido(0.03, 0.4, 1.5)))
    junta = np.exp(-np.square(B / 0.0042))
    nivel = (az.normal(0, 0.00055, 6) + 0)[q].astype(F) + (U * az.normal(0, 0.0006, 6)[q] + V * az.normal(0, 0.0008, 6)[q]).astype(F)
    # coqueras: burbujas de 1 a 12 mm, a corros y más en lo alto de cada paño
    x, y = L.reparto(0.026, 0.5)
    i, j = (x / L.px).astype(int) % L.n, (y / L.px).astype(int) % L.n
    corro = L.rango(L.ruido(0.12, 0.8, 1.9))
    ok = az.random(len(x)) < 0.10 + 0.75 * corro[j, i] ** 2.2
    x, y = x[ok], y[ok]
    a = np.clip(az.lognormal(np.log(0.0021), 0.60, len(x)), 0.0010, 0.0125)
    Z, ID, _ = L.granos(x, y, a, a * az.uniform(0.55, 1, len(x)), az.uniform(0, TAU, len(x)), np.minimum(a * 1.15, 0.0055), 0.0, 0, 2.3)
    coq = np.where(ID >= 0, Z, 0).astype(F)
    # conos de los separadores: cuatro por paño, rehundidos, alguno con óxido
    cono, oxido = L.cero(), L.cero()
    for px in range(2):
        for py in range(3):
            for sx in (-0.45, 0.45):
                for sy in (-0.27, 0.27):
                    cx, cy = (px + 0.5) * 1.5 + sx + az.normal(0, 0.006), (py + 0.5) * 1.0 + sy + az.normal(0, 0.006)
                    ix, X, Y = L.ventana(cx, cy, 0.05)
                    d = np.hypot(X, Y) + 0.0006 * fina[ix]
                    cono[ix] = np.maximum(cono[ix], paso(0.0135, 0.0105, d) * (0.55 + 0.45 * paso(0.011, 0.0, d)))
                    if az.random() < 0.30:
                        l = az.uniform(0.10, 0.34)
                        ix, X, Y = L.ventana(cx, cy + l / 2, 0.03, l / 2 + 0.02)
                        t = np.clip(Y / l + 0.5, 0, 1)
                        oxido[ix] = np.maximum(oxido[ix], np.exp(-np.square((X + 0.002 * med[ix]) / (0.005 + 0.004 * t))) * (1 - t) ** 1.3 * paso(0, 0.04, t) * az.uniform(0.4, 1))
    cam = L.camino(0.4, 0.5, 0.4, 1.4, 0.34, 0.005, 0.5) + L.camino(2.1, 1.9, 1.9, 1.2, 0.30, 0.005, 0.4) + L.camino(1.2, 2.6, -0.3, 0.8, 0.35, 0.005, 0.3)
    raja = paso(0.0007, -0.0003, L.distancia(cam, 0.00055, 0.02) + 0.0003 * fina)
    gasta = L.rango(L.ruido(0.05, 0.8, 1.9) + 0.35 * med)                  # lavado por la lluvia: pierde la piel y asoma la arena
    lavado = paso(0.70, 0.98, gasta)
    arido = paso(1.0, 1.8, L.ruido(0.0042, 0.011, 0.4)) * lavado
    h = (nivel + 0.0009 * onda + 0.00032 * med + 0.00012 * fina - coq - 0.0005 * lavado + 0.00055 * arido + 0.0011 * rebaba - 0.0006 * junta * (1 - rebaba) - 0.0075 * cono - 0.0018 * raja).astype(F)
    # color
    pano = np.exp(az.normal(0, 0.045, 6)).astype(F)[q]
    nube = 0.5 + 0.15 * L.ruido(0.14, 1.2, 2.0, np.pi / 2, 1.7) + 0.06 * med + 0.05 * L.ruido(0.004, 0.06, 1.2, np.pi / 2, 9.0)
    col = mezcla(C(0.455, 0.440, 0.402), C(0.590, 0.572, 0.530), np.clip(nube, 0, 1)) * (pano * (1 + 0.025 * med + 0.032 * fina + 0.022 * micro))[..., None]
    lech = paso(0.82, 0.98, L.rango(L.ruido(0.02, 0.5, 1.6, np.pi / 2, 2.6)))
    col = mezcla(col, C(0.66, 0.645, 0.605), lech * 0.35)
    ca = L.rango(L.ruido(0.008, 0.020, 0.5))[..., None]
    col = mezcla(col, np.where(ca < 0.6, C(0.34, 0.33, 0.305), np.where(ca < 0.85, C(0.42, 0.35, 0.265), C(0.60, 0.585, 0.55))), arido * 0.60)
    verdin = paso(0.60, 0.99, L.rango(L.ruido(0.03, 0.9, 1.7, np.pi / 2, 1.8) + 0.2 * fina))      # piel gris de algas secas
    col = mezcla(col, C(0.245, 0.245, 0.222), verdin * 0.27)
    ch = chorretones(L, 74, (0.25, 1.9), (0.004, 0.045), [0.0, 1.0, 2.0, 0.45, 1.6])
    col = mezcla(col, col * C(0.50, 0.49, 0.465), ch * 0.50)
    col = mezcla(col, C(0.30, 0.160, 0.072), oxido * 0.50)
    col = mezcla(col, col * 0.72, junta * 0.55)
    col = mezcla(col, C(0.175, 0.165, 0.150), np.clip(coq / 0.0020, 0, 1) * 0.55 + raja * 0.42 + cono * 0.42)
    rug = 0.80 + 0.02 * fina + 0.08 * lavado + 0.05 * verdin - 0.07 * paso(0.6, 1, nube)
    orden = L.rango(L.difumina(h - 0.0009 * onda - nivel, 0.0010) / 0.0004 + 0.9 * gasta + 0.35 * med)       # lo que se pule primero: lo que sobresale
    orden = orden * (1 - np.clip(coq / 0.0010, 0, 1)) * (1 - raja) * (1 - cono)
    guarda('mp_hormigon_blanco', L, 1536, h, col, np.clip(rug, 0.4, 1), tercero=orden, suave=0.5, cielo=0.02)


# ------------------------------------------------------------------------------------------------ polietileno
def polietileno(k):
    """Tablero de polietileno de los juegos: piel de naranja muy fina, arañazos en todos los rumbos y blanqueado del sol."""
    L = Lienzo(1.0, 512 * k, 8203)
    az = L.az
    piel, med = L.ruido(0.0045, 0.012, 0.8), L.ruido(0.02, 0.2, 1.7)
    raya = L.cero()
    for _ in range(420):
        x, y, g, l = az.uniform(0, 1), az.uniform(0, 1), az.uniform(0, TAU), az.uniform(0.02, 0.22)
        ix, X, Y = L.ventana(x, y, l / 2 + 0.004)
        u, v = X * np.cos(g) + Y * np.sin(g), -X * np.sin(g) + Y * np.cos(g)
        v = v - az.normal(0, 0.6) * (u * u - l * l / 4)
        raya[ix] = np.maximum(raya[ix], paso(0.0016, 0.0004, np.abs(v)) * paso(l / 2, l / 2 * 0.6, np.abs(u)) * az.uniform(0.15, 1.0))
    sol = L.rango(L.ruido(0.10, 0.7, 1.9) + 0.2 * med)
    h = (0.00006 * piel + 0.00005 * med - 0.00012 * raya).astype(F)
    col = C(0.815, 0.815, 0.81) * (1 + 0.012 * med + 0.05 * (sol - 0.5))[..., None]
    col = mezcla(col, C(0.95, 0.95, 0.94), raya * 0.45)
    mugre = paso(0.72, 1.0, L.rango(L.ruido(0.02, 0.5, 1.5)))
    col = mezcla(col, C(0.52, 0.50, 0.46), mugre * 0.16)
    rug = 0.40 + 0.11 * sol + 0.17 * raya + 0.15 * mugre
    guarda('mp_polietileno', L, 512, h, col, np.clip(rug, 0.3, 0.9), suave=0.4, cielo=0.02)


# ------------------------------------------------------------------------------------------------ salida
def jpg(im, q):
    s = io.BytesIO()
    im.save(s, 'JPEG', quality=q, **RGB)
    return s.getvalue()


def escribe(ruta, datos):
    p = os.path.join(SAL, ruta)
    os.makedirs(os.path.dirname(p), exist_ok=True)
    with open(p + '.tmp~', 'wb') as f:
        f.write(datos)
    os.replace(p + '.tmp~', p)
    return len(datos)


def comprime(mat):
    _, qa, qn, qo, ro = CALIDAD[mat]
    f = lambda k: os.path.join(lienzo.FUENTE, f'{mat}_{k}.png')  # noqa: E731
    n = np.asarray(Image.open(f('nor')).convert('RGB')).copy()
    n[..., 2] = 255                                                       # la Z la rehace el motor
    s = io.BytesIO()
    Image.open(f('diff')).save(s, 'WEBP', quality=qa, method=6)
    t = [escribe(f'{mat}/albedo.webp', s.getvalue()), escribe(f'{mat}/normal.jpg', jpg(Image.fromarray(n), qn)),
         escribe(f'{mat}/orm.jpg', jpg(Image.open(f('orm')).resize((ro, ro), Image.BOX), qo))]
    print(f'  {mat}: {sum(t) / 1e6:.2f} MB (color {t[0] / 1e6:.2f}, normal {t[1] / 1e6:.2f}, ORM {t[2] / 1e6:.2f})', flush=True)


def _media(f):
    a = np.asarray(Image.open(f).convert('RGB').resize((256, 256), Image.BOX), np.float64) / 255
    a = np.where(a <= 0.04045, a / 12.92, ((a + 0.055) / 1.055) ** 2.4)
    return [round(float(x), 4) for x in a.mean((0, 1))]


def fichas():
    f = os.path.join(SAL, 'materials.mas.2.json')
    out = json.load(open(f)) if os.path.exists(f) else {}                  # mp_pinaza la escribe pinaza.py
    for m, v in FICHAS.items():
        r = lambda k: os.path.join(SAL, m, k)  # noqa: B023,E731
        if not os.path.exists(r('orm.jpg')):
            continue
        o = np.asarray(Image.open(r('orm.jpg')).convert('RGB'), F) / 255
        out[m] = dict(v, fase2=True, avg=_media(r('albedo.webp')), avgRough=round(float(o[..., 1].mean()), 3), avgMetal=0, ormB='height',
                      maps=['albedo', 'normal', 'orm'], files=dict(albedo='albedo.webp', normal='normal.jpg', orm='orm.jpg'), src='propio', res=CALIDAD[m][0])
    # losetas rotas junto al pino caído: la misma goma, pero ni se pisa ni colisiona; y el canto y el revés, de la misma textura
    out['mp_caucho_roto'] = {k: v for k, v in out['mp_caucho'].items() if k not in ('ground', 'charco')} | dict(
        like='concrete', wear=dict(dirt=0.35, wet=0, gum=0), files={k: '../mp_caucho/' + v for k, v in out['mp_caucho']['files'].items()})
    if os.path.exists(os.path.join(SAL, 'mp_tierra_removida', 'orm.webp')):  # la hace tools/blender/env/costa_temporal.py
        out['mp_tierra_removida'] = dict(tile=2.0, surface='dirt', ground=True, tint=True, rough=1, normal=1, like='dirt', detail='mp_stone', detailTile=0.38, detailStrength=0.4, avg=_media(os.path.join(SAL, 'mp_tierra_removida', 'albedo.webp')),
                                         avgRough=0.93, avgMetal=0, maps=['albedo', 'normal', 'orm'], files=dict(albedo='albedo.webp', normal='normal.webp', orm='orm.webp'), src='propio', res=1024, wear=dict(dirt=0.1, wet=1, gum=0), fase2=True)
    escribe('materials.mas.2.json', json.dumps(out, indent=1, ensure_ascii=False).encode())
    print('materials.mas.2.json:', {k: v['avg'] for k, v in out.items()})


TODO = {'mp_caucho': caucho, 'mp_hormigon_blanco': hormigon_blanco, 'mp_polietileno': polietileno}

if __name__ == '__main__':
    a = [v for v in sys.argv[1:] if not v.startswith('--')]
    malos = [v for v in a if v not in TODO and v != 'detalle']
    if malos:
        sys.exit(f'{__doc__}\nno conozco: {malos}; hay: {" ".join(TODO)} detalle')
    if '--ficha' not in sys.argv:
        for v in a or [*TODO, 'detalle']:
            if v == 'detalle':
                detalle_caucho()
                continue
            TODO[v](1 if '--rapido' in sys.argv else 2)
            comprime(v)
    fichas()
