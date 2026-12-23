#!/bin/bash
# Uniforme y botas de los soldados, de principio a fin. Todo original: patrón, simulación, bolsillos, botas y texturas salen de estos guiones.
#   uniforme.sh sim       simulaciones de tela (Blender solo de motor de Python y geometría; unos 4 min con 4 hilos)
#   uniforme.sh prenda    malla del juego, pesos y desplazamientos de flexión → uniforme.glb          (~2 min, sin Blender)
#   uniforme.sh texturas  color A/B, normal, orm → SALIDA                                                (~1,5 min, 3 hilos)
#   uniforme.sh todo
# TURNO: guion de turnos de la gráfica (gpu.sh) si lo hay; con BDB_CPU=1 no la usa.
set -euo pipefail
R=$(cd "$(dirname "$0")/../.." && pwd)
DATOS=${DATOS:-$R/tools/characters/_cache/tela}          # simulaciones y poses.json
SALIDA=${SALIDA:-$R/tools/characters/_cache/uniforme}    # uniforme.glb, uniforme_{A,B,normal,orm}.webp, uniforme.json
B=$R/tools/characters/blender
mkdir -p "$DATOS" "$SALIDA"
blend() { if [ -n "${TURNO:-}" ]; then BDB_CPU=1 bash "$TURNO" blender -t 1 "$@"; else BDB_CPU=1 blender -b --factory-startup -t 1 "$@"; fi; }
sim() { blend -P "$B/hs_tela_sim.py" -- --dir "$DATOS" --paso sim "$@" | grep -E "SIM OK|rror"; }
export OMP_NUM_THREADS=${OMP_NUM_THREADS:-3}

simula() {
  blend -P "$B/hs_tela_sim.py" -- --dir "$DATOS" --paso base | tail -1
  local P="flex=1.6e-5" C="flex=1.3e-5"
  sim --prenda pantalon --pose pie --k 2 --via sentada --mov 70 --roz 1.3 --fisica $P &
  sim --prenda camisa --pose pie --k 2 --via fusil --mov 70 --roz 1.3 --fisica $C &
  sim --prenda camisa --pose fusil --k 2 --roz 0.8 --fisica $C &
  sim --prenda pantalon --pose sentada --k 2 --roz 0.6 --fisica $P & wait
  sim --prenda pantalon --pose pie --k 4 --fin 28 --sub 70 --roz 1.3 --fisica $P &
  sim --prenda camisa --pose pie --k 4 --fin 28 --sub 70 --roz 1.3 --fisica $C &
  sim --prenda camisa --pose fusil --k 4 --fin 28 --sub 70 --roz 0.8 --fisica $C &
  sim --prenda pantalon --pose sentada --k 4 --fin 28 --sub 70 --roz 0.6 --fisica $P & wait
  for p in run1 crouch sprint3; do sim --prenda pantalon --pose $p --k 2 --roz 0.6 --fisica $P & done
  wait
  for p in sprint3 reload1; do sim --prenda camisa --pose $p --k 2 --roz 0.8 --fisica $C & done
  wait
}
prenda() {
  python3 "$B/hs_prenda.py" --dir "$DATOS" --extra pantalon:run1,pantalon:sprint3,pantalon:crouch,camisa:sprint3,camisa:reload1
  python3 "$B/hs_uniforme.py" --dir "$DATOS" --out "$SALIDA/uniforme.glb"
}
texturas() { python3 "$R/tools/characters/tex_uniforme.py" --dir "$DATOS" --out "$SALIDA"; }
case "${1:-}" in
  sim) simula ;; prenda) prenda ;; texturas) texturas ;; todo) simula; prenda; texturas ;;
  *) sed -n 2,8p "$0"; exit 2 ;;
esac
