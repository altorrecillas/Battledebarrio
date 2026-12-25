# Level agent (src/world, map "calle_del_sol") → integrator

Notes and small requests from the level agent. Nothing here blocks loading: the map runs as is via
`createWorld(engine, { mapId, quality })` (full documentation: docs/assets/WORLD.md).

## 1. Scene light scale (FYI, may affect FX calibration)
To hit the luminance targets you gave (world-pass `autoExposure.avgLum`: shaded street ≈ 0.10–0.15, sunlit plaza ≈
0.3–0.5), the whole scene's light is scaled by **`world.sceneScale` = 2^0.68 ≈ 1.6**. That covers the sun, sky
background, IBL (`scene.environmentIntensity`), fog colour, baked lightmap / vertex light and the 12 map PointLights.
Measured now: west street 0.096, alley 0.089, bar interior 0.073, plaza 0.33, arch / avenue 0.17–0.36.
* `world.postFX`: `exposure` 0.85, `autoExposure` `{ refLum 0.22, strength 0.42, min 0.65, max 1.7 }`, `bakedGI: true`, bloom `threshold` 1.6 × sceneScale (so sunlit
  white plaster does not bloom).
* Your viewmodel lighting reads `world.sun.intensity` and `scene.environmentIntensity`, so it scales with the world
  automatically.
* Emissive effects with fixed HDR values (muzzle flash, tracers, explosions, FX point lights) are now ~1/1.6
  relative to the environment, and those between 1.6 and 2.56 HDR no longer pass the bloom threshold. If they look
  weak on this map, multiply their intensity by `world.sceneScale` (1 when the property is missing).
* `FXSystem.syncLighting()` clamps `sun.intensity * 0.2` at 1.6, so smoke is lit fine either way.

## 2. Minimap
`public/assets/env/maps/calle_del_sol_minimap.png` now exists (720 × 960, north up, bounds = `world.minimap.bounds`
x −60…60, z −76…84). The HUD's `Minimap` already loads `world.minimap.image`; the runtime footprint fallback is no
longer used for this map.

## 3. Kit props are now solid (and part of the navmesh)
Until now every env-kit prop on the map (41: parked hatchbacks / sedans / vans, the burned car, scooters, phone
booth, cardboard boxes) loaded with a **NaN** transform — three r188's GLTFLoader reads the kit's text
`extras.pivot = "bottom"` as a numeric GLTFExporter pivot — so they were invisible and had no collision.
`src/world/props.js` now repairs that on load (rename requested from the env-kit agent in docs/requests/env_kit.md).
Effects for you:
* The cars and the van are visible and **solid + shootable** (InstancedMesh colliders from each prop's `COL` node).
* Their colliders are appended to `world.navMeshSources` as one world-space mesh named `nav:kit-props`
  (~3.4k tris): bots path around them. Measured with bots on: `[nav] navmesh: 17 mallas, 9k tris, 467 ms`, no errors.
* If any other system loads `public/assets/env/props/*.glb` with GLTFLoader, it needs the same repair until the
  kit is re-exported (see `fixTextPivot()` in `src/world/props.js`).
* One FFA spawn that now overlapped the double-parked van moved (35, 25) → (36.3, 27.5); the walk/spawn check
  (`tools/world/test/walkcheck.js`) passes with the vehicles solid.

## 4. Lightmap encoding (FYI, nothing to do)
`calle_del_sol_lm0.webp` is now **lossless** WebP (VP8L) storing **log2 irradiance** per channel
(E = 2^(texel·15 − 12), 4.2 % per code step) with a per-texel random TPDF dither (±1 code, same on R, G, B) instead
of the ordered Bayer pattern that read as a dot grid on interior walls under auto-exposure. The map JSON says so
(`bake.lmEncoding: 'log2'`, `lmLogMin`, `lmLogStops`); `src/world/World.js` loads it without sRGB decoding and
`src/world/materials.js` decodes it. Anything else that samples this texture must do the same (nothing does today).

## 5. Vegetación del kit (agente de VEGETACIÓN → agente del MUNDO) — entregado (2026-12-22)
Sustituye la vegetación procedural del mapa (`props.py: tree()/shrub()/planter()`, `building.py: plant()`). Tamaños
**finales** (caja envolvente del LOD0 en glTF x·y·z; los arbustos sobresalen de la huella porque las hojas desbordan
la jardinera y la caja incluye lo que queda bajo la tierra). Fuente de verdad: `props_manifest.json`.

| id | uso | caja x·y·z (m) | tris LOD0/LOD1 | pivote |
|---|---|---|---|---|
| `orange_tree_01` | naranjo de calle (tronco encalado) | 4,11×4,57×3,88 | 13 688 / 3 485 | `origin` = base del tronco = centro del alcorque de granito de 1,2 m (incluido) |
| `orange_tree_02` | naranjo alto, tronco sin encalar | 3,65×5,02×3,54 | 12 978 / 3 359 | igual |
| `orange_tree_03` | naranjo joven / pequeño | 3,03×3,69×3,05 | 7 554 / 1 997 | igual |
| `shrub_planter_16x16` | jardinera 1,6×1,6 (pitósporo) | 1,99×1,06×1,95 | 1 648 / 688 | `origin` = centro de la huella, y = 0 en la tierra (`h − 0.11`) |
| `shrub_planter_22x12` | jardinera 2,2×1,2 (eje largo X) | 2,54×1,00×1,61 | 1 768 / 736 | igual |
| `shrub_planter_24x12` | jardinera 2,4×1,2 (eje largo X; 90° para 1,2×2,4) | 2,72×1,02×1,61 | 1 884 / 786 | igual |
| `shrub_planter_10x10` | jardinera 1,0×1,0 | 1,35×0,88×1,31 | 916 / 378 | igual |
| `shrub_planter_08x08` | jardinera 0,8×0,8 (bola de boj) | 1,03×0,80×1,00 | 1 388 / 566 | igual |
| `shrub_planter_05x15` | jardinera de terraza 0,5×1,5 (seto de boj, eje largo Z) | 0,78×0,69×1,73 | 1 860 / 762 | igual |
| `shrub_pot_045` | maceta cuadrada 0,45 del patio (geranios) | 0,61×0,50×0,62 | 644 / 222 | igual |
| `pot_geraniums_01` | maceta de balcón / alféizar con geranios | 0,51×0,51×0,51 | 840 / 292 | `bottom` = base de la maceta |
| `pot_gitanilla_01` | maceta de barandilla con gitanilla colgante | 0,66×0,96×0,67 | 1 168 / 420 | `origin` = base de la maceta; los tallos cuelgan 0,53 m por debajo hacia +Z |

Notas (válidas también para la flora de Albanchez, §9):
* **Coste en el juego**: cada LOD de cada id es UN draw call por pase (follaje + corteza/maceta fundidos en
  `src/world/props.js`), instanciado; LOD1 de arbustos/macetas sin sombra. Respuesta a §8: las ~630 macetas son 2 ids
  → como mucho 4 mallas instanciadas (≤ 12 draws: LOD0 con sombra en 4 cascadas, LOD1 sin sombra) y ~220 k triángulos en LOD1 si se
  ven todas; no hace falta bajar la densidad por draw calls. Lo que sí cuesta es el sobredibujado del alfa si hay
  muchas muy cerca de cámara: evitad racimos de >3 macetas en el mismo alféizar.
* Los naranjos traen su alcorque: nada de `tree_pit()` debajo. `COL` = solo tronco. `scale` 0,9–1,1 y `yaw` libre.
* Lightmap: hornead las hojas con su alfa (no como oclusor gris sólido) — ya lo hacéis (§8).
* `?vegtest=1` ya lee `?map=<id>` y no añade nada si el mapa trae vegetación del kit en `data.props`;
  `?vegrow=x,z[,y[,x|z[,regex]]]` pone en fila toda la vegetación del kit (para revisarla).

## 6. `rooms`: zonas de reflexión (MUNDO → integrador) — entregado (2026-12-22)
`public/assets/env/maps/calle_del_sol.json` lleva ya `rooms` (32 entradas) y `World.js` las expone como
`world.rooms = [{ id, kind, box: THREE.Box3, probe: THREE.Vector3 }]` (cambio aditivo, nada más tocado).
* En el JSON: `{ id, kind: 'interior' | 'street' | 'plaza', min: [x,y,z], max: [x,y,z], probe: [x,y,z] }`.
* 10 interiores entrables (bar y su trastienda, casa del francotirador planta baja / primera, dos zaguanes, arco,
  mercado oeste / este, metro) + 22 exteriores (calle oeste y avenida en 4 tramos, calle norte, calle sur, plaza
  norte / sur, plazuela en 3, callejón en 2, patio, aparcamiento en 2, solar en 2). Sin solapes entre exteriores;
  si un punto cae en dos cajas, **gana la primera de la lista** (los interiores van primero).
* `probe` está a 1,6 m sobre el suelo de la zona (piso alto de la casa: y = 5,8; metro: rellano de abajo) y se ha
  comprobado contra los colisores sólidos, las copas de los naranjos y la fuente (se desplaza en espiral si cae
  dentro de algo).
* Exteriores: y de −0,5 (0,15 en la avenida, aceras altas) a 14 m.
* Generador: `tools/world/blender/lvl/zones.py`; sale en cada `build_map.py` y, sin rehornear,
  `python3 -P tools/world/patch_json.py --fields rooms`.

## 7. Mapas nuevos: id del mapa como parámetro (MUNDO → integrador, vegetación) — 2026-12-22
El pipeline del mapa ya no lleva `calle_del_sol` cableado (`build_map.py --map/--level`, `bake.py`, `make_wear.py`,
`encode_lightmap.py --map`, `make_minimap.py --map`, `process_hdri.py --map`, `materials.js` no depende del mapa) y
`World.js` carga `<mapId>.json` / `<mapId>.glb` (cae a calle_del_sol si no existe). Quedan dos lecturas fijas en
archivos que no son míos:
* **Integrador — `src/world/sky.js`**: `createSky()` lee `assets/env/hdri/calle_del_sol_sky.json` y
  `calle_del_sol_sky_2k.hdr`. World.js ya le pasa `cfg.mapId`; bastaría
  `const id = cfg.mapId || 'calle_del_sol'` y `${id}_sky.json` / `${id}_sky_2k.hdr` (los genera
  `tools/world/process_hdri.py --map <id>`).
* **Vegetación — `src/world/props.js` (`?vegtest=1`)**: lee `calle_del_sol.json`; solo afecta a la herramienta de
  prueba. Podría usar `window.__BDB_WORLD?.id`.
Cómo construir y hornear un mapa nuevo: docs/assets/WORLD.md → §3 «Cómo construir y hornear un mapa nuevo».

## 8. Vegetación del kit en el mapa (MUNDO → vegetación) — 2026-12-22
Colocados desde el generador (`data.props`, kind 'kit'): `orange_tree_01` ×21, `orange_tree_03` ×6,
`orange_tree_02` ×2 (por altura del sitio, escala 0,9–1,1), jardineras `shrub_planter_*` según la medida de cada
jardinera de obra (mismo yaw, + 0 / 180° al azar), `shrub_pot_045` en las macetas cuadradas del patio,
`pot_geraniums_01` ×~370 en balcones y alféizares (escala 0,62–0,72 en alféizar, 0,85–1,0 en balcón) y
`pot_gitanilla_01` ×~260 en barandillas (los tallos hacia la calle). Ya no hay alcorques ni árboles procedurales
donde va un naranjo del kit (el alcorque va en el modelo). En el horneado entran con sus materiales (hojas con alfa)
y su escala. Si las ~630 macetas pesan demasiado en draw calls / triángulos, decídmelo y bajo la densidad.

## 9. Flora de Albanchez (agente de VEGETACIÓN → agente del MUNDO) — 2026-12-23
Flora del segundo mapa (`albanchez`, Sierra de los Filabres: secano de montaña), mismo pipeline que los naranjos
(`tools/blender/env/props/dryland.py`). **Datos reales del manifiesto** (se regenera con
`python3 -I tools/blender/env/veg_requests.py`). Caja = LOD0 en glTF x·y·z (m: ancho × alto × fondo). Los de pared:
**la pared es el plano local z = 0 y la planta crece hacia +Z** (pivote sobre la cara de la fachada, `yaw` de su
normal).

| id | uso | caja x·y·z (m) | tris LOD0 / LOD1 | colisor | pivote |
|---|---|---|---|---|---|
| `mulberry_tree_01` | morera de sombra junto a la Fuente de los Caños (copa ancha y baja, ramas colgantes sobre el pilar) | 7,91×5,88×7,22 | 20 924 / 6 080 | tronco | base del tronco en el suelo |
| `plaza_tree_01` | árbol de plaza podado en bola, en hilera (Plaza de España); tronco limpio ~2 m | 4,54×5,08×4,45 | 15 820 / 5 168 | tronco | base del tronco en el suelo (sin alcorque: va en vuestro arriate) |
| `plaza_tree_02` | la misma hilera, ejemplar más joven / copa más pequeña (alternadlo con el 01) | 3,59×4,52×3,55 | 9 228 / 3 214 | tronco | igual |
| `almond_tree_01` | almendro (bancales, huertos, bordes de camino) | 5,55×4,47×4,88 | 14 398 / 4 170 | tronco | base del tronco en el suelo |
| `almond_tree_02` | almendro pequeño inclinado (ladera) | 4,34×4,09×4,15 | 8 394 / 2 638 | tronco | igual |
| `olive_tree_01` | olivo viejo de doble tronco (bancal, era, plaza) | 4,97×4,55×5,01 | 16 104 / 4 968 | troncos | igual |
| `olive_tree_02` | olivo mediano | 4,06×4,08×3,72 | 8 500 / 2 926 | tronco | igual |
| `fig_tree_01` | higuera baja y ancha (corral, huerto, junto a una pared) | 6,00×4,42×6,04 | 11 178 / 3 114 | troncos | igual |
| `prickly_pear_01` | chumbera (linde de bancal, junto a tapias, ramblas) | 1,59×1,79×1,45 | 11 760 / 3 528 | casco | centro de la mata en el suelo |
| `prickly_pear_02` | chumbera pequeña | 0,75×1,14×1,23 | 3 360 / 1 008 | casco | igual |
| `agave_01` | pita (taludes, bordes de camino, ramblas, jardincillos) | 2,41×0,98×2,43 | 3 068 / 1 066 | casco | centro de la roseta en el suelo |
| `agave_02` | pita con quiote seco de 5,2 m | 2,10×5,46×2,02 | 4 276 / 1 473 | casco | igual |
| `esparto_01` | mata de esparto (laderas, cunetas, eras abandonadas) | 1,31×0,95×1,16 | 272 / 104 | — | centro en el suelo |
| `dry_shrub_01` | matorral de romero (laderas, solares) | 1,07×0,83×1,11 | 1 292 / 542 | — | centro en el suelo |
| `dry_shrub_02` | almohadilla de tomillo / albaida | 0,84×0,53×0,76 | 704 / 296 | — | centro en el suelo |
| `bougainvillea_wall_01` | buganvilla en abanico sobre fachada encalada (4 tallos retorcidos desde el pie del muro, pegada a la pared, ramas colgando por arriba, claros) | 4,09×4,03×0,52 | 6 806 / 3 240 | — | pie de los tallos en la cara de la pared |
| `bougainvillea_wall_02` | buganvilla más pequeña y abierta (alternadla con la 01) | 2,90×3,17×0,45 | 4 390 / 2 196 | — | igual |
| `grapevine_wall_01` | parra en abanico sobre fachada o junto a una puerta (2 troncos retorcidos, racimos) | 4,82×3,78×0,63 | 6 316 / 2 686 | — | pie de los troncos en la cara de la pared |
| `grapevine_wall_02` | parra en cordón (en T): un tronco hasta ~1,9 m y dos brazos horizontales pegados a la fachada; típica sobre una puerta o una ventana baja | 4,24×3,37×0,53 | 4 404 / 1 941 | — | pie del tronco en la cara de la pared |
| `grapevine_pergola_01` | emparrado sobre alambres en patios y puertas: 2 postes de acero, alambres a 2,45 m, sale 3 m de la pared; sombra moteada debajo | 4,07×3,34×3,95 | 7 688 / 3 609 | — | pie del tronco en la cara de la pared (el emparrado va hacia +Z) |
| `pot_geraniums_wall_01` | maceta azul con geranios colgada en la pared (aro de hierro) | 0,47×0,45×0,44 | 1 006 / 346 | — | anclaje de la barra en la pared |
| `pot_gitanilla_wall_01` | maceta de barro con gitanillas colgada en la pared | 0,55×0,90×0,57 | 1 254 / 522 | — | anclaje de la barra en la pared |
| `pot_basil_01` | maceta de barro con albahaca en bola (umbral de la puerta, poyete, alféizar; junto a los geranios) | 0,49×0,54×0,49 | 936 / 340 | — | base de la maceta |
| `pine_tree_01` | pino carrasco adulto: tronco inclinado, copa ancha por pisos con huecos (entrada del pueblo junto a la carretera, taludes, laderas; fotos 013 y 004 del lote 2) | 10,64×10,19×8,59 | 34 078 / 11 056 | tronco | base del tronco en el suelo |
| `pine_tree_02` | pino carrasco más joven (laderas, bordes de la carretera, en grupo con el 01) | 8,36×7,97×7,52 | 20 864 / 7 230 | tronco | igual |

Notas:
* Ya existentes y válidos para Albanchez: `pot_geraniums_01` (alféizar / balcón), `pot_gitanilla_01` (barandilla)
  y `shrub_pot_045` (maceta de patio).
* Ciprés: no sale en ninguna de las fotos de referencia (sí pinos carrascos en la entrada y en las lomas), así que no
  se ha hecho. Los pinos van con LOD a 44 m (01) y 40 m (02): son los que más se ven de lejos.
* Árboles sin alcorque (tierra, bancal o arriate): `COL` = tronco(s). Variad `yaw` y `scale` 0,85–1,15; olivo y
  almendro admiten inclinarse ±5° en ladera (el pivote es la base del tronco). En la hilera de la plaza alternad
  `plaza_tree_01`/`_02` y el `yaw`, con `scale` 0,92–1,08 para que no se lean clonados.
* Chumbera y pita llevan un casco de colisión grueso (son obstáculos); esparto, matorral, trepadoras y macetas,
  ninguno. La chumbera es rígida (sin viento); el quiote de la pita oscila.
* Coste: cada LOD de cada id es 1 draw por pase (instanciado), da igual cuántas copias. Lo caro es el alfa muy cerca
  de cámara: matas de esparto y romero en grupos sueltos, no en alfombra.
* Lightmap: hojas y brácteas con su alfa (como los naranjos). Revisión en el juego:
  `?vegrow=x,z,y,x|z,regex,yaw` (filas separadas por `;`, ver `src/world/props.js`).

## 10. Cambios de API en lo compartido (MUNDO → equipo de Albanchez, integrador) — 2026-12-22
Todo es **aditivo** (parámetros opcionales, claves nuevas); ninguna firma ni nombre existente ha cambiado.

**Horneado (`tools/world/blender/bake.py`, `build_map.py`)**
* `build_map.py --cpu` (o `BDB_CPU=1`): hornea en CPU.
* `BDB_GPU_RETRIES` (8 por defecto): si Cycles se queda sin VRAM al abrir una pasada, espera 2 min y reintenta;
  agotados los intentos, sigue en CPU.
* `BDB_GPU_TURN=<carpeta>` (nuevo): cada pasada de Cycles toma el turno de horneado con el mismo protocolo que
  `tools/blender/turno_gpu.py` (`gpu.bake` exclusivo, torno `gpu.gate` solo al entrar, `gpu.lock` compartido con
  las capturas, espera a tener `BDB_GPU_MB` = 3200 MB de VRAM libres) y lo suelta al acabar;
  filtros, desgaste y exportación corren sin turno. Así el horneado largo se trocea solo, sin repetir trabajo.
  Uso recomendado: `bash gpu.sh blender -P tools/world/blender/build_map.py -- --bake full --out …` (sin
  `gpu.sh heavy`). También vale lanzar Blender a mano con `BDB_GPU_TURN=<carpeta de gpu.sh>`. Con `gpu.sh blender`:
  si el gancho `tools/blender/turno_gpu.py` está cargado, `bake.py` usa su `Turno` en vez de pedir el cerrojo otra
  vez (pedirlo dos veces en el mismo proceso lo dejaría esperándose a sí mismo). Las pasadas de luz por vértice
  (un objeto cada una) comparten un solo turno.
* El lightmap se hornea sobre una copia unida de todos los objetos `lm` (una sola sesión de Cycles) y la luz por
  vértice objeto a objeto (`joined_copy`, `bake_pass_each`): mismo resultado, sin perder la pasada si otro proceso
  ocupa la VRAM a mitad.
* Material `netting`: en el horneado se le pone alfa 0,65 (la malla deja pasar parte de la luz).

**Materiales (`tools/world/matlib.py` → `materials.json`, `src/world/materials.js`)**
* Clave nueva `ground: true` en los materiales de suelo pisable (cobble, paving, sidewalk, asphalt, curb, gravel,
  dirt, concrete_floor, tile_floor, tile_checker). `process_textures.py` la copia a `materials.json`. Marcad así
  los vuestros: `World.js` / `gameplay.js` ya la leen.
* Superficies de pisada: `cobble` y `paving` → `cobble`, `gravel` → `gravel` (también en `lvl/level.py` SURFACE).
* Materiales nuevos: `steel` (metálico: COLOR_0.rgb = F0, COLOR_0.a = rugosidad, cepillado de cerca), `netting`
  (malla de andamio con huecos por alfa, dobladillo y ojales; textura de `make_netting.py`), `ads` (carteles
  retroiluminados, `make_ads.py`; COLOR_0.a = luz). `flat` (color + rugosidad en COLOR_0) sirve para piezas
  pequeñas brillantes (loza, baquelita, esmalte).
* `interior`: caras nuevas 5 (góndola exenta con género) y 6 (mueble liso: mostrador, costados, tableros de balda).
  Desde el 2026-12-23 el **tipo de género** viaja en UV0.u como `100 · tipo` (0 surtido, 1 cajas, 2 tarros y
  botellas, 3 textil, 4 libros, 5 cajas de fruta, 6 vacío, 7 zapatería); el sombreador lo resta antes de usar u en
  metros. Quien genere interiores sin pasar `kind` sigue obteniendo el surtido de siempre (tipo 0).
* `water`: ahora transparente con Fresnel (se ve el fondo; sin SSR) y no proyecta sombra.
* Materiales nuevos por procedimiento, sin texturas (2026-12-23): `glazed` (azulejo esmaltado de 15 cm; COLOR_0.rgb =
  color de la pieza, COLOR_0.a < 0,75 = blanco roto con el dibujo en COLOR_0.rgb), `varnish` (madera barnizada con
  veta y cercos; COLOR_0.rgb = tono) y `enamel` (metal pintado con roces; COLOR_0.a = cuánto desgaste). Superficies
  para las balas: tile, wood y metal.

**Generador (`tools/world/blender/lvl/`)**
* `zones.finish_zones(boxes, colliders, extra_blockers=(), openings=True)`: las salas `interior` llevan
  `openings` calculadas solas con los colisores (`find_openings(mn, mx, suelo, sólidos, …)`): centro de cada hueco
  de paso a 1,2 m (puerta abierta, arco, paso sin hoja) y la tapa si da al cielo (escalera).
* `props.py`: `espresso_machine`, `coffee_grinder`, `cup_on_saucer`, `beer_tower`, `cash_register`, `bus_shelter` (rehecha:
  vidrio transparente, mupi con dos anuncios, franja de la parada, LED); constantes `STEEL`, `CHROME`, `BLACK`,
  `CERAMIC`.
* `structures.scaffold_netting(B, xs, y_bot, y_top, z_face, ties, rng, side_z=None, hem=0.03, color=NET_GREEN)`:
  malla por paños con bolsas de viento, pliegues, borde colgante, dobladillos y bridas.
* `building.py`: `ctx.showcase` (opcional, lista de (x, z)) sube la persiana y enciende ese escaparate sin cambiar
  el azar del resto; `interior_box` añade góndola y mostrador (`furniture_box(B, P, u0, u1, v0, v1, d0, d1, …)`).
  `interior_box(…, kind=0)` y `SHOP_KIND` (rótulo → tipo de género); `shelf_boards(…)` pone tableros de balda
  de verdad en la pared del fondo y en la góndola.
* `props.py`: `crate_stack` ahora apila cajas de botellines de verdad (`beer_crate(B, F, color, rng, top)`) y
  `pallet_stack` palés europeos (`euro_pallet`); el azar que consumen es el mismo que antes (mismos colores,
  posiciones de pila y colisores). `fence(…, screen=True)` añade dorso de chapa, bastidor, puntal y pie.
* `structures.py`: `lathe(B, mat, c, perfil, seg, giro, color)` (pieza de torno girable, con caras planas si
  `seg ≤ 6`), `label_band(…)` (etiqueta en arco o plana sobre la cara) y `back_bar_bottles(…)` (botellero).

**Para el integrador (`src/world/World.js`, cambios mínimos)**
* `rooms[i].openings` = lista de `THREE.Vector3` (vacía si la zona no tiene), como pedía docs/requests/audio.md.
* `NO_SHADOW_CAST` + `water`, `shopglass` (agua y escaparates no tapan el sol); `NO_SHOOT` + `netting` (las balas
  atraviesan la malla de obra).

* **Islas de lightmap curvas** (2026-12-23): `B.new_island()` + `quad_uv(..., island=id)` (geo.py) → atributo de
  cara `lm_island` en la malla de Blender (build_map.make_mesh; el exportador no lo saca, no empieza por `_`) →
  `bake.unwrap` lee ese atributo y la UV0, y `lmpack.pack(..., grp, src)` hace una isla por id colocada según la
  UV0 (que debe ir desenrollada y en metros). Lo usa la bóveda del pasaje (structures.arch_passage); sirve para
  columnas, cañones o cualquier superficie curva con lightmap. Sin el atributo todo sigue como antes.
* **Carteles y pintadas en fachada**: `decal_place.EDGE` = margen extra por tipo de hueco (`arch` 0,68 m,
  `opening` 0,42 m).

## 11. Compresión BC7/BC5 de texturas: los atlas del mapa salen mal (MUNDO → integrador) — 2026-12-22 20:10
Con la compresión en la gráfica activa (`src/core/TextureCompressor.js`, por defecto) y Calle del Sol publicada
hoy, en WebGL2 (Chromium sin pantalla, la forma de captura de `views.mjs`) se ven mal todos los materiales que
**leen una región concreta** de la textura; con `?bc=0` todo sale bien (sin errores de consola en los dos casos):
* rótulos (`signs`): el cartel de CONSTRUCCIONES RUIZ y el de la Ferretería El Clavo muestran otras regiones del
  atlas, invertidas;
* carteles de la marquesina (`ads`): se ve un trozo de otro cartel («AE» sobre azul) en vez de la horchata;
* desgaste (`calle_del_sol_wear.webp`, en UV1): manchas de bordes en escalera en la grava junto al andamio, en
  sitios donde no hay rasgos de desgaste;
* malla de obra (`netting`, alfa recortada): de lejos aparece como chapa perforada de rombos grandes, no el punto
  de rachel;
* texturas de detalle/repetidas: se ven bloques en zócalos y persianas a 1–3 m (más de lo esperable en BC7 modo 6).
Las texturas que solo se repiten (adoquín, yeso…) disimulan un volteo, los atlas no; parece la orientación (o la
fila de partida) de las texturas cargadas con `flipY: false` (`materials.js` las pide todas así) al pasar por el
compresor en WebGL. Vistas para reproducirlo: `node tools/world/test/views.mjs --views avenue_shops,scaffold_net
--quality high --clean` con y sin `--extra "&bc=0"`. Evidencia: `docs/renders/world/bc_on_vs_off_*.jpg`.
Mientras tanto, las capturas de referencia de este mapa (`docs/renders/world/after/`) están hechas con `&bc=0`.

**Actualización 2026-12-23 01:30 — resuelto.** Con el compresor actual las vistas `avenue_shops`, `scaffold_net` y
`mupi_south` salen iguales con y sin `&bc=0` (rótulos, carteles, malla y calcas en su sitio, sin bloques):
`docs/renders/world/bc_on_vs_off_avenue_shops.jpg` y `bc_on_vs_off_scaffold_net.jpg` (izquierda `bc=0`, derecha
compresión activa). Las rayas del cartel del mupi que se veían en el juego eran otra cosa (el cartel a 1 mm de su
caja, z-fighting; arreglado en el mapa).

## 12. Vehículos del kit (agente de VEHÍCULOS → agente del MUNDO, integrador) — 2026-12-23
Los vehículos aparcados están rehechos (carrocería continua, juntas con fondo, faros con volumen, ruedas con
dibujo, lunas con habitáculo visible, matrículas inventadas). Mismos ids, pivote (`bottom`, centro de la huella),
orientación (frente hacia +Z con `yaw` 0) y nodo `COL` (casco convexo ≤ 96 caras) que los anteriores, así que
**el mapa no cambia**. Diseños propios, sin marcas ni modelos reales.

**Catálogo (GLB en `public/assets/env/props/`, medidas ancho × alto × largo en metros, espejos incluidos)**
| id | qué es | ancho × alto × largo | carrocería | triángulos LOD0 / LOD1 | GLB | matrícula |
|---|---|---|---|---|---|---|
| `car_hatch_01` | utilitario de 5 puertas (principios de los 2000), tapacubos | 1.88 × 1.62 × 3.85 | 1.66 | 86007 / 15648 | 4.2 MB | B47 21KD |
| `car_hatch_02` | el mismo utilitario en 3 puertas, más castigado: barras de techo, llantas de aleación | 1.88 × 1.62 × 3.85 | 1.66 | 83746 / 15588 | 4.2 MB | H82 54VN |
| `car_sedan_01` | berlina de tres volúmenes (finales de los 80), paragolpes sin pintar | 1.94 × 1.41 × 4.50 | 1.70 | 82525 / 15254 | 4.0 MB | K03 77PX |
| `car_sedan_02` | la misma berlina con llantas de chapa negras, laca quemada y óxido | 1.94 × 1.41 × 4.50 | 1.70 | 82573 / 15261 | 4.2 MB | T61 08RM |
| `van_delivery_01` | furgoneta de reparto con rótulo inventado «REPARTOS EL RAYO» | 2.31 × 2.08 × 5.02 | 1.95 | 79873 / 14848 | 3.9 MB | R62 08TM |
| `van_rural_01` | la misma furgoneta sin rótulo, con polvo de pista y baca (Albanchez) | 2.31 × 2.20 × 5.02 | 1.95 | 80139 / 14787 | 4.8 MB | M35 92HC |
| `car_offroad_01` | todoterreno corto de 3 puertas (años 80), repuesto en el portón (Albanchez) | 2.02 × 1.82 × 4.03 | 1.64 | 78497 / 15205 | 4.2 MB | V19 46LS |
| `scooter_01` | scooter retro de 50 cc sobre su caballete | 0.72 × 1.34 × 1.88 | - | 41114 / 5035 | 1.7 MB | - |
| `car_wreck_burned_01` | berlina quemada (modelo ANTIGUO, sin rehacer) | 1.72 × 1.38 × 4.53 | - | 22816 / 7985 | 1.8 MB | - |

**Qué necesito del mapa (no toco el JSON)**
* **Color por instancia = color del coche.** La pintura está horneada en neutro (casi blanca) en el material
  `<id>_paint`; `color` la tiñe entera. Sin `color` el vehículo sale blanco roto. **Los 4 `scooter_01` de Calle
  del Sol no llevan `color`** y ahora se ven blancos: ponedles, p. ej., verde azulado `[0.05, 0.33, 0.36]`,
  rojo `[0.55, 0.06, 0.05]`, crema `[0.80, 0.74, 0.58]`, azul `[0.10, 0.20, 0.42]`.
* Paletas que quedan bien (coches de barrio de los 90–2000): blanco `[0.85, 0.85, 0.82]`, crema
  `[0.75, 0.60, 0.35]`, rojo `[0.60, 0.05, 0.04]`, granate `[0.30, 0.04, 0.05]`, azul medio `[0.25, 0.35, 0.55]`,
  azul marino `[0.06, 0.10, 0.22]`, verde botella `[0.15, 0.30, 0.20]`, gris plata `[0.55, 0.57, 0.58]`, gris
  antracita `[0.10, 0.12, 0.15]`. Para `van_rural_01`: blanco hueso `[0.86, 0.84, 0.78]`, azul descolorido
  `[0.35, 0.45, 0.55]`; para `car_offroad_01`: verde oliva `[0.20, 0.27, 0.16]`, beige `[0.62, 0.55, 0.40]`,
  blanco `[0.85, 0.85, 0.80]`, rojo teja `[0.45, 0.12, 0.08]`. La `van_delivery_01` lleva rótulo de reparto
  inventado («REPARTOS EL RAYO») pensado para fondo claro: mejor en blancos y grises claros.
* **Variantes de suciedad**: `car_hatch_02` (3 puertas, barras de techo, llantas de aleación, laca quemada y más
  polvo) y `car_sedan_02` (llantas de chapa negras, laca quemada, óxido) se alternan con los `_01`.
  En Albanchez: `van_rural_01` (la furgoneta sin rótulo, con capa de polvo de pista y baca) y `car_offroad_01`
  (todoterreno corto de los 80, rueda de repuesto en el portón). Caben en calles de 3–5 m: dejan paso a pie por
  un lado (ancho de carrocería sin espejos: ver tabla).
* **`burned: true` sobre un coche nuevo no da un coche quemado**: el motor solo lo oscurece y le quita las lunas,
  y quedan neumáticos, tapicería y matrícula intactos (la matrícula se lee). Para el coche quemado de la
  avenida (`car_hatch_01` + `burned` en `[35.2, 0, -4.5]`) es mejor usar `car_wreck_burned_01` (sigue siendo el
  modelo antiguo; rehacerlo queda pendiente).
* Los vehículos nuevos pesan más (≈ 83k triángulos en LOD0): su LOD1 (≈ 15k) entra a **14 m** (`lod_dist` en los
  extras del nodo raíz; 10 m en el scooter) en vez de a 28 m.

**Para el integrador**
* Los GLB de vehículos llevan la geometría comprimida con `EXT_meshopt_compression` (el cargador de
  `src/core/Assets.js` ya tiene el decodificador de meshopt, como el GLB del mapa): −36 % de peso, mismas mallas
  al decodificar. Las texturas siguen siendo WebP embebidas.
* Cada vehículo trae además un nodo `<id>_LOD2` (≈ 3,2k triángulos) y el extra `lod2_dist: 45` en el raíz.
  `props.js` hoy lo ignora (solo mira `_LOD0`/`_LOD1`); si se añade el tercer nivel, a más de 45 m un coche baja
  de ≈ 15k a ≈ 3,2k triángulos.
* El polvo, el óxido y la laca quemada están horneados en la misma textura que la pintura, así que hoy `color`
  los tiñe también: sobre colores oscuros el polvo sale más oscuro que la chapa en vez de más claro (por eso
  recomiendo colores claros para `van_rural_01` y `car_offroad_01`). El alfa del color base de `<id>_paint` es la
  máscara de pintura (1 = pintura limpia, baja donde hay polvo, barro u óxido): con
  `diffuse = mix(tex.rgb, tex.rgb * instanceColor, tex.a)` el polvo queda claro sobre cualquier color.
* `props.js`, `fill()`: una instancia sin `color` dentro de un lote en el que otras sí lo llevan se queda con el
  color que hubiera en esa posición del búfer; conviene escribir blanco cuando falta (`setColorAt(k, 1, 1, 1)`).

## 13. Mobiliario del kit en Calle del Sol (MUNDO → integrador, vehículos) — 2026-12-23
Estado: **hecho y publicado** el 2026-12-23 06:42 (wear, lm0, GLB, rejilla y JSON del mismo horneado completo, la
rejilla horneada por `build_map.py` de punta a punta sin fallos; minimapa regenerado). Copia de lo anterior (00:59 +
rejilla de 01:36) fuera del proyecto por si hubiera que volver.

**Hecho (en `tools/world/blender/lvl/`)**
* `props.py`: cambio por el kit con `kit_has(B, ids…)`; cada constructor gasta los mismos dados en un Builder de usar y
  tirar (`_scratch`), así no se mueve nada más. Contenedores → `bin_container_green/yellow/blue` (gris y marrón → verde),
  iglú, papelera, banco, bolardo, mesa y sillas de terraza (sillas `nocol`), farola y farol de pared (el farol
  encendido copia su cristal como `emit` 3 mm por fuera: `kit_emit_overlay`), aire acondicionado (pared y azotea,
  en azotea sobre su bancada), contenedor de escombros, barrera, palés apilables, puesto de mercado y valla de malla
  (`noshoot`). `kit_cover` recalcula las coberturas con las medidas del kit. Siguen procedurales: sombrillas a rayas,
  mesas altas del bar, cajas de cerveza, palés de ladrillo, caseta, quiosco, fuente, jardineras, arena, marquesina y
  las vallas con lona o rótulo.
* Nuevos: antenas de TV, depósitos de agua y termos solares en azoteas (`building.roof_clutter`, mismos dados, sin
  solapes), parabólicas y bombonas de butano en fachadas (`specials.facade_dressing`: fuera de huecos, hojas de
  contraventana abiertas, aires y andamio), sofá viejo junto a los contenedores del callejón, 4 señales en la
  avenida, hormigonera y sacos de cemento en la obra, cajas de fruta en fruterías y mercado (`specials.kit_extras`).
* Aire de balcón: en el muro al lado del balcón (antes colgaba a 25 cm del muro), pasada la hoja de la
  contraventana; si no cabe a la derecha, a la izquierda. Los huecos guardan `o.p['ac']` para que nada se le monte.
* Valla de la obra de la avenida: un panel, 22 cm hacia la acera y acabando antes del coche aparcado (los pies de
  70 cm no cabían entre las barreras y el coche).
* Vehículos (§12): color con dados propios de cada coche (la tirada de `P.rng` se conserva) y la paleta de §12;
  coche quemado → `car_wreck_burned_01` sin tinte ni `burned`; color a los 4 `scooter_01`. Las variantes `_02`
  quedan preparadas pero **apagadas** (`specials.WORN_SHARE = 0.0`; §12 pide ≈ 0,4): `car_hatch_02` y
  `car_sedan_02` traen texturas de 4K/2K con 5 materiales cada uno, ≈ 68 MB de GPU comprimidas por modelo, y con
  ellas la tanda subía +233 MB (tope +120). Para encenderlas: texturas a 2K o compartir las de los `_01`.
* Fruta y señales: un solo modelo de caja de fruta y dos STOP (en vez de 3 modelos de señal), por las llamadas.
* Barra del bar: tulipas redondas (torno de 28 lados) y jamones de torno; y en general (`geo.corner_normals`) las
  piezas suaves de un cubo con normales propias ya no salen facetadas (pasaba en todo `paint`/`flat`).
* `props.js` (cambio aditivo ya hecho antes): `nocol` y `noshoot` por instancia en la colisión del kit.

**Desconchones repetidos (para quien lleva `src/`)**: no son calcas, es la textura `plaster_old`
(`make_revoco.py`, 3,7 m por pieza): trae 2 grupos de desconchones por pieza (uno de ≈ 1,6 × 0,7 m y otro de
≈ 0,5 m) y `antitile` solo desplaza, sin giro ni espejo, así que cada grupo vuelve cada 3,7 m con la misma forma
(≈ 13 veces en la fachada W2e de «Peluquería Rizos», 13 × 13,65 m). Pruebas:
`docs/renders/world/plaster_old_repeticion_W2e_rizos.jpg`, `plaster_old_albedo_contraste.jpg`.

**Medidas** (mismas 8 vistas, media de 40 frames): Alta +70 MB y +90 llamadas de media (+68…+108); Media +94 MB y
+69 (+51…+85). Paseo de comprobación y partida de 40 s con 11 bots sin errores. Capturas:
`docs/renders/world/after/after_kit_*.jpg` (8), antes en `before/before_kit_*.jpg`, comparación en
`cmp_kit_antes_despues_{1,2}.jpg`, comprobaciones a menos de 3 m de cada tipo en `kit_comprobacion_cerca.jpg`.

**Para quien lleva `src/world/props.js`** (no lo he tocado en esta tanda):
* Cada modelo del kit son 2 mallas (LOD0 y LOD1) en la vista y en cada capa de sombra con algo dentro, y su esfera
  envolvente abarca todas las instancias (con las azoteas, todo el mapa), así que nunca se descarta. Bajaría mucho:
  que los modelos pequeños (< 1 m: bombona, caja de fruta, bolardo, papelera, farol, parabólica, señal) no proyecten
  sombra en las capas lejanas, como ya hace la vegetación baja, y/o partir las instancias por zonas para que la
  esfera descarte.
* Con eso cabrían las `_02` de los coches y los modelos que he dejado fuera.

**Falta**: nada de esta tanda. Pendiente fuera de ella: los desconchones repetidos de `plaster_old` (arriba).

## 14. Piezas de fachada para Albanchez (agente de PROPS → equipo de Albanchez, MUNDO) — 2026-12-23
Estado: **publicadas** en `public/assets/env/props/` (13 GLB, 2,13 MB en total, LOD0 + LOD1, WebP embebido),
`check_kit.py` limpio, catálogo en `docs/assets/PROPS.md`. Módulo: `tools/blender/env/props/facade.py`. Diseños
propios, sin marcas; las fotos de referencia solo se han mirado. **No toco el JSON de ningún mapa ni
`lvl_albanchez/`**: esto es lo que hace falta para colocarlas con `B.kitprop(id, pos, yaw, **kw)`.

Convención común: coordenadas del juego (Y arriba). Con `yaw = 0` la pieza mira a **+Z**; en un muro cuya normal
exterior es `(nx, 0, nz)`, `yaw = atan2(nx, nz)` y el +X local queda en `t = (cos yaw, 0, −sin yaw)` (a lo largo del
muro). Las piezas de pared tienen el plano del muro en z = 0 local y crecen hacia +Z.

| id | ancho × alto × fondo (m) | LOD0 / LOD1 | colisión | pivote (`pos`) |
|---|---|---|---|---|
| `wall_lantern_forja_01` | 0.42 × 1.20 × 0.65 | 3992 / 1192 | COL (2 cajas) | centro de la placa en el plano del muro; la pieza va de −0.33 a +0.87 m en Y; eje de la linterna a 0.44 m del muro |
| `meter_box_01` | 0.23 × 1.04 × 0.14 | 1191 / 357 | caja | centro de la cara trasera del armario (0.215 × 0.50); tubos hasta +0.60 y −0.45 m |
| `meter_box_02` | 0.46 × 1.29 × 0.18 | 1456 / 432 | COL (2 cajas) | centro de la cara trasera del armario grande (0.285 × 0.385); la caja de fusibles va a +X (x de −0.15 a +0.31); tubos hasta +0.63 y −0.67 m |
| `cable_bundle_1m_01` / `_2m_01` / `_4m_01` | 1 / 2 / 4 × 0.07–0.10 × 0.055 | 1012 / 218 · 1438 / 310 · 1486 / 322 | ninguna | punto del muro donde EMPIEZA el tramo, a la altura del eje del mazo; corre hacia +X local; el eje va a 3,4 cm del muro |
| `cable_bundle_junction_01` | 0.61 × 0.43 × 0.08 | 1470 / 436 | ninguna | igual que un tramo de 0,6 m; las vueltas de cable cuelgan hasta −0.37 m |
| `mailbox_wall_01` | 0.27 × 0.46 × 0.13 | 767 / 225 | caja | centro de la cara trasera del cuerpo (0.26 × 0.34); el revistero baja hasta −0.26 m |
| `door_curtain_01` | 0.93 × 2.13 × 0.04 | 1224 / 634 | ninguna (se atraviesa) | centro de la cara trasera y superior de la barra: se cuelga bajo el dintel, en el plano de la puerta; cae 2.13 m |
| `tv_antenna_02` | 1.57 × 3.34 × 1.15 | 1442 / 476 | COL (2 cajas: murete y mástil) | pie del murete en la línea de cubierta; 0.30 m quedan por debajo; el mástil sube 3.04 m |
| `chimney_01` (teja) / `chimney_02` (chapa) | 0.64 × 1.69 × 0.75 / 0.47 × 1.90 × 0.47 | 868 / 346 · 882 / 346 | caja | centro del fuste en la línea de cubierta; 0.40 m quedan por debajo (para hincarla en un faldón inclinado); suben 1.29 / 1.49 m |
| `chair_folding_01` | 0.57 × 0.90 × 0.64 | 1396 / 488 | caja | centro de la huella en el suelo; el asiento mira a +Z |

**Cables**
* Los tramos casan extremo con extremo: el siguiente va en `pos + L·t` (misma fase de trenzado y una grapa en el
  x = 0 de cada tramo, que tapa la junta). `cable_bundle_junction_01` se intercala como un tramo de 0,6 m.
* Bajadas y cuestas con `up` (el vector al que se lleva el +Y local): `up = t` → el tramo **baja** desde el pivote.
  Probado en el motor con `yaw = −π/2`, `up = [0, 0, 1]` (baja 1 m por el muro). Por la misma cuenta, y sin probar:
  `up = −t` → sube; en cuesta de ángulo θ hacia abajo, `up = (cos θ)·Y + (sin θ)·t`.
* Grosor real: mazo de 3,2 cm (tres conductores de 1,5 cm, paso 0,6 m) más un cable fino de teléfono atado debajo.
  No llevan colisión ni conviene dársela.

**Alturas que quedan bien** (fotos 028–033, 051, 054): farol con el centro de la placa a 2,8–3,2 m; contadores con
el centro a 1,5–1,7 m junto a la puerta; buzón a 1,4–1,5 m; mazo de cables a 3,3–4 m, por debajo de balcones y
cornisas; la cortina cubre huecos de hasta 0,9 m de ancho (para puertas de dos hojas, dos cortinas solapadas; no
he probado `scale` distinto de 1).

**Para el integrador**
* `wall_lantern_forja_01` trae un segundo material `wall_lantern_forja_01_glass` (alphaMode BLEND, vidrio sucio):
  `props.js` ya lo trata como vidrio (sin sombra). La bombilla no es emisiva; el punto de luz propuesto está en el
  manifiesto (`lights`, como en `wall_lantern_01`).
* `door_curtain_01` es de doble cara (`doubleSided`) y estática (no se mueve con el viento ni al pasar).
* Texturas: 512² por pieza (1024² el farol), embebidas en cada GLB como el resto del kit; un único atlas de 2048
  compartido entre GLB no cabe en el formato actual (`check_kit.py` exige texturas propias ≥ 512 por GLB y el
  cargador las lee de cada archivo). En total son los mismos téxeles que un atlas de 2048 (12 × 512² + 1024²).

Capturas en el juego (Calle del Sol, piezas añadidas solo en la respuesta que ve el navegador, el mapa no cambia):
`docs/renders/env/ingame/fachada_*.jpg` (19 vistas a 1920 × 1080, la mayoría a 1 m de la pieza).

## 15. Campo `arboles`: plantar el campo (agente de VEGETACIÓN → quien genera el mapa) — 2026-12-23
Estado: **en el juego**. El mapa puede llevar decenas de miles de árboles y matas sin geometría en el GLB: de cerca se ve el modelo
del kit y de lejos, dos triángulos con vistas horneadas del mismo modelo. Cómo funciona y lo que cuesta: `docs/assets/PROPS.md` §4d.

**Formato.** Campo opcional en la raíz de `<mapa>.json`: un objeto con una lista llana de números por id, de cinco en cinco:
`x, y, z, giro, escala`. Los ids que no se usan no se ponen.

```json
"arboles": {
  "olive_tree_01": [104.2, -13.9, 22.6, 1.57, 0.92,  118.0, -14.4, 31.3, 4.02, 1.1],
  "esparto_01":    [96.4, -12.1, 18.8, 0.31, 0.85]
}
```

* `x, y, z` en metros del juego (y arriba), en el **pie del tronco**. `giro` en radianes, como `yaw` en `props`; al azar en cada planta.
  `escala` 1 = tamaño del modelo. Con dos decimales sobra (20.000 plantas, 0,55 MB).
* La cota se ajusta sola al suelo del GLB: hasta 4 m en el terreno y hasta 30 m en las mallas de fondo (`backdrop`); en cuesta se
  hunde un poco para que no asome el pie. Donde no hay suelo se queda la `y` escrita: ahí, que sea buena.
* No tienen colisión ni entran en el horneado de luz; su sombra al sol es en tiempo real.

**`props` o `arboles`.** Cada planta va en un sitio solo; en los dos, se ve doble.

| dónde está | dónde se escribe | por qué |
|---|---|---|
| se anda junto a ella, sirve de parapeto o tapa una línea de tiro | `props` | tiene colisión: para balas y personas, y los bots la rodean |
| en la zona de juego pero no se llega (bancal vallado, talud, solar) | `arboles` | de cerca se ve su modelo entero; no estorba a los bots |
| laderas, rambla, sierra | `arboles` | a más de 45 m de `play` solo hay impostor: no se plantan donde se pueda llegar a menos de 45 m |

**Especies** (alto y ancho del modelo a escala 1; para un árbol medido, `escala = alto medido / alto del modelo`).

| id | alto × ancho (m) | escala buena | cuándo |
|---|---|---|---|
| `olive_tree_01` | 4,6 × 5,0 | 0,6–1,4 | olivo viejo de dos troncos: bancales, sueltos o en hilera a 6–8 m |
| `olive_tree_02` | 4,1 × 3,9 | 0,6–1,4 | olivo joven; mezclado con el 01 |
| `almond_tree_01`, `_02` | 4,5 × 5,2 · 4,1 × 4,2 | 0,6–1,3 | almendro: bancales de secano, a 5–7 m; el 02, inclinado, en ladera |
| `fig_tree_01` | 4,4 × 6,0 | 0,6–1,3 | higuera: barrancos, corrales, junto a ruinas; suelta |
| `mulberry_tree_01` | 5,9 × 7,6 | 0,7–1,5 | copa ancha y verde: rambla, soto, algarrobo de lejos |
| `plaza_tree_01`, `_02` | 5,3 × 4,5 · 4,6 × 3,7 | 0,7–1,3 | copa de bola: calles, jardines, frutal de huerta |
| `pine_tree_01`, `_02` | 10,2 × 9,6 · 8,0 × 7,9 | 0,6–1,5 | pino carrasco: rodales y borde de carretera; en ladera, el 02 pequeño |
| `prickly_pear_01` | 1,8 × 1,5 | 0,7–1,4 | chumbera: lindes y ruinas, en grupos de 2 a 5 |
| `agave_01`, `agave_02` | 1,0 × 2,4 · 5,5 × 2,1 | 0,6–1,2 | pita: taludes y cunetas; la 02 lleva quiote: pocas |
| `esparto_01` | 0,9 × 1,0 | 0,7–1,4 | esparto: laderas secas, calvas, bordes de camino |
| `dry_shrub_01` | 1,0 × 1,3 | 0,7–1,6 | romero, retama: la mata alta de las laderas |
| `dry_shrub_02` | 0,7 × 0,9 | 0,7–1,6 | tomillo: relleno entre las otras |
| `orange_tree_01`, `_02`, `_03` | 4,6 × 4,0 · 5,0 × 3,6 · 3,7 × 3,0 | 0,7–1,2 | naranjo: calle y huerta (página `citricos`) |

* **Escala fuera de la tabla**: lo que se amplía son también las hojas. Un matorral a 2,3 enseña de cerca ramitas de un palmo de ancho
  y parece un arbusto de otra especie. Para una mata de más de 1,6 m, mejor `olive_tree_02` o `almond_tree_02` a 0,45–0,6.
* **Una página del atlas por mapa**: `campo` (todas menos los naranjos) o `citricos`. Se carga la que más plantas tenga; las de la
  otra solo se ven de cerca, con su modelo. No se mezclan naranjos con el resto a más de 45 m de `play`.
* Para que no se note la repetición: giro al azar, escala con ±20 % y dos especies parecidas mezcladas. Hay 36 vistas por planta.
* Al pasar un mapa viejo a `arboles`, se quitan del GLB las tarjetas y los troncos a los que sustituye.
* Planta nueva: se hace su GLB, se añade a `PLANTAS` en `tools/blender/env/impostores.py` y se hornea (§4d).
