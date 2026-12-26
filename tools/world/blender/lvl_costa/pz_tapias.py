"""Tapias, muretes y vallas de la plaza entera, siguiendo las lindes del Catastro, y los huecos por los que se cruza de una finca a otra.

  FINCAS   estilo de cada finca, señalada con un punto suyo: cierre a la calle (alto, material y color) y si va abierta
  PASOS    huecos en las lindes: (x, z, ancho, para qué). Son la red de rutas de los tres carriles: si se mueve uno, hay que volver a medir
  QUITA    tramos de linde que no se cierran (dos puntos): frentes de comercio y patios comunes
  SUELTOS  muros que no están en el Catastro: jardineras, medias tapias para cubrirse en mitad de un patio

A la calle casi todo son muretes de un metro (se dispara por encima, agachado cubren); entre vecinos, tapias de 2,25 m que cortan el paso y la vista
aunque la calle baje: con 1,9 m, en cuesta, se veía por encima de una finca a otra.
"""
import math

from . import base as b
from . import carpinteria as K
from . import datos as D
from .pz_edif_comun import col_quad, reves, viva

ENTRE, GROSOR = 2.25, .18                                     # tapia entre vecinos y grueso de todas
MURETE, TAPIA = 1.02, 2.25
CIERRE = 1.55                                                 # murete con celosía encima: corta la vista de pie y se ve agachado por los calados

# punto de la finca: (estilo a la calle, color)
FINCAS = {
    (-40, -125): ('nada', '#efe9da'), (-65, -130): ('murete', '#efe6dc'), (-86, -118): ('tapia', '#e8a58c'), (-89, 93): ('nada', '#e6dcc6'), (-104, -126): ('nada', '#efe9da'),
    (50, -130): ('murete', '#9b8563'), (90, -90): ('murete', '#57a3ab'), (-75, -40): ('murete', '#cfcabd'), (-20, 10): ('tapia', '#e6dcc6'),
    (0, 32): ('tapia', '#e6cdb4'), (-23, 32): ('murete', '#efe9da'), (-41, 32): ('tapia', '#e9dfd0'), (-60, 25): ('murete', '#c9c6bc'),
    (-30, 1): ('murete', '#f2f2ee'), (0, -20): ('murete', '#d8a878'), (80, -8): ('murete', '#e9dfce'), (90, 0): ('murete', '#a98a5a'),
    (72, 10): ('celosia', '#efe6d0'), (55, 33): ('tapia', '#e6cdb4'), (42, 30): ('murete', '#ead9bd'), (-90, 63): ('tapia', '#e6b79a'),
    (-40, 48): ('murete', '#efe6d2'), (-10, 48): ('murete', '#e9ddc6'), (-10, 85): ('murete', '#f0efe9'), (6, 95): ('tapia', '#e9d3b0'),
    (6, 110): ('murete', '#e8b99a'), (-15, 90): ('tapia', '#ece8df'), (-30, 110): ('murete', '#efe0c4'), (-45, 105): ('tapia', '#e3e1da'),
    (30, 70): ('murete', '#ead2b4'), (53, 61): ('tapia', '#e6dcc6'), (66, 75): ('tapia', '#e8c7a0'), (82, 75): ('celosia', '#e0d2bd'),
    (95, 60): ('murete', '#d9c9a8'), (43, 76): ('nada', '#d6cbb6'), (45, 98): ('murete', '#f0e9dc'), (45, 104): ('tapia', '#eee6d6'),
    (66, 100): ('murete', '#e9b7a0'), (82, 110): ('celosia', '#e6dcc6'), (97, 105): ('tapia', '#e3cfa6'),
}

PASOS = [
    # noroeste: patio del edificio del oeste, casas y avenida de Barcelona
    (-55.6, -134.0, 2.6, 'patio del oeste - jardín de la banda rosa'), (-59.2, -118.5, 2.2, 'patio del oeste - jardín, junto a la avenida'),
    (-75.6, -125.0, 2.4, 'jardín - callejón'), (-73.0, -140.5, 2.2, 'jardín - callejón, al fondo'), (-63.0, -148.7, 2.4, 'jardín - rincón del borde: sin él no se sale de ahí'), (-73.5, -107.5, 2.2, 'jardín - avenida de Barcelona'),
    (30.2, -140.0, 2.4, 'trasera de la hilera - calle norte'), (30.0, -127.0, 2.2, 'hilera - calle norte'), (72.0, -122.3, 3.0, 'vivero - avenida noreste'), (88.0, -135.5, 2.4, 'vivero - avenida noreste, al fondo'),
    # solar del noreste
    (62.6, -93.4, 3.0, 'solar - plaza'), (68.7, -80.0, 2.4, 'solar - plaza'), (80.0, -70.0, 3.2, 'solar - avenida de Barcelona noreste'), (96.0, -66.0, 3.0, 'solar - avenida, al este'), (72.0, -105.4, 2.6, 'solar - calle del noreste'), (90.0, -120.5, 2.6, 'solar - calle del noreste, al fondo'),
    # supermercado
    (-91.9, -58.0, 5.0, 'aparcamiento - calle Marina'), (-91.9, -28.0, 4.0, 'aparcamiento - calle Marina, sur'), (-72.0, -74.7, 4.0, 'aparcamiento - avenida'), (-40.5, -67.6, 5.0, 'súper - avenida'), (-28.4, -59.5, 3.0, 'súper - plaza'),
    (-24.6, -47.5, 3.0, 'súper - plaza, sur'), (-31.5, -28.9, 2.6, 'salida este del súper - Espenyals'), (-55.0, -9.7, 3.0, 'muelle - Espenyals'), (-74.0, 6.2, 3.0, 'aparcamiento - Espenyals'),
    # sur de la plaza: apartamentos, bar, servicios
    (-17.5, -28.6, 2.4, 'apartamentos - Espenyals'), (-6.2, -26.6, 2.6, 'apartamentos - plaza'), (-8.4, -11.9, 2.4, 'apartamentos - patio del bar'), (2.0, -22.4, 3.0, 'terraza del bar - plaza'), (9.7, -11.5, 3.2, 'terraza del bar - avenida del Mar'),
    (9.4, 4.4, 2.4, 'jardín - avenida del Mar'), (-7.0, 2.0, 2.2, 'patio del bar - jardín'), (-23.0, 9.0, 2.4, 'jardín - servicios'), (-34.0, -.8, 2.4, 'apartamentos - servicios'), (-52.5, 2.0, 4.0, 'servicios - Espenyals'), (-64.5, 12.4, 3.0, 'servicios - Espenyals, sur'),
    (-49.0, 33.9, 3.0, 'servicios - Tortosa'), (-9.0, 19.3, 2.2, 'jardín - casa de la esquina'), (-1.0, 34.0, 2.4, 'casa de la esquina - Tortosa'), (9.6, 24.6, 2.2, 'casa de la esquina - avenida del Mar'), (-13.0, 21.4, 2.2, 'casa de la esquina - casitas'), (-29.0, 33.7, 2.2, 'casitas - Tortosa'), (-28.2, 17.4, 1.9, 'trasera de las casitas - servicios'), (-12.0, 19.4, 1.9, 'pasillo de la casa de la esquina - jardín'),
    # este de la plaza: farmacia, jardines y bloque turquesa
    (31.5, -19.1, 3.0, 'jardín grande - plaza'), (45.5, -24.2, 3.0, 'jardín grande - plaza'), (56.8, -34.2, 2.6, 'chalets - plaza'), (62.0, -41.0, 2.4, 'farmacia - plaza'), (29.0, -10.5, 2.8, 'jardín grande - avenida del Mar'), (78.0, -38.0, 4.0, 'farmacia - avenida noreste'),
    (88.9, -30.0, 2.6, 'callejón de la farmacia'), (84.0, -8.0, 2.6, 'jardín grande - turquesa'), (97.0, -33.2, 3.0, 'turquesa - avenida noreste'), (36.0, 1.9, 2.4, 'jardín grande - chalet de la esquina'), (61.5, 2.3, 2.2, 'jardín grande - chalets en hilera'), (72.0, 2.6, 2.2, 'jardín grande - chalet'),
    (29.3, 20.5, 2.2, 'chalet de la esquina - avenida del Mar'), (46.6, 30.5, 2.2, 'chalet de la esquina - hilera'), (41.0, 36.0, 2.4, 'chalet de la esquina - Tortosa'), (64.6, 14.0, 2.2, 'hilera - chalet'), (80.3, 14.5, 3.2, 'chalet - pie de la escalera turquesa'), (80.1, 29.5, 2.4, 'chalet - callejón turquesa'), (80.0, 22.2, 2.2, 'chalet - callejón turquesa, a media altura'), (86.7, -22.6, 2.6, 'jardín grande - turquesa, junto a la farmacia'), (64.5, 27.6, 2.2, 'fondo de la hilera - chalet'), (81.8, 36.7, 2.6, 'callejón turquesa - Tortosa'), (71.0, 36.2, 2.2, 'chalet - Tortosa'),
    # al sur de Tortosa, lado oeste: bloques y el enlace entre tapias hasta el barranco
    (-37.5, 46.4, 3.4, 'patio del bloque - Tortosa'), (-22.6, 60.5, 2.4, 'bloque del barranco - bloque de Tortosa'), (9.7, 61.0, 2.6, 'bloque de Tortosa - avenida del Mar'), (-22.8, 74.0, 2.4, 'bloque del barranco - bloque del mar'), (9.6, 78.0, 2.6, 'bloque del mar - avenida'), (-8.0, 64.7, 2.4, 'entre bloques'),
    (-47.5, 79.6, 2.4, 'bloque del barranco - enlace'), (-58.6, 97.4, 2.8, 'ENLACE: barranco'), (-38.9, 105.0, 2.4, 'ENLACE'), (-19.4, 97.0, 2.4, 'ENLACE'), (-5.7, 101.6, 2.4, 'ENLACE'), (8.3, 101.0, 2.8, 'ENLACE: avenida del Mar'), (-13.0, 87.4, 2.2, 'bloque del mar - enlace'),
    (-48.0, 114.8, 2.6, 'enlace - explanada'), (-28.5, 115.8, 2.6, 'enlace - explanada'), (-15.8, 116.3, 2.2, 'enlace - explanada'), 
    # al sur de Tortosa, lado este: el enlace sigue hasta el pinar
    (28.0, 64.5, 2.6, 'casa grande - avenida del Mar'), (28.0, 80.2, 2.2, 'callejón de las cocheras - avenida'), (58.6, 80.6, 2.2, 'callejón de las cocheras - jardín'), (58.5, 68.0, 2.4, 'casa grande - jardín'), (50.0, 47.2, 2.2, 'casas de Tortosa - calle'), (52.0, 61.9, 2.2, 'casas de Tortosa - casa grande'), (73.4, 47.2, 2.2, 'jardín - Tortosa'), (88.0, 47.4, 2.4, 'jardín este - Tortosa'),
    (64.0, 83.9, 2.4, 'jardín - ENLACE'), (28.2, 105.6, 2.6, 'ENLACE: avenida del Mar'), (58.8, 104.2, 2.6, 'ENLACE'), (74.3, 97.5, 2.4, 'ENLACE: pinar'), (74.8, 70.0, 2.2, 'jardín - jardín este'), (82.0, 84.0, 2.4, 'jardín este - pinar'), (97.0, 84.0, 2.2, 'jardín del este'),
    (53.0, 121.6, 2.4, 'casa - passeig'), (70.5, 122.8, 2.4, 'jardín - passeig'), (82.0, 123.6, 3.0, 'pinar - passeig'), (96.0, 124.4, 2.4, 'jardín del este - passeig'),
]

# vértices de linde que se corren: los que el Catastro deja en la calzada de la avenida del Mar van al borde interior de la acera, y la tapia del extremo este
# se separa un metro de la última casa para que por el callejón quepan dos
MUEVE = {(89.85, 47.35): (91.0, 47.35), (89.24, 84.02): (90.2, 84.02), (24.24, 32.85): (29.5, 33.2), (28.86, 36.01): (31.4, 36.1), (24.91, 1.87): (29.0, 1.87), (25.35, -18.63): (29.0, -18.70), (28.40, -18.84): (29.3, -18.76)}
QUITA = [((30, -117), (52, -105)), ((52, -105), (60, -110))]      # terraza de la hilera y lateral de la pizzería
SUELTOS = [                                                   # (puntos, alto, color): medias tapias y jardineras de obra en mitad de los patios
    ([(-62.0, -140.0), (-58.0, -141.0)], 1.05, '#d9d0bd'), ([(-45.0, -133.0), (-41.6, -130.6)], 1.05, '#d9d0bd'), ([(-82.0, -52.0), (-82.0, -48.0)], 1.0, '#cfcabd'), ([(-78.0, -30.0), (-74.0, -30.0)], 1.0, '#cfcabd'), ([(-81.0, -10.0), (-81.0, -6.0)], 1.0, '#cfcabd'),
    ([(80.0, -98.0), (84.0, -95.0)], 1.05, '#57a3ab'), ([(78.0, -84.0), (82.5, -83.0)], 1.05, '#57a3ab'), ([(94.0, -104.0), (94.0, -99.5)], 1.05, '#57a3ab'), ([(36.0, -10.0), (40.5, -9.0)], 1.05, '#a08f78'), ([(48.0, -6.0), (48.0, -1.8)], 1.05, '#a08f78'), ([(72.0, -14.0), (76.0, -13.0)], 1.05, '#a08f78'),
    ([(-10.0, 10.0), (-6.0, 10.0)], 1.05, '#e6dcc6'), ([(-18.0, 13.5), (-18.0, 9.8)], 1.05, '#e6dcc6'), ([(-14.0, 98.5), (-14.0, 101.6)], 1.05, '#e9dfd0'), ([(-45.0, 107.5), (-42.0, 107.5)], 1.05, '#e3e1da'), ([(46.0, 104.0), (49.5, 104.0)], 1.05, '#eee6d6'), ([(66.0, 97.0), (69.5, 97.0)], 1.05, '#e9b7a0'),
    ([(82.0, 95.0), (82.0, 99.0)], 1.05, '#e6dcc6'), ([(80.0, 112.0), (84.0, 111.0)], 1.05, '#e6dcc6'), ([(-38.0, 52.0), (-34.5, 52.0)], .95, '#efe6d2'), ([(66.0, 74.0), (69.0, 74.0)], 1.05, '#e8c7a0'), ([(82.0, 72.0), (82.0, 75.5)], 1.05, '#e0d2bd'),
]

# --- cortes de la vista
ALTA = 2.25                                                   # la que corta una línea de tiro larga: ni se ve ni se dispara por encima
SUBE = [                                                      # tramos de linde (x0, z0, x1, z1) que suben a esa altura
    (-92.0, -71.0, -86.4, -78.2), (-86.4, -78.2, -74.0, -75.3), (-70.0, -74.3, -43.0, -68.2), (-38.0, -67.1, -29.0, -65.3), (-29.0, -65.3, -28.6, -61.0), (-28.1, -58.0, -25.1, -49.0),
    (-24.0, -46.0, -20.2, -39.0), (-20.2, -38.9, -30.3, -29.9), (-32.6, -28.0, -54.0, -10.6), (-56.3, -8.7, -72.8, 5.2), (-92.2, -71.0, -92.2, 1.3), (-56.4, 114.3, -49.5, 114.7),
    (-46.5, 114.9, -30.0, 115.6), (-13.4, -31.4, -7.6, -27.6), (-4.8, -26.0, 0.4, -23.2), (3.6, -22.0, 9.7, -20.0), (9.7, -20.0, 9.7, -13.2), (9.6, -9.8, 9.6, 3.0),
    (33.1, -19.5, 44.0, -23.6), (47.0, -25.0, 55.8, -33.2), (57.8, -35.4, 60.8, -39.8), (63.2, -41.4, 76.0, -38.5), (29.1, -19.0, 29.1, -12.0), (29.1, -9.0, 29.1, 6.0),
    (91.0, 47.4, 90.2, 84.0), (90.2, 84.0, 90.0, 124.2),
]
SUELTOS += [([(x0, z0), (x1, z1)], ALTA, '#d9d0bd') for x0, z0, x1, z1 in [(5.0, -14.5, 5.0, -9.0), (33.4, -13.0, 33.4, -8.0), (30.0, -15.2, 34.5, -15.4), (42.5, -20.4, 47.0, -21.0), (53.0, -30.4, 57.0, -31.0)]]
# --- fin de los cortes


def _linde(B, ctx, a, e, alto, color, estilo, calle, r):
    """Un tramo ya cortado, de a hasta e."""
    L = math.dist(a, e)
    if L < .35:
        return
    n = ((e[1] - a[1]) / L, -(e[0] - a[0]) / L)
    tin = K.enf(viva(color, 1.7))
    zoc = MURETE if estilo == 'celosia' and calle else alto
    b.murete(B, [a, e], ctx.suelo, zoc, GROSOR, 'mp_enfoscado', vuelo=0.0, canto=.05, tinte=tin, tinte_tapa=(1.35, 1.3, 1.2, 1), paso=9.0)
    if estilo == 'celosia' and calle:                         # calado de hormigón por encima: chapa perforada de momento
        fr, W = b.marco(a, e)
        m = max(1, int(L / 4.5 + .5))
        for j in range(m):
            u0, u1 = W * j / m, W * (j + 1) / m
            g0, g1 = (float(ctx.suelo(*[fr.p(u, 0, 0)[k] for k in (0, 2)])) + zoc + .05 for u in (u0, u1))
            for f, s in ((fr, 1), (reves(fr, W), -1)):
                P = [(u0, g0), (u1, g1), (u1, g1 + .55), (u0, g0 + .55)] if s > 0 else [(W - u1, g1), (W - u0, g0), (W - u0, g0 + .55), (W - u1, g1 + .55)]
                B.quad_uv('louver', [f.p(u, v, .03) for u, v in P], P, (1.5, 1.45, 1.35, 1), 'lm')
            col_quad(B, [fr.p(u0, g0, 0), fr.p(u1, g1, 0), fr.p(u1, g1 + .55, 0), fr.p(u0, g0 + .55, 0)], 'concrete')
    alto_ = zoc + (.60 if estilo == 'celosia' and calle else 0.0)
    if alto_ >= 1.6:                                          # por encima no se anda: un cierre invisible, solo para el jugador, que las balas no notan
        for k in range(max(1, int(L / 5 + .5))):
            t0, t1 = (q / max(1, int(L / 5 + .5)) for q in (k, k + 1))
            p, q = ((a[0] + (e[0] - a[0]) * t, a[1] + (e[1] - a[1]) * t) for t in (t0, t1))
            yp, yq = float(ctx.suelo(*p)) + alto_ - .1, float(ctx.suelo(*q)) + alto_ - .1
            P = [(p[0], yp, p[1]), (q[0], yq, q[1]), (q[0], yq + 1.9, q[1]), (p[0], yp + 1.9, p[1])]
            b.col_tris(B, P, [(0, 1, 2), (0, 2, 3), (2, 1, 0), (3, 2, 0)], 'concrete')
    if zoc < 1.3 and L > 2.0:                                 # sitios donde cubrirse, a los dos lados
        for k in range(max(1, int(L / 6.5))):
            t = (k + .5) / max(1, int(L / 6.5))
            x, z = a[0] + (e[0] - a[0]) * t, a[1] + (e[1] - a[1]) * t
            for s in (1, -1):
                q = (x + n[0] * .60 * s, z + n[1] * .60 * s)
                if ctx.en_caja(*q):
                    ctx.cobertura(*q, n[0] * s, n[1] * s, zoc)


def _pilar(B, ctx, p, alto, color, a=0.0):
    y = float(ctx.suelo(*p))
    B.obox('mp_enfoscado', (p[0], y - .3, p[1]), (.30, alto + .3, .30), a, K.enf(viva(color, 1.7)), 'lm', 'frlk')
    B.obox('mp_hormigon', (p[0], y + alto, p[1]), (.38, .07, .38), a, (1.45, 1.4, 1.3, 1), 'vc', 'frlkt')
    B.collider_obox([p[0], y - .3, p[1]], [.30, alto + .3, .30], a, 'plaster')


def _corta(a, e, quita):
    """Tramos [(s0, s1)] de la arista fuera de los intervalos `quita`."""
    L, out, x = math.dist(a, e), [], 0.0
    for s0, s1 in sorted(quita) + [(L, L)]:
        if s0 - x > .35:
            out.append((x, s0))
        x = max(x, s1)
    return out


def _sube(p, q):
    """¿El tramo p-q va casi entero por una de las lindes de SUBE?"""
    d = (q[0] - p[0], q[1] - p[1])
    L = math.hypot(*d) or 1
    for x0, z0, x1, z1 in SUBE:
        e = (x1 - x0, z1 - z0)
        M = math.hypot(*e)
        if abs(d[0] * e[1] - d[1] * e[0]) / (L * M) > .24:
            continue
        n = sum(abs((x - x0) * e[1] - (z - z0) * e[0]) / M < .95 and -1.0 < ((x - x0) * e[0] + (z - z0) * e[1]) / M < M + 1.0 for x, z in ((p[0] + d[0] * k / 8, p[1] + d[1] * k / 8) for k in range(9)))
        if n >= 5:
            return True
    return False


def _junto(x, z, p, q):
    L = math.dist(p, q)
    s, w = ((x - p[0]) * (q[0] - p[0]) + (z - p[1]) * (q[1] - p[1])) / L, ((x - p[0]) * (q[1] - p[1]) - (z - p[1]) * (q[0] - p[0])) / L
    return abs(w) < 2.5 and -1 < s < L + 1


def construir(B, ctx):
    if ctx.solo_desgaste:
        return
    T, C = D.trazado(), D.catastro()
    tipo = lambda x, z: (lambda k: T['capas'][k]['tipo'] if k >= 0 else '')(D.capa_en(x, z)[0])  # noqa: E731
    CALLE = ('acera', 'calzada', 'paseo', 'via')
    edif = [[tuple(q) for q in p['anillos'][0]] for p in C['partes'] if p['m2'] > 1 and p['alto']]
    cajas = [(min(q[0] for q in r), min(q[1] for q in r), max(q[0] for q in r), max(q[1] for q in r)) for r in edif]
    en_casa = lambda x, z: any(k[0] - .1 < x < k[2] + .1 and k[1] - .1 < z < k[3] + .1 and b.dentro((x, z), r) for r, k in zip(edif, cajas))  # noqa: E731
    vistos, usados, largo, t0 = [], set(), 0.0, B.tri_count
    for an in C['parcelas']:
        ring = [next((v for p, v in MUEVE.items() if math.dist(p, q) < .15), tuple(q)) for q in b.limpia([tuple(q) for q in an[0]], .1)]
        if len(ring) < 3 or abs(b.area(ring)) > 9000:
            continue
        ring = ring if b.area(ring) > 0 else ring[::-1]
        if not any(ctx.en_caja(*q, 6) for q in ring) or any(b.dentro(p, ring) for p in ((20, -85), (20, -45))):
            continue
        f = next((v for p, v in FINCAS.items() if b.dentro(p, ring)), None)
        cx, cz = sum(q[0] for q in ring) / len(ring), sum(q[1] for q in ring) / len(ring)
        r = b.azar('tapia', round(cx), round(cz))
        if f is None:
            if not ctx.en_caja(cx, cz):
                f = ('tapia', '#e6dcc6')
            else:
                print(f'[tapias] finca sin nombre en ({cx:.0f}, {cz:.0f})')
                f = ('murete', '#e6dcc6')
        for i in range(len(ring)):
            a, e = ring[i], ring[(i + 1) % len(ring)]
            L = math.dist(a, e)
            if L < .5:
                continue
            d, n = ((e[0] - a[0]) / L, (e[1] - a[1]) / L), ((e[1] - a[1]) / L, -(e[0] - a[0]) / L)
            m = max(2, int(L / .25))
            quita, calles = [], 0
            for j in range(m):                                # qué hay a cada lado, a pasos de 25 cm
                s = (j + .5) * L / m
                x, z = a[0] + d[0] * s, a[1] + d[1] * s
                fu = tipo(x + n[0] * .7, z + n[1] * .7)
                calles += fu in CALLE
                fuera = not ctx.en_caja(x, z, .5) or -22.4 < x < 22.4 and -125 < z < -81
                casa = en_casa(x + n[0] * .28, z + n[1] * .28) or en_casa(x - n[0] * .28, z - n[1] * .28)
                ya = any(abs((x - p[0]) * q[1] - (z - p[1]) * q[0]) < .30 and -.1 < (x - p[0]) * q[0] + (z - p[1]) * q[1] < w + .1 for p, q, w in vistos)
                no = any(_junto(x, z, p, q) for p, q in QUITA)
                if fuera or casa or ya or no or fu == 'barranco' and z < 60 or tipo(x, z) in ('barranco', 'via'):
                    quita.append((j * L / m, (j + 1) * L / m))
            calle = calles > m * .5
            if calle and f[0] == 'nada':
                continue
            for g, (x, z, an_, _) in enumerate(PASOS):
                s, w = (x - a[0]) * d[0] + (z - a[1]) * d[1], abs((x - a[0]) * n[0] + (z - a[1]) * n[1])
                if w < 1.3 and -an_ / 2 < s < L + an_ / 2:
                    quita.append((s - an_ / 2, s + an_ / 2))
                    usados.add(g)
                    for t in (s - an_ / 2 - .13, s + an_ / 2 + .13):
                        p = (a[0] + d[0] * t - n[0] * .1, a[1] + d[1] * t - n[1] * .1)
                        if .2 < t < L - .2 and not en_casa(*p) and tipo(*p) not in ('barranco', 'via'):
                            _pilar(B, ctx, p, (MURETE if calle and f[0] != 'tapia' else ENTRE) + .22, f[1], math.atan2(-d[1], d[0]))
            alto = (dict(murete=MURETE, tapia=TAPIA, celosia=CIERRE)[f[0]] if calle else ENTRE)
            for s0, s1 in _corta(a, e, quita):
                p, q = ((a[0] + d[0] * s - n[0] * .10, a[1] + d[1] * s - n[1] * .10) for s in (s0, s1))
                if _sube(p, q):
                    _linde(B, ctx, p, q, ALTA, f[1] if calle else '#ded6c6', 'tapia', calle, r)
                else:
                    _linde(B, ctx, p, q, alto, f[1] if calle else '#ded6c6', f[0], calle, r)
                largo += s1 - s0
            vistos.append((a, d, L))
    for g, (x, z, an_, que) in enumerate(PASOS):
        if g not in usados:
            print(f'[tapias] el paso «{que}» ({x}, {z}) no toca ninguna linde')
    for q, alto, col in SUELTOS:
        _linde(B, ctx, *q, alto, col, 'murete', False, None)
    print(f'[tapias] {largo:.0f} m de tapia, {len(usados)} pasos, {B.tri_count - t0} triángulos')

