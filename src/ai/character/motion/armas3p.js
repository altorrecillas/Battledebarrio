// Cómo se coge cada arma en tercera persona. Espacio del arma: origen en la empuñadura, -Z hacia la boca, +X derecha, +Y arriba.
// golpe: retroceso por disparo respecto al fusil [hacia atrás, boca arriba]. Manos en «ejes anatómicos»: y = de la muñeca a los nudillos, n = hacia dónde mira la palma, p = punto de contacto de la palma.
const AGARRE = { y: [0.25, -0.3, -0.92], n: [-0.96, -0.07, -0.24], p: [0.019, -0.008, 0.014] };

export const ARMAS = {
  toro_ar: {
    tipo: 'largo', golpe: [1, 1], culata: [0, 0.05, 0.242], mira: 0.141, dcha: AGARRE,
    izda: { y: [0.34, -0.12, -0.93], n: [0.72, 0.69, 0.1], p: [-0.02, 0.059, -0.232], dedos: 'guarda' },
    cargador: { caja: [-0.02, -0.17, -0.19, 0.02, 0.05, -0.088], mano: [0, -0.105, -0.142], eje: [0, -1, -0.12], fuera: 0.2 },
    cerrojo: [0, 0.1, 0.03],
  },
  chispa_smg: {
    tipo: 'largo', golpe: [0.75, 0.8], culata: [0, 0.05, 0.296], mira: 0.1206, dcha: AGARRE,
    izda: { y: [-0.22, -0.16, -0.96], n: [0.96, 0, -0.24], p: [-0.018, 0.002, -0.218], dedos: 'empuna' },
    cargador: { caja: [-0.02, -0.13, -0.124, 0.02, 0.044, -0.074], mano: [0, -0.085, -0.1], eje: [0, -1, 0], fuera: 0.17 },
    cerrojo: [-0.02, 0.075, -0.12],
  },
  trueno_sg: {
    tipo: 'largo', golpe: [1.5, 2.2], culata: [0, -0.035, 0.248], mira: 0.076, dcha: { y: [0.2, -0.42, -0.88], n: [-0.97, -0.05, -0.2], p: [0.019, -0.012, 0.02] },
    izda: { y: [0.4, -0.05, -0.9], n: [0.5, 0.86, 0.15], p: [-0.013, -0.014, -0.35], dedos: 'guarda' },
    corredera: 0.085, cartucho: [0, -0.02, -0.15],
  },
  halcon_sr: {
    tipo: 'largo', golpe: [1.4, 1.6], culata: [0, 0.055, 0.288], mira: 0.1447, dcha: AGARRE,
    izda: { y: [0.36, -0.1, -0.92], n: [0.55, 0.83, 0.1], p: [-0.015, 0.03, -0.27], dedos: 'guarda' },
    cargador: { caja: [-0.02, -0.032, -0.208, 0.02, 0.038, -0.099], mano: [0, -0.03, -0.152], eje: [0, -1, 0], fuera: 0.15 },
    palanca: [0.06, 0.078, 0.03],
  },
  bravo_pistol: {
    tipo: 'corto', golpe: [0.9, 4], culata: [0, -0.02, 0.36], mira: 0.079, dcha: { y: [0.16, -0.12, -0.98], n: [-0.98, -0.05, -0.16], p: [0.016, -0.012, 0.012] },
    izda: { y: [0.05, -0.42, -0.9], n: [0.97, 0.05, -0.1], p: [-0.036, -0.024, -0.012], dedos: 'guarda' },
    cargador: { caja: [-0.02, -0.08, -0.045, 0.02, -0.055, 0.04], mano: [0, -0.075, 0.008], eje: [0, -1, 0.15], fuera: 0.15 },
    cerrojo: [0, 0.07, 0.03],
  },
};

/**
 * finos: agarres por arma con contacto real de cada dedo (AGARRES de ../manosAgarre.js): { dcha, izda, cargador {y, n, p},
 * dedos: { empuna, gatillo, guarda, cargador: { flex [5][3], abre [5] } } }. Sustituyen a las manos genéricas de aquí.
 */
export function agarre(id, tpl, finos) {
  const F = ARMAS[id] && finos?.[id];
  if (F) return { ...ARMAS[id], dcha: F.dcha, izda: { ...F.izda, dedos: 'guarda' }, manoCargador: F.cargador || null, dedos: F.dedos || null };
  if (ARMAS[id]) return ARMAS[id];
  // arma desconocida: larga estándar con la mano izquierda donde diga el modelo
  const l = tpl?.leftHand;
  return { ...ARMAS.toro_ar, cargador: null, cerrojo: null, izda: { ...ARMAS.toro_ar.izda, p: l ? [l.x, l.y - 0.01, l.z] : ARMAS.toro_ar.izda.p } };
}

// Dedos: [índice, corazón, anular, meñique] × [nudillo, medio, punta] en grados + pulgar [3]
export const DEDOS = {
  empuna: [[26, 34, 16], [56, 66, 34], [60, 68, 36], [60, 66, 34], [6, 18, 22]],
  gatillo: [[34, 46, 22], [56, 66, 34], [60, 68, 36], [60, 66, 34], [6, 18, 22]],
  guarda: [[24, 40, 24], [32, 46, 26], [38, 50, 28], [42, 50, 28], [0, 6, 8]],
  cargador: [[8, 20, 12], [40, 46, 24], [46, 50, 26], [48, 50, 26], [4, 14, 16]],
  abierta: [[8, 14, 8], [8, 14, 8], [10, 16, 9], [12, 18, 10], [0, 4, 4]],
  suelta: [[18, 28, 14], [24, 34, 18], [30, 38, 20], [34, 40, 20], [4, 10, 10]],
  puno: [[74, 86, 46], [78, 90, 48], [78, 90, 48], [76, 88, 46], [16, 34, 34]],
  senala: [[2, 6, 4], [76, 88, 46], [78, 90, 48], [76, 88, 46], [16, 34, 34]],
  granada: [[34, 44, 24], [38, 48, 26], [42, 50, 28], [46, 52, 28], [10, 20, 20]],
};
