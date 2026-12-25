// Definiciones de armas de Battle de Barrio (datos puros, sin dependencias de three.js).
//
// Unidades: ángulos en GRADOS (se convierten a radianes en WeaponSystem), distancias en metros,
// tiempos en segundos. Las poses del viewmodel están en el espacio de engine.vmCamera
// (origen en el ojo, mirando a -Z, +X derecha, +Y arriba) y describen dónde va el ORIGEN del
// arma (la empuñadura, según docs/assets/WEAPONS.md).
//
// Campos que consume Combat (contrato de docs/ARCHITECTURE.md):
//   id, damage, pellets, pelletSpread (RADIANES), range, falloffStart, falloffEnd, minDamage,
//   headMultiplier, limbMultiplier, penetration
// El resto lo consumen WeaponSystem / Viewmodel / FX / HUD / audio.

const DEG = Math.PI / 180;

/** Patrón de retroceso aprendible: [arriba, derecha] en grados por disparo (los primeros N). */
function pattern(list) {
  return list.map(([v, h]) => [v, h]);
}

export const WEAPONS = {
  // ---------------------------------------------------------------------------------------------
  toro_ar: {
    id: 'toro_ar',
    name: 'TORO-7',
    type: 'Fusil de asalto',
    slot: 'primary',
    class: 'ar',
    model: 'toro_ar',
    icon: 'rifle',
    description: 'Fusil de asalto equilibrado. Retroceso vertical predecible con deriva a la derecha.',

    // --- Daño (Combat) ---
    damage: 28,
    pellets: 1,
    pelletSpread: 0,
    range: 300,
    falloffStart: 30,
    falloffEnd: 60,
    minDamage: 20,
    headMultiplier: 1.6,
    limbMultiplier: 0.8,
    penetration: 0.25,

    // --- Disparo ---
    fireModes: ['auto', 'semi'],
    rpm: 650,
    semiMaxRpm: 650,
    magSize: 30,
    reserve: 120,
    chamber: true, // recarga táctica = cargador + 1

    // --- Dispersión (grados, semiángulo del cono) ---
    spread: {
      hip: 2.3,
      ads: 0.1,
      move: 1.5, // se suma escalado por player.moveSpeed01
      air: 4.0,
      slide: 2.5,
      crouchMul: 0.8,
      perShot: 0.28, // floración por disparo (cadera)
      perShotAds: 0.035,
      max: 5.5,
      recovery: 9.0, // grados/s de recuperación de la floración
      recoveryDelay: 0.07,
    },

    // --- Retroceso ---
    recoil: {
      // Patrón aprendible (grados): sube recto, deriva a la derecha (7-14), vuelve a la izquierda (15-22) y oscila.
      pattern: pattern([
        [0.62, 0.02], [0.58, 0.05], [0.55, 0.06], [0.52, 0.04], [0.50, 0.08], [0.48, 0.12],
        [0.45, 0.16], [0.44, 0.19], [0.42, 0.20], [0.40, 0.18], [0.40, 0.15], [0.38, 0.12],
        [0.38, 0.06], [0.37, 0.00], [0.36, -0.08], [0.36, -0.15], [0.35, -0.20], [0.35, -0.22],
        [0.34, -0.20], [0.34, -0.14], [0.34, -0.06], [0.33, 0.04], [0.33, 0.12], [0.33, 0.16],
        [0.33, 0.12], [0.32, 0.04], [0.32, -0.04], [0.32, -0.10], [0.32, -0.08], [0.32, 0.0],
      ]),
      loopFrom: 20, // después del último elemento, repite desde aquí
      randomV: 0.07,
      randomH: 0.09,
      firstShotMul: 1.15,
      adsMul: 0.78,
      crouchMul: 0.85,
      recovery: 0.72, // fracción del retroceso vertical que se recupera sola al dejar de disparar
      recoveryRate: 9.0, // 1/s (exponencial)
      recoveryDelay: 0.09,
      cameraShake: 0.035,
      // Patada del viewmodel (impulsos sobre muelles)
      kick: { back: 0.026, up: 0.006, pitch: 2.6, yaw: 0.9, roll: 1.6, adsMul: 0.42 },
    },

    // --- ADS ---
    ads: {
      time: 0.22,
      fovMul: 0.8, // FOV del mundo x 0.8 (punto rojo)
      vmFovMul: 0.86, // el viewmodel también se acerca un poco
      sensitivityMul: 0.8,
      moveSpeedMul: 0.6,
      scope: false,
      sight: 'reddot',
      eyeOffset: [0, 0, -0.05], // ajuste fino del nodo ADS respecto a la cámara (m; −Z = arma más lejos)
    },

    // --- Viewmodel ---
    vm: {
      // Encuadre: el arma más cerca y más baja que antes para que la culata quede fuera de plano (su borde
      // superior, 11 cm por encima del origen y 10 cm por detrás, cae bajo el borde del fotograma si
      // y <= -0,53·|z| - 0,056 con el FOV de 56° del viewmodel). Se ven cajón, visor, guardamanos y mano izquierda.
      hip: { pos: [0.118, -0.197, -0.26], rot: [1.2, 5.0, 4.0] },
      sprint: { pos: [0.09, -0.18, -0.27], rot: [10, 24, 30] }, // en alto, cañón arriba-izquierda: la culata no sube a la cámara
      crouch: { pos: [0.104, -0.189, -0.244], rot: [0, 0, -4] }, // mismo desplazamiento relativo que antes
      slide: { pos: [0.08, -0.185, -0.25], rot: [6, 8, -22] },
      inspect: { pos: [0.02, -0.105, -0.265], rot: [8, 52, 28] },
      // recorridos de las piezas del GLB (docs/assets/WEAPONS.md §3) y agarre de la maneta trasera
      parts: { boltTravel: 0.075, chTravel: 0.06, chGrip: [-0.035, 0.0, 0.02] },
      lowAmmoTilt: 0,
      swayLook: 1.0, // inercia al girar la vista
      swayMove: 1.0, // balanceo al moverse
      bob: 1.0,
      breath: 1.0,
      mass: 1.0, // > 1 = muelles más lentos
    },

    // --- Tiempos ---
    drawTime: 0.5,
    holsterTime: 0.28,
    sprintOutTime: 0.2,
    reload: {
      style: 'mag',
      tactical: { time: 2.1, magOut: 0.42, magIn: 1.28, end: 2.1 },
      empty: { time: 2.6, magOut: 0.42, magIn: 1.28, bolt: 2.0, end: 2.6 },
    },

    mobility: 0.95,

    sounds: {
      fire: 'toro_fire',
      tail: 'rifle_tail',
      dry: 'dryfire_rifle',
      magOut: 'ar_mag_out',
      magIn: 'ar_mag_in',
      bolt: 'ar_bolt',
      draw: 'draw_rifle',
      holster: 'holster',
      ads: 'ads_in',
      adsOut: 'ads_out',
      mode: 'firemode',
    },
    fx: { muzzle: 'rifle', tracer: 'standard', tracerEvery: 3, shell: 'rifle', impact: 'bullet', smoke: 0.6 },
  },

  // ---------------------------------------------------------------------------------------------
  chispa_smg: {
    id: 'chispa_smg',
    name: 'CHISPA-9',
    type: 'Subfusil',
    slot: 'primary',
    class: 'smg',
    model: 'chispa_smg',
    icon: 'smg',
    description: 'Subfusil compacto de cadencia alta. Domina el cuerpo a cuerpo, sufre a distancia.',

    damage: 21,
    pellets: 1,
    pelletSpread: 0,
    range: 200,
    falloffStart: 12,
    falloffEnd: 30,
    minDamage: 14,
    headMultiplier: 1.6,
    limbMultiplier: 0.8,
    penetration: 0.1,

    fireModes: ['auto'],
    rpm: 900,
    semiMaxRpm: 900,
    magSize: 32,
    reserve: 160,
    chamber: true,

    spread: {
      hip: 1.8,
      ads: 0.3,
      move: 0.7,
      air: 2.8,
      slide: 1.2,
      crouchMul: 0.85,
      perShot: 0.16,
      perShotAds: 0.03,
      max: 4.2,
      recovery: 11.0,
      recoveryDelay: 0.05,
    },

    recoil: {
      // Zigzag horizontal con subida suave: más vibración que subida.
      pattern: pattern([
        [0.36, 0.05], [0.34, -0.06], [0.32, 0.08], [0.30, -0.04], [0.30, 0.10], [0.28, 0.02],
        [0.28, -0.10], [0.27, -0.12], [0.27, -0.04], [0.26, 0.08], [0.26, 0.14], [0.25, 0.10],
        [0.25, 0.0], [0.24, -0.10], [0.24, -0.14], [0.24, -0.06], [0.23, 0.06], [0.23, 0.12],
        [0.23, 0.08], [0.22, -0.02], [0.22, -0.10], [0.22, -0.08], [0.22, 0.02], [0.22, 0.10],
        [0.21, 0.06], [0.21, -0.04], [0.21, -0.10], [0.21, -0.02], [0.21, 0.06], [0.21, 0.04],
        [0.2, -0.04], [0.2, 0.0],
      ]),
      loopFrom: 16,
      randomV: 0.05,
      randomH: 0.12,
      firstShotMul: 1.0,
      adsMul: 0.8,
      crouchMul: 0.88,
      recovery: 0.7,
      recoveryRate: 10.0,
      recoveryDelay: 0.07,
      cameraShake: 0.022,
      kick: { back: 0.019, up: 0.004, pitch: 1.6, yaw: 1.2, roll: 2.2, adsMul: 0.45 },
    },

    ads: {
      time: 0.16,
      fovMul: 0.86,
      vmFovMul: 0.9,
      sensitivityMul: 0.85,
      moveSpeedMul: 0.7,
      scope: false,
      sight: 'holo',
      eyeOffset: [0, 0, -0.06], // el nodo ADS del GLB ya está 8 cm detrás del visor
    },

    vm: {
      // cadera = pose del render FP de Blender (docs/renders/weapons/chispa_smg_fp.png). Encuadre: el arma más baja
      // que antes para que el tubo de la culata quede fuera de plano (se ven cajón, visor y las dos manos)
      hip: { pos: [0.12, -0.18, -0.27], rot: [1.5, -3.0, 3.0] },
      sprint: { pos: [0.08, -0.15, -0.25], rot: [8, 24, 32] }, // en alto, cañón arriba-izquierda
      crouch: { pos: [0.108, -0.173, -0.256], rot: [0, 0, -4] }, // mismo desplazamiento relativo que antes
      slide: { pos: [0.09, -0.15, -0.25], rot: [6, 8, -22] },
      inspect: { pos: [0.03, -0.11, -0.25], rot: [8, 55, 30] },
      // GLB: cerrojo +Z 4,5 cm; maneta lateral izquierda +Z 9 cm (la mano izquierda la agarra por la izquierda)
      parts: { boltTravel: 0.045, chTravel: 0.09, chGrip: [-0.04, -0.035, 0.0] },
      swayLook: 0.85,
      swayMove: 0.9,
      bob: 0.95,
      breath: 0.9,
      mass: 0.8,
    },

    drawTime: 0.42,
    holsterTime: 0.25,
    sprintOutTime: 0.15,
    reload: {
      style: 'mag',
      tactical: { time: 1.9, magOut: 0.36, magIn: 1.08, end: 1.9 },
      empty: { time: 2.25, magOut: 0.36, magIn: 1.08, bolt: 1.72, end: 2.25 },
    },

    mobility: 1.0,

    sounds: {
      fire: 'chispa_fire',
      tail: 'smg_tail',
      dry: 'dryfire_rifle',
      magOut: 'smg_mag_out',
      magIn: 'smg_mag_in',
      bolt: 'smg_bolt',
      draw: 'draw_rifle',
      holster: 'holster',
      ads: 'ads_in',
      adsOut: 'ads_out',
      mode: 'firemode',
    },
    fx: { muzzle: 'smg', tracer: 'standard', tracerEvery: 3, shell: 'pistol', impact: 'bullet', smoke: 0.45 },
  },

  // ---------------------------------------------------------------------------------------------
  bravo_pistol: {
    id: 'bravo_pistol',
    name: 'BRAVO-45',
    type: 'Pistola',
    slot: 'secondary',
    class: 'pistol',
    model: 'bravo_pistol',
    icon: 'pistol',
    description: 'Pistola semiautomática de calibre grueso. Fiable, rápida de desenfundar.',

    damage: 34,
    pellets: 1,
    pelletSpread: 0,
    range: 150,
    falloffStart: 15,
    falloffEnd: 35,
    minDamage: 22,
    headMultiplier: 1.6,
    limbMultiplier: 0.8,
    penetration: 0.1,

    fireModes: ['semi'],
    rpm: 400,
    semiMaxRpm: 400,
    magSize: 12,
    reserve: 60,
    chamber: true,

    spread: {
      hip: 1.5,
      ads: 0.22,
      move: 0.6,
      air: 2.2,
      slide: 1.0,
      crouchMul: 0.85,
      perShot: 0.55,
      perShotAds: 0.12,
      max: 4.0,
      recovery: 10.0,
      recoveryDelay: 0.05,
    },

    recoil: {
      pattern: pattern([
        [1.05, 0.10], [1.0, -0.12], [0.98, 0.15], [0.95, -0.08], [0.95, 0.12], [0.92, -0.15],
        [0.92, 0.10], [0.9, -0.05], [0.9, 0.12], [0.9, -0.12], [0.9, 0.06], [0.9, -0.04],
      ]),
      loopFrom: 6,
      randomV: 0.12,
      randomH: 0.22,
      firstShotMul: 1.0,
      adsMul: 0.8,
      crouchMul: 0.9,
      recovery: 0.9,
      recoveryRate: 14.0,
      recoveryDelay: 0.05,
      cameraShake: 0.045,
      kick: { back: 0.032, up: 0.012, pitch: 7.5, yaw: 1.2, roll: 2.0, adsMul: 0.5 },
    },

    ads: {
      time: 0.12,
      fovMul: 0.9,
      vmFovMul: 0.92,
      sensitivityMul: 0.9,
      moveSpeedMul: 0.8,
      scope: false,
      sight: 'irons',
      eyeOffset: [0, 0, -0.28], // brazos extendidos: el ojo queda 28 cm por detrás del nodo ADS del GLB
    },

    vm: {
      // cadera = pose del render FP de Blender (docs/renders/weapons/bravo_pistol_fp.png)
      hip: { pos: [0.072, -0.1, -0.225], rot: [3, 8, 3] },
      sprint: { pos: [0.06, -0.1, -0.22], rot: [-25, 20, 55] }, // pistola baja y ladeada (se ven corredera y miras)
      crouch: { pos: [0.064, -0.094, -0.221], rot: [0, 0, -3] },
      slide: { pos: [0.06, -0.105, -0.215], rot: [5, 6, -18] },
      inspect: { pos: [0.04, -0.09, -0.24], rot: [8, 30, 45] },
      // corredera = nodo Bolt (+Z 3 cm); en recarga vacía se suelta con el retén (sin llevar la mano izquierda);
      // en ADS los codos bajan y se abren en V (isósceles): se ve la trasera de la corredera y no el dorso de los guantes
      parts: { boltTravel: 0.03, slideStop: true, adsElbow: { Arm_L: [-0.02, -0.05, 0], Arm_R: [0.03, -0.05, 0] } },
      swayLook: 0.75,
      swayMove: 0.85,
      bob: 0.9,
      breath: 0.85,
      mass: 0.6,
    },

    drawTime: 0.3,
    holsterTime: 0.2,
    sprintOutTime: 0.12,
    reload: {
      style: 'pistol',
      tactical: { time: 1.4, magOut: 0.28, magIn: 0.86, end: 1.4 },
      empty: { time: 1.7, magOut: 0.28, magIn: 0.86, bolt: 1.32, end: 1.7 },
    },

    mobility: 1.0,

    sounds: {
      fire: 'bravo_fire',
      tail: 'pistol_tail',
      dry: 'dryfire_pistol',
      magOut: 'pistol_mag_out',
      magIn: 'pistol_mag_in',
      bolt: 'pistol_slide',
      draw: 'draw_pistol',
      holster: 'holster',
      ads: 'ads_in',
      adsOut: 'ads_out',
    },
    fx: { muzzle: 'pistol', tracer: 'standard', tracerEvery: 3, shell: 'pistol', impact: 'bullet', smoke: 0.4 },
  },

  // ---------------------------------------------------------------------------------------------
  trueno_sg: {
    id: 'trueno_sg',
    name: 'TRUENO-12',
    type: 'Escopeta de corredera',
    slot: 'primary',
    class: 'shotgun',
    model: 'trueno_sg',
    icon: 'shotgun',
    description: 'Escopeta de corredera. Devastadora a quemarropa; recarga cartucho a cartucho.',

    damage: 9,
    pellets: 14,
    pelletSpread: 0.073, // RADIANES (~4,2°): Combat lo usa tal cual; disco de radio tan(θ)
    pelletSpreadAds: 0.056, // ~3,2° apuntando (WeaponSystem pasa este valor a Combat al apuntar)
    range: 60,
    falloffStart: 5,
    falloffEnd: 15,
    minDamage: 5,
    headMultiplier: 1.6,
    limbMultiplier: 0.8,
    penetration: 0,

    fireModes: ['pump'],
    rpm: 70,
    semiMaxRpm: 70,
    magSize: 6,
    reserve: 30,
    chamber: false,

    spread: {
      hip: 0.6, // desviación del centro del patrón
      ads: 0.0,
      move: 0.4,
      air: 1.5,
      slide: 0.6,
      crouchMul: 0.9,
      perShot: 0.0,
      perShotAds: 0.0,
      max: 2.0,
      recovery: 6.0,
      recoveryDelay: 0.1,
    },

    recoil: {
      pattern: pattern([[4.2, 0.4], [4.0, -0.5], [4.1, 0.3], [4.0, -0.3], [4.0, 0.5], [4.0, -0.4]]),
      loopFrom: 0,
      randomV: 0.4,
      randomH: 0.8,
      firstShotMul: 1.0,
      adsMul: 0.85,
      crouchMul: 0.9,
      recovery: 0.85,
      recoveryRate: 7.0,
      recoveryDelay: 0.12,
      cameraShake: 0.16,
      kick: { back: 0.085, up: 0.02, pitch: 11, yaw: 2.0, roll: 4.0, adsMul: 0.6 },
    },

    ads: {
      time: 0.25,
      fovMul: 0.86,
      vmFovMul: 0.9,
      sensitivityMul: 0.85,
      moveSpeedMul: 0.65,
      scope: false,
      sight: 'bead',
      // el nodo ADS del GLB está casi encima de la mano: el ojo va 24 cm más atrás, como al encarar la escopeta
      eyeOffset: [0, 0, -0.19],
    },

    vm: {
      // cadera = pose del render FP de Blender (docs/renders/weapons/trueno_sg_fp.png). Encuadre: 6 cm más baja que
      // antes para que la culata de madera no tape la esquina (queda el pulgar derecho y una cuña de la garganta), y a la
      // distancia a la que el brazo izquierdo llega de verdad a la bomba
      hip: { pos: [0.145, -0.19, -0.265], rot: [2.0, -4.0, 3] },
      sprint: { pos: [0.11, -0.185, -0.285], rot: [10, 20, 30] }, // en alto, cañón arriba-izquierda
      crouch: { pos: [0.131, -0.183, -0.249], rot: [0, 0, -4] }, // mismo desplazamiento relativo que antes
      slide: { pos: [0.1, -0.135, -0.29], rot: [6, 8, -22] },
      inspect: { pos: [0.07, -0.12, -0.27], rot: [4, 40, 16] }, // de lado: cartuchera y marcas del cajón
      // GLB: bomba +Z 8,5 cm con el cerrojo unido; cartucho suelto de la cartuchera (nodo Shell) a la ventana;
      // al cargar, el arma rueda a la derecha para enseñar la ventana a la mano izquierda
      // en ADS el codo izquierdo baja para que el antebrazo entre desde abajo
      parts: {
        pumpTravel: 0.085, boltWithPump: true, inspectK: 0.6,
        shellPose: { rot: [-6, 8, -35], pos: [-0.03, 0.048, 0.01] },
        adsElbow: { Arm_L: [0, -0.12, 0] },
      },
      swayLook: 1.15,
      swayMove: 1.05,
      bob: 1.05,
      breath: 1.0,
      mass: 1.2,
    },

    drawTime: 0.55,
    holsterTime: 0.3,
    sprintOutTime: 0.22,
    pumpTime: 0.62, // ciclo de corredera tras cada disparo
    pumpDelay: 0.12,
    reload: {
      style: 'shells',
      start: 0.38, // abrir / inclinar
      perShell: 0.45,
      shellInsert: 0.28, // instante del cartucho dentro de cada ciclo (entra +1 munición)
      end: 0.36,
      endPump: 0.62, // si estaba vacía, corredera al final
      // instante (dentro de `sgEnd`) en que se emite el sonido de esa corredera: el retroceso de la bomba va de
      // 0,40 a 0,54 s y la grabación empieza con el gesto (docs/requests/audio.md); antes salía a 0,54
      endPumpSfx: 0.4,
    },

    mobility: 0.95,

    sounds: {
      fire: 'trueno_fire',
      tail: 'shotgun_tail',
      dry: 'dryfire_rifle',
      shellIn: 'sg_shell_in',
      pump: 'sg_pump',
      bolt: 'sg_pump',
      draw: 'draw_rifle',
      holster: 'holster',
      ads: 'ads_in',
      adsOut: 'ads_out',
    },
    fx: { muzzle: 'shotgun', tracer: 'pellet', tracerEvery: 1, shell: 'shotgun', impact: 'pellet', smoke: 1.0 },
  },

  // ---------------------------------------------------------------------------------------------
  halcon_sr: {
    id: 'halcon_sr',
    name: 'HALCÓN-338',
    type: 'Fusil de francotirador',
    slot: 'primary',
    class: 'sniper',
    model: 'halcon_sr',
    icon: 'sniper',
    description: 'Francotirador de cerrojo. Un disparo al torso deja al enemigo tocado; a la cabeza, fuera.',

    damage: 110,
    pellets: 1,
    pelletSpread: 0,
    range: 600,
    falloffStart: 1e9, // sin caída
    falloffEnd: 1e9,
    minDamage: 110,
    headMultiplier: 2.0,
    limbMultiplier: 0.8,
    penetration: 0.6,

    fireModes: ['bolt'],
    rpm: 45,
    semiMaxRpm: 45,
    magSize: 5,
    reserve: 25,
    chamber: false,

    spread: {
      hip: 6.0, // sin apuntar es muy impreciso
      ads: 0.0,
      move: 2.5,
      air: 6.0,
      slide: 4.0,
      crouchMul: 0.85,
      perShot: 0.0,
      perShotAds: 0.0,
      max: 8.0,
      recovery: 6.0,
      recoveryDelay: 0.1,
      adsMove: 1.2, // dispersión extra apuntando en movimiento
    },

    recoil: {
      pattern: pattern([[3.4, 0.35]]),
      loopFrom: 0,
      randomV: 0.3,
      randomH: 0.6,
      firstShotMul: 1.0,
      adsMul: 1.0,
      crouchMul: 0.85,
      recovery: 0.92,
      recoveryRate: 5.5,
      recoveryDelay: 0.14,
      cameraShake: 0.14,
      kick: { back: 0.075, up: 0.018, pitch: 9, yaw: 1.6, roll: 3.0, adsMul: 0.5 },
    },

    ads: {
      time: 0.35,
      fovMul: 0.25, // mira de ~4x
      vmFovMul: 0.9,
      sensitivityMul: 0.45,
      moveSpeedMul: 0.5,
      scope: true,
      scopeIn: 0.82, // a partir de este ads (0..1) se muestra la mira
      sight: 'scope',
      sway: 0.55, // grados de balanceo con la mira
      holdBreath: 4.5, // segundos de aguantar la respiración (Shift)
      breathRecover: 3.0,
      eyeOffset: [0, 0, 0.0], // el nodo ADS del GLB ya está 8 cm tras el ocular; a partir de scopeIn manda el overlay
    },

    vm: {
      // cadera = pose del render FP de Blender (docs/renders/weapons/halcon_sr_fp.png). Encuadre: 6,5 cm más bajo que
      // antes y con el cañón 2° arriba para que la culata y la carrillera queden fuera de plano (visor, cajón,
      // guardamanos y mano izquierda a la vista)
      hip: { pos: [0.125, -0.24, -0.28], rot: [2.0, -3.0, 3.5] },
      sprint: { pos: [0.1, -0.2, -0.3], rot: [12, 18, 30] }, // en alto: la culata no sube a la cámara
      crouch: { pos: [0.111, -0.232, -0.264], rot: [0, 0, -4] }, // mismo desplazamiento relativo que antes
      slide: { pos: [0.075, -0.18, -0.27], rot: [6, 8, -22] },
      inspect: { pos: [0.08, -0.14, -0.33], rot: [8, 14, 26] }, // visor de frente y marcas de la culata
      // GLB: cerrojo gira ~65° sobre el eje del ánima y recorre 9,5 cm; la mano derecha va al pomo real casi
      // trasladándose (el puño horneado no gira) y el fusil se aleja y rueda para que la mano no tape la vista
      parts: {
        boltLift: 65, boltTravel: 0.095, inspectK: 0.6,
        // knobGrip = puño cerrado (Arm_R_Bolt) sobre el pomo; knobGripOpen = mano abierta al acercarse
        // boltPose.pos compensa la cadera baja: durante el cerrojo el fusil vuelve a la altura de antes (puño a la vista)
        boltPose: { rot: [-8, 2, 28], pos: [0.0, 0.035, -0.09] }, knobGrip: [0.0166, -0.01, 0.0257], knobGripOpen: [0.035, -0.05, -0.01],
        // con el cerrojo delante: 20° menos de palanca y el puño 14 mm a la derecha y 10 mm abajo (libra el ocular)
        boltClear: { lift: 20, hand: [0.014, -0.01] },
        Arm_R: { follow: 0.6, anchor: 0.4 },
      },
      swayLook: 1.3,
      swayMove: 1.1,
      bob: 1.05,
      breath: 1.1,
      mass: 1.35,
    },

    drawTime: 0.65,
    holsterTime: 0.32,
    sprintOutTime: 0.3,
    boltTime: 1.05, // ciclo de cerrojo tras cada disparo
    boltDelay: 0.22,
    reload: {
      style: 'boltmag',
      // boltClose = instante en que se EMITE el cierre (`weapon:reload` stage 'bolt', sub 'boltClose'): es cuando
      // empieza el empuje del cerrojo, 0,18 s antes de que la manivela baje, que es donde arranca la grabación
      // (docs/requests/audio.md). boltSeat = manivela abajo: la referencia de la animación
      // (Viewmodel._animBoltMag), que no se ha movido.
      tactical: { time: 3.0, bolt: 0.35, magOut: 0.95, magIn: 1.76, boltClose: 2.27, boltSeat: 2.45, end: 3.0 },
      empty: { time: 3.0, bolt: 0.35, magOut: 0.95, magIn: 1.76, boltClose: 2.27, boltSeat: 2.45, end: 3.0 },
    },

    mobility: 0.88,

    sounds: {
      fire: 'halcon_fire',
      tail: 'sniper_tail',
      dry: 'dryfire_rifle',
      magOut: 'sr_mag_out',
      magIn: 'sr_mag_in',
      bolt: 'sr_bolt',
      draw: 'draw_rifle',
      holster: 'holster',
      ads: 'scope_in',
      adsOut: 'ads_out',
      breath: 'hold_breath',
    },
    fx: { muzzle: 'sniper', tracer: 'sniper', tracerEvery: 1, shell: 'sniper', impact: 'heavy', smoke: 1.2 },
  },
};

// --- Equipamiento ----------------------------------------------------------------------------------

export const FRAG = {
  id: 'frag',
  name: 'GRANADA FRAG',
  type: 'Granada de fragmentación',
  count: 2,
  fuse: 3.5, // s desde que se quita la anilla (se puede "cocinar")
  pinTime: 0.28, // animación de quitar la anilla
  pinPullAt: 0.14, // s dentro de pinTime: el pasador sale de los tetones (evento grenade:pin, sonido)
  throwTime: 0.32, // brazo hacia delante hasta que sale
  recoverTime: 0.45, // vuelta al arma
  throwSpeed: 17.5, // m/s
  throwUp: 0.16, // componente extra hacia arriba (rad)
  underhandSpeed: 9.0,
  gravity: 16.0, // m/s^2 (algo más alta que la real, sensación arcade)
  radius: 0.045,
  restitution: 0.38,
  friction: 0.55,
  // Explosión (Combat.explode)
  blastRadius: 7.5,
  maxDamage: 150,
  innerRadius: 2.2, // letal (lo usa Combat si lo soporta)
  sounds: { pin: 'grenade_pin', throw: 'grenade_throw', bounce: 'grenade_bounce', explode: 'explosion_frag' },
  fx: { explosion: 'frag' },
  // viewmodel de frag.glb (PIÑA-5): origen en la palma derecha, granada vertical; cadera de WEAPONS.md §4
  vm: { hip: { pos: [0.13, -0.1, -0.28], rot: [12, 0, 0] } },
};

export const KNIFE = {
  id: 'knife',
  name: 'CUCHILLO',
  type: 'Cuerpo a cuerpo',
  damage: 100,
  pellets: 1,
  pelletSpread: 0,
  range: 2.1,
  lunge: 2.6, // alcance máximo con estocada
  falloffStart: 1e9,
  falloffEnd: 1e9,
  minDamage: 100,
  headMultiplier: 1,
  limbMultiplier: 1,
  penetration: 0,
  time: 0.62, // duración total del ataque
  hitTime: 0.17, // instante del golpe
  cooldown: 0.15,
  sounds: { swing: 'knife_swing', hit: 'knife_hit', hitWorld: 'knife_hit_world' },
  // viewmodel de knife.glb (COLMILLO): origen en la palma derecha, hoja ya en pose de guardia; cadera de WEAPONS.md §4
  vm: { hip: { pos: [0.115, -0.11, -0.24], rot: [0, 0, 0] } },
};

// --- Utilidades -----------------------------------------------------------------------------------

export const PRIMARY_IDS = ['toro_ar', 'chispa_smg', 'trueno_sg', 'halcon_sr'];
export const SECONDARY_IDS = ['bravo_pistol'];
export const DEFAULT_LOADOUT = { primary: 'toro_ar', secondary: 'bravo_pistol', grenades: 2 };

export function getWeaponDef(id) {
  if (id === 'frag') return FRAG;
  if (id === 'knife') return KNIFE;
  return WEAPONS[id] || null;
}

/** Nombre visible de cualquier arma o equipo (para el feed de bajas, etc.). */
export function weaponDisplayName(id) {
  if (!id) return '';
  if (id === 'frag' || id === 'grenade') return FRAG.name;
  if (id === 'knife' || id === 'melee') return KNIFE.name;
  if (id === 'explosion') return 'EXPLOSIÓN';
  if (id === 'fall') return 'CAÍDA';
  const d = WEAPONS[id];
  return d ? d.name : String(id).toUpperCase();
}

/** Intervalo mínimo entre disparos (s). */
export function fireInterval(def) {
  return 60 / Math.max(1, def.rpm);
}

/** Muestra de retroceso [arriba, derecha] en grados para el disparo n (0 = primero), sin aleatoriedad. */
export function recoilPatternAt(def, n) {
  const p = def.recoil.pattern;
  if (n < p.length) return p[n];
  const from = Math.min(def.recoil.loopFrom || 0, p.length - 1);
  const span = p.length - from;
  return p[from + ((n - p.length) % span)];
}

/**
 * Estadísticas normalizadas (0..1) para la UI de armamento.
 * Devuelve { damage, fireRate, range, accuracy, mobility, control }.
 */
export function weaponStats(def) {
  const dps = def.damage * def.pellets * (def.rpm / 60);
  const clamp = (v) => Math.max(0.04, Math.min(1, v));
  const recoilAvg = def.recoil.pattern.reduce((a, [v, h]) => a + v + Math.abs(h) * 0.7, 0) / def.recoil.pattern.length;
  return {
    damage: clamp((def.damage * Math.min(def.pellets, 6)) / 110),
    fireRate: clamp(def.rpm / 900),
    range: clamp((def.falloffEnd > 1e6 ? 140 : def.falloffEnd + def.falloffStart * 0.5) / 140),
    accuracy: clamp(1 - def.spread.hip / 7),
    mobility: clamp((def.mobility - 0.8) / 0.2 * 0.7 + (1 - def.ads.time / 0.4) * 0.3),
    control: clamp(1 - recoilAvg / 4.5),
    dps,
  };
}

export const DEG2RAD = DEG;
