# Plan de los tres mapas de Miami Platja

Para «Battle de Barrio». Parte de las tres fichas (`ZONA_1_PLAZA.md`, `ZONA_2_CALAS.md`, `ZONA_3_BARRIO.md`), de los datos oficiales ya descargados y del código con el que se hizo Albanchez.

**Objetivo:** tres mapas distintos del mismo pueblo, de muy alta calidad e hiperrealistas.

Marcas: **[M]** medido o calculado por mí sobre los datos del disco · **[F]** viene de una ficha · **[P]** propuesta de diseño · **[S]** supuesto sin comprobar. Las coordenadas de juego se dan como (x, z), en metros.

---

## 0. Lo que hay que decidir

| # | Decisión | Recomendación | Coste de cambiarla después |
|---|---|---|---|
| 1 | Hora de cada mapa. Las tres fichas pedían media mañana: saldrían tres mapas con la misma luz | Plaza en **hora azul de la noche de Sant Joan**, Calas con **sol alto de mañana de septiembre**, Jaén en **mañana de febrero tras un temporal**. **Decidido el 25-12-2026 con la prueba de corte: plaza de noche; calas y Jaén, de día** | Bajo hasta el horneado final: solo cambian cielo, luces y horneado. Se enseña una prueba con las dos luces de la plaza antes de seguir (§6, prueba de corte) |
| 2 | Estado de la plaza | Verano de 2025, **antes de las obras** de 2026 | Alto: son otros suelos y otra isla central |
| 3 | Calas: rectángulo A (345 × 210) o B (292 × 200) | **A**, ampliando el lado del mar a x = +122: la repisa del cabo llega a x = 110 y se salía de la caja [M] | Medio |
| 4 | Límite del terreno jugable | Pasar de rectángulo a **polígono**. Calas y Jaén no se pueden cerrar bien con una caja | Es trabajo de motor: va el primero |
| 5 | Salidas de 6 contra 6 | **Acercarlas**: las de las fichas dan el primer contacto a los 18–23 s, contra unos 13 s en Albanchez [M] | Bajo |
| 6 | Tope de 60 MB por mapa | Cuenta todo lo que se baja al entrar en el mapa, menos lo común a todos (programa, armas, personajes, sonido) | Hoy Albanchez baja **198 MB** y Calle del Sol **139 MB** con esa misma cuenta [M]. No se llega recortando: hay que cambiar cómo se guardan malla y texturas |
| 7 | Orden | **Plaza, Calas, Jaén** | Bajo |

---

## 1. Identidad de cada mapa

### 1.1 Los cinco mapas juntos

| | Calle del Sol (hoy) | Albanchez (hoy) | **`mp_plaza`** Plaça de Tarragona | **`mp_calas`** Les Cales | **`mp_jaen`** Barri de Jaén |
|---|---|---|---|---|---|
| Momento | hora dorada | tarde de verano | **23 de junio, 21:45** | **15 de septiembre, 10:45** | **14 de febrero, 11:00** |
| Sol (azimut verdadero / altura) [M] | 245° / 22° | 245° / 40° | 304,8° / **−2,8°** (puesto) | 119,5° / **33,5°** | 143,4° / **28,2°** |
| Sol en ejes de juego (0 = −z, 90 = +x) [M] | — | — | resplandor en 2,5° | 83,9° | 104,8° |
| Cielo | cálido, limpio | limpio con cirros | franja naranja tierra adentro, azul hondo sobre el mar | azul limpio, cúmulos pequeños tierra adentro | nubes rotas de levante, claros, suelo mojado |
| Luz que manda | sol rasante | sol alto | **farolas, rótulos, escaparates, bombillas** | sol de frente a la roca + rebote de arena y agua | sol bajo entre nubes + reflejos en charcos |
| Paleta | ocre, teja | cal blanca, esquisto, teja | azul noche, ámbar, crema, cruz verde, letras azules | naranja de arcilla, turquesa, blanco, verde pino | goma azul, granate, salmón, teja naranja, gris mojado |
| Forma | callejones | cuestas y callejones de 3 m | gran plaza abierta que baja al mar por un eje | dos calas y un cabo, dos pisos de juego | retícula llana de calles anchas |
| Desnivel útil | poco | 38 m | 14 m (barranco a 10,7; plaza a 24,7) | 18 m (arena a 1–3; meseta a 15–19) | 6 m (casi llano) |
| Ritmo | rápido, corto | medio, vertical | **medio, por zonas de luz y sombra** | **largo, con francotirador** | **rápido, cuerpo a cuerpo** |
| Modo principal | duelo por equipos | duelo por equipos | **Duelo por equipos** | Duelo por equipos de distancia larga | **Todos contra todos** |
| Rasgo único | bar | iglesia y fuente | la Esfera encendida, la pasarela sobre la vía | el mar | el cráter y la torre submarina |
| Sonido | barrio | pueblo, campanas | verbena lejana, petardos sueltos, terrazas, grillos | oleaje, gaviotas, viento en pinos | goteo, canalones, persianas, gorriones |

### 1.2 Por qué estas horas

- **Plaza, noche de Sant Joan.** La avenida del Mar mira tierra adentro a 302,35° verdaderos y ese día el sol se pone a unos 302,3° (21:30) [M]: el resplandor queda **justo al fondo de la avenida**. Sin sol directo no hay un equipo deslumbrado, se ahorra dibujar las sombras del sol y las luces de los locales mandan. Es la imagen más distinta de lo que ya hay. A las 21:45 el cielo aún ilumina: se ve sin linterna.
  - Ninguna ficha tiene fotos de noche: el encendido (qué farolas, qué color, qué locales) es **supuesto** y se diseña.
  - Alternativa si no convence: 15 de septiembre, 10:15 (azimut 113,1°, altura 28,4°). La geometría sirve igual.
- **Calas, 10:45 de septiembre.** El sol da de frente al corte y entra de lado para los dos equipos. El agua turquesa necesita sol alto detrás de la cámara; de tarde el acantilado queda en sombra. Estado del paseo: el nuevo, inaugurado en marzo de 2025 [F].
- **Jaén, 11:00 de febrero.** Las fachadas buenas de la avenida miran a 124° y 143° [F]: ese sol les da de frente. Coincide con las imágenes de febrero de 2026: moreras desmochadas y segundas residencias cerradas. El suelo mojado aprovecha el sistema de charcos que ya existe y evita que parezca «otra mañana de playa».

### 1.3 Regla para que no se parezcan

Dos capturas cualesquiera de mapas distintos deben poder nombrarse **sin ver rótulos**. Se comprueba (§7, prueba 24). Para eso:

- Ningún pavimento principal se repite: rojo y losa gris en la plaza; crema, sauló y arena en las calas; goma azul, granate y panot en Jaén.
- Ningún árbol protagonista se repite: chopos y pinos inclinados · pino de borde y palmito · morera desmochada y pinar cerrado.
- Los coches comparten modelo, pero cambian colores, suciedad (sal, polvo, gotas) y densidad.

---

## 2. Coordenadas, recortes y datos

### 2.1 Giro de los ejes

El motor delimita el mapa con una caja alineada con los ejes, y casi todas las fachadas van giradas. Se **gira el mundo**: lado largo en z, origen en el centro del rectángulo, `y` = cota sobre el mar (**el mar está en y = 0**).

| mapa | centro E, N (EPSG:25831) | +x mira a (rumbo de cuadrícula) | +z mira a | caja de juego |
|---|---|---|---|---|
| `mp_plaza` | 326785,6 · 4541831,2 | 33,7° | 123,7° (mar) | x ±100, z ±150 |
| `mp_calas` | 327463,0 · 4542290,0 | 127,0° (mar) | 217,0° (Sirenes) | x −105 a **+122**, z ±172,5 |
| `mp_jaen` | 326013,0 · 4541009,0 | 130,0° (Alberti) | 220,0° (base suroeste) | x ±123, z ±142 |

Conversión, con β = rumbo de +x: `x = ΔE·sen β + ΔN·cos β`, `z = ΔE·cos β − ΔN·sen β`. Rumbo de cuadrícula = rumbo verdadero + 1,35° (convergencia calculada para la zona).

Consecuencias en el código:

- El minimapa supone que el norte es −z (`src/ui/hud/Minimap.js`, línea 309): hace falta un campo `norte` en la ficha del mapa.
- Las imágenes del terreno lejano se leen con x, z del mundo (`src/world/farTerrain.js`): hay que **volver a muestrearlas ya giradas**.
- El azimut del cielo se da en ejes de juego (tabla de §1.1).

### 2.2 Recortes exactos (EPSG:25831)

**Todos están dentro de lo ya descargado.** Origen de lo descargado: E 325200–328400, N 4540200–4543200, en `tools/world/miami_platja/raw/`.

**A · Detalle** (zona de juego + 60 m, rejilla de 50 cm):

| mapa | E | N | tamaño | con dato [M] | cotas |
|---|---|---|---|---|---|
| `mp_plaza` | 326540–327030 | 4541600–4542060 | 490 × 460 m (980 × 920 celdas) | 96,4 % | 0,2–28,9 |
| `mp_calas` | 327210–327720 | 4542020–4542560 | 510 × 540 m (1020 × 1080) | 69 %; el resto es mar | 0–24,4 |
| `mp_jaen` | 325760–326260 | 4540760–4541260 | 500 × 500 m (1000 × 1000) | 95,8 % | 4,4–31,3 |

**B · Anillo** (zona de juego + 350 m, para casas y suelo que se ven y no se pisan):

| mapa | E | N | con dato |
|---|---|---|---|
| `mp_plaza` | 326250–327320 | 4541310–4542350 | 66,7 % |
| `mp_calas` | 326920–328010 | 4541730–4542850 | 56,1 % |
| `mp_jaen` | 325470–326550 | 4540470–4541550 | 71,6 % |

**Esquinas de los rectángulos** (E, N):

- `mp_plaza`: (326716,3 4541997,6) (326965,9 4541831,2) (326854,9 4541664,8) (326605,3 4541831,2)
- `mp_calas`: (327275,3 4542215,4) (327483,0 4542491,0) (327650,7 4542364,6) (327443,0 4542089,0). Con la ampliación a x = +122, el lado del mar avanza 17 m a rumbo 127° (+13,6 E, −10,2 N); sigue dentro del recorte A.
- `mp_jaen`: (325827,5 4540979,3) (326010,1 4541196,8) (326198,5 4541038,7) (326015,9 4540821,2)

### 2.3 Qué archivo para qué

| dato | archivo | uso |
|---|---|---|
| Terreno 50 cm, 2025 | `icgc/mdt_litoral_50cm_2025.npz` | suelo, corte, repisa, barranco |
| Superficie 50 cm, 2025 | `icgc/mds_litoral_50cm_2025.npz` | alturas de cubiertas, copas, visibilidad |
| Terreno 50 cm, 2021 | `icgc/mdt_territorial_50cm_2021.npz` | rellenar tierra adentro donde el litoral no llega |
| Superficie 1 m | `icgc/mds_territorial_1m.npz` | lo mismo para casas lejanas. **No usarlo sobre el mar**: tiene ruido de −12 a +98 m |
| Ortofoto 25 cm, 2025 | `icgc/orto/…_<E>_<N>.jpg` (nombre = esquina suroeste, tesela de 1024 m) | plaza A: 326224_4541224 · plaza B: 326224_4541224, 326224_4542248, 327248_4541224, 327248_4542248 · calas A y B: las mismas cuatro · Jaén A y B: 325200_4540200, 325200_4541224, 326224_4540200, 326224_4541224 |
| Catastro | `catastro/A.ES.SDGC.{BU,CP,AD}.43093.zip` | huellas, número de plantas y parcelas. **Los números de portal y las direcciones no salen del disco** |

### 2.4 Horizonte (descargado el 23-12-2026)

En `tools/world/miami_platja/raw/horizonte/`; se rehace con `scripts/horizonte.py` y `scripts/horizonte_utm.py`.

| dato | archivo | uso |
|---|---|---|
| Relieve de 25 m, IGN | `mdt25_utm.npz` (E 305000–350000, N 4525000–4572000, mismo formato que los demás) | sierras y costa. Contra el terreno de 50 cm: mediana +0,17 m, p5–p95 de −0,5 a +0,9 m [M] |
| Ortofoto a 2,5 m/píxel, ICGC | `orto_2m5_<E>_<N>.jpg` (4 teselas de 8 km) | color del terreno de 0,5 a 6 km. Mar adentro viene en blanco: ahí va el mar del juego |

**Perfil medido** (con curvatura y refracción; sin contar edificios ni árboles) [M]:

| mapa | lo más alto | rumbo de cuadrícula | distancia y cota |
|---|---|---|---|
| `mp_plaza` | **6,3°** | 267° | 4,9 km, 571 m |
| `mp_calas` | **5,6°** | 263° | 5,6 km, 571 m |
| `mp_jaen` | **7,3°** | 278° | 4,2 km, 567 m |

- La sierra que cierra la vista es la **cercana**, a 4–6 km, no las de Colldejou y Llaberia. Ocupa del suroeste al noroeste (rumbos 225° a 345°), con un segundo pico hacia 315–330°. Detrás asoman las lejanas, más bajas.
- En la plaza, el fondo de la avenida (rumbo de cuadrícula 303,7°) también tiene sierra, a unos 4°. El sol se esconde allí **antes** que en el horizonte plano: a las 21:45 el resplandor sale por encima de la cresta. Ajustar hora y brillo del cielo con este perfil.
- Al este-noreste, la costa de Cambrils y Salou queda a ras de mar.
- Lámina: [horizonte.jpg](horizonte.jpg).

**No hay fondo marino**: se inventa a partir de la ortofoto (manchas oscuras de pradera submarina, claros de arena).

---|---|---|
| Terreno de 25 m | **E 305000–350000, N 4525000–4572000** | sierras y costa del horizonte. Cubre el cabo de Salou por el este, la Mussara por el norte y la costa de Vandellòs por el suroeste |
| Ortofoto a 2,5 m/píxel | **E 319000–335000, N 4534000–4550000** (6400 × 6400) | color del terreno de 0,5 a 6 km |

Con las posiciones que recuerdo (±1 km, sin verificar), las sierras de Colldejou y Llaberia quedan a 11 km y levantan **4,4–4,7°** sobre el horizonte; la Mussara, a 29 km, 1,9°. Son lo que cierra la vista tierra adentro. La costa de Cambrils y Salou queda a ras de horizonte.

El guion de Albanchez `descargar_mdt_wcs.sh` ya baja un MDT25; valdría cambiando recorte y sistema de coordenadas [S]. **No hay fondo marino**: se inventa a partir de la ortofoto (manchas oscuras de pradera submarina, claros de arena).

---

## 3. Trazado

### 3.1 Cifras que gobiernan los tres

- Camino a pie sobre el relieve: **12–16 % más largo** que la línea recta entre salidas [M].
- Esprint de 6,8 m/s. Los equipos se encuentran en `camino / 2 / 6,8`.
- Las fichas dan 6 salidas por mapa y modo; el motor trabaja mejor con lo que ya tienen los otros mapas: **12 de cada equipo y 16 de todos contra todos** [M].

| mapa | camino entre bases, fichas [M] | primer contacto | con salidas acercadas [M] | primer contacto |
|---|---|---|---|---|
| `mp_plaza` | 298–320 m | ~23 s | objetivo 200 m (sin medir a pie: las copas del modelo cortan el camino) | ~15 s |
| `mp_calas` | 193–320 m | ~19 s | **166–230 m** | ~14 s |
| `mp_jaen` | 232–259 m | ~18 s | **191–231 m** | ~15 s |

Ningún par de salidas enemigas se ve en ninguna de las dos versiones [M, con el modelo de superficie de 2025, que cuenta coches y copas]. Hay que repetir la prueba con el mapa construido.

### 3.2 `mp_plaza`

> Ya construida en volumen: lo decidido, lo medido y lo que se aparta del sitio está en §11.

Tierra adentro es −z; el mar, +z.

| carril | recorrido (x, z) | largo recto [M] | carácter |
|---|---|---|---|
| **Centro** | bases (22, −137) → plaza (20, −67) → avenida (15, −9) → cruce de Tortosa (20, 45) → pasarela (20, 134) | 284 m | rápido, iluminado, expuesto |
| **Sur** | patio-bar (−58, −92) → aparcamiento del súper (−82, −28) → supermercado (−50, −41) → edificio de servicios (−28, 23) → barranco (−73, 67 → −77, 123) → vía (−40, 137) | 269 m | oscuro, cubierto, sale por debajo de la pasarela |
| **Norte** | hilera (44, −125) → farmacia (70, −40) → jardines → bloque turquesa (borde, 85, 10) → paseo (75, 141) | 281 m | alterna patios y locales |

- **Enlaces:** Espenyals, Tortosa y uno nuevo entre tapias [P]. Ningún tramo de carril pasa de 60 m sin una salida lateral.
- **Alturas:** pasarela +6,3 m · azotea del súper +5,6 m · media azotea del edificio oeste +7,1 m · galería de servicios +4 m · escalera turquesa solo hasta el 2.º piso · fondo del barranco −10 m.
- **Interiores abiertos (6):** supermercado (el principal) · edificio oeste con escalera a oficinas · pizzería de la hilera · la Esfera · farmacia · bar de esquina sur. Distribución inventada: nadie los ha visto por dentro.
- **Coberturas:** coches en batería, murete de piedra de la terraza, gaviones de la Esfera, barreras de hormigón de la vía, contenedores, puestos y mesas de verbena [P]. Los setos ocultan, **no paran balas**.
- **Líneas largas que hay que cortar:** azotea oeste → pasarela, 250 m (peto alto: no se permite) · aparcamiento central, 180–200 m (setos, panel, escenario de verbena) · avenida, 160–170 m (furgoneta cruzada en Tortosa). Quedan **dos** de más de 80 m: avenida desde el cruce y Espenyals sur.
- **Objetivo central:** cruce de Tortosa. Allí se cruzan los tres carriles.
- **Luz como diseño:** tres niveles. Charcos de luz de farola en el centro, locales encendidos en el norte, penumbra en el barranco. Nadie debe quedar invisible (§7, prueba 17).

| salidas de partida | puntos (x, z) comprobados | arreglar |
|---|---|---|
| Equipo A | (22,5 −137,1) (−58,5 −89,1) (−83,4 −94,1) | (46,9 −140,2) está bajo copa: moverla |
| Equipo B | (75 141,6) (−40,1 136,6) (62 92) | (25,9 152,7) queda fuera de la caja; (−77 122,8), bajo copa |
| Todos contra todos | (79,9 −56,4) (−82,3 −27,6) (76,6 43,1) (−22,1 3,2) (−49,9 44,6) (−83,4 −94,1) (79,6 −127,2) (−52,9 −5,1) (−40,1 136,6) (21,7 83,4) | (−49,9 44,6) tiene un obstáculo de 2,6 m; (−22,1 3,2) y (79,6 −127,2), de 1,6 m |

**Fuera del límite.** Mar violeta con la línea del horizonte, luces de barcas y hogueras lejanas en la playa [P]; las dos torres y las palmeras que enmarcan la bajada; tierra adentro, avenida cortada por vallas, pueblo encendido y sierras recortadas contra el resplandor; ladera opuesta del barranco y casas de la avenida al suroeste; tapias y chalets al noreste.

### 3.3 `mp_calas`

El mar es +x; Vienesos, −z; Sirenes, +z.

| carril | recorrido (x, z) | largo recto [M] | carácter |
|---|---|---|---|
| **Bajo** | escalera de Sirenes (−60, 103 → 7, 117) → arena (38, 97) → repisa del cabo (62, 60 → 80, −107) → arena de Vienesos (58, −125) → escalera (29, −133 → −9, −122) | 471 m, 276 de ellos por la orilla | abierto, ruidoso, lento |
| **Medio** | tarima curva (−41, 75) → paseo (10, 40) → cabo (80, −29) → plazoleta → mirador (54, −164) | 365 m | curvo, entre troncos |
| **Interior** | fondo de Àncora (−63, 137) → Vaixell (−36, 51 → −36, −71) → rotonda (−38, −83) | 261 m | corto, tapias y coches |

- **La repisa del cabo no es tan cómoda como decía la ficha.** Entre la orilla y la cota de 4 m quedan **0,5 m en z ≈ 9, 3,5 m en z ≈ 0 y 18, y 4,5 m en z ≈ −72 y −81** [M]. Para jugar hay que tallarla a **3,5 m de paso mínimo** y poner escalones de 42 cm como mucho. Es una licencia de hasta 3 m en unos 20 m de orilla.
- **Bajada nueva en el cabo**, cerca de (94, −27) [P, no existe]. Sin ella hay unos 205 m sin subir. Estilo de obra: escalera metálica de andamio con red verde.
- **Alturas:** arena 1–3 m, paseo 15–19 m, terrazas de la urbanización +3 m, dos plantas de la torre en obras.
- **Interiores (6):** dos o tres casas blancas con salida a dos callejones · garaje de puertas granate, de Vaixell al paseo · restaurante de adobe · bajos y andamio de la torre · dos quioscos · paso inferior como túnel.
- **Coberturas:** en la arena, bloques caídos, barcas, patines de pedales y rocas cada 10–12 m; en el paseo, muros de parterre, bancos y pérgolas; en el interior, coches y tapias. **La valla de madera del borde no para balas.**
- **Líneas largas:** Vaixell, 117 m limpios (cortarla con furgoneta y obra, máximo 70 m) · mirador → cabo, 96 m · punta → cabo sobre el agua, 146 m, solo para francotirador. Quedan **tres** de más de 80 m: es el mapa de distancia.
- **Objetivo central:** patio de la piscina (28, −60), con la arena de cada cala como objetivo lateral.

| salidas de partida | puntos (x, z) comprobados | arreglar |
|---|---|---|
| Equipo A (Sirenes) | (−55,2 92,9) (−54,3 127,3) (−76,3 136,4) (59,3 131,9 en la arena) | (−70 96) tiene un obstáculo de 2,4 m |
| Equipo B (Vienesos) | (−57,6 −83,1) (−62 −70) (16,9 −150,4) (37,9 −132,5 en la arena) | (−46,7 −115,1) tiene obstáculo cerca |
| Todos contra todos | (40 91,3) (34,5 115,5) (59,3 131,9) (37,9 −132,5) (68,6 −5,4) (75,7 −65,8) (−37,6 −6,7) | (25,9 34,3) tiene un obstáculo de 2,9 m |

**Fuera del límite.** El mar se puede pisar hasta la cintura, a 10–15 m de la orilla (x hasta 122), con boyas amarillas y regreso forzado; después, agua hasta el horizonte. Al sur, bloques de 6–8 plantas sobre la punta: **se ven mucho desde la arena** y necesitan balcones de verdad. Al norte, playa larga de Penyals y costa hasta Salou. Tierra adentro, vía desmontada, pinos y sierras. Al suroeste, cabos bajos. En esa dirección hay una central nuclear a unos 9 km (posición de memoria); recomiendo no representarla.

### 3.4 `mp_jaen`

Alberti es +x; la base noreste, −z.

| carril | recorrido (x, z) | largo recto [M] | carácter |
|---|---|---|---|
| **Oeste** | Ciudad Real (−108, 60 → −108, −15 → −104, −91) → Granada | 289 m (**282 a pie**) | flanco largo, coches y patios |
| **Centro** | Conca → plaza y cráter (−8, −2) → esquina turquesa (6, −41) | 239 m | el choque |
| **Este** | avenida (40, 60 → 45, −6 → 48, −58) y, detrás, Alberti (105, 40 → 81, −54) | 253 y 299 m | reflejos, línea media |

- **Enlaces:** Còrdova, Málaga, Granada, García Lorca y Miguel Hernández, más una casa en hilera que une Conca con Ciudad Real [P].
- **Alturas:** borde del cráter +2,2 m · torre +3 a +5 m · terraza de los bajos +3,8 m · cubiertas del taller y del CAP +4 m · patio hundido −3 m. Las cubiertas de más de 8 m, cerradas.
- **Interiores (8 de los 11 de la ficha):** taller, bar turquesa, neoandaluz, pizzería, restaurante abandonado, oficina municipal, vestíbulo del CAP, casa en hilera. Los otros tres (lucernarios, bajos salmón, almacén), si sobra presupuesto.
- **Coberturas:** macetones con olivo, gaviones, muro de Alberti, marquesina, coches. **Las barreras de plástico no paran balas.**
- **Líneas largas:** Ciudad Real, 167 m · avenida suroeste, 155 m · Granada, 134 m · Còrdova, 112 m sin ningún obstáculo. Cortarlas a 60–70 m con autobús parado, contenedor de obra, grúa averiada y puestos plegados. Quedan **dos** de más de 80 m.
- **Objetivo central:** el cráter (tres bocas y torre encima).

**Polígono jugable** (51.800 m²) en ejes de juego [M]: (3,8 135,2) (−36,3 138,8) (−70,6 125,8) (−119,7 93,9) (−118,3 −10,4) (−118,5 −97,7) (−84,7 −102,5) (−54,3 −125,4) (−21,9 −139,6) (24,2 −139,1) (55,8 −118,6) (90,4 −108,5) (116,3 −31) (119,4 −17,9) (102,1 42,3) (85,3 87,7) (53,2 89,8) (21,9 89,9). Afinar a fachada.

| salidas de partida | puntos (x, z) comprobados | arreglar |
|---|---|---|
| Equipo A (suroeste) | (−55,9 95,2) (−75 95) (−22 121,6) (−9,7 111,3) (−13,5 122,3) | (−31,7 119,3) está bajo una copa o techo de 9,4 m; (−59,4 103,4) tiene un obstáculo de 2,5 m |
| Equipo B (noreste) | (−2,3 −103,8) (−40 −95) (−14,5 −93,5) (8,3 −94,4) (20 −114,7) | (19,9 −130,3) tiene un obstáculo de 4,1 m |
| Todos contra todos | (−28,8 12,4) (−111 84) (−108 −15,1) (−104,1 −91,4) (−31,8 −42,5) (54,6 −104,5) (81,4 −53,9) (105,3 −19,2) (89,1 36,2) (13,6 55,1) (44,5 −6) | (−14,3 42) está bajo el pinar; (54,6 −104,5) tiene un obstáculo de 2,4 m |

**Fuera del límite.** Glorieta del suroeste (−13, 195) y edificio redondo de ladrillo del noreste, modelados de verdad; nave del súper como cierre sur; pinar y muro tras Alberti; casas del otro lado de Ciudad Real; montes gris azulado. **El mar no se ve a pie de calle** [F]: se oye y se huele, no se enseña.

---

## 4. Biblioteca y presupuesto

### 4.1 Presupuesto por mapa

**Descarga (tope: 60 MB).** Parte de medidas sobre los mapas actuales: guardar la malla con posiciones de 16 bits, normales octaédricas de 8, UV de 16 y color y luz de 8 baja Albanchez **de 51,6 a 16,7 MB** y Calle del Sol **de 20,5 a 6,4 MB** [M, prueba de codificación; falta mirar el resultado en pantalla].

| partida | MB | de dónde sale |
|---|---|---|
| Malla del mapa, 700.000 triángulos únicos | 13,0 | 18,6 bytes por triángulo, lo que da Albanchez recodificado |
| Lightmap de 4096² | 10,5 | hoy 2,9 MB a 2048²; por cuatro serían 11,6. Un horneado final con menos ruido debería comprimir mejor [S] |
| Desgaste, rejilla de luz, datos de juego, navegación, minimapa | 3,5 | medido en Albanchez |
| Cielo | 4,5 | medido |
| Texturas: ~8 materiales cercanos a 1536² y ~10 a 1024² | 15,9 | 1,3 y 0,55 MB por material, medido al recomprimir |
| Objetos del kit | 7,0 | exige coches y árboles nuevos (§4.2) |
| Impostores | 3,0 | página propia `costa` |
| **Suma** | **57,4** | **margen: 2,6 MB** |

El margen es corto. Si algo se pasa, el orden de recorte es: ORM a la mitad, cielo a 6K, materiales lejanos a 512².

**Dibujo:**

| concepto | tope |
|---|---|
| Triángulos del mapa (únicos + módulos repetidos) | **900.000** (700.000 + 200.000) |
| Mallas del mapa | **150** (Albanchez: 155; cada una cuesta unos 15 µs por pase) |
| Texturas por sombreador | **16** en el respaldo WebGL2. Objetivo **14** en todo material nuevo |
| Bloques de uniformes por sombreador | 12 |
| Luces en tiempo real | 12, sin sombra (límite actual) |
| Tiempo de fotograma | **16,6 ms** a 1080p en Alta, RTX 3060 Ti |

**Triángulos únicos por mapa (700.000):**

| `mp_plaza` | | `mp_calas` | | `mp_jaen` | |
|---|---|---|---|---|---|
| edificio oeste, soportal e interior | 130 k | corte, repisa y bloques | 190 k | hileras de Conca y Ciudad Real | 170 k |
| casas sur y este | 90 k | urbanización blanca | 110 k | fachadas de la avenida | 140 k |
| hilera norte | 70 k | bloques de Vaixell y Àncora | 100 k | CAP, bloques grises y salmón | 90 k |
| supermercado | 70 k | entorno y telón sur | 75 k | suelos y bordillos | 75 k |
| bloque turquesa y servicios | 70 k | paseo, pérgolas, tarima | 55 k | interiores | 70 k |
| suelos y bordillos | 70 k | escaleras y bajada nueva | 40 k | cráter y torre | 45 k |
| entorno | 60 k | suelos | 40 k | entorno | 45 k |
| barranco y vía | 40 k | arena | 25 k | súper, muro y talud | 30 k |
| pasarela | 35 k | paso inferior | 20 k | suciedad y calcas | 20 k |
| la Esfera | 25 k | suciedad y calcas | 20 k | postes y cables | 15 k |
| suciedad y calcas | 25 k | cierres | 15 k | | |
| postes y cables | 15 k | mirador | 10 k | | |

### 4.2 Biblioteca común, por impacto visual

| # | Pieza | Mapas | Técnica | Triángulos (cerca / medio / lejos) | MB | Texturas |
|---|---|---|---|---|---|---|
| 1 | **Mar con orilla y espuma** | calas; plaza de lejos | `src/world/sea.js` nuevo. Superficie opaca para que funcionen los reflejos; el fondo se calcula dentro del sombreador con un mapa de profundidad y pradera; olas en malla cerca y en normal lejos; espuma según profundidad y vaivén; camino de brillos; plano hasta ~20 km. Fuera de las sombras | 30 k | 1,3 | ≤ 12 |
| 2 | **Pavimentos** | los tres | texturas propias generadas; relieve con paralaje, detalle cercano y muestreo sin repetición por celdas; bordillo y rigola en malla con canto romo | en el suelo | 1,3 / material | ≤ 15 |
| 3 | **Pino carrasco** (joven, inclinado, copa ancha, alto) | los tres | tronco con ramas de verdad y tarjetas de acícula; atlas común; tronco que sale de la acera; impostor lejos | 12 k / 3 k / impostor | 1,8 los cuatro | ≤ 10 |
| 4 | **Coches** (6 modelos, 3 de ellos actuales de los años 2010–20) | los tres | rehacer a 30.000 triángulos, atlas común de interior y detalles, color por instancia, **tercer nivel de detalle**. El motor ya admite `_LOD2` y `lod2_dist` | **30 k / 8 k / 2,5 k** (hoy 80 k / 15 k) | 3,2 los seis (hoy 4,2 cada uno) | ≤ 9 |
| 5 | **Fachada de costa:** persianas, toldos, barandillas, celosías, aires, tendederos | los tres | módulos repetidos por instancias; la persiana con lamas en malla a menos de 8 m; toldos en tres estados (abierto, medio, recogido) con tela gastada | 200–1.500 por módulo | 1,2 | ≤ 12 |
| 6 | **Roca, tierra roja y arena** | calas; barranco de plaza | malla esculpida sobre el LiDAR, proyección por tres ejes, capas según altura y pendiente; arena seca, húmeda y rastrillada en un material; huellas y restos en calcas | en el mapa | 2,6 | ≤ 14 |
| 7 | **Palmera washingtonia y canaria** | plaza, calas | corona de hojas en malla ligera, faldón seco, impostor | 9 k / 2 k / impostor | 1,0 | ≤ 10 |
| 8 | **Morera, chopo, ciprés, adelfa, palmito, lentisco, gramíneas** | según mapa | mismo atlas y misma página de impostores | 0,5–10 k | 1,5 | ≤ 10 |
| 9 | **Horizonte:** sierras, costa, pueblo lejano | los tres | terreno lejano existente, girado; casas lejanas sin caras de espaldas; luces de ventana en la plaza | 45–75 k | en texturas | ≤ 12 |
| 10 | **Mobiliario urbano:** farolas (6 tipos), bancos, papeleras, bolardos, contenedores, marquesina, señales | los tres | un atlas de metal y hormigón para todos | 300–4.000 | 1,5 | ≤ 9 |
| 11 | **Rótulos inventados, señales y calcas** | los tres | un atlas de 2048² por mapa. **Ningún comercio real** | — | 1,3 | ≤ 12 |
| 12 | **Playa y terraza:** sombrillas, hamacas, neveras, tablas, mesas | calas, plaza | tela en malla, color por instancia | 200–2.500 | 0,6 | ≤ 9 |
| 13 | **Postes, cables y barreras** | los tres | sistema de Albanchez con postes nuevos | 15 k | — | ≤ 9 |

Los MB de esta tabla no se suman enteros en cada mapa: **un mapa solo baja lo que usa**, dentro de los 7 MB de kit y los 15,9 MB de texturas.

### 4.3 Piezas propias, por impacto

**`mp_plaza`**
1. Encendido completo: farolas, rótulos, cruz verde, bombillas, interior del súper. Horneado directo e indirecto; emisivos con halo suave.
2. La Esfera: 25 k; lona crema y azul con luz por transparencia, estructura visible dentro.
3. Edificio oeste con soportal: 130 k; ventanas en banda granates, bazares con flotadores colgados.
4. Pasarela: 35 k; acero blanco con óxido, balaustre, rampas.
5. Supermercado: 70 k; lineales, cajas, cámaras y letras corpóreas inventadas.
6. Hilera norte en arco, local azul y terraza sobre murete.
7. Bloque turquesa con escalera a la vista.
8. Barranco con pinos altos y vía desmontada.

**`mp_calas`**
1. Corte de conglomerado con vetas, cárcavas, raíces y bloques caídos: 190 k.
2. Mar y orilla en su versión completa.
3. Urbanización blanca: callejones, escaleras exteriores, piscina.
4. Paseo nuevo: losa crema, sauló, valla de madera, tarima curva, pérgolas.
5. Escaleras de Vienesos y Sirenes, bajada de andamio, mirador del marco.
6. Bloque blanco largo con celosías, torre en obras.
7. Paso inferior con óxido y barandilla de balaustre.
8. Telón de bloques del sur.

**`mp_jaen`**
1. Plaza de goma azul mojada con cráter blanco: material con charcos y rebote azul horneado.
2. Torre submarina con toboganes y red.
3. Neoandaluz de ladrillo lobulado y balaustrada, junto al taller gris.
4. Las dos caras de la avenida: granate y losa contra círculos pintados.
5. Hileras de Conca y Ciudad Real: ocho colores de revoco, cobertizos, patios.
6. CAP con pérgola semicircular y patio hundido.
7. Autobús, grúa y contenedor que cortan líneas.
8. Glorieta y edificio redondo del fondo.

### 4.4 Qué se aprovecha del taller

- **Tal cual:** `lvl/geo.py`, piezas de `lvl/building.py`, `poli.py` y `base.py`, sistema de desgaste, rejilla de luz, impostores, navegación horneada, bancos de prueba (`engine.mjs`, `pares.py`).
- **Copiado y generalizado en `tools/world/blender/lvl_costa/`:** `level.py`, `datos.py`, `terreno*`, `casas_*`, `entorno_*`, `suciedad.py`, `vida.py`, `juego.py`. Tienen escritos a mano el nombre de Albanchez, su origen de coordenadas y sus rutas. **No se toca `lvl_albanchez/`**: es el mapa principal publicado.
- **No sirve:** iglesia, fuente, ayuntamiento, sierra.

---

## 5. En qué tienen que ser mejores que Albanchez

| Defecto de hoy | Qué se hace | Cómo se nota |
|---|---|---|
| Publicado **sin horneado final**, a 2048² (unos 5 texels/m): sombras azules y planas | Lightmap de 4096² y **10 texels/m o más**. No se publica sin horneado final | contacto y rebote de color |
| Baja 198 MB | Malla recodificada y texturas a su tamaño útil | 60 MB |
| Árboles como bolas o conos iguales; troncos lisos azulados | Ramas de verdad, 4 pinos distintos, corteza con relieve | la silueta contra el cielo |
| Muros lisos o «derretidos» de cerca | Detalle a menos de 2 m en **todos** los materiales alcanzables | pegarse a cualquier pared |
| Juntas rectas entre suelos | Mezcla por altura, restos acumulados, malla de transición | arena sobre losa, pinaza en rincones |
| Sin interiores ni luces de mapa | 6 a 8 interiores por mapa, con mobiliario y luz propia | cambia el juego y la luz |
| Coches de 80.000 triángulos con cambio seco | Tres niveles y transición difuminada | 40–60 coches a la vista |
| Calcas y carteles sin reverso | Lista de piezas sueltas en la prueba automática | nada flota |
| Huecos por los que se caía | Suelo de seguridad y recorrido automático de todo el polígono | 0 caídas |
| Objetos y salidas sin sitio | Sitio reservado en los datos **antes** de modelar | nada estorba en un carril |
| Puertas metálicas casi negras | Metal con reflejo de sonda y color comprobado | puertas legibles |
| Mapa rectangular con muros invisibles | Polígono y cierres físicos: valla, tapia, agua | se entiende dónde acaba |
| Materiales de un solo uso | Atlas por familia | menos mallas |

Y tres cosas que Albanchez no intenta:

- **El agua**, con orilla que moja la arena y reacciona a disparos y pasos.
- **Una noche** iluminada solo por el pueblo.
- **Suelo mojado** con rebote de color.

---

## 6. Orden y equipos

Reglas: 9 agentes por oleada como mucho; **cada archivo tiene un solo dueño por oleada**; lo compartido se pide al dueño por escrito; un único integrador. La gráfica se usa por turnos y se deja libre mientras se juega. Nada de subidas ni commits: van aparte.

### Oleada 0 · Motor y taller (9)

| | Encargo | Archivos (dueño único) |
|---|---|---|
| 0.1 | Límite por polígono, regreso desde el agua, norte del minimapa | `src/world/gameplay.js`, `src/ui/hud/Minimap.js` |
| 0.2 | Malla recodificada y lectura en el motor; materiales nuevos | `tools/world/recodifica.mjs` (nuevo), `src/world/materials.js`, `src/world/World.js` |
| 0.3 | Mar | `src/world/sea.js` (nuevo), `tools/world/miami_platja/fondo_marino.py` (nuevo) |
| 0.4 | Horneado de la luz **directa** de farolas, en lightmap, vértice y rejilla. Hoy solo se hornea su rebote | `tools/world/blender/bake.py`, `lightgrid.py` |
| 0.5 | Esqueleto del nivel y lectura de datos con ejes girados | `lvl_costa/{nucleo,datos,base,poli}.py`, `build_map.py` |
| 0.6 | Suelos: calles, aceras, bordillos, taludes | `lvl_costa/terreno*.py` |
| 0.7 | Casas: plan, piezas, cubiertas planas y de teja, interiores | `lvl_costa/casas_*.py`, `interiores.py` |
| 0.8 | Cielos y horizonte girados | `src/world/{sky,farTerrain}.js`, `process_hdri.py`, `process_fondo.py`, `lvl_costa/entorno*.py` |
| 0.9 | **Integrador:** fichas de los tres mapas, sonido por mapa y prueba de aceptación automática | `src/world/maps.js`, `src/audio/{Acoustics,Ambience}.js`, `tools/test/acepta_mapa.mjs` (nuevo) |

### Oleada 1 · Biblioteca de costa (9)

| | Encargo | Archivos |
|---|---|---|
| 1.1 | Pavimentos y asfaltos | `texturas/suelos.py`, `matlib_mp_suelos.py` |
| 1.2 | Muros: enfoscados, mampostería, ladrillo, bloque, celosía | `texturas/muros.py`, `matlib_mp_muros.py` |
| 1.3 | Roca, tierra roja, arena, suelo de pinar | `texturas/roca.py`, `matlib_mp_roca.py` |
| 1.4 | Pinos y página de impostores `costa` | `tools/blender/env/costa_pinos.py`, `impostores.py`, `src/world/{foliage,impostors}.js` |
| 1.5 | Palmeras y demás plantas (entrega modelos a 1.4) | `tools/blender/env/costa_plantas.py` |
| 1.6 | Coches a tres niveles, autobús, grúa, motos, bicis | `tools/blender/env/costa_vehiculos.py`, `src/world/props.js` |
| 1.7 | Mobiliario urbano, de playa y de terraza | `tools/blender/env/costa_mobiliario.py` |
| 1.8 | Persianas, toldos, barandillas, celosías, balcones | `lvl_costa/carpinteria.py` |
| 1.9 | Rótulos, señales y calcas; añade los `matlib_mp_*` a `matlib.py` | `signs_mp.py`, `decals_mp.py`, `matlib.py` |

**Prueba de corte (puerta de paso).** Un trozo de 40 × 40 m de la plaza, con un trozo de soportal, la Esfera, tres coches, un pino y suelo, terminado como si fuera el final. Dos horneados: hora azul y mañana. Con las capturas se eligen luz y acabado. **Ningún mapa empieza antes.**

### Oleadas 2, 3 y 4 · Un mapa cada una (9)

| | `mp_plaza` (2) | `mp_calas` (3) | `mp_jaen` (4) |
|---|---|---|---|
| .1 | ficha, terreno y suelos | ficha, terreno y paseo | ficha, terreno y suelos |
| .2 | edificio oeste y soportal | corte y repisa | plaza, cráter y torre |
| .3 | hilera norte y la Esfera | calas, orilla y fondo marino | avenida noroeste |
| .4 | supermercado | urbanización blanca | CAP, bloques y terraza |
| .5 | pasarela, vía y barranco | escaleras, bajada, mirador, paso inferior | hileras de Conca y Ciudad Real |
| .6 | bloque turquesa, servicios, casas sur y este | bloques de Vaixell y Àncora, torre en obras | interiores |
| .7 | encendido y rótulos | telón sur, costa y tierra adentro | charcos, reflejos y entorno |
| .8 | vida, suciedad y vegetación | vida, suciedad y vegetación | vida, suciedad y vegetación |
| .9 | juego: salidas, coberturas, sonido, cámaras, integración | juego e integración | juego e integración |

Cada agente escribe **solo su módulo** en `lvl_mp_<mapa>/`. Solo el .9 toca `level.py` y la ficha del mapa en `maps.js`.

### Cierre de cada mapa (4 agentes)

Unión y huecos → horneado final → rendimiento y descarga → revisión con ojos nuevos frente a la ficha, sin haber participado en el mapa.

### Por qué Plaza, Calas, Jaén

1. **Plaza:** es la zona principal del encargo. Estrena la noche y casi todo el mobiliario urbano.
2. **Calas:** la más diferente. Usa el mar ya probado de lejos en la plaza.
3. **Jaén:** la que más biblioteca reutiliza y la de menos riesgo técnico.

Si hace falta algo jugable cuanto antes, Jaén puede adelantarse: no depende del mar ni de la noche.

---

## 7. Pruebas de aceptación

Un mapa se da por terminado cuando pasan **todas**. Casi todas las hace `acepta_mapa.mjs`.

| # | Prueba | Cifra |
|---|---|---|
| 1 | Descarga al entrar, sin lo común | **≤ 60 MB** |
| 2 | Triángulos del mapa / mallas | ≤ 900.000 / ≤ 150 |
| 3 | Texturas y uniformes por sombreador, en WebGL2 | ≤ 16 y ≤ 12, sin avisos |
| 4 | Fotograma a 1080p en Alta, RTX 3060 Ti, 10 vistas fijas y 6 bots | mediana ≤ **16,6 ms** en la peor vista; percentil 95 ≤ 20 ms |
| 5 | Memoria de la gráfica | no más que Albanchez en la misma prueba; sin crecer tras 5 cambios de mapa |
| 6 | Errores de consola en 10 minutos de partida | 0 |
| 7 | Recorrido automático de todo el suelo cada 0,5 m | 0 caídas, 0 atascos |
| 8 | Superficie jugable alcanzable por los bots | ≥ 98 % |
| 9 | Salidas | 12 / 12 / 16; 0 pares enemigos a la vista; separación ≥ 1,5 m |
| 10 | Camino a pie entre bases | mediana ≤ 205 m, mínimo ≥ 150 m |
| 11 | Primer contacto entre equipos de bots, 20 partidas | mediana de 10 a 15 s |
| 12 | Equilibrio, 50 partidas de bots | cada lado gana entre el 42 y el 58 % |
| 13 | Uso de carriles | ninguno por debajo del 20 % del tránsito |
| 14 | Líneas de tiro de más de 80 m | ≤ 2 en plaza y Jaén; ≤ 3 en calas. Ninguna de más de 150 m entre suelos |
| 15 | Detalle de textura a 1,5 m | ≥ 512 píxeles/m en todo lo alcanzable |
| 16 | Lightmap | horneado final; ≥ 10 texels/m en suelos y muros de juego |
| 17 | Legibilidad de soldados a 40 m (sobre todo en la plaza) | contraste de luminancia con el fondo ≥ 1,3 : 1 en el 95 % de 500 posiciones |
| 18 | Fidelidad al relieve | suelo a ±0,15 m y cubiertas a ±0,3 m del LiDAR, salvo la lista de licencias |
| 19 | Fidelidad de planta | bordes de edificios a ±0,3 m del Catastro |
| 20 | Rasgos de la ficha | ≥ 22 de 25 en la plaza y proporción igual en los otros |
| 21 | Defectos visibles en 30 capturas | 0 piezas flotando, 0 caras sin reverso, 0 parpadeos, 0 repeticiones evidentes |
| 22 | Fin del mundo, 60 vistas desde el borde y las alturas | 0 cortes de terreno, 0 huecos hacia el vacío |
| 23 | Mar (calas) | orilla sin escalón visible; espuma sin repetición a 30 m; horizonte recto sin costura; ≤ 1,5 ms |
| 24 | Diferencia entre mapas | un revisor sin contexto acierta el mapa en 20 de 20 capturas sin rótulos |
| 25 | Repositorio público | 0 números de portal, matrículas, nombres, comercios reales o fotos ajenas |
| 26 | Créditos | ICGC (CC BY 4.0), Catastro y OpenStreetMap citados |

Los umbrales 11–13 y 17 son metas mías, no salen de medidas previas. Conviene **pasar antes la prueba a Albanchez** y corregirlos con lo que dé.

---

## 8. Riesgos y huecos

| Riesgo | Qué pasa | Qué se hace |
|---|---|---|
| **60 MB con 2,6 de margen** | Una partida que falle rompe el tope | Medir en la prueba de corte, no al final |
| **Precisión de la malla recodificada** | UV o calcas podrían bailar en mallas grandes. Solo he medido peso, no imagen | Comparar capturas en la oleada 0 |
| **La noche** | Luz horneada directa que hoy no existe; soldados difíciles de ver | Puerta de paso con alternativa de día lista |
| **Horneado final nunca terminado en Albanchez** | A 4096² en una gráfica de 8 GB compartida con las partidas no hay tiempo medido | Cronometrar en la prueba de corte; hornear por trozos |
| **El mar** | Pieza nueva y la más visible de las calas | Empieza en la oleada 0 y se prueba de lejos en la plaza |
| **Repisa del cabo** | 0,5 m de paso en un punto: hay que inventar hasta 3 m de roca | Tallar solo donde falta y anotarlo como licencia |
| **Sitio publicado** | Los recursos ocupan hoy unos 426 MB; tres mapas los llevan a cerca de 600. El límite de GitHub Pages es de 1 GB (de memoria) | Comprobar antes de publicar |
| **Máquina cargada** | Horneados, capturas y juego comparten gráfica | Turnos existentes; el juego manda |

**Lo que no se ha visto y será inventado:**

- Todos los interiores de los tres mapas y todo lo nocturno.
- Fondo del barranco de la plaza y traseras de manzana.
- Callejones de la urbanización blanca a pie de calle. La escalera de Sirenes solo se vio en imágenes de 2014.
- Interior de la plaza de Jaén: solo desde los bordes y desde el aire.
- Parte de la avenida de Barcelona noreste: las imágenes a pie son de 2018; la sección, de la ortofoto de 2025.
- Fondo marino y vista exacta de sierras y costa, hasta bajar los datos de §2.4.


---

## 9. Comprobado y sin comprobar

**Comprobado con los datos del disco:** recortes y cobertura; giro de ejes; cotas de salidas y obstáculos; visibilidad entre bases; caminos a pie (en la plaza y en parte de los carriles, las copas del modelo impiden medirlos y se da la línea recta); ancho de la repisa; posición del sol; peso real de los dos mapas publicados; ganancia al recodificar malla y texturas.

**Sin comprobar:** aspecto de la malla recodificada; tamaño real del lightmap a 4096²; coste del mar y de la noche; tiempos de horneado; triángulos de cada partida (son un reparto, no una medida); existencia de un cielo de licencia libre que sirva para la hora azul.

---

## 10. Prueba de corte (25-12-2026)

Trozo de 44 × 44 m de la plaza con las dos luces, misma geometría (`mp_corte_noche`, `mp_corte_dia`). No se publica: vive en el borrador. Capturas a 1920 × 1080 en `docs/renders/galeria/mp_corte_<noche|dia>_<vista>.jpg` y lámina con las dos luces en `mp_corte_noche_y_dia.jpg`. Todo medido en Alta a 1080p, WebGL2, RTX 3060 Ti, con otros procesos usando la CPU del equipo.

### 10.1 Lo medido

| | noche | día | tope de un mapa entero |
|---|---|---|---|
| Descarga del mapa | **67,1 MB** | **66,8 MB** | 60 MB: **no se cumple** |
| · texturas / piezas / mapa / impostores / cielo | 34,6 / 14,4 / 13,4 / 2,3 / 2,3 | 34,6 / 14,4 / 12,7 / 2,3 / 2,8 | |
| Triángulos del nivel | 361.433 | 361.287 | 900.000 |
| Mallas del nivel en el archivo | 80 | 79 | 150 |
| Con las piezas, todas las instancias | 918.548 | 905.049 | |
| Texturas del peor sombreador (sin sondas), general / materiales de costa | 10 / 9 | 15 / 14 | 16 / 14 |
| Bloques de uniformes | 9 | 9 | 12 |
| Texturas en la gráfica | 859 MB | 876 MB | Albanchez 1.307, Calle del Sol 1.175 |
| Fotograma sin bots, tres vistas | 3,2–4,4 ms | 7,0–8,9 ms | |
| Trabajo de la gráfica, sin bots | 5,3–6,6 ms | 7,3–8,7 ms | |
| Diez vistas con 11 bots: peor mediana | **12,3 ms** | **18,1 ms** | 16,6 ms: el día no se cumple |
| Diez vistas con 11 bots: peor percentil 95 | 24,3 ms | 34,5 ms | 20 ms: no se cumple ninguno |
| Lightmap de 4096²: suelo y muros a 10 texeles/m o más | 100 % (media, 25) | 100 % (media, 25) | ≥ 10 |
| Horneado final (4096², 256 muestras), con cola | 9 min | 6 min 12 s | |
| Suelo recorrido andando | 1.803 m², 0 caídas, 0 atascos | igual | 0 y 0 |
| Suelo al alcance de los bots | 97,4 % | 97,4 % | 98 %: no se cumple por 10 m² |
| Detalle de textura del nivel a 512 píxeles/m | 89,2 % | igual (mismas UV) | 98 % |

**Fluidez.** Un minuto de partida con 11 bots, el jugador recorriendo el mapa a 4,6 m/s, sin límite de fotogramas. Los dos mapas publicados, con la misma prueba, para comparar:

| | corte de noche | corte de día | Albanchez | Calle del Sol |
|---|---|---|---|---|
| Media | 10,6–10,9 ms | 16,4–16,6 ms | 17,6 ms | 16,8 ms |
| Media del peor 1 % de fotogramas | 24,5–28,2 ms | 34,7–36,4 ms | 38,6 ms | 36,0 ms |
| Fotogramas de más de 50 ms | 0 | 0 | 5 | 1 |
| El peor fotograma | 47,1 ms | 49,7 ms | 52,0 ms | 52,0 ms |
| Memoria de vídeo que añade el navegador entero | 2,0–2,2 GB | 2,1 GB | 2,7 GB | 2,6 GB |

(El corte se midió dos veces; los otros dos, una.)

### 10.2 Lo que enseña

- **La noche es la luz buena para la plaza**, por imagen y por coste: sin sol no se dibujan las sombras de las cuatro cascadas y se ahorran unos 6 ms por fotograma en partida.
- **De día manda la sombra del sol.** Por fotograma se dibujan unos 0,8 millones de triángulos en cámara y entre 1,5 y 2,2 millones en sombras. Los que más pesan son los pinos y los coches, no los edificios.
- **Un trozo de 44 m ya cuesta de día casi lo que un mapa entero de los publicados.** Hay que abaratar las sombras antes de construir calas y Jaén, que son de día.
- La luz directa de farolas horneada funciona: 262 lámparas y ninguna cuesta nada en la partida.
- El horneado final cabe en la gráfica de 8 GB y son minutos, no horas. Deja de ser un riesgo.
- La malla recodificada pesa 15 bytes por triángulo (el plan contaba con 18,6) y no se nota en pantalla.

### 10.3 Proyección al mapa entero

Estimación a partir de lo medido en el corte y del reparto de §4.1; no es una medida.

| | corte | plaza entera | tope | |
|---|---|---|---|---|
| Triángulos del nivel | 361 k | 740–780 k | 900 k | cabe |
| Mallas del nivel | 80 | 150–200 | 150 | **justo o se pasa**: 32 están en una sola tesela de 48 m |
| Malla | 5,2 MB | 11 MB | 13,0 | cabe |
| Lightmap de 4096² | 7,3–7,9 MB | 8–10 MB | 10,5 | cabe |
| Texturas | 34,6 MB | 38–42 MB | 15,9 | **más del doble de lo previsto** |
| Piezas | 14,4 MB | 17–19 MB | 7,0 | **más del doble** |
| Descarga total | 67 MB | **80–85 MB** | 60 | **no cabe sin recortes** |

### 10.4 Lo que cambia del plan

1. **El tope de 60 MB no sale tal como está repartido.** Recortes ya localizados: `detail` (6,4 MB; lo usan todos los mapas y debería contarse como común), `plaster` (3,2) y `terrace` (2,7), `roof_tiles` (1,0) y `corrugated` (0,6), que en la costa se pueden cambiar por materiales `mp_*` más ligeros. Con todo ello la plaza quedaría en unos 65–70 MB. **Hay que decidir** entre subir el tope a 70 MB o bajar materiales a 768².
2. Presupuesto de triángulos: edificio oeste con bazar, 155 k (el plan daba 130 k); Esfera con verbena, 46 k (25 k); entorno, 95 k (60 k). El total sigue cabiendo.
3. La prueba 4 mide con 11 bots y no con 6, y su percentil 95 no lo pasa ningún mapa: hace falta fijarlo con la medida de Albanchez, como ya avisaba §7.
4. En `entorno.py`, las tiendas del otro lado de la calle llevan interior y toldo. Más allá de 14 m los toldos son franjas planas: el toldo entero costaba 2.080 triángulos cada uno.
5. Las calcas de suciedad no llegan a 512 píxeles/m (van a 356). No se nota encima del pavimento; conviene dejarlas fuera de la prueba 15.

### 10.5 Qué corregir antes de hacer mapas enteros

**Primero (rendimiento y descarga):**

- Sombras del sol: nivel de detalle propio, más simple, para lo que solo proyecta sombra (pinos y coches), y cascadas lejanas que no se redibujen en cada fotograma.
- Coches: nivel cercano de 32.000 a 38.000 triángulos; bajarlo a unos 20.000 y adelantar el cambio de nivel.
- Agrupar mallas: `flat`, `steel` y los metales pintados de una misma tesela en un solo atlas.
- Los recortes de descarga del punto 1 anterior.
- Un tope de memoria y de tirones en la prueba de aceptación. Lo que se ha usado aquí es un guion aparte.

**Después (aspecto):**

- De noche, por fuera, la lona de la Esfera queda más blanca que cálida; por dentro está bien.
- Las fachadas de las tiendas de enfrente parecen hormigón visto: falta un enfoscado pintado más limpio.
- El rótulo colgante del bazar sale lavado de noche.
- La chapa blanca de los coches es plana de día: pide suciedad en los bajos.
- La sombrilla de la terraza va a 256 píxeles/m y el contenedor a 271: se ven blandos de cerca.
- Los soldados se pierden en la calzada oscura de noche, lejos de las farolas. **Falta pasar la prueba 17** (contraste a 40 m) con este horneado.
- Bots: no llegan a la tarima de la verbena ni a algunos huecos entre mesas.

**Sin comprobar:** WebGPU (todo lo anterior es WebGL2), otras calidades distintas de Alta, fugas de memoria al cambiar de mapa y sesiones de más de un minuto.

---

## 11. Trazado de la plaza (26-12-2026)

La plaza entera, 200 × 300 m, en volúmenes jugables y con luz de noche, lista para vestir. El trozo de la prueba de corte (§10) se conserva
tal cual y lo demás encaja con él. Los módulos están en `CONTRATO.md`; el plano, en el taller (`miami/plaza/plano.png`).

### 11.1 Lo decidido

- **Es la noche de San Juan.** La fiesta explica los cortes de calle y sirve para partir las líneas largas: en vez de muros inventados hay
  puestos, camiones de feriantes, vallas y coches.
- **La feria va en orden.** Dos calles de puestos paralelas a la carretera vieja, la del norte azul y la del sur roja, con hilos de bombillas
  en zigzag; un corro de mesas ante el escenario; una noria de 9 m como hito que se ve por encima de los tejados; una portada de luces en cada
  punta de la calle sur. El césped de las palmeras y el aparcamiento central quedan despejados, con los furgones en sus plazas.
- **Cada calle, su color:** norte azul, sur roja, avenida ocre, corro verde. Se sabe dónde se está sin mirar el mapa.
- **La hoguera es el centro del mapa.** Pila de 4 m con un muñeco arriba en el cruce con Tortosa, con 4,5 m o más libres alrededor y con dos
  focos cálidos. Sin encender: se quema a medianoche.
- **Filtros a tresbolillo** en la avenida del Mar, Tortosa, Barcelona y la explanada del súper: cada pieza sale de una acera y deja paso por la
  otra, siempre a escuadra con la calle.
- **Las salidas van mezcladas en profundidad.** De las doce de cada equipo, tres o cuatro están adelantadas; al reaparecer, el juego prefiere
  las que tienen al enemigo a 60 m o más y castiga las que quedan a su vista. Es lo que ha metido en juego el norte, la vía y los patios.
- **Las coberturas mandan sobre los bots.** Van donde hay sitios para cubrirse, así que su separación se fija por zonas (`REPARTO`): cada 2,7 m
  en el lado este, cada 7 m en el oeste. Su orientación decide además quién gana (`BALANZA`, §11.2).
- **Se entra en seis locales y se cruzan dos más:** súper, oficinas del oeste, pizzería, farmacia, bar de la esquina y la Esfera; y el horno
  de pan, que une Tortosa con el callejón del bloque turquesa, y los bajos de servicios.
- **Rasgos del sitio:** tendido sobre postes de hormigón, farolas de doble brazo inclinadas en las bocas, semáforos en ámbar, corazón de acero
  con su aparcabicis, plátanos en la avenida, pinos en la vía, y desde la pasarela el mar abierto entre dos torres.

### 11.2 Medidas

Medido sobre el mapa entregado (horneado rápido de noche). «Oficial» es `acepta_mapa.mjs`; lo demás, simulaciones sin navegador con el mismo código
del juego.

| # | Prueba | Pedido en §7 | Sale | |
|---|---|---|---|---|
| 1 | Descarga | ≤ 60 MB | 89,2 MB: texturas 36,7, mapa 31,8, piezas 16,0, árboles lejanos y cielo 4,6 | **no** |
| 2 | Triángulos y mallas del nivel | ≤ 900.000 / ≤ 150 | 572.246 y 122 en el archivo (el motor las parte en 214); con piezas, 842.993 y 347. Por encima de los 350.000 que se dio esta fase | sí en el archivo; en pantalla, **no** |
| 3 | Texturas y uniformes por sombreador | ≤ 16 y ≤ 12 | 14 y 9 | sí |
| 7 | Recorrido cada 0,5 m | 0 caídas, 0 atascos | 42.763 m², 0 y 0 | sí |
| 8 | Suelo al alcance de los bots | ≥ 98 % | 98,5 % | sí |
| 9 | Salidas | 12 / 12 / 16, ≥ 1,5 m, ninguna a la vista | 12 / 12 / 16, la más junta a 13,2 m, ninguna a la vista | sí |
| 10 | Caminos entre bases | mediana ≤ 205 m, mínimo ≥ 150 m | mediana 204 m, mínimo 87, máximo 284, los 144 caminos (con el buscador a 8.192 nodos). La oficial, con los 2.048 del motor, corta 54 | mediana sí, mínimo **no** |
| 11 | Primer contacto | 10–15 s | mediana 17,4 s en 400 partidas (la mitad central, de 14,4 a 22,9) | **no** |
| 12 | Equilibrio | 42–58 % | el lado de tierra gana 216 de 400 = 54 %; bajas 50,3 % | sí |
| 13 | Carriles | ≥ 20 % | oeste 39, centro 42, este 19 % (por cortes, el este da 22 en z = −20, 19 en z = 8 y 17 en z = 38) | **no**, por un punto |
| 14 | Líneas de más de 80 m | ≤ 2, ninguna de más de 150 m entre suelos | 133 grupos, 5.564 parejas de puntos, la más larga 213 m desde un piso alto; a ras de suelo, 76 grupos y 150 m. La oficial, con otros puntos: 142 y 213 m | **no** |
| 15 | Detalle de textura | ≥ 512 píxeles/m | lo cumple el 92,0 % de la superficie cercana | **no** |
| 16 | Lightmap | final, ≥ 10 texels/m | rápido, 3 texels/m: es de trabajo | **no** (toca en la fase 2) |
| 18 | Alturas contra el LiDAR | ± 0,3 m | 106 de 114 partes; en siete el LiDAR ve una copa de árbol y en otra un balcón | sí, con esa lista |
| 19 | Planta contra el Catastro | ± 0,3 m | peor borde, 0,27 m | sí |

Respecto a la primera versión entera de la plaza: el suelo que casi nadie pisa baja del 47 % al 26 %, las parejas de puntos que se ven a más de 80 m, de
8.974 a 5.564, el primer contacto, de 20,8 a 17,4 s, y el lado de tierra deja de ganar el 60 %.

El equilibrio sale de orientar las coberturas (`BALANZA`, en `pz_juego.py`): entre la feria y la avenida hay más puntos a resguardo del norte que del
sur. Mover las salidas o cerrar el embudo de la avenida no lo cambiaba (de 60 a 64 %). **Es un arreglo para los bots: el equilibrio entre personas no está
medido.** Con 40 partidas el resultado baila ± 15 puntos; hacen falta 400.

Topes de §7 que propongo cambiar para mapas de 200 × 300 m, con lo que enseña la plaza y lo que da Albanchez con la misma prueba:

- **Primer contacto: de 10–15 s a 20 s como mucho.** Albanchez da entre 16,5 y 18,0 y se juega bien. Bajar de 16 exigiría acercar más las
  bases, a costa de la prueba 10.
- **Líneas largas: de «dos de más de 80 m» a «ninguna de más de 150 m a ras de suelo».** Llegar a dos grupos pediría tapar calles enteras: cada pieza
  de más quita entre uno y dos. Lo que queda son rendijas entre puestos, azoteas y escaleras con la vista contada, y la pasarela.
- **Camino entre bases: la mediana (≤ 205 m) se mantiene; el mínimo baja de 150 a 85 m,** porque ahora hay salidas adelantadas a propósito. El juego
  las puntúa por la distancia al enemigo más cercano (hasta 60 m) y por si las ve; en 400 partidas nadie cayó en los cuatro primeros segundos.

### 11.3 En qué se aparta del sitio real, y por qué

| Sitio | Real | Aquí | Por qué |
|---|---|---|---|
| Avenida del Mar | recta despejada de 160 m | unas veinte piezas a los lados, la hoguera en el cruce y, entre z 62 y 70, un camión y un puesto doble a tresbolillo | era una línea de tiro de punta a punta |
| Plaza | aparcamiento y césped abiertos | feria, escenario y noria | 180–200 m sin nada donde cubrirse |
| Tapias | entre 1,2 y 1,9 m | muchas, a 2,25 m, y por encima no se puede andar | de pie se veía por encima; subido, medio mapa |
| Lindes | cerradas | 102 huecos de paso contando las cancelas | callejones sin salida por todas partes |
| Linde del extremo este (z 47–124) | pegada a la última casa | un metro más al este | por el callejón no cabían dos |
| Tapia de la avenida, acera este | dentro de la calzada según el Catastro | al borde interior de la acera | la acera quedaba detrás de la tapia |
| Azoteas del oeste y del súper, escalera del turquesa y galería de servicios | abiertas | pretil ciego con dos aspilleras, pantallas o celosías | desde ellas se dominaba el mapa |
| Pasarela | barandilla | mampara en los lados y armarios encima | lo mismo, con 250 m por delante |
| Horno de pan | el local no se sabe qué es | horno inventado, con dos puertas | el pasillo este solo tenía una entrada |
| Barranco | cauce abierto | doce matas de caña, gaviones, senda con bombillas y dos focos de obra | 100 m de punta a punta y sin luz |
| Vía | explanación vacía | restos de obra, barcas en seco y cuatro pinos | zona muerta |
| Mar | se ve tras pinar y bloques | abanico de 64° despejado y dos torres inventadas a pie de playa | es la vista que da nombre al sitio |
| Casas y comercios | – | colores, rótulos, interiores y matrículas inventados | ninguna casa es el retrato de una de verdad |

### 11.4 Sin resolver

- **Peso:** 89,2 MB de descarga antes de vestir nada. Para volver a 60–70 hay que rebajar entre 20 y 30 MB de texturas y piezas.
- **Mallas:** el motor trocea las de más de 15.000 triángulos, así que de las 122 del archivo salen 214.
- **Versión lejana:** las tripas del edificio oeste, el bazar y la Esfera se dibujan desde toda la plaza. El motor tiene que saber apagar una malla con la distancia.
- **Suelo que se pisa poco:** el 26 % sigue siendo de paso raro (patios del sur, vía y esquinas del norte) y las bajas se concentran entre la feria y el cruce.
- **El este, justo:** 19 % del tránsito, y el 17 % a la altura de z = 38.
- **Desde el centro de la plaza no se ve el mar:** lo tapan los filtros de la avenida y la pasarela (medido con rayos desde 4.262 puntos del suelo). Se ve desde
  la pasarela, la vía, el borde del barranco y el rellano alto del turquesa.
- **Luz provisional:** 49 farolas de prueba y horneado rápido. Falta la prueba 17 (soldado a 40 m), sobre todo en el barranco y en Tortosa.
- **Visto en las capturas y sin arreglar:** una copa lejana sin tronco flota ante el mar, a la derecha, desde la pasarela; las cancelas del paseo del mar son paños negros;
  camiones, furgones y género de los puestos siguen siendo cajas pintadas; en la avenida de Barcelona las piezas tapan la calle y hay poca luz.
- **Sin comprobar:** WebGPU, tiempo por fotograma (prueba 4), diez minutos de partida seguidos (6) y partidas con personas.

---

## 12. Plaza vestida y publicada (27-12-2026)

La plaza salió en la versión 0.47, de noche y en plena verbena. Un revisor la comparó después con la prueba de corte (§10) y con la
versión en volúmenes (§11), anduvo los tres carriles en los dos sentidos y jugó en los dos motores. Aquí está lo que se decidió y cómo queda
tras corregir lo que encontró. Las cifras son del mapa corregido, no del publicado en la 0.47.

### 12.1 Lo decidido

- **Las paredes no se quedan lisas.** 41 rincones con vida contra las tapias (`pz_patios.py`): barbacoa, tendedero, pila de lavar, leña, macetas, mesa puesta,
  buganvilla. Doce están donde uno se perdía, y cada uno es distinto para que sirva de seña. Son piezas sueltas y ninguna estorba el paso.
- **Tres pantallas de jardín en vez de una:** brezo, lamas y tapia baja, por turno.
- **El suelo se moja a rodales, no a manchas.** Película de agua de borde difuso que se seca por zonas de varios metros y **solo a cielo abierto**: el azul del mapa
  de desgaste vale 0 bajo techo y de 0,16 a 1 fuera. El motor y ese mapa van juntos: con uno viejo y otro nuevo el suelo sale mal.
- **Un halo solo se ve si se ve la lámpara.** Se comprueban hasta 40 por fotograma, solo los que caen en pantalla, y antes que nada los recién llegados.
- **Las caras que están en el mismo plano se hornean juntas** (`level.py`, `islas`): las vallas a rayas salían con rectángulos de distinta claridad.
- **El este se llena con coberturas más juntas** (`REPARTO`): cada 2,3 m en el sureste y cada 2,6 m en el centro este. Sube el tránsito sin tocar calles.
- **Los dos bandos, un poco más oscuros de noche** (`trajes` en `maps.js`), sobre todo el rojo: lo que fallaba a 40 m era que se confundían con las paredes claras.
  La diferencia de color entre ellos no baja (ΔE mediana, 27).
- **Los cortes de prueba siguen saliendo byte a byte iguales.** Lo nuevo va detrás de `ficha().id == 'mp_plaza'` o en módulos que solo usa la plaza.

### 12.2 Medidas

Con `acepta_mapa.mjs`, `legibles.mjs` y las simulaciones sin navegador de §11. Equipo: RTX 3060 Ti, 1920 × 1080.

| # | Prueba | Pedido en §7 | Sale | |
|---|---|---|---|---|
| 1 | Descarga | ≤ 60 MB | 78,8 MB: mapa 34,2, texturas 25,5, piezas 14,5, árboles lejanos y cielo 4,6 | **no** |
| 2 | Triángulos y mallas del nivel | ≤ 900.000 / ≤ 150 | 892.234 y 145 (el motor las parte en 261); con piezas, 1.263.856 y 472 | sí, por poco |
| 3 | Texturas y uniformes por sombreador | ≤ 16 y ≤ 12 | 9 (13 con sondas) y 9 | sí |
| 4 | Fotograma en Alta | mediana ≤ 16,6 ms; p95 ≤ 20 | peor mediana 5,7 ms, peor p95 36,7 en diez vistas con 11 bots; jugando 20 s seguidos no pasa (tabla de abajo). Albanchez tampoco cumple este p95 | mediana sí, p95 **no** |
| 5 | Memoria de la gráfica | no más que Albanchez, sin crecer | 1.596 MB contra 2.205 de Albanchez; tras dos idas y vueltas entre mapas, las mismas 434 geometrías y 360 texturas | sí, con dos vueltas y no cinco |
| 6 | Errores en 10 minutos de partida | 0 | ninguno en tres partidas de 3,5 minutos (WebGL2) ni en tres de 45 s (WebGPU Alta, WebGL2 Alta y Baja) | sí, a trozos |
| 7 | Recorrido cada 0,5 m | 0 caídas, 0 atascos | 42.719 m², 0 y 0 | sí |
| 8 | Suelo al alcance de los bots | ≥ 98 % | 98,5 % | sí |
| 9 | Salidas | 12 / 12 / 16, ≥ 1,5 m, ninguna a la vista | 12 / 12 / 16, la más junta a 13,2 m, ninguna a la vista | sí |
| 10 | Caminos entre bases | mediana ≤ 205 m, mínimo ≥ 150 m | mediana 205 m (207 en la oficial), mínimo 87, máximo 284, ninguno cortado | mediana, justa; mínimo **no** |
| 11 | Primer contacto | 10–15 s | mediana 17,3 s en 400 partidas (la mitad central, de 13,9 a 23,8) | **no** |
| 12 | Equilibrio | 42–58 % | el lado de tierra gana 227,5 de 400 = 57 %; bajas 51,0 % | sí, justo |
| 13 | Carriles | ≥ 20 % | oeste 39,1, centro 40,6, este 20,4 % (por cortes, el este da 25 en z = −20, 19 en z = 8 y 18 en z = 38) | sí, justo |
| 14 | Líneas de más de 80 m | ≤ 2, ninguna de más de 150 m entre suelos | 141 grupos, la mayor de 213 m desde un sitio alto | **no** |
| 15 | Detalle de textura | ≥ 512 píxeles/m | lo cumple el 85,4 % del nivel y el 24,2 % de las piezas sueltas | **no** |
| 16 | Lightmap | ≥ 10 texels/m | horneado final, unos 7,5 texels/m: lo cumple el 0,2 % | **no** |
| 17 | Soldado a 40 m | ≥ 1,3 : 1 en el 95 % de 500 sitios | 97,5 % de 740 sitios; bando azul 98,0, rojo 97,0 | sí |
| 18–19 | Alturas y planta | ± 0,3 m | sin repetir: calles, alturas y plantas de los edificios son las de §11.2 | – |

**Milisegundos**, en el mismo turno que Albanchez y con bots (media / percentil 95 / percentil 99):

| | Plaza | Albanchez |
|---|---|---|
| WebGPU, Alta | 5,8 / 7,3 / 9,3 | 7,9 / 9,7 / 11,2 |
| WebGL2, Alta | 6,9 / 9,0 / 11,1 | 9,6 / 11,5 / 13,2 |
| WebGL2, Baja | 5,8 / 7,8 / 9,3 | 7,0 / 8,7 / 9,8 |
| Memoria de vídeo, WebGPU Alta | 1.596 MB | 2.205 MB |

En cada tanda de 20 s la plaza da en Alta un único fotograma de más de 33 ms (40 en WebGPU, 50 en WebGL2); Albanchez, ninguno de más de 15.

Halos tapados que seguían encendidos 0,35 s después de saltar de un sitio a otro, con el mismo guion: de 96 de 219 a 2 de 97; a menos de 40 m, ninguno.

El equilibrio queda justo: con 400 partidas el resultado baila unos puntos (54, 55 y 57 % en tres tandas con cambios mínimos),
así que 57 % está dentro, pero cerca del tope de 58.

### 12.3 Sin resolver

- **Peso:** no baja de 60 MB sin quitar texturas; 25,5 MB son texturas y 14,5 MB piezas.
- **Detalle de cerca:** los muros se ven borrosos a menos de un metro. Falta una textura fina de revoco y más resolución en `mp_feria`, `mp_calcas` y `mp_grava`, y en sombrillas, mesas
  y contenedores.
- **Mapa de luz:** para llegar a 10 texels/m en 200 × 300 m haría falta un segundo mapa de 4096², y otros 14 MB de descarga.
- **Líneas largas y primer contacto:** igual que en §11; se mantiene la propuesta de cambiar esos topes.
- **Barranco:** los parches de hierba de la ladera aún tienen algún borde recto visto de cerca.
- **Repeticiones y remates:** las mismas toallas en muchos balcones y los mismos churretes en las cajas de los camiones.
- **Sin comprobar:** partidas entre personas. El equilibrio es de bots.
