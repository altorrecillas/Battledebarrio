// Niveles de dificultad de los bots (DEFAULT_SETTINGS.difficulty).
// Ángulos en grados, tiempos en segundos, distancias en metros.

/** Velocidades de una persona cargada con equipo (m/s). Son las mismas en todas las dificultades. */
export const MARCHA = { andar: 1.4, alerta: 2, agachado: 1.5, trote: 3.2, carrera: 5.2, esprint: 6.3 };

export const DIFFICULTIES = {
  recluta: {
    id: 'recluta',
    reaction: [0.5, 0.6], // retardo desde que ve a alguien hasta que empieza a disparar
    aimErrorDeg: 6.5, // error inicial
    aimErrorMinDeg: 1.7, // error tras seguir al objetivo un rato
    trackTime: 1.7, // constante de tiempo con la que el error se reduce
    moveErrorDeg: 3.0, // error extra por velocidad lateral del objetivo (por 5 m/s)
    turnRate: 3.4, // rad/s máximos de giro de la mira
    headChance: 0.04,
    spreadMul: 1.3,
    recoilComp: 0.35, // fracción del retroceso que compensa
    burstMul: 0.7,
    pauseMul: 1.5,
    fov: 105,
    viewDist: 70,
    detectMul: 0.7, // velocidad a la que detecta objetivos lejanos
    hearingMul: 0.7,
    grenadeChance: 0.12,
    coverSkill: 0.45,
    strafeSkill: 0.45,
    flankChance: 0.1,
    crouchChance: 0.15,
    strafeSpeed: 1.7,
    damageTakenMul: 1.0,
  },
  regular: {
    id: 'regular',
    reaction: [0.35, 0.45],
    aimErrorDeg: 4.6,
    aimErrorMinDeg: 0.95,
    trackTime: 1.15,
    moveErrorDeg: 2.0,
    turnRate: 4.8,
    headChance: 0.1,
    spreadMul: 1.12,
    recoilComp: 0.6,
    burstMul: 1.0,
    pauseMul: 1.0,
    fov: 120,
    viewDist: 100,
    detectMul: 1.0,
    hearingMul: 1.0,
    grenadeChance: 0.25,
    coverSkill: 0.7,
    strafeSkill: 0.7,
    flankChance: 0.25,
    crouchChance: 0.25,
    strafeSpeed: 2.1,
    damageTakenMul: 1.0,
  },
  veterano: {
    id: 'veterano',
    reaction: [0.25, 0.32],
    aimErrorDeg: 3.2,
    aimErrorMinDeg: 0.45,
    trackTime: 0.7,
    moveErrorDeg: 1.2,
    turnRate: 6.8,
    headChance: 0.22,
    spreadMul: 1.0,
    recoilComp: 0.85,
    burstMul: 1.25,
    pauseMul: 0.75,
    fov: 130,
    viewDist: 140,
    detectMul: 1.4,
    hearingMul: 1.3,
    grenadeChance: 0.4,
    coverSkill: 0.95,
    strafeSkill: 0.95,
    flankChance: 0.4,
    crouchChance: 0.35,
    strafeSpeed: 2.5,
    damageTakenMul: 1.0,
  },
};

const ALIASES = {
  easy: 'recluta', facil: 'recluta', 'fácil': 'recluta', recruit: 'recluta', recluta: 'recluta',
  normal: 'regular', medium: 'regular', medio: 'regular', regular: 'regular',
  hard: 'veterano', dificil: 'veterano', 'difícil': 'veterano', veteran: 'veterano', veterano: 'veterano',
};

export function getDifficulty(key) {
  const k = ALIASES[String(key || 'regular').toLowerCase()] || 'regular';
  return DIFFICULTIES[k];
}
