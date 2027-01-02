#!/usr/bin/env python3
"""Paredes pintadas del barrio: cal a brocha, mortero raspado, pintura que salta y gotelé. Todo calculado, sin fotos.

    OMP_NUM_THREADS=3 nice -n 10 python3 -P tools/world/miami_platja/texturas/barrio_norte.py [mp_cal …] [--rapido] [--ficha] [--salida carpeta]

Las fuentes quedan en lienzo.FUENTE (MP_TEX_FUENTE); lo comprimido, en $BDB_BORRADOR/assets/env/textures con su materials.mas.N.json.
"""
import json
import os
import sys

import numpy as np

AQUI = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [AQUI, os.path.abspath(os.path.join(AQUI, '..', '..'))]
from lienzo import F, FUENTE, TAU, Lienzo, guarda, mezcla, paso  # noqa: E402
from matlib_mp_barrio_norte import MATERIALS  # noqa: E402

C = lambda *v: np.array(v, F)  # noqa: E731


def brochazos(L, n, ancho, largo, prof, tumbado=.35):
    """Pasadas de brocha: cada una peina su tira con surcos propios y tapa a la anterior. Devuelve (surco, −1…1) y (carga de pintura de la pasada, −1…1)."""
    az, h, t = L.az, L.cero(), L.cero()
    for _ in range(n):
        w, l_ = az.uniform(*ancho) / 2, az.uniform(*largo) / 2
        g = az.normal(0, .22) + (np.pi / 2 if az.random() > tumbado else 0)
        ix, X, Y = L.ventana(*az.uniform(0, L.lado, 2), np.hypot(w, l_) + .01)
        u, v = X * np.cos(g) + Y * np.sin(g), -X * np.sin(g) + Y * np.cos(g)
        v = v + .012 * np.sin(u * az.uniform(4, 9) + az.uniform(0, 6))                # la mano no va recta
        k = max(12, int(2 * w / .0022))
        surco = np.convolve(az.normal(0, 1, k + 4), (.25, .5, .25), 'same')[2:-2]
        flojo = az.uniform(.55, .95)
        m = paso(1.0, .90, np.abs(v) / w) * paso(1.0, flojo, np.abs(u) / l_)
        ray = np.interp(v, np.linspace(-w, w, k), surco).astype(F)
        canto = paso(.80, .97, np.abs(v) / w) * paso(1.0, .97, np.abs(v) / w)          # el reborde que deja la brocha a los lados
        h[ix] = h[ix] * (1 - m) + m * (ray * prof + .9 * canto)
        t[ix] = t[ix] * (1 - m) + m * az.normal(0, .5)
    return h, t


def cal(k):
    L = Lienzo(3.0, 1536 * k, 7301)
    onda, bulto, med = L.ruido(.35, 1.4, 2.2), L.ruido(.05, .30, 2.0), L.ruido(.012, .09, 1.7)
    fina, micro = L.ruido(.0026, .010, .5), L.ruido(.0019, .005, .2)
    sur, carga = brochazos(L, 620, (.08, .15), (.22, .55), .55)
    # cantos de las manos viejas: la pintura nueva los redondea pero siguen ahí
    c0 = L.ruido(.03, .55, 2.1) + .18 * med
    q = np.quantile(c0[::4, ::4], (.18, .47, .80))
    capas = sum(L.corte(c0, float(v), .010) for v in q)
    poro = paso(2.1, 2.9, L.ruido(.0035, .011, .6)) * paso(.2, .9, L.rango(L.ruido(.15, .8, 1.8)))
    h = (.0034 * onda + .00075 * bulto + .00030 * med + .00038 * sur + .00036 * capas + .00012 * fina - .0007 * poro).astype(F)
    col = C(.846, .838, .818) * (1 + .010 * carga + .008 * sur + .010 * med + .010 * fina + .008 * micro)[..., None]
    amar = L.rango(L.ruido(.20, 1.5, 2.0) + .3 * med)                                   # unas manos amarillean y otras no
    col = mezcla(col, C(.820, .782, .706), .26 * paso(.45, 1.0, amar))
    gris_ = L.rango(L.ruido(.06, .8, 1.9) - .5 * bulto)                                  # el polvo se queda en los hoyos del revoco
    col = mezcla(col, C(.660, .645, .610), .20 * paso(.55, 1.0, gris_) + .45 * poro)
    rug = .90 + .02 * fina - .035 * paso(0, 1, carga) + .03 * paso(.5, 1, gris_)
    guarda('mp_cal', L, 1536, h, col, rug, disp=h - .0034 * onda, suave=.5, liso=.0010, cielo=.02)


def raspado(k):
    L = Lienzo(2.4, 1536 * k, 7302)
    az = L.az
    onda, med = L.ruido(.30, 1.1, 2.2), L.ruido(.012, .10, 1.7)
    fina, micro = L.ruido(.0022, .0075, .4), L.ruido(.0017, .004, .2)
    x, y = L.reparto(.0068, .5)
    ok = az.random(len(x)) < .62
    x, y = x[ok], y[ok]
    a = np.clip(az.lognormal(np.log(.0021), .42, len(x)), .0010, .0052)
    Z, ID, Q = L.granos(x, y, a, a * az.uniform(.55, 1, len(x)), az.uniform(0, TAU, len(x)), a * .55, 0.0, 7, 2.6)
    grano = np.where(ID >= 0, Z, 0)
    # el clavo arranca granos y deja el hoyo con un rabo
    x, y = L.reparto(.024, .5)
    ok = az.random(len(x)) < .55
    x, y = x[ok], y[ok]
    a = np.clip(az.lognormal(np.log(.0030), .45, len(x)), .0014, .0085)
    Z2, ID2, _ = L.granos(x, y, a * az.uniform(1.0, 2.3, len(x)), a * .8, az.normal(.9, .6, len(x)), a * .42, 0.0, 0, 2.0)
    hoyo = np.where(ID2 >= 0, Z2, 0)
    h = (.0016 * onda + .00035 * med + .9 * grano + .00016 * fina - 1.1 * hoyo).astype(F)
    tono = np.where(ID >= 0, az.normal(0, .035, len(Q.ravel()) and int(ID.max()) + 1)[np.maximum(ID, 0)], 0).astype(F)
    col = C(.832, .824, .806) * (1 + .014 * med + .016 * fina + .012 * micro + tono)[..., None]
    col = mezcla(col, C(.610, .590, .550), .62 * paso(.0002, .0022, hoyo) + .10 * paso(.5, 1, L.rango(L.ruido(.10, .9, 1.9))))
    vela = L.rango(L.ruido(.03, .5, 1.6, np.pi / 2, 7.0))
    col = mezcla(col, col * C(.86, .85, .83), .30 * paso(.6, 1, vela))
    rug = .93 + .015 * fina - .02 * paso(0, .002, grano)
    guarda('mp_raspado', L, 1536, h, col, rug, disp=h - .0016 * onda, suave=.5, liso=.0008, cielo=.015)


def repinte(k):
    L = Lienzo(3.0, 1536 * k, 7303)
    onda, bulto, med = L.ruido(.35, 1.4, 2.2), L.ruido(.05, .30, 2.0), L.ruido(.012, .09, 1.7)
    fina, micro = L.ruido(.0026, .010, .5), L.ruido(.0019, .005, .2)
    sur, carga = brochazos(L, 420, (.10, .20), (.25, .60), .5, .2)
    # la lasca salta por las fisuras: rumbos mezclados y borde anguloso, nunca un óvalo
    x, y = L.reparto(.052, .48)
    az = L.az
    r = L.reparte(np.stack([x, y, az.uniform(.022, .034, len(x)), az.uniform(.014, .022, len(x)), az.uniform(0, TAU, len(x))], 1), 2.4, 2.6, .010 * med, .010 * L.ruido(.02, .12, 1.6))
    f = L.ruido(.05, .75, 1.7) + 1.15 * L.ruido(.60, 1.6, 2.0) + .30 * L.ruido(.015, .09, 1.4) + .07 * fina     # a corros: donde ha entrado el agua salta mucho, y al lado nada
    celda = np.zeros(len(x), F)
    np.add.at(celda, r[2][::3, ::3].ravel(), f[::3, ::3].ravel())
    n = np.bincount(r[2][::3, ::3].ravel(), minlength=len(x)).astype(F)
    celda = celda / np.maximum(n, 1)
    campo = .55 * celda[r[2]] + .45 * f                                                # a medias entre la mancha y la escama entera
    u1, u2 = (float(np.quantile(campo[::4, ::4], v)) for v in (.945, .990))
    salta = L.corte(campo, u1, .0010)
    cebo = L.ruido(.03, .30, 1.8) + .15 * fina + .5 * paso(u1, u2, campo)
    hondo = L.corte(cebo, float(np.quantile(cebo[::4, ::4], .955)), .0014) * paso(u1 + .10, u1 + .16, campo)       # el mortero asoma suelto dentro de la lasca, no siempre en su centro
    cerca = paso(u1 - .75, u1, campo) * (1 - salta)
    grieta = paso(.0009, .0001, (r[1] - r[0]) / 2 + .0002 * fina) * paso(.15, .8, cerca)
    labio = paso(u1 - .11, u1 - .01, campo) * (1 - salta)
    h = (.0030 * onda + .0009 * bulto + .00036 * med + .00014 * sur + .00012 * fina + .00045 * labio - .00050 * grieta - salta * (.00062 + .00010 * fina) - hondo * (.0021 + .0004 * fina)).astype(F)
    col = C(.745, .739, .723) * (1 + .010 * carga + .008 * sur + .010 * med + .010 * fina + .008 * micro)[..., None]     # más baja que la cal de debajo: la lasca sale clara
    col = mezcla(col, C(.620, .604, .567), .22 * paso(.5, 1.0, L.rango(L.ruido(.08, .9, 1.9))))
    vieja = C(.765, .800, .795) * (1 + .030 * med + .030 * fina + .02 * micro)[..., None]  # la mano anterior, de otro color
    vieja = mezcla(vieja, C(.880, .868, .835), paso(.35, .6, L.rango(L.ruido(.02, .22, 1.5))) * .65)
    col = mezcla(col, vieja, salta)
    col = mezcla(col, C(.520, .490, .436) * (1 + .09 * fina + .07 * med)[..., None], hondo)
    col = mezcla(col, col * .70, .55 * grieta + .18 * labio)
    rug = .86 + .02 * fina - .03 * paso(0, 1, carga) + .05 * salta + .04 * hondo
    guarda('mp_repinte', L, 1536, h, col, rug, disp=h - .0030 * onda, suave=.5, liso=.0010, cielo=.02)


def gotele(k):
    L = Lienzo(1.5, 1024 * k, 7304)
    az = L.az
    onda, med = L.ruido(.20, .70, 2.0), L.ruido(.010, .06, 1.6)
    piel = L.ruido(.0045, .010, .2)
    x, y = L.reparto(.0112, .5)
    ok = az.random(len(x)) < .74
    x, y = x[ok], y[ok]
    a = np.clip(az.lognormal(np.log(.0036), .40, len(x)), .0014, .0092)
    Z, ID, Q = L.granos(x, y, a * az.uniform(1.0, 1.45, len(x)), a, az.normal(np.pi / 2, .35, len(x)), np.minimum(a * .36, .0024), 0.0, 0, 2.2)
    gota = L.difumina(np.where(ID >= 0, Z, 0), .0011)                                  # dos manos de pintura encima lo redondean
    h = (.0009 * onda + .00018 * med + gota + .00007 * piel).astype(F)
    col = C(.842, .834, .812) * (1 + .006 * med + .006 * piel)[..., None]
    col = mezcla(col, C(.72, .70, .655), .30 * paso(.0006, 0, gota) * paso(.35, 1, L.rango(L.ruido(.05, .5, 1.8))))
    rug = .80 + .02 * piel + .05 * paso(.0006, 0, gota)
    guarda('mp_gotele', L, 1024, h, col, rug, disp=h - .0009 * onda, suave=.5, liso=.0008, cielo=.012)


TODO = {'mp_cal': cal, 'mp_raspado': raspado, 'mp_repinte': repinte, 'mp_gotele': gotele}


def empaqueta(salida, solo_ficha=False, solo=()):
    from PIL import Image
    import procesa as P
    fichas = {}
    for mat, m in MATERIALS.items():
        de = m.get('de', mat)
        ruta = lambda q: os.path.join(FUENTE, f'{de}_{q}')  # noqa: E731,B023
        if not os.path.exists(ruta('info.json')):
            print(f'{mat}: sin fuente')
            continue
        with open(ruta('info.json')) as f:
            info = json.load(f)
        diff, nor, orm = (Image.open(ruta(f'{q}.png')) for q in ('diff', 'nor', 'orm'))
        fi = fichas[mat] = P.ficha(mat, m, info, diff, orm)
        if de != mat:
            fi.pop('de')
            fi['files'] = {q: f'../{de}/{v}' for q, v in fi['files'].items()}
            continue
        if solo_ficha or (solo and mat not in solo):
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
    P.escribe(os.path.join(salida, 'materials.mas.N.json'), json.dumps(fichas, indent=1, ensure_ascii=False).encode())


if __name__ == '__main__':
    a = sys.argv[1:]
    destino = a[a.index('--salida') + 1] if '--salida' in a else os.path.join(os.environ.get('BDB_BORRADOR', ''), 'assets', 'env', 'textures')
    quiero = [v for v in a if v in TODO]
    if '--ficha' not in a:
        for v in quiero or TODO:
            TODO[v](1 if '--rapido' in a else 2)
    empaqueta(destino, '--ficha' in a, quiero)
