# Zona 3 · Barri de Jaén (Miami Platja): recorrido calle a calle

Base para modelar el tercer mapa de Miami Platja: la plaza de Jaén, la avenida (antigua carretera N-340) y el damero de casas que la rodea.

- **Fecha del recorrido:** 23-12-2026.
- **Centro de referencia:** 41.0018, 0.9311 (E 326002, N 4541018 en EPSG:25831).
- **Coordenadas de este documento:** metros locales `(x, y)`, con x al este e y al norte, desde ese centro. E = 326002 + x; N = 4541018 + y.
- **Plano propio:** `zona_3_plano.png`, dibujado con Catastro y OpenStreetMap (caja en azul, polígono jugable en rojo, salidas con puntos).

**Cómo leer cada dato**

| Marca | Significado |
|---|---|
| **[V]** | Visto en Street View (imágenes de febrero de 2026, salvo que se diga otra cosa) o en la ortofoto de 2025 |
| **[M]** | Medido con los datos oficiales: terreno y superficie LiDAR del ICGC a 50 cm (oct-nov 2025), ortofoto del ICGC a 25 cm (2025) y Catastro |
| **[S]** | Supuesto: criterio propio, sin comprobar |

Los colores «a pie de calle» son estimaciones a ojo en sRGB, con la luz de la foto incluida. Para el albedo hay que rebajar un poco la saturación. No se da ningún número de portal, matrícula, marca ni persona. En las casas particulares se describen **tipos**, no una casa concreta.

## Resumen

1. **Es un barrio llano, ancho y bajo.** El suelo va de 23 a 29 m de cota, con pendientes del 1 al 3 %. Casi todo son casas de una y dos plantas (3 a 7 m de alero) con teja naranja. Solo sobresalen cuatro grupos: dos bloques salmón (12–15 m), dos bloques grises (12–15 m), los pinos (8–14 m) y, al fondo, un bloque curvo de 18–22 m.
2. **La plaza es el centro y no se parece a ninguna otra.** Suelo de caucho azul mar, un cráter de hormigón blanco de 16 m con el borde a 2,2 m, y una torre de juegos de unos 8 m con motivos submarinos.
3. **La avenida tiene dos caras.** Al noreste está reformada: losa gris, banda granate, carril bici, parterres. Al suroeste sigue en «urbanismo táctico»: asfalto viejo con círculos pintados en verde, celeste y blanco, olivos en macetones y barreras de plástico de colores.
4. **Propuesta:** caja de 284 × 246 m girada 40°, con un polígono jugable de unos 51.800 m² (igual que Albánchez, 52.000 m²).
5. **Hora recomendada:** media mañana de finales de septiembre (sol a 29° de altura y 119° de azimut). Da de frente en las fachadas que hacen reconocible el sitio.
6. **Riesgo principal:** la avenida mide unos 33 m de pared a pared y es casi recta. Sin coberturas intermedias, el mapa sería de francotiradores.

## 1. Rectángulo jugable propuesto

| | Lat, lon | E, N (EPSG:25831) | Local |
|---|---|---|---|
| **Centro** | 41.001718, 0.931236 | 326013, 4541009 | (11, −9) |
| Esquina norte | 41.003408, 0.931149 | 326010, 4541197 | (8, 179) |
| Esquina este | 41.002025, 0.933432 | 326198, 4541039 | (196, 21) |
| Esquina sur | 41.000027, 0.931324 | 326016, 4540821 | (14, −197) |
| Esquina oeste | 41.001410, 0.929041 | 325828, 4540979 | (−174, −39) |

- **Medidas:** 284 m en el sentido largo (rumbo 40°, suroeste → noreste) × 246 m. Es la caja de construcción.
- **Dentro caben [M]:** 73 edificios (16.400 m² de huella), 81 parcelas y cotas de 22 a 29 m.
- **Polígono jugable (51.800 m²), orientativo, para ajustar a fachada:** (−73,−115) (−106,−92) (−124,−60) (−141,−4) (−73,75) (−17,142) (12,124) (50,122) (84,112) (119,82) (130,46) (150,16) (120,−60) (114,−72) (62,−107) (20,−131) (−6,−112) (−30,−92).

**Por qué así**

- El giro de 40° es el que da la caja más pequeña para ese polígono. Las calles van a 34° y 53° (avenida), 45° (Conca y Ciudad Real) y unos −45° (transversales).
- Coge las dos caras de la avenida, la plaza entera y cuatro rutas paralelas: Ciudad Real, Conca, avenida y Rafael Alberti. Las unen cinco transversales: Còrdova, Málaga con la plaza, Granada, García Lorca y Miguel Hernández.
- Los bordes cierran solos: la nave del supermercado al sur, el muro de bloque y el pinar al sureste, las casas del otro lado de Ciudad Real al noroeste.
- **Fuera queda** la glorieta del suroeste (−124,−150) y el edificio redondo de ladrillo del noreste (147,170). Se ven desde dentro y deben ir como fondo modelado.

**Versión recortada, si el presupuesto aprieta:** quitar la calle Ciudad Real y cerrar por los patios traseros. Queda un polígono de 43.500 m² en una caja de 278 × 205 m. Se pierde la ruta de flanco del noroeste.

## 2. Plano comentado: calles, anchos y sentidos

Anchos medidos en el Catastro (de parcela a parcela) y en cortes de la ortofoto. Precisión de ±0,5 m. **Ninguna altura de bordillo está medida**: usar 12–15 cm en las calles viejas y 0–3 cm en pasos y vados [S].

| Calle | De pared a pared [M] | Reparto aproximado (de noroeste a sureste o de suroeste a noreste) [M/V] | Sentido (OSM) | Cotas [M] |
|---|---|---|---|---|
| **Avenida, tramo suroeste** (rumbo 53°) | 31–35 m | lateral peatonal pintado 8–9 · batería o parada de bus 3–5 · calzada 7 · batería 5 · lateral con carril bici 8 · nave | doble | 25,2–25,6 |
| **Avenida, frente a la plaza** (curva) | abierta; de la goma azul al frente del CAP, unos 45 m | banda granate 5 · parterre con banco curvo 4 · calzada 7 · dársena de bus 3 · carril bici 2,5 · explanada | doble | 25,6–25,9 |
| **Avenida, tramo noreste** (rumbo 34°) | unos 34 m | losa gris 5 · granate 4 · aparcamiento 2,5 · calzada 6,5 · parterre 3,5 · carril bici 2,5 · granate y losa 4–6 | doble | 25,9–26,2 |
| **Conca** (rumbo 45°) | 12,2 m (11–15) | acera 2,5–3 · calzada 5,5–6 con aparcamiento a un lado · acera 3–4,5 | único | 25,8–27,5 |
| **Málaga** | 19,8 m (19,5–21) | acera 3 · cordón 2,3 · calzada 6,5–7 con línea central · cordón 2,3 · acera 4 con alcorques | doble | 26,3–27,8 |
| **Granada** | 15,2 m (14–18) | acera 3–4 · cordón 2,2 · carril 3,5–4 · cordón 2,2 · acera 2,5–3 | único | 26,1–29,2 |
| **Ciudad Real** (rumbo 45°) | 12,5 m (11,5–13) | acera 2,5–3 · calzada 6,5–7 con aparcamiento a los dos lados · acera 2–2,5 | único | 27,1–28,8 |
| **Còrdova** | 15 m (14–20) | acera ancha 5,5 en parte de tierra · calzada 7,5 · acera 3 | único | 25,2–28,0 |
| **García Lorca** | 15,5 m | acera 3 · carril 4,5 · batería 5 · acera 2–2,5 | único | 23,7–25,7 |
| **Miguel Hernández** | 10,5 m más retranqueo | acera del CAP 3,5 · cordón 2,3–3 · carril 3 · franja privada pavimentada hasta 6 | único | 24,4–25,9 |
| **Antonio Machado** | 13,5 m más solar | acera 3,5 · carril 4,5 · batería 4,5 · solar de tierra con olivos | único | 25,1–26,3 |
| **Rafael Alberti** (rumbo 57–60°) | de la valla al muro, 10–11 m | acera 2,5 · cordón 2,2 · carril 4,5 · muro de bloque · talud con pinos de 10–12 m | único | 23,2–25,1 |

**Pendientes [M]:** Còrdova baja 2,8 m en 112 m (2,5 %); García Lorca, 2 m en 64 m (3 %); Granada, unos 2 m en 134 m (1,6 %); la avenida es casi horizontal. **El único salto fuerte está en el CAP**: su patio interior baja a 22,5 m, unos 3 m por debajo de la avenida, y sale por detrás a 24 m.

**Cruces**

- **Còrdova × Conca, Ciudad Real × Málaga, Ciudad Real × Granada, Conca × Granada [V]:** manzanas con chaflán. Asfalto abierto de 18–25 m, pasos de cebra en las bocas, línea de ceda discontinua.
- **Plaza [V]:** ya no es un cruce de cuatro calles. Conca hace una curva por el borde noroeste (una sola calzada, dos pasos de cebra) y los otros dos lados son peatonales.
- **Avenida × García Lorca y × Miguel Hernández [V]:** embocaduras estrechas con isletas ovaladas de plantas y paso de cebra; badén pintado con damero blanco.
- **Avenida × Granada [V]:** paso de cebra ancho, damero blanco en la banda granate.
- **Glorieta suroeste [V]:** pequeña, unos 8 m de radio, isla con plantas. Fuera del polígono.

## 3. La plaza de Jaén

Todas las medidas de este apartado son [M] salvo indicación.

| Elemento | Posición | Medida | Aspecto [V] |
|---|---|---|---|
| **Conjunto** | centro (3, 2) | unos 60 × 55 m entre fachadas y avenida | contorno orgánico, sin esquinas |
| **Goma azul** | todo el centro y el sur | unos 45 m de norte a sur | azul mar `#8DB8E8`, con zonas lavadas `#A9C8EE` y turquesa pálido al noroeste. En la ortofoto, `#A3C1CF`. Manchas blanquecinas de uso y juntas visibles |
| **Goma arena** | (−14, 22) | unos 17 × 14 m | ocre claro `#D9B377` a pie, `#EEDFB9` desde el aire; borde en onda contra el azul |
| **Anillo verde** | alrededor del cráter, norte y este | franja de 2 a 5 m en rampa | verde apagado `#7FA288` a `#AABCA8` |
| **Cráter de hormigón** | centro (6, −2) | 16 × 18 m; **borde a +2,2 m al oeste y suroeste, +1,1 al norte, +0,4 al este; fondo a cota de plaza** | hormigón blanco roto `#DAD6CC`, caras planas, escalones, cuerdas y toboganes amarillos. Es una media luna hueca abierta al este, no un cerro |
| **Torre de juegos** | (13, −17) | alto máximo medido 8,1 m; planta de unos 8 × 6 m | postes gris oscuro, paneles azules con submarino naranja, peces y burbujas, tejadillos azul y naranja, malla, tobogán abierto de acero y tubo gris cerrado hacia el este |
| **Red de trepa** | (17, −7) | unos 7 × 3 m | cuerda azul con postes |
| **Columpio de arco** | (25, −8) | unos 6 m de diámetro, alto 2–3 m | naranja `#E2683A` |
| **Pino central** | (4, 18) | alto 8,1 m, copa de 11 m | pino carrasco de copa densa, rodeado de goma |
| **Pino norte** | (3, 41) | alto 10 m, copa de 14 m | la copa tapa la entrada desde Conca |
| **Pino oeste** | (−11, −5) | alto 10 m, copa de 11 m | da sombra al borde del cráter |
| **Parterre este** | (22, 5) a (35, −4) | unos 20 × 6 m | grava volcánica pardo rojiza `#6B4A44`, lavanda, santolina, borde de acero corten y banco curvo blanco |
| **Bancos de losa** | brazo noreste, cuatro en fila | 7 m de largo cada uno, separados 10 m | línea de asiento oscura sobre losa clara |

- **Brazos peatonales [V/M]:** noreste, 57 m de largo y 12–15 de ancho, entre la goma y las casas; suroeste, 52 m y 8–12 de ancho, entre la goma y el pinar. Losa grande gris claro `#C9C5BC` a junta trabada, franjas rojas de botones `#A8503F` en los pasos.
- **Bordes de asiento [V]:** gaviones de malla con piedra pequeña beige, 45–50 cm de alto, rematados con losa blanca.
- **Lado de la avenida [V]:** banda de asfalto granate `#8E5A50`–`#9A6458` compartida por peatones y bicis, con flechas y dameros blancos.
- **Mobiliario [V]:** bancos de madera oscura y acero, papeleras cilíndricas de chapa perforada, bolardos en media esfera de hormigón gris claro, aros rojos para bicis, fuente de acero oscuro junto al gavión, boca de incendios roja, panel informativo blanco y morado.
- **Alumbrado [V]:** báculos inclinados azul gris oscuro de unos 9 m con brazo bajo hacia la acera; postes curvos tipo «caña de pescar» con varios focos sobre la goma; farolas peatonales de 4–5 m con disco translúcido.
- **Árboles jóvenes [V]:** en alcorque, con tres tutores de madera; sin hoja o amarilleando en febrero. Parecen plátano y melia o jabonero [S].

**Frente del CAP, al otro lado de la avenida [V/M]:** explanada circular de losa clara con una pérgola semicircular de marcos de acero gris, centro (49, −33), radio de unos 9 m y altura de unos 4 m; bancos, bicis aparcadas, parterres ovalados.

## 4. Fachada a fachada en los ejes principales

Alturas medidas por LiDAR sobre el terreno. «Alero» es la altura típica de la cubierta y «máximo» incluye chimeneas, casetones y petos.

### 4.1 Avenida, tramo noreste, lado noroeste (mira al sureste)

De la plaza hacia el noreste. Es **la fachada más reconocible** del mapa.

| Nº | Posición | Volumen [M] | Aspecto [V] |
|---|---|---|---|
| 1 | (42, 18) | 226 m², 2 plantas; alero 6,3, máximo 7,7 | **Esquina de la plaza.** Bar con terraza en el lado de la plaza. Revoco blanco y beige `#DCC49A`; **zócalo y persianas turquesa** `#3FA39A`; teja con alero; tienda pequeña con rótulo rosa |
| 2 | (31, 28) | 203 m², 2 plantas; máximo 7,1 | Casa a cuatro aguas con patio delantero blanco, da al brazo peatonal |
| 3 | (57, 22) | hueco de 4–5 m | Tramo estrecho con reja plegable blanca y balcón rojo; al lado, **patio abierto con portón** |
| 4 | (47, 41) | 292 m², 1 planta; 4,3 a 5,4 | **Taller gris** `#A6A6A8`: peto escalonado, tira de tejas rojas, portón grande abierto a un interior oscuro, rejas blancas; cubierta blanca |
| 5 | (61, 43) | 169 m², 1 planta; 4,1 | **Pizzería con arcos de ladrillo**, rótulo oscuro y terraza |
| 6 | (62, 51) | 179 m², 2 plantas; alero 7,9, máximo 10,9 | **Esquina con Granada, neoandaluza.** Revoco gris; arcos lobulados de ladrillo; balcón corrido en el primer piso con **balaustrada blanca**; cornisa de terracota; pináculos de ladrillo; rejas doradas; abajo, concesionario con rótulo negro; azotea pisable con casetones de teja |
| — | (85, 53) | cruce de Granada, 15 m | |
| 7 | (84, 75) | 213 m², 2 plantas; 6,2 a 7,3 | **Restaurante abandonado:** revoco beige, muro de piedra, marquesinas verdes en forma de paraguas, conífera alta; cubierta plana blanca desconchada. Antes, tapia blanca con remate gastado y maleza |
| 8 | (91, 99) | 378 m², 1 planta alta; 5,0 a 6,6 | **Nave blanca con zócalo y rótulo azules**, puertas azules, furgoneta y contenedor de obra verde delante |
| 9 | (99, 118) | 94 m², 2 plantas; 6,7 a 8,6 | Edificio crema con bazar (rótulo azul) y balcón. Ya es fondo |
| 10 | (126, 128) | 236 m², 2 plantas; 4,8 a 7,0 | Bar de esquina acristalado con zócalo de ladrillo y balcón largo. Fondo |

### 4.2 Avenida, tramo suroeste, lado noroeste (mira al sureste)

De la plaza hacia el suroeste.

| Nº | Posición | Volumen [M] | Aspecto [V] |
|---|---|---|---|
| 1 | (−15, −35) | 175 m², 2 plantas; alero 5,3, máximo 7,5 | **Oficina municipal.** Cubierta plana; revoco beige `#D8C7A6` con chorretones grises; **carpintería verde azulada** `#2F7F86`; franja de rótulo azul; terraza con pérgola de hormigón; tapia baja blanca desconchada hasta el ladrillo, con verja negra. Detrás, **pinar cerrado** con copas de 10–14 m |
| 2 | (−30, −43) | solar de unos 10 × 22 m | Terreno ocre `#BEA28A` tras la tapia |
| 3 | (−37, −45) | parte de 380 m²; 7,1 | Edificio blanco de 2 plantas con dos comercios (rótulo verde y rótulo negro), rejas enrollables de tubo blanco, tres ventanas y galería con baranda blanca |
| 4 | (−50, −55) | 4–7 m según la parte; patio interior | **Restaurante cerrado de 1 planta:** letras rojas en relieve, zócalo de pizarra oscura, lucernarios en diente de sierra, tapia de terracota |
| 5 | (−58, −57) | 142 m², 2 plantas y casetón; 6,1 a 8,4 | **Esquina con Còrdova:** crema, puerta marrón alta, balcón y barandas blancas, muro de piedra ocre. **Buganvilla magenta grande en el chaflán**, unos 6 × 5 m, visible desde el aire |
| — | (−62, −74) | cruce de Còrdova | |
| 6 | (−88, −72) | 256 m², 2 plantas; máximo 11,4 | Casa blanca con arcos y balaustradas rosa y blanca en dos niveles; tapia con setos |
| 7 | (−90, −80) | **pasaje de 6–8 m de ancho y 25 de largo** | Entre dos testeros ciegos crema `#E3D8C2`; suelo de tierra y hierba seca; portones marrones de chapa perforada |
| 8 | (−106, −81) | 190 m², 2 plantas; 7,3 a 8,4 | Hilera con teja y nave de cubierta gris detrás; pequeño bar con balaustrada blanca hacia la avenida |

### 4.3 Avenida, lado sureste (mira al noroeste)

| Posición | Volumen [M] | Aspecto [V] |
|---|---|---|
| (−50, −136) | 2.950 m²; cubierta a 5,5–7 m, máximo 8,6 | **Nave de supermercado.** Unos 90 m de fachada. Abajo 2,2 m de hormigón blanco; en medio, **mosaico de rectángulos marrones, grises, beige y blancos**; arriba, chapa gris oscura `#3C3F42`. Volumen alto oscuro en la esquina suroeste, con logotipo naranja (**inventar marca**). Una puerta de servicio y un panel mostaza. Detrás: paneles a rayas, escalera metálica de emergencia, muelle con puerta naranja |
| (−2, −99) y (20, −80) | 28 viviendas, 4 plantas y casetón; alero 12,3, máximo 15,5 | **Dos bloques grises** `#BDB5A8` manchados, planta en zigzag, ventanas de aluminio por parejas, banda vertical oscura, cubierta de teja. Seto de ciprés de 2 m sobre muro bajo. Detrás, piscina, cochera y aparcamiento |
| (75, −68) | 1.186 m²; 5,0 a 7,4 | **CAP.** Dos cuerpos en V con cubierta plana única a cota 30,0 (4 m sobre la avenida, casi 6 por detrás) y, entre ellos, **un patio en pendiente que baja hasta la cota 22,5** [M]. Paneles grandes marfil `#E6E3DB`, ventanas corridas; cuerpo trasero sobre pilares con lamas blancas; unas 65 placas solares en la cubierta; muro de contención agrietado detrás |
| (85, 5) | zócalo comercial de 1 planta; 4,0 | **Bajos con marco de hormigón visto** y seis escaparates de perfil oscuro; sillas y mesas apiladas. Encima, **terraza corrida de baldosa rojiza** de unos 36 × 15 m, a +3,8 m sobre la avenida |
| (98, −30) y (125, −5) | 96 viviendas; alero 11,6, máximo 14,8 | **Dos bloques salmón** `#D9A98C` con balcones metidos, separados por un **patio de unos 15 × 50 m** con baldosa rojiza, a la cota de la avenida (26,1) y casi 1,5 m por encima del final de Miguel Hernández; al fondo, piscina |
| (166, 41) | 1.112 m²; 10,9 a 12,4 | **Bloque blanco de galerías:** 3–4 plantas, puertas de madera, baranda blanca fina, teja, escaleras abiertas de hormigón. Delante, solar de tierra con olivos viejos y muro bajo de piedra. Fondo del este |

### 4.4 Calles interiores: tipos de casa

Se dan como repertorio para componer las hileras. Las proporciones salen del Catastro [M]: en la parte central, 62 cuerpos de dos plantas y 93 de una; casi todo de los años 70 y 80 (46 de 59 edificios).

| Tipo | Medidas [M] | Rasgos [V] | Dónde |
|---|---|---|---|
| **A. Bloque bajo de esquina** | 2 plantas, alero 7,1–7,5 | Paño beige con **marcos verticales granate** `#6B3A36`, alero de teja, barandas blancas, antenas; muro bajo de piedra ocre irregular con verja blanca y arbusto crecido | Conca × Málaga |
| **B. Hilera de dos plantas** | 6–8 m de frente, alero 6,2–6,7 | Crema con **recercados ocre** `#D9A441`; balcón con baranda blanca o verde; portón enrollable crema; a veces casetón de azotea | Conca, Ciudad Real, Còrdova |
| **C. Casa baja con porche** | 1 planta, alero 3,0–3,5 | Arcos blancos, chimenea, tapia con celosía de hormigón, portón de lamas | Ciudad Real, Granada, Conca norte |
| **D. Gemelas de piedra o ladrillo** | 2 plantas | Amarillo y ladrillo; balaustradas blancas; escalera abierta en medio; **armarios de contadores de hormigón** en la tapia | Ciudad Real |
| **E. Casa chapada** | 2 plantas | Piedra crema irregular con esquinas y fajas de ladrillo rojo; rejas en rombo | Conca |
| **F. Medianera ciega** | hasta 7 m | Gris, con **letras pintadas casi borradas** (texto inventado) o ladrillo sin revocar | Conca, Còrdova |
| **G. Cobertizo o garaje viejo** | 3–4 m | Blanco desconchado, puerta negra de dos hojas, chapa ondulada oxidada | Conca, traseras |
| **H. Casa sobre pilares** | 2 plantas | Coches debajo | Granada |

- **Colores de fachada, de más a menos frecuentes [V]:** blanco roto `#EDE8DC`, crema `#E3D8C2`, beige `#DCC49A`, amarillo pálido `#E5C97A`, melocotón `#E3B48F`, salmón `#D9A98C`, ocre `#C99A55`, naranja `#D98A4E`. Sueltos: gris taller, turquesa y azul en zócalos.
- **Revoco [V]:** rugoso de gota o proyectado, con lavado gris bajo alféizares, petos y barandas; desconchados en tapias y zócalos hasta el ladrillo hueco.
- **Persianas [V]:** enrollables de plástico, blancas o marrones, a media altura. Rejas rectas blancas o negras; pocas de forja.
- **Cubiertas:** teja cerámica naranja, a pie `#C4573A` a `#C8724F`, en la ortofoto `#DEA588` [M]; a dos y cuatro aguas con poca pendiente. Azoteas de baldosa rojiza, cubiertas de chapa blanca en talleres, fibrocemento gris en cobertizos. Placas solares y piscinas pequeñas en varios patios [V].

**Conca, lado noroeste, de Còrdova a la plaza [V]:** hilera baja y de dos plantas con garajes; edificio largo con bajo blanco, puertas marrones y piso retranqueado con **peto de ladrillo rojo**; acceso en arco chapado en piedra; bloque de esquina tipo A.
**Conca, lado sureste [V]:** pinar tras muro blanco agrietado con valla negra; almacén con azotea, puerta gris y portón de chapa oxidada; casas con pino en el chaflán de Còrdova.
**Conca, de la plaza a Granada [V]:** medianera gris con letras borradas junto a un **patio de coches usados** con malla negra sobre murete de piedra; casa con galería acristalada y escalera exterior; solar al este, junto al pino norte.
**Granada [V]:** tapia ocre de unos 2,5 m de un solar con pinos (copas de hasta 12 m [M]); bar blanco de esquina con ventanales y pilares de piedra; casa amarilla con balaustrada; vista al noroeste con un solo monte oscuro.

## 5. Suelos

| Suelo | Dónde | Aspecto [V] |
|---|---|---|
| Asfalto viejo | avenida suroeste, calles interiores, Rafael Alberti | gris medio `#8A8178`, grietas selladas en negro, parches rectangulares, pintura cuarteada |
| Asfalto nuevo | avenida noreste | gris oscuro `#5A5653`, liso |
| Asfalto granate | plaza y avenida noreste | `#8E5A50`–`#9A6458`, más oscuro en las juntas de los paños |
| Pintura táctica | laterales de la avenida suroeste | anillos y círculos de 1 a 3 m en verde agua, celeste y blanco; fondo verde grisáceo lavado; desgaste en las rodadas |
| Panot beige | aceras interiores | baldosa hidráulica de unos 20 cm en retícula, `#CFC3AE`, con tapas oxidadas y vados |
| Losa gris grande | plaza y avenida noreste | hormigón claro a junta trabada, `#C9C5BC` |
| Caucho continuo | juegos | azul, arena y verde, con mate irregular y costuras |
| Grava volcánica | parterres | pardo rojizo `#6B4A44` |
| Tierra y hierba seca | solares, pasaje, talud de los pinos | ocre `#BEA28A`, pinaza bajo los pinos |
| Baldosa rojiza | terrazas de los bloques salmón, azoteas | `#C98A6E`, con manchas claras |

Marcas viales [V]: cebras blancas; discos «30» rojo y blanco pintados; zigzag amarillo y «BUS» en la parada; bordillo amarillo en vados; plaza azul y plaza amarilla con aspa en Miguel Hernández; cruces de rejilla amarilla en Machado y Miguel Hernández.

## 6. Mobiliario, señales, alumbrado y cables

- **Parada de autobús [V]:** marquesina **roja** `#B3232B` con vidrio, en la dársena frente a la plaza.
- **Urbanismo táctico, avenida suroeste [V]:** **olivos en macetones redondos gris oscuro** de 1,2–1,5 m, cada uno dentro de un anillo pintado (unos veinte en el tramo jugable, contados sobre la ortofoto); **barreras de plástico tipo New Jersey** en verde pálido, celeste, verde y blanco, alguna con pintadas o cheurones rojos; bolardos flexibles verdes torcidos; bancos de madera entre macetones; papeleras de listones.
- **Avenida noreste [V]:** bolardos flexibles rojos y blancos en carga y descarga, armarios metálicos de servicios, radar informativo con placa solar.
- **Señales [V]:** paso de peatones, badén, prohibido aparcar, dirección obligatoria (disco azul), carril bici, límite 30. Sin placas de portal ni nombres reales.
- **Contenedores [V]:** contenedor metálico **naranja** para ropa en Málaga; cercado de tablones junto al bordillo en Ciudad Real, que parece una isla de basura [S]. No vi bien los contenedores de reciclaje: poner tres o cuatro como en cualquier barrio [S].
- **Tendido [V]:** es un rasgo fuerte de Conca, Ciudad Real y Còrdova. **Postes de madera**, algunos inclinados o en A, y postes de hormigón y celosía; haces de cable negro con cocas y cajas; cables grapados bajo el alero que saltan de casa a casa. En la avenida reformada y la plaza va enterrado.
- **Alumbrado interior [V]:** columnas grises con cabeza de disco; en la avenida suroeste, columnas grises viejas de doble brazo.
- **Contadores [V]:** armarios de hormigón prefabricado metidos en la tapia, puertas de lamas o chapa.

## 7. Vegetación

| Especie | Dónde | Tamaño [M] |
|---|---|---|
| **Pino carrasco** | plaza (3), jardín de la oficina (6–8), chaflanes de Conca, solar de Granada, Rafael Alberti | 8–14 m de alto, copas de 8–14 m |
| **Conífera alta** | patio de la manzana noreste (44, 58) | 14,7 m; punto más alto fuera de los bloques |
| **Olivo** | macetones de la avenida; olivos viejos en el solar de Machado | macetón: 2–3 m [S]; solar: copas de 3–5 m |
| **Morera o plátano desmochado** | Málaga, Granada, Ciudad Real, Còrdova | copas de 3–4 m en la ortofoto de verano; en febrero, muñones con nudos [V] |
| **Buganvilla** | chaflán de Còrdova × avenida | masa magenta de 6 × 5 m |
| **Ciprés en seto** | bloques grises | 2 m [V] |
| **Setos y arbustos** | tapias de Conca y Ciudad Real | 1,5–2,5 m, uno enorme recortado [V] |
| **Parterres nuevos** | plaza y avenida noreste | lavanda, santolina, olivilla gris de flor azul (*Teucrium fruticans*), margarita amarilla (*Euryops*); 0,3–0,9 m [V] |
| **Naranjo, palmera, algarrobo** | sueltos en patios | [V] |
| **Hierba seca** | juntas, pie de tapia, solares | [V] |

## 8. Vehículos y vida cotidiana

- **Coches [V]:** utilitarios y todocaminos blancos, grises y negros; algún rojo y azul; furgonetas blancas de reparto y de oficio; una grúa en Granada; bicis en el CAP. En los datos aéreos hay **entre 100 y 200 coches aparcados** en la caja (estimado a ojo). Con 40–60 basta.
- **Señales de vida que se pueden contar sin personas [V/S]:** terraza a medio montar con sillas apiladas; portón de taller entornado con radio; ropa tendida en azoteas; toldo recogido; bici de niño apoyada en el gavión; pelota en el cráter; cajas de reparto en la trasera del súper; cartel de «se vende» en un balcón; mercadillo semanal en la calle de Cadis, que puede asomar como dos puestos plegados junto a Granada.
- **Los comercios** llevan rótulos inventados: bar de esquina con toldo claro, panadería con rosa, taller de coches gris, pizzería oscura, compraventa en negro, bazar en azul, supermercado con naranja. Tamaño normal de rótulo: 0,6–0,9 m de alto y todo el frente.

## 9. Luz y ambiente

**Orientación.** Las fachadas del noroeste de la avenida miran al sureste (124° en el tramo noreste y 143° en el suroeste). Conca y Ciudad Real van a 45°, así que un lado mira al sureste y el otro al noroeste.

| Hora (22 de septiembre) | Sol: altura / azimut (calculado) | Qué pasa |
|---|---|---|
| **10:30, recomendada** | **29,1° / 119,0°** | Sol de frente en las fachadas con más carácter: turquesa, taller, arcos de ladrillo, balaustrada, oficina y tapias. Sombras de 1,8 veces la altura: un pino de 10 m deja 18 m sobre la goma azul; la nave tapa el lateral pintado del sureste y deja al sol el otro lado |
| 18:30 | 14,8° / 256,7° | Muy bonita sobre tejas y a lo largo de la avenida, pero **deja en sombra toda la fachada principal** |
| 10:00–11:00 | 24,0° a 33,9° / 112,8° a 125,8° | Margen útil alrededor de la recomendada |

- **Por qué por la mañana:** es la única franja que ilumina de frente la fachada reconocible de la avenida.
- **Choque con las otras zonas:** los documentos de las zonas 1 y 2 también proponen media mañana (10:15 y 10:45). Si se quiere una luz distinta por mapa, este barrio aguanta bien las 18:30, porque su encanto de tarde está en tejas, pinos y sombras largas; el precio es la fachada noroeste de la avenida en sombra, que habría que compensar con rebote y luces de local encendidas.
- **Cielo [V]:** azul limpio y saturado con cúmulos blancos hacia el mar. Orientativo: cenit `#3F78C4`, horizonte `#BFD8EA` [S].
- **Mar:** **no se ve desde ningún punto a pie de calle que mirara**. Lo tapan los pinos y los bloques, y está a unos 500 m al sureste. Desde las cubiertas de 15 m podría asomar una línea [S]. Color para esa línea: `#3E7FA6`, con bruma clara [S].
- **Fondo tierra adentro [V]:** montes bajos gris azulado al suroeste por la avenida y un monte oscuro único al final de Granada y Málaga.
- **Aire [S]:** brisa marina suave, pinaza en el suelo, gorriones y tórtolas, tráfico lejano, compresor de taller, persiana que sube.
- **Rebote:** la goma azul y la banda granate tiñen de color los bajos cercanos. Merece la pena que la luz horneada lo recoja.

## 10. Ideas de juego

### Líneas de tiro

Largo entre los dos puntos y qué corta la vista a 1,6 m del suelo, medido con el modelo de superficie (cuenta coches, árboles y copas de 2025, así que es orientativo).

| Línea | Largo | Obstáculos reales |
|---|---|---|
| Avenida suroeste, del pasaje al cruce de la plaza | 155 m | casi limpia: algún coche y maceta. **Peligrosa** |
| Ciudad Real | 167 m | coches y copas; hay que cortarla |
| Granada, de la avenida a Ciudad Real | 134 m | dos coches |
| Alberti, de la trasera del súper a Miguel Hernández | 115 m | coches |
| Còrdova, de Ciudad Real a la avenida | 112 m | **ninguno** |
| Avenida noreste | 101 m | coches y árboles jóvenes |
| Conca, de Còrdova a Málaga | 90 m | coches y poste |
| Miguel Hernández, García Lorca, Machado | 62–72 m | coches en batería |
| Brazos de la plaza | 52–57 m | copas de pino, bancos |

- **Largas (dos o tres, no más):** avenida en cada tramo (la curva de la plaza ya impide ver de punta a punta) y Granada. Cortar a 60–80 m con autobús parado, macetones, barreras de colores, camión de reparto, quiosco o puestos de mercado plegados.
- **Còrdova y Ciudad Real** necesitan un corte a media altura: contenedor de obra, grúa averiada, furgoneta cruzada.
- **Cortas:** cráter y torre, pasaje entre testeros, pinar de la oficina, patio de coches usados, patio cerrado de los bloques salmón, patio hundido del CAP, traseras con cobertizos.

### Coberturas naturales

Macetón con olivo (1,2–1,5 m), barrera de plástico (0,8–1 m, **no debe parar balas**), gavión (0,5 m, agachado), borde del cráter (hasta 2,2 m), marquesina roja, muros bajos de piedra con verja, coches, armarios de contadores, muro de bloque de Alberti (1–1,2 m), pérgola del CAP (pilares finos), bancos de losa.

### Alturas y rutas alternativas

| Altura | Lugar | Acceso propuesto |
|---|---|---|
| +2,2 m | borde del cráter | rampa verde y escalones, abierto por varios lados |
| +3 a +5 m | plataformas de la torre | escalera y red; sale por el tubo |
| +3,8 m | terraza sobre los bajos comerciales | en la ortofoto hay dos cuerpos alargados en las esquinas, (75, −17) y (105, 20), que parecen rampas o escaleras [S] |
| +4 m | cubierta del CAP, con placas solares como parapeto | escalera de mantenimiento inventada |
| +4 a +5 m | cubiertas del taller y la pizzería | escalera del patio con portón; lleva al balcón de la balaustrada |
| +4 m | balcón corrido de la esquina neoandaluza | interior del concesionario |
| +3 a +4 m | azotea del almacén de Conca | escalera exterior |
| −3 m | patio hundido del CAP | por la trasera, desde García Lorca y Miguel Hernández, o por dentro |

Prohibir las cubiertas de más de 8 m (bloques, nave) para no abrir vistas sobre todo el mapa.

### Interiores que convendría abrir

1. **Taller gris** (292 m²): comunica avenida y patio. Foso, elevador, neumáticos.
2. **Bar turquesa** (226 m²): dos puertas, a la plaza y a la avenida; escalera al piso.
3. **Concesionario neoandaluz** (179 m²): bajo acristalado y balcón arriba.
4. **Pizzería** (169 m²): arcos, cocina con salida al taller.
5. **Restaurante abandonado** (213 m²): base noreste, oscuro, con mobiliario tapado.
6. **Oficina municipal** (175 m²): salida al pinar.
7. **Restaurante cerrado con lucernarios:** luz cenital y paso al patio interior.
8. **Un local de los bajos salmón:** con escalera interior a la terraza.
9. **CAP, vestíbulo y pasillo:** atajo de la avenida a Miguel Hernández y a la trasera baja.
10. **Almacén del súper** (solo unos 15 × 12 m): puerta de servicio en la avenida y muelle en Alberti.
11. **Una casa en hilera inventada con patio:** une Conca con Ciudad Real y evita una manzana de 110 m sin paso.

El interior de todos ellos es **supuesto**: no vi ninguno por dentro.

### Puntos de salida (6 contra 6)

Comprobados fuera de edificios y sin obstáculos en el modelo de superficie, salvo (−27,−32), que está bajo los pinos.

- **Base suroeste, el pasaje:** (−90,−80) (−84,−88) (−101,−50) (−93,−46) (−68,−88) (−78,−94).
- **Base noreste, el restaurante abandonado:** (76,72) (70,78) (100,66) (60,72) (110,78) (78,58).
- **Separación:** unos 220 m en línea recta. Ninguno de los 36 pares de salidas se ve entre sí [M, con el modelo de superficie]. Hay tres rutas de peso parecido: Ciudad Real y Granada, Conca y plaza, avenida y Alberti.
- **Equilibrio:** la base noreste está más cerca de los interiores buenos; compensar con la oficina, el restaurante de lucernarios y el pinar para la suroeste.

**Todos contra todos (13):** (−19,0) (−27,−32, bajo el pinar) (−128,−2) (−62,72) (−10,128) (14,44) (120,36) (108,−20, patio de los bloques salmón) (104,−62) (56,−94) (−14,−60) (49,−33) (37,−3).

**Objetivo central:** el cráter de la plaza. Tiene fondo hundido, tres bocas y nadie lo domina del todo salvo la torre.

## 11. Rasgos que lo distinguen de cualquier otro barrio

1. Goma azul mar en medio de casas de teja.
2. Cráter blanco de hormigón y torre submarina, con el pino metido en la goma.
3. Avenida que cambia de cara justo en la plaza: granate y losa a un lado, círculos pintados al otro.
4. Olivos en macetones dentro de anillos pintados.
5. Neoandaluz de ladrillo lobulado y balaustrada junto a un taller gris.
6. Chaflanes amplios y calles muy anchas para casas tan bajas.
7. Postes de madera inclinados y cables en un barrio de playa.
8. Pinos carrascos por encima de los tejados.
9. Una nave de supermercado de 90 m tan cerca de casas de los años 70.
10. No se ve el mar, pero se huele: pinos, luz, bloques de veraneo cerrados fuera de temporada.

## 12. Piezas nuevas

**Hay que hacer (modelos):** torre de juegos submarina; cráter; red de trepa, columpio de arco, columpio de cesta y juego infantil pequeño; macetón redondo grande; barrera de plástico de colores (la New Jersey existente es de hormigón); marquesina de bus roja; pérgola semicircular; gavión con losa; bolardo semiesférico y bolardo flexible; tres farolas nuevas (inclinada, caña, disco) y la columna gris de disco; poste de madera con cables y poste de celosía; papelera perforada y papelera de listones; aparcabicis de aro rojo y bici; fuente de acero; boca de incendios; contenedor naranja de ropa; armario de contadores de hormigón; radar con placa solar; señales nuevas; balaustrada blanca; arco lobulado de ladrillo; reja enrollable de tubo; portón de chapa perforada; paraguas verde; todocaminos moderno y utilitario moderno, grúa, autobús; pino con copa ancha de 14 m, conífera de 15 m, morera desmochada, buganvilla de masa grande, seto de ciprés, lavanda, santolina, olivilla y margarita.

**Materiales:** caucho continuo (azul, arena, verde), asfalto granate, asfalto con pintura táctica, panot de 20 cm, losa gris trabada, grava volcánica, gavión, acero corten, revoco de gota envejecido en ocho colores, teja mixta naranja, mosaico de la nave, chapa gris oscura, panel marfil del CAP, ladrillo visto terracota, piedra ocre irregular, celosía de hormigón, bloque de hormigón con pintadas, baldosa rojiza de azotea.

**Se puede aprovechar del proyecto:** `pine_tree_01/02`, `olive_tree_01/02`, `orange_tree_*`, `bougainvillea_wall_*`, `palm_pot_01`, `van_delivery_01`, `car_*`, `skip_rubble_01`, `bin_container_*`, `igloo_glass_01`, `terrace_chair_01`, `terrace_table_01`, `parasol_01`, `market_stall_01`, `ac_unit_01`, `satellite_dish_01`, `tv_antenna_*`, `laundry_line_01`, `cable_bundle_*`, `tire_stack_01`, `workbench_01`; materiales `asphalt`, `curb`, `alb_teja`, `brick`, `concrete`, `corrugated`, `plaster_old`.

**Aviso de rendimiento:** los coches actuales tienen unos 80.000 triángulos cerca y 15.000 lejos. Con 40–60 coches, el presupuesto de 900.000 triángulos no llega sin un nivel lejano mucho más ligero (2.000–3.000) y sin instanciar.

## 13. Qué se pudo ver y qué no

| Calle | Estado |
|---|---|
| Avenida, de la glorieta a Cadis | Vista completa, febrero de 2026 |
| Conca, Granada, Miguel Hernández, García Lorca | Vistas, febrero de 2026 |
| Rafael Alberti | Vista en dos puntos, febrero de 2026 |
| Ciudad Real, Còrdova | Vistas en dos o tres puntos cada una |
| Málaga | Solo entre la plaza y Ciudad Real |
| Toledo, Sevilla, Cadis | Solo un cruce de cada una; quedan fuera del polígono |
| Antonio Machado | **Imagen de julio de 2019**, anterior a la reforma |
| Interior de la plaza y sus dos brazos peatonales | **No hay imagen a pie**; vistos desde los bordes y desde la ortofoto |
| Guadalajara, Sòria, Almeria | No miradas; fuera del polígono |
| Patios traseros, azoteas y pasajes interiores | Solo desde el aire |
| Interiores y noche | Sin imágenes: todo supuesto |

- **Olivos y copas:** la ortofoto es de 2025 y los pinos dan sombra densa; bajo ellos no se ve el suelo.
- **Nombres:** OSM y otros mapas llaman todavía «Conca» y «Jaén» a los dos brazos que ahora son peatonales.
- **Alturas:** salen del LiDAR; las de edificios bajo árboles pueden venir infladas. La torre de juegos es de malla y postes, así que su máximo real puede pasar de 8,1 m.

## 14. Fuentes y licencias

| Fuente | Uso | Licencia |
|---|---|---|
| ICGC: terreno y superficie LiDAR 50 cm (2025), ortofoto 25 cm (2025) | medidas y colores desde el aire | CC BY 4.0, «Institut Cartogràfic i Geològic de Catalunya» |
| Dirección General del Catastro (INSPIRE, municipio 43093) | huellas, plantas, décadas, parcelas | reutilización con cita |
| OpenStreetMap | nombres, sentidos, ejes | ODbL, «© OpenStreetMap contributors» |
| Google Street View | **solo mirar**; no se ha calcado ni se usa como textura | con derechos |
| Diari de Tarragona, noviembre de 2021 (`https://www.diaridetarragona.com/costa/151069/`) | reforma de la avenida entre Cadis y Málaga, con la plaza: de cuatro calles a dos, aceras más anchas, carril bici y juegos | con derechos, solo información |

No encontré historia propia del «Barri de Jaén»; solo que el núcleo nació de una promoción de los años 50.
