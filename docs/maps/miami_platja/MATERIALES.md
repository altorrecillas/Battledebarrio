# Materiales de los mapas de costa

Suelos y muros `mp_*`. Rótulos, calcas, género del bazar, lona impresa de la Esfera y atlas de coches y plantas los documenta quien los hace.

**Fuentes y licencia.** Los diecinueve son obra propia: salen enteros de `tools/world/miami_platja/texturas/` (ruido periódico, siembra de piedras y
piezas, relieve en metros). No hay descargas ni activos de terceros. Las fotos de referencia solo se han mirado; no hay ni un píxel suyo.

## Rehacer

```
cd tools/world/miami_platja/texturas
OMP_NUM_THREADS=3 nice -n 10 python3 -P suelos.py [mp_panot …] [--rapido]     # fuente en PNG (taller, fuera del repositorio); --rapido: sin supermuestreo
OMP_NUM_THREADS=3 nice -n 10 python3 -P muros.py  [mp_piedra …] [--rapido]
python3 -P vista.py <carpeta> mp_panot [--muro] [--tinte r,g,b]               # vista sin gráfica: 75 cm, tesela entera y 3 × 3
python3 -P procesa.py [mp_panot …] [--ficha]                                  # comprime al borrador y escribe materials.mas.texturas.json
BDB_BORRADOR=<borrador> node capturas.mjs --mats mp_panot [--charco] [--alfa 0.6] [--tint r,g,b] [--map mp_corte_noche]   # en el motor, por turno de gráfica
```

`lienzo.py` lleva lo común (ruido, siembra, grietas, tramas, oclusión) y la tabla `TONOS`: luminancia, contraste y viraje finales de cada material, ajustados al
sol del motor. Las fichas están en `tools/world/matlib_mp_suelos.py` y `matlib_mp_muros.py`. Todo tarda unos 5 minutos con tres hilos.

## Tabla

Color medio en lineal. Normal al tamaño del color; ORM (oclusión, rugosidad, tercer canal) a la mitad.

| id | repite | píxeles | relieve en el juego | color medio | MB | qué es |
|---|---|---|---|---|---|---|
| `mp_asfalto_viejo` | 3,0 m | 1536 | POM 7,5 mm | 0,14 0,13 0,13 | 1,43 | árido claro de 6 a 20 mm pulido, betún comido, grietas largas y piel de cocodrilo a corros |
| `mp_asfalto_parche` | 2,0 m | 1024 | normal | 0,07 0,07 0,07 | 0,55 | aglomerado más nuevo, árido fino, casi cerrado; el corte recto con el viejo lo hace la malla |
| `mp_rojo` | 3,0 m | 1536 | normal | 0,25 0,10 0,08 | 1,17 | pavimento continuo pigmentado, rosado por el sol a nubes, calvas, fisuras y rodadas |
| `mp_losa` | 2,4 m | 1536 | POM 5 mm | 0,27 0,26 0,24 | 1,19 | losa de 60 (U) × 40 (V) a rompejuntas |
| `mp_panot` | 2,4 m | 1536 | POM 9 mm | 0,22 0,21 0,19 | 1,20 | piezas de 20 × 20 de nueve tacos, con hundidas, vencidas y repuestas |
| `mp_rosada` | 2,4 m | 1536 | POM 7 mm | 0,33 0,21 0,17 | 1,22 | baldosa salmón de 40 × 40 con resina y agujas de pino |
| `mp_bordillo` | 2,0 m | 1024 | normal | 0,23 0,22 0,20 | 0,53 | hormigón sin juntas, en seis bandas de 1/3 m |
| `mp_tierra` | 3,0 m | 1536 | POM 9 mm | 0,34 0,28 0,19 | 1,29 | arena gruesa apisonada con china, costra cuarteada y pisadas |
| `mp_cesped` | 2,0 m | 1024 | normal | 0,16 0,16 0,07 | 0,73 | césped ralo de verano con calvas |
| `mp_pintura` | 2,0 m | 1024 | normal, alfa | 0,55 0,54 0,52 | 0,60 | marca vial blanca; U a lo largo de la raya |
| `mp_enfoscado` | 3,0 m | 1536 | normal | 0,67 0,66 0,65 | 1,15 | fratasado y pintado (teñible), regueros a rachas, fisuras y pocos desconchones |
| `mp_hormigon` | 2,0 m | 1024 | normal | 0,27 0,26 0,23 | 0,49 | hormigón visto con coqueras |
| `mp_ladrillo` | 2,0 m | 1024 | POM 9 mm | 0,24 0,16 0,11 | 0,50 | 32 hiladas de 6,25 cm, soga de 25 en U |
| `mp_piedra` | 3,0 m | 1536 | POM 26 mm | 0,33 0,25 0,17 | 1,23 | mampostería ocre de 8 a 40 cm con mortero claro |
| `mp_azulejo` | 1,5 m | 1024 | normal | 0,74 0,73 0,72 | 0,32 | azulejo de 15 × 15 (teñible) |
| `mp_terrazo` | 2,4 m | 1536 | normal | 0,38 0,34 0,28 | 1,22 | terrazo pulido en piezas de 40 × 40, con sus juntas |
| `mp_metal_pintado` | 1,5 m | 1024 | normal; metal en B | 0,73 0,73 0,72 | 0,28 | chapa pintada (teñible) con desconchones y óxido |
| `mp_lona` | 1,0 m | 1024 | normal; luz en B | 0,71 0,71 0,69 | 0,47 | loneta (teñible); B = luz que deja pasar |
| `mp_madera` | 2,0 m | 1024 | normal | 0,22 0,14 0,08 | 0,46 | listón a la intemperie, veta en U, sin juntas |

En total, 16,0 MB.

## Colocación

- UV0 en metros, sin escalar y con V hacia abajo en los muros. Las piezas empiezan en U = V = 0: juntas del panot cada 0,20 m; rosada y terrazo, cada 0,40;
  losa, cada 0,60 en U y 0,40 en V; azulejo, cada 0,15.
- `celdas` y `aparejo` en la ficha: el motor coge para cada pieza del mundo una pieza al azar de la textura. No se combina con `antitile`. `mp_piedra` y `mp_madera`
  van sin nada (se partirían las piedras y la veta); `mp_bordillo`, tampoco (movería la V, que manda en el desgaste).
- **Tinte** (`COLOR_0.rgb`) = color buscado / color medio, en lineal; solo oscurece. Enfoscado `#d8cdbb` = (0,99 0,88 0,74) y `#b9b0a0` = (0,73 0,65 0,54).
- **`COLOR_0.a` en los suelos**: 1 limpio; por debajo, arena que llena primero juntas, grietas y piezas hundidas (0,6 ya deja corros a la vista).
- **`mp_bordillo`**: V en el desarrollo del canto (0 rigola, 0,15 arista, 0,32 trasera), más k/3 por pieza, con k entero. `COLOR_0.a` = 1 pintado de amarillo, 0 hormigón.
  El tercer canal del ORM es el orden en que se pierde la pintura (arista, roces y golpes, primero), no la altura.
- **`mp_pintura`**: `COLOR_0.a` = parte de la marca que queda. El alfa de la imagen es el orden en que se gasta, repartido por igual entre 0 y 1; se lee con `umbral`.
- **`mp_lona`**: `COLOR_0.a` = luz que le llega por detrás; sin lámpara detrás, 0.
- Las normales y el ORM son JPEG con los canales sin mezclar (RGB, no YCbCr) y la Z de la normal a 255: el motor la rehace. A igual error pesan un tercio menos. Quien los recodifique tiene
  que conservar las dos cosas.

## Roca y arena de las calas

Cuatro materiales de `mp_calas` (`tools/world/miami_platja/texturas/calas.py`) más el grano de arena `detail/mp_arena.jpg` (30 cm, 512 px). Son propios y procedurales.

```
cd tools/world/miami_platja/texturas
MP_TEX_FUENTE=<carpeta de trabajo> MP_TEX_SALIDA=<carpeta textures> python3 calas.py [mp_arena mp_conglomerado mp_costra mp_roca_orilla detalle] [--rapido]   # pinta, comprime y escribe la ficha
MP_TEX_FUENTE=… MP_TEX_SALIDA=… python3 calas.py --ficha                                                                                                     # solo la ficha (materials.mas.R.json)
```

| id | repite | píxeles | relieve en el juego | color medio | MB | qué es |
|---|---|---|---|---|---|---|
| `mp_arena` | 3,0 m | 1536 | POM 26 mm | 0,47 0,38 0,26 | 1,26 | arena dorada pisada: hoyos blandos unos sobre otros, conchas y granos sueltos |
| `mp_conglomerado` | 3,0 m | 1536 | POM 40 mm | 0,36 0,20 0,10 | 1,30 | cantos grises y rosados de 2 a 15 cm que asoman de una masa ocre picada; sin dirección |
| `mp_costra` | 2,0 m | 1024 | POM 14 mm | 0,48 0,39 0,30 | 0,68 | la capa clara que hace visera, con hoyos de disolución y grietas finas |
| `mp_roca_orilla` | 2,0 m | 1024 | POM 22 mm | 0,07 0,05 0,04 | 0,71 | roca oscura y mojada, con lapas, algo de verdín y charquitos |

- **UV0 en metros.** En la roca, U a lo largo de la pared y V = −altura, para que los estratos queden horizontales. El antitile solo da saltos, no gira. Ninguno lleva juntas: valen también
  proyectados en caja (así van las rocas sueltas, `tools/blender/env/costa_rocas.py`), con la costura en cualquier sitio.
- **`COLOR_0.a` en `mp_arena`** (`moja` en la ficha): 1 seca y pisada; 0,5 húmeda, compacta y sin huellas; 0 empapada, lisa, oscura y con reflejo.
- **`COLOR_0.a` en la roca** (`arena: 'mp_arena'` en la ficha): 1 limpia; por debajo, arena metida primero en los huecos. `COLOR_0.rgb` es el tinte, como siempre.
- **`pomVc`**: el relieve actúa también en las mallas sin mapa de luz (modo `vc`), que es como va el acantilado.
- **`marea`** (en `mp_conglomerado` y `mp_costra`): por debajo de `alto` metros sobre el mar (y = 0) la roca se oscurece, cría verdín y se moja. El borde lo ponen el ruido (`ruido`) y el
  relieve de la textura, píxel a píxel, así que no depende de por dónde vayan los triángulos. En esa franja tampoco queda arena en los huecos. Sin la ficha no cambia nada.
- Los objetos que usan la misma roca (`mp_roca_*`, `mp_bloque_*`) no llevan textura dentro: su GLB apunta a `../textures/<material>/`. Su oclusión y el tono de cada estrato van en `COLOR_0`,
  que el motor lee si el material lleva `extras.tinte`.

## Hoja de follaje de las calas

`mp_calas_hojas_{color,normal,orm}.webp` (2048 × 1024, 0,44 MB las tres), para los pinos 03, 04 y 05, el palmito y el romero (`mp_matorral_02`). Las hojas se modelan en 3D y se fotografían
con Cycles: agujas finas en manojos, con aire entre uno y otro para que de lejos no se fundan en una hoja ancha.

```
MP_SALIDA=<carpeta> blender -b -P tools/blender/env/costa_calas_hojas.py -- hojas [celdas…]   # las celdas
MP_SALIDA=<carpeta> python3 tools/blender/env/costa_calas_hojas.py atlas                      # las junta y mide la cobertura por mipmap
MP_SALIDA=<carpeta> python3 tools/blender/env/costa_calas.py modelos [ids…]                   # los objetos
```

El lentisco (`mp_matorral_01`) y las colgantes siguen con `mp_costa_hojas`. Las cortezas son las de la costa.

## Barri de Jaén

Veinte fichas de `mp_jaen`, propias y procedurales, hechas por `goma.py`, `barrio_suelo.py`, `barrio_norte.py`, `barrio_sur.py`, `barrio_pintadas.py`, `pinaza.py` y
`tools/blender/env/costa_juegos.py tierra`. Las definiciones están en `tools/world/matlib_mp_barrio_norte.py` y `matlib_mp_barrio_sur.py`. Si se rehace una, hay que pasarle
al final `aligera.py` (y `aligera_cielo.py` al cielo): son las que dejan el peso publicado.

| id | repite | superficie | relieve | qué es |
|---|---|---|---|---|
| `mp_caucho` | 2,4 m | `caucho` | normal | goma continua de gránulo: zonas lavadas, costuras, uso; con charcos y antirrepetición; detalle de 0,30 m en `detail/mp_caucho.jpg` |
| `mp_caucho_roto` | 2,4 m | `caucho` | normal | los archivos de `mp_caucho`, para losetas sueltas y cantos: no es suelo |
| `mp_hormigon_blanco` | 3,0 m | `concrete` | normal | encofrado blanco del cráter: coqueras, juntas, churretes; con charcos |
| `mp_polietileno` | 1,0 m | `plastic` | normal | tableros recortados y toboganes (teñible) |
| `mp_pinaza` | calca | `dirt` | alfa | agujas de pino arrastradas; `COLOR_0.a` es cuánta hay |
| `mp_tierra_removida` | 2,0 m | `dirt` | normal | tierra levantada por el pino caído |
| `mp_tierra_mojada` | 3,0 m | `dirt` | POM 9 mm | los archivos de `mp_tierra`, oscurecidos y con brillo |
| `mp_granate` | 3,0 m | `asphalt` | POM 5 mm | pavimento granate de la avenida |
| `mp_pintura_tactica` | 2,0 m | `asphalt` | normal, alfa | pintura de colores sobre la calzada |
| `mp_losa_trabada` | 2,4 m | `tile` | POM 5 mm | losa gris trabada de las aceras |
| `mp_podotactil` | 0,8 m | `tile` | POM 5 mm | baldosa de botones de los pasos de peatones |
| `mp_grava_volcanica` | 2,0 m | `picon` | POM 14 mm | picón rojizo de los parterres |
| `mp_bloque` | 2,4 m | `concrete` | POM 8 mm | bloque de hormigón visto |
| `mp_canizo` | 2,0 m | `wood` | POM 12 mm | cañizo atado |
| `mp_pintadas` | calca | `concrete` | alfa | 2048 × 2048, 26 pintadas inventadas (sin marcas, nombres ni política). `PINTADAS`, en `matlib_mp_barrio_sur.py`, da la celda y el ancho de cada una; las de `DE_COLOR` traen su color y las demás toman el de `COLOR_0` |
| `mp_cal` | 3,0 m | `plaster` | normal | cal a brocha sobre muro viejo (teñible) |
| `mp_raspado` | 2,4 m | `plaster` | normal | monocapa raspado: poro y árido arrancado |
| `mp_repinte` | 3,0 m | `plaster` | normal | pintura que salta en lascas y deja ver la cal; `sano` 0,55 |
| `mp_gotele` | 1,5 m | `plaster` | normal | gotelé de interior pintado a rodillo |
| `mp_lisa` | 3,0 m | `plaster` | normal | pintura lisa de interior: los archivos de `mp_cal` |

- **Goma:** el tinte solo oscurece. Usar `ja_plaza._goma('#rrggbb')`, que divide por el color medio y baja los tres canales por igual (k = 0,70): si se recorta uno, el azul sale cian.
  `COLOR_0.a` = 1 limpia; hacia 0, arena metida en el poro (0,44 como mucho: por debajo parece pintura levantada). En `mp_hormigon_blanco`, el alfa es el pulido por el roce.
- **`caucho`, `picon` y `chapa`** (chapa grande: contenedor de obra y autobús) son superficies con sonido y salpicadura propios: `src/physics/CollisionWorld.js`, `src/fx/FXSystem.js`.
- Los sitios de las pintadas están en `ja_tapias.PINTADAS`: dos veces como mucho cada dibujo y nunca a menos de 40 m.
