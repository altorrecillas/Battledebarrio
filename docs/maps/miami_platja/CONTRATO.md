# Mapas de la costa: contrato entre módulos

Todo se genera en `tools/world/blender/lvl_costa/`. Un solo esqueleto sirve a varios mapas: lo que cambia de uno a otro es su
**ficha**, en `__init__.py` (`FICHAS`): región de datos, momento (`noche` | `dia`), caja y contorno jugables, minimapa y módulos.

| Mapa | Qué es |
|---|---|
| `mp_corte_noche`, `mp_corte_dia` | prueba de corte: 44 × 44 m de la plaza, misma geometría con dos luces |
| `mp_plaza` | la plaza entera, 200 × 300 m: los módulos del corte sin tocar y los `pz_*` de más abajo |
| `mp_calas` | Les Cales: la cala, el paseo del borde y el acantilado, de día. Trazado propio y módulos `cl_*`, más abajo |
| `mp_jaen` | entero: trazado propio en `ja_plano.py` y módulos `ja_*` (suelo, postes, plaza, edificios, interiores, tapias, objetos, fondo y juego) |

| Archivo | Qué es |
|---|---|
| `datos.py` | relieve, Catastro, trazado de calles y `altura(x, z)` |
| `base.py`, `poli.py` | piezas comunes: triangular, muros con huecos, suelos, muretes, barandillas |
| `level.py` | monta los módulos, adapta el horneado a la cuesta y expone lo que lee `build_map.py` |
| `terreno.py` | calzada, bordillos, aceras, paseo, tierra, marcas, tapas, sumideros |
| `entorno.py` | lo que rodea a la zona jugable: casas, tapias, árboles, farolas y suelo hasta 640 m |
| `juego.py` | objetos de la calle, mesas de la fiesta, salidas, coberturas, cámaras de menú, zonas de reflejos (`salas`) y minimapa |
| `edificio_oeste.py`, `bazar.py`, `carpinteria.py` | edificio comercial |
| `esfera.py` y `esfera_*.py` | la Esfera, su plataforma y la verbena |
| `suciedad.py` | siempre el último: calcas pegadas al suelo donde tocan (hojas y agujas bajo los árboles, grasa en los aparcamientos, papeles junto a las papeleras, confeti en la verbena). `pega()` adapta cualquier calca a la cota |

### Módulos de la plaza entera (`pz_*`)

Solo se cargan con `mp_plaza` (`_PLAZA`, en `__init__.py`). Lo que un archivo del corte necesite hacer distinto en la plaza depende de
`ficha().id == 'mp_plaza'`: los mapas de prueba tienen que seguir saliendo **idénticos byte a byte**.

| Archivo | Qué es | Lo que usan los demás |
|---|---|---|
| `pz_trazado.py` | calles, plaza, aceras, alcorques con su árbol y huellas de todo el recinto | `D.trazado()`, `D.eje(s, t)`: s a lo largo de la carretera vieja, t tierra adentro |
| `pz_barranco.py`, `pz_via.py` | cauce con pinos y bolos; vía desmontada, traviesas y paseo | – |
| `pz_edificios.py` | registro de los 34 edificios | `EDIFICIOS`, `RESERVA`, `ZONAS_SUELO`, `PASOS` |
| `pz_edif_comun.py` | el motor de edificios: `Obra.parte`, `Obra.cuerpo`, `Obra.luego`, escaleras, losas, tabiques, barandas, celosías | `viva(color)` da cuerpo a los colores pálidos de fachada; `baranda(tope=)` cierra por encima solo al jugador |
| `pz_edif_oeste`, `_hilera`, `_super`, `_este`, `_sur`, `_avenida` | un archivo por grupo de edificios | – |
| `pz_pasarela.py` | tablero, escaleras y rampas sobre la vía | `X0, X1, Z0, Z1, COTA` |
| `pz_tapias.py` | lindes del Catastro convertidas en tapias, con sus huecos | `PASOS` (x, z, ancho, para qué), `MUEVE`, `SUBE`. De 1,6 m para arriba llevan un cierre invisible de 1,9 m más: no se anda por encima |
| `pz_rasgos.py` | lo que hace reconocible el sitio: tendido, guirnaldas, semáforos, farolas de doble brazo, corazón de corten, pinos de la vía, luces del barranco, agua y torres del horizonte; y los topes y parches del suelo | `POSTES`, `MASTILES`, `SEMAFOROS`, `BRAZOS`, `CORAZON`, `TOPES`, `PARCHES`, `TORRES` |
| `pz_juego.py` | feria, camiones, vallas, coches, coberturas, salidas y salas. Se generó desde el taller, pero desde la 0.48 se corrige aquí a mano: volver a generarlo borraría los arreglos | `PIEZAS`, `COCHES`, `CIERRES`, `SALIDAS`, `REPARTO` (separación de las coberturas por zona), `BALANZA` (orientación: decide quién gana entre bots), `MEDIO` |
| `pz_patios.py` | rincones contra las tapias: barbacoa, tendedero, pila, leña, mesas, macetas y buganvillas; las señas de los patios donde uno se perdía | `SENAS` (qué, x, z, radio en el que busca sitio). Va antes de las salidas y comprueba que no estorba el paso |

Una pieza de `pz_juego` es `(clase, x, z, rumbo°[, largo[, estilo]])`; rumbo 0 mira al mar. `estilo` elige color y si el puesto está abierto
(k mod 7 el color, k mod 3 lo demás). Clase nueva: su medida en `CLASES` y su función en `HACE`. `REPARTO` son cajas
`(x0, z0, x1, z1, separación)`: cuánto se aclaran las coberturas en cada zona, que es lo que decide adónde van los bots.

El cielo de la plaza es suyo: `hace_cielo.py noche --mapa mp_plaza` toma el ojo de `OJOS` y el abanico de mar despejado de `CLAROS`.

El canal azul de `mp_plaza_wear.webp` dice cuánto se moja el suelo: 0 bajo techo y de 0,16 a 1 a cielo abierto (lo escribe `level.py`, `_desgaste`). Lo lee
`src/world/materials.js` cuando el mapa trae `look.mojado`. Si cambia uno, cambia el otro. Esa lectura (`azulCielo`) vale en todas las calidades, también en Media y Baja, que no llevan agua: sin ella el suelo sale a manchas.

### Módulos de las calas (`cl_*`)

Solo se cargan con `mp_calas` (`_CALAS`, en `__init__.py`). Aquí no manda el Catastro ni hay calles: manda un **trazado en rejilla** de medio
metro (470 × 780 casillas desde x −110, z −200), igualado en 450 partidas de bots. Dice, en cada casilla, a qué cota se pisa, hasta dónde llega lo
que tapa y por dónde no se anda. **No se retoca a mano**: mover un muro o una roca un metro cambia quién ve a quién.

El trazado se rehace en diez segundos, sin nada de fuera del repositorio:

```
python3 tools/world/miami_platja/calas/definitivo.py     # escribe tools/world/miami_platja/derived/mp_calas_trazado.{npz,json}
```

`base.py` lee el relieve y el Catastro de `derived/`, `trazo.py` son las herramientas (aplana, escalera, senda, muro, techo, interior) y
`definitivo.py` es el trazado, pieza a pieza. `coberturas.json` son las piezas sueltas, tal como quedaron después de igualar los bandos.

| Archivo | Qué es | Lo que usan los demás |
|---|---|---|
| `cl_plano.py` | lee el trazado; todos los demás preguntan aquí | `suelo(x, z)` exacto en escaleras, sendas y rellanos; `fondo(x, z)`, el lecho del mar; `orilla(z)`; `LIMITE` y sus dos tramos de playa, `MAR` (dentro del agua, hasta 0,9 m de hondo: lo marcan las boyas) y `ACOTADO` (sobre la arena: postes y cuerda); `PIEZAS` y `de_tipo(…)`; `EXACTAS` (rampas y llanos con su línea); `COBERTURAS`, `MEDIDAS`, `PUNTOS`, `SALIDAS`, `PINOS`; `rejilla('suelo' \| 'tapa' \| 'techo0' \| 'techo1' \| 'anda' \| 'unido' \| 'no' \| 'vel')` con `casilla(x, z)` |
| `cl_terreno.py`, `cl_roca.py` | arena, acantilado en capas, escaleras, sendas y trincheras | `BORDE`, el contorno exterior de su malla |
| `cl_edificios.py`, `cl_edif_*.py` | la torre en obras, el garaje y las urbanizaciones blancas | `RESERVA` |
| `cl_tapias.py` | tapias, muros, muretes, parterres, arcos, celosías y setos | – |
| `cl_paseo.py` | tarima, miradores, pérgola, farolas y vida de la playa | – |
| `cl_natura.py` | pinos, matorral, rocas sin juego y plantas de los parterres | – |
| `cl_fondo.py` | lo que se ve más allá: cabo, punta, urbanización y monte | – |
| `cl_mar.py` | el campo del agua que lee el juego (orilla, hondura) | – |
| `cl_juego.py` | piezas sueltas, coberturas, salidas, cierres invisibles, salas de reflejos, sondas, cámaras de menú y minimapa | `CLASES`: qué objetos del kit se alternan en cada clase y cómo apoyan. `TAPAS`: por encima de qué no se anda |
| `cl_minimapa.py` | el minimapa, con el Python del sistema: `python3 -P cl_minimapa.py salida.png [x0 z0 x1 z1]` | – |
| `cl_maqueta.py` | volúmenes lisos en lugar del módulo que falte; con todos hechos no dibuja nada | `COSTA_MAQUETA=1` con `--only cl_juego` da el trazado pelado entero, para separar un fallo suyo de uno de los módulos |

- **Quién hace cada pieza.** `PIEZAS` es la lista completa de lo que tapa. `cl_tapias`: tapia, muro (también de contención y de bancal), murete, parterre, celosía, seto y
  techo (los tres arcos). `cl_edificios`: edificio, interior y puerta. `cl_paseo`: panel y jardinera. `cl_terreno`: cresta de roca, escaleras, sendas, llanos y bancales. `cl_juego`:
  todo `COBERTURAS`. La medida es la del trazado (largo, ancho y alto sobre el suelo), porque corta líneas de tiro: una planta baja abierta donde el trazado es macizo es un fallo.
- **Altura.** En `mp_calas`, `ctx.suelo` y `datos.altura` devuelven `cl_plano.suelo` dentro de su ámbito y el relieve fuera; a la orilla de la región
  se funden sin escalón. `terreno.py` y `entorno.py` no se usan.
- **Piezas sueltas.** Cada una sale del kit con el rumbo del trazado (0 = el largo a lo largo de z; da igual si el objeto trae el largo en x o en z).
  Si el kit no la tiene, sale un volumen liso de la misma medida: nunca falta una cobertura. Clase nueva: su medida en `definitivo.py` y su línea en
  `CLASES`.
- **Coberturas de los bots.** Son las de `P.PUNTOS` y ninguna más: `cl_juego` sustituye las que haya declarado otro módulo.
- **Límite.** El polígono está en `definitivo.py` (`LIM`) y repetido en `__init__.py` (`_POLI_CALAS`): si cambia uno, cambia el otro. Salidas y coberturas se calculan con el de antes de
  abrir la playa al agua (`LIM0`), que es con el que se igualaron los bandos.
- **Salidas.** Son las del trazado; las pegadas al límite o a una roca se corren lo justo para que quepa una persona (20 a 90 cm) y al compilar se dice cuáles.
- **Cierres.** Alrededor del matorral y encima de muros, parterres, celosías, setos y arcos hay hilos verticales cada 40 cm, que solo paran a las personas: las
  balas pasan siempre y las granadas, casi (dan en un hilo 1 de cada 40). Son verticales a propósito: en una tira horizontal se apoya el pie y se trepa por ella. Un módulo que abra un paso nuevo tiene que
  pedir primero el cambio en el trazado.
- **Arcos.** Por debajo siguen la cuesta de la escalera (`techo0` cambia de una esquina a otra); con la cota del centro no se cabe arriba.
  Un muro que se meta debajo de un arco no lleva losa dentro (`BAJO_ARCO`, en `cl_tapias.py`): asoma unos centímetros, sin luz, como una tira negra.
- **Mismo plano.** Dos materiales en el mismo plano parpadean: 5 mm por fuera el que tenga que verse. Una cara grande que nazca dentro de un muro o de una planta, al mapa de
  luz (`lm`): por vértice, uno solo enterrado la oscurece o la tiñe entera.
- **Sombra del terreno al hornear.** El suelo que tapa la luz se baja a la cota más honda de cada metro (`_bajo_tierra`, en `level.py`); con la malla de 4 m cortaba las escaleras
  hundidas y salían negras.
- **Árboles del borde.** Un árbol de `arboles` a menos de 45 m de la caja del juego carga también su modelo entero: ahí van los pinos que el mapa ya baja (`pinar`, en `cl_fondo.py`).

## Compilar y ver

```
bash gpu.sh blender -t 3 -P tools/world/blender/build_map.py -- --map mp_corte_dia --level lvl_costa.level \
     --bake none [--only terreno,esfera] --out <carpeta>
BDB_MAPAS=<carpeta> BDB_BORRADOR=<borrador> bash gpu.sh light node tools/test/engine.mjs --clean \
     --extra "&map=mp_corte_dia" --views vistas.json --out <capturas> shots
```

Para publicar, siempre en este orden: compilar y hornear → `node tools/world/recodifica.mjs` → `BDB_BORRADOR=<borrador> node
tools/world/hornea_nav.mjs <mapa> --mapas <carpeta>` → `node tools/world/hornea_vistas.mjs <mapa> --mapas <carpeta>` (con los objetos ya publicados: no lee el
borrador) → copiar. Al redibujar un atlas (`mp_rotulos`, `mp_calcas`) cambian las celdas de sitio:
hay que recompilar los mapas que lo usan.

Con luz horneada: `bash gpu.sh blender -t 3 -P tools/world/miami_platja/cielos/hornea.py -- --map mp_corte_dia --bake fast|full --out <carpeta>`.
Lee a la vez lo publicado y el borrador; `build_map.py --bake` no sirve aquí, porque busca los cielos solo en `public/`.

Andar por todo con la física del jugador: `node tools/test/acepta_mapa.mjs mp_corte_dia --parte estatica --corte --solo 7,9 --calidad low`.
En un solo turno de 300 s no caben todas las pruebas: se piden por números.

`BDB_BORRADOR` es la carpeta con los manifiestos `props_manifest.mas.<equipo>.json` y `materials.mas.<equipo>.json`. Un módulo que no
existe se salta; el que falla avisa y se salta (`COSTA_ESTRICTO=1` para en el error).

## Ejes

`x = ΔE·sen β + ΔN·cos β`, `z = ΔE·cos β − ΔN·sen β`, con ΔE, ΔN desde el centro del mapa y β el giro de la región. En la plaza +z va
hacia el mar y −z tierra adentro. `y` es la cota sobre el mar. `datos.a_juego(E, N)` y `datos.a_utm(x, z)` convierten.

## Un módulo

```python
from . import base as b

RESERVA = {'…_part3'}                                  # partes del Catastro que dibuja: entorno.py se las salta
ZONAS_SUELO = [dict(id='podio', anillo=[(x, z), …])]   # suelo que pone él: terreno.py deja ahí el hueco exacto

def construir(B, ctx):
    …
```

- Planta: contornos con `b.area(anillo) > 0` (horario visto en el mapa); hacia fuera de la arista a→b es `(dz, −dx)`.
- El borde de una zona propia va a la cota `ctx.suelo(x, z)`, o el muro entra 35 cm en el suelo (`b.ENTERRADO`).
- Azar siempre con `b.azar('para qué', id, i)`: repetible. **Lo que solo ocurre de noche (qué se enciende, de qué color) sale de un azar
  aparte**: si no, los toldos y las persianas cambian entre las dos luces, y la geometría tiene que ser la misma.
- La suciedad del suelo se declara en `B.wear` antes de mirar `ctx.solo_desgaste`, para que `make_wear.py` también la vea.
- `B` es el `Builder` de `lvl/geo.py`: `lm` = con mapa de luz, `vc` = luz por vértice, `nb` = sin hornear. UV0 en metros.

| `ctx.` | |
|---|---|
| `suelo(x, z)` | cota del suelo terminado, por fórmula; escalares o arrays |
| `cota(x, z)` | cota de la malla ya triangulada (la pone `terreno`): para lo que se pega al suelo a milímetros |
| `noche`, `momento`, `ficha`, `datos` | luz del mapa, su ficha y el módulo de datos |
| `prop(id, x, z, yaw, y=None, dy=0, escala=1, apoyo=None)` | objeto del kit; yaw 0 = frente a +z; coches con `apoyo=(2.5, 1.45)`. Devuelve `False` si el kit aún no lo tiene. Lo demás pasa tal cual a la ficha: `color=(r, g, b)` lineal pinta los coches |
| `cobertura(x, z, nx, nz, alto)` | sitio donde cubrirse, con la normal hacia el jugador |
| `lights`, `markers` | luces y halos: se declaran con `fotometria.py`. Las de `horno=True` van horneadas y no salen al JSON |
| `luz(x, y, z, …, en_vivo=True)` | luz en tiempo real: hay 12 por mapa entre todos |
| `sonido(nombre, x, y, z, volumen, radio)` | emisor en bucle |
| `reservada(parte)`, `zonas_suelo`, `en_caja(x, z, margen)` | quién dibuja una parte; huecos del suelo; ¿está dentro? |
| `salidas`, `camaras_menu` | las pone `juego.py` |

## El trazado (`datos.trazado()`)

Las calles son **capas pintadas** en orden: en cada punto manda la última que lo contiene (`datos.capa_en(x, z)` da su índice). Cada capa
lleva `id`, `tipo` (qué fórmula de cota usa), `mat`, `anillo` y, si procede, `dentro` (solo pinta sobre esas capas), `rumbo` (eje U de la
textura) y `tinte`. Aparte van `bordillos`, `vados`, `alcorques`, `tapas`, `tapas_acera`, `sumideros`, `baches`, `zanjas`, `cebras`,
`rayas`, `flechas`, `triangulos` y `manchas`. **Para mover una acera o una raya se toca aquí; `terreno.py` solo lo convierte en malla.**
Un mapa nuevo necesita `_trazado_<region>()` y su `AMBITO`.

El suelo a más de 14 m de la caja lleva la luz por vértice (`terreno.FUERA_LM`): el mapa de luz es para lo que se pisa.

Medidas que casan con todo lo demás: bordillo de 13 cm (15,5 en la isla), 1,5 cm en los vados; rigola de 25 cm; bordillo de 15 cm de
ancho; alcorque con marco a ras. `altura()` sigue al LiDAR a ±5 cm en calzada, paseo y tierra (percentiles 5–95).

## Canales de color (COLOR_0)

| Material | rgb | a |
|---|---|---|
| suelos `mp_*` | tinte | 1 limpio; menos = arena, que llena primero juntas y huecos |
| `mp_bordillo` | tinte del hormigón | pintura amarilla que queda. V: 0 rigola, 0,15 arista, 0,32 trasera, más k/3 por pieza |
| `mp_pintura` | color de la marca | fracción que resiste (por debajo de 0,5 ya no se lee) |
| `mp_lona` | tinte | luz que le llega por detrás: 0 si no hay lámpara |
| `emit` | color | brillo / 40 |

## Datos

`python3 -I tools/world/blender/lvl_costa/datos.py genera [region…]` rehace `tools/world/miami_platja/derived/`: relieve de 50 cm (ICGC,
litoral 2025, con el territorial 2021 de relleno), edificios y parcelas (Catastro) con su altura medida en el LiDAR, y horizonte de
16 m por clases (IGN e ICGC). Sin números de portal ni direcciones. Los campos suavizados se guardan solos en
`~/.cache/battledebarrio/costa` y se rehacen al cambiar `datos.py` (medio minuto).

## Presupuesto

| | Corte | Mapa entero |
|---|---|---|
| suelo (`terreno`) | 53.000 triángulos | 70.000: solo la zona a menos de 9 m de la caja lleva todo el detalle |
| `entorno` | 95.000: las tiendas del otro lado de la calle, con interior; toldo entero a menos de 14 m y de franjas planas más allá | 60.000 (habrá que subirlo a 90.000 o abrir menos tiendas) |
| mallas, todo junto | 70 | 150 |
