"""La feria por dentro: cómo se dibujan los puestos, los remolques de comida, los vehículos y lo que se le cae a la fiesta alrededor.

pz_juego.py dice dónde va cada pieza y pone su colisión y sus coberturas; aquí solo se dibuja (`puesto`, `remolque`, `vehiculo`…), así que nada de este archivo
cambia el juego. construir() añade al final lo suelto: bombonas, cajas, papeleras y el suelo pisado de delante de los mostradores.

Marco de las piezas: origen en la cota más baja de la huella, menos 12 cm; u a lo largo, v arriba, w hacia el frente. d = desnivel: el suelo queda entre .12 y d.
Los puestos van de tabla machihembrada o de chapa, con el género de su letrero; los letreros, los mostradores pintados y el género plano salen del atlas mp_feria
(tools/world/miami_platja/texturas/feria_dibujo.py). Furgones y camiones son objetos del kit (tools/world/miami_platja/vehiculos/furgones.py).
"""
import math
import os
import sys

import numpy as np

from . import base as b
from . import carpinteria as K
from . import pz_paleta as P

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..', 'miami_platja', 'texturas')))
from feria_celdas import FERIA  # noqa: E402

PI = math.pi
CALLE = {'#a8483e': 'rojo_feria', '#3a6476': 'azul_feria', '#cfa25a': 'amarillo_feria', '#4a7a62': 'verde_feria', '#b9714f': '#96644a', '#75506b': '#6b4d63', '#e0d6c0': '#cdbf9f'}
SEGUNDO = ('crema_feria', 'marino', 'granate', 'verde_feria')
GENEROS = ('dolcos', 'joguines', 'tir', 'begudes', 'tombola', 'gofres', 'anecs', 'bijuteria', 'llaunes', 'entrepans', 'globus', 'xurros')
PELUCHE = ('#8a5a36', '#c79a62', '#dccfb6', '#5d4433', '#c08497', '#7b93a6', '#c9a04a', '#8f8f8d')
VIVO = ('#a83a32', '#2d5f86', '#c99a38', '#4a7f55', '#b8622f', '#e4dac4')
NEGRO, GOMA = (.028, .028, .030, .6), (.022, .022, .024, .85)


# ------------------------------------------------------------------------------------------------ herramientas
def lona(c, k=1.0, luz=0.0):
    """Tinte de lona. luz: la que le llega por detrás; sin ella, 0 (con el 1 de P.tinte la tela brillaría sola)."""
    return P.tinte('mp_lona', c, k, luz)


def cel(B, fr, nom, u0, u1, v0, v1, w=0.0, luz=0.0, tinte=(1, 1, 1), parte=(0, 0, 1, 1), trozo=.9, dorso=False):
    """Celda del atlas de la feria en el rectángulo (u0…u1, v0…v1) del plano w. luz: cuánto se enciende el letrero."""
    K.lamina(B, 'mp_feria', fr, u0, u1, v0, v1, w, (*tinte, luz), FERIA.uv(nom, *parte), 'vc', trozo, dorso)


def tira(B, fr, nom, u0, u1, v0, v1, w=0.0, **k):
    """La misma celda repetida a lo largo, sin deformarla más de lo justo."""
    m = FERIA.medida(nom)
    n = max(1, int(round((u1 - u0) / (m[0] * (v1 - v0) / m[1]))))
    for i in range(n):
        cel(B, fr, nom, u0 + (u1 - u0) * i / n, u0 + (u1 - u0) * (i + 1) / n, v0, v1, w, **k)


def bola(B, c, r, col, mat='flat', modo='vc', eje=(0.0, 0.0, 1.0)):
    """Bombilla: un octaedro (ocho triángulos) con una cara hacia `eje`, que de frente se recorta en hexágono y con el resplandor ya es redonda."""
    n = b.geo.v_norm((eje[0], 0.0, eje[2])) if abs(eje[1]) < .99 else (0.0, 0.0, 1.0)
    t, R, z = (n[2], 0.0, -n[0]), r * 1.05, r * .62
    p = [tuple(c[i] + R * (math.cos(a) * t[i] + math.sin(a) * (i == 1)) + s * z * n[i] for i in range(3)) for s, f in ((1, .5), (-1, -.5)) for a in (PI * (f + 2 * k / 3) for k in range(3))]
    C = np.array(c)
    T = []
    for q in ((0, 1, 2), (3, 4, 5), (0, 1, 5), (1, 2, 3), (2, 0, 4), (3, 4, 2), (4, 5, 0), (5, 3, 1)):
        P = [np.array(p[k]) - C for k in q]
        T.append(q if np.dot(np.cross(P[1] - P[0], P[2] - P[0]), P[0] + P[1] + P[2]) > 0 else q[::-1])
    B.bucket(mat, modo, b.geo.cell_of(c[0], c[2])).add_shared(p, T, [[(0, 0)] * 3] * 8, col, True)
    B.tri_count += 8


_FI = (1 + 5 ** .5) / 2
_ICO = np.array([(s * a, t * b_, 0) for a, b_ in ((1, _FI),) for s in (-1, 1) for t in (-1, 1)] + [(0, s, t * _FI) for s in (-1, 1) for t in (-1, 1)] + [(t * _FI, 0, s) for s in (-1, 1) for t in (-1, 1)]) / math.hypot(1, _FI)
_ICO_T = [(i, j, k) if np.dot(np.cross(_ICO[j] - _ICO[i], _ICO[k] - _ICO[i]), _ICO[i]) > 0 else (i, k, j) for i in range(12) for j in range(i + 1, 12) for k in range(j + 1, 12)
          if all(abs(np.linalg.norm(_ICO[p] - _ICO[q]) - 1.0515) < .01 for p, q in ((i, j), (j, k), (i, k)))]


def colgante(B, o, r, luz):
    """Bombilla de guirnalda colgada del punto `o` del cable: bola que se ve redonda desde cualquier lado y casquillo negro. `luz`: color de noche; None, apagada."""
    c = (o[0], o[1] - r - .052, o[2])
    B.bucket('emit' if luz else 'flat', 'nb' if luz else 'vc', b.geo.cell_of(c[0], c[2])).add_shared([tuple(c[i] + r * float(p[i]) for i in range(3)) for p in _ICO], _ICO_T, [[(0, 0)] * 3] * 20, luz or (.9, .85, .7, .4), True)
    P = [(o[0] + .021 * math.cos(t), y, o[2] + .021 * math.sin(t)) for y in (o[1] - .062, o[1] + .004) for t in (0, 2 * PI / 3, 4 * PI / 3)]
    B.bucket('flat', 'vc', b.geo.cell_of(c[0], c[2])).add_shared(P, [t for i in range(3) for t in ((i, i + 3, (i + 1) % 3), ((i + 1) % 3, i + 3, (i + 1) % 3 + 3))], [[(0, 0)] * 3] * 6, (.012, .012, .013, .6), True)
    B.tri_count += 26


def bombillas(B, ctx, fr, u0, u1, v, w, n, luz=.5, r=.045, color=(1.0, .74, .36)):
    for i in range(n):
        q = fr.p(u0 + (u1 - u0) * (i + .5) / n, v, w)
        if ctx.noche:
            bola(B, q, r, (*color, luz), 'emit', 'nb', fr.W)
        else:
            bola(B, q, r, (.9, .85, .7, .4), eje=fr.W)


def bulto(B, f, c, r, col, rug=.9, n=6, m=3):
    """Elipsoide de n × m caras: el cuerpo de un peluche, un pato, un saco."""
    A = [[f.p(c[0] + r[0] * math.cos(t) * math.sin(2 * PI * i / n), c[1] + r[1] * math.sin(t), c[2] + r[2] * math.cos(t) * math.cos(2 * PI * i / n)) for i in range(n + 1)] for t in np.linspace(-PI / 2, PI / 2, m + 1)]
    k = K.liso(col, rug) if isinstance(col, str) else (*col[:3], rug)
    K.rejilla(B, 'flat', A, [[K.oscuro(k, .62 + .38 * j / m)] * (n + 1) for j in range(m + 1)], lambda j, i: (i, j), True)
    B.tri_count += 2 * n * m


def oso(B, f, h, col, lazo='#a83a32'):
    """Peluche sentado: el origen es el asiento, mira a +w."""
    c, cla = b.hexa(col), tuple(.45 * v + .55 * e for v, e in zip(b.hexa(col), (.86, .78, .62)))
    bulto(B, f, (0, .28 * h, 0), (.22 * h, .28 * h, .19 * h), c)
    bulto(B, f, (0, .68 * h, .02 * h), (.215 * h, .20 * h, .19 * h), c)
    bulto(B, f, (0, .62 * h, .19 * h), (.09 * h, .07 * h, .07 * h), cla, n=5, m=2)
    for s in (-1, 1):
        bulto(B, f, (s * .17 * h, .86 * h, 0), (.085 * h, .085 * h, .04 * h), K.oscuro((*c, 1), .8), n=5, m=2)
        bulto(B, f, (s * .16 * h, .09 * h, .22 * h), (.085 * h, .085 * h, .17 * h), K.oscuro((*c, 1), .88), n=5, m=2)
        bulto(B, f, (s * .24 * h, .36 * h, .08 * h), (.06 * h, .15 * h, .07 * h), K.oscuro((*c, 1), .85), n=5, m=2)
        q = f.p(s * .075 * h, .72 * h, .195 * h)
        bola(B, q, .016 * h, (.01, .01, .01, .15))
    K.caja(B, f, -.10 * h, .10 * h, .47 * h, .53 * h, .15 * h, .20 * h, K.liso(lazo, .7), 'frltb')


def pot(B, f, u, v, w, r, h, col, n=8, tapa=None, rug=.35):
    K.cil(B, f, u, v, w, r, h, K.liso(col, rug) if isinstance(col, str) else col, n, 'v', tapas=(False, True))
    if tapa:
        K.cil(B, f, u, v + h, w, r * .55, h * .28, K.liso(tapa, .5), max(5, n - 2), 'v', tapas=(False, True))


def ampolla(B, f, u, v, w, h, col, tap='#c99a38'):
    """Botella con su cuello y su etiqueta clara."""
    r, k = h * .13, K.liso(col, .10)
    A, C = [], []
    for y, q, e in ((0, 1, k), (.30, 1, K.liso('#e4dac4', .6)), (.52, 1, K.liso('#e4dac4', .6)), (.62, 1, k), (.78, .38, k), (1, .34, k)):
        A.append([f.p(u + r * q * math.sin(2 * PI * i / 5), v + h * y, w + r * q * math.cos(2 * PI * i / 5)) for i in range(6)])
        C.append([e] * 6)
    K.rejilla(B, 'flat', A, C, lambda j, i: (i, j), True)
    B.tri_count += 50
    K.cil(B, f, u, v + h, w, r * .40, h * .05, K.liso(tap, .4), 4, 'v')


def llauna(B, f, u, v, w, r=.045, h=.115, giro=0.0):
    """Lata de hojalata con su etiqueta pintada."""
    a, c, d, e = FERIA.uv('llauna')
    A = [[f.p(u + r * math.sin(giro + 2 * PI * i / 8), y, w + r * math.cos(giro + 2 * PI * i / 8)) for i in range(9)] for y in (v, v + h)]
    K.rejilla(B, 'mp_feria', A, [[(1, 1, 1, 0)] * 9] * 2, lambda j, i: (a + (d - a) * i / 8, c + (e - c) * j), True)
    B.tri_count += 16
    B.poly('flat', [f.p(u + r * math.sin(2 * PI * i / 8), v + h, w + r * math.cos(2 * PI * i / 8)) for i in range(8)], (.42, .43, .43, .35), 'vc')


def safata(B, fr, nom, u, v, w, an, fo, cab=-.85, canto='#b9bcbd'):
    """Bandeja inclinada hacia el que mira: el centro de su borde de abajo y de delante está en (u, v, w)."""
    f = K.sub(fr, u, v, w, cab=cab)
    cel(B, f, nom, -an / 2, an / 2, 0, fo, 0, trozo=.6)
    c = K.liso(canto, .35)
    for x0, x1, y0, y1 in ((-an / 2 - .015, an / 2 + .015, -.015, .0), (-an / 2 - .015, an / 2 + .015, fo, fo + .015), (-an / 2 - .015, -an / 2, 0, fo), (an / 2, an / 2 + .015, 0, fo)):
        K.caja(B, f, x0, x1, y0, y1, -.05, .018, c, 'frltb', trozo=2)
    s, k = math.sin(-cab), math.cos(cab)
    for x in (-an / 2 - .012, an / 2 + .012):                                     # costados: la cuña que la levanta
        q = [fr.p(u + x, v - .02, w), fr.p(u + x, v - .02, w - fo * s), fr.p(u + x, v + fo * k, w - fo * s)]
        for o in (q, q[::-1]):
            B.poly('flat', o, c, 'vc', frame=fr)


def onda(B, fr, u0, u1, v, w, alto, colores, luz=0.0, paso=.30):
    """Faldón de lona en festones de colores alternos."""
    n = max(3, 2 * int(round((u1 - u0) / paso / 2)) + 1)
    e = (u1 - u0) / n
    for i in range(n):
        x, col = u0 + e * i, lona(colores[i % len(colores)], 1, luz)
        q = [(x, v), (x, v - alto * .55), (x + e * .22, v - alto * .92), (x + e * .5, v - alto), (x + e * .78, v - alto * .92), (x + e, v - alto * .55), (x + e, v)]
        B.quad_uv('mp_lona', [fr.p(p, y, w) for p, y in q], [(p, y) for p, y in q], col, 'vc')           # la lona ya se ve por las dos caras


def cable(B, ctx, x0, z0, x1, z1, r, n=9, radio=.013, dy=.012):
    """Manguera eléctrica tirada por el suelo, con sus curvas."""
    L = math.hypot(x1 - x0, z1 - z0)
    if L < .3:
        return
    k, a = (-(z1 - z0) / L, (x1 - x0) / L), r.uniform(.10, .26) * r.choice((-1, 1))
    n = max(4, min(n, int(L / .35) + 2))
    Q = []
    for i in range(n + 1):
        t = i / n
        e = a * math.sin(PI * t) * (1 + .5 * math.sin(7 * t + a * 20)) * min(1, L / 3)
        x, z = x0 + (x1 - x0) * t + k[0] * e, z0 + (z1 - z0) * t + k[1] * e
        Q.append((x, float(ctx.suelo(x, z)) + dy, z))
    B.tube('flat', Q, radio, seg=4, color=GOMA, mode='vc')


def rueda(B, f, u, v, w, r=.33, g=.19, llanta='#a9adae', n=11):
    """Rueda de remolque o de autobús: neumático de canto redondo, llanta hundida y tuercas. El eje va en w; `w` es la cara de fuera (su signo, el lado)."""
    s = 1 if w > 0 else -1
    pf = [(r * .60, -.012, 1), (r * .66, .0, 0), (r * .90, .0, 0), (r, -.03, 0), (r, -g + .03, 0), (r * .92, -g, 0)]
    A, C = [], []
    for q, y, m in pf:
        A.append([f.p(u + s * q * math.sin(2 * PI * i / n), v + q * math.cos(2 * PI * i / n), w + s * y) for i in range(n + 1)])
        C.append([GOMA if not m else (.05, .05, .05, .7)] * (n + 1))
    K.rejilla(B, 'flat', A, C, lambda j, i: (i, j), True)
    c = K.liso(llanta, .55)
    A = [[f.p(u + s * q * math.sin(2 * PI * i / n), v + q * math.cos(2 * PI * i / n), w + s * y) for i in range(n + 1)] for q, y in ((r * .62, -.012), (r * .55, -.055), (r * .28, -.030), (r * .20, .004), (0.0, .006))]       # sombreado suave: a caras parecía una bola de espejos
    K.rejilla(B, 'flat', A[::-1], [[K.oscuro(c, k)] * (n + 1) for k in (1.0, .55, .85, .55, .9)][::-1], lambda j, i: (i, j), True)
    B.tri_count += 2 * n * 9


# ------------------------------------------------------------------------------------------------ el género de cada puesto
def _baldas(B, fr, u, vs, w, D=.30, col=(.8, .68, .54, 1)):
    for v in vs:
        K.caja(B, fr, -u, u, v - .025, v, w, w + D, col, 'ftb', 'mp_madera', trozo=1.4)


def g_dolcos(B, ctx, fr, u, y, w, top, r):
    n = max(2, int(round(2 * u / 1.3)))
    for i in range(n):
        x = -u + 2 * u * (i + .5) / n
        safata(B, fr, 'g_dolcos', x, y + 1.06, w + .02, 2 * u / n - .08, .50, -.95)
    tira(B, fr, 'g_bosses', -u, u, top - 1.02, top - .28, -w + .16)
    _baldas(B, fr, u, (y + .96,), -w + .14, .40)
    for i in range(int(u * 4)):                                                  # tarros de cristal con caramelos
        x = -u + .2 + (2 * u - .4) * i / max(1, int(u * 4) - 1)
        pot(B, fr, x, y + .96, -w + .34, .085, .20, r.choice(VIVO), 7, '#a83a32', .15)
    for x in (-u + .25, u - .25):                                                # piruletas gigantes
        for k in range(3):
            f = K.sub(fr, x + (k - 1) * .13, y + 1.05, w - .36 + .03 * k, lad=(k - 1) * .22)
            K.tubo(B, f, [(0, 0, 0), (0, .34, 0)], .006, (.86, .84, .78, .6), 4)
            K.cil(B, f, 0, .42, -.01, .085, .02, K.liso(VIVO[k * 2 % 6], .25), 9, 'w', tapas=(True, True))


def g_joguines(B, ctx, fr, u, y, w, top, r):
    from . import bazar as Z
    tira(B, fr, 'g_joguines', -u, u, y + 1.02, top - .14, -w + .16)
    for i in range(int(u * 2.2)):                                                # cubo de pelotas, cubos y palas sobre el mostrador
        x = -u + .28 + (2 * u - .56) * i / max(1, int(u * 2.2) - 1)
        if i % 3 == 0:
            for k in range(3):
                Z.pilota(B, fr.p(x + .19 * (k - 1), y + 1.035 + .085, w - .22 - .16 * (k == 1)), .085, r.choice(((Z.ROJO, Z.BLANCO, Z.AZUL, Z.BLANCO), (Z.VERDE, Z.AMARILLO, Z.VERDE, Z.AMARILLO))), r.uniform(0, 6), r.uniform(.2, 1))
        else:
            Z.cubell(B, fr.sub(x, y + 1.035, w - .24), VIVO[(i * 2) % 5], True, ('fira', i))
    for i in range(int(u * 1.6)):                                                # flotadores colgados del toldo
        x = -u + .35 + (2 * u - .7) * (i + .5) / int(u * 1.6)
        Z.flotador(B, fr.sub(x, top - .42, w - .30), .20, .058, (VIVO[i % 5], VIVO[5]), 6, 2, 6)


def g_tombola(B, ctx, fr, u, y, w, top, r):
    tira(B, fr, 'g_premis', -u, u, y + .92, top - .12, -w + .16)
    f = fr.sub(-u * .55, y + 1.035, w - .30)                                     # bombo de las papeletas
    for s in (-1, 1):
        K.caja(B, f, s * .24 - .012, s * .24 + .012, 0, .34, -.05, .05, P.plastico('gris_obra')[1], 'frlkt')
    K.cil(B, f, -.22, .32, 0, .20, .44, K.liso('#c99a38', .35), 12, 'u', tapas=(True, True))
    for k in range(4):
        K.cil(B, f, -.222 + .147 * k, .32, 0, .206, .02, K.liso('#8a4438', .4), 12, 'u')
    K.tubo(B, f, [(.23, .32, 0), (.32, .32, 0), (.32, .20, .06), (.40, .20, .06)], .010, K.ACERO, 5)
    for i in range(int(u * 2)):                                                  # peluches grandes en el mostrador
        x = -u * .15 + (u * 1.05) * i / max(1, int(u * 2) - 1)
        oso(B, K.sub(fr, x, y + 1.035, w - .30, yaw=r.uniform(-.3, .3)), r.uniform(.36, .46), PELUCHE[(i * 3 + 1) % 8], VIVO[i % 5])
    cel(B, fr, 'preu_2', -u + .06, -u + .39, y + 1.08, y + 1.32, w - .02)


def _estanteria_osos(B, fr, u0, u1, v0, v1, w):
    """Todas las baldas a la misma escala: la celda guarda su proporción y la última se recorta."""
    m = FERIA.medida('g_peluix')
    a, u = m[0] * (v1 - v0) / m[1], u0
    while u < u1 - .02:
        t = min(1.0, (u1 - u) / a)
        cel(B, fr, 'g_peluix', u, u + a * t, v0, v1, w, parte=(0, 0, t, 1))
        u += a


def g_tir(B, ctx, fr, u, y, w, top, r):
    _estanteria_osos(B, fr, -u, -u * .36, y + .95, top - .10, -w + .16)
    _estanteria_osos(B, fr, u * .36, u, y + .95, top - .10, -w + .16)
    K.caja(B, fr, -u * .36, u * .36, y + .95, top - .10, -w + .14, -w + .20, P.tabla('marino')[1], 'flr', 'mp_tabla')
    m = max(2, int(u * .72 / .42))
    for i in range(m):
        for j in range(2):
            x, v = -u * .36 + u * .72 * (i + .5) / m, y + 1.24 + .42 * j
            cel(B, fr, 'diana', x - .17, x + .17, v - .17, v + .17, -w + .206)
    for j, v in enumerate((y + 1.04, y + 1.46)):                                  # carriles con sus palillos y sus bolas
        K.caja(B, fr, -u * .36, u * .36, v - .012, v, -w + .20, -w + .27, K.ACERO, 'ft')
        for i in range(m * 3):
            K.caja(B, fr, -u * .35 + u * .70 * (i + .5) / (m * 3) - .008, -u * .35 + u * .70 * (i + .5) / (m * 3) + .008, v, v + .07, -w + .22, -w + .235, K.liso(VIVO[(i + j) % 6], .6), 'ft')
    for i in range(max(2, int(u * 1.3))):                                        # escopetas de balines sobre su cojín
        x = -u + .5 + (2 * u - 1.0) * i / max(1, int(u * 1.3) - 1)
        f = K.sub(fr, x, y + 1.05, w - .26, yaw=r.uniform(-.25, .25) + PI / 2)
        K.caja(B, f, -.10, .10, -.015, .02, -.06, .06, K.liso('#6d2f2f', .9), 'frlkt')
        K.tubo(B, f, [(-.14, .055, 0), (.55, .062, 0)], .011, (.05, .05, .055, .3), 6)
        K.caja(B, f, -.22, .12, .015, .055, -.018, .018, (.22, .11, .055, .5), 'frlktb')
        q = [(-.56, -.045), (-.24, .014), (-.20, .050), (-.56, .042)]
        for s in (1, -1):
            B.poly('flat', [f.p(p, v, .018 * s) for p, v in q[::s]], (.12, .055, .028, .4), 'vc')
        B.poly('flat', [f.p(p, v, e) for p, v, e in ((-.56, .042, -.018), (-.56, .042, .018), (-.20, .050, .018), (-.20, .050, -.018))], (.14, .065, .032, .4), 'vc')
        K.caja(B, f, -.575, -.56, -.047, .044, -.019, .019, (.03, .03, .032, .7), 'frlktb')
    cel(B, fr, 'preu_0', u - .42, u - .09, y + 1.08, y + 1.32, w - .02)


def g_llaunes(B, ctx, fr, u, y, w, top, r):
    _estanteria_osos(B, fr, -u, u, y + 1.42, top - .08, -w + .16)
    K.caja(B, fr, -u, u, y + .4, y + .86, -w + .14, -w + .62, P.tabla('crema_feria')[1], 'ft', 'mp_tabla')
    K.caja(B, fr, -u, u, y + .86, y + 1.42, -w + .14, -w + .16, P.tabla('verde_feria')[1], 'f', 'mp_tabla')
    n = max(2, int(u / .75))
    for i in range(n):
        x0 = -u + 2 * u * (i + .5) / n
        for j in range(4):
            for k in range(4 - j):
                if i == n - 1 and j > 1:                                          # la última pirámide ya está medio tumbada
                    continue
                llauna(B, fr, x0 + (k - (3 - j) / 2) * .098, y + .86 + .116 * j, -w + .40, giro=r.uniform(0, 6))
    for k in range(3):
        f = K.sub(fr, u - .5 + .15 * k, y + .905, -w + .52, lad=PI / 2, yaw=r.uniform(0, 3))
        llauna(B, f, 0, -.05, 0)
    from . import bazar as Z
    for i in range(3):                                                           # cestos de pelotas de trapo
        x = -u + .45 + (2 * u - .9) * i / 2
        K.cil(B, fr, x, y + 1.035, w - .26, .13, .10, (.42, .28, .15, .9), 9, 'v', rt=.155, tapas=(False, False))
        for k in range(5):
            bulto(B, fr, (x + .07 * math.cos(k * 1.26), y + 1.15 + .02 * (k % 2), w - .26 + .07 * math.sin(k * 1.26)), (.045,) * 3, VIVO[k], n=6, m=3)
    cel(B, fr, 'preu_0', -.17, .16, y + 1.08, y + 1.32, w - .02)


def g_globus(B, ctx, fr, u, y, w, top, r):
    tira(B, fr, 'g_globus', -u, u * .30, y + .80, top - .30, -w + .18)
    _estanteria_osos(B, fr, u * .32, u, y + .95, top - .10, -w + .16)
    for i in range(int(u * 1.5)):
        x = -u * .8 + 1.6 * u * i / max(1, int(u * 1.5) - 1)
        K.caja(B, fr, x - .11, x + .11, y + 1.035, y + 1.075, w - .32, w - .16, P.plastico('plastico_rojo')[1], 'frlt')
        for k in range(4):                                                       # dardos
            f = K.sub(fr, x - .07 + .045 * k, y + 1.085, w - .24, yaw=r.uniform(-.3, .3))
            K.caja(B, f, -.004, .004, 0, .008, -.07, .05, (.5, .5, .5, .3), 'lrt')
            K.caja(B, f, -.013, .013, 0, .014, -.085, -.045, K.liso(VIVO[(k + i) % 5], .5), 'lrt')
    for i in range(int(u * 1.2)):
        oso(B, K.sub(fr, u * .3 + .3 + i * .42, y + 1.035, w - .28, yaw=r.uniform(-.4, .4)), .34, PELUCHE[(i * 5 + 4) % 8], VIVO[(i + 2) % 5])


def g_anecs(B, ctx, fr, u, y, w, top, r):
    _estanteria_osos(B, fr, -u, u, y + 1.0, top - .10, -w + .16)
    v = y + .99                                                                  # el canal, a ras del mostrador, con su agua
    f = K.sub(fr, 0, v, w - .06, cab=-PI / 2)
    tira(B, f, 'g_anecs', -u, u, 0, .62, 0)
    for w0 in (w - .07, w - .70):
        K.caja(B, fr, -u, u, v - .12, v + .045, w0, w0 + .03, P.plastico('plastico_azul')[1], 'fkt')
    for i in range(int(u * 5)):
        x, z, c = -u + .15 + (2 * u - .3) * (i + r.uniform(.1, .9)) / int(u * 5), w - .38 + r.uniform(-.20, .20), ('#d9a92e', '#d9a92e', '#c9612c', '#c08497')[i % 4]
        g = K.sub(fr, x, v + .03, z, yaw=r.uniform(0, 6.28))
        bulto(B, g, (0, .02, 0), (.045, .038, .065), c, .3, 6, 3)
        bulto(B, g, (0, .080, .038), (.030, .030, .030), c, .3, 5, 2)
        K.caja(B, g, -.013, .013, .070, .080, .062, .088, K.liso('#b8501f', .4), 'frltb')
        K.tubo(B, g, [(0, .105, .038), (0, .135, .038)], .004, K.ACERO, 3)
    for i in range(int(u * 1.5)):                                                # cañas apoyadas
        x = -u + .4 + (2 * u - .8) * i / max(1, int(u * 1.5) - 1)
        K.tubo(B, fr, [(x, v + .05, w + .02), (x + .10, v + .50, w - .72)], .008, (.62, .48, .26, .7), 4)


def _nevera_begudes(B, ctx, fr, x, y, w):
    """Armario de bebidas con el frente de vidrio: visto desde el mostrador, un rectángulo de latas encendido."""
    f = fr.sub(x, y, w)
    K.caja(B, f, -.34, .34, 0, 1.98, 0, .55, P.plastico('plastico_blanco')[1], 'flrt')
    K.rotulo(B, 'nevera_capcal', f, 0, 1.86, .552, .62, .18, .35 if ctx.noche else 0, dorso=False)
    K.caja(B, f, -.29, .29, .10, 1.74, .50, .552, (.03, .035, .04, .3), 'f')
    for j in range(5):
        K.genero(B, 'llaunes' if j % 2 else 'ampolles', f, 0, .28 + .33 * j, .556, .56, .24 if j % 2 else .28, tinte=(1.0, 1.0, 1.0))
        K.caja(B, f, -.29, .29, .115 + .33 * j, .13 + .33 * j, .555, .575, K.ACERO, 'ft')


def g_begudes(B, ctx, fr, u, y, w, top, r):
    n = 1 if u < 2.5 else 2
    for k in range(n):
        _nevera_begudes(B, ctx, fr, (-u + .42) if k == 0 else (u - .42), y, -w + .15)
    x1 = u if n == 1 else u - .84
    vs = [y + 1.12, y + 1.52, y + 1.92]
    _baldas(B, fr.sub((-u + .84 + x1) / 2, 0, 0), (x1 + u - .84) / 2, vs, -w + .14, .24)
    a0, a1 = -u + .90, x1 - .04
    for j, v in enumerate(vs):                                                   # hileras de botellas y latas del atlas del bazar, con alguna suelta delante
        nom, alto = ('ampolles', 'llaunes', 'ampolles')[j], (.30, .21, .30)[j]
        m = max(1, int(round((a1 - a0) / (3.0 * alto))))
        for i in range(m):
            K.genero(B, nom, fr, a0 + (a1 - a0) * (i + .5) / m, v + alto / 2, -w + .25, (a1 - a0) / m - .02, alto, .3)
    for i in range(4 if u < 2.5 else 8):
        ampolla(B, fr, a0 + (a1 - a0) * (i + r.uniform(.2, .8)) / (4 if u < 2.5 else 8), vs[i % 2], -w + .33, r.uniform(.27, .32), ('#1f4a2c', '#5a2c12', '#d9d2bc', '#7c1c18', '#1d3f5c')[i % 5], VIVO[i % 5])
    f = fr.sub(u * .30, y + 1.035, w - .34)                                       # grifo de cerveza
    K.cil(B, f, -.16, .27, 0, .045, .32, K.ACERO, 9, 'u', tapas=(True, True))
    for x in (-.10, .10):
        K.cil(B, f, x, 0, 0, .030, .27, K.ACERO, 8, 'v')
        K.tubo(B, f, [(x, .27, .045), (x, .27, .10), (x, .22, .11)], .010, K.ACERO, 5)
        K.caja(B, f, x - .014, x + .014, .30, .44, .015, .045, K.liso(('#a83a32', '#c99a38')[x > 0], .35), 'frlkt')
    K.caja(B, f, -.22, .22, 0, .02, .04, .20, (.30, .31, .32, .35), 'frlt')
    for i in range(7):                                                           # vasos en pila y botellas
        x = -u * .85 + .16 * i
        if i % 2:
            ampolla(B, fr, x, y + 1.035, w - .30, .27, ('#1f4a2c', '#5a2c12')[i % 4 // 2])
        else:
            K.cil(B, fr, x, y + 1.035, w - .24, .036, .22 + .04 * (i % 3), (.80, .82, .82, .25), 7, 'v', rt=.040)
    cel(B, fr, 'cartes', u - .62, u - .12, y + 1.16, y + 1.86, w - .44, luz=.10 if ctx.noche else 0)
    K.caja(B, fr, u - .63, u - .11, y + 1.15, y + 1.87, w - .462, w - .443, P.tabla('marino')[1], 'krltb', 'mp_tabla')       # por detrás, tablero


def _cuina(B, ctx, fr, u, y, w, top, r, que, carta='carta_b'):
    """Puesto de comida: azulejo, campana, plancha, vitrina de bandejas y salsas."""
    K.lamina(B, 'mp_azulejo', fr, -u, u, y + .90, top - .06, -w + .15, P.azulejo('#d9d6c8')[1], None, 'vc', .9)
    K.caja(B, fr, -u, u, y + .05, y + .92, -w + .14, -w + .72, P.chapa('aluminio')[1], 'ft', 'mp_chapa', trozo=1.2)
    x0, x1 = -u * .62, u * .10                                                   # campana de humos
    q0 = [(x0, top - .75, -w + .15), (x1, top - .75, -w + .15), (x1, top - .75, -w + .80), (x0, top - .75, -w + .80)]
    q1 = [(x0 + .18, top - .32, -w + .15), (x1 - .18, top - .32, -w + .15), (x1 - .18, top - .32, -w + .46), (x0 + .18, top - .32, -w + .46)]
    m, c = P.chapa('aluminio', .92)
    K.caja(B, fr, x0, x1, top - .82, top - .75, -w + .15, -w + .80, c, 'frlb', m)
    for i, k in ((3, 2), (2, 1), (0, 3)):
        B.poly(m, [fr.p(*q0[i]), fr.p(*q0[k]), fr.p(*q1[k]), fr.p(*q1[i])], c, 'vc', frame=fr)
    K.caja(B, fr, (x0 + x1) / 2 - .14, (x0 + x1) / 2 + .14, top - .33, top - .03, -w + .15, -w + .42, c, 'frl', m)
    K.caja(B, fr, x0 + .10, x0 + .62, y + .92, y + 1.05, -w + .20, -w + .66, (.10, .10, .105, .35), 'frlt')              # plancha y freidora
    K.caja(B, fr, x0 + .74, x1 - .10, y + .92, y + 1.12, -w + .20, -w + .66, K.ACERO, 'frl')
    K.caja(B, fr, x0 + .76, x1 - .12, y + 1.04, y + 1.06, -w + .22, -w + .64, (.34, .17, .035, .12), 't')
    for k in range(2):
        g = fr.sub(x0 + .90 + .26 * k, y + 1.10, -w + .42)
        K.tubo(B, g, [(0, 0, .10), (0, .05, .36)], .008, K.ACERO, 4)
    n = max(2, int(round(2 * u / 1.0)))
    for i in range(n):
        safata(B, fr, 'g_' + (que if i % 3 != 2 else ('gofres', 'xurros', 'entrepans')[(i + len(que)) % 3]), -u + 2 * u * (i + .5) / n, y + 1.06, w - .10, 2 * u / n - .12, .42, -1.05)
    for x in np.arange(-u + .02, u, 2 * u / max(1, int(u))):                      # vidrio de la vitrina, sostenido por perfiles
        K.caja(B, fr, x, x + .018, y + 1.03, y + 1.40, w - .07, w - .05, K.ACERO, 'frl')
    K.caja(B, fr, -u, u, y + 1.39, y + 1.41, w - .30, w - .05, K.ACERO, 'ftb')
    for i in range(6):                                                           # botes de salsa y servilletas encima
        pot(B, fr, u - .28 - .085 * i, y + 1.41, w - .18, .028, .15, ('#8e1f18', '#c99a2c', '#e4dac4')[i % 3], 6, ('#8e1f18', '#c99a2c', '#e4dac4')[i % 3])
    for i in range(4):                                                           # cucuruchos de papel en pila
        K.cil(B, fr, -u + .22 + .12 * i, y + 1.41, w - .18, .034, .16 + .03 * (i % 2), (.80, .74, .62, .9), 7, 'v', rt=.046)
    cel(B, fr, carta, u - .60, u - .16, top - .92, top - .30, -w + .165, luz=.12 if ctx.noche else 0)
    cel(B, fr, 'cartes', u - 1.12, u - .68, top - .92, top - .30, -w + .165, luz=.12 if ctx.noche else 0)


def g_gofres(B, ctx, fr, u, y, w, top, r):
    _cuina(B, ctx, fr, u, y, w, top, r, 'gofres')


def g_entrepans(B, ctx, fr, u, y, w, top, r):
    _cuina(B, ctx, fr, u, y, w, top, r, 'entrepans', 'cartes')


def g_xurros(B, ctx, fr, u, y, w, top, r):
    _cuina(B, ctx, fr, u, y, w, top, r, 'xurros')


def g_bijuteria(B, ctx, fr, u, y, w, top, r):
    from . import bazar as Z
    n = max(2, int(round(2 * u / 1.1)))
    tira(B, fr, 'g_bijuteria', -u, u, top - .92, top - .22, -w + .16)
    for i in range(n):
        x = -u + 2 * u * (i + .5) / n
        if i % 3 == 1:
            for k, nom in enumerate(('ulleres', 'polseres')):
                K.genero(B, nom, K.sub(fr, x - .24 + .48 * k, y + 1.06, w - .10, cab=-.60), 0, .26, 0, .40, .52)
        else:
            safata(B, fr, 'g_bijuteria', x, y + 1.06, w + .02, 2 * u / n - .10, .52, -.95, '#3b2a20')
    _baldas(B, fr, u, (y + 1.0,), -w + .14, .36)
    for i in range(int(u * 2.4)):
        x = -u + .3 + (2 * u - .6) * i / max(1, int(u * 2.4) - 1)
        Z.barret(B, K.sub(fr, x, y + 1.012, -w + .34, yaw=r.uniform(0, 6)), .165, .08, r.choice((Z.AZUL, Z.ROJO, '#2a2a2c')), ('fira', i))
    for i in range(int(u * 3)):                                                  # pañuelos colgados del travesaño
        x = -u + .25 + (2 * u - .5) * i / max(1, int(u * 3) - 1)
        K.caja(B, fr, x - .06, x + .06, top - .62 - .06 * (i % 3), top - .14, w - .22, w - .205, lona(VIVO[(i * 2) % 6]), 'fk', 'mp_lona')


GEN = dict(dolcos=g_dolcos, joguines=g_joguines, tir=g_tir, begudes=g_begudes, tombola=g_tombola, gofres=g_gofres, anecs=g_anecs, bijuteria=g_bijuteria, llaunes=g_llaunes, entrepans=g_entrepans, globus=g_globus, xurros=g_xurros)


# ------------------------------------------------------------------------------------------------ puestos
def _espalda(B, ctx, fr, u, w, y, top, c, r, k):
    """Lo de detrás del puesto: puerta con su tirador, cuadro eléctrico con el cable, rejilla y pegatinas."""
    t = K.sub(fr, 0, 0, -w, yaw=PI)                                              # marco de la trasera: u al revés, w hacia atrás
    x = (-1 if k % 2 else 1) * (u - .85)
    m, col = P.tabla(c, .82)
    K.caja(B, t, x - .42, x + .42, y + .06, y + 1.98, .022, .050, col, 'flrt', m, trozo=1.1)
    for a0, a1, v0, v1 in ((x - .49, x - .42, y + .02, y + 2.05), (x + .42, x + .49, y + .02, y + 2.05), (x - .42, x + .42, y + 1.98, y + 2.05)):
        K.caja(B, t, a0, a1, v0, v1, .02, .065, P.tabla('crema_feria')[1], 'flrtb', 'mp_tabla', trozo=2.2)
    for v in (y + .42, y + 1.62):
        K.caja(B, t, x - .40, x + .40, v - .05, v + .05, .05, .070, P.tabla(c, .70)[1], 'ftb', 'mp_tabla')
        K.caja(B, t, x - .44, x - .22, v - .018, v + .018, .070, .076, (.10, .10, .105, .5), 'ftb')
    K.caja(B, t, x + .30, x + .36, y + .98, y + 1.12, .050, .085, (.42, .43, .44, .35), 'frltb')
    K.caja(B, t, x - .52, x + .52, d_esc(y), y + .02, .02, .34, (.60, .48, .36, 1), 'frlt', 'mp_madera')              # escalón de tabla
    q = -x * .55
    K.caja(B, t, q - .19, q + .19, y + 1.22, y + 1.74, .02, .16, P.plastico('gris_furgon', .5)[1], 'frltb')           # cuadro eléctrico
    K.caja(B, t, q - .15, q + .15, y + 1.27, y + 1.69, .16, .168, P.plastico('gris_furgon', .45, .85)[1], 'frltb')
    K.caja(B, t, q - .03, q + .03, y + 1.44, y + 1.52, .168, .172, (.75, .52, .05, .5), 'f')
    K.tubo(B, t, [(q, y + 1.24, .09), (q + .02, y + .7, .07), (q + .05, y + .2, .10), (q + .16, .13, .22), (q + .55, .13, .40)], .013, GOMA, 5)
    K.tubo(B, t, [(q + .10, y + 1.73, .08), (q + .10, top - .08, .06)], .012, (.32, .33, .34, .6), 5)
    if u > 2.5:
        q2 = -x * 1.02
        K.caja(B, t, q2 - .30, q2 + .30, y + 1.62, y + 1.98, .012, .05, P.plastico('gris_obra')[1], 'frltb')           # rejilla de ventilación
        for j in range(5):
            K.caja(B, t, q2 - .26, q2 + .26, y + 1.655 + .062 * j, y + 1.68 + .062 * j, .05, .058, (.05, .05, .055, .6), 'f')
        if k % 3 != 1:
            K.calca(B, ('revetlla', 'havaneres', 'correfoc')[k % 3], t, q2, y + 1.10, .026)


def d_esc(y):
    return max(.10, y - .16)


def puesto(B, ctx, fr, d, L, h, f, a, i, color):
    """Caseta de feria de tabla o de chapa, con su mostrador pintado, el toldo de rayas, el letrero encendido y su género. Una de cada tres está cerrada."""
    k = ctx.puestos = getattr(ctx, 'puestos', -1) + 1
    abierta = i % 3 != 2
    if abierta:
        ctx.abiertos = getattr(ctx, 'abiertos', -1) + 1
    gen = GENEROS[(ctx.abiertos * 5 + (3 if L > 5 else 0)) % 12] if abierta else GENEROS[(k * 5 + 1) % 12]
    r = b.azar('puesto', k)
    c1, c2, crema = CALLE.get(color, color), SEGUNDO[k % 4], 'crema_feria'
    if c2 == c1:
        c2 = 'amarillo_feria'
    u, w, y = L / 2, f / 2, d + .10
    top = y + h - d - .35
    de_chapa = k % 5 in (1, 2, 4)
    pared = P.chapa(c1) if de_chapa else P.tabla(c1)
    dentro = P.tabla(crema, .92)
    noche = ctx.noche
    # zócalo y paredes
    K.caja(B, fr, -u + .06, u - .06, 0, y + .02, -w + .06, w - .06, P.tabla('#4a4238')[1], 'frlk', 'mp_tabla', trozo=1.3)
    if de_chapa:
        B.box_frame(pared[0], fr, -u + .02, u - .02, y, top, -w + .02, w - .02, pared[1], 'lm', 'rlk')
    else:                                                                        # la tabla, por vértice: una malla menos en todo el mapa
        K.caja(B, fr, -u + .02, u - .02, y, top, -w + .02, -w + .03, pared[1], 'k', pared[0], trozo=.9)
        for x, q in ((-u + .02, 'l'), (u - .02, 'r')):
            g = K.sub(fr, x, 0, 0, yaw=PI / 2 if q == 'r' else -PI / 2)
            K.caja(B, g, -w + .02, w - .02, y, top, -.01, 0, pared[1], 'f', pared[0], trozo=.9)
    e = .016
    esq = P.chapa(crema) if not de_chapa else P.chapa('aluminio')
    for su in (-1, 1):
        for sw in (-1, 1):
            K.caja(B, fr, su * (u - .035) - .04, su * (u - .035) + .04, y - .01, top, sw * (w - .035) - .04, sw * (w - .035) + .04, esq[1], 'frlk', esq[0], trozo=2.5)
        s0, s1 = (u - .02, u - .02 + e) if su > 0 else (-u + .02 - e, -u + .02)
        for v0, v1 in ((y, y + .11), (y + .98, y + 1.05), (top - .10, top)):
            K.caja(B, fr, s0, s1, v0, v1, -w + .07, w - .07, esq[1], 'ltb' if su < 0 else 'rtb', esq[0], trozo=2.5)
        if de_chapa:
            for q in (-.38, .38):
                K.caja(B, fr, s0, s1, y + .11, top - .10, q - .02, q + .02, esq[1], ('l' if su < 0 else 'r') + 'fk', esq[0], trozo=2.5)
    for v0, v1 in ((y, y + .11), (top - .10, top)):
        K.caja(B, fr, -u + .07, u - .07, v0, v1, -w + .02 - e, -w + .02, esq[1], 'ktb', esq[0], trozo=2.5)
    if de_chapa:
        n = int(L / 1.0)
        for j in range(1, n):
            x = -u + L * j / n
            K.caja(B, fr, x - .02, x + .02, y + .11, top - .10, -w + .02 - e, -w + .02, esq[1], 'klr', esq[0], trozo=2.5)
    _espalda(B, ctx, fr, u, w, y, top, c2 if c2 != 'crema_feria' else 'gris_furgon', r, k)
    # tejado, con su canto pintado
    m, c = P.ondulada('gris_obra')
    B.box_frame(m, fr, -u - .06, u + .06, top + .10, top + .13, -w - .08, w + .06, c, 'lm', 't')
    K.caja(B, fr, -u - .06, u + .06, top, top + .13, -w - .08, w + .06, P.tabla(c2)[1], 'frlk', 'mp_tabla', trozo=2.5)
    K.caja(B, fr, -u - .06, u + .06, top, top + .001, -w - .08, w + .06, P.tabla('#6b5d4c')[1], 'b', 'mp_tabla', trozo=2.0)
    K.caja(B, fr, -u - .075, u + .075, top + .095, top + .13, w + .06, w + .075, P.tabla(crema)[1], 'ftb', 'mp_tabla', trozo=2.5)
    # mostrador: cuarterones pintados, listones y tapa de madera
    n = max(2, int(round(L / 1.5)))
    K.caja(B, fr, -u, u, y, y + .13, w - .03, w - .005, P.tabla('#4a3a30')[1], 'ft', 'mp_tabla', trozo=2.5)
    K.caja(B, fr, -u + .07, u - .07, y + .13, y + .97, w - .06, w - .035, P.tabla(c2)[1], 'f', 'mp_tabla', trozo=2.5)
    tono = ('plafo_0', 'plafo_1', 'plafo_2', 'plafo_3')[{'rojo_feria': 1, 'azul_feria': 1, 'verde_feria': 3, 'amarillo_feria': 0}.get(c1, 2) if k % 2 else (k // 2) % 4]
    for j in range(n):
        x0, x1 = -u + .08 + (L - .16) * j / n, -u + .08 + (L - .16) * (j + 1) / n
        cel(B, fr, tono, x0 + .012, x1 - .012, y + .17, y + .93, w - .028, trozo=.8)
        K.caja(B, fr, x0 - .02, x0 + .02, y + .13, y + .97, w - .035, w - .006, P.tabla(crema)[1], 'frl', 'mp_tabla')
    K.bloque(B, 'mp_madera', fr, -u - .04, u + .04, y + .985, y + 1.035, w - .55, w + .10, .014, (.86, .72, .56, 1), 'u', 1, trozo=2.5)
    # letrero con bombillas
    lw, lh = min(L * .84, 4.7), min(L * .84, 4.7) / 6.1
    v0 = top + .17
    K.caja(B, fr, -lw / 2 - .04, lw / 2 + .04, v0 - .04, v0 + lh + .04, w - .26, w - .20, P.tabla(c2, .8)[1], 'frlktb', 'mp_tabla', trozo=1.2)
    cel(B, fr, 'l_' + gen, -lw / 2, lw / 2, v0, v0 + lh, w - .194, luz=(.20 if abierta else .0) if noche else 0, trozo=.8)
    for s in (-lw * .36, lw * .36):
        K.tubo(B, fr, [(s, v0 + lh * .8, w - .27), (s, top + .13, w - .85)], .016, (.30, .31, .32, .5), 4)
        K.caja(B, fr, s - .03, s + .03, top + .13, v0, w - .26, w - .20, (.30, .31, .32, .5), 'frlk')
    if abierta:
        nb = int(lw * 2.2)
        bombillas(B, ctx, fr, -lw / 2, lw / 2, v0 + lh + .075, w - .22, nb, .42)
        if L > 5:
            bombillas(B, ctx, fr, -lw / 2, lw / 2, v0 - .07, w - .18, nb, .42)
        # dentro: paredes, techo y suelo de tabla
        m, c = dentro
        K.caja(B, fr, -u + .10, u - .10, y + .02, top - .02, -w + .12, -w + .14, c, 'f', m, trozo=.95)
        for s, x in (('r', -u + .10), ('l', u - .10)):
            K.caja(B, fr, x - .001, x + .001, y + .90, top - .02, -w + .12, w - .07, c, s, m, trozo=.8)
        K.caja(B, fr, -u + .10, u - .10, top - .03, top - .02, -w + .12, w - .05, K.oscuro(c, .8), 'b', m, trozo=2.5)
        K.caja(B, fr, -u + .10, u - .10, top - .12, top, w - .07, w - .03, esq[1], 'fkb', esq[0], trozo=2.5)
        GEN[gen](B, ctx, fr, u - .16, y, w, top, r)
        luz = .16 if noche else 0.0
        col = (c1, crema)
        q = [fr.p(-u - .06, top - .44, w + .95), fr.p(u + .06, top - .44, w + .95), fr.p(u + .06, top - .03, w + .03), fr.p(-u - .06, top - .03, w + .03)]
        q = np.asarray(q, float)                                                 # dos telas con 12 mm entre ellas: si van en el mismo plano, se pelean la luz de encima y la de debajo
        n_ = np.cross(q[1] - q[0], q[3] - q[0])
        P.rayas(B, q, col, .25, luz, 1.2, 'vc')
        P.rayas(B, (q - n_ / np.linalg.norm(n_) * .012)[[1, 0, 3, 2]], col, .25, luz, 1.2, 'vc')
        onda(B, fr, -u - .06, u + .06, top - .44, w + .95, .22, col, luz * .6)
        for s in (-1, 1):                                                        # los costados del toldo, los brazos y la barra de delante
            t = [(top - .03, w + .03), (top - .44, w + .95), (top - .44, w + .03)]
            q = [fr.p(s * (u + .06), v, z) for v, z in t]
            for o in (q, q[::-1]):
                B.poly('mp_lona', o, lona(c1, 1, luz), 'vc', frame=fr)
            K.tubo(B, fr, [(s * (u - .03), top - .82, w + .01), (s * (u + .03), top - .45, w + .92)], .014, K.ACERO, 5)
        K.tubo(B, fr, [(-u - .06, top - .445, w + .94), (u + .06, top - .445, w + .94)], .016, K.ACERO, 5)
        bombillas(B, ctx, fr, -u, u, top - .52, w + .86, int(L * 1.6), .34, .038)
        if noche:
            import fotometria as F
            for x in ((-.25 * L, .25 * L) if L > 5 else (0.0,)):
                K.caja(B, fr, x - .62, x + .62, top - .075, top - .045, .02, .08, (1.0, .86, .62, .13), 'frlkb', 'emit', 'nb', 2)
                F.interior(ctx, tuple(fr.p(x, top - .34, .30)), 'bar', (900 + 260 * L) / (2 if L > 5 else 1) * 1.1, 2700)
    else:
        n = 4 if L < 5 else 7                                                    # postigos de tabla con su travesaño, su candado y algún cartel
        m, c = P.tabla(c1 if c2 == 'crema_feria' else c2, .95)
        for j in range(n):
            x0, x1 = -u + .08 + (L - .16) * j / n, -u + .08 + (L - .16) * (j + 1) / n
            K.caja(B, fr, x0 + .008, x1 - .008, y + 1.035, top - .01, w - .07, w - .045, c, 'flr', m, trozo=1.0)
            for v in (y + 1.16, top - .16):
                K.caja(B, fr, x0 + .05, x1 - .05, v - .045, v + .045, w - .045, w - .022, K.oscuro(c, .82), 'ftblr', m)
            for v in (y + 1.16, top - .16):
                K.caja(B, fr, x0 - .06, x0 + .10, v - .016, v + .016, w - .022, w - .014, (.09, .09, .095, .5), 'ftb')
        K.caja(B, fr, -u + .10, u - .10, y + 1.52, y + 1.57, w - .045, w - .012, (.24, .25, .26, .45), 'ftb')
        for x in (-u * .5, u * .5):
            K.caja(B, fr, x - .035, x + .035, y + 1.45, y + 1.53, w - .012, w + .012, (.55, .43, .16, .35), 'frltb')
        K.calca(B, ('revetlla', 'havaneres', 'correfoc')[k % 3], fr, -u + (L - .16) / n * .5 + .08, y + 1.32 + .26, w - .010, .40)
        K.cil(B, fr, -u + .02, top - .085, w + .045, .062, L - .04, lona(c1, .9), 8, 'u', 'mp_lona', tapas=(True, True))        # toldo enrollado
        for x in (-u * .8, 0, u * .8):
            K.caja(B, fr, x - .015, x + .015, top - .16, top - .01, w - .02, w + .115, (.12, .12, .125, .6), 'flrb')


# ------------------------------------------------------------------------------------------------ remolques de comida
def remolque(B, ctx, fr, d, L, h, f, a, i):
    """Remolque de churros y bocadillos: caja de cantos redondos sobre dos ejes, trampilla levantada, cocina de verdad dentro, lanza con sus bombonas."""
    k = ctx.remolques = getattr(ctx, 'remolques', -1) + 1
    r = b.azar('remolque', k)
    gen, c1, c2 = (('xurros', 'amarillo_feria', 'granate'), ('gofres', 'crema_feria', 'rojo_feria'), ('entrepans', '#a05f3e', 'crema_feria'), ('begudes', 'azul_feria', 'crema_feria'))[(1, 0, 3, 2, 0, 1)[k % 6]]
    u, w, y = L / 2, f / 2, d + .42
    top = d + h - .08
    m, col = P.chapa(c1)
    alu, claro = P.chapa('aluminio'), P.chapa('crema_feria')
    R = .20
    x0, x1, v0, v1 = -u + .75, u - .75, y + .80, top - .34                         # hueco de la trampilla
    # carrocería: perfil redondeado que corre a lo largo; el frente se abre entre x0 y x1
    arco = [(top - R + R * math.sin(t), R * math.cos(t)) for t in np.linspace(0, PI / 2, 5)]
    pf = [(y, w)] + [(v, w - R + c) for v, c in arco] + [(v, -w + R - c) for v, c in arco[::-1]] + [(y, -w)]
    s = [0.0]
    for p, q in zip(pf, pf[1:]):
        s.append(s[-1] + math.dist(p, q))
    for j, ((v_a, w_a), (v_b, w_b)) in enumerate(zip(pf, pf[1:])):
        if j == 0:                                                               # el costado de la trampilla va aparte
            continue
        q = [fr.p(-u, v_b, w_b), fr.p(-u, v_a, w_a), fr.p(u, v_a, w_a), fr.p(u, v_b, w_b)]
        B.quad_uv(m, q, [(-u, s[j + 1]), (-u, s[j]), (u, s[j]), (u, s[j + 1])], col if j not in (5, 6) else claro[1], 'lm')
    vt = pf[1][0]
    for a0, a1, b0, b1 in ((-u, x0, y, vt), (x1, u, y, vt), (x0, x1, y, v0), (x0, x1, v1, vt)):
        B.box_frame(m, fr, a0, a1, b0, b1, w - .02, w, col, 'lm', 'f')
    for x, o in ((u, 1), (-u, -1)):
        q = [fr.p(x, v, z) for v, z in pf]
        B.poly(m, q[::-1] if o > 0 else q, col, 'lm', frame=fr)
    for z, o in ((w, 'f'), (-w, 'k')):                                           # franja de abajo, molduras y juntas de los paneles
        z0, z1 = (z, z + .008) if z > 0 else (z - .008, z)
        K.caja(B, fr, -u, u, y + .10, y + .34, z0, z1, P.chapa(c2)[1], o + 'tb', 'mp_chapa', trozo=1.4)
        z0, z1 = (z, z + .02) if z > 0 else (z - .02, z)
        for v in (y, y + .34):
            K.caja(B, fr, -u - .01, u + .01, v - .02, v + .02, z0, z1, alu[1], o + 'tb', alu[0], trozo=1.6)
    for q in range(1, 5):
        x = -u + L * q / 5
        K.caja(B, fr, x - .015, x + .015, y + .34, vt, -w - .008, -w, alu[1], 'klr', alu[0], trozo=1.2)
    for x in (-u, u):
        for z in (-w, w):
            K.caja(B, fr, x - .018, x + .018, y - .02, vt, z - .018, z + .018, alu[1], 'frlk', alu[0], trozo=1.2)
    for x, o in ((u, 1), (-u, -1)):                                              # los testeros: franja, junta en la vuelta del techo y sus piezas
        g = K.sub(fr, x, 0, 0, yaw=PI / 2 * o)
        K.caja(B, g, -w + .02, w - .02, y + .10, y + .34, 0, .008, P.chapa(c2)[1], 'ftb', 'mp_chapa', trozo=1.4)
        for v in (y, y + .34, vt - .02):
            K.caja(B, g, -w, w, v - .02, v + .02, 0, .02, alu[1], 'ftb', alu[0], trozo=1.6)
        if o < 0:                                                                # la puerta del que despacha, con su ventanuco y su escalón
            K.caja(B, g, -.40, .40, y + .04, vt - .10, .004, .024, col, 'frltb', m, trozo=1.0)
            for a0, a1, b0, b1 in ((-.44, -.40, y + .02, vt - .06), (.40, .44, y + .02, vt - .06), (-.44, .44, vt - .10, vt - .06)):
                K.caja(B, g, a0, a1, b0, b1, 0, .030, alu[1], 'flrtb', alu[0], trozo=2.2)
            K.caja(B, g, -.24, .24, y + 1.12, y + 1.62, .024, .034, (.05, .05, .055, .5), 'frltb')
            K.caja(B, g, -.20, .20, y + 1.16, y + 1.58, .034, .036, (.020, .026, .032, .06), 'f', 'plastic', trozo=2)
            K.caja(B, g, .26, .34, y + .86, y + .92, .024, .060, K.ACERO, 'frltb')
            for v in (y + .30, y + 1.60):
                K.caja(B, g, -.46, -.36, v - .05, v + .05, .024, .034, K.ACERO, 'frltb')
            K.caja(B, g, -.38, .38, d + .16, d + .20, .10, .42, (.40, .41, .42, .5), 'frltb', 'iron')
            for q in (-.34, .34):
                K.tubo(B, g, [(q, y, .02), (q, d + .18, .38), (q, d - .05, .38)], .014, (.40, .41, .42, .5), 4, 'iron')
        else:                                                                    # el de la lanza: rejilla del gas, toma de corriente y extractor
            for q in range(6):
                K.caja(B, g, -.34, .34, y + .50 + .055 * q, y + .525 + .055 * q, 0, .014, (.05, .05, .055, .6), 'ftb')
            K.caja(B, g, w - .52, w - .28, y + .78, y + 1.02, 0, .05, P.plastico('gris_furgon', .5)[1], 'frltb')
            K.cil(B, g, w - .40, y + .90, .05, .05, .02, K.liso('#1f4f86', .4), 8, 'w')
    K.bloque(B, 'mp_chapa', fr, -u + .5, -u + 1.05, top, top + .20, -.35, .20, .03, alu[1], 'v', 1)
    K.cil(B, fr, u - .9, top - .01, -.30, .10, .30, (.40, .41, .42, .35), 9, 'v')
    K.cil(B, fr, u - .9, top + .33, -.30, .17, .08, (.36, .37, .38, .35), 9, 'v', rt=.03)
    # dentro
    for e0, e1, c, lado in ((x0, x0 + .001, claro[1], 'r'), (x1 - .001, x1, claro[1], 'l')):
        K.caja(B, fr, e0, e1, v0 - .30, v1 + .08, -w + .12, w - .02, c, lado, claro[0], trozo=.9)
    K.caja(B, fr, x0, x1, v1 + .06, v1 + .07, -w + .12, w - .02, claro[1], 'b', claro[0], trozo=1.2)
    f2 = fr.sub(0, 0, 0)
    (_cuina if gen != 'begudes' else None or g_begudes_remolque)(B, ctx, f2, (x1 - x0) / 2 - .02, v0 - 1.03, w - .02, v1 + .10, r, *((gen, 'cartes' if gen == 'entrepans' else 'carta_b') if gen != 'begudes' else ()))
    K.bloque(B, 'mp_chapa', fr, x0 - .06, x1 + .06, v0 - .045, v0 + .005, w - .55, w + .36, .012, alu[1], 'u', 1, trozo=1.3)
    for x in np.linspace(x0 + .15, x1 - .15, 4):                                  # palomillas de la barra
        for o in (1, -1):
            B.poly('flat', [fr.p(x, v0 - .045, w + .01), fr.p(x, v0 - .045, w + .30), fr.p(x, v0 - .27, w + .01)][::o], K.ACERO, 'vc', frame=fr)
    # trampilla levantada, con su marco, sus pistones y la luz
    t0, t1 = (v1 - .01, w + .015), (v1 + .52, w + .98)
    q = [fr.p(x0, *t0), fr.p(x1, *t0), fr.p(x1, *t1), fr.p(x0, *t1)]
    B.quad_uv(claro[0], q, [(x0, 0), (x1, 0), (x1, 1.1), (x0, 1.1)], claro[1], 'lm')
    B.quad_uv(m, [(p[0] - .02 * 0, p[1] + .035, p[2]) for p in q[::-1]], [(x0, 1.1), (x1, 1.1), (x1, 0), (x0, 0)], col, 'lm')
    K.caja(B, fr, x0, x1, t1[0], t1[0] + .035, t1[1] - .01, t1[1] + .005, alu[1], 'ftb', alu[0], trozo=1.6)
    for x in (x0 + .02, x1 - .02):
        K.tubo(B, fr, [(x, v1 - .42, w - .01), (x, v1 + .33, w + .66)], .012, K.ACERO, 5)
        for o in (1, -1):
            B.poly('mp_chapa', [fr.p(x + .02 * (1 if x > 0 else -1), *p) for p in (t0, t1, (t1[0] + .035, t1[1]), (t0[0] + .035, t0[1]))][::o], alu[1], 'vc', frame=fr)
    bombillas(B, ctx, fr, x0 + .1, x1 - .1, t1[0] - .05, t1[1] - .02, int((x1 - x0) * 2), .36, .04)
    # letrero en el techo
    lw = 3.7
    K.caja(B, fr, -lw / 2 - .04, lw / 2 + .04, top + .02, top + .72, w - .62, w - .56, P.tabla(c2, .8)[1], 'frlkt', 'mp_tabla', trozo=1.2)
    cel(B, fr, 'l_' + gen, -lw / 2, lw / 2, top + .07, top + .68, w - .554, luz=.20 if ctx.noche else 0, trozo=.8)
    bombillas(B, ctx, fr, -lw / 2, lw / 2, top + .755, w - .58, 10, .42)
    cel(B, K.sub(fr, 0, 0, 0, yaw=PI), 'mural_c' if gen == 'xurros' else 'mural_a', -1.8, 1.8, y + .55, y + 2.05, w + .011, trozo=.9)       # por detrás, el mural pintado
    # bastidor, ruedas con su aleta, patas y lanza
    B.box_frame('flat', fr, -u + .12, u - .12, d + .20, y, -w + .14, w - .14, NEGRO, 'vc', 'frlkb')
    for x in (-.45, .45):
        for z in (w - .02, -w + .02):
            rueda(B, fr, x, d + .32, z, .31, .19)
    for s in (1, -1):
        pr = ((-.93, d + .36), (-.86, d + .64), (-.62, d + .73), (.62, d + .73), (.86, d + .64), (.93, d + .36))      # aleta de los dos ejes, con su labio
        pi = ((-.86, d + .36), (-.79, d + .60), (-.58, d + .67), (.58, d + .67), (.79, d + .60), (.86, d + .36))
        zf = K.liso('#8b8f91', .35)
        for n_ in range(5):
            (xa, va), (xb, vb), (xc, vc), (xd, vd) = pr[n_], pr[n_ + 1], pi[n_ + 1], pi[n_]
            for Q, t in (((( xa, va, w), (xb, vb, w), (xb, vb, w + .07), (xa, va, w + .07)), zf), (((xd, vd, w + .07), (xc, vc, w + .07), (xb, vb, w + .07), (xa, va, w + .07)), zf),
                         (((xd, vd, w + .07), (xc, vc, w + .07), (xc, vc, w), (xd, vd, w))[::-1], NEGRO)):
                q = [fr.p(a, v, s * z) for a, v, z in Q]
                n1 = np.cross(np.subtract(q[1], q[0]), np.subtract(q[3], q[0]))
                fuera = np.subtract(fr.p((xa + xb) / 2, (va + vb) / 2 + (.5 if t is zf else -.5), s * (w + (.5 if Q[0][2] == w + .07 else 0))), q[0])
                B.quad_uv('flat', q if np.dot(n1, fuera) > 0 else q[::-1], [(0, 0)] * 4, t, 'vc')
        for x in (-u + .30, u - .30):                                            # patas de apoyo sobre su taco
            K.caja(B, fr, x - .025, x + .025, d + .06, d + .40, s * (w - .25) - .025, s * (w - .25) + .025, (.30, .31, .32, .5), 'frlk')
            K.caja(B, fr, x - .12, x + .12, d - .08, d + .06, s * (w - .25) - .10, s * (w - .25) + .10, (.62, .50, .38, 1), 'frlkt', 'mp_madera')
        K.caja(B, fr, -u - .012, -u, y + .42, y + .54, s * (w - .20) - .11, s * (w - .20) + .11, K.liso('#7d1a14', .2), 'ltbfk')
        K.caja(B, fr, -u - .012, -u, y + .54, y + .60, s * (w - .20) - .11, s * (w - .20) + .11, K.liso('#b8661a', .2), 'ltbfk')
        K.tubo(B, fr, [(u - .1, d + .36, s * .70), (u + 1.0, d + .38, 0)], .035, (.16, .165, .17, .5), 5)
    K.cil(B, fr, u + .98, d + .38, 0, .06, .14, (.30, .31, .32, .4), 8, 'u')
    K.tubo(B, fr, [(u + .78, d + .62, .10), (u + .78, d + .10, .10)], .028, K.ACERO, 6)
    K.cil(B, fr, u + .78, d + .10, .06, .10, .07, GOMA, 9, 'w', tapas=(True, True))
    for z in (-.17, .17):                                                         # bombonas de la cocina en su bandeja
        K.cil(B, fr, u + .26, d + .40, z, .145, .40, K.liso('#b5622a', .5), 10, 'v')
        K.cil(B, fr, u + .26, d + .80, z, .145, .07, K.liso('#b5622a', .5), 10, 'v', rt=.07)
        K.cil(B, fr, u + .26, d + .87, z, .075, .10, K.liso('#8d4a20', .5), 8, 'v')
    K.caja(B, fr, u + .08, u + .44, d + .36, d + .40, -.36, .36, (.16, .165, .17, .5), 'frlkt')
    if ctx.noche:
        import fotometria as F
        K.caja(B, fr, x0 + .3, x1 - .3, v1 - .02, v1 + .015, -.02, .05, (1.0, .86, .62, .14), 'frlkb', 'emit', 'nb', 2)
        F.interior(ctx, tuple(fr.p(0, v1 - .22, w - .35)), 'bar', 2500, 2900)


def g_begudes_remolque(B, ctx, fr, u, y, w, top, r):
    K.lamina(B, 'mp_azulejo', fr, -u, u, y + .6, top - .06, -w + .15, P.azulejo('#b9cfd0')[1], None, 'vc', .9)
    g_begudes(B, ctx, fr, u, y, w, top, r)


# ------------------------------------------------------------------------------------------------ furgones y camiones
FURGON = ('#e4e3dd', '#d8d9d6', '#e6e2d8', '#cfd3d4', '#4d6a84', '#8f9496', '#e4e3dd', '#8a3d30', '#dcdcd6', '#b89a5a')
CAMION = ('#e4e3dd', '#dcdcd6', '#5a7388', '#e6e2d8', '#b89a5a', '#d2d6d6')


def _tiro(B, fr, a, u0, u1, v0, v1, f):
    """Bulto que para las balas y no estorba al andar: la malla del vehículo es del kit y el mapa no la ve al disparar."""
    p = fr.p((u0 + u1) / 2, v0, 0)
    B.collider_obox([round(q, 3) for q in p], [round(u1 - u0, 3), round(v1 - v0, 3), f], round(a, 5), 'metal', solid=False, shoot=True)


# Los que miran al otro lado, en su mismo sitio y con la misma caja de choque: por encima del capó se ve, y así 670 parejas de puntos a más de 80 m dejan de verse
DEL_REVES = {(47.51, -99.99), (-39.8, -98.2), (-17.29, -76.84), (-11.0, -76.2), (58.42, -62.02), (-79.6, -38.4), (13.2, 53.4), (-23.11, -92.96), (-69.7, -84.6), (41.3, -59.36), (69.6, -45.2), (-77.6, 15.6), (-9.4, 36.4),
             (-18.4, 44.2), (-43.6, 126.6)}


def vehiculo(B, ctx, fr, d, L, h, f, a, i, clase):
    """Furgón o camión del kit donde pz_juego pone la pieza; el morro mira a +u."""
    x, _, z = fr.p(0, 0, 0)
    if any(math.hypot(x - p[0], z - p[1]) < .05 for p in DEL_REVES):
        fr, a = K.sub(fr, 0, 0, 0, yaw=PI), a + PI
    k = ctx.vehiculos = getattr(ctx, 'vehiculos', -1) + 1
    u = L / 2
    if clase == 'furgon':
        ctx.prop('mp_furgon_01', x, z, a + PI / 2, apoyo=(3.35, 1.7), color=[round(v, 4) for v in b.hexa(FURGON[(i + k // 3) % len(FURGON)])])
        _tiro(B, fr, a, -u, u - 1.62, d + .30, d + h, 1.98)
        _tiro(B, fr, a, u - 1.62, u - 1.15, d + .30, d + 1.75, 1.84)
        _tiro(B, fr, a, u - 1.15, u, d + .30, d + 1.18, 1.90)
        return
    ctx.prop('mp_camion_01', x, z, a + PI / 2, apoyo=(4.0, 1.9), color=[round(v, 4) for v in b.hexa(CAMION[(i + k // 2) % len(CAMION)])])
    _tiro(B, fr, a, -u + .10, u - 2.45, d + 1.0, d + 3.37, 2.47)
    _tiro(B, fr, a, -u + .10, u - 2.0, d + .55, d + 1.0, 2.3)
    _tiro(B, fr, a, u - 2.35, u - 1.75, d + .35, d + 2.2, 2.05)
    _tiro(B, fr, a, u - 1.75, u - 1.25, d + .35, d + 1.85, 2.0)
    _tiro(B, fr, a, u - 1.25, u, d + .35, d + 1.25, 2.05)
    q = fr.p(0, 0, 0)
    if (k % 2 == 0) and -110 < z < 70:                                              # los de los feriantes llevan su mural en los costados
        nom = ('mural_a', 'mural_b', 'mural_c')[k // 2 % 3]
        g = _inclinado(ctx, x, z, a, 4.0, 1.9)
        for s in (1, -1):
            cel(B, g if s > 0 else K.sub(g, 0, 0, 0, yaw=PI), nom, -s * 1.42 - 1.55, -s * 1.42 + 1.55, 1.42, 2.72, 1.250, trozo=.8)
    return q


def _inclinado(ctx, x, z, a, bat, via):
    """El marco de un vehículo ya apoyado en la cuesta, con la misma cuenta que Ctx.prop: u hacia el morro, v = 0 en el suelo."""
    c, s = math.cos(a), math.sin(a)
    U, W = np.array((c, 0, -s)), np.array((s, 0, c))
    y = lambda p, q: float(ctx.suelo(x + U[0] * p + W[0] * q, z + U[2] * p + W[2] * q))  # noqa: E731
    del_, tra, izq, der = y(bat / 2, 0), y(-bat / 2, 0), y(0, -via / 2), y(0, via / 2)
    A, C = U * bat + np.array((0, del_ - tra, 0)), W * via + np.array((0, der - izq, 0))
    V = np.cross(C, A)
    V /= np.linalg.norm(V) * (1 if V[1] > 0 else -1)
    y0 = (del_ + tra + izq + der) / 4
    aire = max(y0 - (V[0] * (i * U[0] * bat / 2 + j * W[0] * via / 2) + V[2] * (i * U[2] * bat / 2 + j * W[2] * via / 2)) / V[1] - y(i * bat / 2, j * via / 2) for i in (1, -1) for j in (1, -1))
    U2 = A / np.linalg.norm(A)
    return b.Frame((x, y0 - min(.07, max(0.0, aire)), z), tuple(U2), tuple(V), tuple(np.cross(U2, V)))


# ------------------------------------------------------------------------------------------------ noria
def noria(B, ctx, fr, d, L, h, f, eje, R):
    """Noria de feria: llantas de celosía, diez góndolas redondas con su sombrilla, patas arriostradas, medallón de luces y taquilla en la plataforma."""
    u, w, n, top = L / 2, f / 2, 20, d + h
    crema, azul, hierro = P.chapa('crema_feria')[1], P.chapa('marino')[1], (.46, .47, .48, .42)
    noche = ctx.noche
    # plataforma: cuarterones pintados, zócalo, canto y tarima de tabla
    B.box_frame('mp_tabla', fr, -u + .05, u - .05, 0, d + .16, -w + .05, w - .05, P.tabla('#4a4238')[1], 'vc', 'frlk')
    tras = K.sub(fr, 0, 0, 0, yaw=PI)
    for g, wd, ld in ((fr, w, u), (tras, w, u), (K.sub(fr, 0, 0, 0, yaw=PI / 2), u, w), (K.sub(fr, 0, 0, 0, yaw=-PI / 2), u, w)):
        tira(B, g, 'plafo_1', -ld, ld, d + .16, d + .92, wd)
        tira(B, g, 'plafo_0', -ld, ld, d + .94, top - .06, wd)
        for v0, v1, e in ((d + .10, d + .17, .03), (d + .91, d + .95, .02), (top - .07, top, .05)):
            K.caja(B, g, -ld - e, ld + e, v0, v1, wd - .01, wd + e, crema, 'ftb', 'mp_chapa', trozo=1.6)
    B.box_frame('mp_madera', fr, -u, u, top - .02, top, -w, w, (.62, .52, .42, 1), 'lm', 't')
    for s in (1, -1):
        bombillas(B, ctx, fr, -u + .15, u - .15, top + .05, s * (w + .02), 18, .5)
    # llantas de celosía, radios y travesaños
    en = lambda r, t, s: (r * math.cos(t), eje + r * math.sin(t), s)  # noqa: E731
    r2 = R - .46
    for s in (.74, -.74):
        for r, g in ((R, .045), (r2, .032), (R * .30, .032)):
            m = n if r > 2 else 10
            K.tubo(B, fr, [en(r, math.tau * k / m, s) for k in range(m + 1)], g, crema, 5 if r == R else 4, 'mp_chapa')
        for k in range(n):
            a0, a1 = math.tau * k / n, math.tau * (k + .5) / n
            for r0, t0, r1, t1 in ((r2, a0, R, a1), (R, a1, r2, math.tau * (k + 1) / n)):
                K.tubo(B, fr, [en(r0, t0, s), en(r1, t1, s)], .016, crema, 3, 'mp_chapa')
        for k in range(10):
            t = math.tau * (k + .5) / 10
            for g in (-1, 1):                                                    # cada radio, dos tubos que se cierran hacia el buje
                K.tubo(B, fr, [en(.34, t + g * .5, s * 1.1), en(R, t + g * .035, s)], .021, crema, 3, 'mp_chapa')
            for m in range(1, 6):
                q = fr.p(*en(.6 + (R - .6) * m / 6, t, s * 1.12))
                bola(B, q, .055, ((1.0, .30, .16, .75) if k % 2 else (1.0, .78, .38, .75)) if noche else (.9, .85, .7, .4), 'emit' if noche else 'flat', 'nb' if noche else 'vc')
        for k in range(34):
            q = fr.p(*en(R + .07, math.tau * k / 34, s * 1.05))
            bola(B, q, .058, (1.0, .80, .42, .85) if noche else (.9, .85, .7, .4), 'emit' if noche else 'flat', 'nb' if noche else 'vc')
        # medallón del buje y patas en A con su arriostrado
        g = K.sub(fr, 0, 0, 0, yaw=0 if s > 0 else PI)
        e = 1.62
        K.cil(B, g, 0, eje, e - .10, .62, .10, azul, 16, 'w', 'mp_chapa', tapas=(True, True))
        a, c, d_, e_ = FERIA.uv('sol')
        P0 = [(.60 * math.cos(math.tau * k / 16), .60 * math.sin(math.tau * k / 16)) for k in range(16)]
        B.quad_uv('mp_feria', [g.p(x, eje + y, e + .006) for x, y in P0], [((a + d_) / 2 + (d_ - a) * x / 1.24, (c + e_) / 2 + (e_ - c) * y / 1.24) for x, y in P0], (1, 1, 1, .22 if noche else 0), 'vc')
        for k in range(12):
            bola(B, g.p(.68 * math.cos(math.tau * k / 12), eje + .68 * math.sin(math.tau * k / 12), e - .02), .045, (1.0, .74, .36, .6) if noche else (.9, .85, .7, .4), 'emit' if noche else 'flat', 'nb' if noche else 'vc')
        pie, cima = (3.4, top - .02, s * 1.95), (.16, eje - .1, s * 1.38)
        for k in (-1, 1):
            for z in (-.17, .17):                                                # cada pata es una viga de celosía
                K.tubo(B, fr, [(k * pie[0], pie[1], pie[2] + z), (k * cima[0], cima[1], cima[2] + z * .5)], .055, azul, 5, 'mp_chapa')
            m = 9
            for j in range(m):
                q = lambda t, z: (k * (pie[0] + (cima[0] - pie[0]) * t), pie[1] + (cima[1] - pie[1]) * t, pie[2] + (cima[2] - pie[2]) * t + z * (1 - .5 * t))  # noqa: E731
                K.tubo(B, fr, [q(j / m, -.17 * (-1) ** j), q((j + 1) / m, .17 * (-1) ** j)], .022, azul, 3, 'mp_chapa')
            K.caja(B, fr, k * pie[0] - .28, k * pie[0] + .28, top, top + .06, pie[2] - .34, pie[2] + .34, hierro, 'frlkt', 'iron')
        for v in (.36, .66):
            x = pie[0] + (cima[0] - pie[0]) * v
            K.tubo(B, fr, [(-x, pie[1] + (cima[1] - pie[1]) * v, pie[2] + (cima[2] - pie[2]) * v), (x, pie[1] + (cima[1] - pie[1]) * v, pie[2] + (cima[2] - pie[2]) * v)], .040, azul, 5, 'mp_chapa')
    K.cil(B, fr, 0, eje, -1.52, .17, 3.04, P.chapa('rojo_feria')[1], 10, 'w', 'mp_chapa', tapas=(True, True))
    for k in range(10):                                                          # travesaños entre llantas y góndolas
        t = math.tau * (k + .5) / 10
        x, y, _ = en(R, t, 0)
        K.tubo(B, fr, [(x, y, -.80), (x, y, .80)], .030, hierro, 5, 'iron')
        K.tubo(B, fr, [en(r2, t, -.74), en(r2, t, .74)], .022, crema, 3, 'mp_chapa')
        gondola(B, fr.sub(x, y, 0), k)
    # taquilla y escalera de subida, por delante
    K.caja(B, fr, -u + .30, -u + 1.45, top, top + 1.0, w - 1.15, w - .10, P.tabla('rojo_feria')[1], 'frlk', 'mp_tabla')
    K.caja(B, fr, -u + .24, -u + 1.51, top + 1.0, top + 1.05, w - 1.2, w - .02, (.8, .66, .5, 1), 'frlktb', 'mp_madera')
    for x in (-u + .34, -u + 1.41):
        for z in (w - 1.11, w - .14):
            K.caja(B, fr, x - .035, x + .035, top + 1.05, top + 1.95, z - .035, z + .035, P.tabla('crema_feria')[1], 'frlk', 'mp_tabla')
    P.rayas(B, [fr.p(-u + .12, top + 1.95, w + .10), fr.p(-u + 1.63, top + 1.95, w + .10), fr.p(-u + 1.30, top + 2.40, w - .62), fr.p(-u + .45, top + 2.40, w - .62)], luz=.10 if noche else 0)
    P.rayas(B, [fr.p(-u + 1.63, top + 1.95, w - 1.35), fr.p(-u + .12, top + 1.95, w - 1.35), fr.p(-u + .45, top + 2.40, w - .62), fr.p(-u + 1.30, top + 2.40, w - .62)], luz=.10 if noche else 0)
    onda(B, fr, -u + .12, -u + 1.63, top + 1.95, w + .10, .16, ('rojo_feria', 'crema_feria'), .06 if noche else 0)
    K.caja(B, fr, -u + .26, -u + 1.50, top + 1.62, top + 1.92, w - .09, w - .05, P.tabla('granate')[1], 'frlktb', 'mp_tabla')
    cel(B, fr, 'taquilla', -u + .28, -u + 1.48, top + 1.63, top + 1.91, w - .045, luz=.22 if noche else 0)
    for j in range(4):
        v = .10 + (d + h - .10) * (j + 1) / 5
        K.caja(B, fr, u - 2.2, u - 1.0, v - .05, v, w + .75 - .20 * j - .16, w + .75 - .20 * j + .10, hierro, 'frltb', 'iron')
    for x in (u - 2.2, u - 1.0):                                                 # zancas y pasamanos
        K.tubo(B, fr, [(x, .12, w + .85), (x, top - .05, w)], .035, hierro, 4, 'iron')
        K.tubo(B, fr, [(x, .12, w + .84), (x, 1.05, w + .84), (x, top + .95, w), (x, top + .95, w - .5), (x, top, w - .5)], .022, crema, 5, 'mp_chapa')
    for x0, x1, z in ((-u + 1.6, u - 2.3, w - .08), (u - .9, u - .08, w - .08), (-u + .08, u - .08, -w + .08)):       # barandilla de la plataforma
        m = max(1, int((x1 - x0) / 1.3))
        for v in (top + .5, top + .95):
            K.tubo(B, fr, [(x0, v, z), (x1, v, z)], .020, crema, 4, 'mp_chapa')
        for j in range(m + 1):
            K.tubo(B, fr, [(x0 + (x1 - x0) * j / m, top, z), (x0 + (x1 - x0) * j / m, top + .95, z)], .022, crema, 4, 'mp_chapa')


def gondola(B, f, k):
    """Góndola redonda con cojines, barra central y sombrilla de gajos: cuelga del origen."""
    n = 8
    a, c, d, e = FERIA.uv('cabina')
    an = lambda i, r, y, fz=.86: f.p(r * math.sin(math.tau * i / n), y, fz * r * math.cos(math.tau * i / n))  # noqa: E731
    pf = ((.0, -1.60), (.30, -1.58), (.50, -1.44))
    col = K.liso(('#8a4438', '#4a6a85', '#c09a4c', '#4b6a5e')[k % 4], .4)
    K.rejilla(B, 'flat', [[an(i, r, y) for i in range(n + 1)] for r, y in pf], [[K.oscuro(col, .7)] * (n + 1)] * 3, lambda j, i: (i, j), True)
    K.rejilla(B, 'mp_feria', [[an(i, r, y) for i in range(n + 1)] for r, y in ((.50, -1.44), (.60, -1.18), (.62, -.92))], [[(1, 1, 1, 0)] * (n + 1)] * 3,
              lambda j, i: (a + (d - a) * (i % 5) / 4.0, c + (e - c) * j / 2), True)
    K.rejilla(B, 'flat', [[an(i, r, y) for i in range(n + 1)] for r, y in ((.645, -.95), (.645, -.90), (.57, -.90), (.54, -1.36), (0, -1.36))],
              [[K.liso('#e4dac4', .4)] * (n + 1)] * 3 + [[K.liso('#5d2a22', .8)] * (n + 1)] * 2, lambda j, i: (i, j), False)
    B.tri_count += 2 * n * 9
    K.tubo(B, f, [(0, -1.4, 0), (0, .38, 0)], .028, K.ACERO, 5)
    K.cil(B, f, 0, -1.0, 0, .20, .03, K.liso('#e4dac4', .4), 9, 'v', tapas=(True, True))
    for i in range(n):                                                           # sombrilla
        t = lona(('rojo_feria', 'crema_feria')[i % 2] if k % 2 else ('azul_feria', 'crema_feria')[i % 2])
        B.quad_uv('mp_lona', [an(i, .74, -.02), an(i + 1, .74, -.02), an(i + 1, .02, .42), an(i, .02, .42)], [(0, 0), (.4, 0), (.21, .8), (.19, .8)], t, 'vc')
        B.quad_uv('mp_lona', [an(i, .74, -.02), an(i + .5, .75, -.17), an(i + 1, .74, -.02)], [(0, .2), (.2, 0), (.4, .2)], t, 'vc')
        if i % 2 == 0:
            K.tubo(B, f, [(.60 * math.sin(math.tau * i / n), -.92, .86 * .60 * math.cos(math.tau * i / n)), (.70 * math.sin(math.tau * i / n), -.03, .86 * .70 * math.cos(math.tau * i / n))], .012, K.ACERO, 3)


# ------------------------------------------------------------------------------------------------ hoguera
def palet(B, f, r, detalle=True):
    """Palé de tablas en el plano del marco (1,20 de alto por 0,80): la cara buena mira a +w."""
    c = r.uniform(.50, .86)
    m = lambda: (lambda q: (q, q * .86, q * .70, 1))(c * r.uniform(.8, 1.1))  # noqa: E731
    for i in range(5):
        v = .06 + 1.08 * i / 4
        if r.random() < .10:
            continue
        K.caja(B, f, -.40, .40, v - .055, v + .055, .055, .075, m(), 'ftb', 'mp_madera', trozo=3)
    for x in (-.36, 0, .36):
        K.caja(B, f, x - .04, x + .04, 0, 1.2, -.045, .055, m(), 'frlkt', 'mp_madera', trozo=3)
    for v in (.08, .60, 1.12):
        K.caja(B, f, -.40, .40, v - .05, v + .05, -.065, -.045, m(), 'ktb', 'mp_madera', trozo=3)


def hoguera(B, ctx, fr, d, h, R, r):
    """Pila de San Juan: palés y tablones recostados en un corazón de leña, muebles viejos en medio y una corona de ramas; todo sobre su cama de arena."""
    mad = lambda k: (k, k * .84, k * .66, 1)  # noqa: E731
    n = 22                                                                       # cama de arena, amoldada a la calzada
    A, C = [], []
    for j, (q, y) in enumerate(((0.0, .05), (.62, .05), (.90, .045), (1.12, .012))):
        fila = []
        for i in range(n + 1):
            t = math.tau * (i % n) / n
            e = R * 1.22 * q * (1 + (.07 * math.sin(3 * t + 1) + .05 * math.sin(7 * t)) * (j > 1))
            p = fr.p(e * math.cos(t), 0, e * math.sin(t))
            fila.append((p[0], float(ctx.suelo(p[0], p[2])) + y, p[2]))
        A.append(fila)
        C.append([(1.0, .93, .80, 1.0 if j < 3 else .8)] * (n + 1))
    K.rejilla(B, 'mp_tierra', A, C, lambda j, i: (A[j][i][0], A[j][i][2]), True)
    B.tri_count += 2 * n * 3
    K.rejilla(B, 'mp_madera', [[fr.p(q * math.sin(math.tau * i / 9), v, q * math.cos(math.tau * i / 9)) for i in range(10)] for q, v in ((1.45, d), (1.25, d + 1.2), (.85, d + 2.4), (.30, d + h * .92))],
              [[(.055, .042, .032, 1)] * 10] * 4, lambda j, i: (i * .8, j), False)                       # el corazón, oscuro: entre palé y palé no se ve al otro lado
    B.tri_count += 54
    for e0, e1, y0, y1, m in ((1.60, 1.30, d - .05, d + 1.35, 24), (1.32, .92, d + 1.10, d + 2.40, 18), (.96, .42, d + 2.15, d + h * .98, 12)):      # leña y tablas viejas de punta, que hacen de cuerpo
        for j in range(m):
            t = math.tau * (j + r.uniform(-.25, .25)) / m
            f = K.sub(fr, (e0 + r.uniform(0, .10)) * math.cos(t), y0, (e0 + r.uniform(0, .10)) * math.sin(t), yaw=PI / 2 - t, cab=-math.atan2(e0 - e1, y1 - y0) - r.uniform(-.04, .06), lad=r.uniform(-.13, .13))
            a = r.uniform(.09, .19)
            K.caja(B, f, -a, a, r.uniform(-.1, .05), (y1 - y0) * r.uniform(.85, 1.2), -.03, .02, mad(r.uniform(.20, .62)), 'frlt', 'mp_madera', trozo=3)
    for e, y0, m, cab, fase in ((1.98, d - .05, 9, .42, 0.0), (1.50, d + .95, 7, .40, .4), (1.02, d + 1.85, 5, .40, .1)):
        for j in range(m):
            t = math.tau * (j + fase) / m + r.uniform(-.08, .08)
            f = K.sub(fr, e * math.cos(t), y0 + r.uniform(-.06, .06), e * math.sin(t), yaw=PI / 2 - t, cab=-cab - r.uniform(-.06, .10), lad=r.uniform(-.14, .14) + (PI / 2 if r.random() < .25 else 0))
            q = r.random()
            if q < .62:
                palet(B, f, r)
            elif q < .82:                                                         # puerta vieja con sus cuarterones
                c = P.tabla(r.choice(('verde_feria', 'crema_feria', '#7a5a44', 'azul_feria')), r.uniform(.7, 1.0))[1]
                K.caja(B, f, -.36, .36, 0, 1.55, 0, .04, c, 'frlktb', 'mp_tabla', trozo=1.2)
                for v0, v1 in ((.12, .70), (.84, 1.44)):
                    K.caja(B, f, -.26, .26, v0, v1, .04, .055, K.oscuro(c, .82), 'frltb', 'mp_tabla')
                K.cil(B, f, .30, .76, .04, .022, .04, K.liso('#b08a3c', .3), 6, 'w')
            else:                                                                 # tablones
                for i in range(4):
                    x = -.33 + .22 * i
                    K.caja(B, f, x - .09, x + .09, -.05 * i, 1.15 + r.uniform(-.1, .35), .01 * i, .035 + .01 * i, mad(r.uniform(.45, .85)), 'frlkt', 'mp_madera', trozo=3)
    f = K.sub(fr, 1.30, d + .05, 1.42, yaw=.75, lad=.16)                          # cómoda sin un cajón
    c = P.tabla('#6d4a33')[1]
    K.caja(B, f, -.45, .45, 0, .82, -.42, 0, c, 'frlkt', 'mp_tabla')
    for i in range(3):
        if i == 1:
            K.caja(B, f, -.40, .40, .05 + .25 * i, .27 + .25 * i, 0, .002, (.05, .04, .03, 1), 'f', 'mp_tabla')
            continue
        K.caja(B, f, -.40, .40, .05 + .25 * i, .27 + .25 * i, 0, .02, K.oscuro(c, 1.25), 'frltb', 'mp_tabla')
        for x in (-.2, .2):
            K.cil(B, f, x, .16 + .25 * i, .02, .018, .025, K.liso('#b08a3c', .3), 5, 'w')
    for x, y, z, a, l in ((-1.45, d + .1, 1.35, 2.2, .25), (.55, d + 2.25, .75, .4, .35), (-.60, d + 1.85, -1.05, 3.6, -.3)):      # sillas de enea
        K.silla(B, K.sub(fr, x, y, z, yaw=a, lad=l, cab=.2), '#7a5636', '#b8965a', '#6a4a30', basta=True)
    f = K.sub(fr, .15, d + 1.35, -1.55, yaw=PI, lad=.35)                          # bobina de cable
    for z in (-.16, .16):
        K.cil(B, f, 0, .4, z, .40, .04, mad(.7), 12, 'w', 'mp_madera', tapas=(True, True))
    K.cil(B, f, 0, .4, -.14, .17, .30, mad(.45), 8, 'w', 'mp_madera')
    for x, y, z, a in ((-.95, d + 1.75, .95, .5), (1.15, d + 1.6, -.75, 2.0), (.1, d + 2.75, -.45, 1.0)):              # cajones y cartones
        K.caja(B, K.sub(fr, x, y, z, yaw=a, lad=.2), -.28, .28, 0, .34, -.20, .20, mad(r.uniform(.6, .9)), 'frlktb', 'mp_madera')
    for j in range(12):                                                          # tablones de punta, entre anillo y anillo
        t = math.tau * (j + .5) / 12 + r.uniform(-.10, .10)
        e0, z0, l = ((1.55, d + .70, 1.5), (1.10, d + 1.70, 1.35))[j % 2]
        f = K.sub(fr, e0 * math.cos(t), z0, e0 * math.sin(t), yaw=PI / 2 - t, cab=-.40, lad=r.uniform(-.30, .30))
        K.caja(B, f, -.10, .10, -.2, l + r.uniform(-.2, .3), 0, .03, mad(r.uniform(.4, .85)), 'frlkt', 'mp_madera', trozo=3)
    for j in range(20):                                                          # ramas y postes que cierran la pila
        t = math.tau * j / 20 + r.uniform(-.12, .12)
        e0, e1, g = R * r.uniform(.88, 1.02), R * r.uniform(.08, .20), r.uniform(.028, .055)
        a0, a1 = (e0 * math.cos(t), d - .08, e0 * math.sin(t)), (e1 * math.cos(t + .3), d + h * r.uniform(.80, 1.10), e1 * math.sin(t + .3))
        m = tuple((p + q) / 2 + r.uniform(-.09, .09) for p, q in zip(a0, a1))
        K.tubo(B, fr, [a0, m, a1], g, mad(r.uniform(.30, .60)), 5, 'mp_madera')
        for i in range(2):                                                       # ramillas
            q, v = r.uniform(.45, .95), r.uniform(0, 6.28)
            b0 = tuple(p + (z - p) * q for p, z in zip(a0, a1))
            K.tubo(B, fr, [b0, (b0[0] + .45 * math.cos(v), b0[1] + r.uniform(.15, .5), b0[2] + .45 * math.sin(v))], g * .35, mad(r.uniform(.25, .5)), 3, 'mp_madera')


def muneco(B, fr, v):
    """Muñeco de trapo relleno de paja: camisa y pantalón viejos, cabeza de saco con la cara pintada, sombrero y corbata, atado a su palo."""
    fr = K.sub(fr, 0, 0, 0, yaw=PI)                                              # mira a la feria
    camisa, tejano, saco, paja = lona('rojo_feria', .9), lona('#b9b3a4'), lona('#cbb68a'), (.86, .68, .34, .95)
    K.tubo(B, fr, [(0, v - .8, -.16), (.03, v + 2.5, -.14)], .045, (.42, .32, .23, 1), 6, 'mp_madera')
    K.tubo(B, fr, [(-.62, v + 1.10, -.14), (.62, v + 1.16, -.14)], .030, (.42, .32, .23, 1), 5, 'mp_madera')
    n = 9

    def funda(P, col):                                              # telas rellenas: anillos (u, v, w, rx, rz) a lo largo de un miembro
        A = []
        for k, (x, y, z, rx, rz) in enumerate(P):
            A.append([fr.p(x + rx * math.cos(math.tau * i / n) * (1 + .10 * math.sin(3 * i + k * 2)), y, z + rz * math.sin(math.tau * i / n)) for i in range(n + 1)])
            A[-1][n] = A[-1][0]
        tela_cil(B, A, col)
    funda([(0, v + .44, 0, .20, .15), (0, v + .60, .01, .26, .19), (0, v + .85, .02, .25, .20), (0, v + 1.10, 0, .30, .17), (0, v + 1.25, -.01, .17, .12), (0, v + 1.30, -.01, .09, .08)], camisa)
    for s in (1, -1):
        funda([(s * .13, v + .52, 0, .15, .15), (s * .17, v + .22, .06, .12, .12), (s * .15, v - .04, .10, .11, .11), (s * .20, v - .26, .07, .12, .12), (s * .20, v - .30, .07, .05, .05)], tejano)
        K.tubo(B, fr, [(s * .20, v - .26, .07), (s * .21, v - .42, .09)], .055, paja, 5)
        braz = [(s * .24, v + 1.13, -.02), (s * .46, v + 1.06, .02), (s * .66, v + 1.12, .05), (s * .86, v + 1.30, .06)]
        K.tubo(B, fr, braz, .092, camisa, 8, 'mp_lona')
        for q in range(4):                                                       # paja que asoma por los puños
            K.tubo(B, fr, [braz[-1], (s * (.98 + .03 * q), v + 1.34 + .05 * (q - 1), .03 + .03 * q)], .013, paja, 3)
    funda([(0, v + 1.27, 0, .08, .08), (0, v + 1.36, .01, .17, .16), (0, v + 1.50, .02, .20, .19), (0, v + 1.62, .01, .17, .16), (0, v + 1.70, 0, .06, .06)], saco)
    for x, y, rr in ((-.075, v + 1.53, .030), (.075, v + 1.53, .034)):           # ojos de botón, nariz y boca cosida
        K.cil(B, fr, x, y, .195, rr, .012, (.04, .04, .045, .4), 8, 'w')
    bulto(B, fr, (0, v + 1.475, .215), (.032, .032, .032), K.liso('#a83a32', .8))
    K.tubo(B, fr, [(-.09, v + 1.42, .195), (-.03, v + 1.395, .205), (.04, v + 1.395, .205), (.10, v + 1.43, .195)], .008, (.05, .04, .04, .8), 3)
    g = K.sub(fr, 0, v + 1.64, 0, lad=.14, cab=.08)
    K.cil(B, g, 0, 0, 0, .33, .02, (.62, .47, .26, .9), 12, 'v', rt=.31, tapas=(True, True))
    K.cil(B, g, 0, .02, 0, .19, .17, (.66, .50, .28, .9), 10, 'v', rt=.15, tapas=(False, True))
    K.cil(B, g, 0, .025, 0, .197, .045, K.liso('#7d1f1a', .8), 10, 'v', rt=.190, tapas=(False, False))
    K.tubo(B, fr, [(0, v + 1.24, .13), (.02, v + 1.05, .20), (-.03, v + .78, .23)], .030, K.liso('#d9a441', .7), 4)
    K.tubo(B, fr, [(.27 * math.cos(math.tau * i / 8), v + .56 + .01 * math.sin(i * 2), .21 * math.sin(math.tau * i / 8)) for i in range(9)], .018, (.55, .42, .24, .9), 4)


def tela_cil(B, A, col):
    """Funda de tela por anillos, con arrugas de tono."""
    n = len(A[0]) - 1
    for k in range(len(A) - 1):
        for i in range(n):
            q = [A[k][i + 1], A[k][i], A[k + 1][i], A[k + 1][i + 1]]
            B.quad_uv('mp_lona', q, [((i + 1) * .12, k * .2), (i * .12, k * .2), (i * .12, k * .2 + .2), ((i + 1) * .12, k * .2 + .2)], K.oscuro(col, (1.0, .90, .96, .84)[(i + 2 * k) % 4]), 'vc')


# ------------------------------------------------------------------------------------------------ escenario
def celosia(B, fr, a, c, lado=.29, paso=.5, col=(.44, .45, .46, .34)):
    """Viga de celosía de cuatro tubos entre a y c (u, v, w), horizontal o vertical."""
    a, c = np.array(a, float), np.array(c, float)
    L = np.linalg.norm(c - a)
    t = (c - a) / L
    p = np.array((0, 1.0, 0)) if abs(t[1]) < .7 else np.array((1.0, 0, 0))
    q = np.cross(t, p)
    e = [(p * i + q * j) * lado / 2 for i, j in ((1, 1), (1, -1), (-1, -1), (-1, 1))]
    for o in e:
        K.tubo(B, fr, [tuple(a + o), tuple(c + o)], .024, col, 4, 'iron')
    n = max(2, int(L / paso))
    for i in range(n):
        for k in range(4):
            o, s = (e[k], e[(k + 1) % 4]) if i % 2 else (e[(k + 1) % 4], e[k])
            K.tubo(B, fr, [tuple(a + t * L * i / n + o), tuple(a + t * L * (i + 1) / n + s)], .011, col, 3, 'iron')


def escenario(B, ctx, fr, d, L, h, y, p0, p1, U):
    """Lo que viste el escenario: celosía con sus focos, telón fruncido con el sol pintado, batería, amplificadores, micros, monitores y cables."""
    u, noche, r = L / 2, ctx.noche, b.azar('escenario')
    top = d + h
    celosia(B, fr, (-u + .15, top - .12, .28), (u - .15, top - .12, .28))
    for x in (-u + .15, u - .15):
        celosia(B, fr, (x, 0, .28), (x, top - .27, .28))
        K.caja(B, fr, x - .42, x + .42, .0, .16, -.10, .68, (.30, .31, .32, .5), 'frlkt', 'iron')
    m = 44                                                                       # telón: pliegues hondos, azul noche en el centro y granate en las caídas
    x0, x1 = -u + .36, u - .36
    for i in range(m):
        a, c = x0 + (x1 - x0) * i / m, x0 + (x1 - x0) * (i + 1) / m
        w0, w1 = .05 + .09 * (i % 2), .05 + .09 * ((i + 1) % 2)
        col = lona('granate' if i < 9 or i >= m - 9 else '#4a86b8', 1.0 if i % 2 else .80)
        B.quad_uv('mp_lona', [fr.p(a, .1, w0), fr.p(c, .1, w1), fr.p(c, top - .32, w1), fr.p(a, top - .32, w0)], [(a, 0), (c, 0), (c, h), (a, h)], col, 'vc')
    for i in range(18):                                                          # bambalina de festones
        a, c = x0 + (x1 - x0) * i / 18, x0 + (x1 - x0) * (i + 1) / 18
        q = [(a, top - .22), (a, top - .62), ((a * 3 + c) / 4, top - .80), ((a + c) / 2, top - .86), ((a + c * 3) / 4, top - .80), (c, top - .62), (c, top - .22)]
        B.quad_uv('mp_lona', [fr.p(x, v, .155) for x, v in q], q, lona('granate' if i % 2 else 'amarillo_feria'), 'vc')
    g = fr.sub(0, y + 2.75, .165)                                                # sol pintado con rayos de tabla
    for k in range(16):
        t = math.tau * k / 16
        q = [(1.02 * math.cos(t - .15), 1.02 * math.sin(t - .15)), (1.02 * math.cos(t + .15), 1.02 * math.sin(t + .15)), ((1.72 if k % 2 else 1.45) * math.cos(t), (1.72 if k % 2 else 1.45) * math.sin(t))]
        B.quad_uv('mp_tabla', [g.p(*p, .02) for p in q], q, P.tabla('amarillo_feria' if k % 2 else 'rojo_feria')[1], 'vc')
    a, c, d_, e_ = FERIA.uv('sol')
    q = [(1.06 * math.cos(math.tau * k / 20), 1.06 * math.sin(math.tau * k / 20)) for k in range(20)]
    B.quad_uv('mp_feria', [g.p(*p, .04) for p in q], [((a + d_) / 2 + (d_ - a) * p[0] / 2.2, (c + e_) / 2 + (e_ - c) * p[1] / 2.2) for p in q], (1, 1, 1, .10 if noche else 0), 'vc')
    bn = 20
    for k in range(bn):
        bola(B, g.p(1.10 * math.cos(math.tau * k / bn), 1.10 * math.sin(math.tau * k / bn), .06), .045, (1.0, .74, .36, .5) if noche else (.9, .85, .7, .4), 'emit' if noche else 'flat', 'nb' if noche else 'vc')
    # focos de la celosía
    for k in range(9):
        x = -5.6 + 1.4 * k
        f = K.sub(fr, x, top - .34, .46, cab=.75, yaw=.12 * (4 - k) / 4)
        K.cil(B, f, 0, 0, 0, .085, .26, (.045, .045, .05, .5), 9, 'w', tapas=(True, False))
        c = ((1.0, .45, .30), (1.0, .80, .50), (.45, .65, 1.0))[k % 3]
        if noche:
            K.cil(B, f, 0, 0, .235, .076, .005, (*c, .55), 9, 'w', 'emit')
        K.tubo(B, fr, [(x, top - .28, .30), (x, top - .32, .46)], .014, (.05, .05, .055, .5), 4)
    # tarima: faldón fruncido y canto
    for i in range(int(2 * U / .24)):
        x = -U + .02 + .24 * i
        w0, w1 = p1 - .03 + .035 * (i % 2), p1 - .03 + .035 * ((i + 1) % 2)
        B.quad_uv('mp_lona', [fr.p(x, .05, w0), fr.p(min(U - .02, x + .24), .05, w1), fr.p(min(U - .02, x + .24), y - .07, w1), fr.p(x, y - .07, w0)], [(x, 0), (x + .24, 0), (x + .24, 1), (x, 1)], lona('rojo_feria', 1.0 if i % 2 else .82), 'vc')
    K.caja(B, fr, -U, U, y - .08, y + .005, p1, p1 + .03, P.tabla('crema_feria')[1], 'ftb', 'mp_tabla', trozo=1.5)
    bombillas(B, ctx, fr, -U + .1, U - .1, y - .12, p1 + .05, 26, .35, .035)
    # batería
    f = fr.sub(.2, y, 1.15)
    K.caja(B, f, -1.1, 1.1, 0, .16, -.62, .85, (.035, .035, .04, .8), 'frlkt', 'flat', trozo=1.2)
    rojo, cromo = K.liso('#6e1f1a', .22), (.55, .56, .58, .20)
    K.cil(B, f, 0, .46, -.05, .29, .42, rojo, 14, 'w', tapas=(True, True))
    K.cil(B, f, 0, .46, .372, .262, .004, K.liso('#d9d2c0', .5), 14, 'w')
    for x, v, z, rr, hh in ((-.24, .86, .05, .15, .20), (.22, .86, .05, .16, .22), (.66, .52, -.10, .20, .34), (-.62, .62, -.12, .17, .13)):
        K.cil(B, f, x, v, z, rr, hh, rojo, 11, 'v', tapas=(False, False))
        K.cil(B, f, x, v + hh, z, rr, .006, K.liso('#d9d2c0', .5), 11, 'v')
        K.tubo(B, f, [(x, .16, z), (x, v + .02, z)], .012, cromo, 4)
    for x, v, z, rr in ((-.92, 1.25, .10, .21), (.95, 1.32, .05, .24), (-.95, .92, -.20, .17)):
        g2 = K.sub(f, x, v, z, cab=.18)
        K.cil(B, g2, 0, 0, 0, rr, .008, K.liso('#b08a3c', .25), 12, 'v', rt=.03, tapas=(True, True))
        K.tubo(B, f, [(x, .16, z), (x, v, z)], .011, cromo, 4)
    # amplificadores, teclado, micros y monitores
    for x, hh in ((-2.6, 1.15), (-1.75, .72), (2.35, 1.15), (3.95, .72)):
        g2 = fr.sub(x, y, .92)
        K.caja(B, g2, -.36, .36, 0, hh, -.30, 0, (.04, .04, .045, .7), 'frlkt')
        K.caja(B, g2, -.32, .32, .06, hh - .16, 0, .012, (.085, .08, .075, .9), 'frltb')
        K.caja(B, g2, -.32, .32, hh - .12, hh - .04, 0, .012, K.liso('#8f8a7c', .4), 'frltb')
    g2 = fr.sub(3.1, y, 2.2)
    K.caja(B, g2, -.62, .62, .88, .97, -.17, .17, (.05, .05, .055, .5), 'frlktb')
    K.caja(B, g2, -.58, .58, .971, .975, -.15, .04, K.liso('#d9d6cc', .35), 't')
    for s in (-1, 1):
        K.tubo(B, g2, [(s * .5, 0, .15), (-s * .5, .88, -.10)], .016, (.05, .05, .055, .5), 4)
    for x, z in ((-1.9, 3.5), (0, 3.9), (1.9, 3.5)):
        g2 = K.sub(fr, x, y, z, yaw=r.uniform(-.4, .4))
        K.cil(B, g2, 0, 0, 0, .14, .02, (.04, .04, .045, .5), 10, 'v')
        K.tubo(B, g2, [(0, .02, 0), (0, 1.42, 0), (0, 1.55, .22)], .011, (.05, .05, .055, .4), 5)
        K.cil(B, g2, 0, 1.545, .20, .026, .10, (.10, .10, .105, .5), 7, 'w', tapas=(True, True))
        K.tubo(B, g2, [(.16 * math.sin(t * 2.4) * min(1, t), .010, -.16 * t - .1) for t in range(11)], .007, GOMA, 3)
    for x in (-3.4, 3.4):                                                        # lo que tapa arriba: baúles del equipo con cantoneras (la cobertura es la de siempre)
        baul(B, fr.sub(x, y, 2.35), 1.6, 1.0, .7)
        for z, s in ((3.05, 1),):
            g2 = K.sub(fr, x * .62, y, 4.55, yaw=PI + .2 * (1 if x > 0 else -1))  # cuña de escucha
            q = [(-.26, 0), (.22, 0), (.10, .33), (-.18, .36)]
            for o in (1, -1):
                B.quad_uv('flat', [g2.p(.33 * o, v, -z_) for z_, v in q[::o]], [(0, 0)] * 4, (.045, .045, .05, .7), 'vc')
            for (z0, v0), (z1, v1) in zip(q, q[1:] + q[:1]):
                B.quad_uv('flat', [g2.p(-.33, v0, -z0), g2.p(-.33, v1, -z1), g2.p(.33, v1, -z1), g2.p(.33, v0, -z0)], [(0, 0)] * 4, (.045, .045, .05, .7) if v1 <= v0 or v0 == 0 else (.10, .10, .10, .9), 'vc')


def baul(B, f, a, h, e, col=(.055, .055, .06, .6)):
    """Baúl de equipo: tablero negro, cantos de aluminio, cierres y asas. Origen: el centro del suelo."""
    K.caja(B, f, -a / 2, a / 2, .07, h, -e / 2, e / 2, col, 'frlkt', trozo=1.0)
    alu, t = (.50, .51, .52, .34), .022
    for x in (-a / 2, a / 2):
        for z in (-e / 2, e / 2):
            K.caja(B, f, x - t, x + t, .07, h + .004, z - t, z + t, alu, 'frlk')
    for v in (.09, h * .66, h):
        for z, c in ((e / 2, 'ftb'), (-e / 2, 'ktb')):
            K.caja(B, f, -a / 2, a / 2, v - t, v + (0 if v == h else t) + .004, z - (.004 if z > 0 else t * .5), z + (t * .5 if z > 0 else .004), alu, c, trozo=3)
        for x, c in ((a / 2, 'rtb'), (-a / 2, 'ltb')):
            K.caja(B, f, x - (.004 if x > 0 else t * .5), x + (t * .5 if x > 0 else .004), v - t, v + (0 if v == h else t) + .004, -e / 2, e / 2, alu, c, trozo=3)
    for x in (-a * .3, a * .3):
        for z, s in ((e / 2, 1), (-e / 2, -1)):
            K.caja(B, f, x - .05, x + .05, h * .66 - .07, h * .66 + .07, min(z, z + s * .02), max(z, z + s * .02), (.30, .31, .32, .35), 'frlktb')
    for x in (-a / 2 + .12, a / 2 - .12):
        for z in (-e / 2 + .10, e / 2 - .10):
            K.cil(B, f, x, .04, z - .02, .04, .04, GOMA, 7, 'w', tapas=(True, True))


def cono(B, g, x, v, w, r, n=14):
    """Altavoz: aro, suspensión, cono hundido a la vista y tapa del centro, en una sola malla lisa."""
    P, C = [], []
    for q, z, c in ((1.0, 0, .06), (.92, .014, .040), (.84, .008, .016), (.40, .002, .014), (.34, .005, .05), (0, .022, .075)):
        P.append([g.p(x + r * q * math.cos(math.tau * i / n), v + r * q * math.sin(math.tau * i / n), w + z) for i in range(n + 1)])
        C.append([(c, c, c * 1.08, .55 if c > .03 else .85)] * (n + 1))
    K.rejilla(B, 'flat', P, C, lambda j, i: (i, j), True)
    B.tri_count += 2 * n * 5


def torre(B, ctx, fr, d, L, h, f):
    """Torre de sonido: cajas con rejilla, bocina y asas sobre una base de andamio con lastre."""
    u, w = L / 2, f / 2
    K.caja(B, fr, -u, u, d + .40, d + .5, -w, w, (.5, .4, .3, 1), 'frlktb', 'mp_madera')
    for x in (-u + .05, u - .05):
        for z in (-w + .05, w - .05):
            K.tubo(B, fr, [(x, 0, z), (x, d + .46, z)], .026, (.44, .45, .46, .35), 6, 'iron')
    for k in (-1, 1):
        K.tubo(B, fr, [(-u + .05, d + .05, k * (w - .05)), (u - .05, d + .42, k * (w - .05))], .018, (.44, .45, .46, .35), 4, 'iron')
        K.caja(B, fr, k * u * .5 - .22, k * u * .5 + .22, d - .02, d + .32, -.2, .2, (1.2, 1.18, 1.12, 1), 'frlkt', 'mp_hormigon')
    n = 5
    for k in range(n):
        v0, H = d + .5 + (h - .5) * k / n, (h - .5) / n
        g = K.sub(fr, 0, v0, 0, cab=.05 * max(0, k - 2))
        K.caja(B, g, -u + .1, u - .1, .015, H - .01, -w + .1, w - .12, (.045, .045, .05, .75), 'frlktb', trozo=1.0)
        K.caja(B, g, -u + .15, u - .15, .05, H - .05, w - .12, w - .10, (.012, .012, .014, .9), 'frltb')
        for x in (-u * .55, u * .55):                                            # conos detrás de la rejilla y bocina en medio
            cono(B, g, x, H / 2, w - .099, min(H, u) * .41)
        q0, q1 = [(-.17, H * .24), (.17, H * .24), (.17, H * .76), (-.17, H * .76)], [(-.05, H * .42), (.05, H * .42), (.05, H * .58), (-.05, H * .58)]
        for j in range(4):                                                       # bocina: el embudo y su boca
            B.quad_uv('flat', [g.p(*q0[j], w - .088), g.p(*q0[(j + 1) % 4], w - .088), g.p(*q1[(j + 1) % 4], w - .098), g.p(*q1[j], w - .098)], [(0, 0)] * 4, ((.030, .030, .033, .5), (.016, .016, .018, .5), (.010, .010, .011, .5), (.016, .016, .018, .5))[j], 'vc')
        B.quad_uv('flat', [g.p(*q, w - .0975) for q in q1], [(0, 0)] * 4, (.003, .003, .003, .9), 'vc')
        for x, c in ((-u + .1, 'l'), (u - .1, 'r')):
            K.caja(B, g, x - .006, x + .006, H * .40, H * .58, -.10, .10, (.25, .26, .27, .4), c)
    for x in (-u + .16, u - .16):                                                # trincas
        K.caja(B, fr, x - .02, x + .02, d + .5, d + h + .01, w - .098, w - .085, K.liso('#b8661a', .7), 'frl', trozo=1.5)


# ------------------------------------------------------------------------------------------------ vallas
def pano_lona(B, P, U, colores, r):
    """Paño de lona a rayas de una valla: tensa por los ojales y con bolsa en medio, cada cara con su luz. P y U, las cuatro esquinas (abajo izq., abajo dcha., arriba dcha., arriba izq.)."""
    A = np.array(P, float)
    m, n = 3, 6
    N = np.cross(A[1] - A[0], A[3] - A[0])
    N /= np.linalg.norm(N)
    e, k = r.uniform(.06, .12) * r.choice((-1, 1)), r.uniform(0, 6)
    G = []
    for j in range(m + 1):
        t = j / m
        G.append([])
        for i in range(n + 1):
            s = i / n
            q = (A[0] * (1 - s) + A[1] * s) * (1 - t) + (A[3] * (1 - s) + A[2] * s) * t
            G[-1].append(q + N * (e * math.sin(PI * s) * (.30 + .70 * math.sin(PI * t)) + .014 * math.sin(k + 11 * s + 4 * t)) - np.array((0, .03 * (i % 2) * (t > .99), 0)))
    ancho = np.linalg.norm(A[1] - A[0]) / n
    for i in range(n):
        c = lona(colores[i % 2])
        for j in range(m):
            t = [K.oscuro(c, q * (.96 if i % 3 else 1.0)) for q in ((.55, .90), (.90, 1.0), (1.0, .97))[j]]
            q = [G[j][i], G[j][i + 1], G[j + 1][i + 1], G[j + 1][i]]
            uv = [(i * ancho, j * .8), ((i + 1) * ancho, j * .8), ((i + 1) * ancho, (j + 1) * .8), (i * ancho, (j + 1) * .8)]
            for o, z in ((1, .006), (-1, -.006)):
                f = [tuple(v + N * z) for v in q]
                b_ = [t[0], t[0], t[1], t[1]]
                cuadro(B, 'mp_lona', f[::o], uv[::o], b_[::o])
    w = (A[1] - A[0]) / np.linalg.norm(A[1] - A[0])
    for i in range(0, n + 1, 2):                                                 # ojales y su cuerda, arriba
        q = G[m][i] - np.array((0, .05, 0))
        for s in (1, -1):
            o = [tuple(q + N * s * .010 + v) for v in (w * .022, np.array((0, .022, 0)), -w * .022, np.array((0, -.022, 0)))]
            B.quad_uv('flat', o[::s], [(0, 0)] * 4, (.42, .40, .34, .35), 'vc')


def cuadro(B, mat, P, uv, C):
    """Cuadrilátero suelto con un color por esquina."""
    B.quad_uv(mat, P, uv, C[0], 'vc')
    B._bucket_for(mat, 'vc', P).col[-16:] = [v for c in C for v in c]


def riel(B, a, c, n):
    """Remate de la valla de chapa: perfil en U por arriba y un larguero por detrás, con sus tornillos."""
    a, c, n = np.array(a, float), np.array(c, float), np.array(n, float)
    L = np.linalg.norm(c - a)
    fr = b.Frame(tuple(a), tuple((c - a) / L), (0.0, 1.0, 0.0), tuple(n))
    K.caja(B, fr, 0, L, -.05, .012, -.030, .030, (.40, .41, .42, .45), 'fkt', trozo=3)
    for v in (-.95,):
        K.caja(B, fr, 0, L, v - .025, v + .025, -.055, -.018, (.40, .41, .42, .45), 'ktb', trozo=3)


def obra(B, ctx, fr, d, L, h, f, i):
    """Caseta de obra: paneles con sus juntas, zócalo y canto azules, puerta con escalón, ventanas con reja y aparato de aire."""
    u, w, y = L / 2, f / 2, d
    m, c = P.chapa('crema_feria', 1.06)
    azul = P.chapa('azul_feria')[1]
    B.box_frame(m, fr, -u, u, y + .12, y + h - .1, -w, w, c, 'lm', 'frlk')
    B.box_frame(m, fr, -u - .05, u + .05, y + h - .16, y + h, -w - .05, w + .05, azul, 'lm', 'frlktb')
    B.box_frame(m, fr, -u - .02, u + .02, 0, y + .16, -w - .02, w + .02, azul, 'lm', 'frlkt')
    junta = (.10, .10, .11, .7)
    for yaw, a, z in ((0, u, w), (PI, u, w), (PI / 2, w, u), (-PI / 2, w, u)):
        g = K.sub(fr, 0, 0, 0, yaw=yaw)
        n = max(2, int(round(2 * a / 1.18)))
        for j in range(1, n):
            K.caja(B, g, -a + 2 * a * j / n - .007, -a + 2 * a * j / n + .007, y + .16, y + h - .16, z, z + .002, junta, 'f', trozo=3)
        for s in (-1, 1):
            K.caja(B, g, s * (a - .03) - .035, s * (a - .03) + .035, y + .16, y + h - .16, z - .01, z + .012, azul, 'flr', m, trozo=3)
        if yaw == PI / 2:
            continue
        x = {0: u - 1.55, PI: -.6}.get(yaw, 0.0)                                 # ventana corredera con reja
        K.caja(B, g, x - .62, x + .62, y + 1.02, y + 1.98, z, z + .030, P.aluminio()[1], 'frltb')
        K.caja(B, g, x - .56, x + .56, y + 1.08, y + 1.92, z + .030, z + .032, (.024, .030, .036, .08), 'f', 'plastic', trozo=3)
        K.caja(B, g, x - .015, x + .015, y + 1.08, y + 1.92, z + .032, z + .042, P.aluminio()[1], 'flr')
        for j in range(7):
            K.caja(B, g, x - .60 + .2 * j - .008, x - .60 + .2 * j + .008, y + 1.0, y + 2.0, z + .055, z + .070, (.30, .31, .32, .5), 'frl', 'iron', trozo=3)
        for v in (1.02, 1.97):
            K.caja(B, g, x - .64, x + .64, y + v, y + v + .02, z + .03, z + .072, (.30, .31, .32, .5), 'ftb', 'iron', trozo=3)
    K.caja(B, fr, -u + .55, -u + 1.45, y + .16, y + 2.18, w, w + .035, P.chapa('gris_obra')[1], 'frlt', 'mp_chapa')
    K.caja(B, fr, -u + 1.30, -u + 1.38, y + 1.05, y + 1.12, w + .035, w + .08, K.ACERO, 'frltb')
    K.caja(B, fr, -u + .50, -u + 1.50, 0, max(.10, y + .12), w, w + .34, (1.1, 1.08, 1.02, 1), 'frlt', 'mp_hormigon')
    g = K.sub(fr, 0, 0, 0, yaw=PI / 2)                                           # aparato de aire en el testero
    K.caja(B, g, -.40, .40, y + 1.55, y + 2.05, u, u + .28, P.plastico('gris_furgon', .5)[1], 'frltb')
    K.cil(B, g, -.08, y + 1.80, u + .28, .19, .012, (.05, .05, .055, .6), 12, 'w')
    K.tubo(B, g, [(.30, y + 1.60, u + .10), (.32, y + .9, u + .03), (.32, y + .2, u + .03)], .014, GOMA, 4)


# ------------------------------------------------------------------------------------------------ autobús
def autobus(B, ctx, fr, d, L, h, f):
    """Autocar de línea viejo: caja de cantos redondos, lunas corridas con sus montantes, puertas, bodegas, aletas y espejos."""
    u, w, y, top = L / 2, f / 2, d + .32, d + h
    m, crema = P.chapa('crema_feria')
    vino = P.chapa('granate')[1]
    R, vl0, vl1 = .24, y + 1.18, y + 2.28                                          # lunas entre vl0 y vl1
    arco = [(top - R + R * math.sin(t), w - R + R * math.cos(t)) for t in np.linspace(0, PI / 2, 5)]
    lun = (.020, .026, .032, .08)
    xr = (-u + 2.75, u - 2.55)
    for s in (1, -1):
        def pano(a0, a1, v0, v1, z0, z1, mat, col, modo='lm'):
            q = [fr.p(a0, v0, s * z0), fr.p(a1, v0, s * z0), fr.p(a1, v1, s * z1), fr.p(a0, v1, s * z1)]
            T = [(a0, v0), (a1, v0), (a1, v1), (a0, v1)]
            B.quad_uv(mat, q[::s], T[::s], col, modo)
        cortes = [-u] + [q + e for q in xr for e in (-.62, .62)] + [u]
        for i in range(5):                                                       # bajos, saltando los pasos de rueda
            if i % 2 == 0:
                pano(cortes[i], cortes[i + 1], y, y + .62, w, w, m, vino)
                for x in np.arange(cortes[i] + .9, cortes[i + 1] - .3, 1.15):
                    K.caja(B, fr, x - .006, x + .006, y + .04, y + .60, s * w - .004, s * w + .004, (.03, .03, .03, .8), 'f' if s > 0 else 'k')
        for q in xr:                                                             # arco del paso de rueda
            t = np.linspace(0, PI, 9)
            for t0, t1 in zip(t, t[1:]):
                e = [(q - .62 * math.cos(t0), y - .02 + .64 * math.sin(t0)), (q - .62 * math.cos(t1), y - .02 + .64 * math.sin(t1))]
                g = [fr.p(e[0][0], e[0][1], s * w), fr.p(e[1][0], e[1][1], s * w), fr.p(e[1][0], y + .62, s * w), fr.p(e[0][0], y + .62, s * w)]
                B.quad_uv(m, g[::s], [(p[0], p[1]) for p in ((e[0]), (e[1]), (e[1][0], y + .62), (e[0][0], y + .62))][::s], vino, 'vc')
                g = [fr.p(e[0][0], e[0][1], s * w), fr.p(e[0][0], e[0][1], s * (w - .45)), fr.p(e[1][0], e[1][1], s * (w - .45)), fr.p(e[1][0], e[1][1], s * w)]
                m_ = np.cross(np.subtract(g[1], g[0]), np.subtract(g[2], g[0]))
                B.quad_uv('flat', g if np.dot(m_, np.subtract(fr.p(q, y - .02, s * w), g[0])) > 0 else g[::-1], [(0, 0)] * 4, NEGRO, 'vc')
        pano(-u, u, y + .62, vl0, w, w, m, crema)
        pano(-u, u, vl1, arco[0][0], w, w, m, crema)
        for (v0, z0), (v1, z1) in zip(arco, arco[1:]):
            pano(-u, u, v0, v1, z0, z1, m, crema, 'vc')
        K.caja(B, fr, -u, u, y + .60, y + .66, s * w - .012, s * w + .012, P.aluminio()[1], ('f' if s > 0 else 'k') + 'tb', trozo=2)
        n = 7
        for i in range(n):                                                       # lunas hundidas y montantes
            a0, a1 = -u + .12 + (L - .24) * i / n, -u + .12 + (L - .24) * (i + 1) / n
            pano(a0 + .05, a1 - .05, vl0, vl1, w - .025, w - .025, 'plastic', lun, 'vc')
            pano(a0 - .05 if i else -u, a0 + .05, vl0, vl1, w, w, m, crema, 'vc')
            K.caja(B, fr, a0 + .05, a1 - .05, vl1 - .30, vl1 - .285, s * (w - .02) - .006, s * (w - .02) + .006, (.05, .05, .05, .6), 'f' if s > 0 else 'k')
        pano(u - .17, u, vl0, vl1, w, w, m, crema, 'vc')
        for q in xr:
            rueda(B, fr, q, d + .5, s * (w - .02), .5, .28, n=16)
    pano = None
    for v0, v1 in ((top, top),):
        B.quad_uv(m, [fr.p(-u, top, w - R), fr.p(u, top, w - R), fr.p(u, top, -w + R), fr.p(-u, top, -w + R)], [(-u, 0), (u, 0), (u, f), (-u, f)], crema, 'lm')
    cont = [(y, w)] + arco + [(v, -z) for v, z in arco[::-1]] + [(y, -w)]
    for x, o in ((u, 1), (-u, -1)):                                                # testeros
        q = [fr.p(x, v, z) for v, z in cont]
        B.poly(m, q[::-1] if o > 0 else q, crema, 'lm', frame=fr)
        g = K.sub(fr, x, 0, 0, yaw=PI / 2 * o)
        K.caja(B, g, -w + .16, w - .16, y + 1.02, y + 2.36 if o > 0 else y + 2.1, 0, .012, lun, 'frltb', 'plastic', trozo=3)
        K.caja(B, g, -.02, .02, y + 1.02, y + 2.36 if o > 0 else y + 1.03, .012, .02, (.04, .04, .045, .5), 'flr')
        K.caja(B, g, -w + .02, w - .02, y - .02, y + .34, 0, .09, (.05, .05, .055, .6), 'frltb', 'plastic', trozo=1.2)
        K.caja(B, g, -w + .02, w - .02, y + .60, y + .66, 0, .012, P.aluminio()[1], 'ftb')
        K.rotulo(B, 'xapa', g, 0, y + .47, .013, .52, .11, tinte=(.9, .9, .9), dorso=False)
        for s in (1, -1):
            if o > 0:
                K.cil(B, g, s * (w - .34), y + .82, 0, .12, .02, K.ACERO, 12, 'w', rt=.115)
                K.cil(B, g, s * (w - .34), y + .82, .021, .10, .002, K.liso('#d9dcd8', .1), 12, 'w')
                K.cil(B, g, s * (w - .62), y + .82, 0, .075, .02, K.liso('#b8661a', .2), 10, 'w')
                K.tubo(B, g, [(s * (w - .05), y + 2.25, 0), (s * (w + .10), y + 2.30, .28), (s * (w + .10), y + 2.05, .30)], .016, (.05, .05, .055, .5), 5)
                K.caja(B, g, s * (w + .10) - .09, s * (w + .10) + .09, y + 1.62, y + 2.06, .26, .33, (.045, .045, .05, .5), 'frlktb')
                K.tubo(B, g, [(s * .15, y + 1.04, .02), (s * .75, y + 1.62, .025)], .008, (.03, .03, .03, .6), 4)
            else:
                for v, c in ((.72, '#7d1a14'), (.86, '#b8661a'), (.98, '#c9c6bc')):
                    K.cil(B, g, s * (w - .20), y + v, 0, .055, .018, K.liso(c, .2), 10, 'w')
    g = K.sub(fr, -u, 0, 0, yaw=-PI / 2)                                          # tapa del motor con sus lamas y escalera
    for j in range(6):
        K.caja(B, g, -.75, .45, y + .42 + .045 * j + .24, y + .445 + .045 * j + .24, 0, .010, (.06, .055, .05, .7), 'ftb')
    x0 = u - 1.62                                                                 # puerta plegable, en el costado de +w
    K.caja(B, fr, x0, x0 + .95, y + .03, vl1 + .06, w - .01, w + .006, (.05, .05, .055, .5), 'f')
    for i in range(2):
        a0 = x0 + .04 + .45 * i
        K.caja(B, fr, a0, a0 + .42, y + .08, vl1 + .02, w + .004, w + .012, P.aluminio(.4, .8)[1], 'frltb')
        K.caja(B, fr, a0 + .05, a0 + .37, y + .20, vl1 - .05, w + .012, w + .014, lun, 'f', 'plastic', trozo=2)
    for x in (-2.8, .6):                                                          # trampilla del techo y salida de aire
        K.caja(B, fr, x, x + 1.3, top, top + .14, -.5, .5, crema, 'frlkt', m)
    B.box_frame('flat', fr, -u + .15, u - .15, d + .18, y + .02, -w + .30, w - .30, NEGRO, 'vc', 'frlkb')


# ------------------------------------------------------------------------------------------------ piezas sueltas de obra y de feria
def barra(B, ctx, fr, d, L, h, f, i):
    """Barra de verbena: frente de cuarterones pintados, tapa de madera, estribo y lo que quedó encima."""
    u, w, top, r = L / 2, f / 2, d + h, b.azar('barra', i)
    c = P.tabla(('verde_feria', 'azul_feria', 'rojo_feria')[i % 3])[1]
    K.caja(B, fr, -u, u, 0, top - .06, -w + .1, w - .12, c, 'frlk', 'mp_tabla', trozo=1.0)
    m = max(2, int(round(L / 1.1)))
    for j in range(m):
        x0, x1 = -u + L * j / m, -u + L * (j + 1) / m
        cel(B, fr, ('plafo_3', 'plafo_1', 'plafo_0')[i % 3], x0 + .05, x1 - .05, d + .12, top - .12, w - .115, trozo=.9)
    for j in range(m + 1):
        x = -u + L * j / m
        K.caja(B, fr, max(-u, x - .04), min(u, x + .04), 0, top - .06, w - .12, w - .09, P.tabla('crema_feria')[1], 'frl', 'mp_tabla', trozo=2)
    K.bloque(B, 'mp_madera', fr, -u - .05, u + .05, top - .06, top, -w, w, .014, (.80, .66, .50, 1), 'u', 1, trozo=1.2)
    K.tubo(B, fr, [(-u, d + .20, w - .02), (u, d + .20, w - .02)], .02, K.ACERO, 6)
    for j in range(5):                                                           # vasos, botellines y un barreño
        x, z = r.uniform(-u + .25, u - .25), r.uniform(-w + .15, w - .15)
        if j % 2:
            ampolla(B, fr, x, top, z, .23, ('#4a2e14', '#2f4a26')[j % 4 == 1])
        else:
            K.cil(B, fr, x, top, z, .032, .10, K.liso('#dfe2dd', .25), 8, 'v', rt=.040, tapas=(False, False))


def generador(B, ctx, fr, d, L, h, f, i):
    """Grupo electrógeno insonorizado sobre patín: carcasa con sus juntas, rejillas, cuadro de mandos, escape y tomas de corriente."""
    u, w, y, top = L / 2, f / 2, d + .16, d + h
    m, c = P.chapa(('amarillo_feria', 'verde_feria', 'gris_furgon')[i % 3])
    hierro, negro = (.10, .10, .105, .6), (.035, .035, .038, .7)
    K.bloque(B, m, fr, -u + .03, u - .03, y, top, -w + .03, w - .03, .07, c, 'u', 2, trozo=1.0)
    for s in (1, -1):                                                            # patín
        K.caja(B, fr, -u, u, 0, y + .02, s * (w - .14) - .05, s * (w - .14) + .05, hierro, 'frlkt', 'iron', trozo=1.2)
        g = fr if s > 0 else K.sub(fr, 0, 0, 0, yaw=PI)
        z = w - .03
        for x0, x1 in ((-u + .16, -u + .16 + (L - 1.0) * .5 - .04), (-u + .16 + (L - 1.0) * .5 + .04, u - .84)):       # puertas con lamas, bisagras y cierre
            K.caja(B, g, x0, x1, y + .10, top - .14, z - .002, z + .010, K.oscuro(c, 1.08), 'frltb', m)
            K.caja(B, g, x0 + .07, x1 - .07, y + .18, top - .34, z + .010, z + .012, negro, 'f')
            for j in range(7):
                v = y + .20 + (top - .36 - y - .20) * j / 7
                K.caja(B, g, x0 + .06, x1 - .06, v, v + .035, z + .010, z + .030, K.oscuro(c, .85), 'ftb', m, trozo=2)
            K.caja(B, g, x1 - .06, x1 - .02, y + .42, y + .56, z + .010, z + .032, negro, 'frltb')
        if s > 0:                                                                # cuadro de mandos
            K.caja(B, g, u - .72, u - .16, y + .48, top - .16, z, z + .012, negro, 'frltb')
            for x, v, rr, q in ((u - .60, top - .28, .045, '#d9d6cc'), (u - .46, top - .28, .045, '#d9d6cc'), (u - .30, top - .28, .028, '#a3271f')):
                K.cil(B, g, x, v, z + .012, rr, .010, K.liso(q, .3), 9, 'w')
            for x in (u - .60, u - .44, u - .28):                                # tomas
                K.cil(B, g, x, y + .60, z + .012, .040, .045, K.liso(('#1f4f86', '#a3271f')[x < u - .5], .4), 8, 'w')
            K.tubo(B, g, [(u - .44, y + .60, z + .05), (u - .42, y + .40, z + .16), (u - .36, .16, z + .22), (u - .10, .135, z + .34)], .016, GOMA, 5)
        K.cil(B, g, -u + .34, top - .22, z + .001, .075, .004, K.liso('#d9a441', .4), 3, 'w')
    K.cil(B, fr, -u + .42, top, 0, .045, .16, (.16, .13, .11, .6), 9, 'v', tapas=(True, False))
    K.tubo(B, fr, [(-.10, top - .01, 0), (-.07, top + .07, 0), (.07, top + .07, 0), (.10, top - .01, 0)], .016, hierro, 5)


def contenedor_remates(B, ctx, fr, u, w, top, col, i):
    """Puertas con sus barras de cierre, manetas y bisagras; cantoneras de fundición, suelo de horquillas y alguna abolladura de óxido."""
    ace, cant = (.42, .43, .43, .5), K.oscuro(col, .72)
    g = K.sub(fr, u, 0, 0, yaw=PI / 2)                                           # la cara de las puertas
    m = 'mp_metal_pintado'
    K.caja(B, g, -.012, .012, .20, top - .14, .003, .006, (.02, .02, .02, .9), 'f')
    for s in (-1, 1):
        for v in (.62, 1.15, 1.68):                                              # nervios de cada hoja
            K.caja(B, g, min(s * .06, s * (w - .13)), max(s * .06, s * (w - .13)), v, v + .16, .003, .022, K.oscuro(col, .96), 'ftb', m, trozo=2)
        for x in (s * w * .22, s * w * .62):
            K.tubo(B, g, [(x, .14, .048), (x, top - .06, .048)], .019, ace, 4, 'iron')
            for v in (.30, 1.9):
                K.caja(B, g, x - .05, x + .05, v - .025, v + .025, .003, .062, ace, 'frl', 'iron')
            K.caja(B, g, min(x, x + s * .30), max(x, x + s * .30), 1.18, 1.225, .055, .075, ace, 'ftb', 'iron')
        for v in (.45, 1.75):
            K.caja(B, g, s * (w - .055) - .035, s * (w - .055) + .035, v - .05, v + .05, .0, .032, K.oscuro(col, .8), 'frl', m)
    e = .012                                                                     # cantoneras con su ojal
    for su in (-1, 1):
        for sw in (-1, 1):
            for v0, v1 in ((0, .13), (top - .11, top)):
                x0, x1 = (u - .17, u + e) if su > 0 else (-u - e, -u + .17)
                z0, z1 = (w - .16, w + e) if sw > 0 else (-w - e, -w + .16)
                K.caja(B, fr, x0, x1, v0 + .0, v1 + (e if v1 == top else 0), z0, z1, cant, ('f' if sw > 0 else 'k') + ('r' if su > 0 else 'l') + 't', 'iron')
                K.caja(B, fr, (x0 + x1) / 2 - .045, (x0 + x1) / 2 + .045, (v0 + v1) / 2 - .028, (v0 + v1) / 2 + .028, z1 if sw > 0 else z0 - .001, z1 + .001 if sw > 0 else z0, (.02, .02, .02, .9), 'f' if sw > 0 else 'k')
    for sw in (1, -1):                                                           # huecos de las horquillas
        for x in (-.75, .75):
            K.caja(B, fr, x - .16, x + .16, .02, .11, sw * w - .001, sw * w + .001, (.02, .02, .02, .9), 'f' if sw > 0 else 'k')
    if i % 3 == 0:
        K.calca(B, ('pintada_a', 'correfoc', 'havaneres')[(i // 3) % 3], K.sub(fr, 0, 0, w + .004), -u * .3, 1.15, .004)


def pie_portada(B, ctx, fr, x, d, s):
    """Pie de la portada: cajón pintado con sus cuarterones, lona de rayas recogida y lastre."""
    c = P.tabla('rojo_feria' if s > 0 else 'azul_feria')[1]
    K.caja(B, fr, x - .29, x + .29, 0, d + 1.05, -.29, .29, c, 'frlk', 'mp_tabla', trozo=1.2)
    for v0, v1, e in ((d + 1.05, d + 1.11, .33), (d + .02, d + .12, .31)):
        K.caja(B, fr, x - e, x + e, v0, v1, -e, e, P.tabla('crema_feria')[1], 'frlktb', 'mp_tabla')
    for yaw in (0, PI / 2, PI, -PI / 2):
        cel(B, K.sub(fr, x, 0, 0, yaw=yaw), 'plafo_1' if s > 0 else 'plafo_2', -.25, .25, d + .16, d + 1.01, .293)
        g = K.sub(fr, x, 0, 0, yaw=yaw)
        q = [(-.25, d + 1.12), (.25, d + 1.12), (.25, d + 2.25), (-.25, d + 2.25)]
        P.rayas(B, [g.p(a, v, .24) for a, v in q], ('rojo_feria' if s > 0 else 'azul_feria', 'crema_feria'), .125, .05 if ctx.noche else 0)


# ------------------------------------------------------------------------------------------------ lo suelto
def _obox(ctx, B):
    """Cajas de colisión ya puestas, como (centro, medio largo, medio ancho, seno, coseno, base, techo)."""
    return [(c['center'], c['size'][0] / 2, c['size'][2] / 2, math.sin(c['yaw']), math.cos(c['yaw']), c['center'][1], c['center'][1] + c['size'][1]) for c in B.colliders if c['kind'] == 'obox' and c.get('solid', True)]


def _dentro(cajas, x, z, y, r):
    for c, a, e, s, k, y0, y1 in cajas:
        dx, dz = x - c[0], z - c[2]
        if abs(dx) + abs(dz) < 14 and y1 > y + .25 and y0 < y + 1.6 and abs(dx * k - dz * s) < a + r and abs(dx * s + dz * k) < e + r:
            return True
    return False


HILOS_CORRO = [((9.6, -31.0, 5.05), (30.6, -49.3, 4.0), 19), ((29.4, -31.0, 5.05), (12.5, -53.5, 4.0), 19), ((6.4, -42.3, 4.0), (35.8, -41.4, 4.0), 19), ((-.6, -42.0, 3.9), (6.4, -42.3, 4.0), 4), ((35.8, -41.4, 4.0), (40.6, -42.0, 3.9), 3)]


def hilos_corro(B, ctx):
    """Bombillas sobre las mesas: de las torres de sonido a los puestos de enfrente y de palmera a palmera. Nada choca: todo va por encima de 2,6 m."""
    y = lambda x, z: float(ctx.suelo(x, z))                                      # noqa: E731
    for x, z in ((30.6, -49.3), (12.5, -53.5), (-.6, -42.0), (40.6, -42.0)):     # palo sujeto a la espalda del puesto
        B.tube('mp_metal_pintado', [(x, y(x, z) + 2.4, z), (x, y(x, z) + 4.1, z)], .022, seg=5, color=K.pint('#d9d4c6'), mode='vc')
    for k, (a, c, n) in enumerate(HILOS_CORRO):
        p, q = [(o[0], y(o[0], o[1]) + o[2], o[1]) for o in (a, c)]
        L = math.dist(p, q)
        m = max(3, int(L / 2.6))
        P = [tuple(p[i] + (q[i] - p[i]) * t - (4 * .036 * L * t * (1 - t) if i == 1 else 0) for i in range(3)) for t in (j / m for j in range(m + 1))]
        B.tube('plastic', P, .009, seg=3, color=(.02, .02, .02, .7), mode='vc')
        e = (-(q[2] - p[2]) / L, 0.0, (q[0] - p[0]) / L)
        for j in range(n):
            t = (j + .5) / n * m
            i, f = min(int(t), m - 1), t - min(int(t), m - 1)
            o = [P[i][h] + (P[i + 1][h] - P[i][h]) * f for h in range(3)]
            bola(B, (o[0], o[1] - .09, o[2]), .058, (1.0, .74, .36, .55) if ctx.noche else (.9, .85, .7, .4), 'emit' if ctx.noche else 'flat', 'nb' if ctx.noche else 'vc', e)
        for t in ((.25, .55, .82) if n > 10 else ()):                            # charco cálido: solo para el horno, en juego no cuesta nada
            o = P[int(round(t * m))]
            ctx.luz(o[0], o[1] - .35, o[2], color=(1.0, .70, .38), intensidad=26, radio=12)


def construir(B, ctx):
    """Bombonas, cajas y papeleras pegadas a los puestos (solo donde detrás queda paso de sobra) y el suelo de delante: pisado, con papeles y confeti."""
    from . import pz_juego as J
    from . import suciedad as S
    hilos_corro(B, ctx)
    cajas, cuantos = _obox(ctx, B), {}
    paso, S.PASO = S.PASO, .60

    def pon(pid, fr, u, w, lado, yaw, libre=1.95, **kw):
        """El objeto en (u, w) del marco, si nada lo pisa y si, alejándose de la pieza (lado = (du, dw)), queda paso."""
        x, _, z = fr.p(u, 0, w)
        y = float(ctx.suelo(x, z))
        if _dentro(cajas, x, z, y, .16) or any(math.hypot(q['pos'][0] - x, q['pos'][2] - z) < (.45 if q['id'] in PEQUES else 1.0) for q in ctx.props if q['id'] != 'mp_seto_1m' and q['id'] not in GRANDES):
            return False
        for t in np.arange(.55, .55 + libre, .3):
            p = fr.p(u + lado[0] * t, 0, w + lado[1] * t)
            if _dentro(cajas, p[0], p[2], float(ctx.suelo(p[0], p[2])), .12):
                return False
        if ctx.prop(pid, x, z, yaw, **kw):
            cuantos[pid] = cuantos.get(pid, 0) + 1
            return True
        return False
    for k, p in enumerate(J.PIEZAS):
        if p[0] not in ('caseta', 'doble', 'remolque', 'barra', 'telon'):
            continue
        r = b.azar('suelto', k)
        L, h, f = J.CLASES[p[0]]
        a = math.radians(p[3])
        fr, d = J.marco(ctx, p[1], p[2], a, L, f)
        u, w = L / 2, f / 2
        if p[0] in ('caseta', 'doble', 'remolque'):
            s = r.choice((-1, 1))
            if r.random() < .75:
                for j in range(r.choice((1, 2, 2))):
                    pon('butane_bottle_01', fr, s * (u - .28 - .36 * j), -w - .19, (0, -1), r.uniform(0, 6))
            x = -s * (u - r.uniform(.5, .9))
            if pon('mp_caixo', fr, x, -w - .27, (0, -1), a + PI + r.uniform(-.15, .15)) and r.random() < .6:
                q = ctx.props[-1]
                ctx.prop('mp_caixo', q['pos'][0], q['pos'][2], q['yaw'] + r.uniform(-.25, .25), y=q['pos'][1] + .32)
                cuantos['mp_caixo'] += 1
            if r.random() < .55:
                pon('crate_fruit_02', fr, x + s * .75, -w - .22, (0, -1), a + r.uniform(-.3, .3))
            if k % 4 == 1:
                pon('mp_papelera', fr, s * (u - .3), w + .30, (0, 1), a, 2.4)
            # suelo de delante y de detrás
            for j in range(3 if L > 5 else 2):
                q = fr.p(r.uniform(-u, u), 0, w + r.uniform(.5, 1.7))
                S.pega(B, ctx, 'taca', q[0], q[2], r.uniform(0, 6), r.uniform(.8, 1.3), .55, tinte=(.62, .50, .38))
                q = fr.p(r.uniform(-u, u), 0, w + r.uniform(.35, 1.6))
                S.pega(B, ctx, ('confeti', 'papers', 'burilles')[(j + k) % 3], q[0], q[2], r.uniform(0, 6), r.uniform(.7, 1.0), .9)
            q = fr.p(r.uniform(-u * .6, u * .6), 0, -w - .7)
            S.pega(B, ctx, 'papers', q[0], q[2], r.uniform(0, 6), .8, .8)
            q0, q1 = fr.p(s * u * .4, 0, -w - .10), fr.p(s * u * .4 + r.uniform(-2.5, 2.5), 0, -w - r.uniform(1.4, 2.6))
            cable(B, ctx, q0[0], q0[2], q1[0], q1[2], r)
    for i, p in enumerate(J.PIEZAS):                                              # algún palé suelto junto a las pilas
        if p[0] == 'pales' and i % 2 == 0:
            fr, d = J.marco(ctx, p[1], p[2], math.radians(p[3]), 1.3, 1.1)
            for s in (1, -1):
                if pon('mp_palet', fr, s * 1.35, .1, (s, 0), math.radians(p[3]) + .3 * s, 2.2, apoyo=(.7, 1.1)):
                    break
    for i, p in enumerate(J.PIEZAS):                                              # material de obra por el suelo del solar: nada pasa de un palmo de alto
        if p[0] != 'contenedor' or not (62 < p[1] < 98 and -116 < p[2] < -66):
            continue
        r = b.azar('solar', i)
        a = math.radians(p[3])
        fr, d = J.marco(ctx, p[1], p[2], a, *[J.CLASES['contenedor'][k] for k in (0, 2)])
        u, w = J.CLASES['contenedor'][0] / 2, J.CLASES['contenedor'][2] / 2
        s = 1 if i % 2 else -1
        for k in range(4):                                                       # tablones
            q = fr.p(-u * .35 + r.uniform(-.25, .25), 0, s * (w + .28 + .20 * (k % 3)))
            y = float(ctx.suelo(q[0], q[2])) + .02 + .035 * (k == 3)
            g = K.sub(b.Frame((q[0], y, q[2]), fr.U, (0.0, 1.0, 0.0), fr.W), 0, 0, 0, yaw=r.uniform(-.06, .06))
            c = r.uniform(.45, .85)
            K.caja(B, g, -1.3, 1.3, -.03, .030, -.09, .09, (c, c * .87, c * .72, 1), 'frlkt', 'mp_madera', trozo=1.4)
        for k in range(7):                                                       # haz de varilla corrugada
            q0, q1 = fr.p(u * .15 + r.uniform(-.1, .1), 0, s * (w + .22 + .024 * k)), fr.p(u * .15 + 2.6 + r.uniform(-.2, .3), 0, s * (w + .22 + .026 * k + r.uniform(-.03, .05)))
            B.tube('flat', [(q[0], float(ctx.suelo(q[0], q[2])) + .02 + .012 * (k % 2), q[2]) for q in (q0, q1)], .011, seg=4, color=(.20, .115, .07, .8), mode='vc')
        q = fr.p(-u - .75, 0, -s * .35)                                          # montón de arena arrimado al testero
        n, A, C = 14, [], []
        for j, (e, h) in enumerate(((0, .28), (.38, .24), (.74, .10), (1.0, -.02))):
            A.append([])
            for k in range(n + 1):
                t = math.tau * (k % n) / n
                x, z = q[0] + .95 * e * (1 + .12 * math.sin(3 * t + i)) * math.cos(t), q[2] + .95 * e * (1 + .12 * math.sin(3 * t + i)) * math.sin(t)
                A[-1].append((x, float(ctx.suelo(x, z)) + h, z))
            C.append([(1.0, .92, .78, 1)] * (n + 1))
        K.rejilla(B, 'mp_tierra', A, C, lambda j, k: (A[j][k][0], A[j][k][2]), True)
        B.tri_count += 2 * n * 3
        for k in range(2):
            q = fr.p(r.uniform(-3, 3), 0, s * (w + r.uniform(2.0, 3.6)))
            S.pega(B, ctx, 'rodada', q[0], q[2], -a + r.uniform(-.3, .3), 1.2, .8)
    S.PASO = paso
    print(f'[feria] sueltos: {cuantos}')


PEQUES = ('butane_bottle_01', 'mp_caixo', 'crate_fruit_02', 'mp_papelera')
GRANDES = ('mp_furgon_01', 'mp_camion_01', 'fence_panel_01', 'mp_guirnalda')
