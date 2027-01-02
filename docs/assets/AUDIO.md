# Audio — Battle de Barrio

El banco es **híbrido**: 140 de los 219 sonidos parten de **grabaciones reales con licencia CC0** (disparos de las
cinco armas, mecánica, casquillos, pasos, impactos, balas, granada, cuchillo, explosiones y ambiente), cortadas,
procesadas y mezcladas con capas sintéticas propias; el resto (interfaz, música, rachas, respiraciones, algunas
capas de jugador y de ambiente) es síntesis propia hecha con los scripts de `tools/audio/`. Si una grabación no
está en la caché, el build vuelve al generador sintético de antes: el banco siempre está completo.
Nada del banco nombra armas o marcas reales (los archivos de la librería de armas se citan por su código neutro).

- **Banco**: `public/assets/audio/<categoría>/*.ogg` — OGG Vorbis 48 kHz (calidad 3–6), 688 archivos,
  **17,9 MB** (presupuesto 30 MB), 2–7 variantes *round-robin* en los sonidos frecuentes. Índice:
  `public/assets/audio/manifest.json` y `src/audio/soundManifest.js` (generados).
- **Runtime**: `src/audio/` (WebAudio puro, sin dependencias, sin importar three.js).
- **Fuentes y licencias**: sección [Fuentes grabadas](#fuentes-grabadas-cc0) (autor, licencia, URL y uso de cada
  archivo) y `docs/CREDITS.md`.
- **Banco de pruebas**: `dev/audio.html` (con el servidor de Vite: `http://127.0.0.1:<puerto>/dev/audio.html`).
- **Espectrogramas** del banco: `docs/renders/audio/sheet_*.png`; captura de la mezcla real del runtime:
  `docs/renders/audio/runtime_scenario.png`.

## Runtime (`src/audio/`)

| archivo | qué hace |
|---|---|
| `AudioSystem.js` | API pública, grafo WebAudio (buses, compresor, limitador, tres reverberaciones), oyente, oclusión progresiva y portales, mezcla (pausa, muerte, conmoción, vida baja, *ducking*), sonidos de interfaz del DOM |
| `Acoustics.js` | espacio del oyente: zonas del mapa (`world.rooms`), sonda de rayos (ancho de calle, fachadas), pesos interior / calle / plaza, reflexiones tempranas y eco aleteante, preajustes por mapa |
| `EventRouter.js` | eventos del bus → sonidos (capas de disparo, colas por espacio, distancia, retardos, chasquidos de bala, impactos, casquillos por superficie, pasos, explosiones, rachas, partida) |
| `SoundBank.js` | carga perezosa + caché de decodificación con prioridades (decodifica antes del primer gesto con `OfflineAudioContext`) |
| `SoundDefs.js` | parámetros de reproducción por nombre (bus, grupo, prioridad, curva de distancia, envío de reverb, aleatorización), mapeos arma/superficie, ganancia de la capa lejana por arma |
| `Voice.js` | una voz (fuente → paso bajo → ganancia → panner HRTF → bus + envío) y el gestor de voces (límites, robo por prioridad, oclusión presupuestada) |
| `ReverbIR.js` | respuestas al impulso procedurales: `street`, `plaza`, `room` y las de cal de Albanchez `street_cal`, `plaza_cal` |
| `Ambience.js` | ambiente **por mapa** (`MAPS[id]`): capas, emisores del mundo, sonidos sueltos espaciales, reacción al combate |
| `Music.js` | tema del menú y *stingers* |
| `soundManifest.js` | generado por `tools/audio/build.py` (no editar) |
| `dev/AudioLab.js` | lógica de `dev/audio.html` |

### API (contrato de `docs/ARCHITECTURE.md`)

```js
const audio = new AudioSystem({ engine, bus });   // opciones: domUi (true), preload (true), base (URL del banco)
audio.unlock();                                   // en el primer gesto (main.js ya lo hace)
audio.setListener(engine.camera);                 // posición/orientación desde camera.matrixWorld cada frame
audio.update(dt);                                 // cada frame, también en pausa
audio.setVolumes({ master, sfx, music, ui, ambience });   // 0..1 lineal
const h = audio.play('toro_ar.fire', {
  position,        // {x,y,z} → 3D (HRTF + distancia + absorción del aire + oclusión); sin él → 2D
  volume, pitch,   // pitch = multiplicador de velocidad
  loop, bus,       // bus: 'sfx' | 'ui' | 'music' | 'ambience' (por defecto el del sonido)
  delay, offset, fadeIn, follow /* objeto con .position */, motion /* t → {x,y,z} */,
  priority, variant, ref, rolloff, maxDistance, send, occlusion /* false */, pan /* 2D */,
});
h.stop(fade); h.setVolume(v); h.setPitch(r); h.setPosition(p); h.playing;
audio.stats();     // voces, grupos, robos, MB decodificados, acoustics {map, zone, env, width}, updateMs…
```

`play()` acepta nombres canónicos o alias (los de `WeaponDefs.sounds`: `toro_fire`, `ar_mag_out`, `sg_pump`,
`draw_rifle`, `explosion_frag`…). Si el sonido aún no está decodificado lo carga y suena en cuanto llega
(los efectos se descartan si tardan más de 250 ms; los bucles y la música siempre suenan).

### Grafo y mezcla

```
voz: BufferSource → [lowpass: aire + oclusión] → Gain (× oclusión) → [Panner HRTF, inverse] → bus
                         └→ envío reverb (crece con la oclusión) → reverbIn ─┬→ Convolver calle → ×(0,32·calle + 0,035·interior) ┐
                                                                             ├→ Convolver plaza → ×0,30·plaza                    │
                                                                             ├→ Convolver sala  → ×0,40·interior                 ├→ bus sfx
                                                                             └→ reflexiones tempranas: 4 retardos 2d/c con        │
                                                                                filtro y paneo + realimentación cruzada (aleteo) ┘
bus sfx:      in → lowpass (pausa/muerte/conmoción/vida baja) → compresor (−16 dB, 3:1) → −3 dB → duck → volumen
bus ambience: in → lowpass (pausa/conmoción) → duck (acción cercana, stingers) → volumen
bus music / ui: in → duck → volumen
todos → master → limitador (−1,5 dBFS) → salida
```

- **Prioridades y límites**: 72 voces en total; por grupo (`gun` 16, `gunfar` 8, `tail` 6, `foot` 12, `impact` 12,
  `whizz` 4, `expl` 8, `amb` 12…). Si un grupo está lleno se roba la voz de menor prioridad efectiva
  (prioridad base − hasta 15 por distancia) y más antigua; si la nueva es menos importante, no suena.
- **Round-robin**: bolsa barajada por sonido (nunca repite la última variante) + tono ±0,3–1,5 semitonos y
  volumen ±0,5–2,5 dB según la familia.
- **Distancia**: modelo `inverse` por sonido (`ref`/`rolloff`) y descarte por `max`; filtro de aire
  `22 kHz / (1 + aire·d/60)`. Disparos de otros: `.fire` 3D (≤ 90 m) fundido con `.far`
  (≥ 12 m, `0,13·(60/d)^0,85·FAR_GAIN[arma]`; `FAR_GAIN` ≈ 1,7–1,8 iguala las capas lejanas grabadas a la
  referencia de la mezcla anterior) y cola 2D panoramizada.
- **Estados**: pausa (sfx/ambiente a 800–900 Hz y −6 dB), muerte (650 Hz), conmoción por explosión cercana
  (barrido hasta 350 Hz + pitido), vida baja < 40 % (latido, respiración < 25 %, filtro suave), ambiente
  atenuado con disparos/explosiones cercanos y durante los *stingers*.

### Espacio sonoro (`Acoustics.js`)
- **Zonas del mapa**: `world.rooms` (Calle del Sol: 32 — 10 interiores y 22 tramos de calle / plazas). Se acepta
  también `world.zones`, `world.data.rooms|zones` o `world.audio.zones`, con caja `box` (Box3 o `[x0,y0,z0,x1,y1,z1]`),
  `min`/`max` o `center`/`size`, y `kind`/`type` con sinónimos (`interior|sala|room`, `street|calle|tramo|callejón|
  pasaje|arco|patio`, `plaza|plazuela|solar|aparcamiento`). Si un punto cae en dos zonas gana la primera.
  **Sin zonas** se usa `world.indoorVolumes` y, si tampoco hay, la sonda (techo < 12 m y ≥ 6 de 8 paredes a < 12 m
  → interior). Con o sin la colisión del motor nunca falla.
- **Sonda**: 8 rayos horizontales (40 m) + 1 hacia arriba contra la colisión sólida, 2 por fotograma (ciclo cada
  5 fotogramas). El par opuesto más corto da el **ancho de la calle** y el eje de las fachadas.
- **Pesos** `{interior, calle, plaza}` suavizados (interior τ = 0,25 s, calle/plaza τ = 0,6 s: cruzar una puerta
  funde las reverberaciones en ~0,5 s). Al aire libre, `calle = clamp((26 − ancho)/12, 0, 1)`; una zona `street`
  lo sube a ≥ 0,7 y una `plaza` lo baja a ≤ 0,3.
- **Reflexiones tempranas y eco aleteante**: 4 líneas de retardo (las dos fachadas del eje estrecho y las dos
  direcciones más cercanas del resto) con retardo `2d/c`, ganancia `1/(1 + d/6)`, paso bajo `erLp/(1 + d/60)` y
  paneo hacia la fachada según la orientación del oyente; las dos fachadas opuestas se realimentan entre sí
  (`erFb·clamp((30 − ancho)/20, 0, 1)`): en una calle de 4–8 m sale el tren de ecos de periodo `2·ancho/c`
  (23–47 ms), en una plaza solo rebotes sueltos, en interiores se apaga (nivel `erGain·(0,55·calle + 0,3·plaza)·
  (1 − interior)`). Entra lo mismo que la reverberación: los envíos de las voces (disparo propio incluido).
- **Colas de disparo por espacio**: interior > 0,5 → `<arma>.tail_in`; fuera, la cola de calle del mapa
  (`<arma>.tail` en Calle del Sol, `<arma>.tail_cal` —callejón encalado: corta, brillante, aleteo denso— en
  Albanchez) y `<arma>.tail_plaza` (plaza abierta) — fundido de igual potencia entre las dos para los disparos propios, la
  dominante para los demás (no satura el grupo `tail` en combates grandes).
- **Preajustes por mapa** (`MAP_ACOUSTICS`, por `world.id` / `world.data.id`; mapa desconocido → Calle del Sol):
  `calle_del_sol` = IR `street` / `plaza` / `room`, cola `.tail`, reflexiones a 5,2 kHz; `albanchez` = IR de cal
  `street_cal` / `plaza_cal` (más cortas y brillantes), cola `.tail_cal`, reflexiones a 8,5 kHz, aleteo 0,56 y
  +1,2 dB. Al cambiar de mapa se rehacen las tres convoluciones y el ambiente.

Respuestas al impulso (`node tools/audio/ir_metrics.mjs`; EDT/T20/T30 por integral de Schroeder, C50 = energía de
los primeros 50 ms frente al resto, «brillo» = fracción de energía de la primera diferencia, más alto = más
brillante):

| IR | duración | EDT | T30 | C50 | brillo | uso |
|---|---|---|---|---|---|---|
| `street` | 2,2 s | 1,49 s | 1,26 s | −7,9 dB | −2,3 | calle estrecha (Calle del Sol) |
| `plaza` | 2,6 s | 2,07 s | 1,58 s | −23,1 dB | −3,1 | plaza: casi sin primeras reflexiones, cola difusa larga |
| `room` | 1,0 s | 0,59 s | 0,52 s | +2,6 dB | −1,6 | interiores |
| `street_cal` | 1,5 s | 1,03 s | 0,91 s | −2,3 dB | −1,8 | callejón encalado de Albanchez: corta, densa y brillante |
| `plaza_cal` | 2,0 s | 1,49 s | 1,18 s | −12,8 dB | −2,2 | placeta de Albanchez |

### Oclusión (progresiva)
- Cada voz lleva una estimación 0..1 que se actualiza con **rayos rotatorios**: directo, por encima (+1,2 m en el
  oyente, +1,6 m en la fuente: muro bajo, coche) y dos desplazados a los lados de la fuente (±0,6–2,2 m según la
  distancia: el sonido que dobla una esquina). Cada muestra entra con peso 0,4 y la voz se desliza hacia el valor
  con τ = 0,12 s (sin saltos).
- Efecto: corte `22 kHz·(f_ocl/22 kHz)^(ocl^0,8)` (`f_ocl` 950 Hz; disparos 1,5 kHz; capas lejanas 800 Hz),
  ganancia `×(1 − 0,4·ocl)` (−4,4 dB del todo ocluido) y envío de reverb `×(1 + 0,6·ocl)` (lo ocluido se oye
  sobre todo por la reverberación de la calle).
- **Transmisión por puertas abiertas**: si las zonas traen `openings` (puntos o cajas de puertas / arcos), un
  rayo directo bloqueado que pasa limpio oyente → abertura → fuente cuenta como 0,45 en vez de 1. Calle del Sol
  aún no exporta aberturas (pedido en `docs/requests/audio.md`); sin ellas se queda en los rayos laterales.
- Presupuesto igual que antes: ≤ 10 comprobaciones por fotograma para voces nuevas y ≤ 6 para las que suenan
  (cada voz cada 0,18–0,26 s; bucles 0,3 s). Sin `engine.collision` no hay oclusión (nunca falla).

## Eventos → sonidos

| evento | sonido(s) |
|---|---|
| `weapon:fire` (jugador) | `<arma>.fire` 2D + cola por espacio (`.tail` / `.tail_plaza` / `.tail_in`, ver arriba; la anterior se corta en 90 ms para no acumular en automático) + bomba `trueno_sg.pump` (0,22 s) / cerrojo `halcon_sr.bolt` (0,42 s) si `ammo > 0`, alineados con la animación del arma (retroceso de la bomba a 0,22 s; cerrojo: levantar 0,42, atrás 0,52, adelante 0,77, cierre 0,92 s) + casquillos + clic de cargador casi vacío (últimas 5 balas; pistola 2) |
| `weapon:fire` (bot) | origen = `origin` (si está a > 4 m de `position`/`shooter.position`, se usa la posición del bot); `<arma>.fire` 3D (≤ 90 m, ref 5 m) fundido con `<arma>.far` (≥ 12 m), cola 2D dominante panoramizada hacia la fuente (≤ 140 m), retardo `(d−15)/343 s`, oclusión; si la trayectoria pasa a < 6 m (supersónicas: `toro_ar`, `halcon_sr` → `bullet.crack`) o < 3,5 m (subsónicas → `bullet.whizz` en movimiento) del oyente, en el instante en que pasa la bala (no si `hitPoint` la para antes) |
| `weapon:reload` | `start` → tela; `magOut` → `<arma>.mag_out`; `magIn` → `<arma>.mag_in` (`shell:true`/escopeta → `trueno_sg.shell_in`); `bolt` → `toro_ar.bolt`, `chispa_smg.bolt`, `bravo_pistol.slide`, `trueno_sg.pump`, `halcon_sr.bolt_open` (`sub:'boltClose'` → `halcon_sr.bolt_close`) |
| `weapon:dryfire` | `wpn.dryfire` / `wpn.dryfire_pistol` (`frag` sin granadas → `ui.error`) |
| `weapon:draw` / `weapon:switch` / `weapon:holster` | `wpn.draw_rifle` / `wpn.draw_pistol` / `wpn.draw_knife` (cuchillo) / `wpn.holster` |
| `weapon:ads` / `weapon:scope` / `weapon:breath` / `weapon:firemode` / `weapon:inspect` | `wpn.ads_in`/`wpn.ads_out` / `wpn.scope_in` / `wpn.hold_breath`, `wpn.exhale` / `wpn.firemode` / `wpn.inspect` (tela, correa, golpecito al cargador, media carga de la palanca) |
| `weapon:melee` | `melee.swing` / `melee.hit` / `melee.hit_world` |
| `fx:shell` (rebote real de casquillo, FXSystem) | `casing.tink_rifle` / `_pistol` / `_shell` 3D según velocidad, con la superficie de debajo (`collision.surfaceBelow`, ≤ 12 rayos/s): metal → `_metal`, tierra/hierba/grava/tela/agua → `_soft`, madera/plástico → `_wood`, resto (piedra, baldosa, asfalto) → duro (si llega `surface` en el evento, se usa esa) (sin FX: `casing.rifle`/`casing.pistol` 2D a los 0,45–0,6 s) |
| `grenade:pin` / `grenade:throw` / `grenade:spawn` (bots) / `grenade:bounce` | `grenade.pin` / `grenade.throw` / `grenade.throw` en `origin` / `grenade.bounce` (volumen por velocidad) |
| `explosion` | `explosion.close` (`weaponId` `mortar`/`barrage` → `explosion.big`) ≤ 140 m + `.far`/`.big_far` ≥ 20 m + `explosion.debris` (< 60 m), retardo por distancia, conmoción y pitido `player.tinnitus` si d < 9 m (16 m grande), pájaros que levantan el vuelo (palomas en Calle del Sol, bandada de gorriones en Albanchez) |
| `impact` | `impact.<superficie>` 3D (máx. 3 por frame; `asphalt`→concrete, `plastic`→wood; cuchillo se ignora) + `bullet.ricochet` probable en metal/hormigón/baldosa con ángulo rasante |
| `hit` | `impact.flesh` en el punto (golpe sordo, sin gore) + `ui.hitmarker` / `ui.headshot` si el atacante es el jugador (no si `killed`) |
| `kill` (del jugador) | `ui.kill` / `ui.kill_headshot` |
| `footstep` | `foot.<superficie>.walk|sprint` (2D para el jugador, 3D ×1,5 para bots; agachado ×0,45). Superficies con grabación: `concrete`, `asphalt`, `tile`, `cobble` (adoquín/piedra: `cobble`, `adoquin`, `stone`, `sett`), `wood`, `metal`, `gravel` (`gravel`, `grava`), `dirt`, `grass`, `water`, `glass`; `brick`→concrete, `plaster`/`sidewalk`/`paving`→tile, `fabric`/`sand`→dirt; un nombre sin sonido cae a `concrete` |
| `land` / `player:jump` / `player:slide` | `foot.land` (`impactSpeed > 8` → `foot.land_heavy`) + paso de la superficie / `foot.jump` / `foot.slide` |
| `player:mantle` `{player, height, position}` | `foot.mantle` (palmas enguantadas sobre piedra + equipo/tela + roce de bota) o, si `height > 1,1 m`, `foot.mantle_high` (+ exhalación de esfuerzo suave); volumen según la altura (jugador local en 2D, ≈ 2–6 dB por encima de un salto; sin entidad también cuenta como el jugador; una entidad con `isPlayer === false` suena en 3D en `position`); los pies los pone el `land` que llega al final |
| `player:spawn` / `player:damaged` / `player:death` | `player.respawn` / `player.hurt` + golpe direccional desde `fromPosition` / `player.death` + filtro |
| vida baja (`player.health`) | bucles `player.heartbeat` (< 40 %) y `player.breath_low` (< 25 %) |
| `match:start` / `match:end` / `match:tick` | `stinger.match_start` + ambiente de juego / `stinger.win`, `stinger.lose` / `ui.countdown` (10–4 s), `ui.countdown_final` (3–1 s) |
| `ui:menu` / `ui:pause` | `music.menu` (fundido 2,5 s; se descarga de memoria al salir) + ambiente bajo / filtro de pausa |
| `ui:hover` `ui:click` `ui:back` `ui:confirm` `ui:error` `ui:toggle` `ui:slider` `ui:open` `ui:close` `ui:tab` | `ui.*` (también automáticos en botones del DOM; `data-sfx="none"` los silencia) |
| `killstreak:earned` (jugador) | `ks.earned` |
| `killstreak:activated` | propia/aliada → `ks.radio` (+ `ks.radar_loop` mientras dure el radar); enemiga → `ks.warning` (+ `ks.alarm` si es mortero/bombardeo) |
| `killstreak:incoming` | `ks.incoming` 3D cayendo desde lo alto; termina exactamente en `eta` |
| `killstreak:end` | para `ks.radar_loop` |

### Ambiente (por mapa)
`Ambience.js` → `MAPS[id]` con el id del mundo (`world.id` / `world.data.id`; mapa desconocido o menú →
`calle_del_sol`). Cada mapa define capas estéreo en bucle (las marcadas «calma» bajan tras disparos y se recuperan
en ~30 s), sonidos sueltos alrededor del oyente (distancia, altura, si se mueven, si necesitan calma) y la bandada que
huye de las explosiones. Al cambiar de mapa las capas se funden (1,5 s), se paran los emisores y se precarga solo
el ambiente del mapa nuevo. Los emisores posicionales salen de `world.audioEmitters` (ver `docs/requests/audio.md`).

| mapa | capas | sueltos (cada 2,5–7 s / 3–9 s) |
|---|---|---|
| `calle_del_sol` | `amb.city` (tráfico lejano), `amb.wind` (rachas + hojas), `amb.birds` (calma) | gorriones, golondrinas (grabadas), vencejos que cruzan, palomas, perro lejano (grabado), coche y motillo que pasan, claxon, persiana, portazo, campana (grabada, rara) |
| `albanchez` | `amb.alb.cicadas` (chicharras, calma), `amb.alb.country` (campo: grillos y pájaros lejanos), `amb.alb.swallows` (golondrinas en el pueblo, calma), `amb.alb.wind` (viento suave en el matorral) — todas grabadas | gorriones, golondrinas, vencejos (sintéticos), perros en las laderas (70–220 m, grabados), gallo (90–260 m), campana de la iglesia (120–300 m, en alto), persiana y portazo raros; huida: `amb.sparrows_flee` |

Emisores: `amb.alb.fountain` (alias `amb.pilar`, chorro de agua grabado, bucle de 20 s) para el pilar / fuente de
Albanchez, además de `amb.fountain`, `amb.tv`, `amb.ac_unit`, `amb.pigeons` de Calle del Sol.

### Música (original)
`music.menu`: bucle sin costura de 38,4 s, 100 BPM, la menor con cadencia andaluza (Am–G–F–E; el Mi mayor da
el color frigio), guitarra de cuerdas pulsadas (Karplus-Strong) con arpegio y rasgueado, melodía en los
últimos 4 compases, pad de sierras, bajo sintetizado pulsante, taikos, kick, caja, palmas y cajón;
reverb circular para que la cola cruce el punto de bucle. `stinger.match_start` (taikos + rasgueado en Mi),
`stinger.win` (cadencia que resuelve en La mayor, tercera de picardía), `stinger.lose` (descenso a Mi con
dron), `ks.earned` (arpegio de Mi mayor + taiko).

## Cómo se hace el banco grabado
- `tools/audio/sources.py`: qué se baja y por qué (paquetes de OpenGameArt y Kenney, archivos sueltos de
  BigSoundBank), con la prueba de licencia esperada. `fetch_sources.py` descarga **sin cuenta ni formularios** cada
  fuente en su propio directorio vacío de `tools/audio/_cache/<id>/`, comprueba la licencia en la página oficial
  (bloque «License(s)» de OpenGameArt = CC0, `License.txt` de Kenney, JSON-LD + FAQ de BigSoundBank), extrae los
  archivos comprimidos sin ejecutar nada y guarda sha256, tamaño, autor y prueba en `sources.lock.json`.
- `gen/rec_weapons.py` (disparos), `rec_mechanics.py` (cargadores, palancas, corredera, bomba, cerrojo, selector,
  percusión en seco, inspección), `rec_foley.py` (casquillos, pasos, caídas), `rec_impacts.py` (impactos, balas,
  explosiones, granada, cuchillo) y `rec_ambience.py` (ambiente): cortan las tomas (detección de golpes con ventana
  local, limpieza de pre-roll, alineado al transitorio), las igualan, les ponen capas sintéticas de apoyo (cuerpo
  grave, mecanismo, tela) y las normalizan a las mismas referencias que los sintéticos. Solo se registran si la
  fuente está descargada; si no, queda el sintético.
- **Disparos**: `.fire` = toma cercana real cortada antes de los ecos del campo de tiro, estrechada en M/S, con
  peso de graves y dos capas pequeñas (golpe sub y clic del mecanismo); `.far` = toma real a media distancia del
  mismo tipo de arma (aire y ecos naturales); `.tail` = disparo real convolucionado con una IR de fachadas
  (aleteo); `.tail_plaza` = IR de plaza dispersa + la cola al aire libre real de la toma lejana; `.tail_in` = IR
  de sala pequeña; `.tail_cal` = IR de callejón de 3,5–5,5 m (aleteo denso, rt60 × 0,6, más agudos) para
  Albanchez.
- **Mecánica**: tomas reales de pistola (palanca, corredera, martillo), de recarga de pistola y de escopeta,
  re-afinadas por tamaño de arma (0,8–1,0) y con un golpe grave sintético corto que da el peso. El cerrojo del
  fusil de precisión se arma con piezas reales afinadas a 0,74 siguiendo la curva de la animación.
- **Pasos**: 6 variantes por superficie y ritmo, recortadas de tomas reales de andar / correr (alineadas al
  taconazo); metal y cristal llevan además una capa de chapa / cristal pisado.
- **Explosiones**: onda sintética + estampido real lejano (cañón agrícola espantapájaros a 10–250 m) + petardo
  real para el transitorio + escombros reales (piedras y cascotes).
- Normalización: igual que antes (pico −1,5 dBFS tras limitador en los disparos; LUFS momentáneo / 50 ms /
  integrado en el resto); el build avisa si el pico verdadero tras Vorbis supera −0,1 dBTP (ningún aviso).

## Niveles de referencia (archivos)

Medidos por `build.py` sobre los OGG decodificados (M = sonoridad momentánea máxima, 400 ms; I = integrada):

| familia | normalización | medido en el banco |
|---|---|---|
| disparos cercanos `.fire` | pico −1,5 dBFS tras limitador | M −17,9 a −14,6 LUFS (escopeta y precisión las más fuertes), pico verdadero ≤ −0,1 dBTP |
| capas lejanas `.far` | LUFS M por arma | M −19,3 a −16,5 (en el juego × `FAR_GAIN` 1,7–1,8) |
| colas calle / plaza / interior / callejón de cal | LUFS M por arma | M −21,3 a −16,1 / −22,2 a −17,6 / −20,3 a −15,6 / −21,2 a −16,1 |
| mecánica de armas | LUFS 50 ms | cargador fuera M −26 a −23, dentro −31 a −27, palancas/corredera/bomba/cerrojo −28 a −23, cartucho −25 a −23, selector/seco/inspección −32 a −28 |
| casquillos | LUFS 50 ms | caída M −34 a −30, rebote suelto −38 a −32 (blando −4 dB) |
| pasos | andar −25, correr −22 (50 ms) | M andar −35 a −30, correr −32 a −28; caídas −28 a −24 |
| impactos de bala | LUFS 50 ms por material | M −29 a −20; chasquido supersónico −30 a −27 (pico −1,5), silbido −27, rebote −24 |
| explosiones | pico −1,5 dBFS | cercana M −13 a −10,5, lejana −15 a −13, escombros −22 a −21 |
| granada / cuchillo | LUFS 50 ms | anilla M −26 a −25 (techo −3 dBFS), rebote −29, cuchillo −27 a −22 |
| interfaz | hover/slider −30, clic −22, hitmarker −19, baja −16 | (sintéticos, sin cambios) |
| ambiente | capas −27/−33 LUFS I, emisores −24/−28, sueltos −24 M | capas de Albanchez I −33 a −30,5, fuente −24, sueltos grabados M −26,5 a −22 |
| música | tema −16 LUFS I, stingers −15/−16 | (sin cambios) |

## Mezcla en el runtime (medida)

`tools/audio/capture_mix.mjs` graba la salida del limitador en Chromium sin cabeza (salida muda, volúmenes por
defecto) mientras corre un escenario de combate, y `analyse_capture.py` mide por tramo (solo ventanas que caen
enteras dentro del tramo): pico, sonoridad momentánea máxima y mediana (400 ms, ponderación K) y máximo a 50 ms
(transitorios). Los sonidos sueltos de ambiente se paran a partir del segundo 4 para que no ensucien los tramos.

| tramo | M máx. | M mediana | máx. 50 ms | pico |
|---|---|---|---|---|
| ambiente (capas de Calle del Sol) | — | −32 a −34 LUFS | — | — |
| pasos propios (hormigón) | −27,7 | −31,2 | −23,3 | −10,2 dBFS |
| ráfaga propia de TORO-7 ×12 | −15,0 | −20,0 | −13,0 | −3,9 dBFS (sin recortes) |
| TORO-7 de bot a 20 m / 80 m / 250 m | −25,2 / −28,0 / −32,8 | | −19,8 / −23,4 / −30,5 | |
| bala de precisión que pasa a 1 m (desde 60 m) | −24,2 | | −18,9 | |
| granada a 15 m / mortero a 40 m | −16,1 / −15,9 | | −13,6 / −13,7 | −4,5 / −6,0 dBFS |
| hitmarker + baja | −25,5 | | −19,2 | |
| pasos de bot a 6 m | −31,7 | −34,2 | −26,2 | |

Es la misma escala que la mezcla sintética anterior (ráfaga propia ≈ −13, bots a 20/80/250 m ≈ −24/−29/−32,
granada ≈ −16, mortero ≈ −15): las grabaciones se han igualado a ella. Sin muestras recortadas.

**Espacios** (`tools/audio/capture_env.mjs` + `analyse_env.py`): tres disparos sueltos propios de TORO-7 en cada uno
de cuatro espacios de prueba (colisión y zonas sintéticas inyectadas en `dev/audio.html`; sin casquillos para no
ensuciar la caída) → captura del master, integral de Schroeder del conjunto real disparo + cola + convolución +
reflexiones, media de los tres disparos. Los pesos salen como se espera (calle 0,99, plaza 0,98, interior 1,0; en
`albanchez` se cargan `street_cal`/`plaza_cal`, la cola `.tail_cal` y las cuatro capas del pueblo), sin errores:

| espacio de prueba | zona / mapa | EDT | T20 → RT60 | M máx. |
|---|---|---|---|---|
| calle de 6 m | `street` / calle_del_sol | 1,77 s | 1,67 ± 0,06 s | −18,3 LUFS |
| plaza de 40 × 40 m | `plaza` / calle_del_sol | 2,30 s | 2,11 ± 0,04 s | −18,4 |
| sala 6 × 6 × 3 m | `interior` / calle_del_sol | 0,71 s | 0,62 ± 0,01 s | −19,3 |
| callejón de 4 m | `street` / albanchez | 1,13 s | 0,99 ± 0,02 s | −18,5 |

**Coste** (partida real, Calle del Sol, 11 bots, máquina compartida con otros procesos): `AudioSystem.update`
0,33 ms/fotograma de media (p50 0,30, p95 0,5 ms), de los que `Acoustics.update` ≈ 0,1 ms (0,02 ms en bucle
caliente); la oclusión progresiva usa el mismo presupuesto de rayos que la binaria. Voces: media 23, máximo 50–60
de 72. Memoria: 9,2 MB descargados y 122 MB de PCM decodificado en partida (todo el banco salvo el ambiente del
otro mapa y la música); con todos los archivos cargados (ambos mapas + música) ≈ 177 MB (presupuesto 200 MB).

## Validación
- `build.py` decodifica cada OGG generado y mide pico, pico verdadero, LUFS (momentáneo, 50 ms, integrado),
  RMS, DC, recortes, bandas de energía y, en los bucles, el salto en la costura. Banco actual: 0 avisos (pico
  verdadero ≤ −0,1 dBTP tras Vorbis, 0 recortes).
- Espectrogramas revisados: `docs/renders/audio/sheet_<categoría>[_n].png`.
- Navegadores (`tools/audio/browser_check.mjs --browser both`): **Chromium 156 y Firefox 162 decodifican los 565
  archivos** con la duración y canales esperados; el AudioSystem reproduce los 191 sonidos del banco sin errores
  de consola (22–23 voces simultáneas en el pico, 0 rechazos; 177 MB decodificados con todo cargado). Las pruebas
  dan al cliente de Vite un socket de HMR inerte (`tools/audio/no_hmr.mjs`).
- Partida: `tools/test/playtest.mjs` 40 s con 11 bots (tres pasadas) → 0 errores; los tirones que marca la
  herramienta se atribuyen al render (`RENDER`, `be.draw`) y a `BotManager` con la máquina saturada por otros
  procesos (carga ≈ 51, GPU al 91 %); el sistema de audio no aparece en ningún fotograma lento.
- Licencias: `sources.lock.json` → 173 fuentes, todas «license_ok»; `used_sources.py` → 114 usadas por 125 sonidos
  (tabla de abajo).

## Regenerar

```bash
# una vez (exFAT no admite enlaces simbólicos: venv con --copies)
mkdir -p tools/audio/.venv/lib64 && python3 -m venv --copies tools/audio/.venv
tools/audio/.venv/bin/pip install numpy scipy soundfile matplotlib pyloudnorm numba
# grabaciones CC0 (≈ 500 MB en tools/audio/_cache/, sin cuenta; verifica licencias → sources.lock.json)
python3 -I tools/audio/fetch_sources.py              # o --only bsb / --only oga_ffsl
# banco completo (~1 min con análisis y hojas); requiere oggenc (vorbis-tools)
tools/audio/.venv/bin/python -I tools/audio/build.py --sheet
tools/audio/.venv/bin/python -I tools/audio/build.py --only 'toro_ar.*' 'impact.*'   # parcial (el manifiesto se fusiona)
tools/audio/.venv/bin/python -I tools/audio/build.py --list                          # nombres registrados
# documentación generada (fuentes usadas y lista de sonidos de este archivo)
tools/audio/.venv/bin/python -I tools/audio/used_sources.py
tools/audio/.venv/bin/python -I tools/audio/sources_table.py
tools/audio/.venv/bin/python -I tools/audio/sound_table.py
# comprobaciones en navegador (servidor de Vite levantado)
node tools/audio/browser_check.mjs --url http://127.0.0.1:<puerto> --browser both
node tools/audio/capture_mix.mjs --url http://127.0.0.1:<puerto> && tools/audio/.venv/bin/python -I tools/audio/analyse_capture.py
node tools/audio/capture_env.mjs --url http://127.0.0.1:<puerto> && tools/audio/.venv/bin/python -I tools/audio/analyse_env.py
node tools/audio/ir_metrics.mjs
```

Generadores sintéticos: `gen/weapons.py`, `gen/mechanics.py`, `gen/footsteps.py`, `gen/impacts.py`,
`gen/feedback.py`, `gen/explosions.py`, `gen/ambience.py`, `gen/verbena.py` (con alguna grabación), `gen/calas.py`, `gen/barrio.py` (con alguna grabación), `gen/music.py`; grabados: `gen/rec_*.py`; utilidades en
`lib/` (síntesis modal, ondas de Friedlander y N, filtros, limitador con anticipación, IR procedurales, fuentes
en movimiento con Doppler, Karplus-Strong, `rec.py` para leer y cortar grabaciones). Cada variante usa una semilla
derivada de su nombre: la regeneración es determinista.

## Limitaciones y pendientes
- **Sin voces**: no hay grabaciones CC0 creíbles de avisos de radio cortos en español (las colecciones con voces
  útiles —p. ej. Common Voice o Freesound— exigen cuenta o no son CC0 por archivo). Los avisos de racha siguen
  siendo tonos/radio/sirena.
- Fuentes mejores que exigen cuenta (no usadas, a decidir por el usuario): **Freesound** (mucho material CC0 de
  armas, pasos y ambientes españoles, descarga solo con sesión), **Sonniss GDC bundles** (gratuitos y sin
  atribución, pero con licencia propia, no CC0).
- Sin grabación CC0 de **vencejos** (los de los dos mapas siguen sintéticos) ni de **cartuchos de escopeta
  rebotando** (`casing.tink_shell` sintético). La toma de carga de cartuchos repite el mismo gesto: poca variedad.
- Algunos FLAC de BigSoundBank llegan rotos desde el servidor: se usó el WAV de la misma página (misma licencia).
- Formato único OGG Vorbis: Chrome, Edge y Firefox OK; **Safari** depende de la versión (no probado).
- Aberturas (puertas/arcos) para la transmisión por portales: el código está, faltan los datos del mapa.
- Las superficies `cobble` / `gravel` ya tienen pasos propios, pero la colisión aún etiqueta el adoquín como
  `concrete` y la grava como `dirt` (`docs/requests/audio.md`).
- Los niveles se han validado con medidas objetivas y espectrogramas, no con escucha humana: conviene una pasada
  de mezcla de oído en el juego (los ajustes están en `SoundDefs.js`, `EventRouter.js`, `Acoustics.js` y
  `Ambience.js`).

## Fuentes grabadas (CC0)
<!-- SOURCES:BEGIN -->
173 fuentes descargadas (500 MB, solo en `tools/audio/_cache/`, no se distribuyen); **119 usadas** en el banco. Licencia comprobada archivo por archivo al descargar (2026-12-22): todas CC0 1.0. Huella sha256, tamaño y prueba de licencia de cada una: `tools/audio/sources.lock.json`.

#### Paquetes y archivos sueltos

| fuente | autor | licencia y prueba | uso en el banco |
|---|---|---|---|
| [The Free Firearm Sound Library — Prepared SFX Library (56 WAV 96 kHz/24 bit)](https://opengameart.org/content/the-free-firearm-sound-library) | Ben Jaszczak, Brian Nelson, Kevin Heras y Matthew Nanney (Kickstarter 2013); réplica en OGA subida por bart | CC0 1.0: Página de OpenGameArt: License(s) CC0; Web original archivada (17-12-2014): https://web.archive.org/web/20141217041948/http://freefirearmsfx.com/ — «Our team holds CC0 NO RIGHTS RESERVED for this library. It may be used without royalty or credit» | disparos cercanos y a media distancia de las cinco armas — `bravo_pistol.*` (6), `chispa_smg.*` (6), `halcon_sr.*` (6), `toro_ar.*` (6), `trueno_sg.*` (6) |
| [Kenney — Impact Sounds 1.0 (130 OGG)](https://kenney.nl/assets/impact-sounds) | Kenney (www.kenney.nl) | CC0 1.0: License.txt del paquete: «License: (Creative Commons Zero, CC0)» | capas de impacto (piedra, metal, chapa, madera, cristal, tierra, blando) y pasos (hormigón, madera, hierba, chapa) — `amb.ja.cierre`, `amb.ja.persiana`, `bullet.ricochet`, `foot.*` (8), `impact.*` (12), `melee.hit` |
| [Kenney — RPG Audio 1.0 (50 OGG)](https://kenney.nl/assets/rpg-audio) | Kenney (www.kenney.nl) | CC0 1.0: License.txt del paquete: «License: (Creative Commons Zero, CC0)» | desenfundar el cuchillo; capas de la anilla y del lanzamiento de la granada — `grenade.pin`, `grenade.throw`, `wpn.draw_knife` |
| [Shotgun Reload Sound effects](https://opengameart.org/content/shotgun-reload-sound-effects) | zer0_sol | CC0 1.0: Página de OpenGameArt: License(s) CC0; «Feel free to use these sounds without attribution» | corredera de escopeta y carga de cartuchos — `trueno_sg.pump`, `trueno_sg.shell_in` |
| [Handgun Reload Sound Effect](https://opengameart.org/content/handgun-reload-sound-effect) | zer0_sol | CC0 1.0: Página de OpenGameArt: License(s) CC0; «No attribution required» | botón y golpe de cargador (recargas de todas las armas, re-afinado por tamaño) — `bravo_pistol.mag_out`, `chispa_smg.mag_out`, `halcon_sr.mag_out`, `toro_ar.mag_out` |
| [equipment clicks III (cerrojo real de un fusil de cerrojo)](https://opengameart.org/content/equipment-clicks-iii) | LFA | CC0 1.0: Página de OpenGameArt: License(s) CC0; «Credit is appreciated but not required» | descargado, **no usado** |
| [Equipment Clicks II](https://opengameart.org/content/equipment-clicks-ii) | LFA | CC0 1.0: Página de OpenGameArt: License(s) CC0 | descargado, **no usado** |
| [Gun Reload Sound Effects](https://opengameart.org/content/gun-reload-sound-effects) | BMacZero (Brian MacIntosh) | CC0 1.0: Página de OpenGameArt: License(s) CC0; «Optionally credit Brian MacIntosh» | descargado, **no usado** |
| [Metal Impact Sounds](https://opengameart.org/content/metal-impact-sounds) | BMacZero (Brian MacIntosh) | CC0 1.0: Página de OpenGameArt: License(s) CC0; «Optionally credit Brian MacIntosh» | impactos en metal — `bullet.ricochet`, `impact.metal` |
| [75 CC0 breaking / falling / hit sfx](https://opengameart.org/content/75-cc0-breaking-falling-hit-sfx) | rubberduck | CC0 1.0: Página de OpenGameArt: License(s) CC0 | escombros, roturas y golpes (impactos, granada) — `explosion.big`, `explosion.close`, `explosion.debris`, `impact.brick`, `impact.chapa`, `impact.metal`, `impact.plaster` |
| [35 wooden cracks/hits/destructions](https://opengameart.org/content/35-wooden-crackshitsdestructions) | Independent.nu (subido por qubodup) | CC0 1.0: Página de OpenGameArt: License(s) CC0 | impactos en madera — `impact.wood` |
| [Fantozzi's Footsteps (Grass/Sand & Stone)](https://opengameart.org/content/fantozzis-footsteps-grasssand-stone) | Fantozzi (subido por qubodup) | CC0 1.0: Página de OpenGameArt: License(s) CC0 (pasos tomados de un pack CC0 del autor) | pasos sobre piedra (adoquín, baldosa) y tierra — `foot.cobble.walk`, `foot.dirt.walk`, `foot.tile.sprint`, `foot.tile.walk` |
| [42 Snow and Gravel Footsteps](https://opengameart.org/content/42-snow-and-gravel-footsteps) | Corsica_S (extraídos por Iwan Gabovitch) | CC0 1.0: Página de OpenGameArt: License(s) CC0; el autor dio permiso para publicarlos como CC0 | descargado, **no usado** |
| [Metal footsteps on concrete](https://opengameart.org/content/metal-footsteps-on-concrete) | Thimras | CC0 1.0: Página de OpenGameArt: License(s) CC0 | descargado, **no usado** |

#### BigSoundBank — Joseph Sardin

Licencia CC0 1.0 (https://bigsoundbank.com/licenses.html; el JSON-LD de cada página enlaza esa licencia y la FAQ la declara «CC0, equivalente a dominio público»). Se bajó el archivo sin pérdidas que publica cada página (FLAC; si el FLAC del servidor estaba roto, el WAV de la misma página).

| id | título original | sonidos del juego |
|---|---|---|
| [0085](https://bigsoundbank.com/step-on-gravel-s0085.html) | Step on gravels | `foot.dirt.walk`, `foot.gravel.walk`, `foot.picon.walk` |
| [0104](https://bigsoundbank.com/rooster-s0104.html) | Rooster | `amb.rooster` |
| [0135](https://bigsoundbank.com/church-bell-s0135.html) | Church Bell | `amb.bell` |
| [0147](https://bigsoundbank.com/whistling-of-the-wind-1-s0147.html) | Whistling of the Wind #1 | `amb.ja.racha` |
| [0165](https://bigsoundbank.com/man-footsteps-on-the-wooden-floor-s0165.html) | Man Footsteps on the Wooden Floor | `foot.wood.walk` |
| [0283](https://bigsoundbank.com/song-of-rooster-s0283.html) | Rooster Song | `amb.rooster` |
| [0327](https://bigsoundbank.com/knife-blade-scraped-on-a-stone-1-s0327.html) | Knife blade scraped on a stone #1 | `melee.hit_world` |
| [0328](https://bigsoundbank.com/knife-blade-scraped-on-a-stone-2-s0328.html) | Knife blade scraped on a stone #2 | `melee.hit_world` |
| [0329](https://bigsoundbank.com/knife-blade-scraped-on-a-stone-3-s0329.html) | Knife blade scraped on a stone #3 | `melee.hit_world` |
| [0474](https://bigsoundbank.com/song-of-a-rooster-s0474.html) | Song of a Rooster | `amb.rooster` |
| [0510](https://bigsoundbank.com/steps-on-gravels-s0510.html) | Footsteps on gravels #1 | `foot.dirt.sprint`, `foot.gravel.walk`, `foot.picon.walk` |
| [0514](https://bigsoundbank.com/footsteps-shoe-on-concrete-s0514.html) | Footsteps, Shoe on Concrete | `foot.*` (5) |
| [0576](https://bigsoundbank.com/canvas-bag-on-floor-s0576.html) | Canvas bag on floor | `amb.ja.lona` |
| [0606](https://bigsoundbank.com/step-shoe-on-stone-staircase-s0606.html) | Step, Shoe on Stone Staircase | `foot.cobble.sprint`, `foot.cobble.walk`, `foot.tile.sprint`, `foot.tile.walk` |
| [0612](https://bigsoundbank.com/small-dog-barking-s0612.html) | Small dog barking | `amb.dog` |
| [0625](https://bigsoundbank.com/strong-wind-in-a-village-s0625.html) | Strong Wind in a Village | `amb.ja.racha`, `amb.ja.viento` |
| [0690](https://bigsoundbank.com/shoes-in-the-water-s0690.html) | Shoes in the Water | `foot.water.sprint`, `foot.water.walk` |
| [0854](https://bigsoundbank.com/steps-in-the-short-grass-s0854.html) | Steps in the short grass | `foot.grass.walk` |
| [0907](https://bigsoundbank.com/wind-in-shrub-s0907.html) | Wind in shrub | `amb.*` (5) |
| [0913](https://bigsoundbank.com/fountain-of-a-japanese-temple-s0913.html) | Fountain of a Japanese Temple | `amb.alb.fountain` |
| [1015](https://bigsoundbank.com/swallows-1-s1015.html) | Swallows #1 | `amb.swallows` |
| [1020](https://bigsoundbank.com/field-cricket-s1020.html) | Field cricket | `amb.mp.grillos` |
| [1022](https://bigsoundbank.com/fall-of-stone-s1022.html) | Fall of Stone | `explosion.big`, `explosion.close`, `explosion.debris` |
| [1023](https://bigsoundbank.com/explosion-far-away-s1023.html) | Explosion far Away #1 | `explosion.big_far`, `explosion.far` |
| [1061](https://bigsoundbank.com/small-dogs-bark-growl-2-s1061.html) | 2 small dogs bark and growl #2 | `amb.dog` |
| [1067](https://bigsoundbank.com/50-birds-fly-away-s1067.html) | 50 Birds Fly Away | `amb.sparrows_flee` |
| [1068](https://bigsoundbank.com/50-birds-are-sleeping-s1068.html) | 50 birds are sleeping | `amb.sparrow` |
| [1117](https://bigsoundbank.com/footsteps-on-gravels-2-s1117.html) | Footsteps on gravels #2 | `foot.gravel.sprint`, `foot.gravel.walk`, `foot.picon.sprint`, `foot.picon.walk` |
| [1137](https://bigsoundbank.com/firecracker-with-wick-1-s1137.html) | Firecracker with wick #1 | `amb.mp.petardo`, `explosion.big`, `explosion.close` |
| [1138](https://bigsoundbank.com/firecracker-with-wick-2-s1138.html) | Firecracker with wick #2 | `amb.mp.petardo`, `explosion.big`, `explosion.close` |
| [1139](https://bigsoundbank.com/firecracker-with-wick-3-s1139.html) | Firecracker with wick #3 | `amb.mp.petardo`, `explosion.close` |
| [1140](https://bigsoundbank.com/firecracker-with-wick-4-s1140.html) | Firecracker with wick #4 | `amb.mp.petardo` |
| [1237](https://bigsoundbank.com/climbing-carabiner-1-s1237.html) | Climbing carabiner #1 | `grenade.pin` |
| [1238](https://bigsoundbank.com/climbing-carabiner-2-s1238.html) | Climbing carabiner #2 | `grenade.pin` |
| [1254](https://bigsoundbank.com/steps-in-the-grass-quick-s1254.html) | Steps in the grass, quick | `foot.grass.sprint`, `impact.grass` |
| [1305](https://bigsoundbank.com/dig-with-a-shovel-s1305.html) | Dig With a Shovel | `impact.dirt`, `impact.picon` |
| [1318](https://bigsoundbank.com/fast-steps-on-concrete-s1318.html) | Fast Steps on Concrete | `foot.asphalt.walk`, `foot.caucho.walk`, `foot.concrete.walk`, `foot.glass.walk` |
| [1319](https://bigsoundbank.com/fast-steps-on-concrete-s1319.html) | Fast Steps on Concrete | `foot.*` (6) |
| [1355](https://bigsoundbank.com/bullet-case-9-mm-on-concrete-1-s1355.html) | Cartridge case 9 mm on concrete #1 | `casing.*` (5) |
| [1356](https://bigsoundbank.com/bullet-case-9-mm-on-concrete-2-s1356.html) | Cartridge case 9 mm on concrete #2 | `casing.*` (5) |
| [1357](https://bigsoundbank.com/bullet-case-9-mm-on-concrete-3-s1357.html) | Cartridge case 9 mm on concrete #3 | `casing.*` (5) |
| [1358](https://bigsoundbank.com/bullet-case-9-mm-on-concrete-4-s1358.html) | Cartridge case 9 mm on concrete #4 | `casing.pistol`, `casing.tink_pistol` |
| [1359](https://bigsoundbank.com/bullet-case-9-mm-on-concrete-5-s1359.html) | Cartridge case 9 mm on concrete #5 | `casing.tink_pistol` |
| [1360](https://bigsoundbank.com/bullet-case-9-mm-on-concrete-6-s1360.html) | Cartridge case 9 mm on concrete #6 | `casing.tink_pistol` |
| [1361](https://bigsoundbank.com/bullet-case-5-56mm-on-concrete-1-s1361.html) | Cartridge case 5.56mm on concrete #1 | `casing.*` (5) |
| [1362](https://bigsoundbank.com/bullet-case-5-56mm-on-concrete-2-s1362.html) | Cartridge case 5.56mm on concrete #2 | `casing.*` (5) |
| [1363](https://bigsoundbank.com/bullet-case-5-56mm-on-concrete-3-s1363.html) | Cartridge case 5.56mm on concrete #3 | `casing.*` (5) |
| [1364](https://bigsoundbank.com/bullet-case-5-56mm-on-concrete-4-s1364.html) | Cartridge case 5.56mm on concrete #4 | `casing.rifle`, `casing.tink_rifle` |
| [1365](https://bigsoundbank.com/bullet-case-5-56mm-on-concrete-5-s1365.html) | Cartridge case 5.56mm on concrete #5 | `casing.tink_rifle` |
| [1366](https://bigsoundbank.com/bullet-case-5-56mm-on-concrete-6-s1366.html) | Cartridge case 5.56mm on concrete #6 | `casing.tink_rifle` |
| [1367](https://bigsoundbank.com/bullet-case-7-62mm-on-concrete-1-s1367.html) | Cartridge case 7.62mm on concrete #1 | `casing.sniper` |
| [1368](https://bigsoundbank.com/bullet-case-7-62mm-on-concrete-2-s1368.html) | Cartridge case 7.62mm on concrete #2 | `casing.sniper` |
| [1369](https://bigsoundbank.com/bullet-case-7-62mm-on-concrete-3-s1369.html) | Cartridge case 7.62mm on concrete #3 | `casing.sniper` |
| [1515](https://bigsoundbank.com/steps-on-a-wooden-floor-1-s1515.html) | Steps on a Wooden Floor #1 | `foot.wood.sprint` |
| [1516](https://bigsoundbank.com/steps-on-a-wooden-floor-2-s1516.html) | Steps on a wooden floor #2 | `foot.wood.walk` |
| [1517](https://bigsoundbank.com/steps-on-a-wooden-floor-3-s1517.html) | Steps on a wooden floor #3 | `foot.wood.sprint` |
| [1518](https://bigsoundbank.com/steps-on-a-wooden-floor-4-s1518.html) | Steps on a wooden floor #4 | `foot.wood.sprint` |
| [1530](https://bigsoundbank.com/splash-small-2-s1530.html) | Splash, small #2 | `impact.water` |
| [1533](https://bigsoundbank.com/splash-small-5-s1533.html) | Splash, small #5 | `impact.water` |
| [1773](https://bigsoundbank.com/falling-sheet-steel-bar-3-s1773.html) | Falling sheet steel bar #3 | `amb.ja.chapa` |
| [1777](https://bigsoundbank.com/fall-2-sheet-steel-bars-2-s1777.html) | Fall 2 sheet steel bars #2 | `amb.ja.chapa` |
| [1797](https://bigsoundbank.com/whoosh-5-s1797.html) | Whoosh #5 | `bullet.whizz`, `grenade.throw`, `melee.swing` |
| [1798](https://bigsoundbank.com/whoosh-10-s1798.html) | Whoosh #10 | `bullet.whizz`, `grenade.throw` |
| [1800](https://bigsoundbank.com/whoosh-7-s1800.html) | Whoosh #7 | `bullet.whizz`, `melee.swing` |
| [1801](https://bigsoundbank.com/whoosh-8-s1801.html) | Whoosh #8 | `bullet.whizz`, `melee.swing` |
| [1806](https://bigsoundbank.com/explosion-far-away-2-s1806.html) | Explosion far away #2 | `explosion.big_far`, `explosion.far` |
| [1807](https://bigsoundbank.com/explosion-1-s1807.html) | Explosion #1 | `explosion.far` |
| [1808](https://bigsoundbank.com/explosion-2-s1808.html) | Explosion #2 | `explosion.big`, `explosion.close` |
| [1835](https://bigsoundbank.com/jumping-on-concrete-1-s1835.html) | Jumping on concrete #1 | `foot.land`, `foot.land_heavy` |
| [1836](https://bigsoundbank.com/jumping-on-concrete-2-s1836.html) | Jumping on Concrete #2 | `foot.land` |
| [1842](https://bigsoundbank.com/jumping-on-wooden-pontoon-2-s1842.html) | Jumping on wooden pontoon #2 | `foot.land`, `foot.land_heavy` |
| [1911](https://bigsoundbank.com/countryside-3-s1911.html) | Countryside #3 | `amb.alb.country` |
| [1984](https://bigsoundbank.com/pistol-cocking-1-s1984.html) | Pistol, cocking #1 | `bravo_pistol.mag_out`, `bravo_pistol.slide`, `chispa_smg.mag_out`, `halcon_sr.bolt`, `halcon_sr.bolt_open`, `halcon_sr.mag_out`, `toro_ar.mag_out`, `wpn.inspect` |
| [1985](https://bigsoundbank.com/pistol-cocking-2-s1985.html) | Pistol, cocking #2 | `bravo_pistol.mag_out`, `bravo_pistol.slide`, `chispa_smg.bolt`, `chispa_smg.mag_out`, `halcon_sr.bolt`, `halcon_sr.bolt_close`, `halcon_sr.bolt_open`, `halcon_sr.mag_out`, `toro_ar.bolt`, `toro_ar.mag_out`, `wpn.inspect` |
| [1986](https://bigsoundbank.com/pistol-cocking-3-s1986.html) | Pistol, cocking #3 | `bravo_pistol.mag_out`, `bravo_pistol.slide`, `chispa_smg.bolt`, `chispa_smg.mag_out`, `halcon_sr.bolt`, `halcon_sr.bolt_close`, `halcon_sr.mag_out`, `toro_ar.bolt`, `toro_ar.mag_out` |
| [1988](https://bigsoundbank.com/gun-loading-1-s1988.html) | Gun, loading #1 | `bravo_pistol.mag_in`, `chispa_smg.mag_in`, `halcon_sr.mag_in`, `toro_ar.mag_in` |
| [1989](https://bigsoundbank.com/gun-loading-2-s1989.html) | Gun, loading #2 | `bravo_pistol.mag_in`, `bravo_pistol.mag_out`, `chispa_smg.mag_in`, `chispa_smg.mag_out`, `halcon_sr.mag_in`, `halcon_sr.mag_out`, `toro_ar.mag_in`, `toro_ar.mag_out` |
| [1990](https://bigsoundbank.com/gun-loading-3-s1990.html) | Gun, loading #3 | `bravo_pistol.mag_in`, `chispa_smg.mag_in`, `halcon_sr.mag_in`, `toro_ar.mag_in` |
| [1991](https://bigsoundbank.com/gun-loading-4-s1991.html) | Gun, loading #4 | `bravo_pistol.mag_in`, `chispa_smg.mag_in`, `halcon_sr.mag_in`, `toro_ar.mag_in` |
| [1992](https://bigsoundbank.com/pistol-cocking-hammer-1-s1992.html) | Pistol, cocking hammer #1 | `bravo_pistol.slide`, `halcon_sr.bolt`, `halcon_sr.bolt_open`, `wpn.firemode`, `wpn.inspect` |
| [1993](https://bigsoundbank.com/pistol-cocking-hammer-2-s1993.html) | Pistol, cocking hammer #2 | `halcon_sr.bolt`, `halcon_sr.bolt_close`, `wpn.firemode`, `wpn.inspect` |
| [1994](https://bigsoundbank.com/pistol-disarming-hammer-1-s1994.html) | Pistol, disarming hammer #1 | `bravo_pistol.mag_out`, `bravo_pistol.slide`, `chispa_smg.mag_out`, `halcon_sr.bolt`, `halcon_sr.bolt_close`, `halcon_sr.mag_out`, `toro_ar.mag_out`, `wpn.dryfire`, `wpn.dryfire_pistol` |
| [1995](https://bigsoundbank.com/pistol-disarming-hammer-2-s1995.html) | Pistol, disarming hammer #2 | `bravo_pistol.slide`, `halcon_sr.bolt`, `halcon_sr.bolt_open`, `wpn.dryfire`, `wpn.dryfire_pistol` |
| [2039](https://bigsoundbank.com/bulb-bursting-1-s2039.html) | Bulb bursting #1 | `foot.glass.sprint`, `foot.glass.walk` |
| [2040](https://bigsoundbank.com/bulb-bursting-2-s2040.html) | Bulb bursting #2 | `foot.glass.sprint`, `foot.glass.walk`, `impact.glass` |
| [2041](https://bigsoundbank.com/bulb-bursting-3-s2041.html) | Bulb bursting #3 | `foot.glass.sprint`, `foot.glass.walk` |
| [2042](https://bigsoundbank.com/bulb-bursting-4-s2042.html) | Bulb bursting #4 | `foot.glass.sprint`, `foot.glass.walk` |
| [2043](https://bigsoundbank.com/bulb-bursting-5-s2043.html) | Bulb bursting #5 | `foot.glass.sprint`, `foot.glass.walk`, `impact.glass` |
| [2044](https://bigsoundbank.com/bulb-bursting-6-s2044.html) | Bulb bursting #6 | `foot.glass.sprint`, `foot.glass.walk` |
| [2242](https://bigsoundbank.com/metal-ball-bounce-1-s2242.html) | Metal ball, bounce #1 | `grenade.bounce` |
| [2243](https://bigsoundbank.com/metal-ball-bounce-2-s2243.html) | Metal ball, bounce #2 | `grenade.bounce` |
| [2244](https://bigsoundbank.com/metal-ball-bounce-3-s2244.html) | Metal ball, bounce #3 | `grenade.bounce` |
| [2245](https://bigsoundbank.com/metal-ball-bounce-4-s2245.html) | Metal ball, bounce #4 | `grenade.bounce` |
| [2352](https://bigsoundbank.com/old-dog-barking-1-s2352.html) | Old dog barking #1 | `amb.dog` |
| [2353](https://bigsoundbank.com/old-dog-barking-2-s2353.html) | Old dog barking #2 | `amb.dog` |
| [2354](https://bigsoundbank.com/old-dog-barking-3-s2354.html) | Old dog barking #3 | `amb.dog` |
| [2459](https://bigsoundbank.com/punch-4-s2459.html) | Punch #4 | `melee.hit` |
| [2460](https://bigsoundbank.com/punch-5-s2460.html) | Punch #5 | `impact.flesh` |
| [2462](https://bigsoundbank.com/punch-7-s2462.html) | Punch #7 | `melee.hit` |
| [2463](https://bigsoundbank.com/punch-8-s2463.html) | Punch #8 | `impact.flesh` |
| [2465](https://bigsoundbank.com/punch-10-s2465.html) | Punch #10 | `melee.hit` |
| [2466](https://bigsoundbank.com/punch-11-s2466.html) | Punch #11 | `impact.flesh` |
| [2949](https://bigsoundbank.com/whip-crack-1-s2949.html) | Whip crack #1 | `bullet.crack` |
| [2950](https://bigsoundbank.com/whip-crack-2-s2950.html) | Whip crack #2 | `bullet.crack` |
| [2951](https://bigsoundbank.com/whip-crack-3-s2951.html) | Whip crack #3 | `bullet.crack` |
| [2952](https://bigsoundbank.com/whip-crack-4-s2952.html) | Whip crack #4 | `bullet.crack` |
| [3002](https://bigsoundbank.com/cicadas-s3002.html) | Cicadas | `amb.alb.cicadas` |
| [3216](https://bigsoundbank.com/footsteps-on-gravels-4-s3216.html) | Footsteps on Gravels #4 | `foot.dirt.sprint`, `foot.gravel.sprint`, `foot.picon.sprint` |
| [3446](https://bigsoundbank.com/bell-1-o-clock-s3446.html) | Bell 1 O'clock | `amb.bell` |
| [3572](https://bigsoundbank.com/barn-swallows-in-the-city-1-s3572.html) | Barn Swallows in the City #1 | `amb.alb.swallows` |

Descargados y no usados (BigSoundBank): 0148, 0246, 0247, 0248, 0249, 0387, 0532, 0575, 0705, 1104, 1239, 1240, 1241, 1370, 1371, 1519, 1529, 1531, 1532, 1534, 1795, 1796, 1799, 1802, 1838, 1839, 1841, 2045, 2397, 2461, 2464, 2467, 2468, 2556, 2557, 2558, 2559, 2560, 2574, 2575, 2576, 2577, 2578, 2579, 2580, 2581, 2853, 2854, 3445.

<!-- SOURCES:END -->

## Lista de sonidos
<!-- SOUNDS:BEGIN -->
219 sonidos, 688 archivos OGG Vorbis (48 kHz), 17.04 MiB en total; 140 hechos a partir de grabaciones CC0 (origen **grab.**), el resto síntesis propia (**sint.**).

### Disparos (`public/assets/audio/weapons/`)

| nombre | origen | var. | duración | canales | descripción / alias |
|---|---|---|---|---|---|
| `bravo_pistol.far` | grab. | 4 | 2.13–2.29 s | estéreo | bravo_pistol: real mid-distance shot (distance layer) — alias `bravo_far` |
| `bravo_pistol.fire` | grab. | 6 | 0.43–0.45 s | estéreo | bravo_pistol: real near shot + sub/mechanism sweeteners — alias `bravo_fire` |
| `bravo_pistol.tail` | grab. | 2 | 1.79–1.81 s | estéreo | bravo_pistol: narrow-street tail (real blast x facade/flutter IR) — alias `pistol_tail` |
| `bravo_pistol.tail_cal` | grab. | 2 | 1.18–1.23 s | estéreo | bravo_pistol: lime-washed village alley tail (Albanchez: short, bright flutter) |
| `bravo_pistol.tail_in` | grab. | 2 | 0.67–0.68 s | estéreo | bravo_pistol: interior tail (real blast x room IR) |
| `bravo_pistol.tail_plaza` | grab. | 2 | 2.41–2.41 s | estéreo | bravo_pistol: open-square tail (plaza IR + real open-air decay) |
| `chispa_smg.far` | grab. | 4 | 1.81–2.16 s | estéreo | chispa_smg: real mid-distance shot (distance layer) — alias `chispa_far` |
| `chispa_smg.fire` | grab. | 7 | 0.38–0.40 s | estéreo | chispa_smg: real near shot + sub/mechanism sweeteners — alias `chispa_fire` |
| `chispa_smg.tail` | grab. | 2 | 1.56–1.67 s | estéreo | chispa_smg: narrow-street tail (real blast x facade/flutter IR) — alias `smg_tail` |
| `chispa_smg.tail_cal` | grab. | 2 | 1.00–1.10 s | estéreo | chispa_smg: lime-washed village alley tail (Albanchez: short, bright flutter) |
| `chispa_smg.tail_in` | grab. | 2 | 0.58–0.59 s | estéreo | chispa_smg: interior tail (real blast x room IR) |
| `chispa_smg.tail_plaza` | grab. | 2 | 2.20–2.31 s | estéreo | chispa_smg: open-square tail (plaza IR + real open-air decay) |
| `halcon_sr.far` | grab. | 4 | 2.89–3.33 s | estéreo | halcon_sr: real mid-distance shot (distance layer) — alias `halcon_far` |
| `halcon_sr.fire` | grab. | 6 | 0.64–0.65 s | estéreo | halcon_sr: real near shot + sub/mechanism sweeteners — alias `halcon_fire` |
| `halcon_sr.tail` | grab. | 2 | 3.15–3.15 s | estéreo | halcon_sr: narrow-street tail (real blast x facade/flutter IR) — alias `sniper_tail` |
| `halcon_sr.tail_cal` | grab. | 2 | 1.82–1.82 s | estéreo | halcon_sr: lime-washed village alley tail (Albanchez: short, bright flutter) |
| `halcon_sr.tail_in` | grab. | 2 | 0.96–0.98 s | estéreo | halcon_sr: interior tail (real blast x room IR) |
| `halcon_sr.tail_plaza` | grab. | 2 | 3.79–3.80 s | estéreo | halcon_sr: open-square tail (plaza IR + real open-air decay) |
| `toro_ar.far` | grab. | 4 | 2.31–2.45 s | estéreo | toro_ar: real mid-distance shot (distance layer) — alias `toro_far` |
| `toro_ar.fire` | grab. | 7 | 0.44–0.46 s | estéreo | toro_ar: real near shot + sub/mechanism sweeteners — alias `toro_fire` |
| `toro_ar.tail` | grab. | 2 | 1.99–2.01 s | estéreo | toro_ar: narrow-street tail (real blast x facade/flutter IR) — alias `rifle_tail` |
| `toro_ar.tail_cal` | grab. | 2 | 1.23–1.34 s | estéreo | toro_ar: lime-washed village alley tail (Albanchez: short, bright flutter) |
| `toro_ar.tail_in` | grab. | 2 | 0.69–0.74 s | estéreo | toro_ar: interior tail (real blast x room IR) |
| `toro_ar.tail_plaza` | grab. | 2 | 2.69–2.71 s | estéreo | toro_ar: open-square tail (plaza IR + real open-air decay) |
| `trueno_sg.far` | grab. | 4 | 2.45–2.66 s | estéreo | trueno_sg: real mid-distance shot (distance layer) — alias `trueno_far` |
| `trueno_sg.fire` | grab. | 7 | 0.57–0.58 s | estéreo | trueno_sg: real near shot + sub/mechanism sweeteners — alias `trueno_fire` |
| `trueno_sg.tail` | grab. | 2 | 2.66–2.72 s | estéreo | trueno_sg: narrow-street tail (real blast x facade/flutter IR) — alias `shotgun_tail` |
| `trueno_sg.tail_cal` | grab. | 2 | 1.55–1.64 s | estéreo | trueno_sg: lime-washed village alley tail (Albanchez: short, bright flutter) |
| `trueno_sg.tail_in` | grab. | 2 | 0.80–0.85 s | estéreo | trueno_sg: interior tail (real blast x room IR) |
| `trueno_sg.tail_plaza` | grab. | 2 | 3.22–3.31 s | estéreo | trueno_sg: open-square tail (plaza IR + real open-air decay) |

### Mecánica de armas, casquillos, granada, cuchillo (`public/assets/audio/mechanics/`)

| nombre | origen | var. | duración | canales | descripción / alias |
|---|---|---|---|---|---|
| `bravo_pistol.mag_in` | grab. | 4 | 0.27–0.38 s | mono | magazine in + seat (recorded) — alias `pistol_mag_in` |
| `bravo_pistol.mag_out` | grab. | 3 | 0.32 s | mono | magazine out (recorded button + slide) — alias `pistol_mag_out` |
| `bravo_pistol.slide` | grab. | 3 | 0.15–0.19 s | mono | slide release (recorded) — alias `pistol_slide` |
| `casing.pistol` | grab. | 4 | 0.67–0.90 s | mono | real pistol brass falling on concrete |
| `casing.rifle` | grab. | 4 | 0.72–0.92 s | mono | real rifle brass falling on concrete |
| `casing.shell` | sint. | 3 | 0.32–0.37 s | mono | 12ga hull |
| `casing.sniper` | grab. | 3 | 0.75–0.97 s | mono | real sniper brass falling on concrete |
| `casing.tink_pistol` | grab. | 6 | 0.10–0.17 s | mono | single brass bounce (hard) |
| `casing.tink_pistol_metal` | grab. | 3 | 0.11–0.13 s | mono | single brass bounce (metal) |
| `casing.tink_pistol_soft` | grab. | 3 | 0.10–0.11 s | mono | single brass bounce (soft) |
| `casing.tink_pistol_wood` | grab. | 3 | 0.10–0.12 s | mono | single brass bounce (wood) |
| `casing.tink_rifle` | grab. | 6 | 0.16–0.24 s | mono | single brass bounce (hard) |
| `casing.tink_rifle_metal` | grab. | 3 | 0.17–0.26 s | mono | single brass bounce (metal) |
| `casing.tink_rifle_soft` | grab. | 3 | 0.10–0.17 s | mono | single brass bounce (soft) |
| `casing.tink_rifle_wood` | grab. | 3 | 0.16–0.24 s | mono | single brass bounce (wood) |
| `casing.tink_shell` | sint. | 3 | 0.07–0.08 s | mono | single shotgun hull bounce |
| `chispa_smg.bolt` | grab. | 2 | 0.47–0.47 s | mono |  — alias `smg_bolt` |
| `chispa_smg.mag_in` | grab. | 4 | 0.27–0.41 s | mono | magazine in + seat (recorded) — alias `smg_mag_in` |
| `chispa_smg.mag_out` | grab. | 3 | 0.32–0.33 s | mono | magazine out (recorded button + slide) — alias `smg_mag_out` |
| `grenade.bounce` | grab. | 4 | 0.13–0.45 s | mono |  — alias `grenade_bounce` |
| `grenade.pin` | grab. | 2 | 0.38–0.41 s | mono |  — alias `grenade_pin` |
| `grenade.throw` | grab. | 2 | 0.44–0.67 s | mono |  — alias `grenade_throw` |
| `halcon_sr.bolt` | grab. | 2 | 0.75–0.77 s | mono | bolt cycle after a shot (recorded clicks/strokes), anim-aligned — alias `sr_bolt` |
| `halcon_sr.bolt_close` | grab. | 1 | 0.31 s | mono | bolt forward + lock |
| `halcon_sr.bolt_open` | grab. | 1 | 0.31 s | mono | bolt lift + pull back |
| `halcon_sr.mag_in` | grab. | 4 | 0.27–0.46 s | mono | magazine in + seat (recorded) — alias `sr_mag_in` |
| `halcon_sr.mag_out` | grab. | 3 | 0.35–0.37 s | mono | magazine out (recorded button + slide) — alias `sr_mag_out` |
| `melee.hit` | grab. | 3 | 0.25–0.26 s | mono |  — alias `knife_hit` |
| `melee.hit_world` | grab. | 3 | 0.24–0.24 s | mono |  — alias `knife_hit_world` |
| `melee.swing` | grab. | 3 | 0.27 s | mono |  — alias `knife_swing` |
| `toro_ar.bolt` | grab. | 2 | 0.50–0.52 s | mono | charging handle (recorded rack, pitched) — alias `ar_bolt` |
| `toro_ar.mag_in` | grab. | 4 | 0.27–0.44 s | mono | magazine in + seat (recorded) — alias `ar_mag_in` |
| `toro_ar.mag_out` | grab. | 3 | 0.34–0.35 s | mono | magazine out (recorded button + slide) — alias `ar_mag_out` |
| `trueno_sg.pump` | grab. | 3 | 0.46–0.48 s | mono | pump back+forward (recorded), anim-aligned — alias `sg_pump` |
| `trueno_sg.shell_in` | grab. | 4 | 0.29–0.64 s | mono |  — alias `sg_shell_in` |
| `wpn.ads_in` | sint. | 3 | 0.20–0.24 s | mono |  — alias `ads_in` |
| `wpn.ads_out` | sint. | 3 | 0.20–0.26 s | mono |  — alias `ads_out` |
| `wpn.draw_knife` | grab. | 3 | 0.34–0.44 s | mono | knife out of its sheath (recorded) — alias `draw_knife` |
| `wpn.draw_pistol` | sint. | 2 | 0.24–0.27 s | mono |  — alias `draw_pistol` |
| `wpn.draw_rifle` | sint. | 3 | 0.46–0.47 s | mono | weapon switch / raise (cloth + metal) — alias `draw_rifle`, `wpn.switch` |
| `wpn.dryfire` | grab. | 2 | 0.11–0.15 s | mono |  — alias `dryfire_rifle` |
| `wpn.dryfire_pistol` | grab. | 2 | 0.09–0.13 s | mono |  — alias `dryfire_pistol` |
| `wpn.exhale` | sint. | 1 | 0.72 s | mono | release held breath |
| `wpn.firemode` | grab. | 2 | 0.13–0.17 s | mono |  — alias `firemode` |
| `wpn.hold_breath` | sint. | 1 | 0.44 s | mono |  — alias `hold_breath` |
| `wpn.holster` | sint. | 2 | 0.39–0.40 s | mono |  — alias `holster` |
| `wpn.inspect` | grab. | 2 | 1.64 s | mono | weapon inspection foley — alias `inspect` |
| `wpn.scope_in` | sint. | 2 | 0.21–0.22 s | mono |  — alias `scope_in` |

### Movimiento (`public/assets/audio/footsteps/`)

| nombre | origen | var. | duración | canales | descripción / alias |
|---|---|---|---|---|---|
| `foot.asphalt.sprint` | grab. | 6 | 0.15–0.17 s | mono | recorded step on asphalt (run) |
| `foot.asphalt.walk` | grab. | 6 | 0.16–0.31 s | mono | recorded step on asphalt (walk) |
| `foot.caucho.sprint` | grab. | 6 | 0.20–0.20 s | mono | Footstep on poured rubber (sprint) |
| `foot.caucho.walk` | grab. | 6 | 0.28–0.35 s | mono | Footstep on poured rubber (walk) |
| `foot.cobble.sprint` | grab. | 6 | 0.12–0.18 s | mono | recorded step on cobble (run) |
| `foot.cobble.walk` | grab. | 6 | 0.14–0.31 s | mono | recorded step on cobble (walk) |
| `foot.concrete.sprint` | grab. | 6 | 0.17–0.18 s | mono | recorded step on concrete (run) |
| `foot.concrete.walk` | grab. | 6 | 0.25–0.31 s | mono | recorded step on concrete (walk) |
| `foot.dirt.sprint` | grab. | 6 | 0.14–0.18 s | mono | recorded step on dirt (run) |
| `foot.dirt.walk` | grab. | 6 | 0.16–0.30 s | mono | recorded step on dirt (walk) |
| `foot.glass.sprint` | grab. | 6 | 0.20 s | mono | recorded step on glass (run) |
| `foot.glass.walk` | grab. | 6 | 0.26–0.32 s | mono | recorded step on glass (walk) |
| `foot.grass.sprint` | grab. | 6 | 0.10–0.18 s | mono | recorded step on grass (run) |
| `foot.grass.walk` | grab. | 6 | 0.11–0.26 s | mono | recorded step on grass (walk) |
| `foot.gravel.sprint` | grab. | 6 | 0.10–0.17 s | mono | recorded step on gravel (run) |
| `foot.gravel.walk` | grab. | 6 | 0.13–0.31 s | mono | recorded step on gravel (walk) |
| `foot.jump` | sint. | 2 | 0.38 s | mono | jump push-off + gear |
| `foot.land` | grab. | 3 | 0.36–0.39 s | mono | recorded two-feet landing |
| `foot.land_heavy` | grab. | 2 | 0.41–0.45 s | mono | recorded hard landing (pitched) |
| `foot.mantle` | sint. | 3 | 0.36–0.41 s | mono | vault onto a low ledge: gloved hand slaps on stone + gear/cloth rustle + boot scuff |
| `foot.mantle_high` | sint. | 2 | 0.37–0.41 s | mono | climb a high ledge (> 1.1 m): hand slaps + gear + soft effort exhale |
| `foot.metal.sprint` | grab. | 6 | 0.37–0.42 s | mono | recorded step on metal (run) |
| `foot.metal.walk` | grab. | 6 | 0.36–0.36 s | mono | recorded step on metal (walk) |
| `foot.mojado` | sint. | 5 | 0.18–0.21 s | mono | Wet sole, layered over any footstep |
| `foot.picon.sprint` | grab. | 6 | 0.15–0.21 s | mono | Footstep on volcanic gravel (sprint) |
| `foot.picon.walk` | grab. | 6 | 0.17–0.26 s | mono | Footstep on volcanic gravel (walk) |
| `foot.slide` | sint. | 2 | 0.91–0.98 s | mono | sprint slide on concrete |
| `foot.tile.sprint` | grab. | 6 | 0.09–0.18 s | mono | recorded step on tile (run) |
| `foot.tile.walk` | grab. | 6 | 0.26–0.31 s | mono | recorded step on tile (walk) |
| `foot.water.sprint` | grab. | 6 | 0.09–0.18 s | mono | recorded step on water (run) |
| `foot.water.walk` | grab. | 6 | 0.22–0.30 s | mono | recorded step on water (walk) |
| `foot.wood.sprint` | grab. | 6 | 0.15–0.17 s | mono | recorded step on wood (run) |
| `foot.wood.walk` | grab. | 6 | 0.11–0.30 s | mono | recorded step on wood (walk) |

### Impactos y balas (`public/assets/audio/impacts/`)

| nombre | origen | var. | duración | canales | descripción / alias |
|---|---|---|---|---|---|
| `bullet.crack` | grab. | 4 | 0.07–0.10 s | mono | supersonic crack-by (real whip crack + N-wave) |
| `bullet.ricochet` | grab. | 4 | 0.57–0.69 s | mono | ricochet (real metal ping + whine) |
| `bullet.whizz` | grab. | 4 | 0.32 s | mono | subsonic pass-by (recorded swish, sped up) |
| `impact.brick` | grab. | 6 | 0.48–0.52 s | mono | bullet impact on brick (recorded material + synthetic snap) |
| `impact.caucho` | grab. | 4 | 0.23–0.31 s | mono | Bullet into poured rubber |
| `impact.chapa` | grab. | 5 | 0.59–0.68 s | mono | Bullet into large hollow sheet metal |
| `impact.concrete` | grab. | 6 | 0.33–0.42 s | mono | bullet impact on concrete (recorded material + synthetic snap) |
| `impact.dirt` | grab. | 6 | 0.37–0.42 s | mono | bullet impact on dirt (recorded material + synthetic snap) |
| `impact.fabric` | grab. | 6 | 0.14–0.16 s | mono | bullet impact on fabric (recorded material + synthetic snap) |
| `impact.flesh` | grab. | 6 | 0.32–0.36 s | mono | bullet impact on flesh (recorded material + synthetic snap) |
| `impact.glass` | grab. | 6 | 0.58–0.94 s | mono | bullet impact on glass (recorded material + synthetic snap) |
| `impact.grass` | grab. | 6 | 0.22–0.28 s | mono | bullet impact on grass (recorded material + synthetic snap) |
| `impact.metal` | grab. | 6 | 0.17–0.50 s | mono | bullet impact on metal (recorded material + synthetic snap) |
| `impact.picon` | grab. | 4 | 0.57–0.57 s | mono | Bullet into volcanic gravel |
| `impact.plaster` | grab. | 6 | 0.29–0.33 s | mono | bullet impact on plaster (recorded material + synthetic snap) |
| `impact.tile` | grab. | 6 | 0.26–0.28 s | mono | bullet impact on tile (recorded material + synthetic snap) |
| `impact.water` | grab. | 6 | 0.67–0.80 s | mono | bullet impact on water (recorded material + synthetic snap) |
| `impact.wood` | grab. | 6 | 0.39–0.43 s | mono | bullet impact on wood (recorded material + synthetic snap) |

### Explosiones y rachas (`public/assets/audio/explosions/`)

| nombre | origen | var. | duración | canales | descripción / alias |
|---|---|---|---|---|---|
| `explosion.big` | grab. | 2 | 4.60 s | estéreo | big blast, close — alias `explosion_mortar` |
| `explosion.big_far` | grab. | 2 | 5.16–5.27 s | estéreo | big blast, distant |
| `explosion.close` | grab. | 3 | 3.39–3.40 s | estéreo | frag grenade, close (real boom + crack + debris over the synthetic blast) — alias `explosion_frag` |
| `explosion.debris` | grab. | 2 | 2.11–2.26 s | mono | falling stones after a blast (recorded) |
| `explosion.far` | grab. | 3 | 4.25–4.30 s | estéreo | distant blast (real 150-250 m booms) |
| `ks.incoming` | sint. | 3 | 1.40 s | mono | falling shell whistle (1.4 s, ends at impact) |

### Interfaz, feedback y rachas (`public/assets/audio/ui/`)

| nombre | origen | var. | duración | canales | descripción / alias |
|---|---|---|---|---|---|
| `ks.alarm` | sint. | 1 | 4.35 s | estéreo | enemy artillery warning siren |
| `ks.radar_loop` | sint. | 1 | 2.40 s (bucle) | mono | radar active sweep/ping loop |
| `ks.radio` | sint. | 1 | 0.82 s | mono | friendly killstreak activation (radio) |
| `ks.warning` | sint. | 1 | 0.45 s | mono | enemy radar warning beeps |
| `ui.back` | sint. | 1 | 0.14 s | mono | menu back |
| `ui.click` | sint. | 2 | 0.08–0.09 s | mono | menu click |
| `ui.close` | sint. | 1 | 0.30 s | mono | panel close |
| `ui.confirm` | sint. | 1 | 0.29 s | mono | confirm / play |
| `ui.countdown` | sint. | 1 | 0.18 s | mono | last-10-seconds tick |
| `ui.countdown_final` | sint. | 1 | 0.18 s | mono | last-3-seconds tick |
| `ui.error` | sint. | 1 | 0.26 s | mono | not allowed |
| `ui.headshot` | sint. | 2 | 0.41–0.45 s | mono | headshot 'tink' |
| `ui.hitmarker` | sint. | 3 | 0.04–0.04 s | mono | hit confirm tick |
| `ui.hover` | sint. | 2 | 0.04–0.04 s | mono | button hover |
| `ui.kill` | sint. | 2 | 0.38 s | mono | kill confirm |
| `ui.kill_headshot` | sint. | 1 | 0.60 s | mono | headshot kill confirm |
| `ui.open` | sint. | 1 | 0.32 s | mono | panel open |
| `ui.slider` | sint. | 1 | 0.04 s | mono | slider step |
| `ui.toggle` | sint. | 1 | 0.06 s | mono | checkbox toggle |

### Jugador (`public/assets/audio/player/`)

| nombre | origen | var. | duración | canales | descripción / alias |
|---|---|---|---|---|---|
| `player.breath_low` | sint. | 1 | 3.20 s (bucle) | mono | low-health breathing loop |
| `player.death` | sint. | 1 | 2.46 s | estéreo | player death |
| `player.heartbeat` | sint. | 1 | 1.50 s (bucle) | mono | low-health heartbeat loop |
| `player.hurt` | sint. | 4 | 0.17–0.23 s | mono | player takes damage (thud + breath) |
| `player.respawn` | sint. | 1 | 1.49 s | estéreo | deploy / respawn |
| `player.tinnitus` | sint. | 1 | 4.00 s | estéreo | ear ringing after close blast |

### Música (`public/assets/audio/music/`)

| nombre | origen | var. | duración | canales | descripción / alias |
|---|---|---|---|---|---|
| `ks.earned` | sint. | 1 | 2.20 s | estéreo | killstreak earned reward cue |
| `music.menu` | sint. | 1 | 38.40 s (bucle) | estéreo | original menu theme loop (38.4 s, 100 BPM, Andalusian cadence, guitar + taiko + palmas) |
| `stinger.lose` | sint. | 1 | 5.50 s | estéreo | match lost stinger |
| `stinger.match_start` | sint. | 1 | 4.47 s | estéreo | match start stinger |
| `stinger.win` | sint. | 1 | 5.50 s | estéreo | match won stinger (A major resolve) |

### Ambiente (`public/assets/audio/ambience/`)

| nombre | origen | var. | duración | canales | descripción / alias |
|---|---|---|---|---|---|
| `amb.ac_unit` | sint. | 1 | 8.00 s (bucle) | mono | air-conditioner fan/compressor (positional, 8 s loop) |
| `amb.alb.cicadas` | grab. | 1 | 40.00 s (bucle) | estéreo | Albanchez: cicadas (40 s loop) |
| `amb.alb.country` | grab. | 1 | 50.00 s (bucle) | estéreo | Albanchez: countryside, crickets, birds (50 s loop) |
| `amb.alb.fountain` | grab. | 1 | 20.00 s (bucle) | mono | Albanchez: spout of a village water trough (positional, 20 s loop) — alias `amb.pilar` |
| `amb.alb.swallows` | grab. | 1 | 40.00 s (bucle) | estéreo | Albanchez: swallows and blackbirds (40 s loop) |
| `amb.alb.wind` | grab. | 1 | 45.00 s (bucle) | estéreo | Albanchez: soft wind in scrub (45 s loop) |
| `amb.bell` | grab. | 2 | 6.56–9.59 s | mono | church bell, distant |
| `amb.birds` | sint. | 1 | 60.00 s (bucle) | estéreo | sparrows, distant swifts and pigeons bed (60 s loop) |
| `amb.car_pass` | sint. | 2 | 5.39–6.55 s | mono | car passing in a side street |
| `amb.city` | sint. | 1 | 60.00 s (bucle) | estéreo | distant city/traffic bed, far car & moped passes, far horn/dog (60 s loop) |
| `amb.cl.chicharra` | sint. | 1 | 16.00 s (bucle) | mono | Calas: one cicada in a pine (16 s loop) |
| `amb.cl.gaviota` | sint. | 5 | 3.21–5.38 s | mono | Calas: distant gulls |
| `amb.cl.obra` | sint. | 4 | 4.30 s | mono | Calas: stopped building site: tarpaulin, scaffold tube |
| `amb.cl.ola` | sint. | 6 | 5.60 s | mono | Calas: one small wave: break at 0.5 s, run-up, backwash |
| `amb.cl.orilla` | sint. | 1 | 40.00 s (bucle) | mono | Calas: steady wash at the waterline (40 s loop) |
| `amb.dog` | grab. | 6 | 1.89–3.39 s | mono | real dog barks, distant |
| `amb.door` | sint. | 2 | 0.38 s | mono | door slam far away |
| `amb.fountain` | sint. | 1 | 16.00 s (bucle) | mono | plaza fountain water (positional, 16 s loop) |
| `amb.horn` | sint. | 2 | 0.66–0.96 s | mono | distant car horn |
| `amb.ja.cable` | sint. | 1 | 20.00 s (bucle) | mono | Barri de Jaén: overhead cable humming in the wind (20 s loop) |
| `amb.ja.canalon` | sint. | 1 | 12.00 s (bucle) | mono | Barri de Jaén: trickle inside a downpipe (12 s loop) |
| `amb.ja.chapa` | grab. | 4 | 2.86–3.06 s | mono | Barri de Jaén: container wall buckling |
| `amb.ja.cierre` | grab. | 3 | 2.23–2.96 s | mono | Barri de Jaén: shop roller shutter trembling |
| `amb.ja.coche` | sint. | 2 | 7.50–8.49 s | mono | Barri de Jaén: car on the wet road up the hill |
| `amb.ja.columpio` | sint. | 3 | 7.70–10.17 s | mono | Barri de Jaén: swing hook squeaking, 2.6 s period |
| `amb.ja.goteo` | sint. | 2 | 22.00–26.00 s (bucle) | mono | Barri de Jaén: gutter dripping into a puddle (loops) |
| `amb.ja.hojas` | grab. | 4 | 2.32–3.52 s | mono | Barri de Jaén: leaves dragged along the pavement |
| `amb.ja.lona` | grab. | 6 | 2.61–4.17 s | mono | Barri de Jaén: tarpaulin flapping, no crack |
| `amb.ja.persiana` | grab. | 4 | 1.88–2.68 s | mono | Barri de Jaén: loose window blind knocking |
| `amb.ja.pino` | grab. | 4 | 2.99–3.93 s | mono | Barri de Jaén: fallen pine creaking |
| `amb.ja.racha` | grab. | 4 | 7.60–8.93 s | estéreo | Barri de Jaén: one gust, peaks about 3 s in |
| `amb.ja.radio` | sint. | 1 | 38.00 s (bucle) | mono | Barri de Jaén: bar radio, speech cadence without words (38 s loop) |
| `amb.ja.tortola` | sint. | 3 | 7.27–11.05 s | mono | Barri de Jaén: collared dove |
| `amb.ja.viento` | grab. | 1 | 34.00 s (bucle) | estéreo | Barri de Jaén: steady wind between houses (34 s loop) |
| `amb.moped` | sint. | 2 | 5.30–6.90 s | mono | two-stroke moped passing |
| `amb.mp.autillo` | sint. | 2 | 7.00–9.88 s | mono | scops owl |
| `amb.mp.cohete` | sint. | 6 | 3.88–4.43 s | mono | distant rocket: whistle and thump |
| `amb.mp.generador` | sint. | 1 | 12.00 s (bucle) | mono | Plaza: petrol generator (12 s loop) |
| `amb.mp.gente` | sint. | 1 | 44.00 s (bucle) | mono | Plaza: distant crowd murmur, synthetic (44 s loop) |
| `amb.mp.grillos` | grab. | 1 | 48.00 s (bucle) | estéreo | Plaza: crickets at night (48 s loop) |
| `amb.mp.mar` | sint. | 1 | 54.00 s (bucle) | mono | Plaza: distant surf (54 s loop) |
| `amb.mp.orquesta` | sint. | 1 | 162.71 s (bucle) | mono | Plaza: fair PA playing an original pasodoble and cumbia (loop) |
| `amb.mp.petardo` | grab. | 8 | 2.54–2.62 s | mono | distant firecracker, no crack |
| `amb.pigeon_coo` | sint. | 3 | 1.04–1.27 s | mono | pigeon coo |
| `amb.pigeon_flap` | sint. | 2 | 1.93–1.94 s | mono | pigeon flock taking off |
| `amb.pigeons` | sint. | 1 | 24.00 s (bucle) | mono | pigeons cooing on a ledge (positional, 24 s loop) |
| `amb.rooster` | grab. | 3 | 3.17–4.29 s | mono | rooster crowing, distant |
| `amb.shutter` | sint. | 2 | 2.01–2.12 s | mono | metal roller shutter coming down |
| `amb.sparrow` | grab. | 4 | 2.60 s | mono | real sparrows chirping |
| `amb.sparrows_flee` | grab. | 1 | 3.94 s | mono | sparrow flock flying off |
| `amb.swallows` | grab. | 3 | 2.80–2.82 s | mono | real swallows (golondrinas) |
| `amb.swifts` | sint. | 4 | 3.02–3.20 s | mono | swifts screaming party flying past (vencejos) |
| `amb.tv` | sint. | 1 | 30.00 s (bucle) | mono | TV/radio murmur through a window (positional, 30 s loop) |
| `amb.wind` | sint. | 1 | 45.00 s (bucle) | estéreo | gusty warm wind + leaves (45 s loop) |

<!-- SOUNDS:END -->
