"""Suelos de los mapas de costa (ids `mp_`; mismo formato que matlib.py). Los ids son contrato: la geometría ya los usa.

`celdas` = [columnas, hiladas] de piezas que trae la textura (y `aparejo`, el corrimiento de las hiladas impares): el motor pone en cada pieza del mundo una
pieza al azar. No se combina con `antitile`.

Todo sale de tools/world/miami_platja/texturas/suelos.py; medidas, tintes y colocación, en docs/maps/miami_platja/MATERIALES.md.
UV0 en metros, sin escalar. `src` es solo informativo: estas texturas las empaqueta miami_platja/texturas/procesa.py.
"""
MATERIALS = {
    # rodadura vieja de árido claro, con grietas y piel de cocodrilo
    'mp_asfalto_viejo':  dict(src='mp_asfalto_viejo', antitile=True, tile=3.0, res=1536, surface='asphalt', ground=True, tint=True, rough=1.0, normal=1.0, like='asphalt',
                              pom=0.0075, detail='asphalt', detailTile=0.45, detailStrength=0.45),
    # aglomerado más nuevo: parches y carril interior del anillo. El corte con el viejo es recto y se ve: lo hace la geometría
    'mp_asfalto_parche': dict(src='mp_asfalto_parche', antitile=True, tile=2.0, res=1024, surface='asphalt', ground=True, tint=True, rough=1.0, normal=1.0, like='asphalt',
                              detail='asphalt', detailTile=0.45, detailStrength=0.6),
    # pavimento continuo pigmentado de rojo, decolorado a rosa
    'mp_rojo':           dict(src='mp_rojo', antitile=True, tile=3.0, res=1536, surface='asphalt', ground=True, tint=True, rough=1.0, normal=1.0, like='concrete_floor',
                              wear=dict(dirt=0.6, wet=1.0, gum=0.05), detail='asphalt', detailTile=0.45, detailStrength=0.5),
    # losa de hormigón gris clara 60 × 40 a rompejuntas: el lado largo va en U
    'mp_losa':           dict(src='mp_losa', celdas=[4, 6], aparejo=0.5, tile=2.4, res=1536, surface='tile', ground=True, tint=True, rough=1.0, normal=1.0, like='paving',
                              pom=0.0050, wear=dict(dirt=0.65, wet=1.0, gum=0.12), detail='concrete', detailTile=0.45, detailStrength=0.6),
    # panot 20 × 20 de nueve tacos
    'mp_panot':          dict(src='mp_panot', celdas=[12, 12], tile=2.4, res=1536, surface='tile', ground=True, tint=True, rough=1.0, normal=1.0, like='sidewalk',
                              pom=0.0090, wear=dict(dirt=0.7, wet=1.0, gum=0.20), detail='concrete', detailTile=0.45, detailStrength=0.6),
    # baldosa salmón 40 × 40 con resina y agujas de pino
    'mp_rosada':         dict(src='mp_rosada', celdas=[6, 6], tile=2.4, res=1536, surface='tile', ground=True, tint=True, rough=1.0, normal=1.0, like='paving',
                              pom=0.0070, wear=dict(dirt=0.6, wet=1.0, gum=0.08), detail='concrete', detailTile=0.45, detailStrength=0.5),
    # bordillo sin juntas, en 6 bandas de 1/3 m: v = 0 rigola, 0,15 arista, 0,32 trasera (más k/3 por pieza). `capa`: pintura amarilla, COLOR_0.a = la
    # fracción que queda; el orden en que se gasta va en el tercer canal del ORM
    'mp_bordillo':       dict(src='mp_bordillo', tile=2.0, res=1024, surface='concrete', ground=True, tint=True, rough=1.0, normal=1.0, like='curb',
                              capa=dict(color=(0.560, 0.360, 0.085), rough=0.62), detail='concrete', detailTile=0.45, detailStrength=0.7),
    # tierra arenosa clara de la medialuna
    'mp_tierra':         dict(src='mp_tierra', antitile=True, tile=3.0, res=1536, surface='dirt', ground=True, tint=True, rough=1.0, normal=1.0, like='dirt',
                              pom=0.0090, detail='stone', detailTile=0.38, detailStrength=0.4),
    # césped ralo de verano con calvas
    'mp_cesped':         dict(src='mp_cesped', antitile=True, tile=2.0, res=1024, surface='grass', ground=True, tint=True, rough=1.0, normal=1.0, like='dirt',
                              tope=0.75e6),
    # pintura vial blanca con alfa: tiras de malla a 3-4 mm del suelo; COLOR_0.rgb da el color (amarillo, azul) y COLOR_0.a la gasta
    'mp_pintura':        dict(src='mp_pintura', tile=2.0, res=1024, surface='asphalt', tint=True, rough=1.0, normal=1.0, like='decals', umbral=True,
                              detail='asphalt', detailTile=0.45, detailStrength=0.4),
}
FLAT = {}
