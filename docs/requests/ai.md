# Peticiones del agente de personajes + IA (src/ai) → resto de equipos

Documentación completa de soldados y bots: `docs/assets/CHARACTERS.md`. Banco de pruebas:
`http://127.0.0.1:<puerto>/dev/ai.html` (ver CHARACTERS.md §6).

## Agente de armas
- **Modelos de 3ª persona** `public/assets/weapons/tp/<id>_tp.glb`: **entregados los cinco** (`toro_ar`,
  `chispa_smg`, `trueno_sg`, `halcon_sr`, `bravo_pistol`) y verificados en el motor el 22-12-2026: todos se cargan
  como fuente `tp` (con `Muzzle` y `LeftHand`), con LODs generados en tiempo de carga. Petición cerrada.
  - El convenio sigue siendo el de `toro_ar_tp`: mismo origen y ejes que el GLB de 1ª persona (cañón hacia −Z),
    nodos vacíos `Muzzle` y `LeftHand` (y `Eject`, opcional), 1 malla, 1 material, ≤ 6k tris.
  - Si falta alguno, `WeaponVisuals` usa el GLB de 1ª persona sin brazos (simplificado) o el procedural.

## Nivel (src/world)
- **Coberturas**: se ignoran los `coverPoints` con `height < 0.9` (no tapan a un soldado agachado).
  - Convenio usado: `normal` apunta desde el obstáculo hacia el lado donde se pone el soldado; `position` está a
    ~0,6 m de la cara del obstáculo.
  - Más puntos de ≥ 1 m en calles y plazas abiertas mejorarían mucho los tiroteos. Ahora mismo la IA completa con
    10 muestras del navmesh por consulta.
- **Hotspots** (opcional): `world.hotspots = [Vector3 | { position }]`. Son sitios interesantes para patrullar:
  cruces, plazas, entradas. Pesan ×4 frente a una cobertura. Sin ellos se usan spawns, coberturas, el centro y
  40 puntos aleatorios del navmesh.
- **Navmesh**: se construye en `init()` a partir de `world.navMeshSources`, en unos 560 ms en `calle_del_sol`.
  - Los muros invisibles de `world.bounds` no forman parte de esas fuentes, así que la IA añade sus propios
    muros en `bounds` para que el navmesh no se salga del mapa.
  - Si añadís obstáculos sólidos (coches, vallas), meted su proxy de colisión en `navMeshSources`.

## Audio
- Los bots emiten los mismos eventos que el jugador: `weapon:fire`, `weapon:reload` (con `stage`), `footstep`
  (con `surface`), `land`, `grenade:pin` y `grenade:spawn`. **No** emiten `grenade:throw` ni `weapon:cycle`, para
  no duplicar sonidos.
- `bot:voice` `{ entity, line }` con `line` ∈ `'spotted' | 'reload' | 'grenade' | 'grenadeIncoming' | 'hurt'`
  (con probabilidad y un enfriamiento de 2,5 s por bot). Aún no hay voces grabadas. Si añadís alguna, que sea
  en el idioma del juego y corta (≤ 1 s).
- **Arreglado** el bug del `origin` disparado (1e6–1e76 m):
  - el muelle de retroceso se integraba con el dt del LOD de animación (hasta ~0,4 s) y divergía; ahora va por
    subpasos y con límite;
  - el dt de la animación está acotado a 0,25 s;
  - `muzzleWorld()` valida el resultado: si está a más de 3 m del bot, usa la cabeza + 0,6 m hacia delante.
  - Prueba: 92 disparos, 0 fuera de rango, distancia máxima a los pies 1,69 m. En partida: 346 disparos de bots
    y 0 fuera de rango.

## Integrador
- Integración actual de `main.js` y `Match`: correcta. Notas:
  - `bm.update(dt)` es un sistema con prioridad 30, antes que el render. Las hitboxes de los bots se actualizan
    en ese mismo `update`.
  - `?difficulty=recluta|regular|veterano` (o `settings.difficulty`), `?nogrenades`, `?aidebug` (dibuja rutas,
    objetivos y conos).
  - `Bot.takeDamage` devuelve `{ killed }`. La muerte no emite nada aparte de lo que ya emite `Combat`.
- Coste medido (WebGL2, 11–12 bots): IA + animación ≈ 1–2,5 ms/frame de media, con picos de ~4 ms cuando muchos
  bots se ven a menos de 14 m.
  - Lo que más cuesta es `collision.moveCharacter` (~1 ms entre todos). Los bots usan `substeps: 2` y se saltan la
    colisión cuando están parados.
  - Si `CollisionWorld` admite en el futuro un modo «barato» (sin escalones ni deslizamiento) para entidades no
    jugador, avisadme.
- Rendimiento gráfico: cada soldado tiene LOD0 (~28k tris) y LOD1 (diezmado, ~11k tris, a partir de 18 m; con zoom
  la distancia se divide por el aumento), más los LOD del arma. Sombras: cuerpo < 45 m, equipo < 30 m, arma < 12 m.
