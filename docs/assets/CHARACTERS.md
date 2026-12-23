# Soldados y bots — Battle de Barrio

Responsable: agente de personajes + IA.

| Ámbito | Ubicación |
|---|---|
| Código | `src/ai/**` |
| Assets | `public/assets/characters/**` |
| Herramientas | `tools/characters/**` |
| Capturas | `docs/renders/characters/` |
| Peticiones a otros equipos | `docs/requests/ai.md` |

![Ronda 2: Lobos a 1,5 m a la sombra, antes y después](../renders/characters/r2_sombra_1m5_lobos.jpg)
![Ronda 2: Cuervos a 0,7 m al sol, antes y después](../renders/characters/r2_sol_0m7_cuervos_operador.jpg)

## 1. Qué hay

- **Soldados realistas** (diciembre 2026, sustituyen al cuerpo estilizado de UBC): base humana **MakeHuman**
  (malla hm08 + targets, CC0) con el esqueleto **MPFB2 «game engine»** (53 huesos, nombres UE, CC0). Todo se
  construye por script en Blender 5.3 (`tools/characters/blender/build_human.py`) y en `python3 -I`
  (`tools/characters/synth_textures.py`); no hay add-ons ni código descargado.
  - **Cuerpo**: complexión de soldado (músculo 0,76, peso 0,55, altura 1,79 m). Manos con dedos de la malla base.
  - **6 caras** (`f1`…`f6`): mezclas de etnia/edad de MakeHuman restringidas a la cabeza (sin mover el cuello),
    con su piel fotográfica CC0, ojos (iris propio), cejas y pestañas en tarjetas con alfa, y barba/pelo
    procedimentales sobre la piel (rapado, corto, sombra de afeitado, barba corta o cerrada).
    - **Ronda 2 (23-12-2026)**: piel con más variación (nariz, orejas y mejillas más rojas y a manchas, moteado de
      hemoglobina, poros también en el color), labios con el borde del bermellón difuminado y menos saturados,
      borde del párpado con la raíz de las pestañas (arriba) y la línea de agua rosada y húmeda (abajo; rugosidad
      0,1 en el ORM), sombra propia de la barba según lo poblada que esté y relieve fino de folículos en la normal.
      Ojos con oclusión horneada (sombra bajo el párpado superior y en los lagrimales) y córnea de rugosidad 0,03
      que refleja el entorno. Cejas y pestañas teñidas del color de pelo de cada cara, con variación por hebra y un
      recorte alfa más nítido (las hebras finas sobreviven), y más resolución en el atlas (×3,5 y ×3).
    - **Parpadeo y mirada** (solo LOD0 y a menos de 12 m): 6 huesos nuevos (`eye_l/r`, `eyelid_up_l/r`,
      `eyelid_lo_l/r`, hijos de `Head` con la cabeza en el centro del globo) con los pesos del rig «default» de
      MPFB2 (CC0). Parpadeo cada 2–6 s (a veces doble) de 0,22 s y movimientos sacádicos cada 0,4–2,5 s; el párpado
      superior acompaña a la mirada vertical.
  - **Uniforme holgado**: la camisa y el pantalón no siguen la anatomía; son una envolvente convexa por secciones con
    holgura y caída, bajos del pantalón remetidos («blousing») sobre botas de caña alta, guantes con dedos.
    Pliegues geométricos de baja frecuencia + pliegues finos, costuras, pespuntes y ripstop en el mapa normal.
    - **Camuflaje «Barrio»** (propio, ronda 2): a escala real, en tres niveles. Manchas de tono medio de 8–12 cm,
      manchas oscuras de 4–7 cm y motas claras y oscuras de 1–3 cm alargadas en vertical, con contornos fractales y
      borde dentado de milímetros; tinta irregular dentro de cada mancha. Paleta desaturada: los Lobos en gris casi
      neutro (a la sombra el cielo ya lo enfría; con azul en la textura parecía pintado) y los Cuervos en arena.
      El mismo diseño se hornea en las piezas de tela del equipo (gorra, funda del casco).
    - Ripstop de 6 mm visible de cerca en color (+7 %), rugosidad (−0,05) y relieve; pliegues ×1,05 en general y
      hasta ×1,8 en codos, corvas e ingles, con oclusión de cavidad en el ORM; dobladillo cosido en los puños;
      polvo y desgaste más fuertes en rodillas, codos, bajos, puños y botas.
  - **Equipo** con albedo de nailon real (ronda 2): el negro de nailon y cuero queda en 0,03–0,06 lineal y el gris
    pizarra y el coyote bastante por encima, así que a la sombra ya no es una mancha negra. Materiales distintos en
    el horneado: cordura mate (rugosidad 0,86) con descolorido por zonas, cinchas MOLLE con trama fina y **canto
    satinado** (0,48) cada 25,4 mm, presillas cosidas con hilo claro cada 38 mm, pespuntes en los cantos, plástico
    inyectado algo brillante (0,4) con los cantos rozados, goma de suela (0,8), pintura del casco con desconchones
    y rozaduras. Desgaste claro en cantos y costuras; polvo en lo bajo y en las caras que miran arriba. La AO
    horneada oscurece el color solo un 25 % (antes 50 %, se sumaba a la del ORM).
  - **Equipo** reajustado a la nueva anatomía: portaplacas con portacargadores y bolsillo administrativo,
    faja, cinturón con hebilla y bolsillos, tirantes, collarín (tapa la unión cuello/uniforme), rodilleras, funda,
    cintas de muslo, bolsillos de pierna, radio, mochila; casco con raíles y soporte, gorra, cascos de radio (con y
    sin diadema), gafas balísticas, braga de cuello (subida o bajada) y pasamontañas de punto.
- **Dos bandos con tres variantes cada uno** (cara + equipo):

  | Variante | Cara | Cabeza |
  |---|---|---|
  | `lobos_asalto` | f1 (barba corta) | casco + cascos de radio |
  | `lobos_operador` | f4 (barba cerrada, 40-50 años) | gorra + cascos con diadema |
  | `lobos_fusilero` | f2 | casco + cascos, braga bajada, mochila |
  | `cuervos_asalto` | f5 | casco + braga subida + gafas, mochila |
  | `cuervos_operador` | f3 | gorra + cascos, braga bajada, radio |
  | `cuervos_fusilero` | f6 | casco + cascos + pasamontañas |

  - **LOS LOBOS**: camuflaje «Barrio» gris pizarra, equipo gris, brazalete cobalto `#2f6bff`, botas negras.
  - **LOS CUERVOS**: camuflaje «Barrio» árido, equipo coyote, brazalete óxido `#ff6a2a`, botas coyote.
- **30 animaciones** de Mesh2Motion (CC0) redirigidas al esqueleto nuevo con una **pose de referencia**: cada hueso
  del esqueleto (en reposo en A) se alinea por el arco mínimo con el hueso del origen (en T), en orden jerárquico, y
  el giro de la mano lo fija la línea de nudillos. Encima siguen las capas procedurales (apuntado de tronco y
  cabeza, IK de las dos manos sobre el arma, retroceso, reacciones, sincronía de pasos).
- **Bots completos** en `BotManager` (sin cambios de IA en esta entrega): navmesh, percepción, IA por utilidad,
  tres dificultades, armas reales e hitboxes por hueso (se recalculan desde los huesos del esqueleto nuevo).

## 2. Fuentes y licencias

| Pieza | Fuente | Licencia | Uso |
|---|---|---|---|
| Malla base hm08, grupos de vértices, esqueleto y pesos «game engine» | [makehumancommunity/mpfb2](https://github.com/makehumancommunity/mpfb2) (`src/mpfb/data`), descargado el 22-12-2026 | **CC0 1.0** para los assets (`LICENSE.ASSETS.md`; el código es GPL y **no** se usa) | Cuerpo, cabeza, esqueleto de 53 huesos, pesos |
| Targets de forma (582) | [makehumancommunity/makehuman](https://github.com/makehumancommunity/makehuman) `makehuman/data/targets` | **CC0 1.0** (`LICENSE.ASSETS.md`) | Complexión, etnia, edad y rasgos de las 6 caras |
| Pieles, ojos, cejas, pestañas | `makehuman_system_assets_cc0.zip` de [files.makehumancommunity.org/asset_packs](https://files.makehumancommunity.org/asset_packs/) | **CC0 1.0** (el propio paquete se publica como CC0) | Texturas fotográficas de piel (remuestreadas y enriquecidas), iris, tarjetas de cejas y pestañas |
| Animaciones | [Mesh2Motion](https://github.com/Mesh2Motion/mesh2motion-app), `static/assets/human/animations/*.glb` | Arte **CC0 1.0** (`LICENSE-CC0.MD`); el código de la app es MIT y no se usa | 30 clips redirigidos offline |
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

Créditos (opcionales): «Human base: MakeHuman / MPFB2 (CC0)», «Animations: Mesh2Motion (CC0)».

## 3. Assets (`public/assets/characters/`)

| Fichero | Contenido |
|---|---|
| `soldier_hr.glb` (5,4 MB) | Esqueleto de 59 huesos: los 53 de MPFB2 «game engine» (`root`, `pelvis`, `spine_01..03`, `neck_01`, `Head`, brazos/piernas/dedos UE) + 6 de ojos y párpados (`eye_l/r`, `eyelid_up_l/r`, `eyelid_lo_l/r`, sin pistas en las animaciones). Mallas skinned: `Outfit`, `Boots`, `Head_f1..f6`, `Eyes_/Brows_/Lashes_f1..f6` y todas las `G_*`, cada una con `*_LOD1` y `*_LOD2` (las pestañas solo en LOD0, las cejas hasta LOD1). Atributos POSITION, NORMAL, TEXCOORD_0, JOINTS_0, WEIGHTS_0. Sin materiales: los pone el runtime |
| `soldier_hr_manifest.json` | Triángulos por pieza y LOD, variantes, caras (piel, ojos, pelo, barba), puntos de referencia (altura de ojos…) y rutas de texturas |
| `soldier_hr_anims.glb` (1,75 MB) + `.json` | 30 clips en el esqueleto nuevo; el JSON trae duración, bucle, tipo, velocidad, dirección y `phase0` |
| `tex/uniform_{A,B}_color.webp` | Atlas del uniforme + botas por bando (camuflaje, costuras, polvo, desgaste); 2048² |
| `tex/uniform_normal.webp`, `tex/uniform_orm.webp` | Normal (pliegues, costuras, pespuntes, ripstop, cordones, suela) 2048² y ORM (AO horneada, rugosidad) 1024², compartidos |
| `tex/head_f{1..6}_color.webp` | Atlas RGBA de cada cara: RGB = piel fotográfica + barba/pelo/rubor/ojeras; A = 1 − 0,9·pelo (máscara suave de barba y cuero cabelludo, alfa con pérdida); 2048² |
| `tex/head_normal.webp`, `tex/head_orm.webp` | Normal de la cabeza (arrugas, surcos, poros, folículos de la barba) 2048² y ORM (AO, rugosidad por zonas y borde húmedo del párpado, máscara de SSS en B) 1024², compartidos (misma topología en las 6 caras) |
| `tex/body_normal.webp` (4096×2048), `tex/body_orm.webp` (2048×1024) | Los mismos normales y ORM de uniforme y cabeza juntos `[uniforme \| cabeza]`: es lo que carga el juego (4 texturas propias en el cuerpo, §4.1). Los sueltos se siguen generando como respaldo |
| `tex/gear_{A,B}_color.webp` | Atlas RGBA del equipo + ojos/cejas/pestañas por bando (alfa recortada); 2048² |
| `tex/gear_normal.webp`, `tex/gear_orm.webp` | Normal 2048² y ORM 1024² del equipo, compartidos |

Los ficheros del pipeline anterior (`soldier.glb`, `soldier_anims.*`, `soldier_manifest.json`, `textures/`) ya los
retiró el integrador. Desde la ronda 2 el juego carga `tex/body_normal.webp` y `tex/body_orm.webp` en lugar de
`uniform_normal`/`uniform_orm`/`head_normal`/`head_orm`, que se siguen publicando como respaldo (el integrador decide
si se quitan).

**Presupuesto** (triángulos de la variante, cuerpo + equipo, medidos en el motor):

| Variante | LOD0 | LOD1 (> 18 m) | LOD2 (> 45 m) |
|---|---|---|---|
| lobos_asalto | 38,2k | 10,2k | 3,0k |
| lobos_operador | 37,5k | 10,0k | 2,9k |
| lobos_fusilero | 42,6k | 11,3k | 3,3k |
| cuervos_asalto | 42,8k | 11,6k | 3,4k |
| cuervos_operador | 41,9k | 11,0k | 3,2k |
| cuervos_fusilero | 44,3k | 11,6k | 3,3k |

(23-12: +196 triángulos en LOD0 por los portacargadores de tela con tapa; en LOD1 la placa de atrás pasa de 900 y se
diezma más, −94.)

- **2 draw calls por soldado** (más el arma), como antes:
  - **cuerpo** (`SoldierBodyMaterial`, opaco): `Outfit` + `Boots` + `Head_fX`. UV u∈[0,1] = atlas del uniforme,
    u∈[1,2] = atlas de la cara; el shader elige por `step(1, u)`;
  - **equipo** (`MeshStandardNodeMaterial`, alpha test 0,5): piezas `G_*` + ojos, cejas y pestañas de la cara.
- Texturas en memoria de vídeo (con mipmaps, RGBA8): unos 300 MB para los 2 bandos y las 6 caras.

## 4. Runtime de personajes (`src/ai/character/`)

### 4.1 `SoldierAssets` y `soldierMaterials.js`
- `new SoldierAssets(engine)` y `await assets.load()`: carga `soldier_hr.glb`, las animaciones y el manifiesto.
  Lo comparte toda la partida. Las texturas se cargan al pedir los materiales (con la anisotropía del preset,
  `Assets.texture`).
- `VARIANTS = { A: [...], B: [...], FFA: [...] }`: `{ id, face, pieces }` (debe coincidir con `VARIANTS` de
  `build_human.py`). `variant.tone` se mantiene igual a `face` por compatibilidad.
- `variantsFor(team)`, `geometry(variant, lod)` → `{ body, gear, tris }` (lod 0, 1, 2; fusionadas y cacheadas),
  `instantiate(variant, team)` → `{ model, body, gear, bones, skeleton, geos: [lod0, lod1, lod2], mats }`.
- `mats` son clones propios por soldado (`ownMaterial` de `ambient.js`, con el IBL de la escena como `envMap`);
  `applyAmbient` / `setAmbient(k)` escalan su `envMapIntensity`. Los clones comparten nodos → un solo programa.
- `soldierMaterials.js`:
  - `SoldierBodyMaterial` (hereda de `MeshPhysicalNodeMaterial`) con un modelo de luz propio: difusa envolvente
    teñida en la piel (dispersión subsuperficial barata) y transluminiscencia a contraluz en orejas y nariz
    (máscara en el canal B del ORM de la cabeza). La tela lleva `sheen` (brillo de fibras) y especular baja; la piel,
    F0 ≈ 2,8 %. Donde el alfa del atlas de la cara marca pelo (barba, cuero cabelludo), la rugosidad sube a 0,62,
    la especular baja, aparece un `sheen` del color del pelo (brillo de fibras a contraluz) y se quita la
    dispersión de la piel: la barba deja de leerse como pintura brillante. Escribe metal/rugosidad normales →
    funciona con el SSR (MRT `metalrough`).
  - El entorno es el de la escena: con sondas locales (`scene.environmentNode`, `src/render/ReflectionProbes.js`)
    el material lo usa como `envNode` y refleja el sitio donde está (ver la cabecera de `ambient.js`).
  - `makeGearMaterial`: estándar con alpha test (la córnea es opaca y de rugosidad baja, horneada en el atlas). Sin
    retoque del color: la subida de negros que tuvo unas horas (23-12) se quitó al dejar las cajas del derecho, porque
    apenas cambiaba nada y agrisaba el plástico negro.
  - **Límite de 16 texturas por sombreador (WebGPU)**: el motor ya pone 12 en cada material iluminado (sombras,
    entorno, sondas…), así que el cuerpo solo puede leer 4 propias. Con los 6 atlas sueltos llegaba a 18
    (`tools/test/engine.mjs info` daba error). Desde la ronda 2 el normal y el ORM, que son comunes a todas las
    caras, van en un atlas doble `[uniforme | cabeza]` (`body_normal.webp` 4096×2048, `body_orm.webp` 2048×1024)
    que se lee con `u/2`: color del uniforme + color de la cara + normal + ORM = 4 → 16 en el cuerpo y 15 en el
    equipo. Si el manifiesto no trae `body_normal`/`body_orm`, `SoldierAssets` vuelve a los 6 sueltos.
  - Compresión en la GPU al cargar (`src/core/TextureCompressor.js`, del integrador): color y ORM en BC7 (el alfa
    de pelo de las cabezas se conserva), normales en BC5 pedidas con `_texture(file, srgb, normal = true)`. Las
    normales que el material lee a mano pasan por `normalTexel(lectura, textura)`, que rehace la Z. Una textura
    nueva que se lea en CPU se pide con `raw: true`; `?bc=0` lo apaga para comparar.
- `clips[name] = { full, lower, upper, meta }`, como antes.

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

**Capas de animación**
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
- **Malla**: LOD1 a más de 18 m (vuelve a LOD0 por debajo de 15 m) y LOD2 a más de 45 m (vuelve por debajo de
  40 m). Las distancias se dividen por el aumento de la mira, así que con zoom se ve LOD0.
- **Sombras**: el cuerpo proyecta sombra a menos de 45 m, el equipo a menos de 30 m y el arma a menos de 12 m.
- **Mixer**: los pesos de acción por debajo de 0,004 se fuerzan a 0, porque el mixer no evalúa acciones con peso 0.
- **Huesos**: las rotaciones procedurales no actualizan subárboles; hay un solo `updateMatrixWorld` por pose.

### 4.4 Armas en 3ª persona (`WeaponVisuals.js`)
- Busca el modelo en este orden:
  1. `assets/weapons/tp/<id>_tp.glb`, declarado en `manifest[id].tp` o detectado si existe el fichero.
  2. El GLB de 1ª persona sin brazos, retícula ni lente.
  3. El procedural de `WeaponModels`.
- Las partes se fusionan por material y se generan 3 LODs por agrupación de vértices con presupuesto
  (6000 / 1800 / 500 tris).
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

Requisitos: Blender 5.3 (`blender`), `python3` con numpy y Pillow (paquetes de usuario), Node para las capturas.
Con la GPU ocupada por otros procesos, `BDB_CPU=1` hace que Cycles hornee y renderice en CPU.
```bash
# 1) fuentes (CC0, solo datos) → tools/characters/_cache/  (MakeHuman/MPFB2, Mesh2Motion)
tools/characters/fetch_sources.sh
W=/tmp/bdb_human
# 2) geometría: cuerpo, esqueleto, uniforme, botas, 6 cabezas, ojos/cejas/pestañas, equipo, pesos, atlas UV (~6 s)
blender -b --factory-startup -P tools/characters/blender/build_human.py -- --stage geo --work $W
# 3) horneado: AO de uniforme y cabeza + atlas del equipo por bando (color/normal/ORM/alfa) (~5 min en CPU)
BDB_CPU=1 blender -b --factory-startup -P tools/characters/blender/build_human.py -- --stage bake --work $W
#    si solo cambia el equipo (p. ej. la visera), basta geo → bake → empaquetado → export: la geometría del cuerpo
#    y las cabezas es determinista (uniform.npz y heads.npz salen idénticos) y su AO no ve el equipo
#    si solo cambian colores o materiales del equipo, basta bake → empaquetado → export (el bake lee geo.blend);
#    para el uniforme solo: synth_textures.py ... --only uniform (~3 min)
# 3b) oclusión del equipo por variante (canal R de gear_orm; ~2 min en CPU, sin Cycles): tras cada bake
blender -b $W/bake.blend -P tools/characters/blender/gear_ao.py -- $W
# 4) síntesis de texturas de uniforme y caras (numpy, 2048²) (~10 min) y empaquetado WebP
python3 -I tools/characters/synth_textures.py --work $W --mh tools/characters/_cache/mh_sysassets/x --res 2048
python3 -I tools/characters/synth_textures.py --work $W --pack public/assets/characters/tex
# 5) exportación: LOD1/LOD2 (diezmado), soldier_hr.glb y manifiesto (~3 s)
#    --out <carpeta> exporta aparte; así se publica GLB + texturas a la vez y el juego nunca mezcla versiones
blender -b --factory-startup -P tools/characters/blender/build_human.py -- --stage export --work $W
# 6) animaciones: Mesh2Motion → esqueleto nuevo con pose de referencia (~1 min)
blender -b --factory-startup -P tools/characters/blender/build_anims.py -- --rig hr
```

| Script | Contenido |
|---|---|
| `hs_body.py` | MakeHuman: carga de hm08, targets macro (complexión) y de cara por variante (con Procrustes para no mover el cuello), proxies (ojos, cejas, pestañas), esqueleto y pesos MPFB2 |
| `hs_fields.py` | Campos 3D: ruido, coordenadas de miembros, pliegues (codos, rodillas, tobillos, entrepierna), costuras, camuflaje |
| `hs_outfit.py` | Uniforme holgado (envolventes convexas por secciones, caída, remetido del bajo, colisión con el cuerpo) y botas por secciones convexas con suela biselada |
| `hs_gear.py` | Equipo reajustado a la anatomía nueva (marcas de ojos, orejas, cuello, cintura, rodillas…), pasamontañas como tela tensa estrellada, braga con envolvente convexa |
| `hs_tex.py` | G-buffer UV en numpy: rasterizado, baricéntricas, tangentes, altura → normal por diferencias finitas en 3D, dilatado |
| `synth_textures.py` | Texturas de uniforme (camuflaje «Barrio» `camo_barrio`, costuras, dobladillos, ripstop, cordones, polvo, desgaste, cavidades de los pliegues) y caras (piel CC0 remuestreada, barba/pelo con hebras de ruido de gradiente, rubor a manchas, moteado, poros, labios, borde húmedo del párpado, arrugas) |
| `build_human.py` | Etapas geo / bake / export, variantes, LODs y manifiesto |
| `char_lib.py` | Utilidades de Blender (mallas, pesos, suavizado de Taubin, render de control) |
| `soldier_gear.py`, `soldier_bake.py` | Primitivas de equipo y materiales procedurales del atlas (del pipeline anterior, reutilizados) |
| `gear_ao.py` | Oclusión ambiental del equipo con rayos propios (`mathutils.bvhtree`), variante a variante: ocluyen solo el cuerpo, la cabeza de esa variante y sus piezas cercanas; si una pieza la llevan varias, el valor más claro. Escribe `tex/gear_orm_r.png` y el empaquetado lo pone en el canal R de `gear_orm.webp` (rugosidad y metal no cambian) |
| `retarget.py` | Redirección por delta de rotación de mundo con **pose de referencia** (`reference_pose`) |
| `build_anims.py` | Lista de clips, velocidad/dirección/fase y exportación (`--rig hr` → `soldier_hr_anims`) |
| `build_soldier.py`, `soldier_body.py` | Pipeline anterior (UBC), ya no se usa en el juego |

## 8. Rendimiento medido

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

**Lo que sigue sin parecer real (ronda 2, dicho con franqueza)**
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
