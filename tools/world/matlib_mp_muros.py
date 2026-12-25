"""Muros, terrazo, metal, lona y madera de los mapas de costa (ids `mp_`; mismo formato que matlib.py). Los ids son contrato.

`celdas` y `aparejo`: como en matlib_mp_suelos.py.

Todo sale de tools/world/miami_platja/texturas/muros.py; medidas, tintes y colocación, en docs/maps/miami_platja/MATERIALES.md.
UV0 en metros, V hacia abajo. Tinte de COLOR_0 = color buscado / media de la ficha, en lineal (solo oscurece).
"""
MATERIALS = {
    # enfoscado fratasado y pintado, casi blanco: el beige del edificio es tinte (0,86 0,77 0,63); el del peto, más gris
    'mp_enfoscado':     dict(src='mp_enfoscado', antitile=True, tile=3.0, res=1536, surface='plaster', tint=True, rough=1.0, normal=1.0, like='plaster', contrast=1.0,
                             detail='plaster', detailTile=0.42, detailStrength=0.7),
    'mp_hormigon':      dict(src='mp_hormigon', antitile=True, tile=2.0, res=1024, surface='concrete', tint=True, rough=1.0, normal=1.0, like='concrete', contrast=1.0,
                             detail='concrete', detailTile=0.45, detailStrength=0.8),
    # 32 hiladas de 6,25 cm; soga de 25 con la junta
    'mp_ladrillo':      dict(src='mp_ladrillo', celdas=[8, 32], aparejo=0.5, tile=2.0, res=1024, surface='brick', tint=True, rough=1.0, normal=1.0, like='brick', contrast=1.0,
                             pom=0.0090, detail='clay', detailTile=0.33, detailStrength=0.7),
    # mampostería ocre: sin antitile (partiría las piedras)
    'mp_piedra':        dict(src='mp_piedra', tile=3.0, res=1536, surface='concrete', tint=True, rough=1.0, normal=0.9, like='stone', contrast=1.0,
                             pom=0.026, detail='stone', detailTile=0.38, detailStrength=0.7),
    'mp_azulejo':       dict(src='mp_azulejo', celdas=[10, 10], tile=1.5, res=1024, surface='tile', tint=True, rough=1.0, normal=1.0, like='stone_smooth', contrast=1.0,
                             wear=dict(dirt=0.35, streak=0.3, damp=0.1, salt=0.0)),
    # suelo y zócalo del podio y del soportal
    'mp_terrazo':       dict(src='mp_terrazo', celdas=[6, 6], tile=2.4, res=1536, surface='tile', ground=True, tint=True, rough=1.0, normal=1.0, like='tile_floor',
                             wear=dict(dirt=0.5, wet=1.0, gum=0.05)),
    'mp_metal_pintado': dict(src='mp_metal_pintado', antitile=True, tile=1.5, res=1024, surface='metal', tint=True, rough=1.0, normal=1.0, like='metal_paint', contrast=1.0),
    # tercer canal del ORM = luz que deja pasar la tela (0,75-1); COLOR_0.a = luz que le llega por detrás (equipo 4)
    'mp_lona':          dict(src='mp_lona', antitile=True, tile=1.0, res=1024, surface='fabric', tint=True, rough=1.0, normal=1.0, like='fabric', ormB='luz', translucido=0.35),
    # listón sin juntas: la veta corre por U. Sin antitile: cortaría la veta
    'mp_madera':        dict(src='mp_madera', tile=2.0, res=1024, surface='wood', tint=True, rough=1.0, normal=1.0, like='wood',
                             detail='wood', detailTile=0.5, detailStrength=0.5),
}
FLAT = {}
