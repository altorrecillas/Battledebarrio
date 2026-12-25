# a.sh <arma> <accion> <instantes> [opciones de hoja_anim]  → ../../_build/manos/<arma>_<accion>.jpg
A=$(cd "$(dirname "$0")" && pwd); S=$A/../../_build/manos; mkdir -p $S; w=$1; c=$2; t=$3; shift 3
node $A/anim.mjs $w $c $t ${NODE_OPTS_X} --out $S/${w}_$c.json && OMP_NUM_THREADS=1 python3 $A/hoja_anim.py $w $S/${w}_$c.jpg --json $S/${w}_$c.json "$@"
