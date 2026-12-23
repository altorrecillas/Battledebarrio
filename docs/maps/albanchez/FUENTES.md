# Albanchez: fuentes, datos abiertos y propuesta de zona jugable

Este documento es la base para modelar en Blender el casco de **Albánchez** (Almería, Sierra de los Filabres), que será el segundo mapa jugable de *Battle de Barrio*, junto a Calle del Sol. El objetivo es que el pueblo se reconozca al pasear por él.

- **Fecha de recopilación:** 22-12-2026.
- **Alcance:** solo documentación y datos abiertos. No se ha tocado `src/`, ni `public/`, ni los mapas existentes.
- **Datos y scripts:** en [`tools/world/albanchez/`](../../../tools/world/albanchez/). Los datos tal como se descargaron están en `raw/`, lo generado a partir de ellos en `derived/` y los scripts en `scripts/`.
- **Coordenadas listas para usar:** [`area.json`](../../../tools/world/albanchez/area.json).

**Convenciones:**

- **Sistemas de referencia.** Las coordenadas geográficas van en ETRS89, que en la práctica es WGS84 (difieren menos de 1 m). Las proyectadas van en ETRS89 / UTM huso 30N (EPSG:25830).
- **Alturas.** Son ortométricas, sobre el nivel medio del mar en Alicante (REDNAP).
- **Coordenadas locales (x, y), en metros, con origen en el centro del mapa:**
  - `x = E − 572622.96`, positivo hacia el este;
  - `y = N − 4127113.45`, positivo hacia el norte;
  - `z = cota − 470.54`.
- **Paso a los programas:**
  - **Blender** (Z arriba): X = x, Y = y, Z = z.
  - **three.js** (Y arriba): `three.x = x`, `three.y = z`, `three.z = −y`. El exportador glTF de Blender ya hace este cambio.
- **Decimales.** El texto usa coma decimal. Los valores entre comillas invertidas usan punto, para copiarlos a código.

---

> **Terreno vigente (22-12-2026): `tools/world/albanchez/derived/mdt01_600m.asc`, de 1 m.**
> Sustituye al MDT05 en todo lo que caiga en los 600 × 600 m centrales: calles, muros, taludes y bancales.
> El MDT05 queda para el entorno y el MDT25 para el horizonte. Detalles, árboles reales y precauciones en la sección 5.

## Correcciones (comprobadas después sobre las fotos, el Catastro y el relieve de 1 m)

Mandan sobre lo que digan los apartados siguientes:

- **H11 no es una nave con teja:** es una estructura de hormigón sin terminar, pilares y losa (x de 0 a 32, z de −88 a −60).
- **La foto 052 es el pilón del lavadero**, no el recinto circular H10.
- **La Calle de la Virgen no llega al 49 %:** era un artefacto del relieve de 5 m; con el de 1 m ronda el 26 %.
- **El arco del ayuntamiento sí está en el Catastro** (parte 1 de `2672407`), con 2,98 m de luz y 3,2 m a la clave.
- **La foto 019 probablemente no es de este pueblo:** no usarla.
- **Los «contrafuertes» del muro de la carretera** son bandas verticales de hormigón ancladas con placas y bulones, sobre
  mampostería ocre; contrafuertes solo tiene el muro blanco de abajo.
- **El pavimento de las calles** es adoquín de hormigón de una pieza, octógono más cuadrado, rojo apagado y gris oscuro.
  La plaza es de travertino beige y el suelo de la fuente, de canto rodado gris azulado con mortero.
- **La torre es rectangular,** de 3,84 × 3,0 m, con el alero a 18,5–19 m y el vértice del tejado a 20,95 m.

## Resumen

1. **El centro del mapa** es el cruce de la **Cuesta de los Caños** con las calles Punta de la Era y San Gil. Está en `37.2877922, -2.1807015`, que en UTM 30N es `572622.96, 4127113.45`, a 470,5 m de altitud. Mira cuesta arriba, hacia la iglesia de la Encarnación, que queda a 110 m.
2. **Datos descargados** (≈ 55 MB por red; 75 MB en `raw/` contando los GML descomprimidos):
   - Catastro INSPIRE completo del municipio: edificios con número de plantas, parcelas y direcciones;
   - terreno y arbolado a 1 m del LiDAR 2020-21 (REDIAM), más MDT05 y MDT25 del IGN, sin condiciones que aceptar;
   - ortofoto PNOA 2022 a 25 cm;
   - OSM de una caja de 800 m;
   - 65 fotos de licencia abierta de Wikimedia Commons.
3. **Propuesta de zona jugable:** un rectángulo de **200 × 260 m** (E-O × N-S) centrado en el cruce de la Cuesta de los Caños (sección 1), con 38 m de desnivel (de 450 a 488 m).
   - El eje es la Cuesta de los Caños, entre la Fuente de los Caños (al norte, abajo) y la iglesia y la Plaza de España (al sur, arriba).
   - Tiene 196 edificios del Catastro.
   - Hay 6 salidas para el 6c6 y 13 para todos contra todos, todas comprobadas fuera de edificios.
4. **Pendiente, a mano:**
   - el **MDS/MDT de 50 cm del CNIG**, que hay que bajar a mano por el reCAPTCHA de la web (sección 5);
   - las **fotos de fachada del Catastro**, cuya licencia no está clara;
   - unas cuantas comprobaciones sobre el terreno (sección 15).

---

## 1. El centro del mapa

**Dónde está:**

| | Valor |
|---|---|
| Latitud, longitud | `37.2877922, -2.1807015` |
| UTM 30N (EPSG:25830) | `E 572622.96, N 4127113.45` |
| Cota (MDT05) | **470,5 m** |

**Qué hay en ese punto:**

- **Calle.** Es la **Calle Cuesta de los Caños**. En el Catastro figura como `CL CUESTA DE LOS CAÑOS`; en OSM, como «Calle de la Caños».
- **Cruce.** Es el cruce con la Calle Punta de la Era y la Calle San Gil, en pleno casco.
- **Vista.** Mirando al SSO, cuesta arriba, se ve la **iglesia de la Encarnación**, con rumbo 194° y a 110 m de su centroide.

**Street View.** Sí hay cobertura oficial dentro del casco, también a pie de calle en la Cuesta.

- No se ha descargado ni capturado nada de Google.
- Con información pública no se puede saber, sin abrir Google Maps, por qué otras calles llega.
- Se puede mirar a mano, solo como referencia visual.

**El municipio.** Albánchez (código INE 04004) está en el Valle del Almanzora, en la falda norte de la Sierra de los Filabres.

- Según el SIMA (IECA), tiene 684 habitantes (2025) y una altitud de 469 m.
- Según OSM, el núcleo tiene 583 habitantes.
- Se escribe con tilde, Albánchez; el proyecto usa «Albanchez».

## 2. Resumen de los datos descargados

Todas las rutas son relativas a `tools/world/albanchez/`.

### Datos descargados (`raw/`)

| Conjunto | Fuente y servicio | Fecha de los datos | Resolución | CRS | Tamaño | Carpeta |
|---|---|---|---|---|---|---|
| Catastro: feeds ATOM | DG del Catastro, INSPIRE ATOM | — | — | — | 2,58 MB (6 XML) | `raw/catastro/atom/` |
| Catastro: ZIP del municipio (BU, CP, AD) | DG del Catastro, INSPIRE ATOM, municipio 04004 | 21-08-2026 | vectorial | EPSG:25830 | 2,10 MB (BU 0,35 + CP 1,71 + AD 0,04) | `raw/catastro/zip/` |
| Catastro: edificios, partes y otras construcciones | ZIP BU descomprimido (GML 3.2) | 21-08-2026 | vectorial | EPSG:25830 | 8,39 MB | `raw/catastro/bu/` |
| Catastro: parcelas, manzanas y polígonos | ZIP CP descomprimido | 21-08-2026 | vectorial | EPSG:25830 | 13,33 MB | `raw/catastro/cp/` |
| Catastro: direcciones (portales) | ZIP AD descomprimido | 21-08-2026 | vectorial | EPSG:25830 | 1,22 MB | `raw/catastro/ad/` |
| MDT05 | IGN, WCS `Elevacion25830_5` | 2008–2015 (LiDAR, 1.ª cobertura) | 5 m (241 × 241 celdas, 1205 × 1205 m) | EPSG:25830 | 0,59 MB (ASC 0,47 + GeoTIFF int16 0,12) | `raw/mdt/mdt05_wcs_1205m/` |
| MDT25, para el fondo | IGN, WCS `Elevacion25830_25` | 2008–2015 (se supone 1.ª cobertura) | 25 m (801 × 801 celdas, 20 × 20 km) | EPSG:25830 | 6,47 MB (ASC 5,18 + GeoTIFF 1,28) | `raw/mdt/mdt25_wcs_20km/` |
| Ortofoto PNOA | IGN, WMS `pnoa-ma`, capa `OI.OrthoimageCoverage` | vuelo de julio de 2022 | 0,25 m (500 × 500 m en 4 teselas PNG de 1000 × 1000 px con `.pgw` y `.prj`) | EPSG:25830 | 10,26 MB | `raw/pnoa/pnoa_025m_500m/` |
| OpenStreetMap | Overpass API, caja de 800 m | 22-12-2026, 08:04 UTC | vectorial | EPSG:4326 | 0,18 MB | `raw/osm/overpass_800m/` |
| Commons: listado | API de Wikimedia Commons (11 categorías, 208 ficheros) | consulta del 22-12-2026 | — | — | 0,22 MB | `raw/photos/commons_listado/` |
| Commons: fotos, lote 1 | miniaturas oficiales de 1280 px de ancho | casi todas del 24-07-2021 | 1280 px de ancho | — | 28,04 MB (61 fotos + `manifest.json`) | `raw/photos/commons_1280px/` |
| Commons: fotos, lote 2 | ídem | 24-07-2021 | 1280 px de ancho | — | 1,62 MB (4 fotos + `manifest.json`) | `raw/photos/commons_1280px_lote2/` |

**Tamaño total:**

- `raw/` ocupa **74,99 MB** de tamaño aparente. Unos 23 MB son los GML del Catastro descomprimidos.
- Por red se han bajado **unos 55 MB** en total, contando 5 fotos y un listado incompleto que se descartaron después. Está muy por debajo del límite de 300 MB.
- El disco usa clústeres de 1 MB, así que `du` sin `--apparent-size` da cifras más altas.

**Cómo se ha descargado:**

- Siempre con el User-Agent genérico `BattleDeBarrio-research/1.0`.
- Sin cuentas, sin iniciar sesión y sin aceptar ninguna casilla.
- Cada conjunto va en una carpeta nueva.
- Lo descargado solo se ha leído con `python3 -I` y no se ha ejecutado nada de ello.

### Datos derivados (`derived/`, 7,28 MB, generados por los scripts)

| Fichero | Contenido | Tamaño |
|---|---|---|
| `mdt05_1205m.asc` + `.prj` | MDT05 limpio, sin el envoltorio MIME del WCS y con decimales | 0,46 MB |
| `mdt25_20km.asc` + `.prj` | MDT25 limpio | 5,18 MB |
| `catastro_edificios.geojson` | 513 edificios de la caja de 1205 m, con `plantas_max`, año, uso, estado y número de viviendas | 0,29 MB |
| `catastro_partes.geojson` | 1172 partes de edificio, con plantas sobre y bajo rasante | 0,44 MB |
| `catastro_otras_construcciones.geojson` | 87 construcciones menores (las 12 que hay en un radio de 300 m son piscinas) | 0,05 MB |
| `catastro_parcelas.geojson` | 1016 parcelas | 0,63 MB |
| `catastro_manzanas_poligonos.geojson` | 56 manzanas y polígonos | 0,05 MB |
| `catastro_direcciones.geojson` | 583 portales, con calle y número | 0,08 MB |
| `catastro_resumen_300m.json` | resumen de la sección 3 | 5 kB |
| `osm_800m.geojson` | calles y elementos de OSM en EPSG:25830 | 0,05 MB |
| `zona_jugable_analisis.json`, `zona_jugable_calles.md` | análisis de calles, hitos y salidas (secciones 11–13) | 39 kB |

Todos los GeoJSON están en EPSG:25830.

**Plano.** El plano de la zona jugable es [`plano_zona_jugable.jpg`](plano_zona_jugable.jpg), en esta misma carpeta (0,48 MB).

## 3. Catastro (INSPIRE ATOM)

### Origen

- **Servicio.** Sede Electrónica del Catastro, servicio de descarga INSPIRE ATOM: https://www.catastro.hacienda.gob.es/webinspire/index.html. La descarga es directa y no pide registro ni aceptar nada.
- **Ficheros del municipio 04004-ALBANCHEZ:**
  - `https://www.catastro.hacienda.gob.es/INSPIRE/Buildings/04/04004-ALBANCHEZ/A.ES.SDGC.BU.04004.zip` (347 911 B, sha256 `35934cbd…`);
  - `https://www.catastro.hacienda.gob.es/INSPIRE/CadastralParcels/04/04004-ALBANCHEZ/A.ES.SDGC.CP.04004.zip` (1 709 285 B, sha256 `6a20a7d8…`);
  - `https://www.catastro.hacienda.gob.es/INSPIRE/Addresses/04/04004-ALBANCHEZ/A.ES.SDGC.AD.04004.zip` (40 124 B, sha256 `a34418a4…`).
- **Formato.** GML 3.2 con los esquemas INSPIRE BU ext2d, CP y AD, en EPSG:25830.
- **Actualización.** 21-08-2026, según el `<updated>` del ATOM y las fechas de los ficheros.
- **Qué se ha usado.** Solo la geometría y los atributos físicos.
  - No se han extraído titulares ni datos de personas. Los conjuntos INSPIRE no los traen, y no se ha consultado ningún otro servicio del Catastro.
  - Los GML se leen con lxml, sin resolver entidades y sin acceso a la red.

### Recuento del municipio

| Elemento | Total |
|---|---|
| Edificios | 813 |
| Partes de edificio | 1783 |
| Otras construcciones | 109 |
| Parcelas | 4693 |
| Manzanas y polígonos | 72 |
| Direcciones | 810 |

### En un radio de 300 m y en la zona jugable

En ambos casos cuentan los elementos cuyo centroide cae dentro.

| | Radio de 300 m | Zona jugable (200 × 260 m) |
|---|---|---|
| Edificios | 328 | 196 |
| Partes de edificio | 677 | 386 |
| Viviendas | 278 | 173 |
| Usos (residencial / almacén-industrial / agrario / servicios públicos / comercio) | 275 / 31 / 17 / 4 / 1 | 176 / 17 / 1 / 2 / 0 |
| Estado (funcional / deficiente / ruina) | 312 / 15 / 1 | 186 / 9 / 1 |
| Partes por plantas sobre rasante (0 / 1 / 2 / 3 / 4) | 2 / 208 / 276 / 187 / 4 | 0 / 87 / 174 / 124 / 1 |
| Edificios por plantas máximas (1 / 2 / 3 / 4) | 42 / 129 / 154 / 3 | 13 / 79 / 103 / 1 |
| Partes con una planta bajo rasante | 22 | 11 |
| Año de construcción | 1900–2010, mediana 1950 | 1900–2010, mediana 1950 |
| Huella mediana por edificio | 78,5 m² | 74,4 m² |

**Otros datos del radio de 300 m:**

- 427 parcelas, con una superficie mediana de 111 m².
- 37 manzanas.
- 355 direcciones.
- 12 otras construcciones, todas piscinas.
- Edificios por década de construcción:

  | Década | 1900 | 1910 | 1920 | 1930 | 1940 | 1950 | 1960 | 1970 | 1980 | 1990 | 2000 | 2010 |
  |---|---|---|---|---|---|---|---|---|---|---|---|---|
  | Edificios | 9 | 3 | 17 | 27 | 46 | 127 | 17 | 9 | 12 | 24 | 36 | 1 |

**Cómo leer estos datos:**

- **Plantas.** Van en cada `BuildingPart` (`numberOfFloorsAboveGround`). El mismo atributo a nivel de edificio está vacío en todos los casos.
- **Años.** «1900» es casi seguro el valor que se pone a lo antiguo sin fecha; hay 7 casos en la zona. El año del Catastro no es el de construcción original: la iglesia figura con 1940, pero es de 1638–1642.
- **Alturas.** El Catastro **no da alturas**. Para estimarlas aquí se usa *plantas × 3,2 m + 0,8 m* (alero o pretil). La altura real de cada tejado sale del MDS LiDAR, que está pendiente (sección 5).
- **Fotos de fachada.** Cada edificio enlaza (`documentLink`) a su foto de fachada en la Sede Electrónica. No se han bajado (sección 15).
- **Calles con más portales** en un radio de 300 m:

  | Calle (Catastro) | Portales |
  |---|---|
  | CUESTA DE LOS CAÑOS | 32 |
  | REAL | 30 |
  | VIRGEN | 24 |
  | PARRA | 20 |
  | PUERTA DE VERA | 20 |
  | GARCIA LOPEZ | 17 |
  | AV ANDALUCIA | 17 |
  | DOCTOR LINARES MOLINA | 14 |
  | PAZ LA | 12 |
  | SAN GIL | 12 |
  | PZ ESPAÑA | 12 |
  | SAN FERNANDO | 11 |

**Condiciones de reutilización:**

- El campo `<rights>` de los ATOM dice, traducido, que el servicio se puede usar gratis en todos los casos, siempre que se mencione a la **Dirección General del Catastro (Ministerio de Hacienda)** como autora y titular de la información.
- No hay que aceptar nada para descargar.
- La licencia completa en PDF (https://www.catastro.hacienda.gob.es/webinspire/documentos/Licencia.pdf) no se ha podido leer de forma automática porque su fuente no permite extraer el texto. Queda anotado en la sección 15.

## 4. Relieve: MDT del IGN

### Servicio

- WCS 2.0.1 INSPIRE del IGN: https://servicios.idee.es/wcs-inspire/mdt.
- Ofrece las coberturas `Elevacion25830_5` (MDT05) y `Elevacion25830_25` (MDT25). **No ofrece MDT02.**
- Según el GetCapabilities, «Fees: No se aplican condiciones» y la licencia es «CC BY 4.0 scne.es». No hay que aceptar nada.

### MDT05

- **Caja.** 1205 × 1205 m, alineada con la rejilla nativa (los centros de celda caen en múltiplos de 5 m): `[572017.5, 4126507.5, 573222.5, 4127712.5]`.
- **Formato.** Se usa el ASC porque tiene decimales. El GeoTIFF que da el WCS es int16, redondeado al metro.
- **Origen.** Es el MDT05 de la 1.ª cobertura LiDAR del PNOA (2008–2015). La fecha exacta del vuelo de esta hoja no está publicada.

**Cotas:**

| Ámbito | Cotas |
|---|---|
| Caja de 1,2 km | mín. 441,05 m · máx. 585,77 m · media 486,56 m |
| Zona jugable | **de 450,0 a 488,0 m** |
| Centro | 470,54 m |
| Plaza de España e iglesia | ≈ 486 m |
| Fuente de los Caños y lavadero | ≈ 452–457 m |

El casco cae unos 34 m hacia el NNE.

**Pendientes:**

- **Terreno** en la caja de 1,2 km: mediana 10,9° (19,3 %), p90 27,3°, máximo 59,4°.
- **Calles**, medida sobre el eje en tramos de 10 m (344 tramos): mediana 9,9 %, p90 24,3 %, máximo 49,2 %. El desglose por calles está en la sección 11.

### MDT25

- Caja de 20 × 20 km, con cotas de 253 a 1344 m.
- Sirve para el horizonte y el perfil de la Sierra de los Filabres.

### Limitaciones

Con celdas de 5 m, el MDT suaviza escalones, muros y bancales. Para escaleras, rampas y muros de contención hay dos caminos:

- el LiDAR o el MDT02, ambos pendientes (sección 5);
- modelarlos a mano a partir de las fotos.

## 5. LiDAR PNOA: terreno a 1 m y arbolado

### Qué hay descargado

Del portal abierto de la REDIAM (Junta de Andalucía), sin registro ni condiciones que aceptar y con licencia
**CC BY 4.0**. Es el vuelo PNOA-LiDAR 2020-21 (2.ª cobertura), en teselas de 2 × 2 km. La `572-4128`
(E 572–574 km, N 4126–4128 km) contiene el pueblo entero.

| Fichero en `raw/lidar/` | Qué es |
|---|---|
| `572-4128_mdt_cog.tif`, `572-4126_mdt_cog.tif` | Suelo, 1 m |
| `572-4128_mds_cog.tif`, `572-4126_mds_cog.tif` | Suelo + vegetación, 1 m. **No incluye los edificios** |
| `metadatos.xml` | Ficha del producto, con la licencia |

| Derivado en `derived/` | Qué es |
|---|---|
| `mdt01_600m.asc` | Suelo a 1 m, 600 × 600 m, mismo formato que `mdt05_1205m.asc` |
| `mds01_600m.asc` | Suelo + vegetación a 1 m, mismo recorte |
| `arboles_lidar.json` | 2.969 copas de más de 2 m fuera de los edificios (posición, cota, altura, radio); 232 en la zona jugable |

### Qué aporta frente al MDT05

Medido solo fuera de las huellas de los edificios, dentro de la zona jugable: diferencia media −0,7 m,
rms 1,6 m, y más de 1,5 m en el 21 % de las celdas. El de 1 m define las calles estrechas, el talud y el muro
del oeste (Avenida de Andalucía y rambla) y los bancales del sureste, que el de 5 m suaviza.

### Precauciones

- **Debajo de las casas y en los patios** el suelo está interpolado en triángulos grandes. Cada fachada se apoya
  en la cota de la calle a la que da, no en la celda de debajo.
- **Hueco dudoso al noroeste**, x de −56 a −28 y z de −56 a −38 (coordenadas del mapa): el de 1 m da unos 461 m y
  el de 5 m unos 470. No hay puntos de suelo en ese solar. Se decide con las fotos.
- **Alturas de edificio: no hay.** Ni el MDS ni el modelo de altura normalizada de la REDIAM traen la edificación
  (sobre las casas la diferencia con el suelo es 0). El «Mapa LiDAR» del IGN la pinta, pero con píxeles de 2,5 m
  mezclados con el sombreado: no da para medir. Las alturas salen de las plantas del Catastro y de las fotos.
- `arboles_lidar.json` puede incluir algún toldo, farola o coche alto.

### Lo que falta: MDS y MDT de 50 cm (3.ª cobertura, vuelo de 2024)

El MDS de 50 cm sí incluye los edificios: daría la altura real de cada tejado y de la torre. La web del CNIG
lanza una comprobación antirrobots (reCAPTCHA) al descargar, así que tiene que hacerlo una persona:

1. https://centrodedescargas.cnig.es/CentroDescargas/detalleArchivo?sec=13203315 (superficie, 109 MB)
2. https://centrodedescargas.cnig.es/CentroDescargas/detalleArchivo?sec=12648764 (terreno, 107 MB)

En cada página, «Descargar fichero», y dejar los dos `.tif` en `tools/world/albanchez/raw/lidar/`. Después se miden
las cubiertas con `lidar_alturas.py --tejados` (espera celdas de 1 m: hay que remuestrear antes).

### Coberturas

| Cobertura | Vuelo | Densidad | Productos usados |
|---|---|---|---|
| 1.ª | 2008–2015 | 0,5 puntos/m² | MDT05 y MDT25 |
| 2.ª | julio de 2020 – mayo de 2021 | 1,5 puntos/m² | MDT y MDS de 1 m de la REDIAM |
| 3.ª | abril–septiembre de 2024 | 5 puntos/m² | MDS y MDT de 50 cm (pendientes) |

## 6. Ortofoto PNOA

- **Servicio.** WMS https://www.ign.es/wms-inspire/pnoa-ma, capa `OI.OrthoimageCoverage`.
- **Descarga.** GetMap en EPSG:25830 a 0,25 m/píxel. Caja de 500 × 500 m, `[572370, 4126860, 572870, 4127360]`, en 4 teselas PNG de 1000 × 1000 px con world file (`.pgw`) y `.prj`.
- **Vuelo.** Según el GetFeatureInfo de `OI.MosaicElement`: FECHA `2022-07` y RESOLUCION `0.25`. Es decir, el PNOA 2022 de Andalucía.
- **Licencia.** CC BY 4.0. Se atribuye como **«PNOA 2022 CC-BY 4.0 scne.es»**. Los productores son IGN, FEGA, Junta de Andalucía, Junta de Extremadura y CNIG.

**Qué se ve:**

- **Tejados.** Teja árabe envejecida, en pardo, ocre y gris, con algunos tejados de teja roja nueva.
- **Azoteas.** Planas, con depósitos de agua y termos solares; también alguna cubierta de fibrocemento.
- **Alrededores.**
  - Al este, bancales de olivo.
  - Al oeste y noroeste, la rambla y la carretera.
  - La glorieta de entrada, con un graderío escalonado al lado.
  - El campo de fútbol, a unos 200 m al oeste.

**Limitación.** La imagen del WMS es un mosaico remuestreado para visualizar. La ortofoto original (GeoTIFF o ECW) está en el CNIG y tiene el mismo problema de condiciones; para modelar no hace falta.

## 7. OpenStreetMap

### Descarga

- **Servicio.** Overpass API (https://overpass-api.de/api/interpreter).
- **Caja de 800 m.** S `37.2841248`, O `-2.1852863`, N `37.2913978`, E `-2.1761837`.
- **Consulta.** `out body geom` sin metadatos, así que no se han bajado nombres de usuario. Está guardada en `consulta.overpassql`.
- **Estado de la base de datos.** 22-12-2026, 08:04:51 UTC.

### Contenido

- 568 nodos, 97 vías y 6 relaciones.
- 85 vías de calle:

  | Tipo | Vías |
  |---|---|
  | residential | 58 |
  | tertiary | 12 |
  | track | 6 |
  | pedestrian | 4 |
  | living_street | 2 |
  | steps | 1 |
  | service | 1 |
  | unclassified | 1 |

- Solo 4 edificios. **La volumetría sale del Catastro.**

**Hitos en OSM:**

| Hito | Elemento OSM | Otros datos |
|---|---|---|
| Ayuntamiento | `way/867064116` | Wikidata Q107573090; 86,7 m² |
| Iglesia | `way/441957700` | Wikidata Q97287090; 387,8 m² |
| Fuente de los Caños | `node/8207756725` | — |
| Lavadero | `way/882573098` | 99 m² |
| Plaza de España | área peatonal `way/441888064` | 273,5 m² |
| Escalinata | `way/441957705` | — |
| Glorieta | `way/175936211` | — |
| Bar de la Cuesta | `node/4396434225` | — |
| Panel del sendero PR-A 355 «Sendero de las Aguas» | — | — |
| Campo de fútbol | — | a 201 m al oeste |

### Diferencias con el Catastro

- **Nombres de calle.**
  - OSM «Calle de la Caños» es la `CUESTA DE LOS CAÑOS` del Catastro.
  - OSM «Calle la Parba» es `PARRA` en el Catastro. Hay que confirmar cuál es el nombre bueno (sección 15).
- **Ejes desplazados.** El eje de OSM de la Calle García López va 3–4 m desplazado respecto al hueco entre fachadas del Catastro. El análisis lo corrige.
- **Criterio.** Las fachadas se toman del Catastro; de OSM, solo los ejes y los nombres.

### Licencia

ODbL 1.0, «© colaboradores de OpenStreetMap».

## 8. Fotos de referencia (Wikimedia Commons)

### Listado

- Se ha recorrido `Category:Albanchez` con dos niveles de subcategorías, 11 categorías en total:
  - Albanchez;
  - Acueducto de Los Arcos;
  - Castillo de Albanchez;
  - Cruz de los Caídos;
  - Cruz del Calvario;
  - Ermita de San Roque;
  - Iglesia de la Encarnación;
  - Manhole covers in Albanchez;
  - PR-A 355 - Sendero de las Aguas;
  - Rambla del Pozo;
  - Town hall of Albanchez.
- Salen 208 ficheros; 183 tienen coordenadas de cámara.
- Licencias:

  | Licencia | Ficheros |
  |---|---|
  | CC BY 4.0 | 160 |
  | CC BY-SA 4.0 | 36 |
  | CC BY-SA 3.0 | 6 |
  | CC BY-SA 2.0 | 4 |
  | GFDL 1.2 | 1 |
  | CC BY 2.5 | 1 |

- El listado completo, con URL, autor, licencia, descripción y coordenadas, está en `raw/photos/commons_listado/listado_commons.json`.
- Los originales suman 1,4 GB, así que solo se han bajado las miniaturas oficiales de 1280 px.

### Fotos descargadas

- 65 fotos: 61 en el lote 1 y 4 en el lote 2, con un total de 29,7 MB.
- Cada `manifest.json` recoge, para cada foto, lo siguiente:
  - URL de la página y URL descargada;
  - autor y licencia;
  - texto de atribución listo para usar;
  - fecha;
  - sha256;
  - posición de la cámara y distancia al centro.

**Autores:**

| Autor | Licencia | Fotos |
|---|---|---|
| Ismael Olea | CC BY 4.0 | 55, casi todas del paseo de la Escuela de Wikicronistas del 24-07-2021 |
| Carlosjvives | CC BY-SA 4.0 | 6 |
| Carlosjvives | CC BY 4.0 | 1 |
| María José Sáez Martínez | CC BY-SA 4.0 | 2 |
| Feranza | CC BY-SA 4.0 | 1 |

**Retiradas después de descargarlas** (anotado en el manifest):

- la 008, una foto de 2014 de la Junta de Andalucía en la que salen personas identificables;
- la 059, la 060, la 062 y la 063, interiores de la iglesia que quedan fuera del alcance.

### Uso

- **Solo como referencia visual.** Las fotos no entran en el juego y no se calcan como texturas, que deben ser originales o CC0.
- Si alguna se usara directamente:
  - CC BY obliga a atribuir;
  - CC BY-SA, además, obliga a publicar la obra derivada con la misma licencia.
- No hay que reproducir matrículas, rótulos reales de negocios (por ejemplo, el del bar de la Cuesta) ni personas.
- No se ha bajado nada de Google (ni Street View ni Maps) ni ninguna foto con copyright.

### Fotos por tema

El número es el prefijo del fichero en `raw/photos/commons_1280px/`; «L2-» indica el lote 2.

| Tema | Fotos |
|---|---|
| Iglesia: fachada oeste y torre | **001**, **002**, **004** |
| Iglesia: portada y puerta claveteada | 005, 064, L2-001 |
| Iglesia: cabecera de mampostería con verdugadas de ladrillo | 003 |
| Iglesia: callejón lateral | 065 |
| Iglesia: torre y cúpula vistas desde la plaza | 049, 050 |
| Ayuntamiento y su arco de paso | **006**, 007, **041**, 042, 046, 051 |
| Plaza de España | **049**, 050, 007 |
| Monumento al Agricultor | 014 |
| Fuente de los Caños: lápida | **011**. Sus coordenadas de cámara en Commons están mal: la sitúan a 225 m |
| Fuente de los Caños: pilas para cántaros y suelo de canto rodado | **056** |
| Pilón circular con baranda, junto a un pequeño parque | 052 |
| Bolardo sobre canto rodado | 061 |
| Tapa de registro sobre canto rodado | 066 |
| Sendero PR-A 355: paneles | 009, 010, 043, 053 |
| Entrada y glorieta con las letras «Albánchez» | **013** |
| Muro de la carretera, de mampostería con contrafuertes | 040, 055 |
| Calles del casco | 023, **025**, 026, 028, 029, 030, 032, 033, 034, 036, 045, 047, 048, 054, 057 |
| Caserío escalonado visto desde la carretera | **044** |
| Tapas de registro con el nombre del pueblo | 024, 027, 031, 035, 037, 066 |
| Fuente decorativa de ladrillo con cántaros | 038 |
| Jardín con fuente de platos | 058 |
| Zócalo de lajas de pizarra y alero de teja | L2-002 |
| Banco de madera e higuera | L2-003 |
| Vistas a la sierra y al pueblo desde fuera | 017, 018 (desde 949 m), 019, 021, L2-004 |
| Fuera de la zona: Ermita de San Roque | 020 |
| Fuera de la zona: «Casa de los ingleses» | 022 |
| Fuera de la zona: Caño del Clípeo, sin ubicar | 012 |

## 9. Arquitectura popular

| Elemento | Qué hay en Albánchez | Fuente |
|---|---|---|
| **Cubierta** | **Teja árabe** (curva) a una o dos aguas, sobre cañizo y barro, con armazón de madera. Hoy se mezcla mucho con azoteas planas con barandilla, depósitos y termos solares. **No hay constancia de cubiertas de launa** (terrao): son típicas de la Alpujarra, no de este pueblo. | IAPH, Inventario de Arquitectura Popular, fichas 188541, 188555, 188540 y 188517 (la 188541 dice «cañizo, barro y teja árabe»); ortofoto PNOA 2022; fotos 044 y 025 |
| **Aleros y cornisas** | Alero de teja volada. Cornisa de ladrillo macizo en **pico de gorrión**. | IAPH (fichas de arquitectura popular); fotos 025 y L2-002 |
| **Muros** | Mampostería de piedra con barro y cal, enlucida y **encalada en blanco**. En la iglesia y los edificios de más porte se ve mampostería de esquisto pardo-gris con **verdugadas y esquinas de ladrillo** y basas de sillar en las esquinas. | IAPH; fotos 003 y 065 |
| **Zócalos** | En casi todas las casas: de cemento gris rugoso, pintados de gris oscuro, de ocre o amarillo, o de **lajas de pizarra**. | Fotos 025, 044 y L2-002 |
| **Huecos** | Ventanas pequeñas con **rejas de forja** negras de barrotes rectos, a veces con remates en espiral. Ventanitas de la cámara bajo el alero, en ocasiones falsas. | IAPH (ventanas de la cámara); fotos 025, 006 y 041 |
| **Balcones** | Balcones estrechos de hierro negro con macetas. | Fotos 025, 044 y 006 |
| **Puertas** | De madera barnizada en marrón, muchas con un **tejadillo de teja sobre ménsulas de hierro**. Puertas antiguas claveteadas (la de la iglesia). | Fotos 025, 064 y L2-001 |
| **Chimeneas** | Salidas de humo de tubo metálico con sombrerete sobre los tejados; no se ha documentado ninguna chimenea tradicional singular. | Foto 025 |
| **Pavimentos** | **Adoquín de hormigón rojo y gris**, rectangular y hexagonal, en las calles en cuesta, con rejillas de desagüe a lo largo. **Canto rodado** junto a la fuente. Losas claras en la Plaza de España. En los pasillos de las casas, «cemento empedrado». Las calles se describen como «empedradas, estrechas y empinadas». | Fotos 024, 027, 056, 061 y 049; IAPH 188541; myalmeria.com |
| **Escaleras y rampas** | La escalinata de Punta de la Era. Rampas de hormigón con barandillas de hierro. | OSM; fotos 025 y 026 |
| **Mobiliario urbano** | Faroles de pared negros de tipo clásico y farolas de pie en la plaza. Barandillas de hierro, bancos de madera y placas de calle sencillas. Tapas de registro con el nombre del pueblo. | Fotos 001, 004, 044, 049, L2-003 y 031 |
| **Vegetación de calle** | Macetas en balcones y puertas. Árboles de copa redonda podados, en hilera, en la Plaza de España. Un árbol de sombra de hoja ancha (parece una morera) junto a la fuente. Higueras. Pitas y plantas en los jardincillos. | Fotos 049, 050, 056, L2-003 y 038 |
| **Alrededores** | Almendro de secano (303 ha) y olivar de regadío (45 ha) en bancales, y algo de cítricos. | SIMA (IECA) |
| **Piedra y tierra** | Complejo Nevado-Filábride: micaesquistos y cuarcitas claras, de gris plateado a pardo, con mármoles. Tierra parda y ocre. Montes ocres y pardos, muy abancalados. | es.wikipedia, «Sierra de los Filabres»; fotos 017, 018 y 003 |

**Otros monumentos del municipio,** todos **fuera de la zona jugable:**

- la Ermita de San Roque, unos 275 m al norte;
- la Cruz del Calvario, de mármol de Macael, de 1693;
- la Cruz de los Caídos, unos 250 m;
- el Castillo del Castellón, Bien de Interés Cultural, con aljibe, a 1 km al NNE (IAPH 8082);
- el Acueducto de Los Arcos, a 1,45 km al SSE (IAPH 1155).

**Fiestas**, por si sirven para decorar el mapa (banderas, guirnaldas, hogueras):

- **San Roque**, el patrón, del 14 al 17 de agosto, con moros y cristianos;
- **San Antón**, el 17 de enero, con hoguera;
- **Reyes**, el 5 de enero;
- Semana Santa.

Fuente: andalucia.com, «festivals».

### La iglesia de la Encarnación

**Nombre.** Varía según la fuente:

- IAPH 1154: «Iglesia Parroquial»;
- Wikidata: «Iglesia de la Encarnación del divino Verbo»;
- es.wikipedia: «Iglesia de la Anunciación»;
- Commons: «Iglesia de la Encarnación».

En el juego se propone «Iglesia de la Encarnación».

**Historia.** Se construyó en 1638–1642, se amplió en 1720 y la sacristía es de 1732 (andalucia.com). El exterior se rehízo en el siglo XX. No tiene protección (IAPH: «NO»).

**Descripción del IAPH:**

- exterior muy sencillo, en el que solo destaca la **torre cuadrada del lado sur de la fachada**;
- planta de cruz latina, con capillas laterales;
- bóveda de cañón con lunetos;
- **cúpula semiesférica con linterna sobre pechinas en el crucero**.

**Lo que se ve en las fotos 001–005, 049 y 064** (las orientaciones se deducen de esas fotos y del IAPH):

- **Fachada principal**, mirando al oeste:
  - **encalada en paños blancos** enmarcados por **franjas de ladrillo visto rosado** y pilastras de ladrillo en las esquinas;
  - portada con arco de ladrillo sobre pilastras;
  - **puerta de madera claveteada**;
  - un **óculo** en el muro lateral norte.
- **Torre:**
  - de mampostería con esquinas de ladrillo;
  - **reloj** bajo el campanario;
  - campanario con arcos de medio punto;
  - remate de cupulín con bola y **veleta**.
- **Cabecera**, al este: mampostería con verdugadas de ladrillo y basa de sillares.

## 10. Qué hace reconocible a Albanchez

Son rasgos que un vecino reconocería; cada uno lleva su fuente.

1. **La torre de la iglesia de la Encarnación asomando sobre los tejados** desde casi cualquier punto alto del casco.
   - Es cuadrada, con reloj, campanario de arcos y cupulín con veleta.
   - Detrás se ve la cúpula del crucero.
   - Desde el centro del mapa se ve a 194° y 110 m.
   - *IAPH 1154; fotos 001, 002, 004, 049 y 050; ortofoto PNOA.*
2. **La fachada de la iglesia: paños blancos enmarcados en ladrillo rosado**, con portada de arco de ladrillo, puerta claveteada y un óculo en el costado.
   - *Fotos 001, 002, 005, 064 y L2-001.*
3. **La Cuesta de los Caños**, la calle que sube en zigzag desde la fuente (≈ 456 m) hasta la iglesia (≈ 486 m).
   - Salva 25 m en unos 190 m, con una pendiente media del 13,6 %.
   - Es el eje del pueblo y del mapa.
   - *MDT05, OSM y Catastro; fotos 023, 025 y 026.*
4. **La Fuente de los Caños (1880).**
   - Tiene cuatro caños sobre cuatro pilas para cántaros y una gran lápida de mármol con remate de medio punto.
   - Está a la sombra de los árboles, junto al lavadero de 1950, con suelo de canto rodado.
   - Al lado están los paneles del sendero PR-A 355 «Sendero de las Aguas».
   - *IAPH 1153; fotos 011, 056, 009 y 043.*
5. **La Plaza de España**, el único llano grande del casco.
   - Mide unos 20 m de ancho y tiene un 1,4 % de pendiente.
   - Está solada con losas claras.
   - Tiene una hilera de árboles podados, farolas negras y barandillas de hierro, con la torre al fondo.
   - *OSM; MDT05; fotos 049, 050 y 007.*
6. **El Monumento al Agricultor**: una estatua blanca de un labrador con azada, junto a un arco de ladrillo y una balaustrada blanca, al lado del centro de salud y la biblioteca.
   - *Foto 014. Según las fuentes está en la Plaza de España; la posición exacta está por confirmar.*
7. **La Casa consistorial con su arco de paso**, un pasadizo con arco de ladrillo bajo el edificio.
   - Tiene balcones con recercado de ladrillo y banderas, esquinas de ladrillo dentadas y una fila de ventanitas cuadradas bajo el alero.
   - *Fotos 006, 041, 042 y 046; Catastro 2672407WG7227S.*
8. **Casas blancas de dos y tres plantas, apiñadas y escalonadas en la ladera**, con azoteas y terrazas que se asoman unas sobre otras al mirar desde la carretera.
   - *Catastro: 79 edificios de 2 plantas y 103 de 3 en la zona; foto 044.*
9. **Zócalos de colores** al pie de cada fachada: gris rugoso, gris oscuro, ocre o amarillo, o lajas de pizarra.
   - *Fotos 025, 044 y L2-002.*
10. **Rejas negras de forja, balconcillos con macetas, puertas de madera con tejadillo de teja** y faroles de pared clásicos.
    - *Fotos 025, 028, 030, 032, 036, 001 y 004.*
11. **Tejados de teja árabe envejecida**, en pardo, ocre y gris, con algún tejado de teja roja nueva, mezclados con azoteas con barandilla, depósitos y termos solares.
    - *Ortofoto PNOA 2022; IAPH 188541; foto 044.*
12. **Calles estrechísimas y muy empinadas, con adoquín rojo y gris.**
    - Muchas miden de 2,5 a 4 m entre fachadas.
    - Hay rampas con barandilla y la escalinata de Punta de la Era, con un 44 % de pendiente media.
    - La Calle de la Virgen ronda el 26 % (31 % en su tramo más empinado); el 49 % de versiones anteriores era un error del relieve de 5 m.
    - *Análisis de calles (sección 11); fotos 025, 026 y 054; myalmeria.com: «empedradas, estrechas y empinadas».*
13. **Tapas de registro con el nombre del pueblo** («ALCANTARILLADO – AGUA POTABLE ALBANCHEZ», «SANEAMIENTO») y rejillas de desagüe a lo largo de las calles.
    - *Fotos 024, 027, 031, 035 y 037; categoría de Commons «Manhole covers in Albanchez».*
14. **La entrada por la glorieta**, con las letras «Albánchez» y el mástil, y el alto muro de mampostería con contrafuertes de la carretera.
    - *Fotos 013, 040 y 055; OSM.*
15. **Las vistas a la Sierra de los Filabres**: laderas pardas y ocres de esquisto, abancaladas, con almendros y olivos, y el cerro del castillo al NNE.
    - La sierra pasa de 1300 m dentro de la caja de 20 km.
    - *Fotos 017, 018, 019, 021 y L2-004; IAPH 8082; MDT25.*

## 11. Calles del área jugable (por prioridad)

**Cómo se ha medido** (`scripts/zona_jugable.py`; datos completos en `derived/zona_jugable_analisis.json` y `zona_jugable_calles.md`):

- **Ancho.** Se toman puntos cada 4 m sobre el eje de OSM y se lanzan rayos perpendiculares, de hasta 30 m, contra las fachadas del Catastro.
  - Si el eje de OSM cae dentro de una casa, se desplaza hasta 6 m hasta encontrar el hueco de la calle.
  - Se da la mediana del ancho y, entre paréntesis, el p10–p90. Un p90 alto indica que la calle se abre en cruces o plazas.
- **Pendiente.** Se mide sobre el MDT05 en tramos de 10 m.
- **Plantas.** Son las de las partes de edificio que dan a la calle.
- **Nombre del Catastro.** Es el de los portales más cercanos.

**Prioridad.** Primero el eje y las calles que se cruzan con él; después los carriles paralelos y los bordes.

| # | Calle (OSM / Catastro) | Recorrido en la zona (x, y locales) | Ancho entre fachadas | Pendiente media / máx. | Desnivel | Plantas típicas (reparto) |
|---|---|---|---|---|---|---|
| 1 | **Cuesta de los Caños** (OSM «Calle de la Caños» / `CL CUESTA DE LOS CAÑOS`) | 193 m, de la carretera (−34, +72) a la iglesia (−14, −105) | 5,2 m (3,3–17,8) | 13,6 % / 20,7 % | 25,4 m | 2–3 (1: 5, 2: 26, 3: 24) |
| 1a | · Tramo 1: de la carretera y la fuente al cruce de Naranjo y Sin Salida (y > +30) | 54 m | 5,8 m (4,9–15,0) | 11,7 % / 18,2 % | de 458,3 a 464,5 m | 2 (2: 8, 3: 3) |
| 1b | · Tramo 2: de ahí, por el centro del mapa, al cruce de San Gil y Punta de la Era (−13 < y ≤ +30). **El más empinado** | 42 m | 5,6 m (5,1–11,3) | **18,4 %** / 20,7 % | de 464,8 a 471,7 m | 2 (1: 1, 2: 8, 3: 4) |
| 1c | · Tramo 3: de ahí a los cruces de San Fernando y la Parba (−68 < y ≤ −13) | 60 m | 4,4 m (3,4–29,9) | 12,6 % / 18,1 % | de 472,4 a 479,9 m | 3 (1: 1, 2: 8, 3: 12) |
| 1d | · Tramo 4: de ahí a la Calle Iglesia (y ≤ −68). **El más estrecho** | 37 m | 3,3 m (1,8–7,1) | 11,2 % / 16,6 % | de 480,5 a 483,7 m | 3 (1: 3, 2: 3, 3: 5) |
| 2 | **Plaza de España** (`PZ ESPAÑA`) | 183 m de ejes (varias vías), en torno a (−55, −75) | **19,8 m** (19,2–30,1) | 1,4 % / 4,3 % | 1,0 m | 3 (1: 1, 2: 4, 3: 15) |
| 3 | **Calle García López** (`CL GARCIA LOPEZ`) | 100 m, de la plaza (−63, −65) a Punta de la Era (−28, +23); es el carril paralelo por el oeste | 3,3 m (3,1–8,8) | 10,9 % / 22,2 % | 10,6 m | 3 (1: 1, 2: 11, 3: 17) |
| 4 | **Calle Punta de la Era** (`CL PUNTA DE LA ERA`) **y escalinata** (OSM `way/441957705`) | 34 m, de (−24, +11) a (−3, −13); la escalinata, 27 m, de (−20, +9) a (+2, +23) | 8,4 m (4,2–16,0) | 14,7 % / 19,7 %; la escalinata, **43,8 % / 48,7 %** | 4,2 m; la escalinata, 10,4 m | 2 |
| 5 | **Calle San Gil** (`CL SAN GIL`) | 56 m, del centro del mapa (−3, −13) a (+50, −5) | 3,3 m (2,6–9,0) | 16,8 % / 24,4 % | 9,3 m | 2 (1: 3, 2: 11, 3: 4) |
| 6 | **Calle San Fernando** (`CL SAN FERNANDO`) | 76 m, de (+10, −63) a (+67, −33) | 3,8 m (3,2–6,8) | 14,2 % / 27,2 % | 12,6 m | 2 (1: 2, 2: 14, 3: 6) |
| 7 | **Calle la Parba** (OSM) / `CL PARRA` (Catastro) | 91 m, de la Cuesta (−14, −68) a (+77, −55) | 3,6 m (3,3–13,3) | 17,5 % / 34,6 % | 17,0 m | 2 (1: 4, 2: 18, 3: 9) |
| 8 | **Calle de la Virgen** (`CL VIRGEN`) | 97 m, de (−14, −93) a (+73, −110) | 3,3 m (2,9–18,2) | **23,0 % / 49,2 %** | 21,0 m | 3 (1: 4, 2: 12, 3: 14) |
| 9 | **Calle Norte** (`CL NORTE`) | 43 m, de la glorieta (−40, +42) a la Cuesta (−8, +17) | 7,3 m (3,1–35,4) | 11,2 % / 17,2 % | 4,4 m | 3 (1: 4, 2: 4, 3: 7, 4: 1); aquí está la única parte de 4 plantas de la zona |
| 10 | **Calle Sin Salida** (`CJ SIN SALIDA`) | 77 m, de (+1, +28) a (+50, −5) | 2,6 m (1,4–15,3) | 8,7 % / 30,5 % | 5,4 m | 2 (1: 5, 2: 10, 3: 1) |
| 11 | **Calle Naranjo** (`CL NARANJO`) | 26 m, de (0, +30) a (+21, +46) | 2,5 m (2,0–21,8) | 16,7 % / 20,9 % | 5,1 m | 2 (1: 2, 2: 4) |
| 12 | **Calle San Juan** (`CL SAN JUAN`) | 30 m, de (+14, −16) a (+21, −45) | 2,9 m (2,7–10,5) | 3,0 % / 4,1 % | 1,0 m | 3 (1: 1, 2: 5, 3: 7) |
| 13 | **Calle Iglesia** (OSM; en el Catastro, `CL IGLESIA` tiene un solo portal) | 30 m, por el lado norte de la iglesia, de (−14, −105) a (−42, −94) | 2,4 m (1,3–11,7) | 9,1 % / 11,3 % | 2,4 m | 3 (1: 2, 3: 5) |
| 14 | **Avenida de Andalucía** (`AV ANDALUCIA`) | 45 m en la zona, delante de la fachada oeste de la iglesia, de (−42, −94) a (−66, −124) | 5,3 m (3,5–14,2) | 2,6 % / 5,4 % | 1,3 m | 3 (1: 2, 2: 2, 3: 9) |
| 15 | **Calle Alcalde Juan Franco** (`CL ALCALDE JUAN FRANCO`; sin nombre en OSM, `way/867064119` y `way/882573134`) | 31 + 13 m, junto a la Plaza de España | 5,2 m (2,3–9,7) | 4,2 % / 6,0 %; el tramo corto, 27,6 % | 1,3 m | 3 (2: 3, 3: 6) |
| 16 | **Calle Piedra** (OSM; en el Catastro, `CL PIEDRA` tiene 2 portales) | 28 m, de (+11, −93) a (+10, −121) | 8,4 m (3,6–19,1) | 6,6 % / 11,2 % | 1,7 m | 2 (1: 2, 2: 4, 3: 2) |
| 17 | **Calle Puerta Vera** (`CL PUERTA DE VERA`); borde sur | 52 m, de (−10, −114) a (+65, −135) | 8,6 m (4,6–20,0) | **33,1 % / 41,7 %** | 17,5 m | 2 (1: 4, 2: 13, 3: 4) |
| 18 | **Calle Molina Alonso** (`CL CANONIGO MOLINA ALONSO`); borde sur | 31 m | 3,1 m (2,6–13,4) | 0,2 % / 0,9 % (llana) | 0,1 m | 3 (2: 4, 3: 5) |
| 19 | **Calle Centro** (`CL CENTRO`); esquina SO | 48 m, de (−98, −101) a (−58, −115) | 2,8 m (1,7–3,7) | 0,9 % / 6,2 % | 0,9 m | 2 (1: 1, 2: 10, 3: 6) |
| 20 | **Calle Real** (`CL REAL`); casi toda queda al sur de la zona | 13 m | 10,0 m (3,3–20,5) | 4,8 % / 4,9 % | 0,6 m | 2 (2: 4, 3: 2) |
| 21 | **Calle Huerta** (OSM); borde oeste, con casas a un solo lado | 158 m de eje (2 vías), de (−98, −101) a (−79, −73) y (−81, −38) | — (abierta) | 13,2 % / 19,3 % | 26,1 m | 2 (1: 8, 2: 12, 3: 4) |
| 22 | **Carretera de Albánchez a Cantoria** (OSM; Catastro `CR ALBANCHEZ CANTORIA`); borde norte | 126 m, junto a la fuente, el lavadero y la glorieta | — (abierta) | 6,9 % / 24,1 % | 4,9 m | — |

**Cómo usar las cifras:**

- **Ancho.** Se mide entre fachadas del Catastro. Para el suelo transitable hay que restar aceras, escalones, macetas y coches.
- **Nombre del Catastro.** Cuando el eje de OSM va por fuera del casco, el nombre que se asigna por cercanía de portales no es fiable. Por eso, en la Calle Huerta y en la carretera se dan los nombres de OSM.

## 12. Hitos del área jugable

- **Posiciones.** Las coordenadas locales (x, y) y las cotas salen de `area.json`. Allí están también en lat/lon y en UTM.
- **Huella y plantas.** Son del Catastro.
- **Altura estimada.** Se calcula como *plantas × 3,2 + 0,8 m* salvo que se diga otra cosa.

| Hito | Posición (x, y) y cota | Catastro: referencia, uso y año | Huella y plantas | Altura | Fotos |
|---|---|---|---|---|---|
| **H02 Iglesia de la Encarnación** | (−29,5, −107,2), centroide de OSM; 485,9 m. Fachada principal al oeste, a la Avenida de Andalucía. **Torre en la esquina SO, ≈ (−44, −104) ± 4 m**; se deduce del IAPH («lado sur de la fachada»), de las fotos 001, 002, 004, 049 y 050, y de la cúpula del crucero, visible en la ortofoto hacia (−22, −103) | `2672501WG7227S`, servicios públicos, año catastral 1940 (la construcción es de 1638–1642) | **402,9 m²** (OSM: 387,8 m²); 449 m² construidos. Nave en cruz latina de 352,3 m² con 1 planta, y un cuerpo lateral al sur de 50,6 m² (≈ 16 × 3 m) con 2 plantas, quizá la sacristía | El Catastro cuenta la nave como 1 planta, así que no sirve para la altura. **Estimación visual** con las fotos 001–004: alero de la nave a ≈ 10–11 m; **torre de ≈ 17–19 m** hasta el remate, sin contar la veleta. Hay que confirmarlo con el MDS LiDAR | 001, 002, 004, 003, 005, 064, 065, L2-001, 049, 050 |
| **H03 Casa consistorial (Ayuntamiento)** | (−34,9, −68,2); 484,9 m. El arco de paso atraviesa el edificio | `2672407WG7227S`, servicios públicos, 1985 | **87,2 m²** (OSM: 86,7 m²); 245 m² construidos. Tres partes: 23,0 m² con 2 plantas, 30,6 m² con 3 y 33,6 m² con 3 | ≈ **10,4 m** (3 plantas). El arco de paso no figura en el Catastro | 006, 007, 041, 042, 046, 051 |
| **H04 Plaza de España** | (−54,8, −75,3); 486,0 m | No es un edificio (espacio público) | Área peatonal de 273,5 m² en OSM; ≈ 20 m entre fachadas | — (llana; fachadas de alrededor de 3 plantas) | 049, 050, 007; Monumento al Agricultor: 014 |
| **H05 Fuente de los Caños** (1880) | (−35,3, +84,7); 456,3 m. Esta es la posición de OSM y del IAPH; la de Wikidata está a 90 m y no es fiable | No tiene ficha propia (es un elemento menor). IAPH 1153 | Fuente adosada a un talud. Frente de ≈ 4–6 m (estimado por las fotos) | ≈ 2,5–3 m hasta el remate de la lápida (estimado) | 011, 056; alrededores: 061, 009, 043 |
| **H06 Lavadero** (1950) | (−39,9, +95,7); 453,2 m | Probablemente es `04004A00100435`: construcción en suelo rústico, de uso agrario, año 1960, estado deficiente | 75,1 m² en el Catastro (99 m² en OSM); 1 planta | ≈ 3–4 m | No hay ninguna foto clara del lavadero; alrededores: 052, 061, 066 |
| **H07 Escalinata** | (−8, +17); 470,0 m | — | 27 m de largo; salva 10,4 m (43,8 % de media). Fachadas de 2 y 3 plantas | — | 025, 026 (arranque de Punta de la Era) |
| **H08 Glorieta de entrada** | (−66, +45); 459,1 m | — | ≈ 20 m de diámetro exterior (ortofoto); letras «Albánchez» y mástil | — | 013; muro de la carretera: 040, 055 |
| **H09 Bar de la Cuesta** | (−32,2, +64,4); 461,4 m | `2773801WG7227S`, residencial, 1945 | 84,2 m²: 55,2 m² con 2 plantas y 29,0 m² con 1; 132 m² construidos | ≈ 7,2 m, con azotea con barandilla | 044. **No hay que reproducir el rótulo real** |
| **H10 Recinto circular con baranda** | (+37,5, +60,5); 452,2 m | No es un edificio; parcela `04004A00300530` | ≈ 10 m de diámetro (ortofoto). Por la foto 052, podría ser un pilón o estanque seco con caño central junto a un pequeño parque; **sin confirmar** | — | 052 (probablemente) |
| **H11 Nave grande con tejado de teja** | (+17,5, +75); 454,0 m | **No está en el Catastro**; parcela `04004A00300540` | La huella hay que medirla en la ortofoto | — | — |
| **H12 Fuente decorativa de ladrillo con cántaros** | (−24,1, −65,6) ± 10 m (posición de la cámara de la foto); 483,0 m | Junto a `2772107WG7227S`, residencial, 1950, de 3 plantas | Hornacina semicircular de ladrillo con huecos y cántaros, tras una reja | ≈ 2 m | 038 |
| **H01 Centro del mapa** (Cuesta de los Caños) | (0, 0); 470,5 m | `2773608WG7227S`, residencial, 1945 | 158,1 m²: 49,0 m² con 2 plantas y 109,1 m² con 3; 429 m² construidos | ≈ 10,4 m | Street View, solo para consulta manual |

## 13. Propuesta de zona jugable

![Plano de la zona jugable de Albanchez](plano_zona_jugable.jpg)

*Cómo leer el plano:*

- **Fondo:** ortofoto PNOA 2022, desaturada.
- **Edificios:** partes del Catastro, coloreadas según el número de plantas.
- **Calles:** ejes de OSM.
- **Rectángulo negro:** la zona jugable.
- **Puntos morados:** hitos H01–H12.
- **Cuadrados:** salidas del equipo A (azul), del equipo B (rojo) y de todos contra todos (verde).
- **Punto amarillo con flecha:** el centro del mapa y la vista hacia la iglesia.
- **Rejilla:** de 25 m, en coordenadas locales.

**Rectángulo.** Mide **200 m (E-O) × 260 m (N-S)** y está centrado en el centro del mapa.

| Sistema | Caja |
|---|---|
| UTM 30N | `[572522.96, 4126983.45, 572722.96, 4127243.45]` |
| Lat/lon (S, O, N, E) | `[37.2866127, -2.1818422, 37.2889717, -2.1795607]` |
| Local | x de −100 a +100; y de −130 a +130 |

- **Cotas:** de 450,0 a 488,0 m.
- **Contenido:** 196 edificios y 386 partes del Catastro.

**Límites** (en `area.json`, `zona_jugable.limites`):

- **Norte (y = +130):** la Fuente de los Caños, el lavadero y el tramo de la carretera de Cantoria. La rambla, al otro lado, queda fuera.
- **Sur (y = −130):** las calles Puerta Vera, Molina Alonso y Real. Las calles que siguen hacia el sur se cierran con vallas o escombros.
- **Este (x = +100):** el final de las calles San Gil, San Fernando, la Parba y de la Virgen. Detrás quedan los bancales de olivo, fuera de juego.
- **Oeste (x = −100):** la Avenida de Andalucía, la glorieta y la carretera. La rambla y el campo de fútbol quedan fuera.
- **Fondo:** el MDT25 de 20 km da la sierra para el horizonte.

**Estructura del mapa:**

- **Eje N-S.** La Cuesta de los Caños: abajo (norte), la fuente; arriba (sur), la iglesia y la plaza.
- **Carriles paralelos:**
  - al oeste, la Calle García López;
  - al este, las calles San Gil, San Juan, San Fernando y la Parba, unidas por la Calle de la Virgen.
- **Transversales:** las calles Norte y Punta de la Era, con la escalinata.

**Salidas** (comprobadas fuera de edificios del Catastro):

| ID | Modo o equipo | Lugar | (x, y) | Cota |
|---|---|---|---|---|
| A1 | 6c6, equipo A | Los Caños: delante de la fuente | (−33,0, +80,0) | 457,6 m |
| A2 | 6c6, equipo A | Los Caños: lavadero | (−45,0, +96,0) | 452,5 m |
| A3 | 6c6, equipo A | Los Caños: arranque de la Cuesta, junto a la Calle Norte | (−17,3, +53,3) | 462,3 m |
| B1 | 6c6, equipo B | La Iglesia: centro de la Plaza de España | (−54,8, −75,3) | 486,0 m |
| B2 | 6c6, equipo B | La Iglesia: final de la Cuesta, junto a la Calle Iglesia | (−14,4, −95,4) | 482,4 m |
| B3 | 6c6, equipo B | La Iglesia: Calle de la Virgen, tramo oeste | (+20,2, −92,7) | 476,3 m |
| F01 | Todos contra todos | Calle Sin Salida | (+42,3, +6,8) | 462,0 m |
| F02 | Todos contra todos | Calle San Gil, extremo este | (+50,5, −4,5) | 463,1 m |
| F03 | Todos contra todos | Calle San Fernando, extremo este | (+67,1, −32,9) | 464,0 m |
| F04 | Todos contra todos | Calle la Parba, extremo este | (+76,6, −55,4) | 462,9 m |
| F05 | Todos contra todos | Calle de la Virgen, extremo este | (+70,7, −104,2) | 461,7 m |
| F06 | Todos contra todos | Calle Puerta Vera | (+21,3, −124,2) | 470,6 m |
| F07 | Todos contra todos | Plaza de España, lado oeste | (−66,9, −80,2) | 486,1 m |
| F08 | Todos contra todos | Calle García López, tramo medio | (−41,0, −30,0) | 483,7 m |
| F09 | Todos contra todos | Calle Norte | (−31,8, +39,9) | 472,3 m |
| F10 | Todos contra todos | Calle Naranjo | (+21,3, +45,6) | 459,4 m |
| F11 | Todos contra todos | Fuente de los Caños (mismo punto que A1) | (−33,0, +80,0) | 457,6 m |
| F12 | Todos contra todos | Calle San Fernando, tramo oeste | (+14,1, −47,2) | 471,6 m |
| F13 | Todos contra todos | Calle Molina Alonso | (−35,0, −126,4) | 487,0 m |

**Modos:**

- **6c6.** El equipo A, «Los Caños», sale abajo, al norte. El equipo B, «La Iglesia», sale arriba, al sur. Las salidas de uno y otro están a unos 150–190 m.
  - **El equipo B sale unos 24 m más alto** (media de 481,6 m frente a 457,5 m) y domina la Cuesta.
  - Hay varias formas de compensarlo, a decidir en el diseño:
    - poner coberturas en la Cuesta (coches, macetas, contenedores, toldos);
    - abrir flancos por García López y San Gil;
    - dar al equipo A salidas algo más altas;
    - alternar los lados en cada ronda.
- **Todos contra todos.** 13 salidas repartidas por toda la red de calles.

Las salidas y los hitos se pueden mover editando `local_m` en `area.json` y regenerando con los scripts (sección 16).

## 14. Atribuciones para `docs/CREDITS.md`

Estas líneas están listas para pegar. No se ha tocado `docs/CREDITS.md`.

- **Formato del IGN.** La fórmula es la oficial del SCNE (https://www.scne.es/productos_info.html), con la versión para obra derivada, porque el terreno del juego se generará a partir de estos datos.
  - El SCNE pide que la atribución se vea al pie del mapa o de la imagen.
  - Si eso no es posible, admite ponerla en los créditos, siempre que quede claro el origen.
- **Fotos de Commons.** Solo hay que acreditarlas si alguna llega a usarse en el juego. Como referencia de trabajo, basta con el manifest.

```markdown
### Mapa «Albanchez» (Albánchez, Almería): datos de referencia

- Edificios, parcelas y direcciones: Dirección General del Catastro (Ministerio de Hacienda), autora y
  titular de la información. Servicio INSPIRE ATOM, datos del 21-08-2026.
- Terreno del pueblo (1 m) y arbolado: obra derivada del MDE del PNOA-LiDAR de Andalucía 2020-21, REDIAM,
  Junta de Andalucía, CC BY 4.0 — https://portalrediam.cica.es/geonetwork/srv/api/records/fb916b4f-76c4-4d8f-a3d2-4fd3641e509d
- Relieve del entorno: Obra derivada de MDT05-cob1 2008-2015 CC-BY 4.0 scne.es
- Relieve lejano (horizonte): Obra derivada de MDT25-cob1 2008-2015 CC-BY 4.0 scne.es
- Ortofoto de referencia: PNOA 2022 CC-BY 4.0 scne.es
  (si se generan texturas a partir de ella: «Obra derivada de PNOA 2022 CC-BY 4.0 scne.es»)
- Calles y puntos de interés: © colaboradores de OpenStreetMap, datos disponibles bajo la licencia
  Open Database License (ODbL) 1.0 — https://www.openstreetmap.org/copyright
- Fotografías de referencia (no incluidas en el juego), vía Wikimedia Commons: Ismael Olea (CC BY 4.0);
  Carlosjvives (CC BY-SA 4.0 y CC BY 4.0); María José Sáez Martínez (CC BY-SA 4.0); Feranza (CC BY-SA 4.0).
  Lista completa con enlaces: tools/world/albanchez/raw/photos/commons_1280px*/manifest.json
```

**Notas sobre las atribuciones:**

- **«scne.es».** Es la atribución de productores que fija el SCNE para estos productos (Sistema Cartográfico Nacional), y debe enlazar a https://www.scne.es/. Los productores son estos:
  - MDT05 y MDT25: IGN, FEGA y comunidades autónomas;
  - PNOA 2022: IGN, FEGA, Junta de Andalucía, Junta de Extremadura y CNIG.
- **Datos que falta descargar.** Si más adelante se bajan, se atribuyen así:
  - el LiDAR: «Obra derivada de LiDAR-PNOA-cob3 2022-2025 CC-BY 4.0 scne.es»;
  - el MDT02: «Obra derivada de MDT02-cob2 2015-2021 CC-BY 4.0 scne.es».
- **Generación del MDT25.** No consta qué generación sirve el WCS; se ha supuesto la 1.ª cobertura (`MDT25-cob1 2008-2015`). Si el IGN indicara otra, la fila sería `MDT25-cob2 2015-2021`.
- **OSM.** El mapa del juego es una «obra producida» a partir de OSM. La ODbL pide atribución, pero no obliga a compartir el modelo 3D con la misma licencia; eso solo se aplica si se publica una base de datos derivada.

## 15. Pendiente y por qué

**Necesita a una persona:**

1. **MDS y MDT de 50 cm del CNIG.** La web exige pasar un reCAPTCHA y eso lo tiene que hacer una persona. Enlaces directos y pasos en la sección 5. Darían la altura real de tejados y torre.
2. **Fotos de fachada del Catastro.** Cada edificio las enlaza con `documentLink`, pero sus condiciones de reutilización no están claras y son fachadas de viviendas particulares. No se han bajado.
3. **Textos completos de las licencias.** No se han podido leer de forma automática:
   - el PDF del IGN (`Condiciones_licenciaUso_IGN.pdf`) es una imagen escaneada;
   - el PDF del Catastro (`Licencia.pdf`) tiene una codificación de fuente que no se puede leer.

   Lo de este documento se basa en el `<rights>` de los ATOM del Catastro, en el GetCapabilities del IGN y en la página de reconocimiento del SCNE. Si se quiere certeza jurídica, alguien debería leer los PDF.

**Comprobaciones sobre el terreno o con vecinos** (dudas abiertas):

1. **Street View.** No se sabe hasta dónde llega la cobertura más allá del centro del mapa. Solo puede mirarse a mano, porque no se capturan imágenes de Google.
2. **H10, el recinto circular** junto a Punta de la Era. No se sabe si es un pilón, un estanque, un pozo o una era.
3. **H11, la nave grande con tejado de teja,** no está en el Catastro. No se sabe qué es (¿almacén? ¿almazara?) ni su altura.
4. **El Monumento al Agricultor.** Hay que fijar su posición exacta; la foto 014 no tiene coordenadas.
5. **H12, la fuente de ladrillo con cántaros.** Su posición tiene un margen de ± 10 m.
6. **La torre de la iglesia.** Hay que confirmar que está en la esquina SO y cuánto mide, al igual que la altura de la nave, la del ayuntamiento y la de las casas. Cuando se tenga el MDS LiDAR, se resuelve todo.
7. **El nombre de una calle.** OSM dice «la Parba» y el Catastro «PARRA». *Parva* es la mies tendida en la era, y al lado está la Calle Punta de la Era. Hay que preguntar cuál se usa.
8. **La posición de la Fuente de los Caños.** Wikidata (Q123362136) la sitúa a unos 15 m del centro del mapa, contra lo que dicen OSM y el IAPH (90 m al norte). Se ha usado la posición de OSM y el IAPH.
9. **La generación del MDT25 del WCS.** Se ha supuesto la 1.ª cobertura (sección 14).

**Para el modelado:**

- No hay que reproducir rótulos reales de negocios (el bar de la Cuesta, que en OSM se llama «Capri»), matrículas ni personas de las fotos. Para los comercios, mejor usar nombres inventados.
- Las fotos son CC BY o CC BY-SA. No se usan como texturas: las texturas tienen que ser originales o CC0.

## 16. Scripts y cómo regenerar

**Ubicación y requisitos:**

- Todos los scripts están en `tools/world/albanchez/scripts/`.
- Son Python puro, con PIL y lxml, y no pesan en CPU (se han lanzado con `nice -n 19`).
- Se ejecutan con `python3 -I` y las rutas se pasan como argumentos.
- Los scripts de descarga exigen una carpeta nueva y vacía.

| Script | Qué hace |
|---|---|
| `geo.py` | Convierte lat/lon a UTM 30N (ETRS89, GRS80) y al revés, sin dependencias. Uso: `python3 -I geo.py LAT LON` o `--inv E N` |
| `descargar_osm.sh` | Consulta Overpass y guarda el resultado en una carpeta nueva: `DIR SUR OESTE NORTE ESTE` |
| `osm_resumen.py` | Resume OSM (calles con nombre, puntos de interés, etiquetas) y lo exporta a GeoJSON en EPSG:25830 |
| `catastro_resumen.py` | Lee de forma segura los GML INSPIRE (`--bu`, `--cp` y `--ad` son carpetas) y saca el resumen por radio y los GeoJSON |
| `descargar_mdt_wcs.sh` | Descarga del WCS del IGN el ASC, el GeoTIFF y el DescribeCoverage: `DIR COBERTURA XMIN YMIN XMAX YMAX` |
| `mdt.py` | Lee el ASC (también dentro del MIME multiparte del WCS); da estadísticas y escribe un ASC limpio con su `.prj` |
| `descargar_pnoa_wms.py` | Descarga teselas PNOA por WMS con world files: `DIR XMIN YMIN XMAX YMAX --res 0.25` |
| `commons_listar.py` / `commons_descargar.py` | Listan una categoría de Commons y bajan las miniaturas con `manifest.json`. Respetan la cuota de la API: pausa de 3 s y `Retry-After` |
| `zona_jugable.py` | Analiza calles (ancho, pendiente, plantas, nombre del Catastro), hitos y salidas |
| `ajustar_puntos.py` | Coloca salidas e hitos en el punto de calle libre más cercano |
| `completar_area.py` | Rellena los campos calculados de `area.json`: UTM, lat/lon, cotas, cajas y salidas dentro de edificios |
| `plano_zona.py` | Dibuja el plano de la zona jugable |
| `lidar_alturas.py` | Recorta el MDT y el MDS de 1 m de la REDIAM y localiza las copas de los árboles; con `--tejados`, mide cubiertas si el MDS incluye edificios |

**Regenerar tras editar `area.json`.** Desde `tools/world/albanchez/`:

```sh
python3 -I scripts/completar_area.py area.json --mdt derived/mdt05_1205m.asc --partes derived/catastro_partes.geojson
python3 -I scripts/zona_jugable.py --area area.json --osm raw/osm/overpass_800m/overpass.json \
  --partes derived/catastro_partes.geojson --edificios derived/catastro_edificios.geojson \
  --direcciones derived/catastro_direcciones.geojson --mdt derived/mdt05_1205m.asc \
  --json derived/zona_jugable_analisis.json --md derived/zona_jugable_calles.md
python3 -I scripts/plano_zona.py --area area.json --pnoa-dir raw/pnoa/pnoa_025m_500m \
  --partes derived/catastro_partes.geojson --osm derived/osm_800m.geojson \
  --salida ../../../docs/maps/albanchez/plano_zona_jugable.jpg --lado 290 --px-m 4 --rejilla 25
```

**Volver a generar los derivados** a partir de `raw/`:

```sh
python3 -I scripts/catastro_resumen.py --bu raw/catastro/bu --cp raw/catastro/cp --ad raw/catastro/ad \
  --lat 37.2877922 --lon -2.1807015 --radio 300 --json derived/catastro_resumen_300m.json \
  --geojson-dir derived --geojson-lado 1205
python3 -I scripts/osm_resumen.py raw/osm/overpass_800m/overpass.json --lat 37.2877922 --lon -2.1807015 \
  --geojson derived/osm_800m.geojson
python3 -I scripts/mdt.py raw/mdt/mdt05_wcs_1205m/Elevacion25830_5.asc --lat 37.2877922 --lon -2.1807015 \
  --asc-limpio derived/mdt05_1205m.asc
```

```sh
python3 -I scripts/lidar_alturas.py raw/lidar/572-4128_mdt_cog.tif raw/lidar/572-4128_mds_cog.tif --out derived
```

**Volver a descargar.** Hay que usar siempre una carpeta nueva, por ejemplo `raw/osm/overpass_800m_v2`:

```sh
sh scripts/descargar_osm.sh raw/osm/<nueva> 37.2841248 -2.1852863 37.2913978 -2.1761837
sh scripts/descargar_mdt_wcs.sh raw/mdt/<nueva> Elevacion25830_5 572017.5 4126507.5 573222.5 4127712.5
python3 -I scripts/descargar_pnoa_wms.py raw/pnoa/<nueva> 572370 4126860 572870 4127360 --res 0.25
python3 -I scripts/commons_listar.py raw/photos/<nueva> "Category:Albanchez" --profundidad 2 --lat 37.2877922 --lon -2.1807015
python3 -I scripts/commons_descargar.py raw/photos/commons_listado/listado_commons.json raw/photos/<nueva> --max-mb 30
```

**Siguientes pasos para Blender** (orientativos):

1. Importar `derived/mdt01_600m.asc` como terreno (1 m) y `derived/mdt05_1205m.asc` para el entorno.
2. Extruir `derived/catastro_partes.geojson` según `plantas` (3,2 m por planta) sobre la cota del MDT. Usar `catastro_edificios.geojson` para agrupar por edificio.
3. Comprobar las alturas con las fotos o con el MDS.
4. Usar `osm_800m.geojson` para los ejes y los nombres de las calles.

## 17. Fuentes consultadas

**Datos:**

- **Catastro.**
  - Servicio INSPIRE: https://www.catastro.hacienda.gob.es/webinspire/index.html
  - Licencia: https://www.catastro.hacienda.gob.es/webinspire/documentos/Licencia.pdf
- **IGN.**
  - WCS del MDT: https://servicios.idee.es/wcs-inspire/mdt
  - WMS del PNOA: https://www.ign.es/wms-inspire/pnoa-ma
  - Condiciones de uso: https://www.ign.es/resources/licencia/Condiciones_licenciaUso_IGN.pdf
- **SCNE.**
  - Cómo reconocer los productos: https://www.scne.es/productos_info.html
  - Tabla de productos: https://www.scne.es/tablaProductos.php
- **PNOA-LiDAR.**
  - Productos: https://pnoa.ign.es/web/portal/pnoa-lidar/productos-a-descarga
  - 3.ª cobertura: https://pnoa.ign.es/pnoa-lidar/tercera-cobertura
  - Centro de Descargas del CNIG: https://centrodedescargas.cnig.es/CentroDescargas/lidar-tercera-cobertura
  - REDIAM, cobertura de 2020–2021: https://www.juntadeandalucia.es/medioambiente/portal/boletin-rediam/-/blogs/disponible-la-cobertura-lidar-andalucia-2020-2021
- **OpenStreetMap.**
  - Overpass API: https://overpass-api.de/api/interpreter
  - Licencia: https://www.openstreetmap.org/copyright
- **Wikimedia Commons:** https://commons.wikimedia.org/wiki/Category:Albanchez

**Patrimonio e historia:**

- **IAPH**, Instituto Andaluz del Patrimonio Histórico, datos abiertos de la Junta de Andalucía:
  - iglesia, [1154](https://juntadeandalucia.es/datosabiertos/portal/iaph/dataset/bien/inmueble/1154?format=json);
  - Fuente de los Caños, [1153](https://juntadeandalucia.es/datosabiertos/portal/iaph/dataset/bien/inmueble/1153?format=json);
  - acueducto, [1155](https://juntadeandalucia.es/datosabiertos/portal/iaph/dataset/bien/inmueble/1155?format=json);
  - castillo, [8082](https://juntadeandalucia.es/datosabiertos/portal/iaph/dataset/bien/inmueble/8082?format=json);
  - arquitectura popular: [188541](https://juntadeandalucia.es/datosabiertos/portal/iaph/dataset/bien/inmueble/188541?format=json), [188555](https://juntadeandalucia.es/datosabiertos/portal/iaph/dataset/bien/inmueble/188555?format=json), [188540](https://juntadeandalucia.es/datosabiertos/portal/iaph/dataset/bien/inmueble/188540?format=json) y [188517](https://juntadeandalucia.es/datosabiertos/portal/iaph/dataset/bien/inmueble/188517?format=json).
- **Wikidata:**
  - iglesia, [Q97287090](https://www.wikidata.org/wiki/Q97287090);
  - ayuntamiento, [Q107573090](https://www.wikidata.org/wiki/Q107573090);
  - Fuente de los Caños, [Q123362136](https://www.wikidata.org/wiki/Q123362136).
- **SIMA (IECA):** https://www.juntadeandalucia.es/institutodeestadisticaycartografia/sima/ficha.htm?mun=04004
- **andalucia.com:**
  - https://andalucia.com/node/5254
  - https://www.andalucia.com/province/almeria/albanchez/home.htm
  - https://andalucia.com/province/almeria/albanchez/festivals
- **myalmeria.com:**
  - https://myalmeria.com/es/valle-del-almanzora/info/455-que-visitar/que-ver-en-albanchez
  - https://myalmeria.com/en/blog/80-albanchez-agricultural-tradition
- **Wikipedia:**
  - https://es.wikipedia.org/wiki/Albanchez
  - https://es.wikipedia.org/wiki/Sierra_de_los_Filabres
