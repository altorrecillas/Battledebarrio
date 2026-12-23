#!/usr/bin/env bash
# Descarga de un recorte del MDT del IGN por WCS 2.0.1 (servicio abierto, sin condiciones de acceso).
# Servicio: https://servicios.idee.es/wcs-inspire/mdt  (AccessConstraints: "CC BY 4.0 scne.es",
# Fees: "No se aplican condiciones").
#
# Uso: descargar_mdt_wcs.sh DIR_SALIDA_VACIO COBERTURA XMIN YMIN XMAX YMAX
#   COBERTURA: Elevacion25830_5 (MDT05) o Elevacion25830_25 (MDT25), en EPSG:25830.
#   Para no remuestrear, pasa bordes de celda de la rejilla nativa: el MDT05 tiene los
#   centros de celda en múltiplos de 5 m, así que los bordes caen en ...2,5 y ...7,5.
#
# Baja el mismo recorte en ASCII Grid (application/asc, legible sin GDAL) y en GeoTIFF (image/tiff).
set -euo pipefail
OUT="$1"; COV="$2"; X0="$3"; Y0="$4"; X1="$5"; Y1="$6"
UA="BattleDeBarrio-research/1.0"
EP="https://servicios.idee.es/wcs-inspire/mdt"
mkdir "$OUT"   # falla si ya existe: cada descarga en una carpeta nueva y vacía
base="${EP}?service=WCS&version=2.0.1&request=GetCoverage&CoverageId=${COV}&subset=x(${X0},${X1})&subset=y(${Y0},${Y1})"
curl -sS --fail -A "$UA" --max-time 300 -o "$OUT/${COV}.asc" "${base}&format=application/asc"
curl -sS --fail -A "$UA" --max-time 300 -o "$OUT/${COV}.tif" "${base}&format=image/tiff"
curl -sS --fail -A "$UA" --max-time 60 -o "$OUT/DescribeCoverage_${COV}.xml" \
  "${EP}?service=WCS&version=2.0.1&request=DescribeCoverage&CoverageId=${COV}"
{ date -u +"%Y-%m-%dT%H:%M:%SZ"; echo "${base}&format=..."; } > "$OUT/fecha_descarga.txt"
ls -l "$OUT"
