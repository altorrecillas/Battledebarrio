# Zona 1 — Plaça de Tarragona (Miami Platja, Mont-roig del Camp)

Ficha de reconocimiento para construir el mapa. Redactada el 23-12-2026.

**Cómo leerla.** Cada dato lleva su origen:

- **[V]** visto en Street View o en foto pública (se indica la fecha cuando importa).
- **[M]** medido por mí sobre los datos oficiales que ya están en el disco (LiDAR y ortofoto 2025 del ICGC, Catastro).
- **[O]** sacado de OpenStreetMap.
- **[S]** supuesto razonable, sin comprobar. No darlo por real.

Los colores sRGB son a ojo desde foto (balance de blancos desconocido): sirven como punto de partida, ±12 por canal.
Todos los rótulos comerciales del juego serán inventados: aquí solo se anota tipo, tamaño, colores y estilo.

---

## 0. Sistema de coordenadas y rectángulo propuesto

- Origen local: **E 326721, N 4541890** (EPSG:25831) = 41.00980, 0.93940. `x` = este, `y` = norte, en metros. El norte verdadero está a −1,35° del norte de cuadrícula.
- Cotas absolutas ortométricas (m).
- Ejes del mapa. Centro de la plaza **C = (20, −5)**.
  - **u** = avenida del Mar hacia el mar, rumbo de cuadrícula **123,7°** → vector (0,832; −0,555).
  - **w** = perpendicular, rumbo **33,7°** → vector (0,555; 0,832).
  - Conversión: `x = 20 + 0,832u + 0,555w` · `y = −5 − 0,555u + 0,832w`.
- Las calles Tortosa, Mallorca, Lanzarote y París están alineadas con esos ejes; la avenida de Barcelona va a **rumbo 48°** (14° cruzada respecto a la trama). Ese cruce en diagonal es lo que da forma a la plaza.

### Rectángulo recomendado: 300 × 200 m, girado 33,7°

`u ∈ [−83, +217]`, `w ∈ [−120, +80]` · centro local (64,6; −58,8) = E 326785,6 N 4541831,2 = **41.00928, 0.94019** · lado largo a rumbo 123,7°.

| esquina | local (x, y) | lat, lon |
|---|---|---|
| tierra-sur (u−, w−) | (−116, −59) | 41.009246, 0.938045 |
| tierra-norte (u−, w+) | (−5, 108) | 41.010767, 0.939317 |
| mar-norte (u+, w+) | (245, −59) | 41.009322, 0.942330 |
| mar-sur (u+, w−) | (134, −225) | 41.007800, 0.941058 |

**Por qué este y no un cuadrado centrado en la plaza:**

1. La plaza sola es un disco abierto de unos 90 m: preciosa pero sin rutas. Lo que la convierte en mapa es la bajada de la avenida del Mar hasta la **pasarela peatonal** sobre la antigua vía, con el mar detrás.
2. Los lados del rectángulo coinciden con las calles, así que los cierres caen casi siempre en tapias y fachadas; las calles se cortan en perpendicular.
3. El borde sur cae justo sobre un **barranco con pinar de 10 m de hondo** (§2.9): cierre natural y tercera ruta a la vez.
4. Dentro quedan 34 edificios (131 volúmenes de Catastro, unos 10.400 m² en planta) y unas 400 copas o setos de más de 3 m [M]. Es un 15 % más de superficie que Albanchez (200 × 260).

**Saliente opcional**: 20 × 80 m en `u ∈ [30, 110]`, `w ∈ [80, 100]`, para que el bloque largo de bandas turquesa (§3.7) entre completo; si no, queda como fachada-límite.

**Alternativa compacta 260 × 200** (mismo presupuesto que Albanchez): `u ∈ [−83, +177]`, mismo `w`; centro 41.009380, 0.939987. La pasarela pasa a ser decorado no pisable. Se pierde la mejor altura del mapa; solo la usaría si el rendimiento obliga.

### Qué estado de la plaza modelar (decisión importante)

La plaza está **en obras**. Lo comprobado:

- Ortofoto 2025: plaza antigua intacta. LiDAR de oct–nov 2025: aparecen vallas de unos 2 m rodeando las dos medialunas [M]. Street View de febrero de 2026: cartel de tráfico cortado por obras y vallas amarillas hacia la plaza [V].
- Prensa local: tercera fase de la avenida de Barcelona, con plaza nueva de unos 8.300 m² (pérgola metálica de 8 m de alto con 1.000 m² de lamas de madera, chorros de agua pisables, juegos, palmera metálica de 10 m, pavimento de colores inspirado en Miró, un carril por sentido, la esfera se conserva). Fin previsto hacia el verano de 2027.

**Recomendación: «verano de 2025, justo antes de las obras»**. Es el estado que reconoce todo el mundo, el único bien documentado y con cotas medidas. Las vallas, bloques de hormigón y acopios de obra reales pueden usarse como coberturas en un rincón (§6). La plaza nueva solo se conoce por imágenes del proyecto, con derechos: no la usaría.

---

## 1. Forma y niveles de la plaza

### 1.1 Planta [M, ortofoto + LiDAR]

- **Isla circular de unos 70 m de diámetro**, centro (19,8; −4,9).
- **Calzada anular** de unos 9 m, sentido único antihorario, dos carriles marcados con discontinua y aparcamiento en cordón pegado al bordillo exterior en varios tramos. Radio del eje ≈ 39,5 m; bordillo exterior ≈ 44–46 m.
- Seis bocas: Espenyals norte, avenida de Barcelona noreste, avenida del Mar sureste, Espenyals sur, avenida de Barcelona suroeste, avenida del Mar noroeste. Paso de cebra en cada una.
- La isla **no es un jardín cerrado**: la parte en tres una franja noreste–suroeste que es el trazado de la antigua carretera nacional, convertido en **aparcamiento central**.

```
                 N (Espenyals norte)
                        |
     edificio bajo      |        solar con pinos
     con cubierta  .----+----.        / av. Barcelona NE (laterales + setos)
     en arco    .-'  medialuna '-.   /
   av. Mar --- /   NO  (ESFERA)  \ /
   (sube)     |  ~~~seto~~~~~~~~  |      farmacia / bloque turquesa
   edificio   | = APARCAMIENTO ===|
   comercial  |  ~~~seto~~~~~~~~  |
   poligonal   \   medialuna SE  / \
   PB+1         '-. (césped,   .-'   \ av. del Mar SE (baja 3 %) ---> pasarela ---> MAR
      av. Barcelona '--+-----'  pinos en acera
      SO (pavimento    |
      rojo)     supermercado / Espenyals sur
```

### 1.2 Las tres piezas de la isla

1. **Franja central de aparcamiento** (≈ 1.760 m² [O]). Pasillo de sentido único con plazas **en batería oblicua a los dos lados**, marcas blancas rematadas en T, alguna plaza de motos y zonas rayadas; asfalto gris claro viejo, muy cuarteado, con una junta longitudinal marcada (~#9b9890). A cada lado, seto recortado discontinuo de 0,9–1 m y un **paseo de baldosa rosada/salmón** de unos 5 m (~#cfa89a) con bancos y papeleras [V, jul 2019; M]. El extremo noreste se cierra con postes flexibles azules y blancos.
2. **Medialuna noroeste: «la Esfera»**, la oficina de turismo. **Cúpula geodésica** de unos 7 m de diámetro y 3,7 m de alto en (−4; 2) [M], con paneles triangulares de lona crema (~#e3cfa9) y triángulos acristalados azul oscuro [V]. Se alza sobre plataforma circular clara, con **rampa en espiral**, muretes bajos blancos y de gavión, bancos blancos. Alrededor, tierra arenosa beige (~#d8c39c) con hileras de plantas jóvenes y **goteros marrones a la vista**, un parterre de flor roja y una palmera datilera.
3. **Medialuna sureste: césped**, verde algo seco (~#7fa03a), con dos palmeras canarias grandes en ≈ (50; −6) y (33; −30) (copa a unos 11 m), grupos de **moreras de copa ancha y baja** (4–4,5 m) y bancos de hormigón crema.

Dos **chopos plateados** altos asoman en el lado norte de la isla: (24; 26) y (16; 17), de 16–18 m [M]. Son el punto más alto de la plaza y se ven desde todas las bocas.

### 1.3 Niveles [M]

La plaza **no es plana**: cae 1,6 m de noroeste a sureste (≈ 2 %).

| rumbo desde el centro | 0° | 30° | 60° | 90° | 120° | 150° | 180° | 210° | 240° | 270° | 300° | 330° |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| cota de la calzada anular | 23,20 | 23,04 | 22,65 | 21,98 | 21,69 | 21,69 | 22,08 | 22,85 | 23,14 | 23,19 | 23,28 | 23,27 |

La isla está entre 0,2 y 0,6 m por encima de la calzada (22,06–23,90); lo más alto es el lado oeste, junto a la esfera. El edificio comercial del oeste tiene su **zócalo-podio** otros 0,5–0,8 m por encima de la acera [V].

---

## 2. Plano comentado, calle a calle

Anchos medidos sobre la ortofoto de 25 cm (±0,3 m). Orden de izquierda a derecha **mirando en el rumbo indicado**.

### 2.1 Avenida de Barcelona, tramo suroeste (remodelado) — de (−24, −42) hacia (−126, −139)

Doble sentido, un carril por sentido, zona 20, **plataforma única sin bordillo**. Sección en (−55, −71) mirando al noreste, 33 m entre fachada y tapia:

| pieza | ancho |
|---|---|
| fachadas de comercio (lado noroeste) | — |
| banda de losa gris clara junto a fachada (~#c9c4bb) | 5,0 m |
| banda de **pavimento rojo pigmentado** con árboles, bancos, bolardos (~#a8584a) | 4,2 m |
| bahía de aparcamiento o parterre | 2,1 m |
| línea blanca continua, calzada de asfalto oscuro, línea blanca | 7,0 m |
| parterre plantado o aparcamiento | 2,4 m |
| pavimento rojo con **ciclobanda bidireccional** de 2,3 m entre dos líneas blancas | 8,3 m |
| banda de losa gris clara | 3,4 m |
| tapia o fachada | — |

En la ciclobanda hay marcas blancas propias, incluida una «rotonda» pintada en el suelo delante del supermercado [V, mar 2021]. Redondeles «20» en el asfalto, zigzag amarillo en las bahías de carga. Es casi plana (23,3 en la plaza, 22,2 hacia París).

### 2.2 Avenida de Barcelona, tramo noreste (carretera vieja) — de (54, 31) hacia (200, 150)

Todo lo contrario: conserva el aspecto de carretera nacional. Sección en (90, 64) mirando al noreste:

| pieza | ancho |
|---|---|
| acera noroeste con retranqueos | ~2,7 m |
| coches aparcados en cordón | 2,3 m |
| lateral de servicio de sentido único | 3,4 m |
| **seto recortado** (0,9 m de alto) sobre bordillo | 1,5 m |
| arcén ancho, asfalto claro envejecido | 3,1 m |
| dos carriles (3,7 + 3,7), líneas blancas continuas | 7,4 m |
| arcén | 2,2 m |
| seto recortado | 1,3 m |
| lateral de servicio de sentido único con aparcamiento | ~5,5 m |
| acera sureste | ~2,5 m |

Entrada a la plaza con **semáforos** (báculo con brazo y foco ámbar visible), paso de cebra e hileras de postes flexibles azul/blanco.

### 2.3 Avenida del Mar, tramo noroeste (sube a tierra) — de (−11, 23) hacia (−134, 101)

De 23,3 a 26,5 m. Sección en (−30, 28) mirando al mar:

| pieza | ancho |
|---|---|
| acera norte, con pinos grandes | ~3 m |
| **carril bici bidireccional rojo** (~#c07a68) | 2,1 m |
| separador blanco con postes | 0,7 m |
| carril | 2,9 m |
| **mediana plantada estrecha** con un arbusto cada 3–4 m | 1,2 m |
| carril | 2,8 m |
| aparcamiento en cordón (una plaza verde de recarga eléctrica) | 2,2 m |
| acera sur bajo los pinos | 6 m |

Ojo: las imágenes de calle de este tramo son de **sep–oct 2018** (calzada única de doble sentido, doble línea discontinua central, aparcamiento a ambos lados). El carril bici y la mediana solo los he visto en la ortofoto de 2025. Modelar la sección de la ortofoto y las fachadas de Street View.

### 2.4 Avenida del Mar, tramo sureste (baja al mar) — de (52, −28) a (181, −114): el eje del mapa

155 m rectos con pendiente continua del **2,7–3 %**: 21,2 m (u = 60) · 20,3 (100) · 19,2 (150) · 18,2 (200). Sección en (120, −72) mirando al mar:

| pieza | ancho |
|---|---|
| tapia o muro de jardín | — |
| acera noreste de panot gris, con alcorques | ~3,5 m |
| aparcamiento en cordón | 2,1 m |
| calzada de doble sentido, discontinua central | 7,2 m |
| aparcamiento en cordón | 1,9 m |
| acera suroeste | 3,7 m |

Total entre tapias ≈ 18–19 m. Termina en ceda el paso contra el Passeig del Mediterrani y la vía desmantelada, justo al pie de la pasarela.

### 2.5 Calle Espenyals

- **Norte**, (13, 36) → (2, 150): sentido único, calzada ≈ 7,5 m con aparcamiento a ambos lados (2,0 + 3,5 + 2,0), aceras de 1,8–2 m. De 23,3 a 25,0 m. En 2009 había murete turquesa bajo en un solar arenoso con pinos (este) y un **vivero de plantas** con invernadero de malla verde y murete naranja (oeste) [V, nov 2009; hoy sin comprobar]. Google rotula este tramo con otro nombre.
- **Sur**, (23, −43) → (38, −157): doble sentido, calzada 7,5 m, acera este 4,7 m, acera oeste 5–6 m contra el lateral ciego del supermercado. Baja de 22,9 a 20,3 m. Bordillo con línea amarilla a tramos.

### 2.6 Calle de Tortosa — (181, 43) → (111, −65) → (49, −153)

Paralela a la plaza, casi plana (20,0–20,6). Doble sentido. Acera noroeste 2,2–2,8 m · aparcamiento 2,3 m · calzada 5,5 m · acera sureste 1,8–2,4 m. Asfalto parcheado con baches oscuros. Pinos **en medio de la acera**, con el tronco inclinado hacia la calzada [V, jun 2012]. Es la calle transversal que corta la avenida del Mar a media altura (u ≈ 112): el cruce clave del mapa.

### 2.7 Calle de la Marina — (38, −157) → (−52, −97)

Sentido único, calzada 8,7 m con aparcamiento a ambos lados, acera de panot rayado de unos 2,2 m junto a un **muro bajo de bloque blanco** (~1 m) que cierra el aparcamiento del supermercado, con adelfas y olivos asomando [V, feb 2026].

### 2.8 Passeig del Mediterrani, antigua vía y pasarela — extremo mar

- La línea de tren de la costa está **fuera de servicio y a medio desmontar**: carriles levantados en parte, traviesas apiladas, balasto, bobinas de tubo corrugado rojo y barreras de hormigón tipo New Jersey [V, feb 2026].
- **Pasarela peatonal exactamente en el eje de la avenida del Mar**: tablero de (187, −116) a (198, −125), cota 24,13 m, **≈ 6,3 m sobre el terreno** [M]. Acero pintado de blanco con óxido, barandilla de barrotes verticales, peldaños prefabricados, escaleras y rampas largas a los dos lados, pintadas en los pilares [V].
- Detrás, explanada con **losas de varios formatos** crema, ocre y gris (~#d9c7ae, #c4a98a, #b8b0a6), doble hilera de palmeras washingtonia, pista de petanca de grava, papelera de acero corten perforado, farolas finas marrones y bolardos oscuros en cúpula.

### 2.9 El barranco del pinar (borde sur) — hallazgo útil para el juego

Entre `u = 115` y `u = 200`, con el eje en `w ≈ −93…−100`, hay un **barranco natural** (no aparece en el extracto de OSM que tenemos; lo da el modelo de terreno). Cotas en m:

| u | borde noreste | fondo | borde suroeste |
|---|---|---|---|
| 135 | 20,4 | 10,9 | 19,5 |
| 150 | 19,4 | 9,6 | 19,3 |
| 165 | 19,1 | 9,0 | 17,6 |
| 180 | 18,4 | 7,6 | 16,8 |

- Unos **35–45 m de borde a borde, 9–11 m de hondo**, laderas de 25–45°. Lo cruzan por arriba la calle Tortosa en cabecera y el terraplén de la vía al final (cota ≈ 17): el agua debe pasar por un tubo que no he visto [S].
- Lleno de **pinos carrascos de 19–27 m** contados desde el fondo: es la masa de árboles más alta de la zona [M].
- Desde Tortosa se ve [V, jun 2012]: barandilla de barrotes galvanizados de 1 m, pinos y matorral hacia abajo, y al lado tapias de celosía de hormigón, yucas y una acacia de Constantinopla con flor rosa.
- El interior no se ha podido ver: suelo, sendas y basura son supuestos.

---

## 3. Fachada a fachada

Alturas del LiDAR [M]; plantas y año de Catastro. Los huecos se dan por módulos: donde no pude contarlos, lo digo.

### 3.1 Edificio comercial del oeste — el «edificio curvo» que en realidad es poligonal

PB+1, 1977, 902 m², **7,1 m (peto a 7,9)**. Planta de Catastro, en local (x, y): (−53, 28) · (−36, 18) · (−36, 8) · (−35, −26) · (−45, −34) · (−54, −22) · (−51, −19) · (−51, 10) · (−61, 16). Fondo ≈ 16 m; anejos de una planta (3–4 m) por detrás y al sur.

- **Tres paños rectos que abrazan la plaza**: central de **44 m** (mira al este), ala norte de **20 m** (paralela a la avenida del Mar) y ala sur de **13 m** (en chaflán hacia la avenida de Barcelona). A distancia parece curvo; el arco lo forma la planta, no la pared. Quien modele una curva se equivoca.
- **Planta alta**: enfoscado beige-hormigón (~#d8cdbb), banda superior y peto más grises (~#b9b0a0) con **chorretones de lluvia**. Ventanas en banda horizontal continua con **carpintería granate** (~#8a2430) y vidrio oscuro. Sin balcones.
- **Planta baja retranqueada bajo soportal**: pilares cuadrados del color de la fachada, cada 5–6 m [S en la modulación], fondo de escaparates. El soportal está sobre un **podio de 3 a 5 peldaños corridos** respecto a la acera.
- **Comercios (tipo y estilo)**: boutique con letras oscuras sueltas; tienda con rótulo negro y letra dorada; oficina bancaria con banda azul (~#1f3f7f) en el ala sur; restaurantes con toldo rojo y terraza; en la punta norte, **bazar de playa** con rótulo amarillo de letra roja, género colgado hasta el suelo (toallas, flotadores, ropa), terraza con celosía de ladrillo rojo sobre murete blanco.
- **Cubierta**: plana, terracota (~#c98a6e), con claraboyas y máquinas de aire.
- **Suciedad**: churretes bajo el peto, juntas negras en el podio, persianas metálicas con polvo.
- Delante: plátanos jóvenes en alcorque cuadrado, **pinos de 11–12 m** en la punta norte, parada de bus con zigzag amarillo, parada de taxis.

### 3.2 Hilera comercial baja del norte — la que sí es curva

`u ∈ [−87, −43]`, `w ∈ [14, 40]`, centro (−15, 47); los últimos 4 m del extremo oeste quedan fuera del rectángulo y hacen de cierre. Solo planta baja, 1978, **4,2–5,1 m**.

- Planta **en arco suave que sigue la rotonda**; cubierta plana blanca en arco con **alero de teja árabe** (~#b5694a) hacia la plaza. Es muy reconocible desde el aire.
- Paredes blancas (~#ece8df). Unos cinco locales vistos de oeste a este: inmobiliaria con frente y toldo **azul vivo** (~#1f5fc0) que hace esquina; óptica con banda roja y letra oscura; bar-café con rótulo pardo; pizzería-restaurante; terraza cubierta de estructura blanca [V, jul 2022].
- Escaparates con **persiana de rejilla** gris, macetas de barro con suculentas.
- Los locales están sobre una **terraza elevada ~0,8–1 m**: murete de **mampostería de piedra ocre** (~#c2a377) con pilaretes rematados en ladrillo, barandilla negra de tubo y dos escaleras de 4–5 peldaños de baldosa crema.
- Delante, acera de losa crema y un **pino carrasco enorme** en alcorque circular, tronco de unos 60 cm inclinado.

### 3.3 Oficina de correos y casas de la avenida del Mar NO

Al oeste del anterior, cubierta de teja a dos aguas (5–6 m); fachada amarilla con terraza delantera en 2018 [V]. Enfrente (lado sur), casa de **ladrillo visto marrón** (~#a9765a) de dos plantas con teja roja y porche; tapias de mampostería con remate de **celosía de hormigón**; casa blanca con galería acristalada verde agua sobre bar con toldo negro.

### 3.4 Supermercado

`u ∈ [−3, 54]`, `w ∈ [−82, −54]`, centro (3, −78). Nave de 2004, 1.245 m², **5,6 m (torreón de esquina 6,6–7,7)**.

- Noroeste (a la avenida): zócalo de bloque blanco, **ventanal corrido con marcos azules** y vinilos fotográficos de fruta, banda alta de chapa grecada.
- Noreste (a Espenyals): **muro ciego largo**, chapa gris claro (~#b9bcc0) sobre zócalo de bloque crema, albardilla azul oscuro, puerta metálica de cuadro eléctrico, alguna pintada marrón, malas hierbas al pie.
- Sureste (al aparcamiento): chapa **blanca** con dos o tres ventanitas altas, lona publicitaria y entrada acristalada en la esquina oeste [V, feb 2026]. En 2018 toda la nave era gris; se repintó.
- **Letras corpóreas azules** sobre armazón metálico en cubierta (rótulo inventado, mismo estilo). Cubierta blanca con recinto de máquinas y chimeneas.
- **Aparcamiento** de unos 2.200 m²: marcas blancas en batería, plazas verdes y azules reservadas, dos postes metálicos altos con focos, moreras desmochadas, muro de bloque blanco de 1 m al perímetro.
- En la acera de la avenida: **corazón calado de acero corten**, tres aparcabicis de aro oxidados y un contenedor rojo de ropa con tapa redondeada.

### 3.5 Lado sur: apartamentos, oficinas y bar de esquina

- **Apartamentos blancos** (2012), `u ∈ [41, 63]`, `w ∈ [−56, −29]`: PB+2, **10–11,3 m**, cubierta plana. Balcones pequeños **redondeados con frente translúcido turquesa** (~#5aa9c0), tres por planta en la fachada a Espenyals; ventanas pequeñas cuadradas apaisadas; columna cilíndrica azul en la entrada; murete blanco; piscina detrás.
- **Edificio de servicios** (1991), `u ∈ [65, 93]`, `w ∈ [−84, −55]`: dos plantas, **8,3 m**. Crema, alero de teja, **escalera exterior de dos tramos** a la galería de arriba con barandillas verdes, portones de chapa gris con marco verde abajo. Muy útil para el juego.
- **Bar-restaurante de esquina** (1987), centro (58, −53): 7,2–7,8 m. Piso alto crema con contraventanas marrón rojizo, terraza a la plaza con toldo y valla de madera, vallas de plástico rojo/blanco.

### 3.6 Lado este: farmacia y chalets

- **Farmacia**, a la entrada del lateral noreste, ≈ (70, 22): caja de una planta (4,5–5,3 m) de **ladrillo esmaltado blanco** con junta gris (~#e6e4df). Sobre los escaparates, **frente metálico blanco calado con dibujo orgánico** de celdas sobre fondo turquesa; cruz verde de luces; portón blanco de lamas; lateral crudo beige.
- **Chalets** blancos de los años 70–90, 1–2 plantas (4–7 m): teja árabe, porches, tapia de ladrillo blanco con malla o seto de ciprés recortado, piscinas detrás. Usar tipologías, no copiar ninguno.

### 3.7 Bloque largo de las bandas turquesa (borde este)

`u ∈ [34, 104]`, `w ∈ [63, 98]`. PB+4, 1977, 52 viviendas, **15,1–15,9 m**: el volumen más alto junto a la plaza.

- Enfoscado blanco **desconchado** (~#e2ddd2), con **bandas turquesa** (~#3f9fb5) en cada forjado. En el testero noroeste, **escalera-galería abierta** en el centro, con barandillas negras: se sube hasta arriba a la vista.
- Planta baja con pilares de **piedra ocre** y persianas; antenas; cubierta plana rojo oscuro.
- Fachada larga a la avenida del Mar: balcones corridos [S: vista solo en escorzo].

### 3.8 Avenida del Mar sureste, de la plaza al mar

Lado noreste (w positivo): chalet bajo (3,5–4,3 m) · chalets de dos plantas (5,8–7,4 m) · cruce con Tortosa · dos plantas · bloque **de cinco plantas** (1975, 14,1–15,2 m) en (162, −71) · chalets de 7 m junto al paseo.
Lado suroeste (w negativo): casa de dos plantas · bloque **de cuatro** (2006, 11,8 m) en (107, −94) · bloque **de cinco** (1981, 13,9 m) en (123, −107) · chalets de una planta (3,4–4,9 m).

Lo visto (may 2015 y 2016, **no hay nada más reciente**): bloque **rosa-asalmonado** (~#d9a58c) con balcones de frente de vidrio o aluminio blanco y planta baja acristalada corrida con carpintería blanca; bloque beige de ladrillo; tapias de mampostería ocre y de **bloque crema con textura** (~#d8c7a6), puertas de forja y madera oscura, arco de entrada con teja, balaustradas blancas, setos altos y **cipreses** de 8–10 m. En la esquina con Tortosa, bloque de ladrillo crema (~#cdb592) con balcones redondeados de barrotes grises.

### 3.9 Avenida de Barcelona suroeste

Lado noroeste, comercios de una y dos plantas (3–7 m, 1972–1986), con pinos asomando por detrás:

- caja blanca con peto escalonado y letras corpóreas rojo oscuro (estanco);
- **casa coral** (~#e5847a) con molduras y balaustrada blancas;
- café blanco con teja y pizarra en la puerta;
- cancela metálica verde (~#3b9a80);
- bazar cerrado con banda rosa desteñida (~#e6a0a4) y **persiana de tijera**;
- casita blanca con friso azul; torre de telefonía de celosía detrás.

Lado sureste, pasado el aparcamiento: bloque escalonado albaricoque (~#e0a878) de cuatro plantas con **planta baja de piedra gris** (~#7d7d80); bloque de ladrillo marrón con balcones de barrotes blancos y local con rótulo negro.

### 3.10 El patio-bar bajo los pinos

Detrás de las casas del noroeste, ≈ (−44, −56): patio de **grava** bajo pinos grandes, mesas de tablones, sillas pintadas de rojo, rosa, turquesa y crema, quiosco-barra de madera, sombrilla y valla de caña, tiras de bombillas, pequeño escenario, **escalera metálica exterior** y postes turquesa [V, foto pública de 2021]. Es la pieza con más encanto de la zona y una ruta trasera perfecta.

---

## 4. Suelos, mobiliario, luz artificial, cables

### Suelos

| material | dónde | sRGB | detalle |
|---|---|---|---|
| asfalto viejo de áridos claros | anillo exterior, laterales, Marina | #8f8c86 | árido gordo a la vista |
| asfalto parcheado oscuro | carril interior del anillo | #5a5a5c | límite recto muy visible entre los dos tonos |
| asfalto nuevo | av. Barcelona SO | #4a4b4f | líneas blancas nítidas |
| pavimento rojo pigmentado continuo | av. Barcelona SO | #a8584a | se decolora a rosa al sol |
| losa gris clara 60×40 | junto a fachadas SO | #c9c4bb | canaleta metálica en el borde |
| panot gris-crema 20×20 | aceras antiguas | #c6bfb2 | hundido junto a los alcorques |
| baldosa rosada | paseos de la isla | #cfa89a | manchas de resina y agujas de pino |
| losa multiformato crema/ocre/gris | paseo marítimo | #d9c7ae | juntas anchas |
| tierra arenosa | medialuna NO, solares | #d8c39c | goteros marrones |
| grava clara | patio-bar, petanca | #cfc5b2 | |

**Bordillo de la isla**: piezas de hormigón de 1 m **pintadas de amarillo ocre, muy gastado** (~#d9b56a). Es un detalle que se recuerda.

### Mobiliario

- **Bolardos-cúpula** de hormigón claro, unos 50 cm de alto y 45 de ancho, en fila al borde del pavimento rojo.
- **Farola inclinada de doble brazo**, gris azulado oscuro, 8–9 m a la calzada y un brazo corto a la acera (tramo remodelado). **Farola de disco** de 4 m para peatones.
- **Báculo galvanizado curvo** de 10 m, con un segundo brazo corto hacia el lateral (tramo viejo). **Postes cilíndricos galvanizados** finos con luminaria cuadrada plana (isla).
- Bancos: listones de madera con patas de acero (avenida), hormigón crema sin respaldo (isla), banco negro junto a la parada, bancos bajos de piedra en la acera oeste.
- Papeleras cilíndricas oscuras; papelera de corten en el paseo; contenedores oscuros; contenedor rojo de ropa.
- Parada de **taxis**: texto blanco en el suelo, zigzag amarillo y señal. Parada de **bus** con zigzag amarillo.
- Flechas de madera de información peatonal; **panel grande de tráfico** visto por detrás desde el aparcamiento.
- Señales portátiles de prohibido aparcar sobre base negra.
- Terrazas: sillas oscuras de metal o ratán, mesas cuadradas, **sombrillas blancas** plegadas o abiertas, mamparas de seto artificial.
- Zona de recarga eléctrica pintada de verde.

### Cables

Muy presentes y muy del lugar: **postes de madera y de hormigón** con cable trenzado grueso que **cruza la plaza por el aire**; poste arriostrado con tornapuntas en la avenida; haces de 3–4 cables sobre la avenida del Mar sureste. En la avenida remodelada las líneas ya van enterradas.

---

## 5. Vegetación

Alturas por LiDAR [M]; especies por foto, sin confirmar en campo.

| especie | dónde | altura |
|---|---|---|
| **Pino carrasco** (*Pinus halepensis*) — domina el paisaje | aceras del norte y este de la plaza, patios, solar noreste | 10–16 m; hasta 18 |
| Pino carrasco del barranco | §2.9 | 19–27 m desde el fondo |
| Palmera canaria (*Phoenix canariensis*) | césped sureste (2), esquina suroeste | 7–11 m, tronco grueso |
| Washingtonia | paseo marítimo, doble hilera | 8–12 m [S] |
| Chopo blanco/plateado | norte de la isla (2) | 16–18 m |
| Morera de copa ancha | césped sureste, avenida del Mar, aparcamiento | 4–5 m |
| Plátano de sombra joven | acera oeste | 5–6 m |
| Ciprés | tapias de la avenida del Mar | 8–10 m, setos de 2 m |
| Adelfa, olivo joven, yuca, chumbera | tapias, aparcamiento, jardines | 1,5–4 m |
| Palmito, gramíneas, junípero rastrero | parterres de la avenida remodelada | 0,4–1 m |
| Seto recortado | aparcamiento central y setos de los laterales | 0,9–1 m |

Troncos de pino **inclinados** y con ramas bajas secas; alfombra de agujas y piñas en aceras; alcorques circulares con grava clara en la avenida nueva.

---

## 6. Vehículos y vida cotidiana

- **Coches**: utilitarios y todocaminos plateados, blancos, grises y azul oscuro, muchos con polvo; alguna **camioneta negra** de caja; furgonetas blancas de reparto. Aparcamiento denso en las fotos de julio; propongo llenar dos de cada tres plazas [S]. Sin matrículas legibles.
- **Verano**: terrazas llenas, flotadores e hinchables colgados en bazares, percheros en la acera, pizarras de menú, bicis, carritos del súper.
- **Obras**: vallas amarillas de 2 m, New Jersey de hormigón y de plástico rojo/blanco, acopios de losas, tubo corrugado.
- **Sonido** [S]: cigarras, tráfico suave, vajilla de terraza, gaviotas y viento; mar solo desde la pasarela.

---

## 7. Luz y ambiente

La avenida del Mar mira al **sureste (122° verdaderos)**: el sol sale por el mar y recorre el eje a media mañana.

**Hora recomendada: mediados de septiembre, 10:15 (hora local)** → sol a acimut ≈ 113° y 28–29° de altura [calculado]. Motivos:

1. Entra casi por el eje de la avenida: **franja de mar brillando al fondo** y contraluz suave bajando; al volver la vista, plaza y edificio oeste iluminados de frente.
2. Sombras de 1,8 veces la altura: los pinos dibujan toda la acera y el anillo.
3. Las dos aceras de la avenida reciben luz rasante: se lee la mampostería, el panot y la teja.
4. La luz baja del amanecer se evita (a las 9:00 estaría a 15°, cegadora hacia el mar).

*Inconveniente*: quien baja hacia el mar juega a contraluz. Compensarlo con la sombra de los pinos y cambiando de lado a media partida.

**Alternativa**: misma fecha, 18:45 → sol a 261° y 14–15°: dorada, enciende el coral, el ladrillo y la teja, deja el paseo en sombra. Muy bonita, pero alarga las sombras al triple y apaga el mar.

- **Cielo**: azul mediterráneo limpio (cénit ~#3f7fc4, horizonte ~#cfe0ea), con cúmulos pequeños hacia el interior; bruma marina ligera por la mañana.
- **Mar**: turquesa verdoso en la orilla (~#4aa3a0), azul medio (~#2b6f9c), manchas oscuras de pradera submarina; brillo plateado a contraluz.
- **Fondo de tierra**: sierras azul-verdosas al noroeste por encima de los tejados. Hacia el mar, a la izquierda, torre gris clara de 6–7 plantas con balcones de vidrio turquesa; a la derecha, otra beige.

**La perspectiva del mar, medida.** Desde el centro de la plaza (ojo a 24,7 m) el tablero de la pasarela queda **justo a la altura del horizonte**: el mar no se ve por encima, sino como una **cinta azul de poco más de un grado por debajo del puente**, entre los dos edificios y las palmeras. Al subir a la pasarela (ojo a 25,7 m) el mar se abre entero. Es el premio visual del mapa: conviene respetarlo.

---

## 8. Ideas de juego

### Líneas de tiro

| línea | longitud | cómo cortarla |
|---|---|---|
| Avenida del Mar: borde sureste del anillo → pasarela | 160–170 m | coches en los dos cordones, furgoneta cruzada en Tortosa, moreras |
| Azotea oeste → pasarela | 250 m | **demasiada**: peto alto o azotea cerrada, copas y panel de tráfico en medio |
| Avenida de Barcelona atravesando el aparcamiento central | 180–200 m | setos, coches en batería, panel de tráfico, quiosco |
| Calle de Tortosa, de borde a borde del mapa | hasta 185 m | pinos inclinados, contenedores |
| Espenyals sur junto al muro ciego | 100 m | furgoneta de reparto, contenedores |
| Fondo del barranco | 60–70 m | troncos, meandro, matorral |

Cortas (< 20 m): soportal del oeste entre pilares, terraza elevada del norte, patio-bar, pasillos del supermercado, jardines de los apartamentos, escalera-galería.

### Alturas

| sitio | altura | acceso propuesto |
|---|---|---|
| Pasarela | +6,3 m | escaleras y rampas por ambos lados; expuesta por diseño |
| Podio y soportal oeste | +0,8 m | corrido |
| Galería del edificio de servicios | +4 m | escalera exterior real |
| Azotea del supermercado | +5,6 m | escalera de gato desde el muelle [S] |
| Azotea del edificio oeste | +7,1 m | escalera interior; solo media azotea abierta |
| Escalera-galería del bloque turquesa | hasta +12 m | abrir solo hasta la 2.ª planta |
| Fondo del barranco | −10 m | taludes con tres sendas |

### Rutas (tres carriles de tierra a mar)

1. **Centro**: plaza → avenida del Mar → pasarela. Rápida y expuesta.
2. **Sur**: patio-bar → aparcamiento → supermercado → edificio de servicios → Tortosa → **barranco** → vía. Lenta y cubierta; sale por debajo de la pasarela.
3. **Norte**: hilera comercial → farmacia → jardines de chalets → bloque turquesa → Tortosa norte → paseo.

Conexiones: Espenyals sur y Tortosa atan los tres carriles; faltaría una tercera (hueco entre tapias a u ≈ 160) [propuesta].

### Interiores que conviene abrir

1. **Supermercado**: dos pasillos largos, cajas, almacén con salida al muelle. El principal.
2. **Edificio oeste**: bazar + un restaurante + escalera a la planta alta (oficinas con la ventana en banda).
3. **Hilera norte**: pizzería con cocina y salida trasera.
4. **La Esfera**: una sola sala redonda, dos entradas, luz de vidriera. Mucha personalidad, poca protección.
5. **Farmacia**: pequeña, dos puertas.
6. **Bar de esquina** sur y **planta baja del bloque turquesa**.

Ningún interior se ha visto: su distribución será inventada.

### Coberturas naturales

Coches en batería (altura de agachado), bolardos-cúpula (bajos, no cubren de pie), setos (ocultan, **no paran balas**), murete de piedra de la terraza norte, muro de bloque del aparcamiento, gaviones de la esfera, troncos de pino, contenedores, New Jersey, mobiliario de terraza (destruible), traviesas apiladas.

### Puntos de salida

6 contra 6 (cota de suelo entre paréntesis) [M]:

| punto | (x, y) | lugar |
|---|---|---|
| tierra 1 | (−37, 36) | avenida del Mar noroeste (24,2) |
| tierra 2 | (−42, −58) | patio-bar (22,7) |
| tierra 3 | (−26, 58) | trasera de la hilera norte (24,8) |
| mar 1 | (206, −122) | pie de la pasarela, lado mar (17,5) |
| mar 2 | (124, −191) | boca del barranco, junto al terraplén (10,7) |
| mar 3 | (224, −75) | paseo noreste (18,6) |

Todos contra todos, añadir: lateral de la farmacia (62, 39) · aparcamiento del supermercado (−4, −112) · Tortosa norte (143, −19) · detrás de los apartamentos (55, −79) · Tortosa sur (74, −125) · avenida de Barcelona suroeste (−60, −76) · Espenyals norte (3, 78) · Espenyals sur (31, −100) · vía (156, −168) · avenida del Mar media (146, −87).
Comprobado con el LiDAR (radio de 1,5 m): zona libre o con obstáculo bajo, tipo coche, furgoneta o seto, en todas, salvo la trasera de la hilera norte y la boca del barranco, que tienen copa de árbol encima. Afinar al modelar.

Equilibrio: el equipo de tierra está 5–6 m más alto pero con el sol de cara; el del mar tiene la pasarela. Situar el objetivo central en el **cruce de Tortosa** o en el **aparcamiento de la plaza**.

### Cierres del rectángulo

Noroeste: calle cortada con vallas de obra (reales en 2026). Noreste: tapias de chalets y bloque turquesa. Suroeste: ladera opuesta del barranco y casas de la avenida. Sureste: balaustrada del paseo y caída a la costa, con mar jugable solo a la vista.

---

## 9. Rasgos por los que se reconoce el sitio

1. La Esfera: cúpula geodésica crema y azul en medio de la plaza.
2. Edificio beige de paños rectos que abraza la plaza, con ventanas en banda granates.
3. Soportal sobre un podio de peldaños corridos.
4. Hilera baja en arco con alero de teja y terraza sobre murete de piedra.
5. Local azul vivo en la esquina de esa hilera.
6. La carretera vieja convertida en aparcamiento que parte la isla en dos medialunas.
7. Pinos carrascos inclinados que salen de la propia acera.
8. Dos chopos plateados altísimos asomando.
9. Palmeras canarias sobre el césped del lado del mar.
10. Bordillo amarillo ocre gastado.
11. Pavimento rojo con bolardos-cúpula blancos.
12. Farolas inclinadas de doble brazo.
13. Supermercado blanco de letras azules en la cubierta y vinilos de fruta.
14. Corazón de corten y aparcabicis de aro.
15. Farmacia blanca con frente calado y cruz verde.
16. Bloque largo blanco con bandas turquesa y escalera a la vista.
17. Balcones redondeados turquesa en apartamentos blancos.
18. Casa coral con molduras blancas.
19. Cables gruesos cruzando la plaza.
20. Laterales con setos recortados y semáforos de carretera.
21. Bazares de playa con flotadores colgados.
22. Avenida del Mar bajando recta con moreras y tapias de piedra.
23. Pasarela blanca sobre la vía muerta, en el eje exacto.
24. Cinta de mar bajo el puente, entre dos torres y palmeras.
25. Sierras azules al otro lado.

---

## 10. Piezas y materiales nuevos

**Modelos**: cúpula geodésica con rampa · pasarela con escaleras y rampas · farola inclinada de doble brazo · farola de disco · báculo curvo doble · poste con luminaria cuadrada · bolardo-cúpula · poste flexible · semáforo con brazo · panel de tráfico · corazón de corten y aparcabicis · poste de madera y de hormigón con cable · juego de terraza con sombrilla · seto recortado modular · mampara de seto artificial · expositores de bazar · kit de supermercado (lineales, cajas, carros, cámaras) · letras corpóreas azules inventadas · frente calado · balcón redondeado turquesa · persianas de tijera y de rejilla · vía, traviesas y bobinas · vallas de obra y New Jersey · cargador eléctrico · contenedor rojo · celosía de hormigón · barandilla de barrotes galvanizada.

**Plantas**: pino carrasco inclinado (3 tallas y la alta de barranco), palmera canaria, washingtonia, chopo, morera ancha, plátano joven, ciprés, adelfa, yuca, palmito, gramíneas.

**Materiales**: pavimento rojo (nuevo y decolorado) · losa gris 60×40 · panot · baldosa rosada · losa multiformato · asfalto de árido claro y parcheado · bordillo amarillo gastado · mampostería ocre · ladrillo esmaltado blanco · chapa grecada blanca y gris · bloque blanco · enfoscado beige con chorretones y blanco desconchado con banda turquesa · lona de cúpula · acero blanco oxidado · corten · tierra con goteros · suelo de pinar.

De Albanchez se pueden reutilizar la teja, el cemento, parte de las calcas de suciedad y el sistema de postes y cables [S, por comprobar].

---

## 11. Qué se ha podido ver

| calle | imagen más reciente vista | calidad |
|---|---|---|
| Plaza, anillo completo | jul 2022 | muy buena |
| Aparcamiento central | jul 2019 | buena |
| Av. Barcelona suroeste | feb 2026 (y 2021, 2022) | muy buena |
| Av. Barcelona noreste | jul 2022 | buena |
| Calle de la Marina | feb 2026 | buena |
| Paseo y pasarela | feb 2026 y may 2015 | buena |
| Av. del Mar noroeste | sep–oct 2018 | regular: sección cambiada después |
| Espenyals sur | oct 2018 y jul 2022 | buena |
| Av. del Mar sureste | **may 2015 / 2016** | regular: puede haber cambiado |
| Calle de Tortosa | **jun 2012** | floja |
| Espenyals norte | **nov 2009** | floja |

**Sin ver**: todos los interiores, las traseras de manzana (solo por ortofoto), el fondo del barranco, la fachada larga del bloque turquesa de frente y las calles Mallorca y Lanzarote (fuera del rectángulo).

## 12. Fuentes

- ICGC: ortofoto 25 cm 2025 y modelos de elevaciones LiDAR 2025, CC BY 4.0 («Institut Cartogràfic i Geològic de Catalunya»).
- Dirección General del Catastro: edificios y plantas.
- OpenStreetMap y colaboradores, ODbL.
- Google Street View y fotos públicas: **solo para mirar**; nada copiado ni calcado.
- Prensa local (Diari de Tarragona) para el estado de las obras.
