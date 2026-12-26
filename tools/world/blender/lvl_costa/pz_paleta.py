"""Paleta de la plaza vestida: cada material de la calle con su color y sus trucos, para no hacerlo todo de hormigón manchado.

    from . import pz_paleta as P
    mat, col = P.tabla('verde_feria')                          # la pareja (material, tinte): para B.quad_uv, B.box_frame, K.barra, C.caja…
    B.box_frame(mat, fr, 0, 2, 0, .9, 0, .03, col, 'vc', 'frlt')
    P.rayas(B, q, ('rojo_feria', 'crema_feria'), luz=.2)       # y las piezas que necesitan algo más que un tinte: rayas, muro_sucio, ventana

Todos los colores se dan en '#rrggbb' o por su nombre en COLORES. Ninguno añade megas: son tintes sobre las texturas de texturas/fase2.py y texturas/muros.py.
Las lámparas y el revelado del motor suben mucho la saturación: un rojo '#a23a30' sale de semáforo. Mejor quedarse corto, como en COLORES.
De noche, nada de metales puros en superficies grandes (sin nada que reflejar salen negros): la chapa y el aluminio van pintados.
"""
import math

import numpy as np

from lvl import geo

from . import base as b

MEDIA = {   # color medio lineal: el tinte es color / media
    'mp_tabla': (.6659, .6550, .6287), 'mp_ondulada': (.7041, .6999, .6803), 'mp_chapa': (.7318, .7280, .7158), 'mp_metal_pintado': (.7318, .7280, .7158),
    'mp_lona': (.7103, .7073, .6934), 'mp_enfoscado': (.6688, .6638, .6488), 'mp_azulejo': (.7353, .7325, .7153), 'mp_persiana': (.2158, .2311, .2403),
}
COLORES = {
    # pintura de feria y de obra, comida por el sol
    'verde_feria': '#4b6a5e', 'azul_feria': '#4a6a85', 'rojo_feria': '#8a4438', 'amarillo_feria': '#c09a4c', 'crema_feria': '#e6dcc2', 'granate': '#6d2f2f', 'marino': '#2c4460',
    'blanco_roto': '#dedbd0', 'gris_furgon': '#a9adae', 'gris_obra': '#7e8385', 'verde_contenedor': '#3c5a48', 'aluminio': '#b9bcbd',
    # revocos de la costa: cinco tonos con cuerpo para que de noche no salgan todos grises
    'cal': '#ece7da', 'crema': '#ddcfae', 'ocre': '#c4a272', 'coral': '#bd8c78', 'turquesa': '#9bb5ae', 'piedra': '#b9ad98',
    # plástico
    'plastico_rojo': '#8e302a', 'plastico_azul': '#30557c', 'plastico_verde': '#46684a', 'plastico_blanco': '#dcdcd6', 'plastico_negro': '#1c1d1f',
}
REVOCOS = ('cal', 'crema', 'ocre', 'coral', 'turquesa')
VENTANAS = {   # qué se ve en cada celda del atlas mp_ventanas (4 × 4, de izquierda a derecha y de arriba abajo)
    'visillo': (0, 1), 'persiana': (3,), 'cortina': (9,), 'sala': (2, 4, 5), 'libros': (5, 8), 'cocina': (6,), 'tele': (7,), 'pasillo': (10,), 'bano': (11,), 'dormitorio': (12,),
    'oficina': (13,), 'escalera': (14,), 'penumbra': (15,), 'casa': (0, 0, 1, 1, 2, 3, 3, 4, 5, 6, 7, 9, 9, 10, 12, 15, 15),
}


def _hex(c):
    return COLORES.get(c, c)


def tinte(mat, c, k=1.0, a=1.0):
    r = b.hexa(_hex(c), MEDIA[mat])
    return (min(1.0, r[0] * k), min(1.0, r[1] * k), min(1.0, r[2] * k), a)


# ------------------------------------------------------------------------------------------------ (material, color)
def tabla(c='crema_feria', k=1.0):
    """Tabla machihembrada pintada, vieja. La veta corre por U: para tablas de pie, U hacia arriba."""
    return 'mp_tabla', tinte('mp_tabla', c, k)


def chapa(c='blanco_roto', k=1.0):
    """Chapa pintada y cuidada: furgones, casetas, armarios. Para la descascarillada, chapa_vieja."""
    return 'mp_chapa', tinte('mp_chapa', c, k)


def chapa_vieja(c='gris_obra', k=1.0):
    return 'mp_metal_pintado', tinte('mp_metal_pintado', c, k)


def ondulada(c='gris_obra', k=1.0):
    """Chapa ondulada pintada, 13 ondas por metro. La onda corre por V (de arriba abajo)."""
    return 'mp_ondulada', tinte('mp_ondulada', c, k)


def lona(c='crema_feria', luz=0.0, k=1.0):
    """Lona lisa. luz: la que le llega por detrás (0 sin lámpara dentro; 0,15 a 0,4 un puesto encendido)."""
    return 'mp_lona', tinte('mp_lona', c, k, luz)


def aluminio(rug=.32, k=1.0):
    """Perfiles y barras (el material 'flat': COLOR_0.a = rugosidad). Para paños de más de medio metro, chapa('aluminio')."""
    r = b.hexa(COLORES['aluminio'])
    return 'flat', (r[0] * k, r[1] * k, r[2] * k, rug)


def plastico(c='plastico_blanco', rug=.38, k=1.0):
    r = b.hexa(_hex(c))
    return 'flat', (r[0] * k, r[1] * k, r[2] * k, rug)


def revoco(c='crema', k=1.0):
    return 'mp_enfoscado', tinte('mp_enfoscado', c, k)


def azulejo(c='#4f7f86', k=1.0):
    """Azulejo de 15 × 15: zócalos, cocinas de los puestos, barras."""
    return 'mp_azulejo', tinte('mp_azulejo', c, k)


def cesped(verde=.6, limpio=1.0):
    """Césped de noche. verde: 1 regado … 0 seco y pisado; limpio por debajo de 1 deja ver tierra."""
    a, s = np.array((.80, 1.0, .72)), np.array((1.0, .86, .62))
    return 'mp_cesped_pisado', (*(s + (a - s) * verde), limpio)


def tierra(c=(1.0, .95, .88), limpio=1.0):
    return 'mp_tierra', (*c, limpio)


# ------------------------------------------------------------------------------------------------ piezas
def rayas(B, q, colores=('rojo_feria', 'crema_feria'), franja=.17, luz=0.0, trozo=.9, modo='vc', dos_caras=False):
    """Lona a rayas en el cuadrilátero q = (abajo izq., abajo dcha., arriba dcha., arriba izq.): las franjas van de abajo arriba. Impares, para que empiece y acabe igual."""
    q = np.asarray(q, float)
    an, al = np.linalg.norm(q[1] - q[0]), np.linalg.norm(q[3] - q[0])
    n = max(3, 2 * int(round(an / franja / 2)) + 1)
    m = max(1, int(math.ceil(al / trozo - .2)))
    en = lambda s, t: tuple((q[0] * (1 - s) + q[1] * s) * (1 - t) + (q[3] * (1 - s) + q[2] * s) * t)  # noqa: E731
    for i in range(n):
        col = tinte('mp_lona', colores[i % len(colores)], 1, luz)
        for j in range(m):
            c = [(i / n, j / m), ((i + 1) / n, j / m), ((i + 1) / n, (j + 1) / m), (i / n, (j + 1) / m)]
            P, T = [en(s, t) for s, t in c], [(s * an, t * al) for s, t in c]
            B.quad_uv('mp_lona', P, T, col, modo)
            if dos_caras:
                B.quad_uv('mp_lona', P[::-1], T[::-1], col, modo)


def degradado(B, mat, P, T, colores, modo='vc'):
    """Un polígono con un tinte por esquina (B.quad_uv solo admite uno para todo el polígono)."""
    if modo == 'lm' and geo.poly_area(P) < geo.LM_MIN_AREA:
        modo = 'vc'
    B.quad_uv(mat, P, T, colores[0], modo)
    B._bucket_for(mat, modo, P).col[-4 * len(P):] = [float(v) for c in colores for v in c]


def suciedad(base_, k):
    """El tinte `base_` con suciedad k (0 limpio … 1): más oscuro y hacia el marrón."""
    m = (.62, .52, .40)
    return (*(c * (1 - k) + c * q * k * .5 for c, q in zip(base_[:3], m)), base_[3] if len(base_) > 3 else 1.0)


def muro_sucio(B, fr, W, abajo, arriba, huecos=(), c='crema', alto=.7, fuerza=.75, clave=0, mat='mp_enfoscado', modo='lm', u=(0.0, None), suelo=None, paso=.9):
    """El `muro` de base.py, con la salpicadura y la humedad de abajo pintadas en la propia pared (sin piezas pegadas, que en el mapa de luz dejan raya).
    c: color del revoco (nombre, '#rrggbb' o tinte ya hecho). suelo: cota de la acera, número o [(u, v), …]; si falta, `abajo`. No lleva colisión. Unos 6 triángulos más por metro."""
    ab, ar, su = b.perfil(abajo, W), b.perfil(arriba, W), b.perfil(abajo if suelo is None else suelo, W)
    a, e = u[0], W if u[1] is None else u[1]
    en = lambda q, x: float(np.interp(x, *zip(*q)))  # noqa: E731
    corta = lambda q: [(a, en(q, a))] + [p for p in q if a + 1e-3 < p[0] < e - 1e-3] + [(e, en(q, e))]  # noqa: E731
    ab, ar = corta(ab), corta(ar)
    H = [b._hueco(h) for h in huecos]
    r = b.azar('pie', clave)
    base_ = c if isinstance(c, tuple) else tinte(mat, c)
    n = max(1, int(round((e - a) / paso)))
    X = [a + (e - a) * i / n for i in range(n + 1)]
    A, K = [alto * r.uniform(.55, 1.3) for _ in X], [fuerza * r.uniform(.6, 1.15) for _ in X]
    libre = lambda x, v: v < en(ar, x) - .04 and v > en(ab, x) + .04 and not any(min(q[0] for q in h) - .04 < x < max(q[0] for q in h) + .04 and min(q[1] for q in h) - .04 < v < max(q[1] for q in h) + .04 for h in H)  # noqa: E731
    pts = [(x, en(su, x) + h * t) for i, (x, h) in enumerate(zip(X, A)) for t in (.02, .32, 1.0) if 0 < i < n and libre(x, en(su, x) + h * t)]
    p2, tris = b.triangula([ab + ar[::-1]] + H, pts)

    def tono(p):
        t = (p[1] - en(su, p[0])) / float(np.interp(p[0], X, A))
        return suciedad(base_, float(np.interp(p[0], X, K)) * float(np.interp(t, (0, .32, 1.0), (1.0, .55, 0.0))))
    P3 = [fr.p(*p) for p in p2]
    celda = geo.cell_of(sum(p[0] for p in P3) / len(P3), sum(p[2] for p in P3) / len(P3))
    b.malla(B, mat, P3, tris, [(fr.u0 + p[0], fr.O[1] + p[1]) for p in p2], base_, modo, celda=celda)
    col = [tono(p) for p in p2]
    B.bucket(mat, modo, celda).col[-12 * len(tris):] = [float(v) for t in tris for i in t for v in col[i]]


def ventana(B, fr, u0, v0, u1, v1, w=0.0, que='casa', luz=.16, clave=0, espejo=None, hojas=()):
    """Ventana encendida del atlas mp_ventanas: se ve la habitación y encima refleja como un cristal. que: nombre de VENTANAS o número de celda. luz: una casa, 0,08 a 0,2.
    hojas: [(u0, u1), …] si el hueco lleva varias, para que entre todas se vea una sola habitación. En huecos altos o anchos se recorta por el centro; no se estira más de un tercio."""
    r = b.azar('ventana', clave, round(u0, 2), round(v0, 2))
    i = que if isinstance(que, int) else r.choice(VENTANAS[que])
    s = (u1 - u0) / max(v1 - v0, .01)
    fx, fy = (1.0, min(1.0, 1.33 / s)) if s > 1.33 else (min(1.0, s * 1.33), 1.0) if s < .75 else (1.0, 1.0)
    m = .004
    x0, y1 = (i % 4) / 4, 1 - (i // 4) / 4
    a, e = x0 + m + (.25 - 2 * m) * (1 - fx) / 2, x0 + .25 - m - (.25 - 2 * m) * (1 - fx) / 2
    g, t = y1 - .25 + m + (.25 - 2 * m) * (1 - fy) / 2, y1 - m - (.25 - 2 * m) * (1 - fy) / 2
    if espejo if espejo is not None else r.random() < .5:
        a, e = e, a
    for p, q in hojas or ((u0, u1),):
        s, o = a + (e - a) * (p - u0) / (u1 - u0), a + (e - a) * (q - u0) / (u1 - u0)
        B.quad_uv('mp_ventanas', [fr.p(p, v0, w), fr.p(q, v0, w), fr.p(q, v1, w), fr.p(p, v1, w)], [(s, g), (o, g), (o, t), (s, t)], (1, 1, 1, luz), 'nb')
    return i
