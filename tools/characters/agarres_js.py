#!/usr/bin/env python3
"""agarres.json (blender/hs_agarre.py) → src/ai/character/manosAgarre.js.   python3 -I tools/characters/agarres_js.py DIR/agarres.json destino.js"""
import json, os, sys

R = json.load(open(sys.argv[1]))
out = sys.argv[2]
v = lambda a: '[' + ', '.join(f'{x:g}' for x in a) + ']'
L = ['''// Cómo agarra cada arma la mano de los soldados. GENERADO por tools/characters/blender/hs_agarre.py + agarres_js.py: no editar a mano.
//
// Mismo formato que motion/armas3p.js: espacio del arma (origen en la empuñadura, -Z hacia la boca, +X derecha, +Y arriba);
// y = de la muñeca a los nudillos, n = hacia dónde mira la palma, p = punto de contacto de la palma (metros).
// dedos: flex [índice, corazón, anular, meñique, pulgar] × [nudillo, medio, punta] en grados alrededor de X local del hueso y
// abre [5] en grados alrededor de Z local del primer hueso de cada dedo. Reposo del hueso · giroZ(abre) · giroX(flex).
//   empuna    mano derecha con el índice estirado sobre el armazón, fuera del guardamonte
//   gatillo   mano derecha con la yema del índice en el gatillo
//   guarda    mano izquierda en el guardamanos (en la pistola, sobre la derecha)
//   cargador  mano izquierda en el cargador (colocación en `cargador`)
import * as THREE from 'three/webgpu';

export const AGARRES = {''']
for k, a in R.items():
    L.append(f'  {k}: {{')
    for s in ('dcha', 'izda', 'cargador'):
        if s in a:
            L.append(f"    {s}: {{ y: {v(a[s]['y'])}, n: {v(a[s]['n'])}, p: {v(a[s]['p'])} }},")
    L.append('    dedos: {')
    for n, d in a['dedos'].items():
        L.append(f"      {n}: {{ flex: [{', '.join(v(f) for f in d['flex'])}], abre: {v(d['abre'])} }},")
    L.append('    },\n  },')
L.append('''};

const DEDOS = ['index', 'middle', 'ring', 'pinky', 'thumb'];
const X = new THREE.Vector3(1, 0, 0), Z = new THREE.Vector3(0, 0, 1), G = Math.PI / 180;
const _x = new THREE.Quaternion(), _z = new THREE.Quaternion();

/** Falanges de una mano con su reposo (crear con el esqueleto en reposo). lado: 'l' | 'r'. */
export function falanges(bones, lado) {
  return DEDOS.map((d) => [1, 2, 3].map((k) => { const o = bones[`${d}_0${k}_${lado}`]; return o ? { o, q: o.quaternion.clone() } : null; }));
}

/** Pone los dedos: mezcla k (0..1) entre dos poses { flex, abre }; b puede faltar. */
export function ponDedos(fal, a, b = null, k = 0) {
  const u = b ? 1 - k : 1;
  for (let i = 0; i < 5; i++) for (let j = 0; j < 3; j++) {
    const f = fal[i][j];
    if (!f) continue;
    const fx = a.flex[i][j] * u + (b ? b.flex[i][j] * k : 0);
    f.o.quaternion.copy(f.q);
    if (j === 0) f.o.quaternion.multiply(_z.setFromAxisAngle(Z, (a.abre[i] * u + (b ? b.abre[i] * k : 0)) * G));
    f.o.quaternion.multiply(_x.setFromAxisAngle(X, fx * G));
  }
}
''')
open(out + '.tmp~', 'w').write('\n'.join(L))
os.replace(out + '.tmp~', out)
print(out)
