"""Rótulos y calcas de Albanchez: dos atlas propios (tools/world/albanchez/texturas/rotulos.py y calcas.py).

El reparto de cada atlas y sus medidas en metros están en signs_albanchez.py y decals_albanchez.py; las UV van de 0 a 1 (tile = 1).
"""
import signs_albanchez as _SA

MATERIALS = {
    # placas de calle, números de portal, reloj, señales, buzones, panel del sendero y carteles. Opaco, a dos caras
    'alb_rotulos': dict(src='alb_src_rotulos', tile=1.0, res=2048, surface='metal', tint=True, rough=1.0, normal=1.0, like='signs'),
    # tapas, rejilla, chorretones, humedad, desconchones, grietas, remiendos, óxido, verdín, hojas, tierra y números a brocha
    'alb_calcas': dict(src=None, gen='alb_calcas', tile=1.0, res=2048, surface='concrete', tint=True, rough=1.0, normal=1.0, like='decals',
                       detail='concrete', detailTile=0.06, detailStrength=0.45),      # grano fino de cerca: 0,06 del atlas ≈ 123 px
}
FLAT = {}

celda = _SA.celda      # celda(tipo, texto) → u0, v0, u1, v1: lo que pide lvl_albanchez/casas.py
