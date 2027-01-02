"""Muros del mapa de las calas (mismo formato que matlib_mp_muros.py). Salen de miami_platja/texturas/calas_muros.py. UV0 en metros, V hacia abajo; tinte de COLOR_0 = color buscado / media de la ficha.

`mp_pintado`: pintura de fachada sana, al sol, sin desconchones ni regueros que se repitan. Tiene la misma media que `mp_enfoscado`: se cambian sin tocar el tinte.
`mp_bloque_pintado`: bloque de hormigón de 40 × 20 pintado, con la junta marcada. Las piezas empiezan en V = 0 (junta cada 0,20).
`mp_canizo_viejo`: cañizo de caña pelada atada con alambre, de 2,40 de alto: la caña corre por V y un paño de 2,40 no repite. Opaco: por él no se ve.
"""
MATERIALS = {
    'mp_pintado': dict(src='mp_pintado', antitile=True, tile=3.0, res=1536, surface='plaster', tint=True, rough=1.0, normal=1.0, like='plaster', contrast=0.35,
                       detail='mp_plaster', detailTile=0.42, detailStrength=0.6, fase2=True),
    'mp_bloque_pintado': dict(src='mp_bloque_pintado', celdas=[5, 10], aparejo=0.5, tile=2.0, res=1024, surface='concrete', tint=True, rough=1.0, normal=1.0, like='plaster', contrast=0.5,
                      pom=0.0060, detail='mp_concrete', detailTile=0.45, detailStrength=0.6, fase2=True),
    'mp_canizo_viejo': dict(src='mp_canizo_viejo', tile=2.4, res=1536, surface='wood', tint=True, rough=1.0, normal=1.0, like='wood', fase2=True),
}
FLAT = {}
