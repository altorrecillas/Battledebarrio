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
