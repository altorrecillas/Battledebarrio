# Materiales de Albanchez

Una sección por familia: fuentes, licencias, medidas y cómo colocarlos.

## Muros y tejados

Programa: `tools/world/albanchez/texturas/muros.py` · ficha: `tools/world/matlib_alb_muros.py` · fuentes generadas: `tools/world/_cache/tex4k/albm_*`.

**Fuentes y licencia.** Los nueve materiales son obra propia: salen enteros de ese programa (ruido periódico, siembra de piedras y piezas, relieve
en metros). No hay descargas ni activos de terceros. Las fotos del pueblo solo se han mirado para medir y para comparar; no hay ni un píxel suyo.

Rehacer y publicar:

```
OMP_NUM_THREADS=4 nice -n 10 python3 -P tools/world/albanchez/texturas/muros.py            # las nueve; o una lista: cal,teja
python3 -P tools/world/process_textures.py --force --only alb_cal                          # una por orden; --force: la firma no ve el cambio de píxeles
```

| id | baldosa | relieve | color medio (lineal) | qué es |
|---|---|---|---|---|
| `alb_cal` | 3,7 m | 29 mm, sin POM | 0,74 0,73 0,70 | enlucido encalado a mano: paños casi lisos que ondulan, corros de grano, bordes de capas viejas y fisuras largas (028, 030, 032) |
| `alb_cal_vieja` | 4,3 m | 4 mm (POM 4,5) | 0,63 0,57 0,49 | cal cremosa que salta en placas de contorno limpio y deja ver el revoco pardo gris; barro, solo en alguna (025, 032) |
| `alb_mamposteria_cal` | 3,9 m | 28 mm (POM 30) | 0,72 0,70 0,66 | la piedra se adivina, con sus caras, bajo una costra de escamas de cal de canto vivo; grietas finas con barro y uno o dos desconchones grandes (039) |
| `alb_zocalo` | 1,15 m | 5 mm (POM 4,5) | 0,26 0,26 0,24 | cemento proyectado: escamas y pellas de 1 a 3 cm, gris neutro (028, 030, 032) |
| `alb_laja` | 2,9 m | 15 mm | 0,17 0,16 0,14 | lajas de pizarra de canto recto, de 12 a 45 cm y más altas que anchas, con junta ocre gris de unos 3 cm (L2-002, 048) |
| `alb_esquisto` | 3,3 m | 24 mm (POM 14) | 0,32 0,28 0,22 | mampostería vista: piedras apaisadas de 6 a 40 cm medio hundidas en mortero claro (003, 065) |
| `alb_ladrillo` | 2,52 m | 15 mm | 0,50 0,40 0,33 | 36 hiladas de 7 cm (4,2 de ladrillo rosado y 2,8 de llaga clara), soga de 28 cm, un 4 % de piezas repuestas en rojo (003, 065) |
| `alb_teja` | 2,82 m | 114 mm (POM 75) | 0,21 0,15 0,11 | 12 calles de 23,5 cm por 8 hiladas de 35,25 cm |
| `alb_madera` | 2,1 m | 7 mm, sin POM | 0,20 0,11 0,07 | tablas verticales de 22 a 30 cm, veta fina y barniz gastado a lo largo (L2-001) |

Publicadas a 2048 las tres de cal y a 1536 las demás (ORM a la mitad): de 1,4 a 2,1 mm por píxel. Las nueve ocupan 18,6 MB.

**Cómo colocarlos**

- El tinte solo oscurece. Tinte = color buscado / color medio, los dos en lineal.
- Zócalo gris corriente (0,60 0,58 0,55), gris oscuro (0,45 0,44 0,43), ocre (1 0,70 0,36). En 028, 032 y 047 el zócalo da entre 0,18 y 0,27
  veces la luz de la pared, y sin azul. En el motor: con 0,60, 0,31 al sol y 0,20 en sombra; con 0,45, 0,24 y 0,15; con 0,36, 0,20 y 0,11. El tinte de antes para el oscuro (0,26 0,28 0,32) salía azul marino.
- `alb_zocalo` va a 1,15 m y con tres cuartos de relieve: a 2,1 m las pellas parecían roca a un palmo. `casas_plan.doma` no deja bajar su tinte de 0,085 + 0,62 × el
  pedido: más oscuro, en sombra se comía el dibujo. También hace de sillar en la iglesia (tinte 1 0,70 0,47) y de césped artificial en la glorieta (0,22 0,40 0,085).
- `alb_esquisto`: con el POM a 26 mm la mampostería parecía de cantos rodados. En el gran muro de la carretera, tinte ocre (1 0,83 0,585) y las UV por 0,70
  (mampuestos de dos palmos, foto 040).
- El zócalo liso y pintado no es el proyectado: es `alb_cal` con tinte.
- Madera: castaño oscuro (0,50 0,48 0,48). Con (0,55 0,42 0,38) sale caoba: R/G 2,3-2,6 en el motor, y la puerta de L2-001 da 1,35-1,55. Sin tinte es
  la puerta comida por el sol.
- V va hacia abajo en los muros y hacia el alero en los tejados. En la teja, U sigue el alero: las calles bajan por la pendiente.
- El ladrillo pide la V en múltiplos de 0,07 m para que el corte caiga en la llaga. Verdugada de iglesia y contención: tira de `alb_ladrillo` de 0,14 m
  cada 0,8-1 m, un centímetro por delante de `alb_esquisto`. No va dentro de la textura porque el muro de la carretera no la lleva.
- Aleros encalados: la teja de geometría con `alb_cal`. Ningún tinte blanquea `alb_teja`.
- La cal vieja y la mampostería encalada son la excepción: una fachada de cada siete u ocho. La cal limpia manda.
- La textura no redondea la esquina: el canto de 3 a 6 cm lo pone la geometría.
- `alb_laja` es para zócalos de hasta 1,5 m: en una fachada entera se ve la repetición a partir de 15 m.
- `alb_laja` lleva suciedad propia, más floja (`wear` en `matlib_alb_muros.py`): con la general, la piedra oscura salía negra al pie de las fachadas.
- Las bandas ancladas del muro de la carretera son hormigón, no piedra.

## Suelos y piedra seca

Programa: `tools/world/albanchez/texturas/suelos.py` · ficha: `tools/world/matlib_alb_suelos.py` · fuentes generadas: `tools/world/_cache/tex4k/alb_src_*`.

**Fuentes y licencia.** Los ocho materiales son obra propia: un campo de alturas en metros hecho pieza a pieza, del que salen la normal, la
oclusión y el color. No hay descargas ni activos de terceros. Las fotos del pueblo solo se han mirado para medir y comparar; no hay ni un píxel suyo.

Rehacer y publicar (la firma no ve el cambio de píxeles, de ahí `--force`):

```
OMP_NUM_THREADS=4 nice -n 10 python3 -P tools/world/albanchez/texturas/suelos.py            # todos; o una lista: adoquin canto losa
nice -n 10 python3 -P tools/world/process_textures.py --force --only alb_adoquin,alb_canto,alb_losa,alb_hormigon,alb_cemento,alb_tierra,alb_bancal
```

| id | baldosa | POM | color medio (lineal) | qué es |
|---|---|---|---|---|
| `alb_adoquin_rojo` | 2,7 m | 3,8 mm | 0,20 0,13 0,11 | octógono y cuadrado en una pieza; paso de 22,5 cm; un 10 % de piezas grises y un 32 % a medias (024, 031, 035, 037) |
| `alb_adoquin_gris` | 2,7 m | 3,8 mm | 0,15 0,14 0,13 | la misma trama en gris oscuro, con alguna pieza rojiza |
| `alb_canto` | 2,3 m | 7,5 mm | 0,18 0,18 0,18 | canto rodado gris azulado de 8 a 20 cm, casi a ras del mortero (056, 061) |
| `alb_losa` | 3,9 m | no | 0,44 0,34 0,26 | travertino a rompejuntas: hiladas de 30 cm, largos de 37 a 75; el tono cambia de losa a losa (049, 050, 007) |
| `alb_hormigon` | 3,7 m | no | 0,33 0,32 0,29 | hormigón de rampa: gris claro con árido oscuro, rombos antideslizantes a corros, junta de llaguero cada 3,7 m (024, 027, 035) |
| `alb_cemento` | 2,2 m | no | 0,28 0,28 0,26 | cemento fratasado: pasadas de llana, cuarteado fino |
| `alb_tierra` | 3,6 m | 12 mm | 0,18 0,14 0,10 | tierra parda con china, lajas sueltas y paja (010, 053, 061) |
| `alb_bancal` | 4,1 m | 24 mm | 0,15 0,14 0,11 | piedra seca: piedras rodadas de 10 a 40 cm sueltas unas sobre otras; por los huecos se ven las de atrás (016) |

A 2048 los dos adoquines y la losa; a 1536 los demás. Los ocho ocupan 19,4 MB.

**Medidas del adoquín.** Se sacaron comparando la trama con las tapas de registro, suponiendo un asiento de 600 mm: paso 225 mm, octógono 137,
cuadrado 88, ochava 35, bisel 6. Error probable del 5 %; se corrige con una regla sobre el terreno y la constante `PASO`.

**Cómo colocarlos**

- UV en metros, sin escalar. Tinte entre 0,9 y 1: el color ya es el de las fotos. No se recolorea un adoquín para sacar el otro.
- Adoquín: las filas corren a lo largo de U. El rojo y el gris tienen que compartir origen y giro de UV; así casan pieza con pieza. El corte entre los
  dos va paralelo a U, en V múltiplo de 0,1125 m, o siguiendo el contorno de las piezas.
- Hormigón: la junta sale a V = 1,85 + 3,7·k y tiene que cruzar la rampa, así que V va en el sentido de la marcha. Si el paño es más corto que eso, se
  desplaza V para que la junta caiga en un quiebro o fuera.
- Travertino: V cruza las hiladas. En los muretes de la plaza, UV girada 90° (piezas en pie de 30 cm de ancho) y tinte (1 0,74 0,50); la albardilla, sin tinte.
- El cemento es para escalones, umbrales y rampas de casa; el hormigón, para calzadas y rampas. Juntos se distinguen por la junta y los rombos.
- Bancal: es de muro, con las hiladas horizontales (V vertical). La coronación irregular y las piedras que asoman las pone la geometría.
- Canto y bancal no llevan `antitile`: el salto de zona partía las piedras. En paños de más de 12 m conviene cortar el bancal con una esquina, un pilar o
  vegetación.
- Los suelos no tienen canto propio: el bordillo, la huella y la tapa de registro son geometría.

## Rótulos y calcas

Programas: `tools/world/albanchez/texturas/rotulos.py` (rótulos y herramientas comunes) y `calcas.py`. Fichas: `tools/world/matlib_alb_rotulos.py`.
Reparto de los atlas, con las medidas reales de cada pieza: `tools/world/signs_albanchez.py` y `tools/world/decals_albanchez.py`.

**Fuentes y licencia.** Los dos atlas son obra propia, dibujados enteros por programa: ni descargas, ni activos de terceros, ni recortes de fotos. Las fotos
del pueblo solo se han mirado para la letra, los tonos, las medidas y el dibujo de las tapas. Tipografías del sistema, todas con licencia SIL OFL 1.1:
Noto Serif y Noto Serif Display, Liberation Sans y Liberation Serif, y Carlito. No hay escudos oficiales, emblemas de Correos, marcas de fundición,
negocios, personas ni teléfonos: el escudo del ayuntamiento es genérico (torre y ondas), y los carteles,
los avisos y el texto, el plano y el perfil del panel del sendero son inventados: no describen el recorrido real.

Rehacer y publicar (los dos juntos, un minuto):

```
OMP_NUM_THREADS=4 nice -n 10 python3 -P tools/world/albanchez/texturas/rotulos.py          # o solo: rotulos | calcas ; --ver carpeta: vista previa
python3 -P tools/world/process_textures.py --force --only alb_rotulos,alb_calcas
```

Cuidado con `--only`: procesa también los materiales de otras familias que todavía no estén en `materials.json`.

| id | qué lleva | tamaño |
|---|---|---|
| `alb_rotulos` | 24 placas de calle, números 1-60 en azulejo y en chapa azul, reloj, placas de la plaza, el ayuntamiento, la fuente, el lavadero y el consultorio, 8 señales, 4 buzones, panel, tótem y azulejo del sendero, tablón y 9 papeles | 2048, opaco, a dos caras, 1,9-2 mm por píxel en las placas |
| `alb_calcas` | tapas de registro, rejilla, sumidero, chorretones, humedades, desconchones, grietas, remiendos, óxido, verdín, cal, tierra, hojas, aceite, raya amarilla, grapas, cintas y números 1-60 a brocha | 2048 con transparencia, de 1,4 mm (tapas) a 5,5 mm (aleros) por píxel |

`rect_uv(nombre)` da `u0, v0, u1, v1` para Blender y `TAM[nombre]` el ancho y el alto en metros. `celda(tipo, texto)` busca por contenido:
`celda('numero', '12')`, `celda('calle', 'era')`, `celda('pintado', '12')`; devuelve `None` si no existe.
Los números que se ven no son los de las casas de verdad: `baraja()` en `rotulos.py` pinta en cada celda otro número de las mismas
cifras y la misma acera, así que quien coloca sigue pidiendo el del Catastro y el juego nunca lo enseña.

**Cómo colocar los rótulos**

- A su tamaño y sin tinte (1, 1, 1); para uno más viejo, tinte de 0,85 a 0,95. Siempre con canto de geometría de 1 a 2 cm: solo los papeles van pegados.
- Placa de calle: de 2,6 a 3,2 m, en la esquina. Los cuatro tornillos van en la textura: la geometría no pone ninguno. Número: de 1,9 a 2,3 m, junto a la puerta.
- Un estilo de número por casa: azulejo en unas siete de cada diez, chapa en dos y brocha en una.
- Señales y reloj: recortar la malla con `contorno(nombre)`. Lo que rodea a la señal en la celda es su mismo color, sin borde útil. Detrás, `dorso`; poste, `pletina`.
- El reloj marca las cinco y siete, la hora del sol del mapa. Va dentro de un aro negro de 1,2 m.
- Los papeles, dos o tres juntos y torcidos entre 1 y 4 grados, en el tablón, el lavadero o una puerta cerrada. No repetir el mismo a la vista.

**Cómo colocar las calcas**

- En un cuadro a 3-5 mm de la superficie. `COLOR_0.a` las desvanece y `COLOR_0.rgb` las oscurece: variar de 0,5 a 1 y de 0,8 a 1 para que no se repitan.
- Las de `PERIODICAS` se ponen seguidas, sin separación ni recorte. En el primer y el último tramo, `COLOR_0.a` baja a 0 en 30-50 cm: si no, el corte se ve.
- Aleros: el canto de arriba tocando la teja. Doce bocas en 2,82 m, la misma cuenta que las doce calles de `alb_teja`. Alternar `_a` y `_b`.
- Humedades: el canto de abajo en el suelo; una de cada dos o tres fachadas, y más en la umbría. El zócalo oscuro las tapa: van en pared de cal.
- `linea_pintura` es la pintura de la carretera: máscara blanca gastada, el color lo da `COLOR_0`. La pone `terreno_piezas.raya()`; la geometría con canto daba
  sombra y parecía cartulina.
- Grietas largas (gunita, ladera): `terreno_piezas.grieta()` pone `grieta_v` a trozos por una línea. No usar tiras de geometría: parecen cables.
- Remiendos: el canto se funde en unos 8 cm y no se ponen opacos (alfa de 0,6 a 0,85).
- `cal_borde`, `tierra_rincon` y `hojas_rincon`: el canto de arriba de la celda (v1) es la pared.
- Tapas: una cada 12-18 m por el eje de la calle, con el texto girado al azar y `aro_mortero` debajo. Las calcas no escriben profundidad: el aro se añade a la
  malla antes que la tapa, porque manda el orden y no la altura.
- `tapa_alumbrado` ya lleva su corona de mortero: en la celda de 0,62 m la tapa mide 0,42. Va sin `aro_mortero`, pegada a una pared o a un bordillo.
- Rejilla: tramos de 0,98 m seguidos, tres por paso, en los cambios de pendiente y atravesando la calle.
- Números a brocha, `flecha_pintada` y `mancha_goteo` son máscaras blancas: el color entero lo da `COLOR_0`; negro (0,05), almagra (0,35 0,08 0,05) o azul (0,05 0,10 0,30).
- El hierro de las tapas y de la rejilla lleva poco metal (0,10-0,20) a propósito: con más, refleja el cielo y sale azul marino.
- `alb_calcas` lleva grano fino de cerca (`detail`, 0,06 del atlas): se ve por debajo de 3 m y se apaga a 12.
- No poner más de tres clases de calca en una fachada, ni estirar una pieza más del 20 %, ni dos desconchones iguales a menos de 15 m sin girarlos o voltearlos.

## Sierra y laderas

Programas: `tools/world/albanchez/texturas/sierra.py` (imágenes), `scripts/malla_sierra.py` (relieve y malla) y `scripts/arbolado_lejano.py` (árboles).
Ficha: `tools/world/matlib_alb_sierra.py`. Sombreador: `src/world/farTerrain.js`. Banco: `?matlab=1&map=albanchez`, material `alb_sierra_cerca`.

**Fuentes y licencia**

- Color: ortofoto PNOA de máxima actualidad, vuelo de julio de 2022. **«Obra derivada de PNOA 2022 CC-BY 4.0 scne.es»: tiene que salir en los créditos.**
- Relieve: MDT05 (5 m) y MDT25 (25 m) del IGN, CC BY 4.0 scne.es; de cerca, LiDAR de 1 m de la Junta de Andalucía (REDIAM), CC BY 4.0.
- Huellas de casas (para borrarlas del suelo y no plantar encima): Catastro. Calles y caminos: © colaboradores de OpenStreetMap, ODbL.
- `alb_monte_suelo` y `alb_monte_mata` son obra propia: briznas, hojas y piedras en 3D dibujadas por programa. Las fotos del pueblo solo se han mirado.

Rehacer y publicar (unos 6 minutos):

```
OMP_NUM_THREADS=4 nice -n 10 python3 -I tools/world/albanchez/texturas/sierra.py            # o una lista: cerca lejos suelo mata
nice -n 10 python3 -P tools/world/process_textures.py --force --only alb_sierra,alb_monte
OMP_NUM_THREADS=4 nice -n 10 python3 -I tools/world/albanchez/scripts/arbolado_lejano.py    # derived/arbolado_lejano.json, dos minutos y medio
OMP_NUM_THREADS=4 nice -n 10 python3 -I tools/world/albanchez/scripts/malla_sierra.py --hueco -110 -140 110 140 --todo     # la malla del banco
```

| id | lado | color medio (lineal) | qué es |
|---|---|---|---|
| `alb_sierra_cerca` | 2400 m a 0,59 m por píxel | 0,177 0,131 0,076 | laderas, vega y rambla con el centro del mapa en medio; sin edificios, sin velo y con la luz del vuelo dividida |
| `alb_sierra_lejos` | 13600 m a 3,3 m por píxel | 0,171 0,123 0,072 | todo lo que se ve más allá |
| `alb_monte_suelo` | 11,3 m | 0,141 0,101 0,055 | pasto seco con china y lajas, visto desde arriba |
| `alb_monte_mata` | 17,9 m | 0,068 0,056 0,030 | matorral cerrado (lentisco, esparto, retama) con calvas |

Claridad de la ladera: 0,14, medida en las fotos 017 y 018 como la relación entre la ladera y las paredes encaladas al mismo sol, y la misma que `alb_tierra`, con
la que se junta. El monte y la vega llevan un tinte verde oliva (`VERDE`): el sol de la ortofoto los dora.

Las cuatro ocupan 13 MB. Lo que no se ve desde ningún punto del pueblo va emborronado a propósito; en vista aérea se notaría.

**Cómo colocarlos**

- Los dos ids son el mismo material: mira la posición en el mundo, mezcla las imágenes donde se juntan y no usa la UV0. Basta con que la malla esté en su sitio.
- Solo para horizonte (`nb`, con `backdrop`). La normal sale de la imagen, no de la malla: una malla que no siga el terreno enseña el relieve corrido.
- La malla buena es la de `malla_sierra()`: sigue las cumbres y no tiene grietas. `error=0.0009` da 109.000 triángulos; 0.0015, 69.000; 0.0025, 43.000; 0.004, 27.000.
- Tinte por vértice: multiplica. Blanco salvo en el cosido con el terreno del pueblo; nunca fuera de 0,7-1,3.
- `alb_monte_*` no son suelos para pisar: llevan el sol (245°, 40°) pintado, van siempre con el norte arriba y a menos de 10 m se ven los píxeles. Si cambia
  el sol del mapa hay que rehacer las cuatro.
- No poner bosque continuo: en estas laderas las matas van sueltas, y los árboles, en la vega, los bancales y los barrancos.

**Arbolado de alrededor** (`derived/arbolado_lejano.json`): 17.507 plantas fuera de la zona jugable y a la vista desde el pueblo, ordenadas de cerca a lejos.
Campos `x, y, z, alto, radio, especie, de_la_foto`; `props` da los modelos del kit y su altura. Escala = alto / altura del modelo; giro libre.
6.764 almendros, 2.572 olivos, 357 pinos y 7.814 matas grandes; 2.402 salen del LiDAR, con la altura medida, y el resto de la ortofoto, con la altura
estimada por el radio. La especie es una estimación por color, tamaño y alineación, sin comprobar en el campo. A partir de unos 300 m, tarjetas.
