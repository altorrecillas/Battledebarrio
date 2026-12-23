"""Ladera y sierra que rodean Albanchez. Las dos primeras son el horizonte (mallas con `backdrop`); las otras dos, su detalle de cerca.

Las cuatro las hace tools/world/albanchez/texturas/sierra.py; las pinta src/world/farTerrain.js (kind: 'terrain'), con cualquiera de los
dos ids: el sombreador mira la posición en el mundo, mezcla las dos imágenes donde se juntan y no usa la UV0.
origen: x, z del mundo en la esquina noroeste de la imagen; tile: su lado en metros (los mismos MARCOS de scripts/malla_sierra.py).
Canales: normal = la del terreno en el mundo (R este, G norte); orm = cielo visible, rugosidad, sol directo.
"""
MATERIALS = {
    'alb_sierra_cerca': dict(src='alb_sierra_cerca', kind='terrain', origen=[-1200.46, -1199.05], tile=2400.0, res=4096, nor_res=2048, orm_res=512, surface='dirt', tint=True,
                             rough=1.0, normal=1.0, like='dirt'),
    'alb_sierra_lejos': dict(src='alb_sierra_lejos', kind='terrain', origen=[-8700.46, -4750.05], tile=13600.0, res=4096, nor_res=2048, orm_res=512, surface='dirt', tint=True,
                             rough=1.0, normal=1.0, like='dirt'),
    # vistas desde arriba, para repetir en planta: pasto seco con china y lajas, y matorral cerrado con calvas
    'alb_monte_suelo':  dict(src=None, gen='alb_monte_suelo', tile=11.3, res=2048, surface='dirt', ground=True, tint=True, rough=1.0, like='dirt'),
    'alb_monte_mata':   dict(src=None, gen='alb_monte_mata', tile=17.9, res=2048, surface='dirt', ground=True, tint=True, rough=1.0, like='dirt'),
}
FLAT = {}
