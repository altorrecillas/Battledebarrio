// Ajustes globales, presets de calidad y mapeo de controles de Battle de Barrio.

import { migra } from './core/Equipo.js';

export const URLP = new URLSearchParams(location.search);

export const QUALITY_PRESETS = {
  low: {
    label: 'Baja',
    renderScale: 0.75,
    maxPixelRatio: 1,
    maxPixels: 1.2e6, // píxeles que se pintan como mucho, sea como sea la pantalla (Engine._applySize)
    shadowMapSize: 1024,
    cascades: 2,
    ao: false,
    ssgi: false,
    traa: false,
    fxaa: true,
    bloom: true,
    localExposure: false,
    godrays: false,
    lensflare: false,
    lensDirt: false, // suciedad de lente sobre el bloom
    motionBlur: false,
    anisotropy: 2,
    texMax: 1024, // lado máximo de las texturas en la gráfica
    decals: 48,
    particles: 0.5,
  },
  medium: {
    label: 'Media',
    renderScale: 1,
    maxPixelRatio: 1,
    maxPixels: 2.1e6, // 1920×1080
    shadowMapSize: 2048,
    cascades: 3,
    ao: true,
    aoScale: 0.5,
    ssgi: false,
    traa: true,
    fxaa: false,
    bloom: true,
    godrays: false,
    lensflare: false,
    lensDirt: false, // suciedad de lente sobre el bloom
    motionBlur: false,
    anisotropy: 4,
    texMax: 2048,
    decals: 96,
    particles: 0.75,
  },
  high: {
    label: 'Alta',
    renderScale: 1,
    maxPixelRatio: 1,
    maxPixels: 3.7e6, // 2560×1440
    shadowMapSize: 2048,
    cascades: 4,
    ao: true,
    aoScale: 1,
    ssgi: false,
    traa: true,
    fxaa: false,
    bloom: true,
    godrays: false,
    lensflare: false,
    lensDirt: true, // suciedad de lente sobre el bloom
    motionBlur: false,
    contact: 1, // sombras de contacto y microsombra del sol: escala de resolución del trazado; false = sin ellas
    ssr: true, // reflejos en pantalla (charcos, cristales, coches, metal), a media resolución
    ssrScale: 0.5,
    probes: 256, // sondas de reflexión locales: lado del cubemap de calle (las salas, 128); false = solo el cielo
    anisotropy: 8,
    decals: 160,
    particles: 1,
  },
  ultra: {
    label: 'Ultra',
    renderScale: 1,
    maxPixelRatio: 1.5,
    maxPixels: 4.7e6, // 2880×1620
    superSample: 1.5, // en 1080p renderiza a 2880×1620 y lo reduce al mostrar (ver Engine._superSampleFactor)
    shadowMapSize: 4096,
    cascades: 4,
    ao: true,
    aoScale: 1,
    ssgi: true,
    traa: true,
    fxaa: false,
    bloom: true,
    godrays: true,
    lensflare: true,
    lensDirt: true, // suciedad de lente sobre el bloom
    motionBlur: false,
    contact: 0.75, // sobre 2880×1620 basta con tres cuartos
    ssr: true,
    ssrScale: 1, // a resolución completa: cristales y charcos nítidos
    ssrQuality: 0.6,
    ssrRefine: true,
    probes: 256,
    anisotropy: 16,
    decals: 256,
    particles: 1,
  },
};

export const KEYMAP = {
  forward: ['KeyW', 'ArrowUp'],
  back: ['KeyS', 'ArrowDown'],
  left: ['KeyA', 'ArrowLeft'],
  right: ['KeyD', 'ArrowRight'],
  jump: ['Space'],
  sprint: ['ShiftLeft', 'ShiftRight'],
  crouch: ['KeyC', 'ControlLeft'],
  fire: ['Mouse0'],
  ads: ['Mouse2'],
  reload: ['KeyR'],
  primary: ['Digit1'],
  secondary: ['Digit2'],
  swap: ['KeyQ'],
  grenade: ['KeyG'],
  melee: ['KeyV'],
  inspect: ['KeyI'],
  interact: ['KeyF'],
  scoreboard: ['Tab'],
  pause: ['Escape', 'KeyP'],
  holdBreath: ['ShiftLeft'],
  fireMode: ['KeyB'],
  streak: ['Digit4', 'KeyN'],
};

// Mando: qué botón hace cada cosa. ponBotones() los deja en KEYMAP, así que ahí está siempre el botón de verdad, con el esquema ya aplicado.
const BOTONES = {
  fire: ['PadRT'], ads: ['PadLT'], jump: ['PadA'], crouch: ['PadB'], reload: ['PadX'], swap: ['PadY'], grenade: ['PadRB'], streak: ['PadLB', 'PadRight'], melee: ['PadRS'],
  sprint: ['PadLS'], holdBreath: ['PadLS'], interact: ['PadX'], fireMode: ['PadUp'], inspect: ['PadDown'], secondary: ['PadLeft'], scoreboard: ['PadView'], pause: ['PadMenu'],
};
const CAMBIOS = {
  tactico: { PadB: 'PadRS', PadRS: 'PadB' },
  gatillos: { PadLB: 'PadLT', PadLT: 'PadLB', PadRB: 'PadRT', PadRT: 'PadRB' },
};

/** Pone en KEYMAP los botones del mando del esquema elegido. Zurdo: la palanca de andar es la derecha, y se corre pulsando esa. */
export function ponBotones({ esquema, zurdo }) {
  const c = CAMBIOS[esquema] || {};
  for (const accion in KEYMAP) {
    const teclas = KEYMAP[accion].filter((k) => !k.startsWith('Pad'));
    for (const b of BOTONES[accion] || []) {
      const d = c[b] || b;
      teclas.push(!zurdo ? d : d === 'PadLS' ? 'PadRS' : d === 'PadRS' ? 'PadLS' : d);
    }
    KEYMAP[accion] = teclas;
  }
}

export const MANDO_BASE = {
  sensX: 1, sensY: 1, // vueltas al mirar: con 1, unos 200° por segundo a los lados y 130 arriba y abajo
  adsSens: 0.8, // apuntando
  zonaIzq: 0.12, zonaDer: 0.1, // zona muerta de cada palanca
  curva: 'progresiva', // 'progresiva' | 'lineal'
  invertirY: false,
  vibracion: 1, // 0..1
  ayuda: 'normal', // ayuda a la puntería: 'normal' | 'suave' | 'no'
  esquema: 'normal', // 'normal' | 'tactico' | 'gatillos'
  zurdo: false,
  correr: 'pulsar', // 'pulsar' | 'mantener' | 'auto'
  apuntar: 'mantener', // 'mantener' | 'alternar'
  asignaciones: {}, // identificador del mando → botones puestos a mano
};
const OPCIONES = { curva: ['progresiva', 'lineal'], ayuda: ['normal', 'suave', 'no'], esquema: ['normal', 'tactico', 'gatillos'], correr: ['pulsar', 'mantener', 'auto'], apuntar: ['mantener', 'alternar'] };
const LIMITES = { sensX: [0.1, 5], sensY: [0.1, 5], adsSens: [0.1, 3], zonaIzq: [0, 0.6], zonaDer: [0, 0.6], vibracion: [0, 1] };

/** Ajustes del mando completos y con sentido, vengan como vengan (guardados antiguos, a medias o estropeados). */
export function completaMando(s) {
  const m = { ...MANDO_BASE, asignaciones: {} };
  if (!s || typeof s !== 'object') return m;
  for (const k in MANDO_BASE) {
    const v = s[k];
    if (OPCIONES[k]) { if (OPCIONES[k].includes(v)) m[k] = v; }
    else if (LIMITES[k]) { if (Number.isFinite(v)) m[k] = Math.min(LIMITES[k][1], Math.max(LIMITES[k][0], v)); }
    else if (typeof v === typeof m[k] && v !== null && !Array.isArray(v)) m[k] = v;
  }
  return m;
}

export const DEFAULT_SETTINGS = {
  quality: 'high', // la que se usa; en automática la pone Equipo.js al arrancar
  autoQuality: true, // la elige el juego según el equipo; false = la eligió el jugador y no se toca
  carga: 'auto', // carga del procesador: 'auto' | 'completa' | 'aliviada' | 'minima' (Carga.js)
  limite: 'auto', // imágenes por segundo como mucho; 0 = sin límite; 'auto' = lo que reparta bien la pantalla y el equipo sostenga (Cadencia.js)
  backend: 'auto', // 'auto' | 'webgpu' | 'webgl'
  fov: 80,
  vmFov: 56,
  sensitivity: 1.0, // multiplicador (base 0.0022 rad/px)
  adsSensitivity: 0.85,
  invertY: false,
  showFps: false,
  motionBlur: false,
  difficulty: 'regular', // 'recluta' | 'regular' | 'veterano'
  volumes: { master: 0.9, sfx: 1.0, music: 0.45, ui: 0.8, ambience: 0.7 },
  mando: MANDO_BASE,
  playerName: 'Tú',
  teamNames: true, // marca y nombre sobre los compañeros a la vista
  map: null, // último mapa elegido en el menú; null = el principal (DEFAULT_MAP en src/world/maps.js)
  mapV: 2, // sube al cambiar de mapa principal: olvida el guardado, que antes se escribía aunque nadie lo eligiera
};

const STORAGE_KEY = 'bdb.settings.v1';
let visto = {}; // los ajustes tal como se cargaron o se guardaron por última vez: solo se escribe lo que haya cambiado desde entonces
let tapado = {}; // lo que había antes de que mandara la dirección (?quality=, ?webgl, ?fov=, ?limite=): eso vale para esta visita y no se guarda
let elegida = false;

/** Lo guardado, puesto al día. Lanza si no se puede leer. */
function guardados() {
  const s = migra(JSON.parse(localStorage.getItem(STORAGE_KEY)) || {});
  if (s.mapV !== DEFAULT_SETTINGS.mapV) { delete s.map; delete s.mapV; }
  return s;
}

export function loadSettings() {
  let s = structuredClone(DEFAULT_SETTINGS);
  try {
    const saved = guardados();
    s = { ...s, ...saved, volumes: { ...s.volumes, ...(saved.volumes || {}) }, mando: completaMando(saved.mando) };
  } catch (e) {
    console.warn('[config] ajustes corruptos, se usan los de por defecto', e);
  }
  // Overrides por URL (desarrollo / capturas)
  tapado = { quality: s.quality, autoQuality: s.autoQuality, backend: s.backend, fov: s.fov, limite: s.limite };
  if (URLP.has('quality') && QUALITY_PRESETS[URLP.get('quality')]) {
    s.quality = URLP.get('quality');
    s.autoQuality = false;
  }
  if (URLP.has('webgl')) s.backend = 'webgl';
  if (URLP.has('webgpu')) s.backend = 'webgpu';
  if (URLP.has('fov')) s.fov = Number(URLP.get('fov')) || s.fov;
  if (URLP.has('limite')) s.limite = URLP.get('limite') === 'auto' ? 'auto' : Math.max(0, Number(URLP.get('limite')) || 0);
  visto = structuredClone(s);
  return s;
}

/** El jugador ha pulsado una calidad en Ajustes: se guarda aunque sea la misma que ya mandaba la dirección. */
export function calidadElegida() { elegida = true; }

/** Guarda lo que haya cambiado en esta página, encima de lo que haya: otra pestaña ha podido guardar lo suyo mientras tanto. */
export function saveSettings(settings) {
  try {
    let hay = {};
    try { hay = guardados(); } catch { /* corruptos: se escriben enteros */ }
    const va = { ...settings, ...tapado, ...hay }, suya = ['quality', 'autoQuality'];
    for (const k in settings) if (!suya.includes(k) && JSON.stringify(settings[k]) !== JSON.stringify(visto[k])) va[k] = settings[k];
    // la calidad va con su marca. En automática la cambia el juego al arrancar, y eso no es una elección
    if (elegida || settings.autoQuality !== visto.autoQuality || (settings.autoQuality === false && settings.quality !== visto.quality)) for (const k of suya) va[k] = settings[k];
    localStorage.setItem(STORAGE_KEY, JSON.stringify(va));
    visto = structuredClone(settings);
    elegida = false;
  } catch (e) {
    /* almacenamiento no disponible */
  }
}

export function getPreset(settings) {
  const base = QUALITY_PRESETS[settings.quality] || QUALITY_PRESETS.high;
  // Depuración: ?fx=-ssgi,-godrays,+motionBlur activa/desactiva efectos sobre el preset
  if (!URLP.has('fx')) return base;
  const p = { ...base };
  for (const tok of URLP.get('fx').split(',')) {
    const t = tok.trim();
    if (!t) continue;
    const on = !t.startsWith('-');
    const key = t.replace(/^[-+]/, '');
    // los ajustes numéricos (p. ej. probes: 128) conservan su valor al activarlos
    p[key] = on ? (typeof base[key] === 'number' && base[key] > 0 ? base[key] : true) : false;
  }
  return p;
}

export const TEAMS = {
  A: { id: 'A', name: 'LOS LOBOS', short: 'LOBOS', color: '#2f6bff', color3: 0x2f6bff },
  B: { id: 'B', name: 'LOS CUERVOS', short: 'CUERVOS', color: '#ff6a2a', color3: 0xff6a2a },
};

export const PLAYER_CONST = {
  height: 1.78,
  crouchHeight: 1.15,
  eyeOffset: 0.13, // desde la parte superior de la cápsula hasta el ojo
  radius: 0.34,
  walkSpeed: 4.6,
  sprintSpeed: 6.8,
  crouchSpeed: 2.4,
  adsSpeed: 2.8,
  slideSpeed: 9.0,
  slideTime: 0.8,
  jumpHeight: 1.1,
  gravity: 24,
  airControl: 0.35,
  groundAccel: 60,
  groundFriction: 10,
  maxHealth: 100,
  regenDelay: 4.0,
  regenRate: 25,
  stepHeight: 0.42,
};
