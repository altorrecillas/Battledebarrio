# Battle de Barrio

Shooter en primera persona, rápido y moderno, con aspecto AAA. Se juega en el navegador y está hecho con **Three.js r188** (WebGPU, con fallback automático a WebGL2).
Todo es original: el barrio, las armas, los personajes, el sonido y la interfaz.

**Mapas:** «Albanchez», el principal: un pueblo real de Almería recreado a escala 1:1 a partir de datos públicos; «Plaza de Tarragona», el centro de Miami Platja (Tarragona) en plena noche de San Juan, «Les Cales», su costa, una cala entre acantilados con el agua en la que se puede entrar, y «Barri de Jaén», un barrio de casas bajas la mañana después de un temporal, también a partir de datos públicos y con comercios inventados; y «Calle del Sol», un barrio mediterráneo inventado.

**Jugar:** https://battledebarrio.torrecillas.cat/ (Chrome o Edge en un ordenador con tarjeta gráfica). El menú se abre sin cargar ningún mapa. La primera vez se bajan unos 70 MB que valen para todos (armas, soldados y sonidos) y solo el mapa que se elija, entre 90 y 170 MB; las siguientes sale todo del disco.
Cada subida a `main` compila y publica la web sola (`.github/workflows/web.yml`).

## Cómo jugar (desarrollo)
```bash
npm install --no-bin-links
npm run dev
```
Luego abre `http://127.0.0.1:5173/` en Chrome o Chromium. Para obtener WebGPU real en Linux puede hacer falta activar `chrome://flags/#enable-unsafe-webgpu` y Vulkan; si no, el juego usa WebGL2.

### Parámetros de URL útiles
| parámetro | efecto |
|---|---|
| `?dev=1` | salta el menú y entra directo en la partida |
| `&mode=tdm\|ffa\|practice` | modo de juego |
| `&map=calle_del_sol\|albanchez\|mp_plaza\|mp_calas\|mp_jaen` | carga ese mapa al abrir, antes del menú. Sin él, el menú sale sin mapa y se carga el que se elija; con `?dev=1`, Calle del Sol |
| `&quality=low\|medium\|high\|ultra` | preset gráfico (en Ultra, SSGI solo si el mapa no trae luz horneada; en Calle del Sol usa GTAO) |
| `&fx=-clave,+clave` | quita o añade efectos del preset, p. ej. `-lensDirt`, `-traa`, `+motionBlur` |
| `&webgl=1` | fuerza WebGL2 |
| `&nobots=1` | sin bots |
| `&fps=1` | contador de rendimiento |
| `&freecam=1` | cámara libre (WASD, Q/E, Shift) |
| `&cam=x,y,z,yaw,pitch` | cámara fija para capturas |
| `&tm=aces\|agx\|neutral` | operador de tone mapping |
| `&probe=0` | desactiva la sonda de luz ambiente (soldados y arma con la luz de la calle también en interiores) |
| `&grid=0` | quita la rejilla de luz de rebote (coches, plantas, soldados y arma vuelven a recibir solo el cielo) |
| `&dynres=0` | apaga las correcciones en marcha (resolución y carga del procesador); `&dynres=1` las enciende aunque la calidad venga en la dirección |
| `&auto=1` \| `&auto=0` | deja que el juego elija la calidad también con `dev=1`, o que no la elija nunca |
| `&carga=completa\|aliviada\|minima` | fija la carga del procesador |
| `&limite=auto\|0\|n` | límite de imágenes por segundo: automático (el de serie), sin límite o un número |
| `&prueba=1` | repite al cargar la prueba corta del equipo y deja el resultado en `window.__BDB_EQUIPO` (con `dev=1` mide y no cambia nada) |
| `&grafica=…` `&nucleos=N` | se hace pasar por otro equipo, para probar la elección: `&auto=1&grafica=Intel(R) Iris(R) Xe Graphics` |
| `&almacen=0` | no guarda los archivos en el equipo entre visitas (`1`: los guarda sin hilo aparte) |
| `&fx=-ssr` | quita los reflejos en pantalla (SSR: escaparates, ventanas, coches, charcos; en Alta a media resolución, en Ultra a resolución completa) |
| `&probes=0\|64\|128\|256` | sondas de reflexión locales: `0` las quita (solo se refleja el cielo) y el resto fija el tamaño del cubo de calle; en Alta y Ultra, 256 |
| `&probedebug=1` | dibuja una esfera espejo en cada sonda |
| `&fx=-contact` | quita las sombras de contacto y la microsombra del sol (Alta y Ultra) |
| `&ss=0` \| `&ss=2` | supermuestreo de Ultra: `0` lo quita y `2` lo fuerza a 2× y quita el tope de píxeles de la calidad (en 1080p Ultra renderiza a 1,5×, unos 2880×1620, y el navegador lo reduce al mostrar) |
| `&clouds=0` | cielo sin las nubes procedurales |

## Controles
- **Movimiento**: WASD para moverse, ratón para apuntar, Shift para esprintar, C para agacharse (o deslizarse si vas esprintando), Ctrl para agacharse mientras lo mantienes, Espacio para saltar (delante de un muro bajo, jardinera o coche, te encaramas a él).
- **Disparo y apuntado**: clic izquierdo dispara, clic derecho apunta y R recarga.
- **Armas y equipo**: 1 y 2 (o Q) cambian de arma, G lanza una granada, V acuchilla e I inspecciona el arma. F cambia la que llevas por un arma del suelo.
- **Rachas de bajas**: 4 o N usa la racha conseguida: CHIVATO (3 bajas, radar 30 s), MORTERO (5 bajas) o BOMBARDEO (7 bajas).
- **Interfaz**: Tab muestra el marcador y Esc pausa.
- **Mando**: se juega entero con mando (Xbox, PlayStation y compatibles), por cable o Bluetooth, menús incluidos. Cómo conectarlo y qué hacer si no lo detecta: [`docs/MANDO.md`](docs/MANDO.md).

## Estructura
- `docs/GAME_DESIGN.md`: diseño del juego (mapa, armas, modos, dirección de arte).
- `docs/ARCHITECTURE.md`: arquitectura y contratos entre módulos.
- `docs/CREDITS.md`: créditos y licencias (todo lo de terceros es CC0 o de licencia permisiva).
- `docs/assets/*.md`: el pipeline de cada área (armas, props, mapa, personajes, audio y jugabilidad) con sus créditos.
- `docs/research/`: la investigación sobre las técnicas usadas (X.com y técnica).
- `tools/`: scripts de Blender (armas, props, mapa), herramientas de audio y pruebas automáticas (`tools/test/shot.mjs`, `tools/test/movement.mjs`).

## Pruebas automáticas
Usan Chromium sin pantalla (`/usr/bin/chromium`, backend WebGL2 sobre la GPU) y desactivan la recarga en caliente
de Vite para que las capturas no se corten.

```bash
# Captura con estadísticas (--eval ejecuta JS en la página e imprime el resultado; --uncapped quita el vsync)
node tools/test/shot.mjs --url "http://127.0.0.1:5173/?dev=1&fps=1" --out docs/renders/prueba.jpg --ready --wait 6000
# Partida automática: el jugador navega con la navmesh, apunta y dispara; registra bajas, tirones y errores.
# Cada tirón (>45 ms) incluye el coste de CPU por sistema y del render, y las rachas de frames lentos se capturan
# automáticamente (hitch_NN.jpg)
node tools/test/playtest.mjs --secs 45 --shots 5 --out docs/renders/playtest
# Flujo de interfaz: menú → jugar → armamento → ajustes → partida → pausa → fin → menú
node tools/test/flow.mjs --base http://127.0.0.1:4173 --out docs/renders/flow
# Movimiento del jugador (andar, esprintar, deslizarse, agacharse)
node tools/test/movement.mjs
# Benchmark: ?bench=N recorre las cámaras del menú N segundos
node tools/test/shot.mjs --url "http://127.0.0.1:5173/?bench=20&quality=ultra" --out docs/renders/bench.jpg --ready --wait 22000 --uncapped
# Banco del motor: una carga de página y varias tareas (info, capturas, A/B de un efecto, ms de gráfica por pase, paseo)
node tools/test/engine.mjs --out /tmp/motor info shots ab:contactStrength pases walk
# Selector y cambio de mapa sin recargar (--alias prueba el cambio aunque el otro mapa no exista)
node tools/test/maps.mjs --alias --rounds 2
# Fugas de memoria de GPU: partidas seguidas o cambios de mapa; dice qué textura o geometría sobrevive y de quién es
node tools/test/leaks.mjs --que partidas --rounds 3
# Equilibrio entre bandos: partidas solo de bots, también con la lista invertida (orden) y los lados cambiados
node tools/test/balance.mjs --variantes base,orden,lados
# Física en cuesta, escaleras y bordillos (sin navegador, segundos)
node tools/test/slopes.mjs
# Calidad y memoria de la compresión de texturas al cargar (BC7/BC5): PSNR de cada tipo frente a la original
node tools/test/texcomp.mjs --out /tmp/bc
# Banco de materiales: cada superficie en muro, esquina y suelo, de cerca y a 15 m
node tools/test/matshots.mjs --mats alb_cal,alb_teja --out /tmp/materiales
# Calidad automática: elección, corrección en marcha y visitas, con equipos imitados (sin navegador)
node tools/test/calidad.mjs --detalle
# Ritmo automático de imágenes en pantallas de 60 a 240 Hz (sin navegador)
node tools/test/ritmo.mjs
# Dos pestañas a la vez: solo juega una (sin gráfica)
node tools/test/turno.mjs
# La lista de archivos del programa y los publicados son los mismos: conviene pasarla antes de subir
node tools/test/huellas.mjs dist
# Todas las salidas de los mapas caen en suelo al que se llega
node tools/test/salidas.mjs
# Montaje de capturas en cuadrícula
python3 tools/test/montage.py salida.jpg 2 a.jpg b.jpg c.jpg d.jpg
```

## Rendimiento medido
RTX 3060 Ti, Chromium sin pantalla con WebGL2 (ANGLE sobre OpenGL), 1920×1080, mapa Calle del Sol:

| Prueba | Resultado |
|---|---|
| Benchmark sin límite de fps (`?bench=20`), Media | 223 fps de media |
| Benchmark sin límite, Alta | 167–198 fps de media |
| Benchmark sin límite, Ultra | 173–190 fps de media |
| Alta a 60 Hz, 18 s de recorrido | 1080 de 1080 frames entre 16 y 25 ms |
| Partida con 11 bots, Alta, mapa final con los 41 props sólidos (4 partidas automáticas de 45–60 s) | 60 fps; 0–1 frames por encima de 33 ms por partida, el peor de 51 ms |
| Carga hasta la partida (`?dev=1`, Alta, sin caché de shaders) | ~12 s con WebGL2 (antes 19–23 s); 13,7 s con WebGPU (antes 16 s) |

Sin límite de fps, Chromium reparte mal los frames (el "1 % más lento" baja a ~20–28 fps aunque a 60 Hz no hay
tirones). Si Blender u otro programa usa la GPU a la vez (p. ej. horneando con Cycles), aparecen ráfagas de frames de
40–50 ms: no son del juego. Con WebGPU (navegador de escritorio, misma GPU) la partida arranca sin errores en
~12 s y la imagen coincide con la de WebGL2 (`docs/renders/core/webgpu_vs_webgl2.jpg`); ahí no se midieron fps porque
la ventana estaba tapada y el navegador no pintaba frames por su cuenta. Con una GPU más justa (prueba: 4K en Ultra)
la resolución dinámica baja la escala de render al 85 % y la partida se queda en 60 fps.
