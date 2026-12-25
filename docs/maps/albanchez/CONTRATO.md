# Albanchez: contrato entre módulos

El pueblo se genera en `tools/world/blender/lvl_albanchez/`. Cada equipo tiene su archivo y todos comparten el mismo
esqueleto, así que se puede trabajar a la vez y ver cada parte suelta o todas juntas.

| Archivo | Qué es |
|---|---|
| `datos.py` | Catastro, relieve y calles ya limpios, en coordenadas del juego. Solo datos |
| `base.py` | Piezas comunes: triangular, muros con huecos, zócalos, esquinas, suelos, muretes, barandillas, desgaste |
| `level.py` | Monta los módulos, adapta el horneado a la cuesta y expone lo que lee `build_map.py` |
| `terreno.py`, `juego.py` | Suelo de calles, patios y bancales; salidas, coberturas, sondas, cámaras, minimapa |
| `casas.py`, `entorno.py` | Casas del pueblo; lo que se ve y no se pisa, hasta la sierra |
| `iglesia.py`, `plaza.py`, `fuente.py` | Hitos |
| `suciedad.py` | Siempre el último: calcas de mugre, grietas y remiendos sobre lo ya dibujado |
| `costuras.py` | Cose los bordes de suelo que quedaron abiertos y entierra una lámina oscura bajo el pueblo |
| `oculto.py` | Poda final: quita lo que no se ve desde ningún sitio pisable (véase «Poda de lo que no se ve») |
| `prueba.py` | Banco de las piezas comunes sobre una cuesta real (`--only prueba`): el mejor ejemplo de uso |

## Un módulo

```python
from lvl import building as BLD
from . import base as b

RESERVA = {'2672501WG7227S_part1', …}        # partes del Catastro que dibuja este módulo: casas.py se las salta
ZONAS_SUELO = [dict(id='atrio', anillo=[(x, z), …])]   # suelo que pone este módulo: terreno.py deja ahí el hueco exacto

def construir(B, ctx):
    …
```

- `RESERVA` y `ZONAS_SUELO` se leen al importar el módulo, antes de dibujar nada, y valen aunque se compile con `--only`.
  Que se importe en menos de un segundo: cálculos pesados, dentro de `construir`.
- El borde de una zona de suelo propia tiene que quedar a la cota de `ctx.suelo(x, z)`: así casa con el terreno.
- Aleatoriedad siempre con `b.azar('para qué', id, i)`: repetible y sin que un cambio mueva todo lo demás.
- Un módulo que falla se salta con un aviso. Con `ALB_ESTRICTO=1` se para en el error.

`B` es el `Builder` de `lvl/geo.py` (modos `lm` = con lightmap, `vc` = luz por vértice para el detalle, `nb` = sin hornear;
UV0 en metros). `ctx` ofrece:

| | |
|---|---|
| `ctx.suelo(x, z)` | cota del suelo terminado; escalares o arrays |
| `ctx.datos` | el módulo `datos.py` (o `None`) |
| `ctx.reservada(parte)` | qué módulo dibuja esa parte, o `None` |
| `ctx.zonas_suelo` | huecos que el terreno debe respetar (de todos los módulos) |
| `ctx.prop(id, x, z, yaw, y=None, dy=0, escala=1, apoyo=None, suelo=None)` | objeto del kit apoyado en el suelo (yaw 0 = su frente mira al sur). `apoyo=(largo, ancho)` lo inclina con la cuesta: coches `(batalla, vía)`, contenedores, bancos sueltos; baja hasta 7 cm para que en suelo alabeado no quede ninguna rueda en el aire. Lo que se nivela en la realidad (farolas, macetas, árboles) va sin `apoyo`. `suelo=función(x, z)`: cota de los cuatro apoyos cuando el suelo dibujado no es el de `datos.py` (la glorieta y la carretera las dibuja `fuente.py`) |
| `ctx.solo_desgaste` | verdadero cuando `make_wear.py` monta el nivel sin Blender: no se importa `bpy` ni `mathutils`, y `juego.py` y las laderas de `entorno.py` se saltan |
| `ctx.fondo(B, V, T, mat, uvs=None, tinte=…)` | malla de horizonte: se ve, no colisiona, no proyecta sombra en el horneado |
| `ctx.cobertura(x, z, nx, nz, alto)` | punto para cubrirse, con la normal hacia el jugador |
| `ctx.sonido(nombre, x, y, z, volumen, radio)` | emisor en bucle |
| `ctx.lights`, `ctx.rooms`, `ctx.markers`, `B.probes`, `B.wear` | como en Calle del Sol (`docs/assets/WORLD.md` §3) |
| `ctx.salidas`, `ctx.camaras_menu` | los pone `juego.py` |

## Piezas de `base.py`

`marco(a, b, y)` da el sistema de ejes de un muro; `muro(...)` un paño con base y coronación en cuesta y huecos de cualquier
forma (`Op`, rectángulo, `arco(...)` o lista de puntos); `zocalo(...)`; `esquina(...)` con `recorte_esquina(...)` redondea los
cantos; `tapa(...)` hace suelos y techos con agujeros, siguiendo una función de altura; `cinta(...)` une dos polilíneas;
`murete(...)`, `baranda(...)`, `desgaste(...)`, `triangula(...)`, `malla(...)`, `col_tris(...)`, `hexa('#rrggbb', base)`.

De `lvl/building.py` sirven en cualquier ángulo: `reveal, sill, window_unit, railing, balcony, awning, door_unit, grille,
garage_unit, drainpipe, facade_cables, flower_pots`. Suponen el umbral en v = 0. `cornice`, `band` y `B.poly` necesitan
`frame` o la textura sale estirada. No sirven aquí: `Lot`, `build_lot`, `flat_roof`, `pitched_roof`, `lvl/structures.py`.

## Reglas de geometría

- Planta con `b.area(anillo) > 0`. Muros enterrados `b.ENTERRADO` (35 cm). Las medianeras se dibujan solo por encima del
  vecino. Volúmenes cerrados: la sombra la proyectan las caras de atrás.
- Los suelos (`b.SUELOS`) colisionan solos y van al navmesh. Lo demás solo para las balas; para que pare a un jugador hace
  falta colisión: la dan `muro`, `murete`, `baranda`, `tapa(colision=…)` o `b.col_tris`.
- **Escaleras:** el jugador sube y baja peldaños reales de hasta 42 cm sin perder velocidad (`src/physics/CollisionWorld.js`,
  probado a 30, 60 y 144 fps). Los tramos largos van mejor con una rampa lisa invisible por las aristas y los peldaños en un
  material que no sea de suelo: menos triángulos de colisión y mejor navmesh. Los peldaños sueltos, con colisión normal.
- Paso libre mínimo para que quepan los bots: 1,2 m en recto y 1,7 m en diagonal.
- Trozos de 48 m (`geo.CELL`), que al final `level.py` (`_agrupa`) une con el vecino más cercano del mismo material si no llegan a 2.500
  triángulos, sin pasar de 12.000. Manda la CPU: cada malla cuesta unos 15 µs por pase y hay cinco pases (cámara y cuatro capas de sombra).
  Un material nuevo que solo se usa en un sitio añade al menos una malla en todos los pases: mejor teñir uno que ya exista.
- Lo que vaya en `nb` con `alb_sierra_cerca` o `alb_sierra_lejos` es horizonte: solo se ve.

## Poda de lo que no se ve

Al acabar todos los módulos, `oculto.poda` lanza rayos entre lo que se pisa (más las cámaras del menú) y cada cara, a su centro y a sus
esquinas. En `vc` y `nb`, el grupo de caras (60 cm, misma orientación) al que no llega ninguno se borra. En `lm` no se borra nada: lo que no se
ve pasa a baja densidad de lightmap. Quita unos 88.000 triángulos y tarda cinco minutos.

- La colisión no se toca, ni los suelos `vc`, ni la sierra, ni las calcas. Las caras grandes de espaldas al sol se quedan: dan la sombra.
- Si aparece un agujero, se compila otra vez con `ALB_SIN_PODA=1`: si desaparece, la culpa es de la poda (muestreo corto) y no del módulo.
- `prueba.sh` se puede pasar también con `ALB_SIN_PODA=1`: ahorra esos cinco minutos y da los mismos colisores.

## Compilar y ver

```bash
O=/tmp/mi_modulo                                   # carpeta propia; public/ solo lo escribe quien publica
gpu.sh blender -P tools/world/blender/build_map.py -- --map albanchez --level lvl_albanchez.level --bake none --only iglesia --out $O
BDB_MAPAS=$O gpu.sh light node tools/test/engine.mjs shots --extra "&map=albanchez" --out $O/cap \
  --views '[{"n":"torre","ojo":[-14,14,92],"yaw":2.6,"pitch":0.2,"fov":60}]'
```

`--only a,b` dibuja solo esos módulos. `BDB_MAPAS` hace que el juego lea de esa carpeta los archivos del mapa. En las vistas,
`"ojo"` es una cámara libre (ángulos en radianes; yaw 0 = norte, +90° = oeste) y `"p"` son los pies del jugador, con física.
Varias vistas en una sola orden: casi todo el tiempo se va en cargar.

Comparar con las fotos (`derived/vistas.json`; las fotos son referencia, nunca textura):

```bash
BDB_MAPAS=$O gpu.sh light node tools/test/engine.mjs fotos --extra "&map=albanchez" --fotos tools/world/albanchez/derived/vistas.json --solo 047,049 --out $O/fotos
python3 -I tools/test/pares.py $O/fotos tools/world/albanchez/raw/photos/commons_1280px tools/world/albanchez/raw/photos/commons_1280px_lote2
```

### `derived/vistas.json`

`{"vistas": [{"foto": "047", "x":…, "y":…, "z":…, "yaw":…, "pitch":…, "roll": 0, "fov_v":…, "ancho_px": 1280, "alto_px": 960,
"confianza": "alta", "se_ve": "…"}]}`. Posición del ojo en metros; ángulos en **grados** (yaw 0 = norte, +90 = oeste; pitch + =
hacia arriba; roll + = la cámara gira en sentido antihorario). Las fotos del lote 2 llevan `L2-` delante del número.

## Fachadas reales

`tools/world/albanchez/derived/fachadas_reales.json`: lo medido en las fotos, casa por casa. `casas.py` lo aplica encima de sus reglas.

```json
{"fachadas": [{
  "parte": "2673510WG7227N_part1", "a": [x, z], "b": [x, z],
  "foto": "047", "confianza": "alta", "plantas": 2, "alero": 5.6,
  "muro": {"material": "alb_cal", "color": "#f1ede4", "estado": "limpio | manchado | desconchado"},
  "zocalo": {"material": "alb_zocalo", "color": "#8d8a84", "alto": 0.8, "a_nivel": false},
  "coronacion": "alero_teja | pretil | cornisa", 
  "huecos": [{"tipo": "puerta | ventana | balcon | garaje | escaparate | arco | ventanuco",
              "u": 1.2, "v": 0.0, "ancho": 0.95, "alto": 2.05,
              "material": "alb_madera | paint | …", "color": "#5a3a22", "hojas": 1, "reja": "recta | panza | ninguna",
              "persiana": 0.4, "color_persiana": "#d8d2c4", "recercado": null, "tejadillo": false, "macetas": 0}],
  "extras": [{"tipo": "farol | bajante | contador | cables | placa | toldo | maceta | antena | caja", "u": 3.1, "v": 2.6}]
}]}
```

`a` y `b` son los extremos de la arista fundida tal como la da `datos.aristas()`. `u` se mide desde el extremo **izquierdo visto
desde fuera** (que es `b`), `v` desde el suelo justo debajo. `persiana`: fracción echada (0 abierta, 1 cerrada).

## Quién dibuja cada junta

Los módulos comparten bordes, y ahí salían los huecos. Reparto que vale desde la unión:

| Junta | Quién la cierra |
|---|---|
| Escalón entre dos suelos de `terreno.py` | `Suelo.faldones` (entre asfalto y asfalto, la tabica también es asfalto) |
| Suelo de `fuente.py` contra suelo de `terreno.py` | `fuente.cierres` (tabica en cada rendija) y `fuente.orilla` (la tierra se come el borde del asfalto) |
| Terreno más alto que el tejado o la azotea de al lado | `casas._contencion`: muro visible y con colisión desde el tejado hasta el suelo. Lo busca solo |
| Arranque del gran muro contra la casa del bar | testa en `fuente.gran_muro` y suelo en `fuente.rincon_bar` |
| Pie de la escalinata contra la calle | tapa bajo el último peldaño en `terreno_piezas.escalinata` |
| Tejado contra pared del vecino | `casas._medianeras` |
| Muro de calle que muere contra una casa | `terreno_piezas._hasta_la_casa`: lo alarga hasta meterlo en la pared (si no, el canto redondeado deja una rendija) |
| Fachada con dos suelos delante, a distinta cota | `datos.Arista.suelo`: cada tramo baja hasta el suyo |
| Suelo del rebaje de garajes y puertas simples | solera en `casas._hueco` |
| Cualquier otro borde de suelo abierto | `costuras.cose`: cuelga una cara vertical donde alguien pueda verla |

`costuras.py` es la red de seguridad, no la solución: si una junta ancha sale mal, se arregla en el módulo que la dibuja. Bajo todo lo demás va una
lámina de tierra casi negra (`costuras.lamina`, casillas de 16 m), para que por una ranura fina se vea sombra y no cielo. Para buscar agujeros,
`bash tools/world/_gen/albanchez_relevo/unir/agujeros/busca.sh <mapa.glb> <carpeta>`: tira rayos desde todo lo que se pisa y lista los que no dan en nada.

Un suelo o una pared se ven y colisionan por una sola cara: si falta el paño de una junta, el jugador ve el vacío y se cae por él.
Tras tocar una junta hay que probarla con la física (véase «Comprobar el conjunto»).

## Datos que mandan sobre las reglas

- `terreno_piezas.MEDIDOS`: muros de calle con altura, material y remate sacados de las fotos (remate `malla` = valla metálica).
- `casas_tejados.corrige()`: sube o baja aleros según `derived/fachadas_reales.json`.
- `casas.patio_delantero`: patio de la casa n.º 1 (foto 026). `entorno.ADELFAS`: hileras de adelfa junto a la carretera.
- `datos.py`: `virgen_rampa` lleva adoquín rojo; `ladera_norte` no pisa la calle San Fernando; en la esquina de la plaza con el
  talud el relieve se limita a un plano (el dato de origen traía un pico de 6 m).
- `juego.TRASTOS`: cada objeto suelto pasa la prueba de `desnivel` (se descarta si el suelo se aparta más de 10 cm de un plano o la
  pendiente supera el 21 % en coches y el 30 % en el resto). `juego.camaras()` aparta sola las cámaras del menú que tocan pared.
- Pintura de `terreno_piezas`: nada cruza calzadas a distinta cota; las líneas de borde (`sola=True`) van además solo sobre asfalto y sin
  pisar otra línea.
- `casas_piezas.quads` admite color por esquina `(n, 4, 4)`; `hilera(hondo=…)` tapa por debajo las tejas de los aleros bajos.
- Quitamiedos: el extremo que se hunde en la tierra no lleva colisión por debajo de 22 cm o la lleva entera; a media altura atascaba.

## Comprobar el conjunto

`bash tools/world/_gen/albanchez_relevo/unir/prueba.sh <carpeta vacía>` monta el nivel y lo recorre con la física real del juego: busca
paredes que se atraviesan y celdas sin suelo, pasea por las 25 calles en los dos sentidos y por las tres rutas entre bases, y suelta gente
que corre y salta al azar durante horas de juego. Tiene que salir: 0 atascos, 0 caídas, nadie fuera de la zona, en el vacío ni dentro de una
casa. En la misma carpeta, `calles.json` son 308 vistas de calle a la altura de los ojos y `hojas.py` las junta de seis en seis. Las
últimas cifras, en `notas/unir.md`. Presupuesto: 900.000 triángulos en total y 16,6 ms por fotograma a 1080p en Alta (RTX 3060 Ti).

`mide.mjs <vistas.json> base,media,sombras,objetos,nada` (con `gpu.sh heavy`) dice si en una vista manda la CPU o la gráfica: si a mitad de
resolución tarda lo mismo, sobran mallas, no píxeles.

## Horneado

Se publica con `--bake full`: lightmap de 4096² (12,2 téxeles por metro de media en lo que se pisa), 160 muestras por vértice y rejilla de luz para
soldados y objetos. Tarda una hora larga con la gráfica compartida. `--bake fast` (2048²) sirve para mirar, no para publicar.

`level.py` cambia sobre la marcha lo que `bake.py`, `lmpack.py` y `wearmask.py` suponen en llano: densidad del lightmap según la
altura sobre el terreno, suelos en parches en planta, tapa de luz con la forma del terreno y altura real para la suciedad.

- El oclusor (la tapa de luz bajo el terreno) baja hasta el suelo más hondo de su entorno; si no, dejaba en sombra bancales y foso.
- La luz por vértice se hornea por tandas de objetos unidos (unas 400.000 esquinas cada una): medio minuto en vez de más de 12. Se toma
  un poco hacia dentro de cada cara, en una copia blanca que no da sombra; en la esquina justa, persianas y puertas metidas en su hueco salían negras.
- Las posiciones del GLB van con más precisión que en Calle del Sol, porque el mapa es más grande.
- Los rasgos de desgaste `splash`, `damp` y `foot` llevan `p0`, `U`, `W` y `len`; `drip`, `dspot` y `pipe`, `p`. Con las claves cambiadas el
  mapa de desgaste entero falla.
