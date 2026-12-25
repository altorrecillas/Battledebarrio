# Motor de movimiento de los soldados

Los soldados no reproducen clips en bucle: cada décima de segundo se busca, en una base de capturas de personas reales, el
fotograma cuya pose y cuyo futuro más se parecen a lo que el bot quiere hacer (*motion matching*), se salta a él por inercia
y encima se ponen los pies en el suelo de verdad, el arma en las manos y los gestos.

| Pieza | Archivo |
|---|---|
| Une el motor con el esqueleto (huesos, dedos, arma, cargador, auxiliares) | `src/ai/character/motion/Motor.js` |
| Piernas y tronco: consulta, saltos, ritmo, zancada, raíz visible | `src/ai/character/motion/Locomotor.js` |
| Lectura de la base y características de búsqueda | `src/ai/character/motion/BaseMovimiento.js` |
| Búsqueda | `src/ai/character/motion/Buscador.js` |
| Transición por inercia | `src/ai/character/motion/Inercia.js` |
| Esqueleto plano e IK | `src/ai/character/motion/Cuerpo.js`, `mate.js` |
| Pies clavados, cuestas y escalones | `src/ai/character/motion/Pies.js` |
| Arma, brazos, cabeza, retroceso, recarga, granada, gestos, respiración | `src/ai/character/motion/CapaArma.js` |
| Cómo se coge cada arma | `src/ai/character/motion/armas3p.js` |
| Cargador suelto (parte la malla del arma) | `src/ai/character/motion/Cargador3p.js` |
| Granada y cartucho en la mano | `src/ai/character/motion/EnMano3p.js` |
| Constructor de la base (Python) | `tools/characters/motion/construye_base.py` |

**Activarlo.** `SoldierAvatar` busca `public/assets/characters/movimiento.bdm`. Si está, manda el motor; si no, siguen los clips
antiguos (`soldier_hr_anims.glb`), que también se quedan para las muertes. `?mov=0` fuerza los clips y `?mov=<url>` prueba otra base.

## 1. Construir la base

```
nice -n 10 python3 -I tools/characters/motion/construye_base.py \
   --fuentes tools/characters/motion/seleccion_100style.json --fuentes tools/characters/motion/seleccion_accad.json \
   --salida <carpeta temporal>/movimiento.bdm --trabajo <carpeta de caché> --mb 6 [--ver <carpeta de tiras>]
```

Con esas dos listas (elegidas a mano, tramo a tramo) salen 1.743 s, 219 clips y 3,55 MB en medio minuto. `fuentes.json` es la lista en
bruto, por si hay que volver a elegir. Se pueden dar varios `--fuentes`: se suman y comparten el tope de tamaño. Lee `.bvh` y `.glb` de cualquier esqueleto con dos
piernas y una columna (reconoce los nombres de UE, Mixamo, CMU, 100STYLE, LAFAN, ACCAD y Blender `DEF-`), también dentro de un
`.zip` sin extraerlo. Pasos: redirección a `soldier_hr.glb` → raíz suavizada → contactos → pies clavados → 30 Hz → etiquetas →
criba por cobertura (velocidad, dirección, giro, cambio de velocidad y postura) → `.bdm`.
Para cambiar la base del juego basta sustituir el archivo: no se toca código.

### Entradas de `fuentes.json` (el mismo formato vale para `seleccion_*.json`)

`{ "fuentes": [ { … }, … ] }`. Un mismo archivo puede salir en varias entradas (un trozo cada una).

| Campo | Qué es |
|---|---|
| `id` | nombre corto de la fuente (agrupa los créditos) |
| `ruta` | archivo, carpeta o `.zip`, relativa a la raíz del repositorio |
| `patron` | archivos que se leen, con comodines; varios separados por <code>&#124;</code>. Se compara con el nombre sin carpeta |
| `licencia` | texto del crédito (obligatorio) |
| `escala` | a metros: 0,01 si la captura está en centímetros |
| `recorte` | `[inicio_s, fin_s]` en segundos del archivo; `fin_s` puede ser `null` |
| `cortes` | tabla `ESTILO, XX_START, XX_STOP…` dentro del zip (100STYLE) |
| `etiquetas` | lista: `agachado`, `de_pie` (fuerzan la postura), `cojo_l`, `cojo_r`, `solo_seguir`. Las demás salen solas |
| `peso` | preferencia en la criba (1 = normal) |
| `obligado` | `true`: entra entero antes que nada |
| `sufijo` | se añade al nombre del clip (para distinguir trozos) |
| `neutra` | archivo del mismo actor de pie y quieto: calibra la curva de la columna |
| `mapa` | `{ "hueso_del_juego": "articulación" }` si el reconocimiento automático falla |
| `referencia` | fotograma que sirve de pose de referencia (por defecto, la pose cero) |
| `suelo` | altura del suelo en la captura; por defecto se mide |
| `calibra` | `[inicio_s, fin_s]` de la toma donde se miden el suelo y la planta (mejor que en un recorte corto) |
| `calibra_pies` | `false` si la fuente ya trae la planta calibrada (giro cero = planta plana) |
| `solo_lado` | `true`: no se busca su reflejo (posturas de tiro y de rodilla: el fusil va siempre al hombro derecho) |
| `arma` | `true`/`false`: capturado sujetando un fusil. Sin la llave decide el nombre (`Swat…`) |
| `frente` | `"mirada"`: la raíz mira adonde la cabeza y no adonde el pecho (tirador perfilado) |
| `suavizado` | s de suavizado de la raíz (0,14) |
| `contacto_v`, `contacto_h` | umbrales de contacto: 0,55 m/s y 0,055 m |
| `en_sitio`, `bucle`, `vueltas`, `parado`, `velocidad`, `clips`, `humaniza` | solo para clips de reproducción CC0 |

## 2. Formato `.bdm` (versión 1)

`'BDM1'` + 3 × uint32 LE (`bytes de la cabecera`, `bytes del cuerpo gzip`, `bytes del cuerpo sin comprimir`) + cabecera JSON
(rellena con espacios a múltiplo de 4) + cuerpo gzip.

- Cabecera: `v`, `hz` (30), `n` fotogramas, `huesos` (16: pelvis, columna, cuello, cabeza, clavículas y piernas; los brazos los pone la
  capa de arma), `padres`, `medias` (rotación media de cada hueso), `reposo` {hueso: {q, t}} de los 22 huesos, `raiz` {q, t},
  `escalas` {cuat 32767, pelvis 8191, raiz 2048}, `etiquetas` {nombre: bit}, `clips` [{n nombre, f fuente, i inicio, t fotogramas, b bucle, l 1 = no reflejar, a 1/0 = con o sin arma}], `creditos`.
- Cuerpo, por secciones: `cuat` int16 [n][16][3] (x, y, z de media⁻¹·q con w ≥ 0) · `pelvis` int16 [n][3] (m, respecto a la raíz) ·
  `raiz` int16 [n][3] (velocidad lateral y frontal en m/s, giro en rad/s) · `marcas` uint16 [n].
  Cada sección va canal a canal, en diferencias entre fotogramas (módulo 2¹⁶), con los bytes bajos primero y los altos después.
- Ejes: Y arriba, +Z adelante, +X la izquierda del soldado; giro 0 = +Z y positivo hacia su izquierda.
- `marcas`: bits 0-3 contactos (talón izq., bola izq., talón der., bola der.) · 4 agachado · 5 quieto · 6 arranque · 7 frenada · 8 giro ·
  9 lateral · 10 atrás · 11 carrera · 12 cojo izq. · 13 cojo der. · 14 solo seguir (no se salta a él) · 15 aire.
- El espejo izquierda/derecha no se guarda: se hace al leer y al buscar.

Si el esqueleto del soldado cambia de pose de reposo, el motor lo corrige al cargar; si cambian mucho las proporciones de las
piernas conviene reconstruir.

Al cargar se deducen además otras etiquetas (`EST` en `BaseMovimiento.js`): `arma`, `bajo` (Crouched, BentKnees), `rodilla_l/r` (rodilla en
tierra), `cuclillas` (solo de paso), `reposo` (los dos pies plantados 0,3 s antes y después) y `dos_lados` (admite reflejo).

## 3. Cómo se mueve un soldado

Cada fotograma, `SoldierAvatar.update(dt, s)` → `Motor.update`:

1. **Raíz visible.** Sigue a la simulación con ~0,1 s de inercia (22 cm de tope). La altura lleva su velocidad media: no se queda atrás en
   una escalera. Las hitboxes salen de los huesos, así que coinciden con lo que se ve.
2. **Búsqueda** cada 0,11 s (×1,8 a más de 18 m, ×3,5 a más de 45 m o fuera de pantalla), o en cuanto cambia la intención. La consulta son
   31 números: posición y dirección a 0,2 · 0,4 · 0,7 · 1 s, pies y su velocidad, y velocidad de la cadera. El **modo** pone los filtros
   (`Locomotor._modo`): libre, arma al hombro despacio, agachado en marcha, rodilla en tierra, de pie en reposo, cojo de un lado.
   Como mucho 2 búsquedas por fotograma entre todos (`turno.libre`).
3. **Salto por inercia**: la pose no se mezcla; la diferencia con la nueva se apaga con su velocidad: en 0,14 s de vida media, 0,09 s en marcha, 0,17 s al agacharse y 0,3 s entre reposos (tercer parámetro de `_salta`; NO es `dt`: si se le pasa, los saltos se ven de golpe).
4. **Ritmo y zancada** ajustan el clip a la velocidad real; en cuesta y escalera, pasos más cortos y seguidos.
5. **Pies**: cada pie que pisa se clava en el mundo por su punto más bajo (talón, bola o punta) y pasa de uno a otro sin moverse. Si el
   cuerpo se va más de lo que da la pierna, el pie se levanta antes; parado, da un paso corto. A menos de 18 m la altura sale de un rayo por
   pie (dos si va por el aire); más lejos, del plano de la cuesta. Junto a un escalón (hasta seis rayos) se calcula dónde va a caer el pie,
   se corre hasta 13 cm para que la bota no quede a caballo del canto, y al pisar descansa en lo más alto que tenga debajo.
   Si el rayo da a más de 24 cm del plano y a medio camino no hay media altura, no es una escalera sino un objeto o un hueco: no se pisa.
   **Parado**, la planta entera se prueba con seis rayos (`_planta`): da su altura y su inclinación propias, y si el pie queda a caballo de un canto se busca otro
   sitio cerca (`_canto`) y se da un paso. Al girar en el sitio los pasos se dan en el mundo, un pie cada vez.
   **Postura** (`Locomotor._planta`): de descanso, cada soldado con la suya (semilla) y el peso de una pierna a otra; apuntando quieto, pie izquierdo delante,
   piernas abiertas y la cadera 4 cm más baja.
6. **Capa de arma**: el tronco y la cabeza de la captura se llevan a la puntería, se coloca el arma (con peso, inercia y respiración), el
   ojo va a la mira con el cuello en lazo cerrado (la culata se queda en el hueco del hombro: constantes en `AJ`, `CapaArma.js`), y los brazos van al arma por IK con los codos hacia abajo. Si un gesto o una acción se
   corta a medias, la mano sale de donde estaba y llega a su sitio en ~0,25 s; si la puntería pasa por la espalda (±180°), arma y cabeza
   cambian de lado en ~0,6 s en vez de saltar.

Lo que lee de `s`: lo de siempre (§4.2 de `CHARACTERS.md`) y, si vienen, `trayectoria {pos[12], vel[8], yaw[4]}` a 0,2 · 0,4 · 0,7 · 1 s, `asomo` (−1…1),
`cojera` (0…1) y `ladoCojo` (`'l'`/`'r'`). Sin `trayectoria` supone que sigue como va: funciona, pero arranca, frena y gira peor.

Lo que da el avatar: `motor` (o `null`), `cojeraPropia` (el motor ya cojea) y `correctores()` (coloca los huesos auxiliares a partir de los principales:
lo llama el muñeco articulado).

**Arrancar y frenar (`Locomotor.empuje`).** `arranca` y `frena` (0…1) salen de la aceleración que la trayectoria anuncia para los próximos 0,2 s, así que el
cuerpo se prepara antes de que cambie la velocidad. Mientras duran, la búsqueda mira primero en las tomas de arranque o de parada y las acepta con peor
coste que el resto; el cuerpo se echa adelante o atrás, la cadera baja hasta 5 cm y los pasos de la frenada se acortan. Ponerse a andar inclina menos que salir corriendo.
El primer paso de cada soldado sale con un pie u otro según su semilla.

**Arma en marcha (`CapaArma`).** A partir de 1,6 m/s con intención de correr, siempre la misma postura cruzada (`POSTURA.cruzada`). `_separa` mantiene el arma por
delante del chaleco (unos 4,5 cm corriendo) y la zancada la mece. Un gesto que se queda a medias porque el soldado echa a andar baja en 0,55 s; apuntar o recargar lo corta.

**Pies y rodilla (`Pies`).** El pie que va por el aire libra 2,4 cm y, junto a un canto, mira el suelo real bajo tacón, bola y punta, ahora y 0,05 s después. Con la rodilla en
tierra la cadera sube o baja hasta que la rodilla, o la rodillera si la lleva (`grosorRodilla`), descansa en el suelo que tiene debajo.

**Escaleras.** El reparto de cada escalón en la cadera tiene tope (`Pies.asiento`) y el retraso del cuerpo visible (`Bot.bodyLag`) se recupera deprisa pasado de 7 cm: sin eso, subiendo
corriendo se acumulaban y el soldado subía casi de rodillas.

**Coste.** Antes de dibujar solo se calculan las matrices de los huesos que alguien lee (`SoldierAvatar._matrices`): ni dedos ni cara, que rehace el dibujado. Si algo nuevo
necesita leer la matriz de un dedo o de la cara antes de dibujar, tiene que actualizarla (`updateWorldMatrix(true, false)`).

### Huesos auxiliares (opcionales, se detectan por el nombre)

- `corr_{elbow,knee,shoulder,hip}_{l,r}`: hermano del hueso que acompaña, con su mismo reposo; hace la mitad de su giro.
- `{upperarm,lowerarm,thigh,calf}_twist_0N_{l,r}`: reparten la torsión.
- `jig_*`: equipo que cuelga. `manifest.jig[nombre] = { hz, amort, tope }` (por defecto 2,4 Hz, 0,28 y 0,35 rad). Solo a menos de 18 m.

## 4. Armas

Espacio del arma: origen en la empuñadura, −Z hacia la boca, +X derecha, +Y arriba. Cada entrada de `ARMAS`:

| Campo | Qué es |
|---|---|
| `culata` | punto que va al hombro |
| `mira` | altura de la línea de miras: el ojo derecho va ahí |
| `golpe` | retroceso respecto al fusil: [hacia atrás, boca arriba] |
| `dcha`, `izda` | mano: `y` = de la muñeca a los nudillos, `n` = hacia dónde mira la palma, `p` = punto de contacto, `dedos` = postura de `DEDOS` |
| `cargador` | `caja` [mín, máx] que lo contiene (sus triángulos se separan), `mano`, `eje` de salida, `fuera` m |
| `cerrojo`, `palanca`, `corredera`, `cartucho` | puntos que toca la mano al montar el arma o meter cartuchos |

Para una arma nueva: copiar la más parecida, medir `culata`, `mira`, las manos y la caja del cargador sobre su GLB y mirarla en `/mov.html`.

**Agarres dedo a dedo.** `src/ai/character/manosAgarre.js` (generado; lo hizo la parte de cabezas y manos) trae, por arma, la colocación de cada
mano y la postura de cada dedo con contacto real. Se usa si `soldier_hr_manifest.json` lleva `"agarres": true` (o con `?agarres=1` para probar);
sin eso valen las manos genéricas de esta tabla. Conviene activarlo a la vez que se publiquen las manos nuevas.

**Si cambia el modelo de un arma hay que revisar su entrada.** Las fases de la recarga salen de `WeaponDefs` (`magOut`, `magIn`, `bolt`, `perShell`…).

## 5. Comprobar

- `BDB_MOV=<carpeta con la base> node node_modules/vite/bin/vite.js --config tools/characters/motion/vite.mov.config.mjs --port 56xx` y abrir
  `/mov.html?map=albanchez&at=x,z&mov=/mov/base.bdm&team=A&weapon=toro_ar`. En la consola, `await __mov.tira([{ g: [[1, { apunta: 1 }], [3, { v: 4.6 }]], t: [1.5, 2.3, 12], az: 90, d: 4 }])`
  devuelve una tira JPEG y las medidas (patinaje de la suela, penetración, ms). El guion admite `v, dir, yaw, pitch, apunta, agachado, esprinta, asomo, cojera, lado, hace`
  (`recarga`, `granada`, `dispara`, `golpe`, `muere`).
- `dev/ai.html?view=battle&mov=/mov/base.bdm` en ese mismo servidor: partida entera.

Medidas del 23-12-2026 con `base8` (3,55 MB) en una partida real sin gráfica (11 bots, 40 s, soldados a menos de 14 m; tres partidas por mapa):

| | Clips antiguos | Motor (Albanchez) | Motor (Calle del Sol) |
|---|---|---|---|
| Patinaje del pie en apoyo, media / mediana (cm/s) | 487 / 391 | 0,3–0,9 / 0 | 0,2–0,6 / 0 |
| Penetración en el suelo, p99 / máx. (cm) | 8,1 / 32 | 0,6–0,8 / 5 | 0–0,5 / 47 (la pierna junto a un objeto bajo) |
| Sacudida de cabeza, manos y pies, media / p99 (m/s²) | 209 / 670 | 64–81 / 257–267 | 61–67 / 208–246 |
| Giro de la cabeza, media / máx. (°/s) | 115 / 749 | 35 / 302 | 46 / 285 |
| Coste de todos los avatares, media (ms/fotograma) | 0,5 | 0,4–0,8 | 0,4–1,0 |

El patinaje cuenta los puntos de la suela que el motor da por apoyados. Contando cualquier punto a menos de 1,5 cm del suelo, pise o no (con los clips
antiguos se mueve el 98,7 %), se mueve a más de 10 cm/s el 27–31 %: al posar, al despegar y cuando el pie que avanza pasa rasante. Entre 14 y 32 m la pose se
calcula uno de cada dos fotogramas y se interpola: 1,9 cm/s de media. En Chromium, con 12 bots: 0,46 ms de media y
1,1 de p95 en Calle del Sol (`base6`); en Albanchez, con la máquina muy cargada (17–20 procesos en marcha), 0,94–1,36 y 1,8–3,2. A igual carga, por avatar, un 30 % más que los clips antiguos.
Los rayos al suelo cuestan 0,02–0,06 ms.

Escaleras (banco de pruebas, peldaños de 17 × 30 cm; hoy ningún mapa tiene una que se pueda subir), fotogramas con la suela más de 3 cm dentro del peldaño: bajando, 0 %; subiendo, 1–7 % según la velocidad (antes de mirar
dónde cae el pie, 5–9 % y 6–19 %).

**Impactos y muertes (25-12-2026)**
- `Bot._acusa()` llama a `Impactos.golpe()` (tronco, cabeza, rodilla) y a `avatar.hitReact()` (cara de dolor; con más de 22 de daño el cañón se cae un momento). Un tiro de
  fusil al pecho gira el tronco 15-17° en 0,08-0,1 s y echa los hombros 12-16 cm atrás; por encima de 40 de daño el cañón baja unos 24°.
- `Ragdoll.js`: una rodilla cede antes que la otra; el tronco recibe un empujón hacia donde iba el tiro y `_vence()` lo sigue venciendo mientras quede sobre las piernas o
  sentado; al tocar el suelo cabeza o pecho, el tono se apaga en 0,1 s, el roce crece y ni el pecho ni la pelvis vuelven a subir. El arma recuerda por qué lado del
  cuerpo estaba (`_arma`), sale por ahí y, si se apoya de punta, se vuelca. `velocidad.y = null` en `start()` cuando el bot pisa suelo: su `velocity.y` es un −2 que solo
  lo mantiene pegado, y con él todos los cuerpos arrancaban hacia abajo. Una explosión lanza el cuerpo a unos 2 m/s
  hacia arriba, lo voltea (barre las piernas más que el pecho), dobla cada pierna a su manera y le quita el arma de las manos.

Límites conocidos: en peldaños de verdad (21 escenas de Albanchez) la suela se mete en el canto 8,5 cm de media en su peor fotograma (13,3 antes de la ronda 5) y en cuatro pasa de 18 cm (37 la peor); de pie junto a un bordillo, el pie puede rozar el canto unas décimas hasta que da el paso de corrección. Subiendo, la puntera puede entrar en la contrahuella hasta 16 cm durante unos fotogramas; no hay capturas de saltos ni de cuerpo a
tierra (esas posturas salen de andar, de la caída y de rodillas).

## 6. Créditos (obligatorios en la pantalla de créditos)

- **100STYLE** — Ian Mason, Sebastian Starke y Taku Komura, 2022. CC BY 4.0.
- **Open Motion Project** — ACCAD, The Ohio State University. CC BY 3.0.

Las dos se han redirigido al esqueleto del soldado, recortado y limpiado. Las posturas de los brazos, las recargas, la granada y los gestos son propios.
