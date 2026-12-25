#!/bin/bash
# Uniforme y botas de los soldados, de principio a fin. Todo original: patrón, simulación, bolsillos, botas y texturas salen de estos guiones.
#   uniforme.sh sim       simulaciones de tela (Blender solo de motor de Python y geometría; unos 12 min, 3 procesos de un hilo)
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
  # grav: gravedad efectiva; con la tela de verdad (9,81) los pliegues grandes se estiraban y todo el sobrante caía al bajo
  local P="flex=3.2e-5,mem=2.2,grav=4" C="flex=3.2e-5,mem=2.2,grav=5" F="--fin 28 --sub 70"
  local p="--prenda pantalon" c="--prenda camisa"
  # tres a la vez como mucho; primero la malla media (k 2) y de ella la fina (k 4). «honda» y «atras» son el segundo y el tercer juego de arrugas
  ( sim $p --pose pie --k 2 --via sentada --mov 70 --roz 1.3 --fisica $P; sim $p --pose pie --k 4 $F --roz 1.3 --fisica $P
    sim $p --pose honda --k 2 --roz .6 --fisica $P; sim $p --pose honda --k 4 $F --roz .6 --fisica $P; sim $p --pose run1 --k 2 --roz .6 --fisica $P
    sim $c --pose reload1 --k 2 --roz .8 --fisica $C ) &
  ( sim $p --pose sentada --k 2 --roz .6 --fisica $P; sim $p --pose sentada --k 4 $F --roz .6 --fisica $P
    sim $p --pose atras --k 2 --roz .6 --fisica $P; sim $p --pose atras --k 4 $F --roz .6 --fisica $P
    for q in crouch sprint3; do sim $p --pose $q --k 2 --roz .6 --fisica $P; done ) &
  ( sim $c --pose pie --k 2 --via fusil --mov 70 --roz 1.3 --fisica $C; sim $c --pose pie --k 4 $F --roz 1.3 --fisica $C
    for q in fusil honda atras; do sim $c --pose $q --k 2 --roz .8 --fisica $C; sim $c --pose $q --k 4 $F --roz .8 --fisica $C; done
    sim $c --pose sprint3 --k 2 --roz .8 --fisica $C ) &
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
