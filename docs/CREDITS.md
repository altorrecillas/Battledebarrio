# Créditos y licencias — Battle de Barrio

Battle de Barrio es un juego original. El diseño, el mapa "Calle del Sol", las armas (TORO-7, CHISPA-9, BRAVO-45,
TRUENO-12, HALCÓN-338), el equipamiento de los soldados, la interfaz, los efectos, el audio y la música se han creado
para este proyecto. Ningún nombre, personaje, mapa o arte procede de otro juego. Cuatro mapas recrean
lugares reales a partir de datos públicos abiertos (catastro, relieve, calles) y están modelados desde cero: «Albanchez»,
un pueblo de Almería, y, en Miami Platja (Tarragona), «Plaza de Tarragona» (el centro), «Les Cales» (la costa) y «Barri de Jaén», con
rótulos, comercios y el detalle de cada casa inventados.

El arte y el audio de terceros son **CC0 (dominio público)**, y el código y las tipografías tienen licencias permisivas.
CC0 no exige atribución, pero se acredita igualmente. Los datos geográficos de los dos lugares reales sí la exigen: cada
uno va en su propia sección.

## Código y herramientas
| Proyecto | Uso | Licencia |
|---|---|---|
| [three.js](https://threejs.org) r188 | motor de render (WebGPU/WebGL2, TSL, post-procesado) | MIT |
| [three-mesh-bvh](https://github.com/gkjohnson/three-mesh-bvh) | colisiones y rayos (BVH) | MIT |
| [recast-navigation-js](https://github.com/isaac-mason/recast-navigation-js) | navmesh y rutas de los bots | MIT |
| [Vite](https://vite.dev) | servidor de desarrollo y empaquetado | MIT |
| puppeteer-core | pruebas automáticas (solo desarrollo) | Apache-2.0 |
| [Blender](https://www.blender.org) 5.3 | modelado, horneado de texturas y lightmaps (herramienta, no se distribuye) | GPL (herramienta) |

## Tipografías
- **Barlow Condensed** (Jeremy Tribby) y **Teko** (Indian Type Foundry), SIL Open Font License 1.1, vía Fontsource.

## Texturas, HDRI y modelos — [Poly Haven](https://polyhaven.com) (CC0)
- **HDRI del juego:** `qwantani_late_afternoon_puresky` (cielo de la tarde de Calle del Sol) y
  `kloofendal_43d_clear_puresky`, de Greg Zaal (cielo de verano de Albanchez); los dos, sin disco solar.
- **Fotos de cielo del fondo (8K, `tools/world/process_fondo.py`):** `table_mountain_1_puresky` (Calle del Sol) y
  `kloofendal_38d_partly_cloudy_puresky` (Albanchez), de Greg Zaal, con retoque del cielo de Jarod Guest.
- **HDRI usados solo en los renders de Blender (no se distribuyen):** `quattro_canti`, `venice_sunset`, `studio_small_09`,
  `urban_street_04`.
- **Texturas del mapa y del kit de entorno:** asphalt_01, asphalt_02, bark_brown_01, bark_brown_02, bark_willow,
  beige_wall_001, blue_metal_plate, brown_leather, brown_planks_03, checkered_pavement_tiles, clay_roof_tiles_02,
  cobblestone_floor_04, cobblestone_square, concrete_floor_worn_001, concrete_pavers_02, concrete_wall_003,
  concrete_wall_008, corrugated_iron, cotton_jersey, damaged_plaster, denim_fabric, dirty_concrete,
  fabric_pattern_05, fabric_pattern_07, gingham_check, granite_tile_03, gravel_floor, green_metal_rust, hessian_230,
  large_sandstone_blocks, metal_grate_rusty, metal_plate, old_planks_02, old_sandstone_02, painted_concrete,
  painted_metal_shutter, park_dirt, plywood, red_brick, rough_concrete, rough_linen, rough_wood, rust_coarse_01,
  rusted_shutter, rusty_metal_02, rusty_metal_sheet, rusty_painted_metal, sandstone_blocks_04, sandstone_blocks_05,
  seaworn_sandstone_brick, square_concrete_pavers, terracotta_floor_tiles, terrazzo_tiles, terry_cloth,
  waffle_pique_cotton, weathered_planks, white_stucco, wood_planks, wood_shutter, wood_table_worn, wooden_garage_door,
  worn_asphalt, worn_rock_natural_01, worn_shutter, worn_tile_floor.
  Las 17 superficies de primer plano del mapa (adoquín, losas, aceras, asfalto, enlucidos, piedra, ladrillo, baldosas,
  terrazo, tierra, granito, hormigón y puerta de madera) parten de sus originales **4K** de Poly Haven (mismos
  activos CC0, autores en `tools/world/_cache/tex4k/<id>/info.json` y en docs/assets/WORLD.md) reducidos a 2K.
- **Modelos de atrezo:** Barrel_01, cardboard_box_01, cement_bag, concrete_road_barrier_02, covered_car,
  exterior_aircon_unit, island_tree_01, jacaranda_tree, modular_street_seating, old_tyre, outdoor_table_chair_set_01,
  planter_box_01, planter_pot_clay, plastic_crate_01, plastic_monobloc_chair_01, potted_plant_01, potted_plant_02,
  street_lamp_02, trashbag, utility_box_02, wooden_crate_01, wooden_ladder.

### Muebles y enseres del kit (`tools/blender/env/props/interior.py`)
Modelos de Poly Haven, todos **CC0**, descargados de la web oficial y comprobados por su md5. Se han reducido de
triángulos, recortado o vuelto a hornear, y se han borrado las marcas y etiquetas que traían.

| Id en el juego | Modelo original | Autor |
|---|---|---|
| `shelf_metal_01` | [worn_metal_rack](https://polyhaven.com/a/worn_metal_rack) | Luca B |
| `cabinet_old_01`, `cabinet_glass_01` | [vintage_cabinet_01](https://polyhaven.com/a/vintage_cabinet_01) | Rico Cilliers |
| `armchair_old_01` | [modern_arm_chair_01](https://polyhaven.com/a/modern_arm_chair_01) | Vibrant Nordic |
| `tv_old_01` | [Television_01](https://polyhaven.com/a/Television_01) | Gabriel Radić |
| `workbench_01` (solo el tornillo de banco) | [bench_vice_01](https://polyhaven.com/a/bench_vice_01) | Yann Kervran y Antanas Kep |
| `barrel_wine_01` | [wine_barrel_01](https://polyhaven.com/a/wine_barrel_01) | James Ray Cock |
| `ladder_wood_01` | [wooden_ladder](https://polyhaven.com/a/wooden_ladder) | Miroslav Turura |
| `toolbox_01` | [metal_toolbox](https://polyhaven.com/a/metal_toolbox) | Mateusz Sadek |
| `mirror_old_01` | [ornate_mirror_01](https://polyhaven.com/a/ornate_mirror_01) | James Ray Cock |
| `rocking_chair_01` | [Rockingchair_01](https://polyhaven.com/a/Rockingchair_01) | Jorge Camacho |
| `basket_wicker_01` | [wicker_basket_01](https://polyhaven.com/a/wicker_basket_01) | Kuutti Siitonen |
| `pot_enamel_01` | [pot_enamel_01](https://polyhaven.com/a/pot_enamel_01) | Kuutti Siitonen |
| `pan_brass_01` | [brass_pan_01](https://polyhaven.com/a/brass_pan_01) | Rico Cilliers |
| `jug_ceramic_01` | [jug_01](https://polyhaven.com/a/jug_01) | Kuutti Siitonen |
| `stove_old_01` | [electric_stove](https://polyhaven.com/a/electric_stove) | Kuutti Siitonen |
| `suitcase_old_01` | [vintage_suitcase](https://polyhaven.com/a/vintage_suitcase) | Maximilian Schuster |
| `hand_truck_01` | [hand_truck](https://polyhaven.com/a/hand_truck) | Mutanzom3D |
| `shelf_wood_01` | [wooden_bookshelf_worn](https://polyhaven.com/a/wooden_bookshelf_worn) | Ulan Cabanilla |

Obra propia, con texturas ya citadas arriba: `bed_old_01`, `wardrobe_old_01`, `fridge_old_01`, `workbench_01` (salvo el
tornillo), `radio_old_01`, `fan_desk_01`, `books_stack_01`, `chair_rush_01`, `lamp_table_01`, `lamp_floor_01`,
`coat_rack_01`, `botijo_01`, `extinguisher_01` y `table_camilla_01`. Los nombres que se leen en la tele, la radio, la
nevera, el extintor y los lomos de los libros son inventados.

## Hojas escaneadas — [ambientCG](https://ambientcg.com) (CC0 1.0)
Conjuntos de hojas fotografiadas de Lennart Demes / ambientCG, licencia **CC0 1.0** (dominio público; se pueden
redistribuir y modificar en el juego). Se descargaron de la web oficial (`tools/blender/env/_cache/acg/<id>/`) y solo
se usan como entrada para los atlas de follaje que se renderizan con `tools/blender/env/lib/foliage.py` (color,
opacidad, normal y rugosidad); no se distribuyen tal cual.

| Conjunto | Uso en el juego |
|---|---|
| [LeafSet022](https://ambientcg.com/view?id=LeafSet022) | naranjos (`orange_tree_*`), pitósporo de las jardineras y albahaca (`pot_basil_01`, hoja pequeña aclarada) |
| [LeafSet002](https://ambientcg.com/view?id=LeafSet002) | boj (`shrub_planter_08x08`, `_05x15`) y matorral seco (`dry_shrub_*`, hoja estrechada) |
| [LeafSet025](https://ambientcg.com/view?id=LeafSet025) | geranios (`pot_geraniums_*`, `shrub_pot_045`) |
| [LeafSet029](https://ambientcg.com/view?id=LeafSet029) | gitanillas (`pot_gitanilla_*`) |
| [LeafSet003](https://ambientcg.com/view?id=LeafSet003) | almendro y olivo (`almond_tree_*`, `olive_tree_*`, hoja estrechada); foliolos de la palmera (`palm_pot_01`, rincones de macetas) y hojas del jaramago (`weed_tuft_01`) |
| [LeafSet017](https://ambientcg.com/view?id=LeafSet017) | higuera y parra (`fig_tree_01`, `grapevine_wall_01`); hiedra de la reja (`reja_ivy_01`) |
| [LeafSet024](https://ambientcg.com/view?id=LeafSet024) | buganvilla (`bougainvillea_wall_01`) y morera (`mulberry_tree_01`) |
| [LeafSet001](https://ambientcg.com/view?id=LeafSet001) | árbol de plaza podado (`plaza_tree_*`) |

Las brácteas de la buganvilla, los pétalos de geranio y gitanilla, las uvas, los higos, las almendras, las tunas,
el esparto, la pita, la chumbera y las agujas del pino carrasco (`pine_tree_*`) son procedurales (sin fuentes externas).
También lo son (obra propia, `tools/blender/env/props/garden.py`) las hojas de la caña de Indias y de la aspidistra,
sus flores, las crasas, la pita de borde amarillo, la reja y la hierba de rincón (`grass_*`, `weed_tuft_01`). La
corteza del árbol de plaza usa la luminancia de `bark_brown_02` y la de la higuera la de `bark_willow` (Poly Haven,
CC0, ya listadas arriba); el tronco de la palmera, `bark_brown_02`.

## Personajes (CC0) y sus movimientos (CC BY)
Solo se usan **datos** (mallas, targets, pesos, texturas); ningún programa ni código descargado. Detalle y fechas de
descarga en docs/assets/CHARACTERS.md → «Fuentes y licencias».
- **Cuerpo, cabeza y esqueleto:** malla base hm08, grupos de vértices, esqueleto MPFB2 «game engine» (53 huesos) y
  sus pesos, de [makehumancommunity/mpfb2](https://github.com/makehumancommunity/mpfb2) (`src/mpfb/data`, assets
  **CC0 1.0** según `LICENSE.ASSETS.md`). Los **huesos de ojos y párpados** (parpadeo y mirada) usan los pesos del rig
  «default» de ese mismo paquete (grupos `eye`, `orbicularis03` y `orbicularis04`, CC0 1.0).
- **Rasgos de las 6 caras:** targets de forma de [makehumancommunity/makehuman](https://github.com/makehumancommunity/makehuman)
  (`makehuman/data/targets`, CC0 1.0).
- **Pieles fotográficas, iris, cejas y pestañas:** `makehuman_system_assets_cc0.zip` de
  [files.makehumancommunity.org/asset_packs](https://files.makehumancommunity.org/asset_packs/) (CC0 1.0); se
  remuestrean y se enriquecen con rubor, manchas, poros, barba, borde húmedo del párpado y oclusión del ojo propios.
- **Uniforme, camuflaje «Barrio» y equipo** (chaleco, cinchas MOLLE, bolsillos, casco, gorra, radio, rodilleras,
  botas, guantes): modelados y texturizados para este proyecto con scripts propios (Blender + numpy). El patrón de
  camuflaje es original (no copia ningún patrón militar real) y no hay insignias reales.
- **Movimientos** (`public/assets/characters/movimiento.bdm`): capturas de personas reales. Estas dos fuentes **piden
  reconocimiento**, aquí y en la pantalla de créditos del juego:
  - **100STYLE**, de Ian Mason, Sebastian Starke y Taku Komura (2022), [zenodo.org/records/8127870](https://zenodo.org/records/8127870),
    licencia [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/).
  - **Open Motion Project by ACCAD/The Ohio State University**, [accad.osu.edu](https://accad.osu.edu/research/motion-lab/mocap-system-and-data),
    licencia [CC BY 3.0](https://creativecommons.org/licenses/by/3.0/).
  - **Cambios hechos:** tramos elegidos a mano, redirigidos al esqueleto del soldado, limpiados (pies clavados al suelo), pasados a
    30 Hz y etiquetados. Los brazos con el arma, las recargas, la granada, los gestos y las caídas son propios.
- **Clips de respaldo y muertes sin física:** [Mesh2Motion](https://github.com/Mesh2Motion/mesh2motion-app)
  (`static/assets/human/animations`, arte CC0 1.0 según `LICENSE-CC0.MD`; el código de la app no se usa), redirigidos offline al
  esqueleto del soldado.
- El cuerpo anterior (Quaternius, *Universal Base Characters*, CC0 1.0) ya no se carga en el juego.

## Audio — grabaciones CC0
Parte del banco de sonido (140 de 219 sonidos: disparos, mecánica de armas, casquillos, pasos, impactos, balas,
granada, cuchillo, explosiones y ambiente) se ha construido a partir de grabaciones reales **CC0 1.0** (dominio
público; se pueden redistribuir y modificar en un juego gratuito sin atribución obligatoria). Se descargaron sin
cuenta de las webs oficiales, la licencia se comprobó archivo por archivo (`tools/audio/sources.lock.json`) y solo
se distribuyen los OGG procesados del juego. Lista completa archivo por archivo, con URL y uso:
docs/assets/AUDIO.md → «Fuentes grabadas (CC0)».

| Fuente | Autor | Uso |
|---|---|---|
| [The Free Firearm Sound Library](https://opengameart.org/content/the-free-firearm-sound-library) (OpenGameArt) | Ben Jaszczak, Brian Nelson, Kevin Heras y Matthew Nanney; subida por bart | disparos cercanos y lejanos de las cinco armas |
| [BigSoundBank](https://bigsoundbank.com) (110 grabaciones) | Joseph Sardin | casquillos, mecánica de pistola, pasos, caídas, impactos, chasquidos y silbidos, explosiones, granada, cuchillo, ambiente (chicharras, campo, golondrinas, gorriones, perros, gallo, campana, viento, fuente, grillos de campo, petardos) |
| [Impact Sounds](https://kenney.nl/assets/impact-sounds) y [RPG Audio](https://kenney.nl/assets/rpg-audio) | Kenney (kenney.nl) | capas de impactos y pasos; cuchillo, anilla y lanzamiento de granada |
| [Shotgun Reload](https://opengameart.org/content/shotgun-reload-sound-effects) y [Handgun Reload](https://opengameart.org/content/handgun-reload-sound-effect) | zer0_sol | bomba y cartuchos de escopeta; botón y golpe de cargador |
| [Metal Impact Sounds](https://opengameart.org/content/metal-impact-sounds) | BMacZero (Brian MacIntosh) | impactos en metal, rebotes |
| [75 CC0 breaking / falling / hit sfx](https://opengameart.org/content/75-cc0-breaking-falling-hit-sfx) | rubberduck | escombros de explosión, impactos en ladrillo, yeso y metal |
| [35 wooden cracks/hits/destructions](https://opengameart.org/content/35-wooden-crackshitsdestructions) | Independent.nu (subida por qubodup) | impactos en madera |
| [Fantozzi's Footsteps](https://opengameart.org/content/fantozzis-footsteps-grasssand-stone) | Fantozzi (subida por qubodup) | pasos sobre piedra y tierra |

## Mapa «Albanchez» (Albánchez, Almería): datos geográficos

- **Edificios, parcelas y direcciones:** Dirección General del Catastro (Ministerio de Hacienda), autora y titular de la
  información. Servicio INSPIRE ATOM, datos del 21-08-2026.
- **Terreno del pueblo (1 m) y arbolado:** obra derivada del MDE del PNOA-LiDAR de Andalucía 2020-21, REDIAM, Junta de
  Andalucía, [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/deed.es) —
  [ficha del producto](https://portalrediam.cica.es/geonetwork/srv/api/records/fb916b4f-76c4-4d8f-a3d2-4fd3641e509d).
- **Relieve del entorno:** obra derivada de MDT05-cob1 2008-2015 CC-BY 4.0 [scne.es](https://www.scne.es/).
- **Relieve lejano (horizonte):** obra derivada de MDT25-cob1 2008-2015 CC-BY 4.0 [scne.es](https://www.scne.es/).
- **Color de las laderas y la sierra del horizonte** (`alb_sierra_cerca`, `alb_sierra_lejos`) y, en `tools/world/albanchez/derived`,
  dónde hay verde y tejados fuera del pueblo (`verdor.json`, `tejados_lejanos.json`): Obra derivada de PNOA 2022
  CC-BY 4.0 scne.es — [scne.es](https://www.scne.es/).
- **Calles y puntos de interés:** © colaboradores de [OpenStreetMap](https://www.openstreetmap.org/copyright), datos
  disponibles bajo la licencia Open Database License (ODbL) 1.0.
- **Fotografías de referencia** (no se incluyen en el juego ni se usan como textura), vía Wikimedia Commons: Ismael Olea
  (CC BY 4.0), Carlosjvives (CC BY-SA 4.0 y CC BY 4.0), María José Sáez Martínez (CC BY-SA 4.0) y Feranza (CC BY-SA 4.0).

Procedencia, fechas y cómo regenerarlo todo: [`docs/maps/albanchez/FUENTES.md`](maps/albanchez/FUENTES.md).

## Mapas de Miami Platja (Tarragona): datos geográficos

Valen para «Plaza de Tarragona», «Les Cales» y «Barri de Jaén».

- **Terreno, arbolado y ortofoto de consulta:** Institut Cartogràfic i Geològic de Catalunya (ICGC),
  [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/deed.es) — [icgc.cat](https://www.icgc.cat/). Datos transformados
  para el juego.
- **Relieve lejano (horizonte):** obra derivada de MDT25 CC-BY 4.0 [scne.es](https://www.scne.es/).
- **Edificios y parcelas:** Dirección General del Catastro (Ministerio de Hacienda), autora y titular de la información.
- **Calles:** © colaboradores de [OpenStreetMap](https://www.openstreetmap.org/copyright), datos disponibles bajo la
  licencia Open Database License (ODbL) 1.0.

Procedencia y fechas: [`docs/maps/miami_platja/FUENTES.md`](maps/miami_platja/FUENTES.md).

## Hecho para el juego (sin fuentes externas)
- **Armas y brazos:** TORO-7, CHISPA-9, BRAVO-45, TRUENO-12 y HALCÓN-338, modelados por script en Blender
  (`tools/blender/weapons/`), con versión en tercera persona para los bots. Cuchillo COLMILLO y granada PIÑA-5
  (`knife.py`, `frag.py`), también con brazos horneados; la PIÑA-5 es además la granada que se ve lanzada en el mundo.
- **Kit de entorno:** coches, furgoneta, naranjos, farolas, bancos, terrazas, contenedores, depósitos, antenas,
  elementos de obra… modelados por script en Blender (`tools/blender/env/`).
- **Mapa:** generado y horneado en Blender (`tools/world/`), con rótulos y calcomanías propios. Texturas de detalle
  (micro-relieve por familia) y de rotura del desgaste (`detail/*.jpg`), mapa de desgaste (`<mapa>_wear.webp`),
  banderines, luces prácticas e interiores de tienda: generados por código (`make_detail.py`, `blender/wearmask.py`,
  `blender/lvl/`). Malla de obra y carteles de la marquesina (marcas, verbena y líneas de autobús inventadas):
  `make_netting.py`, `make_ads.py`.
- **Verbena de «Plaza de Tarragona»:** el pasodoble y la cumbia de la orquesta, la gente, el mar, los cohetes, el generador y el
  autillo son composición y síntesis propias (`tools/audio/gen/verbena.py`).
- **Mar de «Les Cales»:** el agua es código propio (`src/world/sea.js`), y las olas, las gaviotas, la chicharra y la obra parada,
  síntesis (`tools/audio/gen/calas.py`).
- **Ambiente del «Barri de Jaén»:** el viento y lo que mueve, el agua, la radio del bar y los suelos y golpes nuevos, hechos con síntesis
  y con grabaciones CC0 de las fuentes ya citadas (`tools/audio/gen/barrio.py`). Las pintadas y los rótulos son inventados.
- **Cielos de los mapas de Miami Platja:** calculados (`tools/world/miami_platja/cielos/hace_cielo.py`), sin fotos de nadie.
- **Audio y música:** diseño sonoro, mezcla, espacialización y la música propios (`tools/audio/`, `src/audio/`); la
  música, la interfaz, las rachas y el resto de sonidos sin grabación son síntesis propia. Las grabaciones de
  terceros que se usan como materia prima están en «Audio — grabaciones CC0».
- **Objetos que se caen y se rompen:** física propia (`src/physics/Sueltos.js`), trozos partidos por script en Blender
  (`tools/world/blender/props/parte.py`) y sus sonidos, por síntesis (`tools/audio/sueltos.mjs`).
- **Efectos visuales:** texturas de humo, fogonazos, chispas, impactos y casquillos generadas por código.
