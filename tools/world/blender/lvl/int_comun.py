"""Piezas comunes de los interiores de Calle del Sol (int_bar.py, int_casa.py, int_mercado.py).

Aquí solo lo que usan los tres; cada módulo tiene sus propios muebles. Coordenadas del juego (x este, y arriba, z sur).
"""
import math
import os
import sys

from .geo import Frame

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..'))
import atlas_interiores as AI  # noqa: E402


def marco(p, yaw=0.0):
    """Marco local con origen en p: u a la derecha de quien lo mira de frente, v arriba, w hacia quien lo mira.
    yaw 0 = el frente mira a +Z (convenio del kit)."""
    c, s = math.cos(yaw), math.sin(yaw)
    return Frame(tuple(p), (c, 0.0, -s), (0.0, 1.0, 0.0), (s, 0.0, c))


def lamina(B, nombre, fr, u, v, w=0.006, ancho=None, alto=None, color=(1, 1, 1), rug=0.45, mode='vc', parte=(0, 0, 1, 1)):
    """Pega la celda «nombre» del atlas «estancias» en el plano w del marco, centrada en (u, v). Sin medidas usa las de la celda."""
    W, H = AI.medida(nombre)
    a, h = (ancho or W) / 2, (alto or H) / 2
    u0, v0, u1, v1 = AI.uv(nombre, *parte)
    B.quad_uv('estancias', [fr.p(u - a, v - h, w), fr.p(u + a, v - h, w), fr.p(u + a, v + h, w), fr.p(u - a, v + h, w)],
              [(u0, v0), (u1, v0), (u1, v1), (u0, v1)], (*color, rug), mode)


def rejilla(B, mat, P, C, uv, suave=True):
    """Rejilla P[fila][columna] con un color rgba por punto C[fila][columna] y uv(fila, columna)."""
    n = len(P[0])
    b = B._bucket_for(mat, 'vc', [P[0][0]])
    polys = [(j * n + i, j * n + i + 1, (j + 1) * n + i + 1, (j + 1) * n + i) for j in range(len(P) - 1) for i in range(n - 1)]
    k = len(b.col)
    b.add_shared([p for f in P for p in f], polys, [[uv(q // n, q % n) for q in pl] for pl in polys], (1, 1, 1, 1), suave)
    b.col[k:] = [x for pl in polys for q in pl for x in C[q // n][q % n]]


def uv_lona(ancho, alto):
    """Tela lisa del atlas de toldos (fila de arriba, bajo el pespunte): fracciones de ancho y alto → uv, con el tejido a su tamaño."""
    return lambda s, t: (s * ancho, 0.892 + 0.09 * min(1.0, t * alto / 0.75))


def portada(B, i, fr, u, v, w=0.006, giro=0.0, rug=0.35, color=(1, 1, 1)):
    """Revista de 21 × 28 cm con la portada i del atlas (0…17), centrada en (u, v) y ladeada `giro` radianes."""
    u0, v0, u1, v1 = AI.uv_portada(i)
    c, s = math.cos(giro), math.sin(giro)
    B.quad_uv('estancias', [fr.p(u + a * c - b * s, v + a * s + b * c, w) for a, b in ((-0.105, -0.14), (0.105, -0.14), (0.105, 0.14), (-0.105, 0.14))],
              [(u0, v0), (u1, v0), (u1, v1), (u0, v1)], (*color, rug), 'vc')


def cuadro(B, nombre, fr, u, v, moldura=0.035, fondo=0.025, color=(0.16, 0.09, 0.045, 1), cristal=True, ancho=None, alto=None, mat='varnish'):
    """Lámina enmarcada, colgada en el plano w = 0 del marco. Moldura de cuatro listones y lámina hundida 8 mm."""
    W, H = AI.medida(nombre)
    a, h = (ancho or W) / 2, (alto or H) / 2
    m = moldura
    for (x0, x1, y0, y1, caras) in ((u - a - m, u + a + m, v + h, v + h + m, 'frltb'), (u - a - m, u + a + m, v - h - m, v - h, 'frltb'),
                                    (u - a - m, u - a, v - h, v + h, 'frl'), (u + a, u + a + m, v - h, v + h, 'frl')):
        B.box_frame(mat, fr, x0, x1, y0, y1, 0.0, fondo, color, 'vc', faces=caras)
    lamina(B, nombre, fr, u, v, fondo - 0.008, 2 * a, 2 * h, rug=0.10 if cristal else 0.6)
