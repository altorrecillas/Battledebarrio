# Battle de Barrio — Arquitectura y contratos entre módulos

> Documento vivo. Si cambias un contrato, actualízalo aquí y avisa al integrador (el agente principal).
> Three.js **0.188.0** con `WebGPURenderer` (`three/webgpu`) y post-procesado TSL (`three/tsl` + `three/addons/tsl/display/*`).
> El renderer cae automáticamente a WebGL2 si no hay WebGPU: todo debe funcionar en **ambos backends**.

## Entorno y herramientas
- El disco es **exFAT**: no hay symlinks. `npm install --no-bin-links` (ya configurado en `.npmrc`). Las herramientas se ejecutan con `node node_modules/<pkg>/bin/...`.
- Servidor de desarrollo: `npm run dev` (Vite, puerto 5173). Cada agente que necesite su propio servidor usa el puerto que se le asigne: `node node_modules/vite/bin/vite.js --host 127.0.0.1 --port <N> --strictPort --bypass-lock` (Vite 8 bloquea varios servidores por proyecto sin `--bypass-lock`; la caché de dependencias es distinta por puerto, ver vite.config.js).
- Capturas automáticas: `node tools/test/shot.mjs --url "http://127.0.0.1:5173/?<params>" --out docs/renders/<algo>.png [--wait 8000] [--w 1600 --h 900]`. Usa Chromium headless con la GPU NVIDIA a través de WebGL2 (ANGLE/GL). En headless no hay WebGPU de hardware: lo de WebGPU se prueba en un navegador real.
- Blender 5.3 sin interfaz: `blender -b --factory-startup -P script.py -- args`.
- Unidades en **metros**. **Y hacia arriba**. El jugador mira hacia −Z con yaw = 0. Origen del mundo en el centro del mapa, a nivel de calle (y = 0).

## Estructura de carpetas y propietarios
| Ruta | Propietario |
|---|---|
| `src/main.js`, `src/config.js`, `src/core/**`, `src/render/**`, `src/physics/**`, `src/combat/**`, `src/game/**`, `src/player/**` | integrador (agente principal) |
| `src/weapons/**`, `src/fx/**`, `src/ui/**` | agente de jugabilidad (armas, efectos, HUD, menús) |
| `src/world/**`, `public/assets/env/textures/**`, `public/assets/env/hdri/**`, `public/assets/env/maps/**`, `tools/world/**` | agente de nivel |
| `tools/blender/env/**`, `public/assets/env/props/**`, `docs/renders/env/**` | agente de kit de entorno (Blender) |
| `tools/blender/weapons/**`, `public/assets/weapons/**`, `docs/renders/weapons/**` | agente de armas (Blender) |
| `src/ai/**`, `public/assets/characters/**`, `tools/characters/**` | agente de personajes e IA |
| `src/audio/**`, `public/assets/audio/**`, `tools/audio/**` | agente de audio |

**Regla**: no edites archivos de otro propietario. Si necesitas un cambio en otro módulo, déjalo anotado en `docs/requests/<tu-area>.md` y avísalo en tu informe final.

## Flujo de arranque
`index.html` → `src/main.js`:
1. `Engine.init()`: crea el renderer (WebGPU o WebGL2), las escenas, las cámaras y el pipeline.
2. Menú principal (`src/ui`).
3. Al empezar la partida: `createWorld(engine)` → `CollisionWorld.finalize()` → `Player` → `WeaponSystem` → `BotManager` → `AudioSystem` → `Match.start()`.

Parámetros de URL para desarrollo:
- `?dev=1`: salta el menú y entra directamente en la partida.
- `?nobots=1`: sin bots.
- `?cam=x,y,z,yaw,pitch`: cámara fija, útil para las capturas.
- `?quality=low|medium|high|ultra`: preset de calidad.
- `?webgl=1`: fuerza WebGL2.
- `?weapon=<id>`: arma inicial.
- `?freecam=1`: cámara libre sin colisiones.
- `?map=<id>`: mapa a cargar.
- `?time=<0..1>`: momento del día, si el mundo lo soporta.
- `?mode=tdm|ffa|practice`: modo de juego con `?dev=1`.
- `?fps=1`: contador de rendimiento (backend, fps, draw calls, triángulos).
- `?tm=aces|agx|neutral`: fuerza el tone mapping.
- `?cola=N`: cuántos sombreadores de WebGPU se crean a la vez (1 por omisión; 0, todos a la vez, como los pide three).
  Ver `src/core/colaPipelines.js`: pedirlos todos de golpe llega a tirar el proceso de la gráfica al cargar.
- `?fx=-ssgi,-godrays,+motionBlur`: activa o desactiva efectos concretos sobre el preset (depuración).
- `?bench=20`: recorre las cámaras del menú durante N segundos y deja el resultado en `window.__BDB_BENCH`
  (fps medios, 1 % bajo, draw calls, triángulos).

Ganchos de depuración en `window`: `__BDB` (juego: `session`, `world`, `pause()`, `applySettings()`…),
`__BDB_ENGINE`, `__BDB_STATS()`, `__BDB_READY` y `__BDB_BOOT` (tiempos de cada fase del arranque).

## Núcleo (`src/core`)
```js
import { Engine } from './core/Engine.js';
engine.renderer        // THREE.WebGPURenderer, con renderer.lighting = DynamicLighting (hasta 32 luces puntuales y 8 focos
                       // en arrays de uniformes: encender o apagar luces no recompila materiales). Presupuesto: mapa ≤ 16, efectos ≤ 12.
engine.isWebGPU        // boolean (backend real)
engine.scene           // THREE.Scene del mundo
engine.camera          // THREE.PerspectiveCamera del mundo (FOV de ajustes)
engine.vmScene         // THREE.Scene del viewmodel (arma + brazos en 1ª persona)
engine.vmCamera        // THREE.PerspectiveCamera del viewmodel (FOV ~56, near 0.01). IMPORTANTE: cada frame COPIA la posición/rotación de engine.camera
                       // (así el sol y el entorno del arma están en coordenadas de mundo). El arma y los brazos se cuelgan como HIJOS de engine.vmCamera
                       // (vmCamera ya está dentro de vmScene); su espacio local es: −Z adelante, +Y arriba, +X derecha.
engine.vmSun           // DirectionalLight del vmScene (copia dirección y color del sol; su intensidad se escala con engine.sunVisibility 0..1)
engine.setViewmodelFov(deg)
engine.sunVisibility   // 0..1, ¿le da el sol al ojo del jugador? (lo calcula Player)
engine.dynScale        // 1, 0.85 o 0.7: multiplica preset.renderScale. Solo la mueve el gobernador (src/core/Gobernador.js), y solo si
                       // frena la gráfica. `?dynres=0` lo apaga; stats().dynScale
engine.gobernador      // mide cada vuelta del bucle (procesador y gráfica) y corrige: resolución o carga del procesador. También pone el
                       // límite de imágenes y la pausa a 30. .ahora = { fps, frena }; .partida = medidas de la última partida
engine.equipo          // src/core/Equipo.js: qué equipo es, calidad de partida, prueba corta y recuerdo ('bdb.equipo.v1')
engine.vmFill          // HemisphereLight del viewmodel: vmFillK (6) × luz ambiente × (1 − 0,6·sol); evita guantes negros. En un
                       // mapa con rejilla de luz baja al 12 % y a color neutro: el rebote del sitio ya lo da la rejilla
engine.vmSun           // sol del viewmodel; da la sombra propia del arma y los brazos (mapa de 1024² en una caja de 1,2 m
                       // delante de la cámara, 1 mm por texel; lo transparente ni la da ni la recibe). El pase entero del
                       // arma cuesta 0,28 ms en Alta. No en Baja; `?vmshadow=0` la quita
engine.superSample     // 1..1,5 (preset.superSample, Ultra): en pantallas de hasta ~1080p-1200p renderiza por encima de la
                       // resolución nativa (≈4,7 Mpx internos) y el navegador lo reduce; `?ss=0` lo quita, `?ss=2` lo fuerza.
                       // Multiplica al preset y a dynScale (Engine._superSampleFactor, stats().superSample)
pipeline.nodes.contact // ContactShadowNode (preset.contact = escala del trazado, Alta/Ultra; src/render/ContactShadows.js):
                       // rayo de 16 pasos hacia el sol, de 24 cm junto a la cámara a 1,1 m en el límite (60 m), sobre la
                       // profundidad del frame anterior. Llega a los materiales opacos como sombra SOLO del sol
                       // (builtinShadowContext), junto con la microsombra (cierra al sol rasante las cavidades del mapa
                       // de oclusión). pipeline.u.contactStrength y u.microShadow (0..1). El grafo se rehace en
                       // pipeline.setWorld() porque apunta a la luz de cada mapa. ?fx=-contact la quita
world.sky.csm          // SunShadows (src/render/SunShadows.js), sombras del sol en capas. Cada capa se redibuja a su ritmo (las
                       // cercanas en cada fotograma, las lejanas cada 2-4) y la última cubre todo el mapa y queda fija
                       // (setCasters(Box3)). Penumbra real cerca: ancho según la distancia a lo que tapa (`softness`). El sol
                       // atraviesa las hojas de la propia copa (`leaf`). Las mallas estáticas grandes van troceadas
                       // (src/world/cells.js) y los props repetidos, ordenados de cerca a lejos (props.js, nearShadows): cada capa
                       // dibuja solo lo que le cae dentro
world.lightGrid        // LightGrid (src/render/LightGrid.js), si el mapa trae bake.grid: luz indirecta horneada en una rejilla para lo
                       // que no lleva lightmap (coches, plantas, soldados, arma). Se lee en el sombreador de vértices a través del
                       // nodo de entorno (ProbeEnvNode, petición de irradiancia), en todas las calidades. Los materiales horneados
                       // la ignoran (userData.baked). `?grid=0` la quita. Se hornea con tools/world/blender/lightgrid.py
engine.probes          // ReflectionProbes (preset.probes, Alta/Ultra): un cubemap PMREM por zona de world.rooms, con
                       // corrección de caja; 4 ranuras activas (2 interiores, 2 exteriores) elegidas por distancia y
                       // visibilidad. captureProbes() las rellena tras prewarm(). ?probes=0|64|128|256, ?probedebug=1
pipeline.nodes.ssr     // SSRNode (preset.ssr, Alta/Ultra): se traza ANTES del pase del mundo con el color, profundidad,
                       // normales (16 bits) y rugosidad ('metalrough' del MRT) del frame anterior; los materiales PBR opacos
                       // lo leen como especular indirecta (builtinIndirectSpecularContext) reproyectado con su velocidad.
                       // Rugosidad ≥ 0,62 no traza. pipeline.u.ssrStrength (0..1). Coste: +0,3 ms en Alta (1080p)
                       // a contraluz y en interiores. El IBL del arma usa min(sombra del sol, sonda), sin multiplicarlas
engine.ambientLevel    // 0.3..1, luz ambiente en el ojo del jugador (sonda del lightmap, la calcula Player; 1 = calle abierta)
                       // IBL del viewmodel = scene.environmentIntensity × (0.55 + 0.45·sunVisibility) × ambientLevel
world.ambientProbe     // src/world/AmbientProbe.js: BVH de los suelos horneados (uv1) + copia 1024² del lightmap en CPU.
                       // factor(p) → 0.3..1 (raíz del cociente frente a la mediana de calle abierta, 5 rayos hacia el
                       // suelo). Soldados: materiales propios con envMap = scene.environment y envMapIntensity × factor
                       // (src/ai/character/ambient.js; BotManager muestrea ~3 veces/s por bot). `?probe=0` la desactiva.
engine.preset          // preset de calidad activo (config.js: shadowMapSize, cascades, maxPixels, texMax, ssgi, decals, particles...)
engine.world           // el World cargado (sun, environment, spawnPoints...)
engine.pipeline.u      // uniformes de post: exposure, contrast, saturation, vignette, grain, damage, lowHealth, flash, aoStrength...
engine.pipeline.setBloom({ strength, radius, threshold })
pipeline.u.localHi / localLo // exposición local (?fx=-localExposure la quita; en Baja no está): pasos de luz que se quitan por cada
                       // paso que una zona grande se pasa de clara (0,45) o se dan a la oscura (0,18). Mide en 120×68 y se acota a
                       // ±1,2 pasos del píxel para no dejar halos. postFX.localHi / postFX.localLo la ajustan por mapa
engine.pipeline.setAutoExposure({ enabled, refLum, strength, min, max, speedUp, speedDown })
                       // Adaptación del ojo: cada 5 frames se mide la luminancia media (log, ponderada al centro) del
                       // pase del mundo en una textura de 48×27 con lectura asíncrona; u.autoExposure tiende a
                       // clamp((refLum / media)^strength, min, max). Por defecto refLum 0.22, strength 0.35, 0.7–1.45.
                       // El mundo puede ajustarla con postFX.autoExposure; ?fx=-autoExposure la desactiva.
pipeline.u.lensDirt.value = 4.5  // suciedad de lente procedural que multiplica el bloom (preset.lensDirt: Alta y Ultra; ?fx=-lensDirt)
engine.applyPostFX({ ..., bakedGI: true })
                       // Mundo con luz indirecta horneada (lightmaps): el preset Ultra cambia SSGI por GTAO a resolución
                       // completa (el SSGI sumaba el rebote otra vez y lavaba la imagen). pipeline.useSSGI dice cuál se usa.
engine.prewarm(frames, { forceVisible }) // compila materiales/pipelines antes de jugar: fuerza visibles los objetos
                       // ocultos y las InstancedMesh vacías (reservas de efectos, armas no equipadas, LODs), congela
                       // los sistemas y renderiza `frames` frames con el pipeline real. Hay que llamarlo con una pantalla
                       // de carga delante. Los objetos con `userData.noPrewarm = true` se respetan.
                       // compileAsync se llama con el render target y el MRT de cada pase (pipeline.scenePass,
                       // pipeline.vmPass): sin ellos compilaría variantes que el pase no usa y el primer frame lo
                       // recompilaría todo de forma síncrona. El registro da ms y programas por fase.
                       // Recomendación a los módulos: crea las reservas (pools) de efectos en init(), no en el primer uso.
engine.bus             // EventBus
engine.input           // Input
engine.assets          // Assets (loader con caché)
engine.collision       // CollisionWorld
engine.settings        // ajustes actuales (config.js)
engine.time            // { dt, elapsed, frame }
engine.addSystem(sys)  // sys.update(dt) se llama cada frame en orden de prioridad (sys.priority, menor primero)
engine.removeSystem(sys)
engine.setWorldFov(deg) / engine.baseFov
engine.pipeline        // Pipeline (render/Pipeline.js)
```

### Calidad automática
El juego elige la calidad según el equipo, la corrige en marcha según quién frene y el jugador lo ve y lo cambia en Ajustes › Gráficos. Son dos
mandos: la **calidad** alivia a la gráfica y necesita pantalla de carga; la **carga** alivia al procesador y se mueve en plena partida.

1. Al arrancar (`Equipo.antesDeCargar`) se empieza por el nombre de la gráfica (`graficas.js`) o por lo que se recuerda de este equipo.
2. La primera vez (`Equipo.antesDeJugar`), con la pantalla de carga delante, una prueba corta mide procesador y gráfica en dos vistas del
   menú y decide. Con la pestaña oculta no se mide: se hace al mirarla. Se repite si cambia la gráfica, el motor (WebGPU o WebGL2) o `REVISION`.
3. Jugando, `Gobernador.js` mira ventanas de 120 fotogramas y su percentil 90. Dos ventanas malas seguidas y, como mucho, un cambio cada 20 s: si
   frena la gráfica baja la escala; si frena el procesador, la carga. Lo que no gana un 5 % se deshace. La calidad nunca cambia en plena partida: se
   propone al salir.
4. `Cadencia.js` pone el límite de imágenes automático: la velocidad más alta que el equipo aguanta de las que reparten bien la pantalla (en 144 Hz,
   144, 72, 48, 36 o 29). El refresco se mide en cada arranque y no se guarda.

- `settings.quality` es siempre la calidad que se usa; `settings.autoQuality` dice si la elige el juego. La elegida a mano no se mueve nunca.
- `bdb.equipo.v1` (localStorage) guarda el modelo de la gráfica, el motor, lo decidido y lo medido. No sale del navegador: «Copiar informe» lo deja en el
  portapapeles y es el jugador quien lo pega donde quiera.
- `src/core/Carga.js` es el mando del procesador: `import { CARGA }` y leer el número en cada fotograma, sin guardarlo. Solo números que ya se
  lean en marcha: nada que cree sombreadores o búferes.
- Si un cambio de dibujo altera mucho lo que cuesta un fotograma, subir `REVISION` en Equipo.js: cada equipo se vuelve a medir una vez.
- Con `?quality=`, `?dev=1`, `?bench`, `?cam`, `?freecam` y `?matlab` no se elige ni se corrige nada.
- `src/core/Turno.js`: con el juego abierto en dos pestañas solo juega una.

### Descargas
- Todo archivo de `public/assets` se pide con `descarga()` (`src/core/descarga.js`) o con `engine.assets`, no con `fetch` ni con un cargador de three a
  pelo: lo que no pase por ahí no se guarda en el equipo, no se reintenta y no se nota si es de otra versión.
- `vite.config.js` mete en el programa la lista de archivos con su huella. Se calcula al compilar: hay que compilar **después** de tocar `public/assets`.
- Un mapa nuevo lleva su ficha en `src/world/maps.js` (con `pueblo`), sus archivos en `assets/env/maps/`, la foto de la tarjeta
  (`assets/ui/maps/<id>.jpg`, 1680 × 720) y la de fondo del menú y de la pantalla de carga (`<id>_fondo.webp`, 2560 × 1440, que hace
  `tools/test/fondos.mjs`), y cuántos archivos carga y cuánto tarda en `ARCHIVOS` y `DE_MAPA` de `src/main.js`, que son para la barra.

### Visibilidad horneada
- `<mapa>_vistas.bin` dice, por celdas de suelo, qué piezas del mapa se pueden ver (`src/world/Descarte.js`). Va siempre a juego con el `.glb`, el `.json` y el
  `_nav.bin` del mismo mapa: si cambia uno, se rehacen los demás con `tools/world/recodifica.mjs`, `hornea_nav.mjs` y `hornea_vistas.mjs`.

### EventBus
`bus.on(type, fn) → off()`, `bus.once(type, fn)`, `bus.emit(type, payload)`.

Eventos estándar (el payload va entre llaves):
| evento | payload | lo emite |
|---|---|---|
| `weapon:fire` | `{ shooter, weaponId, origin: Vector3, dir: Vector3, isPlayer }` | armas, bots |
| `weapon:reload` | `{ shooter, weaponId, stage: 'start' \| 'magOut' \| 'magIn' \| 'bolt' \| 'end', isPlayer }` | armas, bots |
| `weapon:switch` | `{ shooter, weaponId }` | armas |
| `weapon:dryfire` | `{ shooter, weaponId }` | armas |
| `impact` | `{ point, normal, surface, weaponId, shooter }` (impacto contra el mundo) | Combat |
| `hit` | `{ attacker, target, damage, zone, headshot, point, dir, weaponId, killed }` | Combat |
| `kill` | `{ killer, victim, weaponId, headshot, zone }` | Combat |
| `player:damaged` | `{ amount, fromPosition, attacker }` | Player |
| `player:spawn` / `player:death` | `{ player }` | Player / Match |
| `footstep` | `{ entity, position, surface, speed, isPlayer }` | Player, bots |
| `player:mantle` | `{ player, height, position }` (salta un obstáculo de 0,45–1,65 m; dura 0,3–0,5 s, `player.state === 'mantle'` y `player.mantling` no nulo mientras tanto) | Player |
| `land` | `{ entity, position, impactSpeed, isPlayer }` | Player, bots |
| `explosion` | `{ position, radius, attacker }` | Combat |
| `grenade:throw` / `grenade:bounce` | `{ position, ... }` | armas |
| `match:start` / `match:end` / `match:score` / `match:tick` | `{ ... }` | Match |
| `killstreak:progress` | `{ entity, streak, next, isPlayer }` | Killstreaks |
| `killstreak:earned` | `{ entity, kind: 'radar'\|'mortar'\|'barrage', def: {name, kills, desc}, isPlayer }` (el jugador la activa con 4/N) | Killstreaks |
| `killstreak:activated` | `{ entity, kind, def, team, isPlayer }` | Killstreaks |
| `killstreak:incoming` | `{ position, kind, eta, team, owner }` (silbido de mortero ~1,3 s antes del impacto) | Killstreaks |
| `killstreak:end` | `{ kind, team, entity }` | Killstreaks |
| `ui:*` | eventos de la interfaz | UI |

### Input
`input.isDown(code)` (por ejemplo `'KeyW'`, `'ShiftLeft'`), `input.pressed(code)` (flanco de bajada en este frame), `input.released(code)`.
Ratón: `input.mouse.left/right` (estado), `input.mousePressed(button)`, `input.consumeMouseDelta() → {x, y}` (píxeles), `input.wheel` (acumulado del frame).
Pointer lock: `input.requestLock()`, `input.locked`.
Mapeo de acciones (`input.action('fire'|'ads'|'reload'|'sprint'|'crouch'|'jump'|'primary'|'secondary'|'grenade'|'melee'|'scoreboard'|'pause')`) definido en `config.js`.

### Assets
- `await assets.gltf(url) → gltf`: con caché. Admite meshopt, KTX2 y Draco.
- `assets.cloneGltf(gltf)`: clona respetando el skinning (SkeletonUtils).
- WebGPU admite 16 texturas por sombreador, contando sombras, entorno y sondas. `src/render/materialPatches.js` hace que oclusión,
  rugosidad y metal ocupen un solo hueco cuando vienen en la misma imagen (lo normal en glTF). `engine.mjs info` da error si algún
  material se pasa: en WebGL2 se ve bien y en WebGPU no se dibuja.
- Las máscaras con ruido (oclusión ambiental, sombras de contacto) se limpian con `edgeBlur` (`src/render/edgeBlur.js`): promedia solo
  muestras del mismo plano, para que las hojas y los barrotes no se mezclen con lo que tienen detrás.
- Las texturas de `assets.gltf` y `assets.texture` se recodifican en la gráfica a BC7 (color, ORM) y BC5 (normales) al
  cargarlas (`src/core/TextureCompressor.js`): ocupan la cuarta parte. Quien lea a mano un mapa de normales en TSL debe pasar la
  lectura por `normalTexel(lectura, textura)`, porque BC5 solo guarda X e Y. `normal: true` pide BC5; `raw: true` la deja sin
  comprimir (lightmaps, máscaras, altura del relieve o datos que se lean en CPU). `?bc=0` lo apaga para comparar, y
  `texMax` en el preset limita el lado de las texturas
- `await assets.texture(url, { srgb, repeat, anisotropy, normal, raw })`
- `await assets.hdr(url) → Texture` (equirectangular)
- `await assets.json(url)`
- `assets.onProgress(fn)`

## Física y colisiones (`src/physics/CollisionWorld.js`)
Colisión estática con BVH de `three-mesh-bvh`. El mundo registra su geometría y después se llama a `finalize()`.
```js
collision.addMesh(mesh, { surface: 'concrete'|'brick'|'metal'|'wood'|'glass'|'dirt'|'grass'|'water'|'fabric'|'plaster'|'tile'|'asphalt'|'cobble'|'gravel', solid = true, shootable = true })
collision.addGeometry(geometry /*en coords de mundo*/, opts)
collision.finalize()
collision.raycast(origin, dir, maxDist) → { point, normal, distance, surface, object } | null   // contra el mundo estático (opción shootable)
collision.lineOfSight(a, b) → boolean
collision.capsuleMove(capsule /*{start, end, radius} en mundo*/, delta /*Vector3*/) → { delta: Vector3 corregido, onGround: bool, groundNormal }
collision.moveCharacter(position /*pies, se modifica*/, velocity /*se modifica*/, dt, { radius, height, substeps, wasOnGround }) → { onGround, groundNormal, hitCeiling, hitWall, step }   // RECOMENDADO para jugador y bots
                       // sube escalones de hasta 42 cm (step = lo que ha subido, para suavizar la cámara), no resbala
                       // parado en cuestas y se queda clavado al suelo al bajarlas. Transitable: normal.y ≥ 0,72 (44°)
slopeFactor(normal, dx, dz) → 0.x..1 // export suelto: cuánto frena o ayuda la cuesta en esa dirección
collision.capsuleFits(position, radius, height) → boolean
collision.surfaceBelow(position) → string | null
collision.groundHeight(x, z, fromY) → y | null
```
- **Solo bloquean balas**: mallas con `shootable: true`. **Solo bloquean el movimiento**: las que tienen `solid: true`.
- Las paredes invisibles de límite de mapa se añaden con `{ shootable: false }`.

## Combate (`src/combat/Combat.js`)
Entidad dañable (jugador y bots):
```js
{
  id, team /*'A'|'B'|null (FFA)*/, alive, isPlayer, name,
  position /*Vector3, pies*/, eyePosition /*Vector3*/,
  getHitboxes() → [{ zone:'head'|'torso'|'arm'|'leg', type:'sphere', center:Vector3, radius }
                 | { zone, type:'capsule', a:Vector3, b:Vector3, radius }]   // en mundo, actualizado por el dueño
  takeDamage(amount, info /*{attacker, weaponId, zone, point, dir, headshot}*/) → { killed: boolean }
}
```
```js
combat.register(entity) / combat.unregister(entity)
combat.hitscan(origin, dir, range, { ignore /*entity*/ }) → { kind:'world'|'entity', point, normal, distance, surface, entity, zone } | null
combat.fire(shooter, weaponDef, origin, dir)      // resuelve un disparo (o perdigones) con caída por distancia y multiplicadores, y emite impact/hit/kill
combat.explode(position, { radius, maxDamage, minDamage, innerRadius, attacker, weaponId, selfDamage = true })
                                                  // con oclusión por línea de visión; sin fuego amigo; selfDamage: false
                                                  // evita que el lanzador se dañe (lo usan las rachas)
combat.entities                                   // lista de entidades registradas
combat.enemiesOf(entity)
```
`weaponDef` es la definición de `src/weapons/WeaponDefs.js` (`damage`, `pellets`, `range`, `falloffStart`, `falloffEnd`, `minDamage`, `headMultiplier`, `limbMultiplier`, `penetration`).

## Mundo (`src/world/World.js`): lo implementa el agente de nivel
```js
export async function createWorld(engine, { mapId = 'calle_del_sol', quality }) → World
World = {
  id, name,
  root,                     // THREE.Group ya añadido a engine.scene
  sun: THREE.DirectionalLight,     // luz principal; el mundo configura sus sombras (SunShadows) y la añade a la escena
  environment: THREE.Texture,      // mapa de entorno (PMREM o equirect) asignado a scene.environment
  spawnPoints: { A: [{ position: Vector3, yaw }], B: [...], FFA: [...] },
  navMeshSources: THREE.Mesh[],    // geometría transitable para generar el navmesh de los bots
  coverPoints?: [{ position, normal }],   // opcional, ayuda a la IA
  bounds: THREE.Box3,
  minimap: { image /*url o canvas*/, bounds: Box3 },     // imagen cenital para el HUD
  surfaceAt?(point) → string,
  postFX?: { toneMapping: 'aces'|'agx'|'neutral', exposure, contrast, saturation, vignette, grain, aoStrength, giStrength,
             shadowTint: [r,g,b], highlightTint: [r,g,b], bloom: { strength, radius, threshold } },   // el "look" del mapa (Engine.applyPostFX)
  menuCameras?: [{ from: Vector3, to: Vector3, target: Vector3 }],   // planos de cámara cinemática para el menú principal
  look, rooms,               // look: ajustes del mapa en src/world/maps.js; rooms: zonas para las sondas de reflexión
  update(dt, engine),        // animaciones ambientales (ropa, palomas, polvo, banderas...)
  dispose()
}
```
**Registro de mapas** (`src/world/maps.js`): `MAPS[id] = { pueblo, name, place, article, desc, traits, look: { far, sky, postFX } }`.
El menú los agrupa por `pueblo` y solo enseña los que tienen sus datos publicados (`mapasDelMenu`). Se abre **sin ningún mapa**
(`engine.world` es null): el elegido se carga al desplegar. `game.switchMap(id)` cambia de
mapa sin recargar (suelta el mundo, carga, compila, captura sondas y emite `world:change`). Al añadir texturas, geometrías o
luces con sombra a un mundo, libéralas en `dispose()`: `tools/test/leaks.mjs --que mapas` lo comprueba.

**Terreno con cuesta.** El suelo puede tener cualquier relieve. Las mallas de suelo se reconocen por su material (o por
`ground: true` en la definición del material) y van enteras al navmesh; el resto, como cajas. Las mallas con la propiedad
`backdrop` (sierra, casas lejanas) no tienen colisión, navmesh ni sombra. `play.padN` añade una franja jugable al norte.
El mundo también registra su colisión con `engine.collision.addMesh(...)`, **antes** de que el integrador llame a `finalize()`.
Cada malla visible lleva `mesh.userData.surface` para impactos y pasos. `castShadow` y `receiveShadow` se ajustan con criterio (rendimiento).

## Viewmodel / armas (`src/weapons`): lo implementa el agente de jugabilidad
- GLB de armas: contrato en `docs/assets/WEAPONS.md` (los nodos `Muzzle`, `ADS`, `Eject`, `LeftHand`, `Mag`, `Bolt`, `Pump`, `Arms/Arm_R/Arm_L`, el cañón hacia −Z y el origen en la empuñadura).
- El arma de 1ª persona vive en `engine.vmScene`. El ADS alinea el nodo `ADS` con `engine.vmCamera` (que está en el origen mirando a −Z).
- `WeaponSystem` (sistema del motor) lee el `Input`, usa `combat.fire(...)` y emite los eventos `weapon:*`.
- Interfaz que consume el integrador: `new WeaponSystem({ engine, player, combat, bus })`, `.equip(loadout)`, `.update(dt)`, `.state` (ammo, reserve, reloading, ads (0..1)), `.dispose()`.

## Jugador (`src/player/Player.js`): integrador
`player.position`, `player.velocity`, `player.eyePosition`, `player.yaw`, `player.pitch`, `player.health`, `player.alive`, `player.team`, `player.state` (`'walk'|'sprint'|'crouch'|'slide'|'air'`), `player.onGround`, `player.moveSpeed01` (0..1, para el bob), `player.addRecoil(pitchRad, yawRad)`, `player.addCameraShake(amount)`, `player.respawn(pos, yaw)`.

## IA (`src/ai`): lo implementa el agente de personajes e IA
```js
new BotManager({ engine, world, combat, collision, bus, match })
botManager.spawn({ team, name, position, yaw, loadout }) → Bot   // Bot cumple el contrato de entidad dañable
botManager.respawn(bot, position, yaw)
botManager.update(dt)
botManager.bots
botManager.dispose()
```
Navmesh con `recast-navigation` (WASM) generado desde `world.navMeshSources` en la carga (o pre-horneado a `public/assets/env/maps/<map>.navmesh.bin`).

## Audio (`src/audio`): lo implementa el agente de audio
```js
new AudioSystem({ engine, bus })   // se suscribe a los eventos estándar y suena solo
audio.unlock()                     // tras el primer gesto del usuario
audio.play(name, { position?, volume?, pitch?, loop?, bus: 'sfx'|'ui'|'music'|'ambience' }) → handle
audio.setListener(camera)
audio.update(dt)
audio.setVolumes({ master, sfx, music, ui })
```

## Jugador: cámara de muerte
Al morir, la cámara cae al suelo y a los 0,9 s gira hacia `player.lastKiller`. Si hay línea de visión, también hace zoom
(el FOV se aplica en `player.lateUpdate()`, un sistema de prioridad 90, para que el sistema de armas no lo pise).

## Rachas (`src/game/Killstreaks.js`): integrador
CHIVATO (3 bajas, radar 30 s: `match.radarActive(team)` → true; en FFA se pasa la entidad), MORTERO (5 bajas, 6 proyectiles) y BOMBARDEO (7 bajas, 10 explosiones en línea).
`player.streak`, `player.killstreaks` (inventario, la última se usa con la tecla 4 o N), y `KILLSTREAKS` (nombres y descripciones) exportado.
Las explosiones usan `combat.explode` con `weaponId: 'mortar' | 'barrage'`, así que emiten `explosion` y `kill` como cualquier otra.

## Partida (`src/game/Match.js`): integrador
Modos TDM, FFA y práctica. Gestiona el marcador, los respawns (elige el spawn más seguro), el tiempo y los eventos `match:*`.

## Rendimiento (objetivo: 60 fps o más a 1440p en una RTX 3060 Ti con el preset Alta)
- Menos de 1500 draw calls. Fusiona geometría estática por material y usa `InstancedMesh` o `BatchedMesh` para los props repetidos.
- Texturas a 2K como máximo, salvo las de héroe. Formato preferido: KTX2 (o WebP/JPG si no hay toktx).
- Las sombras dinámicas solo para el sol (SunShadows). Las luces puntuales sin sombra, y como mucho 1–2 con sombra en interiores.
- Precalentamiento de shaders (`renderer.compileAsync`) antes de empezar la partida.
