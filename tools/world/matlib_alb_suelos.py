"""Suelos y firmes de Albanchez. Los ids son contrato: la geometría ya los usa.

Todas las fuentes (alb_src_*) las hace tools/world/albanchez/texturas/suelos.py; medidas y uso en docs/maps/albanchez/MATERIALES.md.
"""
MATERIALS = {
    # calles: adoquín de hormigón octógono + cuadrado (en forma de cerradura), rojo apagado con piezas gris oscuro sueltas
    'alb_adoquin_rojo': dict(src='alb_src_adoquin_rojo', antitile=[12, 12], tile=2.7, res=2048, surface='cobble', ground=True, tint=True, rough=1.0, normal=1.0, like='paving',
                             pom=0.0038, detail='concrete', detailTile=0.45, detailStrength=0.8),
    # el mismo aparejo en gris: bandas centrales, franjas transversales y bordes. Misma trama, fase y alturas que el rojo
    'alb_adoquin_gris': dict(src='alb_src_adoquin_gris', antitile=[12, 12], tile=2.7, res=2048, surface='cobble', ground=True, tint=True, rough=1.0, normal=1.0, like='paving',
                             pom=0.0038, detail='concrete', detailTile=0.45, detailStrength=0.8),
    # canto rodado gris azulado tomado con mortero (fuente y lavadero)
    'alb_canto':        dict(src='alb_src_canto', tile=2.3, res=1536, surface='cobble', ground=True, tint=True, rough=1.0, normal=1.0, like='cobble',
                             pom=0.0075, detail='stone', detailTile=0.38, detailStrength=0.35),
    # travertino beige-miel a rompejuntas (Plaza de España y sus muretes)
    'alb_losa':         dict(src='alb_src_losa', tile=3.9, res=2048, surface='tile', ground=True, tint=True, rough=1.0, normal=1.0, like='sidewalk',
                             wear=dict(dirt=0.45, wet=1.0, gum=0.10), detail='stone', detailTile=0.38, detailStrength=0.25),
    # hormigón de rampas y pistas: árido visto, rombos de malla medio borrados, junta cada 3,7 m
    'alb_hormigon':     dict(src='alb_src_hormigon', antitile=[60, 1], tile=3.7, res=1536, surface='concrete', ground=True, tint=True, rough=1.0, normal=1.0, like='concrete_floor',
                             detail='concrete', detailTile=0.45, detailStrength=0.9),
    # cemento fratasado de escalones, umbrales y rampas de acceso
    'alb_cemento':      dict(src='alb_src_cemento', antitile=True, tile=2.2, res=1536, surface='concrete', ground=True, tint=True, rough=1.0, normal=1.0, like='concrete_floor',
                             detail='concrete', detailTile=0.45, detailStrength=0.6),
    # tierra parda de esquisto con lajas sueltas y hierba seca
    'alb_tierra':       dict(src='alb_src_tierra', antitile=True, lum=0.150, tile=3.6, res=1536, surface='dirt', ground=True, tint=True, rough=1.0, normal=1.0, like='dirt',
                             pom=0.012, detail='stone', detailTile=0.38, detailStrength=0.6),
    # piedra seca de bancal (para muros)
    'alb_bancal':       dict(src='alb_src_bancal', tile=4.1, res=1536, surface='concrete', tint=True, rough=1.0, normal=1.0, like='stone', contrast=1.0,
                             pom=0.024, detail='stone', detailTile=0.38, detailStrength=0.8),
}
FLAT = {}
