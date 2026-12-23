#!/usr/bin/env bash
# Descarga de OpenStreetMap vía Overpass API para un bbox (lat/lon).
# Datos © colaboradores de OpenStreetMap, licencia ODbL 1.0.
#
# Uso: descargar_osm.sh DIR_SALIDA_VACIO SUR OESTE NORTE ESTE
#   p. ej. descargar_osm.sh ../raw/osm/overpass_800m 37.2841248 -2.1852863 37.2913978 -2.1761837
#
# Descarga todo lo que hay en el bbox (nodos, vías y relaciones multipolígono) con geometría,
# sin metadatos de usuario (out body, no out meta), y además las relaciones de calle/ruta que
# lo cruzan, solo con etiquetas.
set -euo pipefail
OUT="$1"; S="$2"; W="$3"; N="$4"; E="$5"
UA="BattleDeBarrio-research/1.0"
EP="${OVERPASS_URL:-https://overpass-api.de/api/interpreter}"
mkdir "$OUT"   # falla si ya existe: cada descarga en una carpeta nueva y vacía
Q="[out:json][timeout:90][bbox:${S},${W},${N},${E}];
(
  node;
  way;
  relation[type=multipolygon];
);
out body geom;
(
  relation[type!=multipolygon];
);
out tags;"
printf '%s\n' "$Q" > "$OUT/consulta.overpassql"
curl -sS --fail -A "$UA" --max-time 180 --data-urlencode "data=$Q" -o "$OUT/overpass.json" "$EP"
date -u +"%Y-%m-%dT%H:%M:%SZ" > "$OUT/fecha_descarga.txt"
echo "$EP" >> "$OUT/fecha_descarga.txt"
ls -l "$OUT"
