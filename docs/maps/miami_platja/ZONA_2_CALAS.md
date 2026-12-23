# Miami Platja · Zona 2 · Cala dels Vienesos y Cala de les Sirenes

Documento de referencia para construir el mapa. Escrito el 23-12-2026. Solo palabras y medidas: no contiene ni usa capturas.

**Cómo leerlo.** Cada dato lleva su origen:
- **[V]** visto por mí en imágenes públicas (Street View, fotos de visitantes) o en la foto aérea oficial.
- **[M]** medido en datos oficiales (terreno y superficie de 50 cm de 2025, foto aérea de 25 cm, Catastro) o en OpenStreetMap.
- **[S]** supuesto: razonable, pero no lo he comprobado.

Los colores son apreciaciones a ojo en sRGB sobre fotos de día: punto de partida para el material, no medidas de albedo. Las medidas de muebles y anchos de acera son a ojo salvo que ponga [M].

**Coordenadas.** Locales en metros: `x = E − 327455` (este), `y = N − 4542205` (norte), EPSG:25831; alturas `z` ortométricas. En three.js: `x = x`, `y = z`, `z = −y`. El origen es el centro que se dio para la zona (41,0128; 0,9480).

---

## 0. Lo primero que hay que saber

1. **El centro dado no cae en la Cala dels Vienesos.** Cae en la arena norte de la **Cala de les Sirenes**. La de los Vienesos está unos 200 m al NE, al otro lado de un cabo [M]. Son dos calas separadas por una península baja: el mapa bueno es el que coge las dos con la península en medio.
2. **El paseo es nuevo.** Se rehízo entero entre septiembre de 2023 y noviembre de 2024 y se inauguró en marzo de 2025: peatonal, 3,1 km. Mucho Street View de la zona es anterior y enseña **otra cosa** (calzada con coches, carril bici rojo, barandillas de tubo gris, muretes de piedra). **Construir el estado 2025-2026.** En §3 separo «actual» de «antiguo».
3. **La costa va en diagonal**: su eje tiene un rumbo de unos 34-37° (de SO a NE) y el mar queda al SE (rumbo 124°) [M]. Un rectángulo alineado al norte desperdicia un 32 % en agua; uno girado 37°, un 9 %.

### Rectángulo propuesto (A, recomendado)

- Centro local **(8, 85)** = UTM E 327463, N 4542290 = **41,013558; 0,948109**.
- **345 m** a lo largo de la costa × **210 m** de fondo. Eje largo a **rumbo 37°**.
- Esquinas (local → lat; lon):
  - Oeste (tierra adentro, S): (−180, 10) → 41,012847; 0,945899
  - Norte (tierra adentro, N): (28, 286) → 41,015371; 0,948290
  - Este (mar, N): (196, 160) → 41,014269; 0,950319
  - Sur (mar, S): (−12, −116) → 41,011744; 0,947928
- Reparto [M]: 65.900 m² de tierra y 6.600 de mar. De la tierra: ~7.300 m² de arena y pie de roca, ~9.100 de ladera, ~47.800 de meseta. La meseta incluye 29 edificios (~8.200 m² de huella) y jardines cerrados, así que lo pisable se parece al de Albánchez, pero más alargado.
- **Por qué:** entra una cala entera a cada lado (una «casa» para cada equipo), la península con su urbanización blanca en el centro, la calle Vaixell como carril interior, la rotonda, el paso inferior, el mirador del marco y las dos escaleras de verdad.
- De punta a punta son ~51 s de esprint (6,8 m/s de `src/config.js`), frente a ~38 s en Albánchez.

### Alternativa reducida (B)

- Centro (14, 93) = 41,013631; 0,948178. **292 × 200 m**, mismo rumbo. 21 edificios, 54.500 m² de tierra.
- Conserva las dos calas y las dos escaleras; pierde la cabeza de Àncora, el mirador del marco y casi todo el cabo del parque infantil (pasan a decorado). Es la opción si el presupuesto de triángulos o el ritmo 6 contra 6 lo piden.

---

## 1. Relieve: la medida que manda [M]

La meseta es casi plana y baja muy poco hacia el NE. Todo el desnivel está en una franja de 15-25 m.

| Sitio | Cota (m) |
|---|---|
| Passeig del Mediterrani, frente a Vaixell y Àncora | 19,3-20,1 |
| Àncora | 19,2 → 18,5 |
| Avinguda de València, tramo final | 19,0 → 18,1 |
| Vaixell, de SO a NE | 18,0 → 16,2 |
| Plaça de Normandia | 16,4 |
| Fondo del paso inferior | ~14 (el tablero, ~19) |
| Paseo sobre Sirenes, tarima curva | 18,6 |
| Paseo, borde sur de la península | 17,4 → 16,3 |
| Paseo, cabo este y borde de Vienesos | 16,1-16,4 |
| Paseo al norte de Vienesos | 16,0 → 14,9 |
| Cabo del parque infantil | 17,0-17,9 |
| Arena de Sirenes (dos lóbulos) | 1,4-2,5 |
| Arena de Vienesos | 1,0-2,7 |

### Perfiles del acantilado [M]

| Perfil | Forma |
|---|---|
| Sirenes, ladera O | De 17,1 a 8,7 en 12 m; a 4,3 en 20 m; arena a los 30 m. **Rampa de bosque, no pared.** ~35° arriba |
| Sirenes, ladera N | De 16,5 a 6,3 en 4,5 m (**casi vertical**, ~65°), luego falda de 6 a 3 en 12 m |
| Punta infantil, cara S | Baja suave de 16 a 13 en 13 m y cae de 13 a 2,2 en 12 m, con el último tramo de 7,5 m muy vertical |
| Sirenes S, ladera O | Escalones: 17 → 15 → 9 en 18 m, **banqueta a ~8-9 m** de unos 15 m de ancho y bajada a 3 |
| Cabo, cara SE | Borde a 15,8; de 14,5 a 5,4 en 6 m y al agua en otros 5. **El corte más abrupto y desnudo** |
| Cabo, cara E | Plataforma que se inclina de 16 a 13,5 en 24 m y cae de 13,5 a 0,7 en 10 m |
| Vienesos, ladera O | Corte de 15,9 a 9,9 en 3 m; falda de 9,9 a 2 en 16 m |
| Vienesos, ladera N | De 14,9 a 4,7 en 7,5 m; pie a 2 en 5 m más |
| Mirador del marco, cara E | De 14,7 a 10,3 en 3 m, repisa a 10 de ~5 m, falda a 2 en 13 m |

**Regla de forma:** borde de meseta → corte de 5-10 m de roca → falda de derrubio con pinos → arena. En los cabos desaparece la falda y el corte llega a las rocas mojadas.

---

## 2. Plano comentado

### 2.1 Calles

**Plaça de Normandia** — rotonda, centro (28, 174), diámetro exterior ~22 m [M]. Sentido único antihorario. Isleta clara de ~8 m [M]. Asfalto gris medio. Salidas: Vaixell (SO), paso inferior (NO), acceso a la urbanización blanca y paseo (E y NE, cortado a coches). Aceras en todo el borde. Señal de prohibido el paso con varias placas debajo en la entrada a Vaixell, por el lado contrario al sentido [V].

**Carrer del Vaixell** — el carril interior del mapa. De (22, 163) a (−52, 66): **~120 m rectos** (139 m con los empalmes) [M]. **Sentido único hacia el SO**. Un carril de ~3,5 m más una línea de aparcamiento de ~2 m en el lado del mar (SE), marcada en blanco. Acera NO ~3 m, acera SE ~2,5 m, las dos con el pavimento crema nuevo; bordillo de granito gris y rigola blanca de hormigón [V]. Asfalto gris oscuro, liso, con parches. Al final gira y empalma con Àncora con un cebreado blanco en el suelo.

**Carrer de l'Àncora** — dos trozos:
- La curva que une Vaixell con el Passeig del Mediterrani: de (−79, 52) a (−98, 110), ~65 m, sentido único hacia el interior. Cebreado, ceda el paso y paso de peatones en la boca [V].
- El fondo de saco: de (−157, 28) a (−125, 14), ~35 m, doble sentido, **firme marrón rojizo** (~#A0796A) que acaba en semicírculo contra el paseo [V, M]. Plaza azul para discapacitados [V].

**Passeig del Mediterrani** — límite interior. Paralelo a la antigua vía del tren. Doble sentido con un carril para bici a contramano; ~6-6,5 m de asfalto. Lado NO: barreras de hormigón tipo New Jersey blancas y detrás la franja de la vía desmontada, con hierba seca y una fila de pinos. Lado SE: aceras anchas de losa crema, con árboles jóvenes [V].

**Paso inferior** — la calle baja de Normandia (16,4) a ~14 y pasa bajo la antigua vía hacia la avenida de Barcelona. Gálibo 3,9 m (OSM). Dos carriles con línea continua blanca. Estribos de hormigón manchado, con las aletas en escalón; tablero con vigas de borde oxidadas y una barandilla de balaústre de hormigón y hierro oxidado encima. **Escalera de hormigón con pasamanos en el lado NE** que sube a la cota del tren. Taludes con tierra y hierba seca, muro bajo de hormigón claro a los dos lados. En el lado SO, valla de madera [V, febrero de 2026].

**Avinguda de València** (borde sur) — de (−181, −8) a (−145, −32), ~45 m, doble sentido, acaba en fondo de saco redondeado de firme rojizo [M]. En la esquina con el Mediterrani, paso de peatones ancho y pavimento nuevo [V 2026]. El fondo solo lo he visto en imágenes de 2012.

**Avinguda de Maria Cristina** — más al sur, fuera del rectángulo.

### 2.2 El paseo (Passeig Marítim / Passeig de les Cales)

Peatonal y ciclista. Solo entran residentes, servicios y emergencias. Recorrido local de SO a NE:

(−140, −60) → (−135, −42) → punta infantil por (−105, −45), (−80, −42), (−73, −20), (−95, 5), (−112, 14) → (−100, 30) → **tarima curva** (−90, 46)-(−53, 48) → (−25, 42) → (5, 33) → (40, 30) → (72, 46) → cabo (90, 60)-(105, 80) → (110, 100) → (95, 125) → (78, 145) → plazoleta (66, 170) → (75, 190) → (112, 195) → mirador (150, 183) y sigue hacia el NE.

- **Ancho:** 8-10 m de losa, más 3-6 m de tierra compactada dorada (sauló) del lado del mar [M].
- **Desagües:** canales de fundición de lado a lado cada 35-45 m [M], con rejilla de dibujo curvo [V].
- **Tarima curva de madera**, ~38 × 4 m, a la altura del empalme Vaixell-Àncora [M, V].
- **Pérgolas:** en (40, 31) ~5 × 4 m, en (92, 56) ~9 × 5 m y en (−113, −97) ~8 × 4 m [M].
- **Parterres de grava:** ovalados en (−92, 52), (−120, 17) y (−146, −33); redondo de ~12 m en (58, 172) [M].
- **Plazoleta** rectangular con tarima en (66, 170), ~6 × 16 m [M].

### 2.3 Bajadas a la arena

| Bajada | De → a | Desnivel [M] | Largo [M] | Estado |
|---|---|---|---|---|
| **Vienesos** | (74, 188) → (111, 174) | 16,0 → 6,4 y rampa de arena hasta 2,5 | 41 m + ~12 | La principal del norte |
| **Sirenes N** | (−102, 39) → (−57, −13) | 18,6 → 8,6 y sendero hasta 2,5 | 71 m + ~15 | La principal del sur, entre pinos |
| Sirenes punta (zigzag) | (−91, −49) → (−86, −72) | 17,2 → 5,6 | 60 m | Sendero en zeta |
| Sirenes S | (−107, −100) → (−82, −96) | 16,8 → 2,5 | 38 m | Fuera del rectángulo A |

Con contrahuella de 16-17 cm salen ~60 peldaños más rampa en Vienesos y ~60 más tramos en rampa en Sirenes N [S].

### 2.4 Rodear el cabo por abajo [M]

Se puede: hay una repisa de roca continua desde (22, 0) hasta (136, 122), **~205 m, siempre por debajo de 4 m de cota**, con saltos de hasta ~1 m entre bloques. En el mapa conviene tallar escalones de ≤42 cm en esos saltos.

Entre los dos lóbulos de Sirenes, un espolón de roca con matas en (−20…0, −52…−62) se cruza a pie en ~39 m sin pasar de 3,3 m de cota.

---

## 3. Suelos y mobiliario

### 3.1 Actual (2024-2026) — lo que hay que construir [V]

| Elemento | Descripción | Color |
|---|---|---|
| Losa del paseo y aceras nuevas | Piezas rectangulares de varios tamaños (~20-60 cm), a rompejuntas, junta fina, muy limpias, con leve variación gris o rosada | #D9CBB5 · #CDBBA2 · algunas #C4B8A8 |
| Sauló | Tierra compactada dorada, granillo suelto, agujas de pino en los bordes | #C2A06C |
| Bordillo / rigola | Granito gris biselado / hormigón blanco | #9B9890 / #D8D4CA |
| Separación losa-sauló | Tira fina de ladrillo o acero corten | #8A4B32 |
| Tarima | Tablas de pino tratado, ranuradas, algo grises al sol | #C79A5B → #A98F6E |
| Valla del borde | Dos versiones: listones verticales anchos muy juntos (~1,1 m, en la tarima) y postes inclinados con tres travesaños sobre dados de hormigón | #C79A5B |
| Farolas | Fuste cuadrado marrón corten, 5-6 m, cabeza LED de disco o placa inclinada | #5A3524 |
| Balizas | L invertida de corten, ~65 cm | #6B3E2A |
| Bolardos | Media esfera de granito u hormigón gris pardo, 45-50 cm | #8E867A |
| Bancos | Bloque de hormigón blanco biselado, sin respaldo | #DAD6CC |
| Papeleras | Cilindro de lamas, madera o corten; en las aceras, pie cuadrado marrón | #7A4B30 |
| Rejas de desagüe | Fundición, 25-30 cm de ancho | #3E3B38 |

### 3.2 Antiguo — solo para no confundirse

Hasta 2023: carril bici rojo con doble línea blanca, calzada con coches, barandillas de tubo galvanizado de dos barras, farolas grises de brazo curvo, muretes de mampostería de 60-80 cm, panot de cuadros rojos y blancos (av. de València). **Las farolas curvas galvanizadas siguen** en el Passeig del Mediterrani y el paso inferior (visto en 2026) [V].

### 3.3 Señales, servicios y cables [V]

- Señales de prohibido el paso con placas apiladas, ceda el paso, pasos de cebra, líneas azules de residente o discapacitado, señal azul de aparcamiento.
- **Postes de madera y de hormigón de celosía con cables aéreos** en Normandia, Vaixell (extremo NE), Mediterrani y València. En el paseo nuevo no hay cables.
- Armarios eléctricos grises de ~1,3 m empotrados en muros o sueltos.
- Cuatro contenedores azul marino con ruedas en Normandia; otra batería en (−115, 85) (OSM).
- Duchas en la arena: (−82, −86) y (−32, −33); fuente en (141, 181) (posición de OSM). Poste de ducha de madera visto en Vienesos en 2020.
- Pasarela de tablas sobre la arena vista en Vienesos en 2020.

---

## 4. Fachada a fachada

Años, plantas y alturas: Catastro y LiDAR [M]. Aspecto: visto [V] salvo aviso. «h» es la altura media de la cubierta sobre el suelo.

> Los rótulos se inventan todos. No se da nombre de edificios ni comercios. Los tipos de casa resumen lo común de la zona.

### 4.1 Carrer del Vaixell, lado del mar (SE), de NE a SO

1. **Entrada de la urbanización blanca** (38, 125): ver §4.4.
2. **Bloque beige alto** con centro en (6, 110): 6 plantas, 1988, h 18-20 m. Revoco beige grisáceo #CFC2AC. Testero casi ciego con ventanas pequeñas cuadradas y persianas blancas. Escalera exterior abierta con petos curvos y barandillas negras onduladas. **Aletas verticales de hormigón con letras gigantes de barro** de una planta de alto cada una: poner una palabra inventada. Muro bajo de bloque ocre rugoso #C49A63 con malla metálica blanca. Un local pequeño en la esquina de abajo. Palmera washingtonia de ~10 m.
3. **Aparcamiento abierto y jardín** entre bloques.
4. **Bloque de ladrillo naranja y terraza corrida** en (−28, 71): 4 plantas, 2005, h 11,8-13,3 m. Ladrillo #B4623C con paños color albaricoque #D9985F. Balcones de lado a lado con **chapa perforada roja** #A63A3A. Puertas de garaje granate en la planta baja. La esquina hacia el paseo es **redonda, de ladrillo rojo**, con aparatos de aire a la vista.

### 4.2 Carrer del Vaixell, lado interior (NO), de NE a SO

1. **Bloque ocre crema de ojos de buey** en (−2, 164): 4 plantas, 2007, h 13-15 m. Balcones en chaflán y ventanas redondas de ojo de buey; valla de lamas azul oscuro. (Aspecto visto; que sea este número de orden y no el siguiente es probable, no seguro.)
2. **Bloque crema con azul** en (−19, 140): 4 plantas, 2006, h 12-13,4 m. Revoco y placa crema #E3CFA4. Persianas y paños **azul marino** #2F4470. Columnas claras de dos plantas, balcones de vidrio y tubo, ático retranqueado con **pérgola de hormigón** en todo el borde. Tapia con **hiedra muy densa** de 2 m, puerta metálica gris y puerta blanca con grafiti azul.
   Detrás, hacia el tren, en (−47, 155): bloque de 4-5 plantas, 2004, h 12-15 m, crema con petos anaranjados.
3. **Bloque de terrazas macizas** en (−63, 113): 4 plantas, 2011, 47 viviendas, h 12,3-13,8 m. Petos de balcón corridos **ocre anaranjado** #D9A566, planta baja de piezas crema, toldos enrollados, muro de bloque amarillo #D6B26A con celosía de chapa azul grisácea. Da también a Àncora.
4. **Torre blanca en obras** en (−74, 75): 7-8 plantas, 1981, **h 20-23,6 m, el hito vertical**. En febrero de 2026 tenía la pintura picada y parcheada en gris cemento sobre blanco, con andamio colgado. Muy buena para el juego: distingue el mapa y justifica andamios. Ribete rojo en los balcones, barandillas claras.

### 4.3 Final de Àncora y alrededores

1. **Bloque blanco de balcones larguísimos** en (−128, 43): 7 plantas, 1980, h 20-22,4 m. Fachada del mar: losas blancas horizontales de punta a punta, barandilla negra fina, toldos verdes. Fachada interior: **paños de celosía** de cemento blanco en columnas y balcones de esquina redondeada. Alero en cuña en la cubierta. Tapia blanca con celosía de cemento y remates redondos. Datilera y parterre delante. Piscina en (−110, 80).
2. **Casa blanca de 3-4 plantas** en (−147, −6), entre Àncora y València: 1974, h 11,3-12,4 m. Por Àncora, barandillas negras de forja curva y alero de teja (2026). Por València, contraventanas verdes y galería acristalada (2012). Las dos caras parecen de la misma casa: probable.
3. **Bloque de ladrillo y crema con vigas de hormigón que sobresalen** en (−130, −11): 4 plantas, 1965, h ~14 m, barandillas negras.
4. **Torre crema estrecha** en (−103, −9): 5 plantas, h 15-16 m. Balcones a un lado, palmera washingtonia delante, tapia de celosía sobre zócalo de piedra (imagen antigua y borrosa; asignación probable).
5. **Villa color adobe** en la esquina Mediterrani-València (−161, 6): 2-3 plantas, 1977 reformada, muros redondeados sin aristas #C9A98A, porche con vigas, huecos hondos y oscuros, cipreses jóvenes y palmeras, muro bajo ondulado del mismo color. Uso de hostelería.
6. **Casas bajas con jardín y teja** en (−93, −31) y (−115, −29), sobre el cabo del parque infantil: una planta, pinar alrededor [M]; fachada no vista de cerca.

### 4.4 La urbanización blanca (corazón del mapa)

Cinco hileras de 1988: (61, 137), (38, 125), (86, 102), (66, 84), (46, 75). 68 viviendas, 2-3 plantas, h 6,6-9,5 m, chimeneas y torretas hasta 10,4 m [M].

- **Volumen:** cubos blancos escalonados y girados unos respecto a otros, a imitación de un pueblo mediterráneo. Entrantes, patios, terrazas a distinta altura, escaleras exteriores curvas.
- **Muros:** revoco blanco con textura de paleta #F1EFE9; chorretones grises finos bajo los vierteaguas y verdín en la base.
- **Cubiertas:** teja árabe envejecida pardo rosada #9C7560, a un agua o a dos, faldones cortos; chimeneas altas y blancas con sombrerete.
- **Huecos:** pequeños, muchos en arco; postigos y balcones de madera casi negra #3B2A22; tejadillos de teja.
- **Suelos:** callejones interiores de pavimento rojizo #B5665A, plazas de aparcamiento rojas a lo largo del paseo entre (50, 50) y (90, 85).
- **Cierres:** tapia blanca de 0,6-1 m, seto encima y valla blanca de barrotes; porches con teja en las puertas.
- **Piscina** alargada en forma de coma en (62…70, 107…125) con cenefa de mosaico azul; césped en (75, 97).
- **Plantas:** buganvilla fucsia #B0316F, ciruelos de hoja morada, melias, setos recortados.

### 4.5 Bloque de ladrillo con piscina

En (14, 68): 6 plantas, 1993, 36 viviendas, h 17,6-18,7 m. Ladrillo naranja #B9683F, cubierta salmón muy visible desde el aire. Jardín con piscina arriñonada (18, 48) y otra redonda pequeña (28, 47), tapia de ladrillo con seto hacia el paseo.

### 4.6 Norte de Normandia y paseo de Penyals

1. **Bloque blanco en diente de sierra** en (44, 227): 6 plantas, 1967, 73 viviendas, h 17-18 m. Terrazas escalonadas en planta, carpintería y barandillas blancas, toldos rosados. Tapia blanca con seto recortado de 1,5-2 m y datilera grande. Piscina en (57, 195).
2. **Bloque de color teja y crema** en (9, 224): 5 plantas, 2005, h 13-15,5 m.
3. **Edificio con locales** en (92, 221): 4 plantas, 1978, comercio abajo.
4. **Bloque de terrazas largas** en (80, 243): 8 plantas, h 22-25 m. Fuera o al borde; es el fondo alto del norte.
5. **Bloque blanco del recodo** con centro en (136, 218): 6-7 plantas, 1977, h 18-21 m. Planta angulosa, testero casi ciego con ventanas pequeñas y balcones redondeados hacia el mar; letrero corrido en la cubierta (poner uno inventado). Cierra la vista del paseo hacia el NE.

### 4.7 Telón sur (fuera del rectángulo, se ve mucho desde la cala)

- **Bloque lineal largo** (−168, −56): 6 plantas, 2002, h ~18 m. Testero tostado, balcones blancos regulares, vidrio y toldos turquesa.
- **Edificio de balcones en media luna** (−143, −99): 6-8 plantas, 1989, h 17-18 m; hormigón claro, barandillas azul oscuro, escalera exterior en zigzag.
- **Bloque de esquina curva** (−126, −127): 6-7 plantas, 1960, h 18-19 m; tostado, balaustres crema, muchos toldos naranja #E08A2E, soportal de pilares con comercios.
- **Bloque alto** (−153, −160): 7-8 plantas, 1982, h 20-23 m.

---

## 5. El acantilado y las calas

### 5.1 Roca [V]

**Conglomerado**: cantos rodados grises y rosados de 2-15 cm (alguno mayor) en una masa de arcilla y arena **ocre anaranjada**. No es caliza gris ni granito: si sale gris, no es Miami Platja.

- Matriz #B9794C a #C88F5F; húmeda, #8E5A3A.
- **Costras claras** casi horizontales, blanco rosado #D8C3AE, de 20-60 cm, más duras: forman viseras que sobresalen 0,3-1 m sobre capas comidas por debajo.
- Capas de 0,5-2 m, prácticamente horizontales.
- Bloques caídos de 1-3 m al pie #9A6F55, con cantos vivos en lo reciente y redondeados en la orilla.
- Rocas en el agua pardo-violáceas, casi negras #4A3530, con verdín en la línea de marea.
- Remiendos de mampostería y hormigón que sujetan la cornisa; surcos de escorrentía.
- **Escollera** de bloques ocres y anaranjados, 3-4 m, en Vienesos, junto a (115…125, 130…118).

### 5.2 Vegetación por especie

Alturas [M]: copas de la ladera de Sirenes, mediana 11 m y máximo ~22 m sobre el terreno en pendiente; Vienesos, mediana 10-11 m y máximo 17-18; franja de la vía, 10-13. Los pinos tapan el 75 % de la ladera O de Sirenes, el 69 % de la N y el 54-63 % de Vienesos. Cuento ~18 copas en 4.500 m² al O de Sirenes y ~15 en 2.800 m² al N.

| Especie | Dónde | Tamaño | Notas |
|---|---|---|---|
| **Pino carrasco** | Laderas, borde del paseo, vía | 8-15 m | La planta del mapa. Tronco gris ceniza, **retorcido e inclinado**, a menudo dos o tres troncos; copa abierta verde amarillenta #6F7F45; ramas secas abajo |
| Lentisco | Borde y grietas | 1-2 m | Mata densa verde oscuro que cuelga |
| Palmito | Bajo los pinos, parterres | 0,5-1,5 m | En mata |
| Hiedra y zarza | Ladera sur, muros | alfombra | Cubre por completo la umbría |
| Pita (agave) | Cornisa y parterres nuevos | 0,6-1,5 m | En fila en los parterres; suelta en el borde |
| Áloe, crasas rastreras | Parterres, cornisa | 0,3-0,6 m | Las rastreras cuelgan por el corte |
| Chumbera | Bordes, jardines | 1-2 m | Pocas |
| Adelfa | Paseo | 1,5-2,5 m | Rosa; vista antes de la obra |
| Washingtonia y datilera | Jardines, bocacalles | 6-12 m | Aisladas |
| Ciprés y ciprés de Monterrey | Final de Vaixell | 8-12 m | Uno muy ancho y oscuro junto a la valla |
| Árbol joven de calle | Aceras nuevas | 3-4 m | Con dos tutores de madera, alcorque de grava gris; sin hoja en febrero |
| Seto recortado, buganvilla | Tapias | 1-2 m | Ver §4 |

**Tamarindos:** los pedía el encargo, pero **no he identificado ninguno con seguridad**. Usarlos como mucho dos o tres en la arena, como supuesto.

### 5.3 Cala de les Sirenes [M salvo aviso]

- **Lóbulo norte** (el del centro dado): arena en x −45…25, y −55…5; ~52 m de fondo máximo y ~75 m de largo útil. Ladera de pinos a O y N. Es el rincón más cerrado, un anfiteatro verde.
- **Lóbulo sur:** x −88…−35, y −112…−58; ~38 m de fondo. Medio fuera del rectángulo A.
- **Espolón** entre ambos con matas encima e islotes de roca en el agua en (8…18, −60…−75).
- **Escalera norte** (vista en 2014): 2-2,5 m de ancho; huellas de piedra irregular con canto de cemento blanco, algunas rotas por raíces; muro interior de mampostería ocre de hasta 2,5-3 m; barandilla de tubo galvanizado con pasamanos y dos barras; descansillos; cantos sueltos. [S: hoy puede estar arreglada.]
- **Zigzag de la punta:** sendero en zeta de tierra y piedra entre matas.
- Quiosco de playa en (−59, −72), en el lóbulo sur, según OSM.

### 5.4 Cala dels Vienesos

- Arena en x 112…170, y 105…172; **~57 m de fondo** y ~185 m de playa contando el pie norte, según la web de turismo [M/fuente].
- Pinos altos e inclinados a O y N que llegan casi a la arena.
- Bajada norte bajo los pinos. En 2020 tenía barandilla de tubo **verde oscuro**; [S: puede haberse cambiado con la obra].
- Quiosco de madera marrón anaranjada en (117, 165), pasarela de tablas y ducha de madera (2020) [V].
- Escollera y roca redondeada al sur, que enlaza con la repisa del cabo.

### 5.5 Mirador del marco (150, 183)

**Marco cuadrado de acero corten** sobre un pie, para hacerse la foto con el mar dentro, con panel informativo. Plataforma empedrada con barandilla metálica sobre muro de piedra. Pinos doblados por el viento encuadran la vista. Es el objeto más fotografiado de la zona [V].

### 5.6 La torre que ya no está

Al sur, en (−126, −193), hubo una torre redonda de piedra con almenas (~5 m de diámetro [M], ~7 m de alto [S]). **Se demolió en 2023** por las grietas del terreno; hay un mirador metálico previsto. No ponerla como si existiera. Como guiño, en un cartel histórico inventado del paseo.

---

## 6. Agua, arena y luz

### 6.1 Arena [V]

Fina, dorada beige: seca #D3BE9C, pisada más oscura en los hoyos, mojada #A78B68. Franja de cantos oscuros #5E5A58 en la orilla y restos pardos de posidonia. Marcas de la máquina de limpieza a primera hora [S].

### 6.2 Mar

- 0-5 m de la orilla: transparente sobre arena, verde claro #9CC4B4.
- 5-30 m: **verde turquesa** #5FB0A8 a #3F9A9C.
- Más allá: azul profundo #2A6F92.
- **Manchas oscuras de pradera** #2B4A4C, de 10-30 m, con borde nítido: en (48, −142), (−30, −225), (190, 48) [M].
- Rompiente corta y baja, una o dos líneas de espuma; en calma, casi un lago. Al amanecer y por la mañana, camino de brillos del sol.

### 6.3 Cielo

Verano: #6FA6DC arriba, #A9C8EA cerca del horizonte y calima blanquecina en la línea del mar. En invierno, cúmulos pequeños y aire más limpio [V, feb. 2026].

### 6.4 Sol (calculado para 41,01° N)

| Fecha y hora local | Rumbo | Altura |
|---|---|---|
| 15 junio, 9:00 | 81° | 27° |
| 15 junio, 10:30 | 96° | 44° |
| 15 septiembre, 9:00 | 99° | 15° |
| 15 septiembre, 10:00 | 110° | 26° |
| **15 septiembre, 10:45** | **~120°** | **~34°** |
| 15 septiembre, 14:00 | 183° | 52° |
| 15 septiembre, 18:00 | 253° | 23° |

**Hora recomendada: mediados de septiembre, 10:45.** Vector hacia el sol en three.js ≈ **(0,73; 0,55; 0,42)**.
- La costa mira a 124°, así que el sol da **de frente al acantilado**: la roca ocre se enciende y las viseras claras marcan sombra corta debajo.
- El eje de juego va de SO a NE: el sol queda **de lado** y no ciega a ningún equipo.
- Mirando al mar hay contraluz con brillos, que es la imagen del sitio.
- En septiembre el sol deja de dar en la pared hacia las 15:20 (rumbo 214°), pero ya desde las 14 h llega rasante y los pinos echan su sombra sobre la arena. En imágenes de octubre por la tarde la arena está en sombra [V]. No conviene la tarde.

**Horneado:** sombra de pinos moteada sobre losa clara (el efecto más característico del paseo), rebote cálido de la arena en la base de la roca, sombra fría azulada bajo los pinos.

### 6.5 Lo que se ve lejos

- **NE [V]:** playa larga de Penyals con pinar detrás, costa baja que se pierde hacia Cambrils y Salou como una tira clara con edificios diminutos.
- **SO [V en parte]:** más cabos bajos con pinos y calas, bloques de 6-8 plantas asomando. Al fondo, las sierras de la costa [S].
- **NO [V]:** montañas azuladas tras los tejados.
- **SE:** horizonte limpio. Algún velero [S].

---

## 7. Vida cotidiana

Sin personas identificables; todo en objetos.

- **Playa:** sombrillas de rayas y lisas, tiendas bajas, toallas, neveras, tablas cortas, chanclas junto a la escalera.
- **Balcones:** toldos verdes, naranjas y rosados, ropa tendida, aparatos de aire, antenas parabólicas, sillas blancas de plástico, bicis.
- **Coches [V]:** utilitarios, familiares y todocaminos en blanco, gris, azul oscuro y rojo; algún descapotable; furgonetas blancas; cofres de techo. Modelos genéricos, sin marcas ni matrículas.
- **Obra:** andamio en la torre blanca, vallas amarillas, sacos.
- **Comercios (inventados):** restaurante de adobe, heladería o bar en el soportal, inmobiliaria pequeña con letrero gris oscuro, quiosco de playa.
- **Suciedad:** muy poca en el paseo. Agujas de pino en juntas y rincones, arena arrastrada en las escaleras, óxido en rejas viejas, algún grafiti en puerta metálica.

---

## 8. Ideas de juego

### 8.1 Tres carriles paralelos a la costa

1. **Bajo:** arena de Sirenes → repisa de roca del cabo → arena de Vienesos. Abierto, con ruido de agua; el cabo es el punto de choque.
2. **Medio:** el paseo. Curvo, con pinos, pérgolas, bancos y muros bajos.
3. **Interior:** Vaixell, patios, callejones de la urbanización blanca. Distancias cortas.

**Enlaces verticales:** las dos escaleras, el zigzag de la punta y **uno nuevo en el cabo** [propuesta, no existe]: bajada de obra o andamio cerca de (100, 50), porque entre las dos escaleras hay ~205 m sin subir. Es la licencia más importante que pide el mapa.

### 8.2 Líneas de tiro medidas sobre el relieve [M]

| Línea | Metros | Resultado |
|---|---|---|
| Vaixell de punta a punta | 117 | Libre del todo: **la línea larga**. Cortarla con furgoneta y obra |
| Mirador del marco → cabo | 96 | Libre, copas en un 14 % |
| Tarima → arena de Sirenes N | 81 | Libre entre troncos (23 %) |
| Roca del espolón → orilla NE de Sirenes | 77 | Libre |
| Arena de Sirenes a lo largo | 76 | Libre: necesita cobertura |
| Punta infantil → arena de Sirenes N | 60 | Libre con copas (40 %) |
| Mirador del marco → arena de Vienesos | 47 | Libre con copas (20 %) |
| Cabo → arena de Vienesos | 58 | **Tapada por el borde**: hay que asomarse |
| Punta infantil → cabo | 146 | Libre sobre la cala: solo francotirador |

Regla: quien está arriba ve la orilla, pero no el pie del corte. Eso da vida al carril bajo.

### 8.3 Cobertura natural

- **Abajo:** bloques caídos de 1-3 m, uno cada ~10-12 m en la repisa del cabo; quiosco; barcas y patines de pedales varados [S]; escollera.
- **Paseo:** troncos (delgados: dan sombra, poca cobertura), bancos de hormigón, bolardos, muros de parterre, pérgolas.
- **Interior:** coches, tapias blancas, esquinas de la urbanización, contenedores.
- La valla de madera del borde **no debe parar balas**.

### 8.4 Zonas de objetivo

- **A:** arena de Sirenes N (−20, −15). El quiosco real está en el lóbulo sur (−59, −72); acercarlo aquí sería una licencia.
- **B:** patio de la piscina de la urbanización blanca (60, 115).
- **C:** quiosco y arena de Vienesos (125, 155).

### 8.5 Interiores que merece la pena abrir

1. Dos o tres casas de la urbanización blanca, con escalera exterior, terraza y salida a dos callejones.
2. Garaje de puertas granate del bloque de ladrillo: pasa de Vaixell al paseo por debajo.
3. Restaurante de adobe: comedor y cocina, dos puertas.
4. Planta baja y andamio de la torre blanca: primer y segundo nivel. Más arriba, cerrado.
5. Los dos quioscos de playa.
6. El paso inferior, como túnel de aparición y flanco.

### 8.6 Apariciones (comprobadas: suelo libre y dentro de A) [M]

**6 contra 6**
- Sur: (−135, 22), (−112, 16), (−92, 44).
- Norte: (12, 186), (40, 205), (112, 195).

**Todos contra todos (14):** las seis anteriores más (−15, −12), (−34, −28), (−24, −56), (118, 168), (66, 48), (108, 92), (−18, 113), (8, 42).

No usar (56, 118) ni (50, 150): caen sobre edificio o bajo cubierta en el LiDAR.

### 8.7 Cierre del mapa

- **NO:** barreras New Jersey, valla de la vía y pinos.
- **N:** valla de obra en el paseo de Penyals y portales cerrados.
- **S:** vallas y cinta por desprendimientos en la punta infantil; roca y agua abajo.
- **Mar:** hasta la cintura a ~10-15 m de la orilla y línea de boyas amarillas [S]. Más allá, regreso forzado.

---

## 9. Qué he podido mirar y qué no

| Tramo | Imágenes | Fecha |
|---|---|---|
| Normandia, Vaixell, esquina Vaixell-paseo, Àncora, Mediterrani, paso inferior | Buenas | **Feb. 2026** |
| Esquina Mediterrani-València | Buenas | **Feb. 2026** |
| Paseo del borde de Vienesos junto a Normandia | Buenas, **anteriores a la obra** | Jul. 2023 |
| Paseo alrededor de la península | Anteriores a la obra; lo nuevo, por fotos sueltas y foto aérea | Ago. 2021 / 2024-2026 |
| Fondo de València, paseo sur, punta infantil | Solo antiguas; alguna muy borrosa | 2012-2017 |
| Arena, escaleras y laderas de las dos calas | Recorrido a pie y fotos de visitantes | Oct. 2014; 2020 |
| Callejones interiores de la urbanización blanca | **Sin imágenes a pie**; solo desde fuera y desde el aire | — |
| Repisa de roca del cabo | **Sin recorrido a pie**; relieve y foto aérea | 2025 |
| Casas bajas de la punta infantil | Solo desde el aire | 2025 |

---

## 10. Fuentes

- Institut Cartogràfic i Geològic de Catalunya: terreno y superficie de 50 cm (2025) y foto aérea de 25 cm (2025). CC BY 4.0.
- Dirección General del Catastro: edificios, plantas y años (sin titulares).
- © Colaboradores de OpenStreetMap (ODbL): calles, escaleras, duchas, quioscos.
- Google Street View y fotos de visitantes: **solo miradas**, nada guardado por mí ni calcado.
- Sobre la obra y las calas: web municipal de Mont-roig del Camp, Diari de Tarragona, Diari Més, Infocamp, estudio redactor del proyecto de 2010, Ministerio (expediente de costas, solo la adenda), web de turismo de la Costa Daurada.
