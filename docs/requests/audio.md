# Peticiones del agente de audio → resto de equipos

`AudioSystem` (src/audio) suena **solo** a partir de los eventos del bus. Lo que sigue es lo que
necesita de cada módulo para que todo suene en su sitio. Lista de sonidos, alias y mapeo completo
evento → sonido: `docs/assets/AUDIO.md`. Banco de pruebas: `http://127.0.0.1:<puerto>/dev/audio.html`.

## Integrador (main.js / Player / Combat / Match / Killstreaks) — cubierto
- `new AudioSystem({ engine, bus })` al arrancar, `setListener(engine.camera)`, `setVolumes(settings.volumes)`
  (`master, sfx, music, ui, ambience`), `unlock()` en el primer gesto y `update(dt)` cada frame (también en pausa). **Hecho.**
- `ui:menu {open}` → música del menú (arranca tras el primer gesto si el menú sigue abierto); `ui:pause {paused}` →
  filtro de pausa. **Hecho.**
- `player:*`, `footstep`, `land`, `impact` (con `dir`), `hit`, `kill`, `explosion` (`weaponId` `'mortar'|'barrage'` →
  explosión grande), `match:*`, `killstreak:*`. **Hecho.**
- `.gitignore`: `tools/audio/.venv/` (~11 GB en exFAT), `tools/audio/_cache/` y `tools/audio/_build/` ya estaban
  ignorados (confirmado por el integrador). **Hecho.**
- `player:mantle {player, height, position}` → `foot.mantle` / `foot.mantle_high` (`height > 1,1`); los pies los
  pone el `land` del final. **Hecho.**
- Interfaz: el audio pone sonidos de hover/clic a **cualquier** `button`, `a[href]`, `[role=button]`, `select`,
  checkbox/radio y `input[type=range]` del DOM (delegación en `document`). `data-sfx="none"` lo silencia en un
  elemento o en su contenedor; `data-sfx="back"|"confirm"|"toggle"|"error"` fuerza el tipo. Si además emitís
  `ui:click` etc. no suena doble (se deduplica).

## Agente de jugabilidad (src/weapons) — cubierto, solo notas
- **No llaméis a `audio.play()` para lo que ya emite eventos** (sonaría doble). El campo `sound` de los payloads
  se usa solo como respaldo si el audio no reconoce el arma.
- La corredera de la escopeta y el cerrojo del francotirador **tras cada disparo** los programa el audio desde
  `weapon:fire` (0,22 s / 0,42 s después, solo si `ammo > 0`), para jugador y bots por igual, alineados con las
  curvas del `Viewmodel` (bomba: retroceso a 0,22 s; cerrojo: levantar 0,42, atrás 0,52, adelante 0,77, cierre
  0,92 s). Por eso `weapon:cycle` se ignora. Si cambiáis `pumpDelay/pumpTime/boltDelay/boltTime`, avisadme.
- Recarga del francotirador: `stage:'bolt'` con `sub:'boltClose'` → cierre de cerrojo; sin `sub` → apertura.
  Escopeta: `stage:'magIn'` con `shell:true` → cartucho; `stage:'bolt'` → corredera.
- Casquillos: suenan con los rebotes reales que emite `FXSystem` (`fx:shell {position, speed, type}`); si no
  llegan (FX apagado) el audio pone un rebote genérico.
- `weapon:fire` acepta `hitPoint` (para no hacer silbido de bala si el proyectil se paró antes de pasar junto al
  oyente) y `ammo`.

## Agente de nivel (src/world)
Muy recomendable: emisores de ambiente en el mundo (si no existen solo suenan las capas estéreo y los
sonidos sueltos aleatorios alrededor del oyente).
```js
world.audioEmitters = [
  { sound: 'amb.fountain', position: new Vector3(...), volume: 1 },   // fuente de la Plaza Mayor
  { sound: 'amb.tv',       position: new Vector3(...) },              // ventana con tele/radio (a la altura de la ventana)
  { sound: 'amb.ac_unit',  position: new Vector3(...) },              // aires acondicionados en fachada
  { sound: 'amb.pigeons',  position: new Vector3(...) },              // palomas en una cornisa
];
world.indoorVolumes = [Box3, ...];   // opcional: interiores (bar, casa atravesable) → cola de disparo y reverb de interior
```
Cada emisor se activa cuando el oyente está a menos de su alcance (`radius` opcional; por defecto 26–48 m según el
sonido). Sin `indoorVolumes` el interior se estima con rayos (techo a < 14 m y paredes en 3 de 4 direcciones).

## Agente de personajes e IA (src/ai)
- Los bots deben emitir los mismos eventos que el jugador, con `isPlayer: false` y su entidad en `shooter`/`entity`:
  `weapon:fire` (`{ shooter, weaponId, origin, dir, isPlayer:false, ammo?, hitPoint? }`), `weapon:reload`
  (`stage`), `footstep` (`{ entity, position, surface, speed, sprint?, crouch?, isPlayer:false }`; superficie con
  `engine.collision.surfaceBelow(position)`), `land`, `grenade:spawn` (ya suena el lanzamiento).
  Con eso suenan posicionados (HRTF), con oclusión, capa lejana, retardo por velocidad del sonido y chasquido /
  silbido de bala cuando pasan cerca del jugador.
- Opcional: `bot:voice` `{ entity, line: 'reload'|'grenade'|'hurt'|'spotted' }` (no implementado: no hay voces).
- **Bug observado** (prueba en partida `?dev=1`, `tools/audio/game_check.mjs`): ~60 % de los `weapon:fire` de bots
  llegan con `origin` a distancias absurdas del oyente (de 1e6 m a 1e76 m, creciendo en cada disparo del mismo
  bot). El origen sale de `SoldierAvatar.muzzleWorld()` (`weapon.tpl.muzzle` × `weapon.root.matrixWorld`), así que
  parece una `matrixWorld` del arma que se acumula o no se actualiza (¿avatar oculto / LOD?). El audio ya se
  protege (si `origin` está a > 4 m de `position`/`shooter.position` usa la posición del bot), pero los
  fogonazos/trazadoras de FX y la dirección `dir` de esos disparos también salen mal.

## Peticiones nuevas (2026-12-22, banco grabado y espacio sonoro)

### Mundo (src/world, mapas) — aberturas de las zonas
`Acoustics.js` ya usa `world.rooms` (gracias). Para la **transmisión por puertas abiertas** (un sonido de dentro
se oye por la puerta aunque la línea directa la tape la pared) solo faltan las aberturas de cada zona:
```js
// en el JSON del mapa, por zona (opcional): puntos [x,y,z] o cajas {min,max} del hueco (puerta, arco, ventana grande)
{ "id": "bar", "kind": "interior", "min": [...], "max": [...], "probe": [...], "openings": [[12.4, 1.2, -3.0]] }
```
y en `World.js` pasarlas tal cual: `openings: (r.openings || []).map(v)` (o las cajas). Sin ellas el audio sigue con
la oclusión progresiva por rayos laterales. Para **Albanchez**: `world.id = 'albanchez'` (o `world.data.id`), sus
zonas con el mismo formato (`street` para los callejones, `plaza` para placetas y eras, `interior` para casas
entrables) y, si hay pilar o fuente, un emisor `{ sound: 'amb.pilar', p: [x, y, z] }` en `audio.emitters`
(sonido grabado de chorro de agua, alcance ~40 m). Todo funciona también sin zonas ni emisores.

### Física (src/physics/CollisionWorld.js + materials.json) — superficies de pisada
Hay pasos grabados propios para **adoquín** (`cobble`) y **grava** (`gravel`), pero `SURFACES` no tiene esas
etiquetas y `materials.json` manda `cobble/paving/curb/stone → concrete` y `gravel → dirt`. Si añadís `cobble` y
`gravel` (y los mapeáis en los materiales del adoquín, las piedras de la calle y la grava), el audio los usa sin
más cambios; los impactos de bala los tratan como hormigón y tierra. Sinónimos aceptados: `adoquin`, `stone`,
`sett`, `grava`, `sand`, `sidewalk`, `paving`.

### FX (src/fx) — superficie del rebote de casquillo (opcional)
`fx:shell {position, speed, type}` → si añadís `surface` (la del rayo con el que ya calculáis el rebote), el audio
la usa directamente; sin ella hace su propio rayo corto hacia abajo (≤ 12 por segundo). Suenan distintos sobre
piedra/baldosa, metal, madera y tierra/hierba.

### Armas (src/weapons) — instante de dos eventos de recarga
Dos eventos llegan cuando la animación ya ha hecho la mitad del gesto, y el sonido grabado (que empieza con el
gesto) queda ~0,1–0,15 s tarde:
- Precisión (`boltmag`): `stage:'bolt', sub:'boltClose'` sale en `boltClose` (2,45 s), pero el empuje del cerrojo
  va de 2,27 a 2,40 s → emitirlo en `boltClose − 0,18`. (Lo mismo, más leve, con `sub:'bolt'`: levantar empieza en
  `bolt − 0,15`.)
- Escopeta (`sgEnd` con bomba): el evento `bolt` sale a 0,54 s, cuando el retroceso de la bomba (0,40–0,54) ya ha
  terminado → emitirlo a 0,40 s.
Si preferís no moverlos, basta con añadir al payload `lead: <segundos que lleva ya el gesto>` y el audio lo
compensa.
