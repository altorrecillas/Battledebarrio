"""Calcas de Albanchez: reparto del atlas `alb_calcas` (2048²) y medidas reales de cada pieza. Lo dibuja tools/world/albanchez/texturas/calcas.py.

    from decals_albanchez import RECTS, TAM, PERIODICAS, rect_uv, celda
    u0, v0, u1, v1 = rect_uv('tapa_agua')        UV de Blender (v hacia arriba)
    ancho, alto = TAM['tapa_agua']               metros a los que está dibujada; se puede variar ±20 % sin que cante

Van en un cuadro a 3-5 mm de la pared o del suelo, con `alb_calcas` en modo 'vc': COLOR_0.rgb tiñe y COLOR_0.a las desvanece.
Las de PERIODICAS casan consigo mismas por los lados: se ponen una tras otra a lo largo de un muro, sin separación.
Las parejas _a/_b de alero, humedad y tierra acaban igual por los lados: se pueden alternar en cualquier orden.
"""
import re

ATLAS = 2048
MARGEN = 8            # píxeles de repetición a cada lado de las periódicas, para que la junta no coja color de la celda vecina
RECTS, TAM = {}, {}


def _p(nombre, x, y, w, h, an, al):
    RECTS[nombre] = (x, y, x + w, y + h)
    TAM[nombre] = (an, al)


# fila 1: tapas grandes y chorretones de alero
_p('tapa_saneamiento', 0, 0, 512, 512, 0.70, 0.70)
_p('tapa_agua', 512, 0, 512, 512, 0.70, 0.70)
_p('churrete_alero_a', 1024, 0, 512, 336, 2.82, 1.85)
_p('churrete_alero_b', 1536, 0, 512, 336, 2.82, 1.85)
_p('pie_comido', 1024, 336, 512, 176, 1.6, 0.55)         # cal que se cae a escamas al pie del muro; el canto de abajo es el suelo o el zócalo
_p('colillas', 1536, 336, 176, 176, 0.45, 0.45)          # colillas, cáscaras de pipas y algún chicle
_p('papeles', 1712, 336, 176, 176, 0.60, 0.60)           # papeles arrugados sin nada escrito
_p('aire_chorro', 1888, 336, 160, 176, 0.80, 0.88)       # lo que gotea un aparato de aire
# fila 2: otras piezas de suelo
_p('tapa_alumbrado', 0, 512, 384, 384, 0.62, 0.62)      # la tapa mide 0,42; alrededor, su corona de mortero
_p('aro_mortero', 384, 512, 384, 384, 0.96, 0.96)
_p('parche_suelo', 768, 512, 384, 384, 1.20, 1.20)
_p('hojas_a', 1152, 512, 384, 384, 1.20, 1.20)
_p('rejilla', 1536, 512, 512, 235, 0.98, 0.45)
_p('cal_borde', 1536, 752, 512, 144, 2.0, 0.56)
# fila 3: humedades y verdín
_p('humedad_a', 0, 896, 512, 256, 2.4, 1.2)
_p('humedad_b', 512, 896, 512, 256, 2.4, 1.2)
_p('verdin_muro', 1024, 896, 512, 256, 1.6, 0.8)
_p('verdin_suelo', 1536, 896, 256, 256, 1.0, 1.0)
_p('cal_gotas', 1792, 896, 256, 256, 0.8, 0.8)
# fila 4: desconchones, grietas y remiendos
_p('desconchon_a', 0, 1152, 256, 256, 0.75, 0.75)
_p('desconchon_b', 256, 1152, 256, 256, 0.55, 0.55)
_p('desconchon_c', 512, 1152, 256, 256, 0.40, 0.40)
_p('grieta_a', 768, 1152, 256, 256, 1.1, 1.1)
_p('grieta_mapa', 1024, 1152, 256, 256, 0.9, 0.9)
_p('remiendo_a', 1280, 1152, 256, 256, 1.1, 1.1)
_p('remiendo_b', 1536, 1152, 256, 256, 0.8, 0.8)
_p('remiendo_cal', 1792, 1152, 256, 256, 1.0, 1.0)
# fila 5: chorreos sueltos y cosas de rincón
_p('grieta_v', 0, 1408, 128, 384, 0.7, 2.1)
_p('churrete_bajante', 128, 1408, 128, 384, 0.6, 1.8)
_p('churrete_gargola', 256, 1408, 128, 384, 0.7, 2.1)
_p('oxido_a', 384, 1408, 128, 384, 0.28, 0.84)
_p('oxido_b', 512, 1408, 64, 384, 0.10, 0.60)
_p('oxido_c', 576, 1408, 64, 384, 0.10, 0.60)
_p('alfeizar_a', 640, 1408, 256, 192, 1.1, 0.825)
_p('alfeizar_b', 640, 1600, 256, 192, 1.1, 0.825)
_p('aceite_a', 896, 1408, 192, 192, 0.7, 0.7)
_p('aceite_b', 896, 1600, 192, 192, 0.5, 0.5)
_p('sumidero', 1088, 1408, 192, 192, 0.30, 0.30)
_p('tapa_contador', 1088, 1600, 192, 192, 0.30, 0.30)
_p('hojas_rincon', 1280, 1408, 512, 160, 1.6, 0.50)
_p('tierra_rincon', 1280, 1568, 512, 128, 1.6, 0.40)
_p('linea_pintura', 1280, 1696, 512, 96, 2.0, 0.15)
_p('desconchon_bajo', 1792, 1408, 256, 256, 1.0, 1.0)
_p('tacos', 1792, 1664, 256, 128, 0.40, 0.20)
# fila 6: números pintados a brocha (máscara blanca: el color lo pone COLOR_0)
NUMEROS = 32
for _n in range(1, NUMEROS + 1):
    _p(f'pintado_{_n}', (_n - 1) % 32 * 64, 1792 + (_n - 1) // 32 * 64, 64, 64, 0.14, 0.14)
_p('hierba_pie', 0, 1856, 512, 64, 1.6, 0.20)            # mala hierba en la junta de la pared con la calle (canto de arriba: la pared)
_p('hierba_pie_b', 512, 1856, 512, 64, 1.6, 0.20)
_p('oxido_linea', 1024, 1856, 512, 64, 1.6, 0.20)        # goteo de óxido de una baranda o una chapa, a lo largo
_p('chicles', 1536, 1856, 256, 64, 0.80, 0.20)
_p('flecha_pintada', 1792, 1856, 128, 64, 0.30, 0.15)
_p('mancha_goteo', 1920, 1856, 128, 64, 0.30, 0.15)
# fila 7: bordes y cables
_p('cal_borde_b', 0, 1920, 512, 128, 2.0, 0.50)
_p('tierra_rincon_b', 512, 1920, 512, 128, 1.6, 0.40)
_p('grapas_linea', 1024, 1920, 512, 64, 1.2, 0.15)
_p('cable_marca', 1024, 1984, 512, 64, 1.2, 0.15)
for _i, _k in enumerate('abcd'):
    _p(f'cinta_{_k}', 1536 + _i % 2 * 128, 1920 + _i // 2 * 64, 128, 64, 0.20, 0.10)
_p('llave_paso', 1792, 1920, 128, 128, 0.16, 0.16)
_p('musgo_junta', 1920, 1920, 128, 128, 0.5, 0.5)

PERIODICAS = ('churrete_alero_a', 'churrete_alero_b', 'humedad_a', 'humedad_b', 'cal_borde', 'cal_borde_b', 'verdin_muro', 'hojas_rincon',
              'tierra_rincon', 'tierra_rincon_b', 'linea_pintura', 'grapas_linea', 'cable_marca', 'pie_comido', 'hierba_pie', 'hierba_pie_b', 'oxido_linea')
DE_SUELO = ('tapa_saneamiento', 'tapa_agua', 'tapa_alumbrado', 'tapa_contador', 'llave_paso', 'aro_mortero', 'parche_suelo', 'hojas_a', 'rejilla',
            'cal_borde', 'cal_borde_b', 'cal_gotas', 'verdin_suelo', 'aceite_a', 'aceite_b', 'sumidero', 'hojas_rincon', 'tierra_rincon',
            'tierra_rincon_b', 'linea_pintura', 'musgo_junta', 'colillas', 'papeles', 'hierba_pie', 'hierba_pie_b', 'chicles')


def rect_uv(que, inset=1.5):
    """(u0, v0, u1, v1) de una pieza (nombre o rectángulo en píxeles); en las periódicas, justo un periodo."""
    x0, y0, x1, y1 = RECTS[que] if isinstance(que, str) else que
    ix = MARGEN if isinstance(que, str) and que in PERIODICAS else inset
    return (x0 + ix) / ATLAS, 1 - (y1 - inset) / ATLAS, (x1 - ix) / ATLAS, 1 - (y0 + inset) / ATLAS


def celda(tipo, texto=None, inset=1.5):
    """Igual que signs_albanchez.celda: celda('tapa_agua') o celda('pintado', '12'); None si no existe."""
    if tipo == 'pintado':
        m = re.match(r'\s*(\d+)', str(texto or ''))
        tipo = f'pintado_{int(m.group(1))}' if m else None
    return rect_uv(tipo, inset) if tipo in RECTS else None


if __name__ == '__main__':
    R = list(RECTS.items())
    for i, (a, p) in enumerate(R):
        assert p[0] >= 0 and p[1] >= 0 and p[2] <= ATLAS and p[3] <= ATLAS, a
        for b, q in R[i + 1:]:
            assert p[2] <= q[0] or q[2] <= p[0] or p[3] <= q[1] or q[3] <= p[1], (a, b)
    print(len(R), 'calcas;', round(100 * sum((p[2] - p[0]) * (p[3] - p[1]) for _, p in R) / ATLAS ** 2, 1), '% del atlas')
