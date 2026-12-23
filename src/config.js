// Ajustes globales, presets de calidad y mapeo de controles de Battle de Barrio.

export const URLP = new URLSearchParams(location.search);

export const QUALITY_PRESETS = {
  low: {
    label: 'Baja',
    renderScale: 0.75,
    maxPixelRatio: 1,
    shadowMapSize: 1024,
    cascades: 2,
    shadowFar: 70,
    softShadows: false,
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
    lod: 0,
  },
  medium: {
    label: 'Media',
    renderScale: 1,
    maxPixelRatio: 1,
    shadowMapSize: 2048,
    cascades: 3,
    shadowFar: 100,
    softShadows: true,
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
    decals: 96,
    particles: 0.75,
    lod: 1,
  },
  high: {
    label: 'Alta',
    renderScale: 1,
    maxPixelRatio: 1,
    shadowMapSize: 2048,
    cascades: 4,
    shadowFar: 140,
    softShadows: true,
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
    lod: 2,
  },
  ultra: {
    label: 'Ultra',
    renderScale: 1,
    maxPixelRatio: 1.5,
    superSample: 1.5, // en 1080p renderiza a 2880×1620 y lo reduce al mostrar (ver Engine._superSampleFactor)
    shadowMapSize: 4096,
    cascades: 4,
    shadowFar: 180,
    softShadows: true,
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
    lod: 2,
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
};

export const DEFAULT_SETTINGS = {
  quality: 'high',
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
  playerName: 'Tú',
  map: null, // último mapa elegido en el menú; null = el principal (DEFAULT_MAP en src/world/maps.js)
  mapV: 2, // sube al cambiar de mapa principal: olvida el guardado, que antes se escribía aunque nadie lo eligiera
};

const STORAGE_KEY = 'bdb.settings.v1';

export function loadSettings() {
  let s = structuredClone(DEFAULT_SETTINGS);
  try {
    const raw = localStorage.getItem(STORAGE_KEY);
    if (raw) {
      const saved = JSON.parse(raw);
      if (saved.mapV !== s.mapV) { delete saved.map; delete saved.mapV; }
      s = { ...s, ...saved, volumes: { ...s.volumes, ...(saved.volumes || {}) } };
    }
  } catch (e) {
    console.warn('[config] ajustes corruptos, se usan los de por defecto', e);
  }
  // Overrides por URL (desarrollo / capturas)
  if (URLP.has('quality') && QUALITY_PRESETS[URLP.get('quality')]) s.quality = URLP.get('quality');
  if (URLP.has('webgl')) s.backend = 'webgl';
  if (URLP.has('webgpu')) s.backend = 'webgpu';
  if (URLP.has('fov')) s.fov = Number(URLP.get('fov')) || s.fov;
  return s;
}

export function saveSettings(settings) {
  try {
    localStorage.setItem(STORAGE_KEY, JSON.stringify(settings));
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
