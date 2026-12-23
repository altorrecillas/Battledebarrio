"""Banco de las piezas de base.py sobre una cuesta real:  build_map.py … --only prueba  (no forma parte del mapa)."""
import math

from lvl import building as BLD

from . import base as b

ST = dict(base='none', base_h=0.0, tint=(0.95, 0.95, 0.92), plaster='alb_cal', trim=(0.9, 0.88, 0.84), frame=(0.35, 0.2, 0.1),
          windows='blinds', blind=(0.8, 0.8, 0.78), shutter=(0.3, 0.2, 0.12), surround=False, door=(0.3, 0.16, 0.08),
          quoins=False, bands=False, pipe_color=(0.6, 0.6, 0.6))


def construir(B, ctx):
    y = ctx.suelo
    casa = [(4.0, -6.0), (12.0, -4.5), (11.0, 5.0), (3.5, 4.0)]
    assert b.area(casa) > 0
    # suelo con el hueco de la casa
    b.tapa(B, 'alb_adoquin_rojo', [[(-14, -16), (20, -16), (20, 16), (-14, 16)], casa], y, paso=1.0)
    alero = max(float(y(*p)) for p in casa) + 5.6
    n = len(casa)
    nor = [((casa[(i + 1) % n][1] - casa[i][1]) / math.dist(casa[i], casa[(i + 1) % n]),
            -(casa[(i + 1) % n][0] - casa[i][0]) / math.dist(casa[i], casa[(i + 1) % n])) for i in range(n)]
    r = 0.06
    for i in range(n):
        a, c = casa[i], casa[(i + 1) % n]
        umbral = float(y((a[0] + c[0]) / 2, (a[1] + c[1]) / 2)) + 0.12
        fr, W = b.marco(a, c, umbral)
        s = [(W * k / 8, float(y(*fr.p(W * k / 8, 0, 0.05)[::2])) - umbral) for k in range(9)]
        puerta = b.Op('door', W / 2 - 0.5, 0.0, W / 2 + 0.5, 2.1)
        ven = [b.Op('window', 1.2, 1.1, 2.1, 2.3), b.Op('window', W - 2.2, 3.6, W - 1.3, 4.8)]
        arco = [] if i else [b.arco(W - 2.9, 0.4, W - 1.5, 1.7, 0.7)]
        d0 = b.recorte_esquina(nor[i], nor[(i + 1) % n], r)        # el extremo izquierdo visto desde fuera es c
        d1 = b.recorte_esquina(nor[i - 1], nor[i], r)
        top = b.zocalo(B, 'alb_zocalo', fr, W, s, 0.8, [puerta], u=(d0, W - d1), tinte=(0.7, 0.7, 0.7))
        b.muro(B, 'alb_cal', fr, W, [(u, v - 0.05) for u, v in top], alero - umbral, [puerta, *ven, *arco], u=(d0, W - d1))
        b.esquina(B, 'alb_cal', c, nor[i], nor[(i + 1) % n], float(y(*c)) - 0.3, alero, r)
        BLD.reveal(B, fr, puerta, 0.3, 'alb_cal', (1, 1, 1))
        BLD.door_unit(B, fr, puerta, ST, b.azar('p', i))
        for o in ven:
            BLD.reveal(B, fr, o, 0.28, 'alb_cal', (1, 1, 1))
            BLD.window_unit(B, fr, o, 0.28, ST, b.azar('v', i, o.u0))
            BLD.grille(B, fr, o)
        b.desgaste(B, fr, W, i, [puerta, *ven])
    b.tapa(B, 'alb_teja', [casa], alero, colision='tile')
    b.murete(B, [(-10, -12), (-9, -2), (-6, 6), (-9, 13)], y, 0.9)
    b.murete(B, [(14, -12), (18, -12), (18, -7), (14, -7)], y, 0.6, 0.35, 'alb_esquisto', horizontal=True, cerrado=True)
    b.baranda(B, [(-9.0, float(y(-9.0, -2)) + 0.96, -2), (-6.0, float(y(-6, 6)) + 0.96, 6)], 0.9)
    ctx.prop('orange_tree_01', -3, 10)
    ctx.cobertura(-8.4, -4, 1, 0)
