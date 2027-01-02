"""Tarima de madera del paseo de las calas (mismo formato que matlib_mp_suelos.py). Sale de miami_platja/texturas/tarima.py.

`mp_tarima`: tablas de pino tratado de 15 cm de paso que corren por U, estriadas, con sus tornillos cada 60 cm. UV0 en metros, sin escalar; las
piezas empiezan en V = 0: junta cada 0,15 m. Tinte de COLOR_0 = color buscado / media de la ficha. COLOR_0.a = 1 limpia; menos, arena (llena primero
juntas y estrías).
"""
MATERIALS = {
    'mp_tarima': dict(src='mp_tarima', celdas=[1, 16], tile=2.4, res=1536, surface='wood', ground=True, tint=True, rough=1.0, normal=1.0, like='wood',
                      pom=0.0110, wear=dict(dirt=0.45, wet=1.0, gum=0.04), detail='mp_wood', detailTile=0.5, detailStrength=0.35),
}
FLAT = {}
