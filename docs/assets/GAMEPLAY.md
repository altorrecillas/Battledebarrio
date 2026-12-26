# GAMEPLAY — armas, efectos e interfaz

Propietario: equipo de GAMEPLAY. Código en `src/weapons/**`, `src/fx/**`, `src/ui/**`. Todo funciona igual en
WebGPU y en WebGL2 (TSL + `three/webgpu`). Textos de la interfaz en español. Nada copiado de otros juegos: nombres,
iconos, interfaz, efectos y texturas de efectos son originales (las texturas de efectos se generan por código; no
se ha descargado nada).

Capturas: `docs/renders/gameplay/` (índice al final).

---

## 1. Armas (`src/weapons/`)

| Archivo | Qué hace |
|---|---|
| `WeaponDefs.js` | Datos de todas las armas, granada (`FRAG`) y cuchillo (`KNIFE`). **Todo el ajuste fino está aquí.** |
| `WeaponSystem.js` | Sistema del motor: entrada, disparo (`combat.fire`), ADS, recarga por etapas, cambio de arma, granadas, cuchillo, mira telescópica, mantle, estado para el HUD, eventos. |
| `Viewmodel.js` | Arma y brazos en primera persona: poses (cadera/ADS/esprint/agachado/deslizamiento/inspección/pared/desenfundar/mantle), capas procedurales (inercia, balanceo, respiración, inclinación, retroceso con muelles, aterrizaje), animaciones de recarga/cerrojo/corredera con brazos IK y de cuchillo/granada con los GLB (tablas `GEAR_ANIM`). |
| `WeaponModels.js` | Carga los GLB de `public/assets/weapons/` (las 5 armas, `knife.glb` y `frag.glb`, todos con brazos horneados) y, si faltan, construye modelos procedurales detallados (los 5 + granada + cuchillo + brazos). |
| `MuzzleFlashVM` (`src/fx/MuzzleFlashVM.js`) | Fogonazo del viewmodel (estrella + llamas laterales + halo), distinto por arma. |
| `Grenades.js` | Granadas físicas (pool de 10, con el `Body` de `frag.glb` si está): cocinado, lanzamiento por encima/por debajo, rebotes, reposo tumbada, espoleta, `combat.explode`. |
| `anim.js` | Muelles, curvas (`track`, `track3`, `spline3` = Hermite «auto-clamped») y utilidades de animación (sin asignaciones). |
| `dev/AutoTest.js` | Pruebas automáticas por URL (ver §5). |
| `dev/multishot.mjs` | Capturas por guion con Chromium sin cabeza (ver §5). |

### Arsenal

| id | Nombre | Tipo | Daño | Cadencia | Cargador | Modos |
|---|---|---|---|---|---|---|
| `toro_ar` | TORO-7 | Fusil de asalto | 28 | 650 rpm | 30 (+120) | auto / semi |
| `chispa_smg` | CHISPA-9 | Subfusil | 21 | 900 rpm | 32 (+160) | auto |
| `trueno_sg` | TRUENO-12 | Escopeta de corredera | 9 × 14 perdigones | 70 rpm | 6 (+30) | corredera, recarga cartucho a cartucho |
| `halcon_sr` | HALCÓN-338 | Fusil de francotirador | 110 | 45 rpm | 5 (+25) | cerrojo, mira 4x, aguantar la respiración (Shift) |
| `bravo_pistol` | BRAVO-45 | Pistola | 34 | 400 rpm | 12 (+60) | semi, corredera bloqueada sin munición |

Granada FRAG: 2 por vida, espoleta 3,5 s cocinable, radio 7,5 m (letal 2,2 m), daño máx. 150.
Cuchillo (V): 100 de daño, estocada de 2,6 m.

**Perillas de ajuste** (en cada arma de `WeaponDefs.js`): `damage`, `falloffStart/End`, `minDamage`,
multiplicadores por zona; `rpm`, `fireModes`; dispersión (`spread`: `hip`, `ads`, `move`, `air`, `slide`, `perShot`, `perShotAds`, `recovery`, `recoveryDelay`);
retroceso (`recoil`: `pattern`, `adsMul`, `recovery`, `recoveryRate`, `recoveryDelay`, `kick` del viewmodel); `ads` (`time`, `fovMul`, `vmFovMul`,
`eyeOffset` = distancia del ojo a la mira, `sensitivityMul`, `moveSpeedMul`); `vm` (poses `hip/sprint/crouch/slide/
inspect`, `sway`, `bob`, `breath`, `mass`); `reload` (tiempos por etapa, táctica/vacía); `mobility`;
`fx` (`muzzle`, `tracer`, `tracerEvery`, `shell`, `smoke`); `sounds`.

### Viewmodel con los GLB (brazos horneados)

Los cinco GLB traen brazos estáticos (`Arms` → `Arm_L`/`Arm_R`, sin esqueleto) y los nodos del contrato de
`docs/assets/WEAPONS.md`. `loadWeaponModel()` devuelve `source: 'glb'`, `hasArms`, los nodos y sus poses de reposo y,
con brazos horneados, `armRig` (palma = origen del nodo; codo = centroide de los vértices más alejados de la palma) y
`boltKnob` (pomo del cerrojo del HALCÓN, en espacio del `Bolt`).

- **Cadera** = pose del render FP de Blender (`tools/blender/weapons/bdb_verify.py`, `docs/renders/weapons/<id>_fp.png`)
  pasada a la convención del viewmodel: `pos = [off0, off1, −off2]`, `rot = [rot0, rot2, −rot1]` (grados, orden YXZ).
- **ADS** se alinea en el nodo `ADS` de cada GLB; `ads.eyeOffset` aleja el arma del ojo: CHISPA −6 cm, TRUENO −19 cm,
  BRAVO −28 cm, HALCÓN 0 (manda el overlay a partir de `scopeIn` 0,82). Comprobado numéricamente: la línea de mira
  del nodo `ADS` cae a menos de 0,004 NDC del centro de la pantalla en las cinco armas (`44_glb_ads_alignment`).
- **Brazos horneados:** la mano (palma) se traslada y el antebrazo gira hacia un codo que sigue a la mano (`follow`) y queda
  anclado a la pose base del arma (`anchor`): en recargas e inspección el antebrazo ya no barre la pantalla como un tubo
  rígido. En ADS el codo puede abrirse (`adsElbow`). Mientras la mano agarra el arma no gira sobre ella: dobla la muñeca
  (hasta 20°, `MUNECA`). Los gestos de los dedos y la recarga por contactos están en `WEAPONS.md` §4.2.
- **Transiciones:** fundido de 0,16 s al cambiar de acción (recarga, inspección, corredera, cerrojo…).
- **Inspección (I), dos errores arreglados:** (1) con entrada real no llegaba a verse: `_canFire()`, que se consulta
  cada frame, anulaba la inspección al frame siguiente; ahora no tiene efectos secundarios y la inspección solo la
  cancelan un disparo de verdad (`_cancelInspect()`), el ADS, el esprint, la recarga, la granada, el cuchillo o el
  cambio de arma. (2) Una inspección interrumpida dejaba `inspectW` fijo y el arma se quedaba girada.

Perillas por arma en `vm.parts` (opcionales):

| Perilla | Qué hace |
|---|---|
| `boltTravel` | recorrido del `Bolt` en +Z (cerrojo; corredera en la pistola) |
| `chTravel`, `chGrip` | recorrido de `ChargingHandle` y agarre de la mano izquierda en la recarga vacía |
| `slideStop` | pistola: en recarga vacía la corredera se suelta con el retén (golpe seco), sin llevar la mano |
| `pumpTravel`, `boltWithPump` | recorrido de `Pump`; el `Bolt` acompaña a la bomba |
| `shellPose`, `shellGrip` | escopeta: pose del arma al cargar y agarre del cartucho `Shell` de la cartuchera |
| `boltLift`, `boltPose`, `knobGrip` | cerrojo: giro (°), pose del arma durante el ciclo y agarre del pomo (con `Arm_R_Bolt`, el del puño) |
| `knobGripOpen` | agarre de la mano abierta al acercarse al pomo; pasa a `knobGrip` mientras sube la palanca |
| `inspectK` | escala de los giros de la inspección (armas largas: menos) |
| `adsElbow` | `{ Arm_L: [x, y, z], Arm_R: […] }`: desplazamiento del codo en ADS (m, espacio del arma) |
| `Arm_L`, `Arm_R` | `{ follow, anchor }` por brazo (por defecto `elbowFollow` 0,45 y `elbowAnchor` 0,55) |

### Cuchillo, granada y puño del cerrojo (entregas finales de armas)

`docs/assets/WEAPONS.md` §4.1, §9.1 y §9.2. `vm.loadGear(engine)` carga `knife.glb` y `frag.glb` (`loadGearModel`) una
sola vez dentro del `await` de `equip()`, así que el precalentamiento de `main.js` ya compila `M_knife` y `M_frag`
(recuento de programas igual antes y después de usar cuchillo y granada: 87 → 87). Si falta un GLB se usan los rigs
procedurales de antes.

- **HALCÓN, `Arm_R_Bolt`:** se oculta al cargar (antes se veían dos manos derechas). En el ciclo de cerrojo y en la
  recarga vacía, con la palanca casi arriba (lift ≥ 0,7) y la mano en el pomo, el puño sustituye a `Arm_R` con su misma
  transformación (`_poseArm('Arm_R', handR)`). Para que no salte 5,7 cm, el agarre pasa de `knobGripOpen`
  [0,035, −0,05, −0,01] (mano abierta) a `knobGrip` [0,0166, −0,01, 0,0257] (puño) mientras sube la palanca.
- **Giro alrededor del codo:** cuchillo y granada se animan como antebrazos: cada mano (origen = palma) gira alrededor
  del codo horneado (`armRig`, final de la manga). Las tablas `GEAR_ANIM` de `Viewmodel.js` guardan, por clave,
  `E` = desplazamiento del codo respecto a la cadera (m, ejes de cámara) y `R` = giro alrededor del codo (°, pitch/yaw/roll,
  YXZ). Se diseñaron con la palma P y el giro R deseados: `codo = P + q·e` y `dE = codo − (cadera + q_cadera·e)`, con
  `q = euler(R)·q_cadera`. Interpolación `spline3`: Hermite con tangentes de Catmull-Rom «auto-clamped» (sin frenar en
  las claves de un barrido, sin pasarse en extremos ni pausas).
- **Cuchillo COLMILLO** (`KNIFE.vm.hip` = pose sugerida [0,115, −0,11, −0,24]): entra por abajo a la derecha, se arma
  arriba a la derecha (0,085 s), tajo en diagonal de derecha a izquierda con la punta cruzando la mira en el golpe
  (0,17 s, punta en NDC (−0,14, 0,06)) y sale por abajo a la izquierda; el arma vuelve a 0,46–0,62 s. Sin estela (como
  en los shooters militares actuales). `_knifeHit()` lanza primero el rayo por la pantalla de `Blade → Tip`
  (`vm.knifeTipNDC`): el impacto en la pared sale donde se ve la punta (comprobado: impacto (−0,09, 0,03) = punta).
- **Granada PIÑA-5** (`FRAG.vm.hip` = [0,13, −0,10, −0,28], rot [12, 0, 0]), a dos manos. La izquierda (`Arm_L`,
  `LeftHand` y `Pin` con su `Ring`) va en un grupo aparte; las dos manos cuelgan de un grupo común para la entrada y la
  salida.
  - *pin* (`FRAG.pinTime` 0,28 s): el arma baja mientras suben las dos manos; el índice izquierdo tira de la anilla por
    −X (0,014 m) en `FRAG.pinPullAt` = 0,14 s, la derecha aguanta el tirón y el pasador se va con la izquierda.
    El evento `grenade:pin` (sonido) sale en ese instante, no al pulsar.
  - *cook*: granada un poco levantada a la derecha, la izquierda delante con el pasador en el índice; respira.
  - *throw* (0,32 s): armado por encima del hombro (granada en la esquina superior derecha), arco por arriba y suelta
    a 0,6 (= `throwTime`·0,6, mismo frame que `grenade:throw`): el cuerpo desaparece del viewmodel, la palanca gira
    sobre su +Z y sale despedida (velocidad, gravedad y giro, 0,7 s) y la mano acompaña abajo a la izquierda; la
    izquierda apunta adelante y baja.
  - El proyectil nace donde se ve la granada: `vm.grenadeNDC()` y se proyecta a 0,45 m por la cámara del mundo
    (comprobado: NDC del proyectil (0,10, 0,25) = NDC de la granada del viewmodel). Si explota en la mano, la salida
    arranca desde la pose de cook (`action.inHand`).
- **TRUENO-12, `adsElbow`** (sustituido el 25-dic-2026: ahora solo `Arm_L` [0, −0,12, 0], porque la mano derecha ya no gira
  sobre la culata)**:** con el antebrazo derecho nuevo (más vertical) se probaron [0,08, −0,25, 0,05] (actual),
  [0,085, −0,2, 0,08], [0,09, −0,16, 0,11] (encuadre anterior) y sin `adsElbow` (`54_trueno_ads_elbow`). Se queda el
  actual: es el que más despeja el cuarto inferior derecho y la mano sigue leyéndose natural (muñeca hacia abajo);
  la mira sigue a < 0,004 NDC del centro.

### API

```js
import { WeaponSystem, createWeaponSystem } from './weapons/WeaponSystem.js';
const ws = new WeaponSystem({ engine, player, combat, bus });   // o await createWeaponSystem({...})
engine.addSystem(ws);                                           // prioridad propia; update(dt)
await ws.equip({ primary: 'toro_ar', secondary: 'bravo_pistol', grenades: 2 });
ws.state   // { weaponId, name, type, slot, ammo, magSize, reserve, fireMode, reloading, reloadProgress, ads, scoped,
           //   grenades, spread, spreadDeg, sprint, mantle, crosshair, lowAmmo, noAmmo, cooking, knife, holdingBreath, … }
ws.dispose();
```

Lee de `player`: `alive, yaw, pitch, velocity, onGround, sprinting, crouched, sliding, mantling, state, team`.
Escribe en `player`: `adsFactor`, `sprintBlocked`, `speedMultiplier`.
Escucha: `player:spawn`, `player:death`, `player:damaged` (sacudida), `land`, `player:jump`, `player:mantle`,
`match:start`, `match:end`.
Emite: `weapon:*`, `grenade:*`, `impact` (cuchillo), `fx:shell`, `explosion` (ver `docs/requests/gameplay.md` §Audio).

Comportamiento: muerto o partida terminada → viewmodel oculto y FOV restablecido una sola vez (la cámara de muerte
controla el FOV); granadas y efectos siguen simulándose. Mantle → arma abajo-derecha ~25°, sin disparo/ADS/granada/
cuchillo, mira desvanecida, vuelta suave.

---

## 2. Efectos (`src/fx/`)

| Archivo | Qué hace |
|---|---|
| `FXSystem.js` | Orquesta todo; escucha `impact`, `hit`, `weapon:fire` (bots), `explosion`, `engine:quality`. |
| `Particles.js` | Partículas en pool fijo, quads instanciados orientados a cámara, 1 draw call por mezcla (aditiva / alfa ordenada). Modos: brillo, chispa estirada, fogonazo, llama lateral, bola de fuego, anillo; bocanada de humo/polvo iluminada, gota, estela. |
| `Beams.js` | Trazadoras: segmento orientado a cámara, ancho 2–3 cm con mínimo y **máximo** en píxeles (≤ 3,2 px), aditivo; raya corta que recorre la trayectoria a velocidad de bala. 1 draw call. |
| `Decals.js` | Agujeros de bala y quemaduras: quads orientados a la normal (2,5–4 mm de separación), buffer circular, PBR con mapa de normales, 1 draw call. |
| `Debris.js` | Trozos físicos instanciados (piedra, astillas, cristal, casquillos de viewmodel y de mundo) con rebote y reposo. |
| `LightPool.js` | Luces puntuales de fogonazo/explosión siempre presentes (intensidad 0 en reposo → sin recompilar). |
| `FXTextures.js` | Atlas generados por código (DataTexture, sin premultiplicar): humo con densidad/iluminación, fogonazos, decals con normales. |
| `fxMRT.js` | Protege normal/velocidad del pase del mundo de los efectos transparentes (ver abajo). |
| `noise.js` | Ruido para las texturas. |

Superficies (`SURF` en `FXSystem.js`): concrete, plaster, brick, tile, asphalt, stone, metal (chispas + abolladura
rasante), wood (astillas), glass (esquirlas + destellos), dirt, grass, water (salpicadura, sin decal), fabric,
plastic; `flesh` → solo una bocanada rojo oscuro pequeña y gotas, nunca decal.

Reglas importantes:
- **Sin basura por frame:** plantillas reutilizables, arrays tipados, sin `new` en caliente.
- **Decals solo en geometría visible del mundo:** nunca en personajes; tampoco en proxies de colisión sin malla
  visible (`object` nulo o fuera de la escena). `userData.decals = true/false` en el objeto de colisión lo fuerza.
- **Polvo de impacto:** se abre y desaparece en 0,4–0,8 s, borde radial suave, y en sombra se tiñe con la luz
  ambiente (un rayo hacia el sol por impacto) para no verse como "piedras grises".
- **Trazadoras:** jugador 1 de cada 3 balas (escopeta: 3 perdigones; francotirador: siempre, con estela de vapor);
  bots ~1 de cada 3 (escopeta 1/2, francotirador siempre); si la bala viene hacia la cámara la raya se corta 2,5 m
  antes. Presets en `TRACER_PRESETS` (`speed`, `length`, `width`, color HDR, `minPx`); ancho máximo `beams.uMaxPx`.
- **MRT / AO / TRAA (`fxMRT.js`):** los materiales de efectos emiten `vec4(0)` en `normal`/`velocity`/`diffuseColor`
  y el MRT del pase usa la mezcla del material en esos destinos → los efectos solo contribuyen al color. Antes,
  cada quad transparente pisaba la normal del suelo/pared y el GTAO pintaba cuadrados oscuros con ruido
  (`docs/renders/gameplay/31_fx_ground_before_fix.png` frente a `30_fx_ground_dust_ao_fixed.png`).
- Capacidades: partículas aditivas 1600, alfa 1400, trazadoras 128, decals `preset.decals` (48/96/…) con vida 60 s;
  la cantidad de partículas escala con `preset.particles`.

API útil: `fx.impact(point, normal, surface, dir, power, decal)`, `fx.fleshHit(point, dir, headshot, mul)`,
`fx.explosion(position, opts)`, `fx.tracer(from, to, preset)`, `fx.muzzleWorld(origin, dir, preset)`,
`fx.playerMuzzle(...)`, `fx.ejectShell(type, pos, vel, quat)`.

---

## 3. Interfaz (`src/ui/`)

Capa HTML/CSS sobre el canvas (`#ui-root`), estilos en `styles.css` (variables `--bdb-*`: colores de equipo,
tinta, acento oro, tipografías Barlow Condensed / Teko).

| Archivo | Qué hace |
|---|---|
| `MainMenu.js` | Portada (título, operación, navegación), **Jugar** (modos Duelo por equipos / Todos contra todos / Práctica, miniatura del mapa generada de la geometría, resumen del equipo, Desplegar), **Armamento** (selección con barras de estadísticas; se guarda en `localStorage 'bdb.loadout.v1'`), **Ajustes**, **Créditos** (incluye recursos CC0), **Salir**. `onPlay(cb({mode, loadout}))`, `onSettingsChange(cb)`. |
| `PauseMenu.js` | Continuar, Ajustes, Controles, Salir al menú (con confirmación). `onResume`, `onQuit`, `onSettingsChange`. |
| `SettingsPanel.js` | Pestañas Juego / Gráficos / Audio / Controles. Emite **ajustes parciales** (solo lo cambiado). |
| `HUD.js` | Mira dinámica (abertura = dispersión real, anillo de escopeta, roja sobre enemigo, azul sobre compañero), anillo de recarga, avisos, marcador de impacto (normal/baja/cabeza), indicadores de daño direccionales, aviso de granada y de bombardeo cercano, marcador superior (equipos / libre / práctica, tiempo urgente), minimapa, registro de bajas, +puntos, tarjetas de racha (propia, aliada, enemiga), salud con retardo y segmentos, panel de arma (icono, modo, munición, reserva, granadas, cuchillo, rachas listas, barra de racha), pantalla de muerte (asesino, arma, a la cabeza, reaparición), fin de partida (VICTORIA/DERROTA/EMPATE, clasificación, cuenta atrás). |
| `hud/TeamMarks.js`, `hud/Follaje.js` | Marca de los compañeros que se ven: punta azul y nombre, en un lienzo. Nunca sobre enemigos ni a través de paredes, toldos (`world.telas`) o planta cerrada. Ajuste «Nombres de los compañeros» (`teamNames`) |
| `hud/Minimap.js` | Planta del mapa (imagen del mundo o generada de las mallas), rotación con la cámara, aliados, enemigos con el CHIVATO o al disparar (pings), barrido de radar, cono de visión. |
| `hud/KillFeed.js`, `hud/Scoreboard.js` | Registro de bajas (5 entradas) y tabla (Tab). |
| `icons.js` | Iconos SVG originales (armas, granada, explosión, radar, cabeza, calavera, caída, mortero, bombardeo). |

API exigida por `main.js` (ya cableada): `new MainMenu({engine,bus,settings})`, `show/hide`, `onPlay`,
`onSettingsChange`; `new HUD({engine,bus,player,weapons,match,world})`, `update(dt)`, `show/hide/dispose`;
`new PauseMenu({engine,bus,settings})`, `show/hide`, `onResume`, `onQuit`, `onSettingsChange`.
Sonidos de interfaz vía `bus.emit('ui:sound', { id })` (`hover`, `click`, `tab`, `confirm`, `equip`).

---

## 4. Integración en `src/main.js`

Ya está integrado (carga opcional de `./weapons/WeaponSystem.js`, `./ui/MainMenu.js`, `./ui/HUD.js`,
`./ui/PauseMenu.js`). Lo que `main.js` debe mantener:
1. Crear `WeaponSystem` **antes** de `engine.prewarm()` y `await ws.equip(loadout)`; `engine.addSystem(ws)`.
2. HUD como sistema `{ priority: 100, runWhenPaused: true, update: (dt) => hud.update(dt) }`.
3. `applySettings(partial)`: `Object.assign` + guardar + aplicar calidad/FOV/volúmenes (ver petición 2 sobre la
   comparación de calidad).
4. Pausa: `pauseMenu.show()` al perder el pointer lock; `onResume` → `resume()`; `onQuit` → `quitToMenu()`.

---

## 5. Pruebas

- **Parámetros de URL:** `dev=1` (salta el menú, expone `window.__BDB_WEAPONS`), `nobots=1`, `mode=tdm|ffa|practice`,
  `weapon=<id primaria>`, `quality=low|medium|high|ultra`, `fps=1`.
  AutoTest (`src/weapons/dev/AutoTest.js`): `autofire=1|hold|burst|tap`, `firefor`, `tapint`, `ads=T`, `wreload=T`,
  `nade=T&cook=S`, `knife=T`, `inspect=T`, `switch=T`, `slot2=1`, `jump=T`, `breath=T`, `move=1`, `sprint=1`,
  `crouch=1`, `strafe=1`, `turn=°/s`, `freeze=T`, `freezeOnShot=N&freezeDelay=S`, `slowmo=0.25`,
  `keys=KeyR@2:0.1,Mouse0@3:1`.
- **Capturas por guion:** `node src/weapons/dev/multishot.mjs --url "http://127.0.0.1:5176/?dev=1&nobots=1&quality=high" --plan plan.json`
  con `plan.json = [{ "eval": "<js>", "wait": ms } | { "name": "salida.png", "wait": ms }, …]` (el `eval` admite
  promesas). Útil: `__BDB_ENGINE.time.scale = 1e-4` congela, `__BDB_WEAPONS.input.simulate('Mouse0', true)`.
- `multishot.mjs` neutraliza el HMR de Vite: si otro agente guarda un archivo, la página ya no se recarga a mitad de
  guion.
- **Ayudas de prueba del cuchillo y la granada:** `__BDB_WEAPONS.vm.knifeTipNDC(v)` y `vm.grenadeNDC(v)` (NDC de la
  punta y de la granada), `vm._updateSpoon(dt)` (avanza la palanca con el tiempo congelado) y
  `vm.gearAnim` (= `GEAR_ANIM`, editable en caliente).
- **Partida integrada:** `node tools/test/playtest.mjs --url "http://127.0.0.1:5176/?dev=1&fps=1&quality=high" --secs 40 --shots 4 --out docs/renders/playtest_fx`.

---

## 6. Rendimiento

Partículas 2 draw calls, trazadoras 1, decals 1, trozos/casquillos 1 por tipo; luces fijas. Sin asignaciones por
frame en disparo e impactos; el minimapa se redibuja a 40 Hz.
Un rayo de colisión extra por impacto (sol) y uno por trazadora de bot sin punto de impacto.

---

## 7. Pendiente / limitaciones

- ~~Granada en el mundo procedural~~ → resuelto por el integrador: `GrenadeSystem.setModel(Body)` (llamado en
  `WeaponSystem.equip`, antes del precalentamiento) mete en el pool una copia del `Body` de `frag.glb` (centrada en su
  caja, escala 1,15, sombras), para las granadas del jugador y de los bots. Al posarse se tumba de lado (eje largo
  paralelo al suelo, `_settleTarget`) y baja hasta apoyar en su costado. Sin `frag.glb` sigue la procedural.
  Programas de shader: 87 antes y después de lanzar, explotar y acuchillar (`docs/renders/core/grenade_world_pina5.jpg`).
- Al soltar la granada la mano derecha horneada conserva los dedos cerrados alrededor de una granada que ya no está
  durante el acompañamiento (~0,13 s, mano en movimiento rápido hacia abajo); una variante de mano abierta en
  `frag.glb` lo pulería.
- El puño del HALCÓN (`Arm_R_Bolt`) se ve grande con la palanca atrás (el pomo viene hacia el ojo con `boltPose`).
  Coincide con el render de referencia `docs/renders/weapons/halcon_sr_bolt.png`.
- El antebrazo izquierdo horizontal del HALCÓN de `docs/renders/core/weapons_glb_ingame.jpg` no se reproduce con los
  GLB y el código actuales (1600×900 y 960×540, con bots, `?weapon=halcon_sr`): sale en diagonal como en el render FP.
- El minimapa genera la planta en tiempo de ejecución (falta la imagen horneada del mundo).
- Mantle: el arma baja y gira; no hay mano izquierda apoyándose en el borde (necesitaría IK en espacio de mundo).
- Retroceso: recuperación común; se podría afinar por arma tras más pruebas con jugadores.
- Comprobado en WebGL2 (Chromium sin cabeza). WebGPU usa el mismo código (TSL); conviene una pasada visual en un
  navegador con WebGPU.

## 8. Índice de capturas (`docs/renders/gameplay/`)

`02_hip_toro` · `03_ads_toro` · `04_firing_impacts` · `05_bullet_holes` · `06_reload` · `07_knife` ·
`08_grenade_cook` · `09_explosion` · `10_hud_events` · `11_death_screen` · `12_match_end` · `13_scope_halcon` ·
`14_sniper_hip` · `15_shotgun_hip` · `16_shotgun_ads` · `17_smg_hip` · `18_smg_ads` · `19_pistol_hip` ·
`19b_pistol_ads` · `20_main_menu` · `21_menu_play` · `22_menu_loadout` · `23_menu_settings` · `24_menu_credits` ·
`25_pause_menu` · `26_pause_quit_confirm` · `30_fx_ground_dust_ao_fixed` · `31_fx_ground_before_fix`.

GLB con brazos horneados (retoque de poses, capturas con entradas reales salvo `45`):
`40_glb_chispa_before_after` · `41_glb_trueno_before_after` · `42_glb_halcon_before_after` ·
`43_glb_bravo_before_after` (arriba antes, abajo después: cadera, ADS, esprint, recarga, inspección) ·
`44_glb_ads_alignment` · `45_glb_parts_motion` (cargador, maneta, bomba, cartucho, cerrojo, corredera bloqueada) ·
`46_glb_halcon_scope_transition` · `47_glb_fire_eject_knife_nade` (fogonazo en `Muzzle`, casquillo desde `Eject`,
cuchillo y granada con el arma bajada) · `48_glb_hip_vs_blender_fp` ·
`49_glb_inspect_real_input` (inspección con la tecla I a 1,35 s y 2,25 s, disparo que la interrumpe y vuelta a la cadera).

Entregas finales de armas (cuchillo, granada, puño del cerrojo, antebrazo del TRUENO):
`50_knife_glb_sequence` (tajo con poses congeladas y, abajo, contra una puerta con entrada real: impacto en la punta) ·
`51_frag_glb_pin_cook_throw` (pin, cook, armado, suelta con la palanca despedida y acompañamiento) ·
`52_frag_real_throw_spawn` (lanzamiento real a cámara lenta: el proyectil nace donde estaba la granada del viewmodel) ·
`53_halcon_bolt_fist` (reposo con una sola mano derecha, mano abierta → puño con la palanca arriba → mano abierta, y
recarga vacía) · `54_trueno_ads_elbow` (cuatro valores de `adsElbow` en ADS).
