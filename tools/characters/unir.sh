#!/usr/bin/env bash
# Monta el soldado completo a partir de las piezas ya hechas y lo deja en tools/characters/_cache/salida; con --publica, además lo pone en el juego.
#
#   bash tools/characters/unir.sh [--cine] [--publica]
#
#   --cine      vuelve a ceñir brazaletes y rodilleras a la tela (si han cambiado los pesos del uniforme)
#   --publica   copia el resultado a public/assets/characters. Primero todo con nombre temporal y luego se renombra de golpe, para que la web no
#               se pueda llevar un soldado a medias
#
# Piezas (cada una con su guion, docs/assets/CHARACTERS.md, «Cómo reconstruir»), en tools/characters/_cache:
#   equipo/base/geo3.blend, equipo/obra/{equipo.blend,equipo.json,tex}   cuerpo vestido + equipo táctico (hs_equipo.py, hs_equipo_texturas.py)
#   uniforme/*.webp, uniforme/uniforme.json                              tela (tex_uniforme.py)
#   cabezas/tex/*.webp                                                   caras, ojos y pelo (tex_caras.py)
#   base8.bdm                                                            capturas de movimiento (motion/construye_base.py)
# BLENDER: orden con la que se llama a Blender (por defecto, «blender -b --factory-startup»).
set -euo pipefail
cd "$(dirname "$(readlink -f "$0")")"
C=$PWD/_cache; S=$C/salida; D=$(readlink -f ../../public/assets/characters)
BL=${BLENDER:-blender -b --factory-startup}
BASE=$C/equipo/base/geo3.blend
cine=0; publica=0
for a in "$@"; do case $a in --cine) cine=1 ;; --publica) publica=1 ;; *) echo "opción desconocida: $a" >&2; exit 2 ;; esac; done

T=$(mktemp -d "$C/salida.XXXX"); trap 'rm -rf "$T"' EXIT
mkdir -p "$T/tex"
[ $cine = 1 ] && $BL -P blender/hs_equipo_cenir.py -- --trabajo "$C/equipo/obra" --cuerpo "$BASE"
$BL -P blender/hs_unir.py -- --salida "$T" --base "$BASE" --equipo "$C/equipo/obra"
python3 compacta_glb.py "$T/soldado_crudo.glb" "$T/soldado.glb"; rm "$T/soldado_crudo.glb"
cp "$C/base8.bdm" "$T/movimiento.bdm"
cp "$C/uniforme/uniforme_A.webp" "$C/uniforme/uniforme_B.webp" "$T/tex/"
cp "$C/cabezas/tex/cabezas_color.webp" "$T/tex/cabezas.webp"
for k in A_color:A B_color:B normal:normal orm:orm; do cp "$C/equipo/obra/tex/gear_${k%%:*}.webp" "$T/tex/equipo_${k##*:}.webp"; done
# normal y ORM del cuerpo: [uniforme | cabezas] en una imagen, para no pasar de 16 texturas por sombreador
for k in normal orm; do python3 tex_uniforme.py --une "$C/uniforme/uniforme_$k.webp" "$C/cabezas/tex/cabezas_$k.webp" "$T/tex/cuerpo_$k.webp"; done
python3 -c "import json,sys; d=json.load(open(sys.argv[1])); assert d['version'] == 3 and len(d['variantes']) == 6" "$T/soldado.json"

mkdir -p "$S/tex"
for f in $(cd "$T" && find . -type f); do mv -f "$T/$f" "$S/$f"; done
echo "montado en $S"
if [ $publica = 1 ]; then
  F=$(cd "$S" && find . -type f)
  for f in $F; do cp "$S/$f" "$D/$f.tmp~"; cmp "$S/$f" "$D/$f.tmp~"; done
  for f in $F; do mv -f "$D/$f.tmp~" "$D/$f"; done
  echo "publicado en $D"
fi
