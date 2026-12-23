# Miami Platja: fuentes y datos abiertos

Base para construir los tres mapas de **Miami Platja** (Mont-roig del Camp, Tarragona).

- **Fecha de recopilación:** 23-12-2026.
- **Datos:** en `tools/world/miami_platja/raw/` (no se suben al repositorio). Se vuelven a bajar con los guiones de `tools/world/miami_platja/scripts/`.
- **Sistema de referencia:** ETRS89 / UTM huso 31N (EPSG:25831). Alturas ortométricas.
- **Recorte:** E 325200–328400, N 4540200–4543200 (3,2 × 3 km).

![Las tres zonas](tres_zonas.jpg)

## Zonas

| Mapa | Centro (E, N) | Terreno en 320 × 320 m |
|---|---|---|
| 1. Plaça de Tarragona | 326721, 4541890 | 9 a 28 m |
| 2. Cala dels Vienesos y cala vecina | 327455, 4542205 | 0 a 22 m |
| 3. Barri de Jaén | 326002, 4541018 | 22 a 31 m |

## Datos

| Archivo en `raw/` | Qué es | Paso | Fecha | Cobertura de las zonas 1 / 2 / 3 |
|---|---|---|---|---|
| `icgc/mds_litoral_50cm_2025.npz` | superficie: tejados, árboles, coches (LiDAR) | 50 cm | oct-nov 2025 | 100 % / 65 % (el resto es mar) / 100 % |
| `icgc/mdt_litoral_50cm_2025.npz` | terreno sin edificios ni árboles (LiDAR) | 50 cm | oct-nov 2025 | 100 % / 65 % (el resto es mar) / 100 % |
| `icgc/mdt_territorial_50cm_2021.npz` | terreno tierra adentro (LiDAR) | 50 cm | 2021-2023 | 100 % / 69 % / 100 % |
| `icgc/mds_territorial_1m.npz` | superficie de todo el recorte, por correlación de fotos | 1 m | 2025 | 100 % / 100 % / 100 % |
| `icgc/orto/ortofoto_25cm_color_2025_<E>_<N>.jpg` | foto aérea, 12 teselas de 1024 m; el nombre es la esquina suroeste | 25 cm | 2025 | completa |
| `catastro/A.ES.SDGC.{BU,CP,AD}.43093.zip` | edificios con plantas, parcelas y direcciones | vector | 2026 | todo el municipio (6.673 edificios) |
| `horizonte/mdt25_utm.npz` | relieve de la comarca (IGN), para sierras y costa | 25 m | — | 45 × 47 km |
| `horizonte/orto_2m5_<E>_<N>.jpg` | foto aérea general (ICGC), 4 teselas de 8 km | 2,5 m | 2025 | 16 × 16 km |
| `commons/` | 12 fotos, solo para mirar | — | 2009 y 2022 | — |

Formato de los `.npz`: `z` (float32, fila 0 = norte, NaN = sin dato), `x0` e `y0` (esquina noroeste) y `paso` en metros.

- Sobre el mar, `mds_territorial_1m` trae ruido (hasta −12 m y picos de más de 90 m en la zona 2): **no usarlo ahí**.
- No hay datos del fondo marino. La profundidad cercana a la orilla se inventa a partir de la foto aérea.

## Direcciones

- Modelos de elevación: `https://datacloud.icgc.cat/datacloud/<modelo>/tif_unzip/`, recortados por trozos HTTP con `icgc_recorte.py`:
  - `model-superficies-litoral/…/model-superficies-litoral-lidar-50cm-202510-202511.tif`
  - `model-elevacions-terreny-litoral/…/model-elevacions-terreny-litoral-lidar-50cm-202510-202511.tif`
  - `model-elevacions-terreny/…/model-elevacions-terreny-lidar-catalunya-50cm-2021-2023.tif`
- Ortofoto: WMS `https://geoserveis.icgc.cat/servei/catalunya/orto-territorial/wms` (`orto_wms.py`).
- Relieve de la comarca: WCS `https://servicios.idee.es/wcs-inspire/mdt`, cobertura `Elevacion4258_25` (`horizonte.py`, y `horizonte_utm.py` para pasarlo a EPSG:25831).
- Catastro: servicio INSPIRE de la Dirección General del Catastro, municipio 43093.
- Fotos: Wikimedia Commons (`commons_fotos.py`); autoría y licencia de cada una en `raw/commons/licencias.json`.

## Licencias y atribución

| Fuente | Licencia | Texto que hay que mostrar en los créditos |
|---|---|---|
| ICGC | CC BY 4.0 | Institut Cartogràfic i Geològic de Catalunya (ICGC) |
| IGN (relieve de 25 m) | CC BY 4.0 | CC BY 4.0 scne.es |
| Catastro | reutilización con cita | Dirección General del Catastro |
| OpenStreetMap | ODbL 1.0 | © OpenStreetMap contributors |
| Wikimedia Commons | CC BY 3.0 y CC BY-SA 4.0 | solo referencia visual: no se usan como textura ni se publican |

## Reglas para construir

- Street View y las fotos con derechos son solo para mirar: ni se descargan, ni se calcan, ni se usan como textura.
- Rótulos y comercios inventados; sin matrículas, números de portal ni personas reales.
- Ninguna casa particular se copia como retrato: se respeta el volumen y el estilo del lugar, y se inventa el detalle.
