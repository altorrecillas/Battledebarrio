"""Material library shared by the texture processor, the Blender level builder and
(the exported materials.json) the runtime (src/world/materials.js).

Each entry:
  src      Poly Haven texture id in tools/world/_cache/tex (or None for procedural)
  tile     real-world size of one texture repeat in metres (UV0 is written in metres)
  res      runtime resolution of albedo/normal (orm is written at half of it, min 512)
  surface  impact/footstep surface id (ARCHITECTURE.md)
  tint     True if vertex colour COLOR_0 tints the albedo (facade paint colours)
  rough    multiplier on texture roughness; normal: normal-map strength
  lum      optional target mean linear luminance of the albedo: the source is rescaled (linear space, soft
           shoulder) so ground/wall albedos sit in a realistic range (worn asphalt ~0.12, light stone paving ~0.3)
  avg      (filled by process_textures.py) average linear albedo, used by the bake
  orm_res  resolution of the ORM map (default res/2, min 512)
  nor_res  resolution of the normal map (default res): lower it when the source is born smaller
  pom      relief depth in metres for parallax occlusion mapping (height packed in ORM.b; needs a
           Displacement map in the cache); 0/absent = no parallax
  detail   detail texture family (make_detail.py: plaster, stone, concrete, asphalt, clay, wood),
           repeated every detailTile metres and blended near the camera with detailStrength
  ground   True: suelo pisable (gameplay / CollisionWorld lo tratan como suelo, además de su lista propia)
  like     id de otro material del que hereda el comportamiento en el juego (materials.js y World.js): respuesta al
           desgaste, contraste, variación a gran escala, sombras y casos especiales. Las texturas son las propias
  wear     sustituye la respuesta al desgaste heredada: muros {dirt, streak, damp, salt}, suelos {dirt, wet, gum}
  contrast sustituye el contraste del albedo respecto a su media (1 = el de la textura)
  antitile muestreo sin repetición (el doble de lecturas): True en superficies irregulares (enlucido, tierra, asfalto, piedra
           sin hiladas); [nu, nv] si la textura contiene nu × nv celdas iguales (pavimentos, ladrillo): solo salta de celda en
           celda y las juntas casan. Con hiladas a matajunta, nv cuenta cada dos hiladas; (1, nv) si a lo ancho no hay trama
  sano     (enlucidos) umbral 0-1: los desconchones de la textura solo se ven en las zonas del muro cuyo ruido lo supera
           (0,6 = una cuarta parte de la pared, a corros de unos 4 m). Así no se reconoce el mismo desconchón en cada repetición

Tras tocar solo estos ajustes, sin cambiar imágenes: python3 -P tools/world/process_textures.py --ficha

Cada mapa puede traer sus materiales en matlib_<mapa>.py (dicts MATERIALS y FLAT, con un prefijo propio en los ids):
se suman a estos al final del archivo. Para verlos en el motor: tools/test/matshots.mjs (banco de materiales).
"""

MATERIALS = {
    # ---- facades
    'plaster':      dict(src='white_stucco', antitile=True, lum=0.58, tile=2.0, res=2048, surface='plaster', tint=True, rough=1.0, normal=1.0,
                         detail='plaster', detailTile=0.42, detailStrength=1.0),
    # mezcla propia (make_revoco.py): enlucido sano con los desconchones de damaged_plaster en unas pocas zonas
    'plaster_old':  dict(src='mezcla_revoco_viejo', antitile=True, sano=0.6, lum=0.46, tile=3.7, res=2048, surface='plaster', tint=True, rough=1.0, normal=1.0,
                         detail='plaster', detailTile=0.42, detailStrength=1.0),
    'stone':        dict(src='sandstone_blocks_05', tile=3.0, res=2048, surface='concrete', tint=True, rough=1.0, normal=1.0,
                         pom=0.03, detail='stone', detailTile=0.38, detailStrength=1.0),
    'stone_smooth': dict(src='sandstone_blocks_04', antitile=True, tile=3.0, res=2048, surface='concrete', tint=True, rough=1.0, normal=0.6,
                         pom=0.018, detail='stone', detailTile=0.38, detailStrength=0.8),
    'brick':        dict(src='red_brick', lum=0.2, tile=1.4, res=2048, surface='brick', tint=True, rough=1.0, normal=1.0,
                         pom=0.016, detail='clay', detailTile=0.33, detailStrength=1.0),
    'roof_tiles':   dict(src='clay_roof_tiles_02', lum=0.17, tile=2.5, res=1024, surface='tile', tint=True, rough=1.0, normal=1.2,
                         detail='clay', detailTile=0.33, detailStrength=0.7),
    'terrace':      dict(src='terracotta_floor_tiles', antitile=[9, 9], lum=0.14, tile=2.08, res=2048, surface='tile', tint=True, rough=1.0, normal=1.0,
                         pom=0.006, detail='clay', detailTile=0.33, detailStrength=0.8),
    # ---- ground
    'cobble':       dict(src='cobblestone_square', antitile=[60, 12], lum=0.24, tile=1.6, res=2048, surface='cobble', ground=True, tint=True, rough=1.0, normal=1.2,
                         pom=0.04, detail='stone', detailTile=0.38, detailStrength=1.0),
    'paving':       dict(src='concrete_pavers_02', antitile=[60, 10], lum=0.3, tile=2.0, res=2048, surface='cobble', ground=True, tint=True, rough=1.0, normal=1.0,
                         pom=0.012, detail='concrete', detailTile=0.45, detailStrength=1.0),
    'sidewalk':     dict(src='square_concrete_pavers', antitile=[6, 6], lum=0.25, tile=1.8, res=2048, surface='tile', ground=True, tint=True, rough=1.0, normal=1.0,
                         pom=0.01, detail='concrete', detailTile=0.45, detailStrength=1.0),
    'asphalt':      dict(src='asphalt_01', antitile=True, lum=0.12, tile=3.0, res=2048, surface='asphalt', ground=True, tint=True, rough=1.0, normal=1.0,
                         detail='asphalt', detailTile=0.45, detailStrength=1.0),
    'curb':         dict(src='granite_tile_03', lum=0.26, tile=1.8, res=2048, surface='concrete', ground=True, tint=True, rough=1.0, normal=1.0,
                         detail='stone', detailTile=0.38, detailStrength=0.8),
    'gravel':       dict(src='gravel_floor', antitile=True, tile=2.25, res=1024, surface='gravel', ground=True, tint=True, rough=1.0, normal=1.0),
    'dirt':         dict(src='park_dirt', antitile=True, lum=0.17, tile=3.0, res=2048, surface='dirt', ground=True, tint=True, rough=1.0, normal=1.0,
                         detail='stone', detailTile=0.38, detailStrength=0.6),
    'concrete':     dict(src='concrete_wall_008', antitile=True, lum=0.28, tile=2.71, res=2048, surface='concrete', tint=True, rough=1.0, normal=1.0,
                         detail='concrete', detailTile=0.45, detailStrength=1.0),
    'concrete_floor': dict(src='concrete_floor_worn_001', antitile=True, lum=0.2, tile=3.0, res=2048, surface='concrete', ground=True, tint=True, rough=1.0, normal=1.0,
                           detail='concrete', detailTile=0.45, detailStrength=1.0),
    'tile_floor':   dict(src='worn_tile_floor', antitile=[4, 4], lum=0.16, tile=2.0, res=2048, surface='tile', ground=True, tint=True, rough=1.0, normal=1.0,
                         detail='clay', detailTile=0.33, detailStrength=0.6),
    'tile_checker': dict(src='checkered_pavement_tiles', antitile=[5, 5], lum=0.2, tile=2.0, res=2048, surface='tile', ground=True, tint=True, rough=1.0, normal=1.0,
                         detail='clay', detailTile=0.33, detailStrength=0.6),
    # ---- metal / wood
    'shutter_metal': dict(src='painted_metal_shutter', tile=2.0, res=1024, surface='metal', tint=True, rough=1.0, normal=1.0),
    'metal_paint':  dict(src='green_metal_rust', tile=1.0, res=1024, surface='metal', tint=True, rough=1.0, normal=1.0),
    'rust':         dict(src='rusty_metal_02', tile=1.0, res=1024, surface='metal', tint=True, rough=1.0, normal=1.0),
    'corrugated':   dict(src='corrugated_iron', tile=1.12, res=1024, surface='metal', tint=True, rough=1.0, normal=1.0),
    'wood':         dict(src='weathered_planks', lum=0.1, tile=2.0, res=1024, surface='wood', tint=True, rough=1.0, normal=1.0,
                         detail='wood', detailTile=0.5, detailStrength=0.7),
    'wood_door':    dict(src='wooden_garage_door', lum=0.09, tile=1.98, res=2048, surface='wood', tint=True, rough=1.0, normal=1.0,
                         detail='wood', detailTile=0.5, detailStrength=0.8),
    # ---- procedural / generated (tools/world/make_textures.py)
    'louver':       dict(src=None, gen='louver', tile=1.0, res=512, surface='wood', tint=True, rough=0.8, normal=1.0),
    'fabric':       dict(src=None, gen='fabric', tile=1.0, res=1024, surface='fabric', tint=True, rough=1.0, normal=0.6),
    'glass':        dict(src=None, gen='glass', tile=1.0, res=512, surface='glass', tint=True, rough=1.0, normal=1.0),
    'iron':         dict(src=None, tile=1.0, res=0, surface='metal', tint=True, rough=1.0, normal=1.0),
    'paint':        dict(src=None, tile=1.0, res=0, surface='metal', tint=True, rough=1.0, normal=1.0),
    'plastic':      dict(src=None, tile=1.0, res=0, surface='plastic', tint=True, rough=1.0, normal=1.0),
    'water':        dict(src=None, tile=1.0, res=0, surface='water', tint=False, rough=1.0, normal=1.0),
    'signs':        dict(src=None, gen='signs', tile=1.0, res=2048, surface='metal', tint=False, rough=1.0, normal=1.0),
    'scrim':        dict(src=None, gen='scrim', tile=1.0, res=1024, surface='fabric', tint=False, rough=1.0, normal=0.6),
    'decals':       dict(src=None, gen='decals', tile=1.0, res=2048, surface='concrete', tint=True, rough=1.0, normal=1.0),
    'foliage':      dict(src=None, gen='foliage', tile=1.0, res=1024, surface='grass', tint=True, rough=1.0, normal=1.0),
    'bark':         dict(src=None, tile=1.0, res=0, surface='wood', tint=True, rough=1.0, normal=1.0),
    # acero inoxidable / cromo / latón (cafetera, grifos de cerveza, barriles, barra de los pies): metálico puro,
    # COLOR_0.rgb = color especular (F0), COLOR_0.a = rugosidad (materials.js)
    'steel':        dict(src=None, tile=1.0, res=0, surface='metal', tint=True, rough=1.0, normal=1.0),
    # malla de andamio (make_netting.py): punto de rachel de HDPE con huecos (alfa), dobladillo con ojales
    # por geometría (COLOR_0.a >= 0,5); el tono va en COLOR_0.rgb
    'netting':      dict(src=None, gen='netting', tile=0.25, res=512, surface='fabric', tint=True, rough=1.0, normal=1.0),
    # carteles retroiluminados de la marquesina (make_ads.py): 2 anuncios + franja de parada; COLOR_0.a = luz
    'ads':          dict(src=None, gen='ads', tile=1.0, res=2048, surface='glass', tint=True, rough=1.0, normal=1.0),
    # interiores (atlas_interiores.py, make_interiores.py): cuadros, carteles, etiquetas, telas y género; se tiñe con
    # COLOR_0.rgb y su rugosidad es COLOR_0.a (0,1 tras un cristal · 0,45 impreso satinado · 0,95 papel o tela)
    'estancias':    dict(src=None, gen='estancias', tile=1.0, res=2048, surface='wood', tint=True, rough=1.0, normal=1.0),
    # por procedimiento en materials.js (sin texturas): azulejo esmaltado del bar (piezas de 15 cm, junta, esmalte;
    # COLOR_0.a < 0,75 = con dibujo), madera barnizada con cercos (mesas, sillas, taburetes) y metal pintado con roces
    'glazed':       dict(src=None, tile=1.0, res=0, surface='tile', tint=True, rough=1.0, normal=1.0),
    'varnish':      dict(src=None, tile=1.0, res=0, surface='wood', tint=True, rough=1.0, normal=1.0),
    'enamel':       dict(src=None, tile=1.0, res=0, surface='metal', tint=True, rough=1.0, normal=1.0),
}

# Simple flat albedo (linear) for materials without a texture (used by the bake + runtime)
FLAT = {
    'iron': (0.03, 0.03, 0.032), 'paint': (0.6, 0.6, 0.6), 'plastic': (0.7, 0.7, 0.7),
    'water': (0.05, 0.07, 0.07), 'glass': (0.03, 0.035, 0.04), 'bark': (0.12, 0.09, 0.07),
    'fabric': (0.6, 0.45, 0.3), 'signs': (0.45, 0.4, 0.35), 'decals': (0.3, 0.3, 0.3),
    'foliage': (0.07, 0.12, 0.04), 'louver': (0.45, 0.45, 0.45),
    'steel': (0.5, 0.5, 0.5), 'netting': (0.35, 0.35, 0.35), 'ads': (0.4, 0.4, 0.4), 'estancias': (0.4, 0.37, 0.33),
    'glazed': (0.95, 0.95, 0.95), 'varnish': (0.9, 0.9, 0.9), 'enamel': (0.95, 0.95, 0.95),   # albedo = COLOR_0
}

# ---- materiales propios de otros mapas (matlib_<mapa>.py)
for _m in ('matlib_albanchez',):
    try:
        _x = __import__(_m)
    except ModuleNotFoundError as _e:
        if _e.name != _m:
            raise
        continue
    for _dst, _src in ((MATERIALS, getattr(_x, 'MATERIALS', {})), (FLAT, getattr(_x, 'FLAT', {}))):
        _dup = set(_dst) & set(_src)
        if _dup:
            raise ValueError(f'{_m}: ids repetidos {sorted(_dup)}')
        _dst.update(_src)
