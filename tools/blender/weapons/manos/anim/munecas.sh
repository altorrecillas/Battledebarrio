# munecas.sh [armas] : giro de cada mano sobre el arma y ángulo de las muñecas en cadera, apuntando, corriendo e inspección
cd "$(dirname "$0")"; mkdir -p ../../_build/manos
for w in ${*:-toro_ar halcon_sr trueno_sg chispa_smg bravo_pistol}; do for a in hip:0 ads:0 sprint:0 inspect:1.2,2.2; do [ -n "$SOLO" ] && [ "${a%:*}" != "$SOLO" ] && continue; node anim.mjs $w ${a%:*} ${a#*:} --out ../../_build/manos/z.json; python3 muneca.py $w ${a%:*} ../../_build/manos/z.json; done; done
