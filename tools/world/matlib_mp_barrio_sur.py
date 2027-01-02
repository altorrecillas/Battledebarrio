"""Tapias pobres del barrio (mismo formato que matlib_mp_muros.py). Salen de miami_platja/texturas/barrio_sur.py.

`mp_bloque`: bloque gris de hormigón de 40 × 20 con la junta, sin enlucir. Las hiladas empiezan en V = 0 (junta cada 0,20 m) y la llaga, en U = 0.
`mp_canizo`: caña atada con alambre cada 50 cm; la caña corre por V. UV0 en metros. Tinte de COLOR_0 = color buscado / media de la ficha.

`mp_pintadas`: pintadas inventadas, con alfa (calca), de barrio_pintadas.py. PINTADAS: nombre → (x0, y0, x1, y1) en la lámina, de 0 a 1 con la y hacia
abajo, y ancho en metros. En UV0, v = 1 − y. Salvo las de DE_COLOR, van en blanco roto y el color es el de COLOR_0.
"""
MATERIALS = {
    'mp_bloque': dict(src='mp_bloque', celdas=[6, 12], aparejo=0.5, tile=2.4, res=1536, surface='concrete', tint=True, rough=1.0, normal=1.0, like='concrete', contrast=1.0,
                      pom=0.0080, detail='concrete', detailTile=0.33, detailStrength=0.7, fase2=True),
    'mp_canizo': dict(src='mp_canizo', tile=2.0, res=1024, surface='wood', tint=True, rough=1.0, normal=1.0, like='wood', contrast=1.0, pom=0.0120, fase2=True),
    'mp_pintadas': dict(src='mp_pintadas', tile=1, res=2048, surface='concrete', tint=True, rough=1.0, normal=1.0, like='decals', fase2=True),
}
_A = lambda x, y, w, h, m: (x / 2048, y / 2048, (x + w) / 2048, (y + h) / 2048, m)  # noqa: E731
PINTADAS = {
    'brisa': _A(0, 0, 1024, 400, 3.9), 'ola': _A(1024, 0, 1024, 400, 3.8),
    'pez': _A(0, 400, 560, 424, 2.2), 'pulpo': _A(560, 400, 480, 424, 1.9), 'sal': _A(1040, 400, 560, 424, 2.4), 'tizas': _A(1600, 400, 448, 424, 1.4),
    'prohibido': _A(0, 824, 860, 300, 2.9), 'escombros': _A(860, 824, 560, 300, 2.0), 'caracol': _A(1420, 824, 400, 300, 1.5), 'gato': _A(1820, 824, 228, 300, .9),
    'rodillo': _A(0, 1124, 900, 236, 3.6), 'gaviota': _A(900, 1124, 420, 236, 1.2), 'peces': _A(1320, 1124, 420, 236, 1.3), 'marca': _A(1740, 1124, 308, 236, .9),
    **{f'firma_{k}': _A(512 * (i % 4), 1360 + 232 * (i // 4), 512, 232, 1.5) for i, k in enumerate('abcdefgh')},
    'parche': _A(0, 1824, 420, 224, 1.9), 'zigzag': _A(420, 1824, 600, 224, 2.3), 'tachon': _A(1020, 1824, 560, 224, 1.7), 'corazon': _A(1580, 1824, 468, 224, 1.1),
}
# blanco roto: el color lo pone COLOR_0. Las demás ya llevan el suyo
DE_COLOR = ('brisa', 'ola', 'pez', 'pulpo', 'sal', 'tizas')
FLAT = {}
