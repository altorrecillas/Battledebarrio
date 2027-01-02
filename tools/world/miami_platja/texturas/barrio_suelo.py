#!/usr/bin/env python3
"""Suelos propios del Barri de Jaén: asfalto granate, losa grande a junta trabada, grava volcánica y pintura de urbanismo táctico.

    OMP_NUM_THREADS=3 python3 -P tools/world/miami_platja/texturas/barrio_suelo.py [mp_granate mp_losa_trabada …] [--rapido] [--ficha]

Originales, hechos por cálculo (numpy + Pillow), sin descargas ni fotos dentro. Los PNG sin pérdidas quedan en MP_TEX_FUENTE y lo comprimido,
con su ficha materials.mas.6.json, en MP_TEX_SALIDA (por defecto, el borrador del barrio). Colores de partida: docs/maps/miami_platja/
ZONA_3_BARRIO.md, bajados a albedos creíbles.

mp_granate           3 m. Aglomerado cerrado con pigmento granate: el árido de la cresta, pelado y gris; el fondo, con color
mp_losa_trabada      2,4 m. Losas de 80 × 40 cm a rompejuntas, hormigón granallado gris claro. `celdas` [3, 6] con aparejo .5: el motor las baraja
mp_grava_volcanica   2 m. Picón rojizo de 8 a 22 mm, anguloso y con poros
mp_podotactil        0,8 m. Baldosa roja de 40 cm con botones, la de los vados (ocho por ocho en cada pieza)
mp_pintura_tactica   2 m. CALCA con umbral (como mp_pintura): blanca, el color lo pone COLOR_0.rgb y COLOR_0.a dice qué fracción queda. Pintura a rodillo
                     sobre asfalto viejo: no llega al fondo de los huecos, salta a escamas y se va antes por las crestas
"""
import io
import json
import os
import sys

import numpy as np
from PIL import Image, ImageFile

AQUI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, AQUI)
TRABAJO = os.path.join(AQUI, '..', '..', '..', '_work', 'miami', 'barrio')                   # tools/_work: fuera del repositorio
SAL = os.environ.get('MP_TEX_SALIDA') or os.path.join(TRABAJO, 'texturas')
os.environ.setdefault('MP_TEX_FUENTE', os.path.join(TRABAJO, 'fuente'))
import lienzo  # noqa: E402
from lienzo import F, TAU, TONOS, Lienzo, guarda, lin, mezcla, paso  # noqa: E402
from suelos import junta_arena, paleta  # noqa: E402

ImageFile.MAXBLOCK = 1 << 26
C = lambda *v: np.array(v, F)  # noqa: E731
RGB = dict(subsampling=0, optimize=True, progressive=True, keep_rgb=True)
TONOS.update(mp_granate=(.118, 1.0, (.985, 1.0, 1.0)), mp_podotactil=(.215, 1.04, (1.0, 1.0, 1.0)), mp_losa_trabada=(.345, 1.10, (.99, 1.0, 1.0)), mp_grava_volcanica=(.098, .96, (1.0, 1.0, 1.0)))

# material: (resolución, calidad del color, de la normal, del ORM, lado del ORM)
CALIDAD = {'mp_granate': (1536, 82, 72, 74, 768), 'mp_losa_trabada': (1536, 82, 74, 74, 768), 'mp_grava_volcanica': (1024, 78, 70, 70, 512), 'mp_pintura_tactica': (1024, 84, 74, 74, 512), 'mp_podotactil': (1024, 80, 76, 74, 512)}
COMUN = dict(ground=True, tint=True, rough=1, normal=1)
FICHAS = {
    'mp_granate': dict(COMUN, normal=.62, antitile=True, tile=3, surface='asphalt', like='asphalt', wear=dict(dirt=.62, wet=1, gum=.06), detail='mp_asphalt', detailTile=.45, detailStrength=.5, pom=.005),
    'mp_losa_trabada': dict(COMUN, celdas=[3, 6], aparejo=.5, tile=2.4, surface='tile', like='paving', wear=dict(dirt=.66, wet=1, gum=.14), detail='mp_concrete', detailTile=.45, detailStrength=.6, pom=.005),
    'mp_grava_volcanica': dict(COMUN, antitile=True, tile=2, surface='picon', like='gravel', wear=dict(dirt=.3, wet=.5, gum=0), pom=.014),
    'mp_podotactil': dict(COMUN, celdas=[2, 2], tile=.8, surface='tile', like='paving', wear=dict(dirt=.66, wet=1, gum=.10), detail='mp_concrete', detailTile=.45, detailStrength=.5, pom=.005),
    'mp_pintura_tactica': dict(tile=2, surface='asphalt', tint=True, rough=1, normal=1, like='decals', umbral=True, alpha=True, wear=dict(dirt=.55, wet=1, gum=.03), detail='mp_asphalt', detailTile=.45, detailStrength=.4),
}


def granate(k):
    L = Lienzo(3.0, 1536 * k, 6601)
    az = L.az
    med, fina = L.ruido(.02, .15, 1.7), L.ruido(.0022, .010, .5)
    cierre = L.rango(L.ruido(.06, .8, 1.9) + .35 * med)                    # 1 = superficie cerrada
    gasta = L.rango(L.ruido(.08, 1.1, 2.0) + .30 * med)                     # por dónde se ha ido el color
    x, y = L.reparto(.0070, .46)
    a = np.clip(az.lognormal(np.log(.0039), .30, len(x)), .0019, .0078)
    i, j = (x / L.px).astype(int) % L.n, (y / L.px).astype(int) % L.n
    falta = az.random(len(x)) < .035 + .10 * (1 - cierre[j, i]) ** 2
    Z, ID, Q = L.granos(x, y, a, a * az.uniform(.62, .95, len(x)), az.uniform(0, TAU, len(x)), .0028, az.normal(-.0027, .00032, len(x)) - .0024 * falta, 6, 4.0, .28)
    pasta = -.0019 + .0010 * cierre + .00016 * fina
    es_p = Z > pasta
    h0 = np.maximum(Z, pasta)
    cam = L.camino(.5, 2.2, .25, 1.5, .42, .005, .5) + L.camino(2.3, .1, 1.45, .75, .4, .005, .3)
    D = L.distancia(cam, .0010, .04) + .0003 * fina
    raja = paso(.0006, -.0004, D)
    h = (h0 + .00035 * med + .0010 * L.ruido(.3, 1.3, 2.0) - .0036 * raja).astype(F)
    alto = L.rango(L.difumina(h0, .0008))
    vivo, seco = C(.262, .096, .077), C(.292, .124, .101)
    col = mezcla(vivo, seco, paso(.0, 1.0, gasta)) * (1 + .018 * med + .045 * fina)[..., None]
    col = col * np.exp(az.normal(0, .10, len(x)))[np.maximum(ID, 0)][..., None]
    arido = paleta(az, len(x), [(.300, .270, .240), (.215, .190, .172), (.400, .370, .330), (.150, .120, .110), (.330, .235, .190)], [5, 5, 2, 3, 3], .12)
    pelado = es_p * paso(.50, .90, alto) * (.42 + .40 * paso(.1, 1.0, gasta)) * (az.random(len(x)) < .62)[np.maximum(ID, 0)]
    col = mezcla(col, arido[np.maximum(ID, 0)], pelado * .85)
    bajo = paso(.0003, -.0022, h0 - .0004)
    col = mezcla(col, C(.120, .052, .046), bajo * .42)                      # al fondo el pigmento se ve casi negro
    sucio = L.rango(L.ruido(.04, .9, 1.8) + .3 * med)
    col = mezcla(col, C(.250, .196, .160), .04 + .12 * paso(.50, 1, sucio) * (.35 + .65 * bajo))
    col = col * (1 + .030 * L.ruido(.10, .6, 1.6))[..., None]
    col = mezcla(col, C(.085, .050, .044), raja * .85 + .15 * paso(.012, 0, D) * (1 - raja))
    aceite = paso(2.35, 2.9, L.ruido(.04, .2, 2.2) + .12 * fina)
    col = mezcla(col, C(.070, .046, .042), aceite * .42)
    rug = np.where(es_p, .78, .87) - .07 * paso(.6, 1, cierre) + .02 * fina + .05 * paso(.5, 1, sucio) - .12 * aceite
    guarda('mp_granate', L, 1536, h, col, rug, suave=.55, liso=.0010, cielo=.02)


def losa_trabada(k):
    L = Lienzo(2.4, 1536 * k, 6602)
    az, nu, nv = L.az, 3, 6
    K = nu * nv
    med, fina, micro = L.ruido(.012, .09, 1.6), L.ruido(.0022, .010, .5), L.ruido(.0016, .004, .2)
    q, U, V, B = L.trama(nu, nv, .5, .0012, .0004)
    esq = np.hypot(np.maximum(np.abs(U) - .362, 0), np.maximum(np.abs(V) - .162, 0))
    salta = paso(.030, .050, esq + .010 * L.ruido(.01, .05, 1.4)) * (az.random((K, 4)) < .07)[q, (U > 0) * 1 + (V > 0) * 2]
    mella = paso(2.1, 3.0, L.ruido(.008, .035, 1.1)) * .0040
    e = B - .0024 + .00025 * fina - mella - salta * .030
    top = (az.normal(0, .00042, K) - .0014 * (az.random(K) < .08))[q] + U * az.normal(0, .0010, K)[q] + V * az.normal(0, .0016, K)[q]
    bisel = .0026 * np.clip(1 - e / .0065, 0, 1) ** 1.5
    # granallado: la pasta se ha ido y asoma la arena de machaqueo
    gx, gy = L.reparto(.0046, .46)
    ga = np.clip(az.lognormal(np.log(.0017), .30, len(gx)), .0009, .0036)
    Z, ID, _ = L.granos(gx, gy, ga, ga * az.uniform(.6, 1, len(gx)), az.uniform(0, TAU, len(gx)), .0010, az.normal(-.00072, .00016, len(gx)), 5, 3.0, .3)
    grano = np.maximum(Z, 0) * 1.0
    es_g = Z > .00004
    poro = paso(2.1, 2.8, L.ruido(.0024, .0075, .4))
    cara = top - bisel + .55 * grano + .00014 * fina + .00014 * med - poro * .0007
    llena, cj = junta_arena(L, az, med, fina)
    arena = top - .0020 - .0036 * (1 - llena) ** 1.5 + .0002 * fina
    es_j = (e < 0) | (arena > cara)
    h = np.where(es_j, np.minimum(arena, np.where(e < 0, 9, arena)), cara).astype(F)
    tono = np.clip(az.normal(0, 1, K), -1.7, 1.5)
    base = mezcla(C(.442, .425, .388), C(.505, .490, .452), paso(-1.3, 1.3, tono[q])) * (1 + az.normal(0, .010, (K, 3)))[q]
    nube = L.por_pieza(q, L.ruido(.02, .40, 1.9), K)
    col = base * (1 + .040 * nube + .026 * med + .040 * fina + .030 * micro)[..., None]
    cg = paleta(az, len(gx), [(.50, .48, .44), (.30, .285, .262), (.64, .62, .58), (.19, .185, .178), (.46, .38, .29)], [8, 5, 4, 2.4, 1.6], .10)
    col = mezcla(col, cg[np.maximum(ID, 0)], es_g * .62)
    pisa = L.rango(L.ruido(.05, 1.0, 1.9) + .35 * med)
    col = mezcla(col, C(.262, .243, .212), .06 + .30 * paso(.42, 1.0, pisa))
    m = L.ruido(.05, .40, 2.1) + .06 * fina                                # cercos de agua seca
    col = col * (1 - .10 * np.exp(-((m - 1.55) / .055) ** 2) - .045 * paso(1.5, 1.7, m))[..., None]
    gota = paso(2.5, 2.95, L.ruido(.010, .060, 1.8))
    col = mezcla(col, C(.130, .106, .084), gota * .5)
    col = mezcla(col, C(.205, .184, .154), np.clip(1 - e / .0075, 0, 1) * .46 + poro * .5)
    col = mezcla(col, C(.53, .51, .47) * (1 + .12 * fina)[..., None], salta * .3)
    col = np.where(es_j[..., None], cj, col)
    rug = np.where(es_j, .95, .82 + .03 * fina - .11 * paso(.6, 1, pisa) - .10 * gota)
    guarda('mp_losa_trabada', L, 1536, h, col, rug, disp=h, suave=.45, liso=.0009, cielo=.018)


def grava_volcanica(k):
    L = Lienzo(2.0, 1024 * k, 6603)
    az = L.az
    med, fina = L.ruido(.02, .16, 1.7), L.ruido(.0022, .009, .5)
    capas = []
    n0 = 0
    for sep, tam, lo, hi, nivel in ((.0125, .0052, .0026, .0095, -.0070), (.0165, .0078, .0040, .0135, -.0032), (.0260, .0100, .0060, .0160, .0)):
        x, y = L.reparto(sep, .48)
        if nivel == 0:
            q = az.random(len(x)) < .62
            x, y = x[q], y[q]
        a = np.clip(az.lognormal(np.log(tam), .30, len(x)), lo, hi)
        Z, ID, Q = L.granos(x, y, a, a * az.uniform(.58, .95, len(x)), az.uniform(0, TAU, len(x)), a * az.uniform(.42, .70, len(x)), nivel + az.normal(0, .0010, len(x)), 7, 2.6, .34)
        capas.append((Z, np.where(ID >= 0, ID + n0, -1), Q))
        n0 += len(x)
    Z, ID, Q = capas[0]
    for Z2, I2, Q2 in capas[1:]:
        m = (I2 >= 0) & ((Z2 > Z) | (ID < 0))
        Z, ID, Q = np.where(m, Z2, Z), np.where(m, I2, ID), np.where(m, Q2, Q)
    fondo = -.0085 + .0008 * med + .0004 * fina
    es = (ID >= 0) & (Z > fondo)
    poro = paso(.95, 1.7, L.ruido(.0022, .0058, .4)) * es                    # burbujas de la escoria
    h = (np.where(es, Z, fondo) + .0012 * med - .0008 * poro + .0002 * fina).astype(F)
    gama = [(.165, .070, .055), (.125, .058, .050), (.205, .092, .068), (.088, .050, .046), (.060, .046, .044), (.235, .130, .098)]
    cp = paleta(az, n0, gama, [30, 26, 18, 14, 8, 5], .15, .03)
    col = cp[np.maximum(ID, 0)] * (1 + .07 * fina + .05 * med)[..., None]
    col = col * (1 - .42 * poro)[..., None]
    col = np.where(es[..., None], col, C(.072, .050, .040))
    hondo = paso(-.002, -.008, h)
    col = mezcla(col, C(.085, .054, .042), hondo * .55)
    polvo = L.rango(L.ruido(.05, .7, 1.8) + .3 * med)
    col = mezcla(col, C(.250, .190, .145), .05 + .16 * paso(.55, 1, polvo) * paso(-.006, .003, h))
    hoja = paso(2.6, 3.0, L.ruido(.006, .028, 1.3, .5, 2.2)) * es            # brizna seca entre las piedras
    col = mezcla(col, C(.245, .180, .090), hoja * .6)
    guarda('mp_grava_volcanica', L, 1024, h, col, np.where(es, .90, .96) + .02 * fina, suave=.5, liso=.0014, cielo=.05)


def podotactil(k):
    L = Lienzo(.8, 1024 * k, 6605)
    az, K = L.az, 4
    med, fina, micro = L.ruido(.010, .08, 1.5), L.ruido(.0016, .007, .4), L.ruido(.0010, .003, .2)
    q, U, V, B = L.trama(2, 2, 0, .0014, .0004)
    e = B - .0018 + .0002 * fina - paso(2.2, 3.0, L.ruido(.006, .025, 1.1)) * .0030
    du, dv = (U + .2) % .05 - .025, (V + .2) % .05 - .025
    i, j = np.clip(((U + .2) / .05).astype(int), 0, 7), np.clip(((V + .2) / .05).astype(int), 0, 7)
    num = q * 64 + j * 8 + i
    gasto = az.random(K * 64)[num]
    r = np.hypot(du, dv) + .0003 * med
    boton = paso(.0132, .0088, r)
    roto = paso(.0, .004, du * np.cos(gasto * 40) + dv * np.sin(gasto * 40) - .002) * (gasto > .955)
    alto = (.0044 + .0008 * (gasto - .5)) * boton * (1 - .8 * roto)
    top = (az.normal(0, .0004, K))[q] + U * az.normal(0, .0016, K)[q] + V * az.normal(0, .0016, K)[q]
    poro = paso(2.1, 2.8, L.ruido(.0012, .005, .4))
    cara = top + alto - .0016 * np.clip(1 - e / .004, 0, 1) ** 1.5 + .00010 * fina + .00008 * med - .0006 * poro
    llena, cj = junta_arena(L, az, med, fina)
    arena = top - .0016 - .0030 * (1 - llena) ** 1.5 + .00015 * fina
    es_j = (e < 0) | (arena > cara)
    h = np.where(es_j, np.minimum(arena, np.where(e < 0, 9, arena)), cara).astype(F)
    tono = np.clip(az.normal(0, 1, K), -1.5, 1.5)
    col = mezcla(C(.345, .150, .112), C(.400, .190, .145), paso(-1.3, 1.3, tono[q])) * (1 + .05 * med + .05 * fina + .03 * micro)[..., None]
    pulido = boton * paso(.0110, .0060, r)
    col = mezcla(col, C(.46, .30, .245), pulido * (.22 + .45 * gasto))                 # la cresta, comida por las suelas
    pie = paso(.0175, .0128, r) * (1 - boton)
    sucio = L.rango(L.ruido(.02, .5, 1.8) + .3 * med)
    col = mezcla(col, C(.120, .088, .070), .10 + .42 * pie + .22 * paso(.45, 1, sucio) * (1 - pulido))
    col = mezcla(col, C(.205, .170, .135), np.clip(1 - e / .006, 0, 1) * .45 + poro * .4)
    col = mezcla(col, C(.44, .27, .21), roto * boton * .5)
    col = np.where(es_j[..., None], cj, col)
    guarda('mp_podotactil', L, 1024, h, col, np.where(es_j, .95, .80 - .14 * pulido + .03 * fina), disp=h, suave=.55, liso=.0007, cielo=.012)


def pintura_tactica(k):
    L = Lienzo(2.0, 1024 * k, 6604)
    az = L.az
    med, fina = L.ruido(.012, .10, 1.6), L.ruido(.0022, .010, .5)
    x, y = L.reparto(.0100, .45)                                           # el árido de mp_asfalto_viejo, que es lo que hay debajo
    a = np.clip(az.lognormal(np.log(.0058), .30, len(x)), .0032, .0115)
    Z, ID, Q = L.granos(x, y, a, a * az.uniform(.62, .95, len(x)), az.uniform(0, TAU, len(x)), .0034, az.normal(-.0034, .0004, len(x)) - .0030 * (az.random(len(x)) < .09), 6, 4.0, .30)
    base = np.maximum(Z, -.0028)
    alto = L.rango(L.difumina(base, .0008))
    hueco = paso(-.0012, -.0026, base)                                     # la pintura no llega al fondo
    cx, cy = L.reparto(.055, .46)
    r = L.reparte(np.stack([cx, cy, np.full(len(cx), .028), np.full(len(cx), .028), np.zeros(len(cx))], 1), 2.0, 2.3, .006 * med, .006 * L.ruido(.01, .08, 1.4))
    borde = (r[1] - r[0]) / 2 + .0006 * fina
    escama = az.random(len(cx)).astype(F)[r[2]] if len(r) > 2 else L.rango(L.ruido(.03, .09, 1.2))
    zona = L.rango(L.ruido(.12, 1.3, 2.0) + .30 * med)
    gasto = .17 * zona + .26 * alto + .26 * hueco + .20 * escama + .24 * paso(.0024, .0002, borde) + .16 * L.rango(L.ruido(.02, .16, 1.5)) + .12 * L.rango(L.ruido(.004, .03, 1.0))
    alfa = L.rango(L.difumina(1 - L.rango(gasto), .0022))                   # repartido por igual: COLOR_0.a es la fracción que queda
    rod = L.ruido(.010, .05, 1.0, .35, 14.0)                               # pasadas de rodillo
    sucio = L.rango(L.ruido(.03, .9, 1.8) + .3 * med)
    col = C(.640, .640, .630) * (1 + .020 * med + .025 * fina + .018 * rod)[..., None]
    col = mezcla(col, C(.300, .285, .258), .07 + .15 * paso(.30, 1, sucio) + .25 * hueco)
    goma = paso(.78, .98, L.rango(L.ruido(.03, .7, 1.6, 1.2, 7.0)))
    col = mezcla(col, C(.120, .116, .112), goma * .18)
    col = mezcla(col, C(.270, .258, .238), paso(.28, 0, alfa) * .30)
    h = (.62 * L.difumina(base, .0011) + .0006 * alfa + .0002 * med + .00008 * rod).astype(F)
    guarda('mp_pintura_tactica', L, 1024, h, col, .60 + .14 * paso(.4, 1, sucio) + .03 * fina, alfa=alfa, suave=.55, cielo=.02)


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
    Image.open(f('diff')).save(s, 'WEBP', quality=qa, method=6, exact=True, alpha_quality=70)
    t = [escribe(f'{mat}/albedo.webp', s.getvalue()), escribe(f'{mat}/normal.jpg', jpg(Image.fromarray(n), qn)),
         escribe(f'{mat}/orm.jpg', jpg(Image.open(f('orm')).resize((ro, ro), Image.BOX), qo))]
    print(f'  {mat}: {sum(t) / 1e6:.2f} MB (color {t[0] / 1e6:.2f}, normal {t[1] / 1e6:.2f}, ORM {t[2] / 1e6:.2f})', flush=True)


def fichas():
    out = {}
    for m, v in FICHAS.items():
        r = lambda k: os.path.join(SAL, m, k)  # noqa: B023,E731
        if not os.path.exists(r('orm.jpg')):
            continue
        a = np.asarray(Image.open(r('albedo.webp')).convert('RGB').resize((256, 256), Image.BOX), np.float64) / 255
        a = np.where(a <= .04045, a / 12.92, ((a + .055) / 1.055) ** 2.4)
        o = np.asarray(Image.open(r('orm.jpg')).convert('RGB'), F) / 255
        out[m] = dict(v, fase2=True, avg=[round(float(x), 4) for x in a.mean((0, 1))], avgRough=round(float(o[..., 1].mean()), 3), avgMetal=0, ormB='height',
                      maps=['albedo', 'normal', 'orm'], files=dict(albedo='albedo.webp', normal='normal.jpg', orm='orm.jpg'), src='propio', res=CALIDAD[m][0])
    # y una que no trae imágenes nuevas: la tierra de los solares, que además se moja y encharca
    suyo = json.load(open(os.path.join(AQUI, '..', '..', '..', '..', 'public', 'assets', 'env', 'textures', 'materials.json')))
    v = suyo['mp_tierra']
    out['mp_tierra_mojada'] = dict(v, fase2=True, files={k: f'../mp_tierra/{n}' for k, n in v['files'].items()}, wear=dict(dirt=.25, wet=1, gum=0))
    escribe('materials.mas.6.json', json.dumps(out, indent=1, ensure_ascii=False).encode())
    print('materials.mas.6.json:', {k: v['avg'] for k, v in out.items()})


TODO = {'mp_granate': granate, 'mp_losa_trabada': losa_trabada, 'mp_grava_volcanica': grava_volcanica, 'mp_pintura_tactica': pintura_tactica, 'mp_podotactil': podotactil}

if __name__ == '__main__':
    a = [v for v in sys.argv[1:] if not v.startswith('--')]
    malos = [v for v in a if v not in TODO]
    if malos:
        sys.exit(f'{__doc__}\nno conozco: {malos}; hay: {" ".join(TODO)}')
    if '--ficha' not in sys.argv:
        for v in a or TODO:
            TODO[v](1 if '--rapido' in sys.argv else 2)
            comprime(v)
    fichas()
