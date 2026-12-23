"""Atlas «estancias»: lo impreso y lo pintado de los interiores de Calle del Sol (cuadros, carteles, etiquetas, género…).

Lo comparten make_interiores.py (lo dibuja) y el generador del nivel (lvl/int_comun.py coloca las piezas por nombre).
2048 × 2048 px; UV con v hacia arriba. Todo original o inventado: ni marcas, ni obras, ni personas reales.

CELDAS: nombre → (ancho px, alto px, ancho m, alto m). El reparto se calcula aquí y es siempre el mismo para la misma tabla:
si añades una celda, vuelve a dibujar el atlas (make_interiores.py) y a compilar el nivel.
"""
ATLAS = 2048
HUECO = 4                      # px entre celdas; make_interiores.py estira el borde de cada una para llenarlo

CELDAS = {
    # --- paredes de casa y de bar
    'cuadro_marina': (320, 224, 0.80, 0.56), 'cuadro_huerta': (320, 224, 0.70, 0.49), 'cuadro_bodegon': (256, 192, 0.52, 0.39),
    'cuadro_retrato': (160, 208, 0.40, 0.52), 'cuadro_pueblo': (288, 192, 0.60, 0.40), 'cuadro_toros': (224, 320, 0.50, 0.71),
    'foto_boda': (128, 160, 0.20, 0.25), 'foto_equipo': (224, 144, 0.42, 0.27), 'foto_mili': (112, 144, 0.13, 0.17),
    'foto_comunion': (112, 144, 0.13, 0.17), 'foto_barrio': (224, 144, 0.40, 0.26), 'foto_abuelos': (128, 160, 0.20, 0.25),
    'cartel_verbena': (256, 384, 0.50, 0.75), 'cartel_flamenco': (256, 384, 0.50, 0.75), 'cartel_partido': (256, 384, 0.50, 0.75),
    'calendario': (176, 272, 0.30, 0.46), 'reloj': (192, 192, 0.32, 0.32), 'plato_a': (144, 144, 0.26, 0.26), 'plato_b': (144, 144, 0.26, 0.26),
    'pizarra_menu': (256, 384, 0.60, 0.90), 'carta_tapas': (288, 384, 0.70, 0.93), 'loteria': (224, 128, 0.36, 0.21),
    'bufanda': (384, 64, 1.30, 0.22), 'diana': (192, 192, 0.45, 0.45), 'aviso_precios': (128, 176, 0.21, 0.29),
    # --- aparatos
    'tragaperras': (224, 384, 0.60, 1.03), 'futbolin': (384, 224, 1.20, 0.70), 'tele': (320, 180, 0.90, 0.51), 'radio': (192, 96, 0.34, 0.17),
    'tabaco_maquina': (208, 352, 0.62, 1.05), 'nevera_helados': (288, 144, 1.10, 0.55), 'cuadro_electrico': (160, 224, 0.34, 0.48),
    'contador': (112, 160, 0.20, 0.29), 'lavadora': (160, 224, 0.60, 0.84), 'cocina': (176, 176, 0.60, 0.60), 'horno': (176, 144, 0.60, 0.49),
    # --- portal
    'buzones': (320, 192, 1.00, 0.60), 'telefonillo': (80, 176, 0.12, 0.26), 'tablon': (352, 256, 0.90, 0.65), 'aviso_portal': (112, 160, 0.21, 0.30),
    'extintor_placa': (112, 112, 0.21, 0.21), 'salida': (160, 80, 0.30, 0.15), 'aseos': (112, 112, 0.18, 0.18), 'no_fumar': (112, 112, 0.18, 0.18),
    'interruptor': (48, 48, 0.08, 0.08), 'enchufe': (48, 48, 0.08, 0.08),
    # --- telas (sobre geometría con caída)
    'alfombra_a': (384, 256, 2.40, 1.60), 'alfombra_b': (256, 384, 1.20, 1.80), 'colcha': (256, 256, 2.00, 2.00), 'tapete': (128, 128, 0.45, 0.45),
    'hule': (128, 128, 0.40, 0.40), 'cojin': (128, 128, 0.45, 0.45),
    # --- papel, cartón, sacos y latas
    'periodico': (176, 240, 0.29, 0.40), 'revistas': (240, 160, 0.60, 0.40), 'libros_a': (512, 96, 1.10, 0.21), 'libros_b': (512, 96, 1.10, 0.21),
    'carton_a': (240, 176, 0.50, 0.37), 'carton_b': (240, 176, 0.50, 0.37), 'carton_tapa': (240, 176, 0.50, 0.37),
    'saco_harina': (176, 240, 0.45, 0.62), 'saco_patatas': (176, 240, 0.45, 0.62), 'latas_a': (512, 80, 0.90, 0.14), 'latas_b': (512, 80, 0.90, 0.14),
    'botes': (512, 80, 0.90, 0.14), 'garrafa': (112, 144, 0.16, 0.20), 'bidon': (240, 144, 0.90, 0.54),
    # --- mercado
    'puesto_pescaderia': (512, 112, 2.60, 0.57), 'puesto_carniceria': (512, 112, 2.60, 0.57), 'puesto_fruteria': (512, 112, 2.60, 0.57),
    'puesto_encurtidos': (512, 112, 2.60, 0.57), 'puesto_panaderia': (512, 112, 2.60, 0.57), 'puesto_quesos': (512, 112, 2.60, 0.57),
    'precios': (256, 256, 0.48, 0.48),            # 4 × 4 cartelitos de precio de 12 × 12 cm
    'bascula': (112, 112, 0.22, 0.22), 'hielo': (192, 192, 0.60, 0.60), 'papel_cuadros': (128, 128, 0.40, 0.40),
}


def _reparto():
    """Baldas: las celdas por altura descendente (y nombre) de izquierda a derecha."""
    R, x, y, h = {}, HUECO, HUECO, 0
    for n, (w, a, _, _) in sorted(CELDAS.items(), key=lambda k: (-k[1][1], -k[1][0], k[0])):
        if x + w + HUECO > ATLAS:
            x, y, h = HUECO, y + h + HUECO, 0
        R[n] = (x, y, w, a)
        x, h = x + w + HUECO, max(h, a)
    if y + h + HUECO > ATLAS:
        raise ValueError(f'atlas de interiores: no cabe ({y + h} px de alto)')
    return R


RECT = _reparto()              # nombre → (x, y, ancho, alto) en px, y hacia abajo


def uv(nombre, a=0.0, b=0.0, c=1.0, d=1.0):
    """(u0, v0, u1, v1) de la celda, o de su parte a..c (izquierda a derecha) y b..d (de abajo arriba)."""
    x, y, w, h = RECT[nombre]
    m = 0.5                                                        # medio píxel hacia dentro
    u = lambda t: (x + m + (w - 2 * m) * t) / ATLAS
    v = lambda t: 1.0 - (y + h - m - (h - 2 * m) * t) / ATLAS
    return u(a), v(b), u(c), v(d)


# 18 portadas de revista y tebeo en la franja libre del pie del atlas (make_portadas.py); 21 × 28 cm cada una
PORTADAS, PORTADA_PX, PORTADA_Y, PORTADA_M = 18, (108, 144), 1900, (0.21, 0.28)
if max(r[1] + r[3] for r in RECT.values()) + HUECO > PORTADA_Y:
    raise ValueError('atlas de interiores: las celdas pisan la franja de las portadas')


def uv_portada(i):
    w, h = PORTADA_PX
    x = HUECO + (i % PORTADAS) * (w + HUECO)
    return (x + .5) / ATLAS, 1 - (PORTADA_Y + h - .5) / ATLAS, (x + w - .5) / ATLAS, 1 - (PORTADA_Y + .5) / ATLAS


def medida(nombre):
    return CELDAS[nombre][2:]


if __name__ == '__main__':
    print(len(CELDAS), 'celdas; ocupado', round(100 * sum(c[0] * c[1] for c in CELDAS.values()) / ATLAS ** 2, 1), '%; hasta y =',
          max(r[1] + r[3] for r in RECT.values()))
