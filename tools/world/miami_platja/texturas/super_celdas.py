"""Atlas impreso del supermercado y las tiendas de la plaza (material mp_super): reparto y medidas. Lo dibuja super_dibujo.py; lo usan pz_v_super.py y pz_v_oeste.py.
Mismo trato que mp_bazar: opaco, a dos caras, COLOR_0.rgb tiñe y COLOR_0.a = rugosidad. Todo inventado: nombres de cosas, no de marcas.
Si cambia una celda hay que volver a dibujar y a compilar: el reparto se mueve entero."""
from signs_mp import Atlas

FRENTES = ('cereals', 'galetes', 'conserves', 'olis', 'pasta', 'sucs', 'vins', 'neteja', 'sprais', 'paper', 'xips', 'lactis', 'embotits', 'refrescos')   # género visto de frente: 1 m de balda
FRUITA = ('taronges', 'tomaquets', 'enciams', 'pebrots', 'llimones', 'pomes', 'patates', 'alberginies')                                                      # caja de 60 × 40 vista desde arriba

SUPER = Atlas('mp_super', 2048, 1280, {
    **{'g_' + k: (360, 116, 1.0) for k in FRENTES},
    **{'f_' + k: (168, 112, .60) for k in FRUITA},
    'm_peix': (360, 210, 1.2), 'm_carn': (360, 210, 1.2), 'm_congelats': (400, 256, 1.4),
    'r_1': (300, 100, 1.2), 'r_2': (300, 100, 1.2), 'r_3': (300, 100, 1.2), 'r_4': (300, 100, 1.2),
    'o_sindria': (200, 280, .70), 'o_estiu': (200, 280, .70), 'o_peix': (200, 280, .70), 'horari': (150, 200, .30),
    's_clients': (180, 250, .60), 's_alcada': (130, 130, .60), 's_carros': (240, 150, .80), 's_carrega': (240, 150, .80), 's_reservat': (130, 180, .42),
    'b_perruqueria': (420, 260, 2.6), 'b_bicis': (420, 260, 2.6), 'b_fruiteria': (420, 260, 2.6), 'b_finques': (400, 250, 1.6),
    'comptadors': (220, 200, 1.1), 'aigua': (200, 170, 1.2), 'caixa_gregal': (150, 110, .5), 'menu_forn': (220, 280, .75),
})
