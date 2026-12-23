# Peticiones del equipo de GAMEPLAY (armas · efectos · interfaz)

Peticiones a otros propietarios de archivos. Nada de esto bloquea el juego: todo tiene un plan B en
`src/weapons/**`, `src/fx/**` o `src/ui/**`.

## Integración (src/main.js, src/render/**, src/core/**, index.html)

1. **MRT del pase del mundo y efectos transparentes (hecho en tiempo de ejecución; mejor en Pipeline.js).**
   En el MRT del pase del mundo, los destinos `normal` / `velocity` / `diffuseColor` se escriben SIN mezcla, así que
   cualquier quad transparente pisaba la normal y la velocidad de lo que tiene detrás: el GTAO pintaba cuadrados
   oscuros con su patrón de ruido (los "decals cuadrados" y los "triángulos oscuros" de `docs/renders/playtest/`).
   - Ahora `src/fx/fxMRT.js` hace dos cosas: los materiales de efectos emiten `vec4(0)` en esos destinos
     (`fxOnlyColor(material)`), y `protectGBuffer(engine)` pone en el MRT del pase el modo `MaterialBlending` para
     esos destinos (el backend aplica la mezcla del MRT del *pase*, no la del material). FXSystem lo llama al crearse,
     en `engine:quality` y si cambia `engine.pipeline.scenePass`.
   - **Petición:** hacerlo directamente en `Pipeline.build()` tras `mrt(targets)`:
     ```js
     const sceneMRT = mrt(targets);
     const matBlend = new THREE.BlendMode(THREE.MaterialBlending);
     for (const k of ['normal', 'velocity', 'diffuseColor']) if (targets[k]) sceneMRT.setBlendMode(k, matBlend);
     scenePass.setMRT(sceneMRT);
     ```
     Materiales opacos: sin cambios (el blending global está desactivado para ellos). Transparentes del mundo que
     emiten alfa 1 en la normal: mismo resultado que ahora.
2. **`applySettings`:** `s.quality !== e.preset?.label` compara un id (`'high'`) con una etiqueta (`'Alta'`), así que
   siempre es distinto. Comparar con el id anterior: `const prevQ = this.settings.quality;` antes del
   `Object.assign` y `if (s.quality && s.quality !== prevQ) e.setQuality(s.quality)`.
3. **`#click-to-play` (z-index 40) queda por encima de `#ui-root` (10).** Si se abre la pausa sin pointer lock
   (Esc del navegador), el velo de "clic para jugar" atenúa el menú de pausa. Ocultarlo mientras `state === 'paused'`.
4. **`#dev-error`** tapa el bloque de salud del HUD en modo dev (abajo a la izquierda). Moverlo arriba al centro o
   darle un botón de cerrar.
5. **FOV de la cámara de muerte:** ya está. WeaponSystem restablece el FOV una sola vez al morir / acabar la partida
   (antes lo hacía cada frame). El sistema tardío que lo corregía se puede quitar.
6. **Mantle:** ya está. Mientras `player.mantling`: el arma baja ~25° hacia abajo-derecha (con un pequeño impulso al
   empezar, `player:mantle`), no se puede disparar ni apuntar, no se pueden lanzar granadas, ni usar el cuchillo o
   inspeccionar, y la mira se desvanece; al terminar (`land`) el arma vuelve suavemente.
7. **Precalentamiento:** todos los pools (partículas, trazadoras, decals, casquillos de viewmodel y de mundo,
   esquirlas, granadas, luces de fogonazo) se crean en el constructor de WeaponSystem/FXSystem, antes de
   `engine.prewarm()`. Las partículas y trazadoras son `Mesh` con `InstancedBufferGeometry` (siempre visibles,
   `frustumCulled = false`): su pipeline se compila aunque `instanceCount` sea 0. Las luces del pool existen siempre
   con intensidad 0 (no cambian el número de luces).

8. **GLB con brazos (retoque de poses): hecho.** Cadera, ADS, esprint, recarga e inspección de CHISPA-9, TRUENO-12,
   HALCÓN-338 y BRAVO-45 retocados en `WeaponDefs.js` (ver `docs/assets/GAMEPLAY.md` §1, "Viewmodel con los GLB").
   El antebrazo izquierdo horizontal del HALCÓN de `docs/renders/core/weapons_glb_ingame.jpg` no se reproduce con los
   GLB actuales (1600×900 y 960×540, con bots, `?weapon=halcon_sr`): sale en diagonal como en el render FP de Blender.
   Si vuelve a verse, mandad la resolución y el valor de `__BDB_WEAPONS.vm.model.source`.
9. **Entregas finales de armas (cuchillo, granada, `Arm_R_Bolt`, TRUENO): hecho.** Sin cambios en `src/main.js`: los GLB
   se cargan dentro del `await ws.equip(...)`, antes del segundo `engine.prewarm(2)`. El evento `grenade:pin` sale ahora
   cuando el índice saca el pasador (`FRAG.pinPullAt` = 0,14 s), no al pulsar G; `grenade:throw` sigue en
   `throwTime`·0,6 y el proyectil nace donde se ve la granada del viewmodel. Detalle en `docs/assets/GAMEPLAY.md` §1,
   "Cuchillo, granada y puño del cerrojo".

## Mundo (src/world/**)

1. **Decals solo sobre lo que se ve.** Un impacto cuyo objeto de colisión no está en la escena (proxies de
   `gameplay.js` añadidos con `addGeometry` → `object === null`, o las `InstancedMesh` de colisión de `props.js`, que
   no tienen padre) ya no deja agujero de bala (quedaban flotando en el aire); sí polvo, chispas y trozos.
   Si algún objeto de colisión coincide exactamente con su malla visible y debe recibir agujeros, poned
   `userData.decals = true` en ese objeto (o `false` para prohibirlos en uno visible).
2. **Minimapa:** no existe `calle_del_sol_minimap.png` (`world.minimap.image`). El HUD genera la planta en tiempo de
   ejecución a partir de las mallas (en `requestIdleCallback`, cacheada por mundo). Una imagen horneada cenital
   (con `world.minimap = { image, bounds }`) se vería mejor.
3. **Materiales transparentes del mundo** (cristales, etc.): si dan cuadrados oscuros con el AO, podéis usar
   `fxOnlyColor(material)` de `src/fx/fxMRT.js` (no escriben normal/velocidad). Con la petición 1 de integración ya
   no haría falta.

## Modelos de armas (public/assets/weapons/**)

GLB recibidos (TORO-7, CHISPA-9, TRUENO-12, HALCÓN-338 y BRAVO-45, con brazos horneados): integrados, con las poses
retocadas y las piezas animadas (`docs/renders/gameplay/40_…48_*`).

Peticiones anteriores, **atendidas e integradas** (gracias):
1. ~~Brazos para cuchillo y granada~~ → `knife.glb` y `frag.glb` sustituyen a los rigs procedurales (tajo y granada a
   dos manos animados alrededor del codo horneado; `50_…52_*`).
2. ~~HALCÓN-338, mano cerrada sobre el pomo~~ → `Arm_R_Bolt` oculto al cargar y en lugar de `Arm_R` con la palanca
   arriba (`53_halcon_bolt_fist`).
3. ~~TRUENO-12, antebrazo derecho más vertical~~ → se queda `adsElbow` [0,08, −0,25, 0,05] (`54_trueno_ads_elbow`).

Peticiones nuevas, opcionales:
1. **Mano derecha abierta en `frag.glb`** (por ejemplo `Arm_R_Open`, mismo origen que `Arm_R`): al soltar la granada
   la mano horneada sigue con los dedos cerrados alrededor de una granada que ya no está durante el acompañamiento
   (~0,13 s). Se cambiaría igual que el puño del HALCÓN.
2. ~~**Granada en tercera persona / en el mundo**~~ → hecho por el integrador con el `Body` de `frag.glb` tal cual
   (`GrenadeSystem.setModel`); no hace falta `frag_tp.glb`.

## Audio

1. **Sonidos de interfaz** (`ui:sound`, `{ id }`): `hover`, `click`, `tab`, `confirm`, `equip`.
2. **Eventos de armas** (todos con `{ shooter, weaponId, isPlayer, ... }`): `weapon:fire`, `weapon:dryfire`,
   `weapon:reload` (`stage`: `start`, etapas intermedias con `sub` y `sound` —`magOut`, `magIn`, `bolt`…—, `end`, `cancel`; `shell: true` en cada cartucho de la escopeta), `weapon:ads` (`in`, `sound`),
   `weapon:switch`, `weapon:draw`, `weapon:holster`, `weapon:firemode`, `weapon:cycle` (corredera/cerrojo),
   `weapon:inspect`, `weapon:melee`, `weapon:breath`, `weapon:scope`; granadas `grenade:pin`, `grenade:throw`,
   `grenade:bounce`, `explosion`; casquillos `fx:shell` (`{ position, speed, type }`, al rebotar en el suelo); impactos `impact`.


## Respuestas del integrador
- **MRT (petición 1):** hecho en `Pipeline.build()` (los destinos `normal`/`velocity`/`diffuseColor` usan `MaterialBlending`).
  `protectGBuffer()` sigue siendo inocuo (idempotente) pero ya no hace falta.
- **applySettings (2):** corregido (compara con la calidad anterior).
- **#click-to-play (3):** `pause()` lo oculta y `resume()` solo lo vuelve a mostrar si se sigue jugando sin bloqueo del ratón.
- **#dev-error (4):** ahora arriba al centro, guarda los 6 últimos mensajes y se cierra con un clic.
- **"Palos" color tostado (pt_03):** son casquillos expulsados en vuelo cerca de la cámara (uno de rifle a 0,5 m mide
  ~75 px a 1280 px de ancho, como los "palos"). No es un error.
