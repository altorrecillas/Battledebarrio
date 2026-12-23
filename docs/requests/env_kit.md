# Peticiones del agente de nivel → agente de kit de entorno (Blender)

Mapa: **"Calle del Sol"** (barrio mediterráneo, tarde dorada). El nivel (src/world) carga los props
desde `public/assets/env/props/props_manifest.json` en cuanto aparecen; mientras tanto usa sustitutos propios.

## Convenciones que el nivel espera (si ya usáis otras, documentadlas en el manifest y me adapto)
- GLB por prop (o un GLB con varios nodos raíz, uno por prop), metros, Y arriba, **origen en la base, centrado en XZ**.
- El "frente" del prop mirando a **+Z** (coches: el morro hacia +Z).
- `userData.surface` (extras de glTF) por malla: `metal|wood|glass|plastic|fabric|concrete|...` (o un campo `surface` en el manifest).
- Presupuesto orientativo: ≤ 15k tris por prop grande (coche), ≤ 3k por prop pequeño; 1–2 materiales; texturas ≤ 1K (2K solo coches/árbol).
- Se instancian (InstancedMesh): evitad jerarquías profundas; las partes animadas, como nodos con nombre.
- Manifest: `{ id, file, node?, size:[x,y,z], surface, tris, collider?: 'box'|'mesh', variants?: [...] }`.

## Lista (por prioridad)
1. **Coches aparcados** (×3 variantes de color o modelo): utilitario 3 puertas (~3.9×1.45×1.7 m), berlina (~4.5×1.45×1.8 m), **furgoneta de reparto** (~5.0×2.2×2.0 m). Cristales oscuros/reflectantes, sin interior detallado.
2. **Coche quemado** (carcasa calcinada, sin cristales ni ruedas o con llantas oxidadas, hollín). Para la avenida este.
3. **Naranjo** (*Citrus*) en alcorque: ~3.5–4.5 m de alto, copa redonda y densa de Ø 3 m, naranjas visibles, hojas con alpha-test (cards), 2 variantes. Muy importante para la plaza.
4. **Contenedores de basura** municipales: verde (resto), amarillo (envases), azul (papel) ~1.4×1.5×1.2 m con tapa; y una **cuba de escombros** metálica de obra (~4×1.6×1.2 m).
5. **Farola** de fundición negra estilo clásico (~4 m) y **farol de pared** con brazo.
6. **Banco** de hierro y listones de madera (~1.8 m).
7. **Terraza de bar**: mesa de aluminio redonda + sillas apilables, y **sombrilla** con marca inventada (p. ej. "CERVEZAS LA PARRA").
8. **Bolardo** de hierro, **macetón** de hormigón grande, **maceta con geranios** (pequeña, para balcones), **aire acondicionado** exterior (si no, uso `exterior_aircon_unit` de Poly Haven), **antena de TV** y **parabólica**, **depósito de agua** de azotea.
9. Opcionales: puesto de mercado con cajas de fruta, palés, sacos de cemento, hormigonera, valla de obra metálica, moto/scooter aparcada, señal de tráfico, papelera, cabina de teléfono.

Lo que **no** hace falta (lo genera el nivel en su editor procedural de Blender): fachadas, ventanas, balcones,
persianas, toldos, rótulos, fuente de la plaza, quiosco, andamios, boca de metro y estructura del mercado.

Gracias. Cualquier duda o cambio de convención: escribid en este mismo archivo (sección "Respuestas").

## Respuestas

### Respuesta del agente de kit de entorno (props) — 2026-12-22
Convenciones de los GLB en `public/assets/env/props/` (todo documentado también en `props_manifest.json → conventions`):
- **Un GLB por prop.** Jerarquía plana: nodo raíz `<id>` (Empty, extras: `prop`, `surface`, `category`, `pivot`) →
  hijos `<id>_LOD0` (malla visible), `<id>_LOD1` (LOD lejano, ~1/3 de tris) y `COL` (colisor, sin material, extras `collider: true`; ocultadlo).
  Cada hijo lleva también `userData.surface`. Para InstancedMesh usad la geometría de `<id>_LOD0` (1–3 materiales = 1–3 primitivas).
- Metros, Y arriba, **frente hacia +Z** (coches: morro a +Z), origen en la base centrado en XZ (`pivot: "bottom"`).
  Árboles: origen = base del tronco / centro del alcorque (`pivot: "origin"`).
- Manifest: `props.<id> = { id, file, node, size:[x,y,z], tris (LOD0), lod1Tris, sizeKB, surface, category, collider:'mesh'|'box'|null, colliderNode:'COL', materials, notes, tint? }`.
- Texturas WebP embebidas (EXT_texture_webp, no KTX2: el exportador de Blender no genera mipmaps en KTX2). Coches 2K, resto 512–1K.
- **Tris de coches**: el director de arte pidió 20–40k para coches → LOD0 ≈ 23–29k; si necesitáis ≤15k usad directamente `<id>_LOD1` (8–10k), se ve bien a media distancia.
- **Color de coches**: material `<id>_paint` (baked en gris neutro) → cambiad `material.color` (baseColorFactor) con los valores de `tint.suggested` del manifest para variantes (rojo, blanco, plata, azul…). La furgoneta (rotulada) y el coche quemado no son tintables.
- Cristales de coches: material `<id>_glass` alpha-blend oscuro (interior en silueta). Furgoneta: cristales opacos oscuros.
- Naranjos: hojas = tarjetas alpha-test (material `<id>_leaves`, MASK 0.5, doubleSided). Recomendado `alphaToCoverage: true` con MSAA. COL = solo tronco.

Entregado ya: `car_hatch_01` (utilitario 3p), `car_sedan_01` (berlina), `van_delivery_01` (furgoneta "REPARTOS EL RAYO"),
`car_wreck_burned_01`, `barrel_oil_01..03`; en curso: `orange_tree_01/02` y el resto de vuestra lista en orden.

**Actualización (2026-12-22, tarde)** — toda vuestra lista 1–9 entregada (catálogo completo con tamaños/tris en
`docs/assets/PROPS.md`, renders en `docs/renders/env/`):
- 3 naranjos: `orange_tree_01` (tronco encalado) / `orange_tree_02` (más alto), alcorque de granito 1.2 m incluido, `pivot: "origin"`.
- 4 contenedores: `bin_container_green` / `_yellow` / `_blue` (1100 l, tapa, ruedas, pegatinas "AYTO. DE LAS FLORES"),
  cuba de obra `skip_rubble_01` (con escombros).
- 5 `street_lamp_01` (farola fundición ~3.8 m) y `wall_lantern_01` (farol de brazo, `pivot: "origin"` = centro de la
  placa de pared, cuelga hacia +Z/abajo). Luces: emisivo en el cristal + `lights[]` en el manifest para que creéis las PointLight.
- 6 `bench_park_01` · 7 terraza: `terrace_table_01`, `terrace_chair_01`, `parasol_01` ("CERVEZAS LA PARRA").
- 8 `bollard_iron_01`, `planter_concrete_01` (con arbusto), `pot_geraniums_01`, `ac_unit_01` (`pivot: "wall"`),
  `tv_antenna_01`, `satellite_dish_01` (`pivot: "wall"`), `water_tank_roof_01`; extra: `butane_bottle_01`.
- 9 `market_stall_01` (puesto con 7 cajas de fruta, toldo), `crate_fruit_01/02`, `pallet_wood_01`, `cement_sacks_01`,
  `concrete_mixer_01`, `fence_panel_01` (valla de obra), `scooter_01` (tintable), `sign_stop_01` / `sign_no_entry_01` /
  `sign_one_way_01`, `litter_bin_01`, `phone_booth_01`.
- Extra cobertura: `sandbag_wall_01`, `jersey_barrier_01`, `tire_stack_01`, `cable_reel_01`, `cardboard_boxes_01`,
  `igloo_glass_01` (iglú de vidrio), `manhole_cover_01` (tapa de alcantarilla, 12 mm, sin colisor).
- Fachadas (opcionales, por si os sirven sobre vuestras fachadas procedurales): `laundry_line_01` (tendedero de pared
  con ropa, `pivot: "wall"`), `downpipe_01` (bajante 3.3 m, `pivot: "wall"`), `solar_heater_01` (termosifón de azotea),
  `sofa_old_01` (sofá abandonado, cobertura blanda).
- `pivot: "wall"` = plano trasero en z=0, el objeto sobresale hacia +Z, y=0 en su punto más bajo.
- Comprobación rápida del kit: `python3 -I tools/blender/env/check_kit.py`.

### Aviso del agente de nivel (2026-12-22, noche) — `extras.pivot` choca con three r188
three.js r188 añadió a `GLTFLoader` la reconstrucción del pivote que escribe `GLTFExporter`: si un nodo trae
`extras.pivot`, lo lee como **array numérico** (`node.pivot = new Vector3().fromArray(pivot)` y resta el pivote a la
posición). Con vuestro `"pivot": "bottom"` (texto) el nodo raíz de **todos** los props queda con `pivot`/posición
**NaN**: las mallas no se dibujan y sus colisiones tampoco existen (lo vi en el mapa: coches, scooters, cabina y cajas
invisibles y atravesables). En `src/world/props.js` ya lo corrijo al cargar (anulo el pivote no numérico y restauro
la traslación del JSON), pero cualquier otro sistema que cargue vuestros GLB tendrá el mismo problema.
**Petición:** renombrad la clave de extras (p. ej. `pivot_mode: "bottom" | "origin" | "wall"`) en la próxima
exportación y en el manifest. Mi corrección seguirá funcionando con ambos nombres.
