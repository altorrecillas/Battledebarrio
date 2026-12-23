// Cómo agarra cada arma la mano de los soldados. GENERADO por tools/characters/blender/hs_agarre.py + agarres_js.py: no editar a mano.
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

export const AGARRES = {
  toro_ar: {
    dcha: { y: [0.25, -0.295, -0.922], n: [-0.952, -0.199, -0.196], p: [0.0133, 0.0022, 0.0348] },
    izda: { y: [0.565, 0.012, -0.825], n: [0.298, 0.932, 0.213], p: [0.0006, 0.0532, -0.2327] },
    cargador: { y: [0.113, 0.421, -0.9], n: [0.989, -0.122, 0.05], p: [-0.019, -0.1139, -0.12] },
    dedos: {
      empuna: { flex: [[-20, 0, 0], [20.7, 40.7, 39], [20.3, 21.4, 28.9], [19.1, 0, 0], [13.4, 0, 0]], abre: [-25, 2.6, -1.2, 0.6, 1.6] },
      gatillo: { flex: [[-1.7, 0, 0], [20.7, 40.7, 39], [20.3, 21.4, 28.9], [19.1, 0, 0], [13.4, 0, 0]], abre: [-25, 2.6, -1.2, 0.6, 1.6] },
      guarda: { flex: [[-15, 38.8, 35.2], [64.7, 36.9, 6.1], [85, 5.1, 9.5], [85, 13.7, 0], [-13.8, 18.1, 0.3]], abre: [-1.5, -1.1, 1, -4.9, -20.8] },
      cargador: { flex: [[-15, 52.2, 51], [0.4, 75.6, 23.1], [13.4, 44.3, 35.9], [35.2, 54.2, 49.3], [-25, 23.4, 65]], abre: [-1.8, 0.2, -0.8, -2.9, -2] },
    },
  },
  chispa_smg: {
    dcha: { y: [0.292, -0.259, -0.921], n: [-0.946, -0.149, -0.26], p: [0.0103, -0.0104, 0.034] },
    izda: { y: [-0.207, -0.157, -0.966], n: [0.961, 0.043, -0.233], p: [-0.0191, 0.0085, -0.2285] },
    cargador: { y: [0.133, 0.415, -0.9], n: [0.98, 0.083, 0.166], p: [-0.0202, -0.0862, -0.0815] },
    dedos: {
      empuna: { flex: [[-16.5, 0, 0], [23.1, 45.5, 39.9], [18, 39.2, 42.3], [48.5, 28.3, 27.8], [13.6, 0, 0]], abre: [-25, 7.7, 2, -0.7, -0.8] },
      gatillo: { flex: [[-3.5, 9.6, 38.2], [23.1, 45.5, 39.9], [18, 39.2, 42.3], [48.5, 28.3, 27.8], [13.6, 0, 0]], abre: [-25, 7.7, 2, -0.7, -0.8] },
      guarda: { flex: [[82, 12, 16], [68.9, 30.7, 36.1], [47.9, 33.9, 40.6], [55.8, 8, 8.2], [-17, 1.1, 2.5]], abre: [-2.2, 0.4, 0, -0.1, -7.6] },
      cargador: { flex: [[22.9, 42.1, 40.5], [33, 64, 34.1], [30.6, 63.1, 23.2], [17.3, 52.6, 26.4], [-16.1, 22.6, 49.3]], abre: [-0.7, 3.1, -0.1, 0.1, -10] },
    },
  },
  trueno_sg: {
    dcha: { y: [0.178, -0.429, -0.885], n: [-0.975, -0.073, -0.165], p: [0.0282, 0.0035, 0.0383] },
    izda: { y: [0.606, 0.017, -0.795], n: [0.296, 0.926, 0.24], p: [0.0042, -0.0259, -0.4146] },
    dedos: {
      empuna: { flex: [[1.8, 0, 0], [36.6, 20.6, 29.3], [40.1, 10.3, 25.6], [39.5, 0, 0], [5.3, 0, 0]], abre: [-12.9, 4.1, -0.1, 1, -0.7] },
      gatillo: { flex: [[9.9, 0, 0], [36.6, 20.6, 29.3], [40.1, 10.3, 25.6], [39.5, 0, 0], [5.3, 0, 0]], abre: [-2.6, 4.1, -0.1, 1, -0.7] },
      guarda: { flex: [[-15, 49.2, 47.4], [65.3, 34, 5.1], [85, 12.2, 0], [88, 102, 64], [-7.5, 1.8, 4.4]], abre: [-2.8, -3.2, -0.4, 0, -13.3] },
    },
  },
  halcon_sr: {
    dcha: { y: [0.239, -0.218, -0.946], n: [-0.957, -0.157, -0.208], p: [0.013, -0.0307, 0.0367] },
    izda: { y: [0.581, 0.019, -0.814], n: [0.215, 0.963, 0.171], p: [0.0034, 0.0271, -0.2759] },
    cargador: { y: [0.124, 0.425, -0.897], n: [0.984, 0.072, 0.152], p: [-0.0121, -0.0951, -0.166] },
    dedos: {
      empuna: { flex: [[-20, 0, 0], [22.9, 50.8, 37.6], [54.5, 59.5, 54.8], [80.9, 16.2, 25.2], [6, 0, 0]], abre: [-25, -0.6, -0.3, 9, -1.2] },
      gatillo: { flex: [[-4.2, 0, 0], [22.9, 50.8, 37.6], [54.5, 59.5, 54.8], [80.9, 16.2, 25.2], [6, 0, 0]], abre: [-25, -0.6, -0.3, 9, -1.2] },
      guarda: { flex: [[-15, 39.5, 38.3], [63.4, 38.4, 35.2], [85, 13.5, 0], [85, 19.5, 2.6], [-0.5, 0, 0]], abre: [-3, -0.4, -1.6, -6, -7.6] },
      cargador: { flex: [[-15, 43.6, 45.9], [85, 32.4, 23.5], [81.5, 102, 24.3], [85, 46.7, 32.8], [-25, 39.3, 46]], abre: [9, -0.1, 0, -0, -9.2] },
    },
  },
  bravo_pistol: {
    dcha: { y: [0.159, -0.106, -0.982], n: [-0.966, -0.189, -0.142], p: [0.0185, -0.0146, 0.0279] },
    izda: { y: [0.065, -0.427, -0.902], n: [0.968, 0.079, -0.098], p: [-0.0298, -0.0363, -0.0179] },
    cargador: { y: [0.097, 0.408, -0.908], n: [0.985, 0.094, 0.13], p: [-0.0193, -0.0501, 0.0143] },
    dedos: {
      empuna: { flex: [[-20, 0, 0], [31.6, 42.1, 37.7], [34, 25.1, 32.4], [31.6, 1.3, 8.5], [15.2, 0, 0]], abre: [-19.7, 3.2, -0.6, -1.7, -1] },
      gatillo: { flex: [[0.1, 0, 0], [31.6, 42.1, 37.7], [34, 25.1, 32.4], [31.6, 1.3, 8.5], [15.2, 0, 0]], abre: [-14.1, 3.2, -0.6, -1.7, -1] },
      guarda: { flex: [[80.1, 0, 0], [76.3, 0.2, 0], [66.7, 5.1, 15.2], [54.2, 0, 7.8], [-21, 0, 0]], abre: [1.8, -0.3, 0.5, -1.7, 0.9] },
      cargador: { flex: [[-3.4, 8.9, 0.5], [35.2, 58.1, 50.4], [55.7, 44.2, 24.5], [76.2, 15.8, 23.2], [-25, 36.5, 31.8]], abre: [-1.9, 1.7, 1.2, -4.6, -8.3] },
    },
  },
};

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
