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
    dcha: { y: [0.077, 0.316, -0.946], n: [-0.994, 0.094, -0.05], p: [0.0204, -0.0092, 0.0141] },
    izda: { y: [0.642, -0.003, -0.767], n: [0.047, 0.998, 0.036], p: [0.0052, 0.0459, -0.275] },
    cargador: { y: [0.309, -0.132, -0.942], n: [0.939, 0.199, 0.281], p: [-0.0198, -0.1184, -0.1502] },
    dedos: {
      empuna: { flex: [[-3.5, -5.6, -4.3], [31.3, 54.4, 24.2], [39.2, 48.3, 23.5], [43.2, 27.7, 30], [35.6, 19.6, 41.7]], abre: [9.9, 5.5, -3.6, 4, -28.2] },
      gatillo: { flex: [[7.3, -4.4, -4.7], [31.3, 54.4, 24.2], [39.2, 48.3, 23.5], [43.2, 27.7, 30], [35.6, 19.6, 41.7]], abre: [17.5, 5.5, -3.6, 4, -28.2] },
      guarda: { flex: [[15, 42.7, 36.8], [31, 58.7, 40.4], [44.8, 50.1, 40.7], [53.5, 49.9, 25.6], [-12.1, 10.2, 14]], abre: [-14.2, 3.5, -0, 2.1, -14.1] },
      cargador: { flex: [[50.7, 43.6, 16.3], [36.7, 67.6, 30.4], [30.3, 62.2, 41.8], [42.3, 44.5, 39.9], [-16.2, 20.7, 40.1]], abre: [1.5, 3, 0.8, -0.1, -10.9] },
    },
  },
  chispa_smg: {
    dcha: { y: [0.174, 0.266, -0.948], n: [-0.982, 0.114, -0.149], p: [0.0167, -0.0232, 0.0199] },
    izda: { y: [0.506, 0.25, -0.826], n: [0.858, -0.045, 0.512], p: [-0.0231, 0.0001, -0.2306] },
    cargador: { y: [0.384, 0.098, -0.918], n: [0.923, -0.051, 0.381], p: [-0.0225, -0.0904, -0.0909] },
    dedos: {
      empuna: { flex: [[-1.6, -4.3, -3.2], [32.5, 55.9, 23.9], [38.4, 50.5, 24.9], [41.3, 29.7, 31], [30.4, 25.4, 35.7]], abre: [-4.2, 2.4, -4.6, 3.4, -19.3] },
      gatillo: { flex: [[12.4, 8.8, 19.8], [32.5, 55.9, 23.9], [38.4, 50.5, 24.9], [41.3, 29.7, 31], [30.4, 25.4, 35.7]], abre: [0.8, 2.4, -4.6, 3.4, -19.3] },
      guarda: { flex: [[41.9, 44.7, 20.1], [40.3, 60.7, 23.5], [38.5, 44.7, 38.5], [40.7, 33.6, 36], [26.3, 19.9, 41.2]], abre: [-2.5, -2.8, 2.5, 0.3, 11.2] },
      cargador: { flex: [[45.4, 42.9, 31.8], [36.3, 64, 26.4], [28.4, 51, 43.9], [39.7, 45.1, 37.5], [1.5, 11.7, 25]], abre: [0.3, -1.2, -1, 4.1, 9.9] },
    },
  },
  trueno_sg: {
    dcha: { y: [-0.205, -0.04, -0.978], n: [-0.93, 0.32, 0.182], p: [0.0251, -0.012, 0.0214] },
    izda: { y: [0.589, -0.005, -0.808], n: [-0.016, 1, -0.018], p: [0.0077, -0.017, -0.3944] },
    dedos: {
      empuna: { flex: [[-16.9, -6, -4.3], [20.8, 59.1, 34.3], [28.4, 56.9, 29], [36.9, 36.3, 33.1], [-0.4, 11.4, 14.4]], abre: [14.6, 6.9, -4.7, 2.5, 29.1] },
      gatillo: { flex: [[-6.5, -5.4, -3.8], [20.8, 59.1, 34.3], [28.4, 56.9, 29], [36.9, 36.3, 33.1], [-0.4, 11.4, 14.4]], abre: [28.5, 6.9, -4.7, 2.5, 29.1] },
      guarda: { flex: [[8.8, 43.6, 37.6], [25.8, 69.9, 36.1], [43.1, 58.2, 46.4], [55.2, 57.4, 28.5], [-10.9, 10.6, 13.7]], abre: [-16.9, 5.6, -3.2, -4.7, -14.7] },
    },
  },
  halcon_sr: {
    dcha: { y: [0.131, 0.229, -0.965], n: [-0.99, 0.083, -0.114], p: [0.0165, -0.0321, 0.0199] },
    izda: { y: [0.633, 0.039, -0.773], n: [-0.075, 0.997, -0.011], p: [0.0092, 0.0326, -0.2959] },
    cargador: { y: [0.753, -0.426, -0.501], n: [0.59, 0.775, 0.228], p: [-0.0306, -0.0289, -0.1311] },
    dedos: {
      empuna: { flex: [[-7.9, -5.5, -4], [33.8, 58.1, 26.9], [38.1, 51.2, 31.5], [48.1, 33.5, 33.3], [30.8, 30.4, 28.3]], abre: [-6.2, 2.4, -0.6, 0.4, -22.6] },
      gatillo: { flex: [[10.5, -4.2, -3], [33.8, 58.1, 26.9], [38.1, 51.2, 31.5], [48.1, 33.5, 33.3], [30.8, 30.4, 28.3]], abre: [1.2, 2.4, -0.6, 0.4, -22.6] },
      guarda: { flex: [[16.7, 46.7, 27.9], [33, 58.9, 32.6], [46.6, 47.3, 31.5], [55.8, 47, 23.3], [-12.8, 10.6, 14.2]], abre: [-13.9, 3.8, 1.2, -0.9, -15.9] },
      cargador: { flex: [[9.5, 50, 35.3], [23.2, 63.6, 28.7], [33.4, 44.1, 36.9], [46.2, 31.1, 30.3], [39.4, 51.9, 49.4]], abre: [-12, 4, 5.1, 0.5, 28] },
    },
  },
  bravo_pistol: {
    dcha: { y: [0.17, 0.273, -0.947], n: [-0.979, -0.064, -0.194], p: [0.0179, -0.0049, 0.0132] },
    izda: { y: [0.41, 0.289, -0.865], n: [0.779, 0.382, 0.497], p: [-0.0207, -0.0259, -0.034] },
    cargador: { y: [0.638, 0.103, -0.763], n: [0.665, 0.426, 0.614], p: [-0.0241, -0.0517, 0.0016] },
    dedos: {
      empuna: { flex: [[-3.4, 0.1, 8.6], [34.6, 51.8, 20.6], [43, 42.1, 20], [46.5, 20.4, 23.7], [15.7, 8.6, 11.9]], abre: [12.9, 2.2, -4.5, 4.4, -4.8] },
      gatillo: { flex: [[15.4, -1.6, 6.1], [34.6, 51.8, 20.6], [43, 42.1, 20], [46.5, 20.4, 23.7], [15.7, 8.6, 11.9]], abre: [25.7, 2.2, -4.5, 4.4, -4.8] },
      guarda: { flex: [[50.3, 11.9, 12.8], [48.5, 20.4, 17.9], [52, 18.7, 16.6], [50.4, 21.1, 9.4], [-1, 9.1, 13.6]], abre: [0.9, 1.6, 6, -2.5, -30.3] },
      cargador: { flex: [[35.9, 34.7, 28.6], [38.9, 55, 24.1], [47, 40.7, 35.9], [49.3, 43, 23.7], [19, 11.8, 15]], abre: [-6.8, 3.3, 2.1, 1.3, 29] },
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
