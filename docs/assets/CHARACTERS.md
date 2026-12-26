# Soldados y bots — Battle de Barrio

Responsable: agente de personajes + IA.

| Ámbito | Ubicación |
|---|---|
| Código | `src/ai/**` |
| Assets | `public/assets/characters/**` |
| Herramientas | `tools/characters/**` |
| Capturas | `docs/renders/characters/` |
| Peticiones a otros equipos | `docs/requests/ai.md` |

![Ronda 4: las seis caras a 1 m, en el juego](../renders/characters/r4_caras.jpg)
![Ronda 4: a la sombra, arriba los anteriores y abajo los actuales](../renders/characters/r4_sombra_antes_y_ahora.jpg)

## 1. Qué hay

- **Soldados de la ronda 4, repasados en la 5** (25-12-2026; sustituyen por entero a los de las rondas 1-3): un GLB con un solo esqueleto, dos mallas por
  soldado y movimiento por capturas. Todo se construye con guiones propios (Blender 5.3 y numpy); no hay add-ons ni código descargado.
  - **Ropa**: camisa de combate y pantalón cortados como patrón y **simulados como tela** (`hs_tela*.py`, `hs_prenda.py`); los pliegues están
    en la malla, no solo en el mapa normal, y cambian con la postura (`_delta` y `_flex`, `telaMaterial.js`), con dos juegos más de arrugas en el
    mapa normal (muy doblado y hacia atrás). Botas aparte. Cada bando lleva su tela, con dibujo propio (abajo).
  - **Seis caras** (`hs_cabeza.py`, `tex_caras.py`): datos CC0 de MakeHuman esculpidos y con piel propia; pelo, cejas y barba con mechones, ojos y boca
    con interior, y **expresiones** (`caraExpresion.js`): apuntar, apretar los dientes, dolor, grito, respiración al correr y cara sin vida.
  - **Manos** con guante por cara y **agarre propio para cada arma** (`hs_agarre.py` → `manosAgarre.js`).
  - **Equipo táctico** (`hs_equipo*.py`): chaleco con placas, portacargadores, cinturón, funda, rodilleras cosidas a la pernera, mochila, casco alto o con
    funda y cubrenuca, gorra, chambergo, cascos, gafas, braga, pasamontañas. Lo que cuelga se balancea (huesos `jig_*`).
  - **Movimiento** ([MOVIMIENTO.md](MOVIMIENTO.md)): *motion matching* sobre capturas de personas reales, pies clavados, arma e IK encima. Las caídas, con
    muñeco articulado (`Ragdoll.js`) y reacción a los impactos (`Impactos.js`).
- **Dos bandos con tres variantes cada uno** (cara + equipo; la lista de piezas manda desde `soldado.json`):

  | Variante | Cara | Lo que lo distingue |
  |---|---|---|
  | `lobos_asalto` | f1 (barba oscura) | casco alto + cascos, gafas, radio con antena, funda y rodilleras |
  | `lobos_operador` | f4 (barba canosa, 50 años) | gorra + cascos con diadema, bolsillo administrativo, funda |
  | `lobos_fusilero` | f2 | casco alto + cascos, visor nocturno levantado, bolsa de descarga, rodilleras |
  | `cuervos_asalto` | f5 | casco con funda y cubrenuca + gafas + braga subida, mochila, rodilleras |
  | `cuervos_operador` | f3 | chambergo, braga subida, mochila, radio con antena, funda |
  | `cuervos_fusilero` | f6 | casco con funda y cubrenuca + gafas de ventisca, pasamontañas, mochila, funda y rodilleras |

  - **Cada bando, su ropa y su silueta**: se distinguen por el color y también por la claridad, en las piezas grandes (torso, mangas, pantalón, casco, mochila),
    para que valga de lejos, a la sombra y para quien no distingue bien los colores. Tintes de ropa de trabajo gastada, nada fosforito.
    **LOS LOBOS**: mezclilla azul acero de una sola tinta, con remiendos marino, equipo grafito y casco o gorra azul; brazalete cobalto. Cara y cuello al
    aire, cascos de radio y espalda plana, sin mochila. **LOS CUERVOS**: camisa de lona teja y pantalón arena a brochazos, equipo tabaco y casco,
    chambergo y mochila teja; brazalete naranja. Cara siempre tapada (braga o pasamontañas), cubrenuca (`G_NeckFlap`) o chambergo, y mochila los tres.
    La manga y los guantes de primera persona son los mismos (`arms_paint.py`, WEAPONS.md).
  - Las texturas llevan ya la claridad definitiva: `LUZ` (`SoldierAssets.js`), que antes las aclaraba en el material, vale 1.
  - Para cambiar solo colores: `BANDOS` en `tex_uniforme.py`, `COLOR` y `PIEZA` en `hs_equipo_texturas.py`, `GUANTES` en `hs_manos.py` y `PALETAS` en
    `arms_paint.py`. Los dos primeros tienen `--color`, que repinta sin rehacer relieves (el del uniforme pide antes una pasada con `--guarda`);
    `tex_caras.py --guantes` repinta los guantes dentro de `cabezas.webp`. El grano más fino se rebaja (`afina`) para que la gráfica suba la mitad de tamaño.
- **Clips de respaldo**: 30 de Mesh2Motion (CC0). Solo se usan si falta `movimiento.bdm`, con `?mov=0` o en muertes sin muñeco articulado.
- **Bots completos** en `BotManager` (sin cambios de IA en esta entrega): navmesh, percepción, IA por utilidad,
  tres dificultades, armas reales e hitboxes por hueso (se recalculan desde los huesos del esqueleto nuevo).

## 2. Fuentes y licencias

| Pieza | Fuente | Licencia | Uso |
|---|---|---|---|
| Malla base hm08, grupos de vértices, esqueleto y pesos «game engine» | [makehumancommunity/mpfb2](https://github.com/makehumancommunity/mpfb2) (`src/mpfb/data`), descargado el 22-12-2026 | **CC0 1.0** para los assets (`LICENSE.ASSETS.md`; el código es GPL y **no** se usa) | Cuerpo, cabeza, esqueleto de 53 huesos, pesos |
| Targets de forma (582) | [makehumancommunity/makehuman](https://github.com/makehumancommunity/makehuman) `makehuman/data/targets` | **CC0 1.0** (`LICENSE.ASSETS.md`) | Complexión, etnia, edad y rasgos de las 6 caras |
| Pieles, ojos, cejas, pestañas | `makehuman_system_assets_cc0.zip` de [files.makehumancommunity.org/asset_packs](https://files.makehumancommunity.org/asset_packs/) | **CC0 1.0** (el propio paquete se publica como CC0) | Texturas fotográficas de piel (remuestreadas y enriquecidas), iris, tarjetas de cejas y pestañas |
| Movimiento de los soldados | [100STYLE](https://zenodo.org/records/8127870), de Ian Mason, Sebastian Starke y Taku Komura (2022) | **CC BY 4.0: hay que citarlo** | `movimiento.bdm`: tramos elegidos, redirigidos y limpiados |
| Movimiento de los soldados | [Open Motion Project by ACCAD/The Ohio State University](https://accad.osu.edu/research/motion-lab/mocap-system-and-data) | **CC BY 3.0: hay que citarlo** | Lo mismo: carreras, arranques, frenadas, giros y rodilla en tierra |
| Animaciones de respaldo | [Mesh2Motion](https://github.com/Mesh2Motion/mesh2motion-app), `static/assets/human/animations/*.glb` | Arte **CC0 1.0** (`LICENSE-CC0.MD`); el código de la app es MIT y no se usa | 30 clips redirigidos offline |
| Uniforme, botas, equipo, texturas | Propio: script en Blender + `python3 -I` | Del proyecto | Geometría, atlas UV, horneados y síntesis procedimental |
| Armas en 3ª persona | Agente de armas (`public/assets/weapons/tp/*_tp.glb`) | Del proyecto | Ver §4.4 |

**Notas de licencia**
- Las licencias están guardadas junto a cada descarga en `tools/characters/_cache/*/LICENSE*.md` (fuera del repo:
  `tools/**/_cache/` está en `.gitignore`). `fetch_sources.sh` documenta cómo volver a descargarlas.
- Del paquete de MakeHuman solo se usan pieles, ojos, cejas y pestañas. No se usa ropa, pelo ni ningún asset con
  otra licencia; tampoco MakeHuman 2 ni MPFB como programa (solo sus datos).
- El pipeline anterior (Quaternius UBC, CC0) queda en `build_soldier.py` como referencia; el juego ya no lo carga.
- Descartados: Mixamo (login, términos de Adobe), personajes de Sketchfab CC-BY/BY-SA, personajes CC-BY-SA de
  Mesh2Motion.
- Nada reproduce uniformes, insignias ni marcas reales o de otros juegos: camuflajes, equipo y nombres son originales.

**Créditos obligatorios**: 100STYLE y ACCAD, en `docs/CREDITS.md` y en la pantalla de créditos (`src/ui/MainMenu.js`, `_openCredits`). MakeHuman/MPFB2 y
Mesh2Motion (CC0) se citan también, aunque no obligan.

## 3. Assets (`public/assets/characters/`)

| Fichero | Contenido |
|---|---|
| `soldado.glb` (5,8 MB) | Esqueleto de 92 huesos (los 53 de siempre, con los mismos nombres, más cara, auxiliares `corr_*` y `*_twist_*`, y `jig_*`) y las mallas `Outfit`, `Boots`, `Head_f1..f6`, `Hands_f1..f6`, `Hair_f1..f6` y `G_*`, con `_LOD1` y `_LOD2` (el pelo, solo LOD0). Cuantizado (`KHR_mesh_quantization`) y comprimido sin pérdida con meshopt (`tools/characters/comprime_glb.mjs`) |
| `soldado.json` | Ficha: piezas de cada variante, triángulos, puntos de referencia, huesos que cuelgan (`jig`) y medidas de la tela (`tela`) |
| `movimiento.bdm` (3,6 MB) | Base de capturas del motor de movimiento |
| `soldier_hr_anims.glb` + `.json` | Clips de respaldo y muertes |
| `tex/uniforme_{A,B}.webp` | Color del uniforme y las botas, 4096×3072 |
| `tex/cabezas.webp` | Color + alfa de las seis caras, ojos, pelo y guantes, 4096² (una casilla por cara) |
| `tex/cuerpo_normal.webp`, `tex/cuerpo_orm.webp` | `[uniforme \| cabezas]` en una imagen: 8192×4096 y 4096×2048 |
| `tex/equipo_{A,B}.webp`, `tex/equipo_normal.webp`, `tex/equipo_orm.webp` | Equipo: color por bando y normal a 4096², ORM a 2048² |

Los nombres son nuevos a propósito: un navegador con la versión anterior guardada no puede mezclar las dos. **Ya no los carga el juego** y siguen en la
carpeta: `soldier_hr.glb`, `soldier_hr_manifest.json` y `tex/{body,gear,head,uniform}_*.webp` (13 MB); de ellos, los guiones de `tools/characters/motion` y
`hs_uniforme.py` leen `soldier_hr.glb` como esqueleto de referencia. Tampoco usa nadie `src/ai/character/soldierMaterials.js`.

**Presupuesto** (triángulos de la variante, cuerpo + equipo):

| Variante | LOD0 | LOD1 (> 13 m) | LOD2 (> 42 m) |
|---|---|---|---|
| lobos_asalto | 63,0k | 13,4k | 3,4k |
| lobos_operador | 60,4k | 12,8k | 3,2k |
| lobos_fusilero | 58,1k | 13,1k | 3,3k |
| cuervos_asalto | 65,6k | 14,0k | 3,5k |
| cuervos_operador | 61,2k | 13,6k | 3,3k |
| cuervos_fusilero | 65,0k | 14,4k | 3,5k |

- **2 llamadas de dibujo por soldado** (más el arma): **cuerpo** (`Outfit` + `Boots` + cabeza + manos + pelo) y **equipo** (`G_*`), con un solo esqueleto.
- **Texturas en la gráfica**: 122 MB los dos bandos en calidad alta, ya comprimidas (BC7/BC5); la ronda 3 ocupaba 37 MB.

## 4. Runtime de personajes (`src/ai/character/`)

### 4.1 `SoldierAssets` y los materiales
- `new SoldierAssets(engine)` y `await assets.load()`: carga el modelo, los clips de respaldo y la ficha. Lo comparte toda la partida.
- `VARIANTS = { A: [...], B: [...], FFA: [...] }`: `{ id, face, pieces }`; las piezas se rellenan desde `soldado.json`.
- `variantsFor(team)`, `geometry(variant, lod)` → `{ body, gear, tris }` (fundidas y guardadas), `materials(team)` (compartidos por bando) e
  `instantiate(variant, team)` → `{ model, body, gear, bones, skeleton, geos, mats }`.
- **Cuerpo**: un solo material para tela, piel, ojos, pelo y guantes. La parte entera de la u dice qué es: 0 tela, 1 piel, 2 ojo, 3 pelo, 4 guante.
  `conectaPiel(new MaterialSoldado(), …)` (`pielMaterial.js`) + `nodosTela(…)` (`telaMaterial.js`). Antes de compilar hay que llamar a `instalaFlexion()` (pliegues
  según la postura) y pasar cada malla por `completaTela()`; al final, `entrelazaTela()` junta los atributos en un búfer.
- **Equipo**: `materialEquipo` (`equipoMaterial.js`), sin alfa recortada.
- `mats` son clones por soldado (`ownMaterial` de `ambient.js`), con la luz ambiente del sitio.
- **Límite de 16 texturas por sombreador (WebGPU)**: el motor pone hasta 12, así que el cuerpo solo puede leer 4 propias y el equipo 3. Por eso el normal y
  el ORM van en atlas dobles. Compruébese con `tools/test/engine.mjs info` al añadir cualquier lectura.
- Las normales que se leen a mano pasan por `normalTexel(lectura, textura)` y van con `vec2(1, -1)`: los mapas se hornean con +Y = +v de Blender.
- `clips[name] = { full, lower, upper, meta }`: clips de respaldo.

### 4.2 `SoldierAvatar`
```js
const av = new SoldierAvatar({ engine, assets });
await av.build({ team: 'A', variant });   // variant de assets.variantsFor('A')
await av.setWeapon('toro_ar');            // arma 3P en la mano derecha
av.addedTo(engine.scene);
// cada frame (o con LOD), estado del personaje:
av.update(dt, { position, yaw, aimYaw, aimPitch, velocity, onGround, crouch, sprint, aiming });
av.fireKick(1); av.hitReact(dirWorld, damage, zone); av.playReload(seconds); av.playGrenade();
av.die({ headshot, explosive }); av.revive();
av.muzzleWorld(outVec3); av.headPosition(outVec3); av.hitboxes; // [{type:'sphere'|'capsule', zone, ...}]
av.setLod(0, camDistance); av.setVisible(bool); av.dispose();
```

Con `movimiento.bdm` manda el motor de [MOVIMIENTO.md](MOVIMIENTO.md) y las capas que siguen **solo valen para el camino de respaldo** (`?mov=0`).
Comunes a los dos: hitboxes, LOD, cara y huesos auxiliares.

**Capas de animación (respaldo)**
- **Piernas**: mezcla direccional de 4 cuadrantes. El clip hacia delante se escoge por la velocidad
  (andar 1,1 → correr 2,9 → jog 4,6 → sprint 6,8 m/s). Hay versión agachada.
  - La fase se controla a mano (`timeScale = 0`) y se avanza según la distancia recorrida y la velocidad de cada
    clip, así que los pies no patinan.
  - Hay giro de cadera al ir agachado.
  - **Carrera lateral** (dic. 2026): por encima de ~2,5 m/s (`smooth(1,9; 2,8)`) el peso de los clips laterales
    pasa a los de correr hacia delante (o atrás) con la cadera girada hacia la dirección de avance, hasta 60°, y
    el tronco compensa el giro para seguir apuntando. Antes se aceleraba el paso lateral hasta ×2,3 y los pies
    patinaban.
  - **Giro en el sitio**: con el cuerpo parado y girando a más de ~1 rad/s, se mezclan pasos laterales cortos
    (hasta 85 %) en el sentido del giro, con la cadencia ligada a la velocidad de giro. Los clips `turn_l` y
    `turn_r` (90° en 2 s) siguen sin usarse: obligarían a que la animación mandase sobre el giro de la IA.
- **Torso**: idle, andar o correr de fusil con los clips `upper`. Recarga y granada van por encima.
- **Cuerpo entero**: 4 muertes. Una explosión fuerza `death_a`; un tiro en la cabeza, `death_b`.

**Procedural** (`_procedural`, tras el mixer)
- Tronco: yaw y pitch de apuntado repartidos entre `spine_01..03`.
- Arma colocada sobre la línea de tiro desde el hombro, con retroceso en muelles amortiguados (subpasos,
  estables con cualquier dt).
- IK analítica de 2 huesos en los dos brazos. La mano izquierda va al nodo `LeftHand` del arma; con pistola, bajo
  la empuñadura.
- Cabeza que completa el pitch.
- Reacción a impactos con muelles: flinch del tronco y sacudida de la cabeza.
- **Pies en cuesta** (`_slopeFeet`, detail ≥ 1, sin rayos): con `s.groundNormal` (normal suavizada del suelo que
  pasa `Bot.updateAvatar`) y la raíz a ras del suelo bajo el centro del cuerpo, el suelo bajo cada pie está a
  `dy = −(n.x·dx + n.z·dz) / n.y`. La pelvis baja el menor de los dos `dy` (nunca sube) y el otro pie se recoge
  con la IK de dos huesos (rodilla en el plano de la animación o al frente). El pie en el aire recibe el mismo
  desplazamiento, así que la zancada no cambia. Las plantas se inclinan con la pendiente (tope 30°). En llano
  (`n.y ≥ 0,998`) no se toca nada; al entrar y salir de una cuesta se funde en ~0,3 s. La posición de la pelvis
  se devuelve antes del mixer del frame siguiente.
- **Cuerpo tendido en cuesta** (`_deathTilt`): al morir, el modelo se inclina con la normal del suelo (tope 35°)
  mientras cae; `revive()` lo endereza.
- **Ojos y párpados** (`_setupFace` / `_updateFace`, opcional: solo si el GLB trae los huesos). En reposo se guardan
  los ejes X e Y del modelo en el espacio local de cada hueso; cada frame se escribe `rest · giro` (nunca se
  acumula). +θ sobre X baja el párpado superior (~28° al parpadear) y el inferior sube ~5°; el globo gira hasta
  ±6° a los lados y ±3,5° en vertical. Activo con `detail > 0`, LOD de malla 0 y cámara a menos de 12 m; fuera de
  eso los huesos vuelven a reposo una vez y no cuestan nada. `av.blinkHold = 0..1` fija los párpados (pruebas;
  en el laboratorio, `__lab.view({ blink: 1 })`).

- **Expresión** (`caraExpresion.js`, mismas condiciones que el parpadeo): sale del estado del soldado (apuntar, esprintar, cojear) y de los gestos
  (`playGrenade` grito, `hitReact` dolor); al caer, `caraMuerta()`.

**Hitboxes** (contrato de `Combat`), actualizadas en cada pose:
- cabeza: esfera de r 0,135 centrada en la marca `head_c` del manifiesto (1 cm más baja), fijada al hueso `Head`;
  cubre de la barbilla a lo alto del casco. En reposo queda a 1,67 m; en el idle de fusil, a ~1,60 m;
- torso: cápsula pelvis→pecho;
- 4 cápsulas de brazo y 4 de pierna;
- zonas `head`, `torso`, `arm` y `leg`.

### 4.3 LOD y rendimiento de render
- **Animación**: el `BotManager` evalúa la pose cada 1, 2, 3 o 4 frames según la distancia (< 14, < 32, < 60 m y
  más allá), cada 8 frames si el bot está fuera de pantalla, y nunca si es un cadáver de más de 4 s.
  - Fuera de pantalla solo se evalúan los clips, sin procedural.
  - Entre poses, las hitboxes se trasladan con el movimiento.
  - **Interpolación** (ronda 2) a media tasa y en pantalla (14–32 m, LOD0→LOD1): `snapInterp()` guarda la pose
    recién calculada y deja visible la anterior; en los frames intermedios `interpolate(α)` mezcla las dos (nlerp
    de los cuaterniones y lerp de las posiciones de los 59 huesos, arma relativa a la raíz), con un paso de retraso
    (33 ms). Más lejos (20 y 15 Hz, LOD1–LOD2) la pose se queda quieta entre evaluaciones: interpolar a todos los
    bots visibles costaba ~0,4 ms más por frame con 12 bots. `bm.animInterp = false` la apaga (para medir).
- **Malla**: LOD1 a más de 13 m (vuelve a LOD0 por debajo de 11 m) y LOD2 a más de 42 m (vuelve por debajo de 37 m). Las distancias se
  dividen por el aumento de la mira, así que con zoom se ve LOD0.
- **Sombras**: el cuerpo proyecta sombra a menos de 45 m, el equipo a menos de 30 m y el arma a menos de 12 m.
- **Mixer**: los pesos de acción por debajo de 0,004 se fuerzan a 0, porque el mixer no evalúa acciones con peso 0.
- **Huesos**: las rotaciones procedurales no actualizan subárboles; hay un solo `updateMatrixWorld` por pose.

### 4.4 Armas en 3ª persona (`WeaponVisuals.js`)
- Busca el modelo en este orden:
  1. `assets/weapons/tp/<id>_tp.glb`, declarado en `manifest[id].tp` o detectado si existe el fichero.
  2. El GLB de 1ª persona sin brazos, retícula ni lente.
  3. El procedural de `WeaponModels`.
- Tres niveles: cerca, desde 8 m y desde 25 m (la distancia, dividida por el aumento de la mira). El GLB de 3ª persona los trae
  hechos (`TP`, `TP_L1`, `TP_L2`, ver WEAPONS.md §8) y se fusionan por material. Si el modelo no los trae, se sacan aquí por
  agrupación de vértices con presupuesto (6000 / 1800 / 500 triángulos).
- `geometry.userData.piezas` guarda qué parte del índice es de cada malla. Con eso `motion/Cargador3p.js` separa el cargador en las
  recargas, la corredera de la escopeta y el cerrojo del rifle; sin ello, el cargador sale por su caja (`armas3p.js`).
- Si cambia la malla de un arma, volver a pasar `hs_agarre.py` (`--tp CARPETA` para un borrador): los dedos se ajustan a ella.
- Geometría y materiales se comparten entre bots.
- Puntos de referencia: `Muzzle` y `LeftHand` (nodos del GLB 3P o `manifest[id].points`).

## 5. IA (`src/ai/`)

| Módulo | Función |
|---|---|
| `BotManager.js` | Sistema del motor (prioridad 30). Crea, actualiza y reaparece bots; escucha eventos; reparte el presupuesto de línea de visión (30/frame); busca coberturas y puntos de patrulla; gestiona los avisos del equipo y el LOD |
| `Bot.js` | Entidad del contrato de `Combat` (`id`, `team`, `alive`, `health`, `position`, `eyePosition`, `boundsCenter`, `velocity`, `getHitboxes()`, `takeDamage()`). Sigue rutas con steering suave, mueve con `collision.moveCharacter` y emite pasos y aterrizajes |
| `BotBrain.js` | Percepción (~7 Hz), decisión (~4 Hz) y acción (cada frame): puntería, ráfagas, granadas |
| `BotWeapon.js` | Arma del bot con los datos de `WeaponDefs` (cadencia, cargador, dispersión, bloom, patrón de retroceso, recarga por cargador, cartuchos o cerrojo). Dispara con `combat.fire` y emite `weapon:fire` y `weapon:reload` |
| `nav/NavSystem.js` | Navmesh de `recast-navigation` a partir de `world.navMeshSources` más muros en `world.bounds`. Poda islas desde los spawns. Ofrece `path`, `closest`, `randomAround`, `randomPoint` y `walkableLine` |
| `difficulty.js` | Ajustes de `recluta`, `regular` y `veterano` (alias `easy`, `normal`, `hard`…) |

### 5.1 Comportamiento
- **Vista**
  - Cono de visión (FOV y distancia según la dificultad) y `collision.lineOfSight` a la cabeza y luego al torso.
  - La detección es progresiva: más rápida si el objetivo está cerca, se mueve o dispara; más lenta si está
    agachado y quieto.
  - Memoria de la última posición conocida.
- **Oído**: disparos (radio según el arma), pasos (sprint 24 m, andar 14 m, agachado 5 m) y explosiones. Si alguien
  hiere al jugador, sus aliados se enteran de dónde viene.
- **Equipo**: cada avistamiento se comunica a los aliados con un retardo de 0,4–1 s.
- **Modos**
  - `combat`:
    - ciclo de cobertura (ir, esperar, asomarse) usando puntos del nivel (≥ 0,9 m) y muestras del navmesh con
      comprobación de línea de visión de pie y agachado;
    - movimientos laterales y agacharse;
    - acercarse o alejarse según el alcance ideal del arma;
    - empujar si su bando tiene más gente; el francotirador no se mueve;
    - granada si el tiroteo se atasca: rival a 10–28 m, agachado o tras cobertura, después de más de 4 s de combate.
  - `retreat`: con poca vida o sin munición, se aparta y busca cobertura.
  - `hunt`: va a la última posición conocida, flanquea y lanza granadas (trayectoria balística con línea de
    visión).
  - `roam`: hotspots ponderados hacia la zona enemiga. Los aliados del jugador lo acompañan por delante el 45 % de
    las veces.
- **Granadas**: `grenade:pin` y, 0,6 s después, `grenade:spawn`; la simulación la hace `GrenadeSystem`. Al rebotar
  una granada a menos de 7 m, los bots huyen tras su tiempo de reacción.
- **Puntería**
  - Retardo de reacción tras detectar: 250–600 ms según la dificultad.
  - El error baja con el tiempo de seguimiento y sube con la velocidad lateral del objetivo, el movimiento propio
    y al recibir impactos.
  - Ráfagas y pausas según el arma; cadencia y dispersión reales del arma; compensación parcial del retroceso.
  - Las balas salen del ojo y los efectos, del cañón (`origin`).

### 5.2 Dificultades (`difficulty.js`)

| | recluta | regular | veterano |
|---|---|---|---|
| Reacción (s) | 0,50–0,60 | 0,35–0,45 | 0,25–0,32 |
| Error inicial → mínimo (°) | 6,5 → 1,7 | 4,6 → 0,95 | 3,2 → 0,45 |
| Giro de mira (rad/s) | 3,4 | 4,8 | 6,8 |
| FOV / vista (m) | 105° / 70 | 120° / 100 | 130° / 140 |
| Prob. de apuntar a la cabeza | 4 % | 10 % | 22 % |
| Compensación de retroceso | 35 % | 60 % | 85 % |
| Granadas / flanqueo | 0,12 / 0,1 | 0,25 / 0,25 | 0,4 / 0,4 |

### 5.3 Eventos

| Dirección | Eventos |
|---|---|
| Emite | `weapon:fire` `{ shooter, weaponId, origin, dir, isPlayer:false, hitPoint, ammo }` · `weapon:reload` `{ shooter, weaponId, stage, sub?, shell?, empty, isPlayer:false, position }` · `footstep` `{ entity, position, surface, speed, sprint, crouch, isPlayer:false }` · `land` · `grenade:pin` · `grenade:spawn` · `bot:spawn` `{ bot, entity }` · `bot:death` · `bot:voice` `{ entity, line }` (`spotted`, `reload`, `grenade`, `grenadeIncoming`, `hurt`; enfriamiento de 2,5 s) |
| Escucha | `weapon:fire` · `footstep` · `explosion` · `grenade:bounce` · `player:damaged` |

## 6. Integración y uso

Así lo integra `main.js`:
```js
import { BotManager } from './ai/BotManager.js';
const bm = new BotManager({ engine, world, combat, collision: engine.collision, bus, match, difficulty: 'regular' });
await bm.init();                 // assets + navmesh (≈ 0,5–0,8 s)
match.setBotManager(bm);         // Match llama a bm.respawn(bot, pos, yaw) al reaparecer
engine.addSystem(bm);            // update(dt) cada frame
const bot = await bm.spawn({ team: 'A' | 'B' | null, name, position, yaw, loadout? }); // loadout: { primary: 'chispa_smg' }
match.addParticipant(bot);
// bm.bots, bm.respawn(bot, pos, yaw), bm.dispose()
```

**Parámetros de URL**
- `?difficulty=recluta|regular|veterano`
- `?nogrenades`
- `?aidebug`: dibuja las rutas del navmesh de cada bot.
- `?nobots`: lo lee `main.js`.

Se exponen en `window.__BDB_AI`.

**Banco de pruebas**: `dev/ai.html` (`src/ai/dev/aiLab.js`), sin menú y con el mapa real.
- `?view=battle&bots=12&cam=orbit|follow|fp|top&i=N&difficulty=…`: batalla entre bots.
  - Teclas: `C` cambia de cámara, `N` y `B` cambian de bot, `P` pausa, `H` oculta el HUD, `K` mata al bot
    seguido.
  - El HUD muestra ms de IA, presupuesto de línea de visión, poses por frame, marcador y modo del bot.
- `?view=lineup&team=A|B|all&pose=idle|aim|walk|run|sprint|crouch|crouchwalk|strafe|strafe_run|turn|back|reload|fire|death|mix`:
  - más `&side=front|back|left|quarter`, `&close=1&i=k`, `&fov=35`, `&dist=3`, `&gap=1`, `&at=x,z`, `&yaw=` y
    `&weapon=`;
  - `&ramp=25&rampyaw=0|90`: rampa de prueba con esa pendiente (%) bajo la fila, que sube hacia −Z (0) o −X (90),
    y los soldados reciben su normal en `groundNormal` (pies en cuesta, §4.2);
  - aplica la luz ambiente del sitio (sonda del lightmap), como en la partida;
  - sirve para revisar el aspecto.
- `?view=anim&speed=4.6&dir=fwd|back|left|right&crouch=1&side=5`: un soldado en línea recta, para revisar los
  pasos.
- `?arena=1`: arena de pruebas en vez del mapa; `nohud=1`.

**Sonda automática**: `node tools/characters/labprobe.mjs --url <url> --wait ms --eval "<js>" --every ms --times n --shot out.png [--shoteach] [--log] [--webgpu]`.
- Usa puppeteer-core.
- Espera `window.__BDB_READY`.
- Servidor de pruebas sin HMR, para que las ediciones de otros agentes no recarguen la página a mitad de una
  prueba:
  ```bash
  node node_modules/vite/bin/vite.js --config tools/characters/vite.lab.config.mjs --host 127.0.0.1 --port 5175 --strictPort
  ```

## 7. Cómo reconstruir

Requisitos: Blender 5.3 (`blender`), `python3` con numpy y Pillow (paquetes de usuario), un compilador de C (la tela y sus texturas) y Node para las
capturas. Las piezas ya hechas se guardan en `tools/characters/_cache` (fuera del repositorio).

```bash
# lo normal: montar el soldado con las piezas ya hechas (13 s) → tools/characters/_cache/salida; con --publica, además al juego y de golpe
bash tools/characters/unir.sh [--cine] [--publica]
```

Lo publicado sale idéntico byte a byte de esa orden. Para rehacer una pieza (cada guion explica sus opciones en la cabecera):

| Pieza | Guion | Deja |
|---|---|---|
| Datos de partida (CC0) | `fetch_sources.sh` | `_cache/mh_*`, `_cache/mpfb2_data`, `_cache/m2m` |
| Ropa y botas | `uniforme.sh` (`hs_prenda.py`, `hs_tela*.py`, `hs_botas.py`, `hs_uniforme.py`, `tex_uniforme.py`) | `_cache/tela`, `_cache/uniforme` |
| Cabezas, pelo y manos | `blender/build_cabezas.py`, `tex_caras.py`, `tex_manos.py` | `_cache/cabezas` |
| Agarres por arma | `blender/hs_agarre.py`, `agarres_js.py` | `src/ai/character/manosAgarre.js` |
| Borde suelto del pelo, la barba y las cejas | `blender/pelo_borde.py` (después de `build_cabezas.py`) | `_cache/cabezas` |
| Cuerpo vestido (base del equipo) | `blender/hs_base.py` | `_cache/equipo/base/geo3.blend` |
| Equipo | `blender/hs_equipo.py`, `hs_equipo_texturas.py`; `hs_equipo_cenir.py` ciñe a la tela los brazaletes y la cazoleta de las rodilleras (las cintas van cosidas a la pernera) | `_cache/equipo/obra` |
| Movimiento | `motion/construye_base.py` (MOVIMIENTO.md) | `_cache/base8.bdm` |
| Montaje | `blender/hs_unir.py` + `compacta_glb.py` | `soldado.glb`, `soldado.json` |
| Clips de respaldo | `blender/build_anims.py -- --rig hr` | `soldier_hr_anims.*` |

`tools/characters/fotos.mjs` hace capturas y tiras de movimiento de cualquier variante en el juego real. `build_human.py`, `build_soldier.py`, `synth_textures.py`,
`gear_ao.py`, `hs_outfit.py` y `hs_gear.py` son de las rondas anteriores.

## 8. Rendimiento medido

### Ronda 5 (25-12-2026)

Medido en Albanchez a 1920×1080, calidad alta, WebGL2, alternando lo publicado antes (0.41) y lo de esta ronda en la
misma máquina. La gráfica estaba compartida con otros trabajos: cuando estaban en marcha, las dos versiones subían igual
(95 % de los fotogramas por debajo de 31-34 ms), así que la fila de seis se da con la gráfica
libre (una pareja de cargas).

| | antes | ahora |
|---|---|---|
| Seis soldados cerca apuntando, fotograma normal (mediana) | 14,4 ms | 14,5 ms |
| Seis soldados cerca apuntando, 95 % por debajo de | 15,8 ms | 15,8 ms |
| La misma vista, triángulos con sombras | 5,16 M | 5,27 M |
| Batalla de 12, fotograma normal (dos cargas) | 18,5 y 16,8 ms | 17,6 y 16,4 ms |
| Batalla de 12, bots en total por fotograma (dos cargas) | 3,60 y 2,91 ms | 2,56 y 1,90 ms |
| Batalla de 12, animación | 1,09 y 0,75 ms | 0,95 y 0,63 ms |
| Memoria de texturas de la escena | 1293 MB | 1293 MB |

### Ronda 4 (25-12-2026)

Albanchez, 1920×1080, calidad alta, WebGL2, turno en exclusiva, misma orden con los soldados de la ronda 3 y con los actuales (antes del aclarado de color, que
no añade lecturas de textura).

| Medida | Ronda 3 | Ronda 4 |
|---|---|---|
| Seis soldados de cerca apuntando, misma cámara: fotograma mediano | 14,6 ms | 15,3 ms |
| Lo mismo, percentil 95 | 16,7 ms | 32,1 ms |
| Batalla de 12 bots: animación en CPU | 0,52 ms | 0,99 ms |
| Batalla de 12 bots: bots enteros en CPU, media / p95 | 2,8 / 4,0 ms | 3,4 / 5,2 ms |
| Memoria de texturas de toda la escena | 1213 MB | 1297 MB |

- El percentil 95 sube porque el fotograma mediano ya estaba junto a los 16,7 ms: el que se pasa espera al siguiente.
- `tools/test/engine.mjs info`: cuerpo 14 texturas y equipo 13 en Albanchez, contando las del motor.
- Todas las medidas son de una sola pasada.

### Ronda 2 (23-12-2026, 00:20–00:30)

Laboratorio `view=battle`, 12 bots, calidad alta, 1920×1080, una sola carga de página por medida (turno «heavy»
de ≤ 60 s), carga media de la máquina 7–11. `_prof` es la media móvil de `BotManager` (la percepción se cuenta en
su propio bucle, antes de actuar).

| Medida | IA + anim. media | p50 | p95 | percepción / decisión / acción / movimiento / animación |
|---|---|---|---|---|
| Interpolando a todos los visibles a tasa reducida (primera versión) | 2,17 | 2,1 | 3,1 | 0,19 / 0,05 / 0,13 / 0,79 / **0,96** |
| Igual, sin interpolar | 1,60 | 1,5 | 2,5 | 0,15 / 0,04 / 0,11 / 0,74 / 0,57 |
| **Final**: interpolación solo a media tasa (14–32 m) | 1,56–1,77 | 1,6–1,7 | 2,2–2,4 | 0,17–0,23 / 0,05 / 0,1 / 0,77–0,88 / 0,46–0,49 |
| Final, sin interpolar (misma carga de página) | 1,59 | 1,6 | 2,2 | 0,2 / 0,04 / 0,13 / 0,71 / 0,49 |

- **Cabe en el presupuesto de 2,5 ms con 12 bots** (media 1,6–1,8 ms, p95 2,2–2,4 ms). Lo que más pesa es el
  movimiento (`updateMotion`, colisiones), no la animación.
- El parpadeo y la mirada solo corren en los bots a menos de 12 m con LOD0 (6 cuaterniones por frame).
- `tools/test/engine.mjs info` con bots: **cuerpo 16 texturas, equipo 15, 0 materiales por encima de 16 y 0 errores
  de consola** (antes de unir los atlas el cuerpo leía 18 y el test daba error).
- `tools/test/balance.mjs --variantes base,orden` (90 s cada una, 0 errores): base 9–16 (el bando que más se lleva,
  64 %), orden 10–12 (55 %); ninguno pasa del 80 %.

### Con los assets finales (22-12-2026, 20:00)

Máquina compartida: carga media de 15–16 en 16 núcleos y la gráfica con capturas de otros agentes a la vez, así que
los fps son un mínimo y la IA sale más cara que en una máquina tranquila. La medida final de la partida la hace el
integrador.

| Escena | fps | IA + anim. (ms/frame) | Llamadas | Tris | Programas de sombreado |
|---|---|---|---|---|---|
| Laboratorio `view=battle`, 12 bots, alta, 1920×1080 | 40–41 | media 2,9–3,2 · p50 2,6–3,0 · p95 5,3–5,7 | 408 | 5,7–5,8 M | 114, fijo |
| Partida real `?dev=1`, 11 bots, alta, 1280×720, 40 s (`playtest.mjs`) | 35–37 | — | 411–459 | 5,85–6,4 M | 117, fijo |

- Partida de 40 s: **0 errores y 0 avisos de consola**, 303 disparos, 50 impactos, 7 bajas y 7 reapariciones.
  El frame más largo, 198 ms (un tirón con `BotManager` en 2–9 ms y el render en 22–40 ms).
- El presupuesto de IA + animación (≤ 2,5 ms) se cumple en una máquina tranquila (1,1–1,8 ms en la partida, tabla
  de abajo); con la máquina a plena carga la media de 12 bots sube a ~3 ms.
- Sin medir en ultra (supermuestreo 1,5×) con los assets finales: los turnos exclusivos de la gráfica se reservan
  para la medida del integrador.

### Medidas anteriores (22-12-2026, mañana)

Medido en WebGL2, 1600×900, calidad alta.

| Escena | fps | IA + anim. (ms/frame) | Desglose (ms): percepción / decisión / acción / movimiento / animación | Tris totales |
|---|---|---|---|---|
| Partida real `?dev=1`, 11 bots | 60 | 1,1–1,8 | 0,12–0,16 / 0,01–0,03 / 0,03–0,14 / 0,55–0,8 / 0,35–0,7 | 4,2–4,6 M (sin bots: ~3,85 M) |
| Laboratorio, 12 bots, cámara siguiendo a uno | 60 | 1,1–3,6 | 0,1–0,3 / 0,05 / 0,1–0,2 / 0,6–1,1 / 0,6–1,0 | 4,0–4,5 M |
| Antes de optimizar (mismo laboratorio) | 41 | 7,2–8,4 | — | — |

- Distribución por frame en la partida real, 10 s, 11 bots (con la máquina cargada por los trabajos de Blender de
  otros agentes; carga media de 18–24 en 16 núcleos): media 2,2–2,5 ms, p50 2,1–2,2 ms, p95 3,4–5 ms,
  p99 5–7,7 ms.
  - Los picos coinciden con decisiones que recalculan ruta o buscan cobertura.
  - Las coberturas del nivel se proyectan al navmesh una sola vez al cargar.
  - Las poses de los bots se reparten entre frames.
- En dos partidas de un minuto en el juego real (297 y 346 disparos de bots) hubo **0** orígenes de disparo fuera de
  rango.
- Bots contra el jugador a 13 m (regular): 6 impactos en 8 disparos, todos al torso, con 21 de daño cada uno.

## 9. Problemas conocidos y siguientes pasos

**Ronda 4 (25-12-2026)**
- **WebGPU, comprobado a medias**: los seis soldados se dibujan sin avisos en la arena de pruebas con un WebGPU por CPU (11-12 texturas y 6 búferes de uniformes por
  sombreador). Falta verlo con una gráfica de verdad y en los mapas: capturas, partidas y medidas son en WebGL2.
- **Calle del Sol en WebGPU**: `engine.mjs info` avisa de 15 materiales del suelo y las fachadas (`*.lm`) con 17 texturas útiles, una más del límite. Es del mapa,
  no de los soldados, y ya pasaba antes de activarlos.
- **Escaleras**: vistas en tres tramos de Albanchez, subiendo y bajando; la suela o la puntera pueden cortar el canto unos fotogramas (cifras en MOVIMIENTO.md). Los bots no saltan muretes.
- **Muertes**: medidas en 176 caídas (88 por mapa, sin gráfica; `Ragdoll.js` antes → ahora). Pelvis a más de 25 cm del suelo, 34 → 2; tronco levantado más de 35°, 12 → 1;
  el pecho vuelve a subir más de 5 cm, 28 → 3 (máximo 15,8 → 6,4 cm); fusil a más de 30° de la horizontal, 8 → 0. En 21 de las 176 el fusil tarda más de 0,8 s en quedar
  tumbado (antes 59). Reposo a los 2,4 s de media.
- **Muertes, repaso de la ronda 5**: una espinilla que se quedaba de pie con la bota arriba acaba ahora de caer (`Ragdoll._vence`). En 320 caídas sin gráfica, pantorrillas
  levantadas más de 35° o pie a más de 30 cm, 25 → 14, ninguna ya en vertical; las que quedan descansan cruzadas sobre la otra pierna.
- **De cerca**: con la rodilla en tierra, la cinta de la rodillera se mete en el pliegue de la corva y se ve un corte dentado a menos de 0,6 m; la punta trasera de la hombrera
  queda algo separada de la espalda al apuntar; el borde del dibujo no baja de unos 2 mm.
- **WebGPU**: los cambios de la ronda 5 solo se han probado en WebGL2.

**Lo que no parecía real en la ronda 2** (barba, cejas, ojos, expresión, pliegues y manos se han rehecho en la ronda 4; se deja como historial)
- **La barba y el pelo siguen pintados.** Ahora tienen sombra propia y relieve fino, pero a 0,7–1,5 m la barba
  cerrada se lee como una superficie con grano, sin volumen ni pelos sueltos en el contorno de la cara. Lo
  siguiente serían 2–3 conchas con alfa sobre la zona de barba (en la malla del equipo, sin draw call nueva).
- **Cejas y pestañas**: tienen hebras y se recortan mejor, pero son tarjetas planas; de perfil o a 0,7 m la ceja
  sigue pareciendo pegada a la piel.
- **Ojos**: hay oclusión y reflejo, pero la esclerótica es algo clara y uniforme, no hay menisco de lágrima con
  geometría propia ni refracción del iris; de cerca la mirada se ve «de cristal». El borde húmedo del párpado está en
  el ORM; el grosor del párpado es el de la malla de MakeHuman (fino).
- **Caras sin expresión**: parpadean y mueven los ojos, pero la boca y las cejas no se mueven nunca.
- **Pecho oscuro al apuntar**: con los brazos delante del chaleco la oclusión de pantalla (del motor) y la poca luz
  de cielo que llega oscurecen mucho la zona; a la sombra, el frente del chaleco bajo el arma vuelve a leerse casi
  negro aunque el albedo ya es correcto. No es de la textura (se ve bien con los brazos bajados).
- **Tono a la sombra**: casi toda la luz del soldado en sombra viene del cielo (IBL), que es azul; por eso la tela
  gris se enfría. Con el gris neutro ya no parece pintura azul, pero la luz rebotada cálida de las fachadas apenas
  llega al soldado.
- **Tela**: los pliegues están en el mapa normal, no en la silueta; de perfil la manga y el pantalón son lisos. El
  ripstop solo se aprecia a menos de 1 m.
- **Manos**: dedos del clip (agarre de Mesh2Motion), no ajustados a cada empuñadura. Con la escopeta la izquierda
  va al guardamanos y con la pistola el agarre a dos manos queda creíble de frente
  (`r2_manos_escopeta_pistola.jpg`), pero los dedos no rodean el arma.
- **Animación a distancia**: más allá de 32 m la pose se actualiza a 20 y 15 Hz sin interpolar (interpolarla costaba
  0,4 ms más con 12 bots).

- **Partes del equipo con las caras hacia dentro** (resuelto el 23-12): portacargadores, cargadores y tapas de la placa
  delantera, bolsillos de las perneras, almohadillas de la diadema y anclajes del casco salían con el orden de los
  triángulos invertido, porque `frame_matrix(origen, derecha, normal, arriba)` es zurdo en la placa de delante y en
  otros marcos (determinante −1) y nadie invertía las caras. Se veían como cajas huecas y el horneado les daba
  oclusión 0 (negras). Ahora `place_bm` invierte las caras cuando la matriz refleja, y `check_orientation` (en
  `soldier_gear.py`) mira el volumen con signo de cada isla cerrada de todas las mallas (equipo, uniforme, botas,
  cabezas, ojos): la etapa geo y la exportación (LOD0) fallan si alguna sale hacia dentro; los LOD solo avisan.
- **Portacargadores**: desde el 23-12 son bolsas de tela con relleno (`padded_box_bm`: cantos redondeados de
  ~1 cm, cara abombada) con tapa que dobla sobre el canto y cae por delante (`flap_bm`); los cargadores quedan
  dentro. La costura y la cinta MOLLE son de textura (el material de equipo), no geometría.

**Otros**
- **Clips de Mesh2Motion**: calidad correcta pero modesta; sin transiciones de arranque/parada y con `turn_l/r`
  sin usar (§4.2: pasos de giro y carrera lateral resueltos por mezcla).
- **Pies en cuesta**: usan el plano de `groundNormal`, sin rayos. Probados en rampas del 25 % y del 49 % (26°,
  por debajo del tope de 30° de la planta): de pie, andando de frente y de lado, agachados y caídos, los pies
  apoyan sin flotar a simple vista (capturas `cuesta_*`), pero no está medido al centímetro. En escalones y
  bordillos (normal suavizada) un pie puede quedar unos centímetros hundido o en el aire, y la rodilla apoyada del
  clip agachado no se corrige. Albanchez aún no está publicado en `public/assets/env/maps/`: falta probarlo allí.
- **Navmesh**: se construye al cargar en unos 0,5–0,8 s y bloquea. Se podría serializar por mapa.
- **Voces**: `bot:voice` se emite, pero no hay voces grabadas (es tarea del audio).
- **WebGPU**: los materiales son NodeMaterial/TSL (`SoldierBodyMaterial`, `MeshStandardNodeMaterial`), sin código
  propio de WebGL; todas las medidas de esta página son en WebGL2.
- **Scripts antiguos**: `build_soldier.py` / `soldier_body.py` quedan como referencia; el juego no los usa.

## 10. Capturas (`docs/renders/characters/`)

**Ronda 5 (25-12-2026)**: `docs/renders/galeria/soldados_{escuadra,encare,carrera,rodilla,retrato,baja}.jpg`, 1920 × 1080, en el juego, WebGL2, calidad alta (Albanchez y Calle del Sol).

**Ronda 4 (25-12-2026)**, en el juego, WebGL2, calidad alta: `r4_caras.jpg` (las seis caras a 1 m, antes del aclarado de color), `r4_sombra_antes_y_ahora.jpg`
(Calle del Sol a la sombra; arriba la ronda 3, abajo la 4) y `r4_poses_albanchez.jpg` (quieto, apuntando, andando, rodilla en tierra, esprint y recarga).

**Ronda 2 (23-12-2026)**: antes (assets del 22-12, 19:52) y después (los publicados el 23-12, 00:57), misma
cámara, laboratorio `view=lineup&pose=aim&team=all`, `?quality=ultra`, WebGL2. Sombra: callejón (−40,5; −10), luz
ambiente 0,70–0,80 y sin sol directo. Sol: plaza (−2; −5) mirando al oeste, con el sol bajo de frente (en la plaza
(−2; 10) de la ronda 1 los soldados estaban a la sombra del naranjo).

| Archivo | Contenido |
|---|---|
| `r2_sombra_6m.jpg`, `r2_sol_6m.jpg` | Los seis a 6 m, a la sombra y al sol |
| `r2_sombra_1m5_lobos.jpg`, `r2_sombra_1m5_mixto.jpg`, `r2_sol_1m5_mixto.jpg` | A 1,5 m: chaleco con MOLLE, cantos y polvo en vez de la mancha negra; camuflaje a escala real |
| `r2_sombra_0m7_lobos_operador.jpg`, `r2_sol_0m7_lobos_operador.jpg` | A 0,7 m: cara (f4, barba cerrada), gorra con el camuflaje nuevo, manga con ripstop |
| `r2_sombra_0m7_cuervos_operador.jpg`, `r2_sol_0m7_cuervos_operador.jpg` | A 0,7 m: Cuervos (f3) con fusil de precisión |
| `r2_parpadeo_0m7.jpg` | Ojos abiertos / párpados cerrados (`blink: 1`) en la misma toma |
| `r2_oclusion_equipo.jpg` | Oclusión del equipo por variante (`gear_ao.py`) antes de invertir las cajas: el pecho deja de ser negro |
| `r3_equipo_sol.jpg`, `r3_equipo_sombra.jpg` | Cajas del derecho + portacargadores de tela con tapa + oclusión por variante, sin subida de negros: antes/después a 6 m y a 1,5 m, las seis variantes, al sol y a la sombra |
| `r3_portacargadores.jpg` | Detalle a 1,5 m: cajas ya del derecho pero rectas / bolsas de tela con tapa |
| `r2_manos_escopeta_pistola.jpg` | Agarre de la escopeta y de la pistola a 1,3 m (después) |

**Ronda 1 (22-12-2026)**: todas en el motor (WebGL2, `?quality=ultra`, 1920×1080 o más); las del pipeline anterior
están en `antes/` para comparar.

| Archivo | Contenido |
|---|---|
| `lobos_1m5.jpg`, `cuervos_1m5.jpg` | Cada bando a 1,5 m apuntando (cara, manos y equipo); 2880×1080, recortes sin escalar |
| `cara_0m7_lobos_operador.jpg` | Cara a 0,7 m: barba cerrada, gorra con visera nueva, cascos de radio |
| `gorra_0m9_tres_cuartos.jpg` | Gorra de tres cuartos (la visera sale hacia delante) y perfil de cara |
| `seis_variantes_6m.jpg` | Las seis variantes a 6 m en la plaza, poses mezcladas (texturas comprimidas BC7/BC5, 0 avisos de consola) |
| `lobos_10m.jpg` | Los Lobos a 10 m en el aparcamiento (laboratorio, mapa y luz reales) |
| `lobos_40m_callejon.jpg`, `lobos_40m_ampliado.jpg` | A 40 m (LOD1) en un callejón y en partida, con recortes ampliados ×4 y ×8 |
| `partida_lobos_10m.jpg`, `partida_lobos_40m.jpg`, `partida_cuervos_8m.jpg` | Partida real `?dev=1`: bots elegidos con línea de visión, vista del jugador |
| `cuesta_25.jpg`, `cuesta_49.jpg`, `cuesta_49_de_lado.jpg` | Rampas de prueba del 25 % y el 49 %: pies y pelvis con `groundNormal` (de frente y de lado) |
| `cuesta_49_andando.jpg`, `cuesta_49_agachados.jpg`, `cuesta_49_caidos.jpg` | 49 %: andando de lado, agachados y caídos inclinados con el suelo |
| `pistola_3p.jpg` | `bravo_pistol` en 3ª persona (fuente `tp`) empuñada a dos manos |

Las de cuesta son anteriores a la visera nueva (solo cambia la gorra de los dos operadores).
