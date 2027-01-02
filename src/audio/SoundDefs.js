// Playback defaults per sound name. Rules go from generic to specific; every matching rule is
// merged in order, so later (more specific) rules win. Resolved defs are cached per name.
//
//   bus      'sfx' | 'ui' | 'music' | 'ambience'
//   group    voice group (limits below), pri: priority 0..100 (higher steals lower)
//   ref/roll/max  inverse distance model: gain = ref / (ref + roll * (d - ref)); culled beyond max (m)
//   send     reverb send (0..1), air: air-absorption amount (0 = none, 1 = normal)
//   pr       random pitch range (± semitones), vr: random volume range (± dB)
//   vol      base gain, spatial: false → always 2D, occl: false → never occluded
//   cooldown minimum seconds between two plays of the same 2D sound (dedupe)
//   sr       decode sample rate (24000 for band-limited/long content: halves memory)

export const MAX_VOICES = 72;

export const GROUP_LIMITS = {
  gun: 16, gunfar: 8, tail: 6, mech: 8, foot: 12, impact: 12, casing: 8, whizz: 4, expl: 8,
  fb: 4, ui: 6, player: 6, ks: 6, amb: 12, bed: 6, music: 3, misc: 8, suelto: 10, rueda: 3,
};

const MECH = { group: 'mech', pri: 45, ref: 1.6, roll: 1.4, max: 28, send: 0.05, pr: 0.4, vr: 1.5 };
const FAR_AMB = { ref: 25, roll: 0.6, max: 400, air: 0.3, sr: 24000 };

const RULES = [
  ['', { bus: 'sfx', group: 'misc', pri: 50, ref: 3, roll: 1, max: 80, send: 0.1, air: 1, pr: 0.5, vr: 1, vol: 1, cooldown: 0.03 }],

  // ---- weapons
  [/\.fire$/, { group: 'gun', pri: 85, ref: 9, roll: 1, max: 260, send: 0.1, pr: 0.35, vr: 0.8, cooldown: 0.012 }],
  [/\.far$/, { group: 'gunfar', pri: 70, ref: 40, roll: 0.55, max: 900, send: 0, pr: 0.6, vr: 1.5, air: 0.35, sr: 24000 }],
  // environment tails (street / plaza / interior), 2D: chosen and weighted by Acoustics.js; band-limited → 24 kHz
  [/\.tail(_in|_plaza|_cal)?$/, { group: 'tail', pri: 55, spatial: false, send: 0, pr: 0.3, vr: 0.8, cooldown: 0.012, sr: 24000 }],
  [/^(toro_ar|chispa_smg|bravo_pistol|trueno_sg|halcon_sr)\.(mag_|bolt|slide|pump|shell)/, MECH],
  ['wpn.', MECH],
  ['wpn.hold_breath', { group: 'player', spatial: false, pr: 0, vr: 0 }],
  ['wpn.exhale', { group: 'player', spatial: false, pr: 0.2, vr: 0 }],
  ['casing.', { group: 'casing', pri: 15, ref: 1.2, roll: 1.4, max: 16, send: 0.05, pr: 1.0, vr: 2.5, cooldown: 0.015 }],
  ['grenade.', { group: 'mech', pri: 55, ref: 2.5, roll: 1.1, max: 50, send: 0.1, pr: 0.6, vr: 1.5 }],
  ['melee.', { group: 'mech', pri: 60, ref: 1.6, roll: 1.3, max: 30, send: 0.06, pr: 0.6, vr: 1 }],

  // ---- movement
  ['foot.', { group: 'foot', pri: 35, ref: 2.2, roll: 1.25, max: 45, send: 0.06, pr: 0.7, vr: 2, cooldown: 0.05 }],
  // vault / climb (player:mantle): hands + gear carry a little further than a step; a single event per climb
  ['foot.mantle', { pri: 50, ref: 2.6, max: 50, pr: 0.5, vr: 1.5, cooldown: 0.2 }],

  // ---- bullets & impacts
  ['impact.', { group: 'impact', pri: 40, ref: 3, roll: 1.1, max: 100, send: 0.16, pr: 0.8, vr: 2, cooldown: 0.01 }],
  ['impact.flesh', { pri: 60, send: 0.06 }],
  ['bullet.', { group: 'whizz', pri: 75, ref: 2, roll: 1, max: 30, send: 0.04, pr: 1.0, vr: 1.5, occl: false, cooldown: 0.04 }],
  ['bullet.ricochet', { group: 'impact', pri: 48, ref: 5, roll: 0.9, max: 120, send: 0.2, pr: 1.5, vr: 2, occl: true }],

  // ---- things that fall, roll and break (audio/sueltos.js)
  ['suelto.', { group: 'suelto', pri: 34, ref: 2.4, roll: 1.2, max: 45, send: 0.14, pr: 0.9, vr: 2, cooldown: 0.02 }],
  [/^suelto\.(bombona|bidon)\./, { ref: 4, max: 70 }],
  [/^suelto\.\w+\.rompe$/, { pri: 52, ref: 4, roll: 1, max: 80, send: 0.18 }],
  [/^suelto\.(rueda|arrastra)\./, { group: 'rueda', pri: 30, ref: 2, max: 30, pr: 0, vr: 0, cooldown: 0 }],

  // ---- explosions
  ['explosion.', { group: 'expl', pri: 95, ref: 14, roll: 0.8, max: 500, send: 0.08, pr: 0.5, vr: 1, cooldown: 0.02 }],
  [/^explosion\.(close|big)$/, { vol: 1.4 }],
  ['explosion.big', { ref: 24, roll: 0.7, max: 700 }],
  [/^explosion\.(far|big_far)$/, { pri: 85, ref: 50, roll: 0.5, max: 1200, send: 0, air: 0.35, sr: 24000 }],
  ['explosion.debris', { pri: 40, ref: 6, roll: 1.1, max: 70, send: 0.15 }],

  // ---- interface & feedback (2D)
  ['ui.', { bus: 'ui', group: 'ui', pri: 90, spatial: false, send: 0, pr: 0, vr: 0, cooldown: 0.04 }],
  [/^ui\.(hitmarker|headshot|kill)/, { group: 'fb', pri: 96, pr: 0.25, vr: 0.5, cooldown: 0.03 }],
  ['player.', { bus: 'sfx', group: 'player', pri: 92, spatial: false, send: 0, pr: 0.3, vr: 1, cooldown: 0.25 }],
  [/^player\.(heartbeat|breath_low|tinnitus)$/, { bus: 'ui', pr: 0, vr: 0, cooldown: 0 }],
  ['ks.', { bus: 'ui', group: 'ks', pri: 88, spatial: false, send: 0, pr: 0, vr: 0 }],
  ['ks.alarm', { bus: 'sfx', pri: 80 }],
  ['ks.incoming', { bus: 'sfx', group: 'expl', spatial: true, pri: 93, ref: 25, roll: 0.6, max: 700, send: 0.05, occl: false, air: 0.3, pr: 0.4 }],

  // ---- music
  ['music.', { bus: 'music', group: 'music', pri: 100, spatial: false, send: 0, pr: 0, vr: 0, cooldown: 0.5 }],
  ['stinger.', { bus: 'music', group: 'music', pri: 100, spatial: false, send: 0, pr: 0, vr: 0, cooldown: 0.5 }],
  ['ks.earned', { bus: 'music', group: 'music', pri: 99 }],

  // ---- ambience
  ['amb.', { bus: 'ambience', group: 'amb', pri: 12, ref: 6, roll: 1, max: 200, send: 0.05, pr: 0.6, vr: 2, cooldown: 0 }],
  [/^amb\.(city|wind|birds)$/, { group: 'bed', pri: 20, spatial: false, pr: 0, vr: 0, send: 0, sr: 24000 }],
  // per-map beds (Ambience.js MAPS): Albanchez
  [/^amb\.alb\.(cicadas|country|swallows|wind)$/, { group: 'bed', pri: 20, spatial: false, pr: 0, vr: 0, send: 0, sr: 24000 }],
  ['amb.alb.fountain', { ref: 3, roll: 1.2, max: 40, pr: 0, vr: 0, sr: 24000 }],
  ['amb.tv', { ref: 2.5, roll: 1.4, max: 32, pr: 0, vr: 0, sr: 24000 }],
  ['amb.fountain', { ref: 3.5, roll: 1.2, max: 48, pr: 0, vr: 0 }],
  ['amb.ac_unit', { ref: 2, roll: 1.5, max: 26, pr: 0, vr: 0, sr: 24000 }],
  ['amb.pigeons', { ref: 2.5, roll: 1.3, max: 32, pr: 0, vr: 0, sr: 24000 }],
  [/^amb\.(sparrow|pigeon_coo|pigeon_flap|swallows|sparrows_flee)$/, { ref: 4, roll: 1, max: 70 }],
  [/^amb\.(dog|horn|bell|car_pass|moped|shutter|door|rooster)$/, FAR_AMB],
  // the plaza on Saint John's night (tools/audio/gen/verbena.py). Sea and crowd are far outside the map: houses do not muffle them
  ['amb.mp.', { pr: 0, vr: 0, send: 0, sr: 24000 }],
  ['amb.mp.grillos', { group: 'bed', pri: 20, spatial: false }],
  ['amb.mp.mar', { ref: 60, roll: 0.9, max: 620, air: 0.2, occl: false, pri: 20 }],
  ['amb.mp.gente', { ref: 45, roll: 0.9, max: 480, air: 0.25, occl: false, pri: 18 }],
  ['amb.mp.orquesta', { ref: 10, roll: 1, max: 170, air: 0.5, pri: 20 }],
  ['amb.mp.generador', { ref: 2.5, roll: 1.3, max: 26 }],
  ['amb.mp.petardo', { ref: 45, roll: 0.8, max: 450, air: 1, occl: false, pr: 1.5, vr: 2.5 }],
  ['amb.mp.cohete', { ref: 45, roll: 0.8, max: 450, air: 0.6, occl: false, pr: 1, vr: 2.5 }],
  ['amb.mp.autillo', { ref: 8, roll: 0.9, max: 130, air: 0.6 }],
  // Les Cales: by the water, on the pines and on the stopped building site
  ['amb.cl.', { pr: 0, vr: 0, send: 0.03, sr: 24000 }],
  ['amb.cl.orilla', { ref: 5, roll: 1, max: 95, air: 0.5, pri: 16 }],
  ['amb.cl.ola', { ref: 6, roll: 0.95, max: 95, air: 0.6, pri: 24, pr: 0.8, vr: 1.5, sr: undefined }],
  ['amb.cl.gaviota', { ref: 30, roll: 0.8, max: 260, air: 0.3, occl: false, pr: 1, vr: 2 }],
  ['amb.cl.chicharra', { ref: 5, roll: 1.1, max: 75, air: 0.4, pr: 1 }],
  ['amb.cl.obra', { ref: 9, roll: 1, max: 130, pr: 1, vr: 2 }],
  // Barri de Jaén, the morning after a storm (tools/audio/gen/barrio.py): wind and what it moves, gutters, the bar radio, a dove, the wet road
  ['amb.ja.', { pr: 0.8, vr: 2, send: 0.04, sr: 24000 }],
  ['amb.ja.viento', { group: 'bed', pri: 20, spatial: false, pr: 0, vr: 0, send: 0 }],
  ['amb.ja.racha', { group: 'bed', pri: 19, spatial: false, pr: 1.2, vr: 1.5, send: 0 }],
  ['amb.ja.lona', { ref: 4, roll: 1, max: 65, air: 0.6, pri: 14 }],
  [/^amb\.ja\.(persiana|cierre)$/, { ref: 4, roll: 1, max: 55, pri: 14 }],
  ['amb.ja.chapa', { ref: 6, roll: 1, max: 85, pri: 14 }],
  ['amb.ja.pino', { ref: 4, roll: 1, max: 50, pri: 15 }],
  ['amb.ja.columpio', { ref: 3, roll: 1.1, max: 42, pri: 15 }],
  ['amb.ja.hojas', { ref: 2.5, roll: 1.2, max: 24 }],
  ['amb.ja.cable', { ref: 5, roll: 1.2, max: 32, vr: 1 }],
  [/^amb\.ja\.(goteo|canalon)$/, { ref: 2, roll: 1.3, max: 20, vr: 1 }],
  ['amb.ja.radio', { ref: 2, roll: 1.3, max: 26, pr: 0, vr: 0 }],
  ['amb.ja.tortola', { ref: 8, roll: 0.9, max: 120, air: 0.5, occl: false }], // on the aerials: the eaves only hide it from sight
  ['amb.ja.coche', { ref: 40, roll: 0.7, max: 420, air: 0.2, occl: false }], // the road is above the roofs: houses do not hide it
  ['amb.swifts', { ref: 18, roll: 0.7, max: 250, air: 0.3 }],
];

const _cache = new Map();

function matches(rule, name) {
  return typeof rule === 'string' ? name.startsWith(rule) : rule.test(name);
}

/** Resolved playback def for a canonical sound name. */
export function soundDef(name) {
  let d = _cache.get(name);
  if (d) return d;
  d = {};
  for (const [rule, def] of RULES) if (matches(rule, name)) Object.assign(d, def);
  _cache.set(name, d);
  return d;
}

/**
 * Gain of each weapon's `.far` layer so that its loudness matches the mix reference (recorded far layers are
 * normalised to −16.6…−19.3 LUFS momentary; reference: rifle −13, pistol/SMG −14, shotgun/sniper −11.5).
 */
export const FAR_GAIN = { toro_ar: 1.82, chispa_smg: 1.83, bravo_pistol: 1.73, trueno_sg: 1.8, halcon_sr: 1.8 };

/** The weapon ids we have assets for, and a forgiving mapping for unknown ids (e.g. future bot weapons). */
export const WEAPONS = {
  toro_ar: { cls: 'rifle', speed: 880, supersonic: true, casing: 'rifle', cycle: null },
  chispa_smg: { cls: 'smg', speed: 370, supersonic: false, casing: 'pistol', cycle: null },
  bravo_pistol: { cls: 'pistol', speed: 360, supersonic: false, casing: 'pistol', cycle: null },
  // cycle delays follow the viewmodel: pump back stroke starts 0.22 s after the shot (pumpDelay 0.12 + 0.1),
  // bolt handle lifts 0.42 s after it (boltDelay 0.22 + 0.2 · boltTime/1.05); the recorded sounds are laid out
  // on the same timeline (tools/audio/gen/rec_mechanics.py)
  trueno_sg: { cls: 'shotgun', speed: 400, supersonic: false, casing: 'shell', cycle: { sound: 'trueno_sg.pump', delay: 0.22 } },
  halcon_sr: { cls: 'sniper', speed: 900, supersonic: true, casing: 'sniper', cycle: { sound: 'halcon_sr.bolt', delay: 0.42 } },
};

export function weaponKey(id) {
  if (!id) return 'toro_ar';
  if (WEAPONS[id]) return id;
  const s = String(id).toLowerCase();
  if (s.includes('smg') || s.includes('chispa')) return 'chispa_smg';
  if (s.includes('pistol') || s.includes('bravo')) return 'bravo_pistol';
  if (s.includes('sg') || s.includes('shotgun') || s.includes('trueno')) return 'trueno_sg';
  if (s.includes('sr') || s.includes('sniper') || s.includes('halcon')) return 'halcon_sr';
  return 'toro_ar';
}

/** Surface → footstep set / impact set. */
const FOOT_SURF = {
  concrete: 'concrete', asphalt: 'asphalt', tile: 'tile', metal: 'metal', wood: 'wood', dirt: 'dirt', grass: 'grass',
  glass: 'glass', water: 'water', brick: 'concrete', plaster: 'tile', fabric: 'dirt', plastic: 'wood', flesh: 'dirt',
  // surfaces the map may tag in the future (docs/requests/audio.md): stone setts and loose gravel
  cobble: 'cobble', adoquin: 'cobble', stone: 'cobble', sett: 'cobble', gravel: 'gravel', grava: 'gravel', sand: 'dirt',
  sidewalk: 'tile', paving: 'tile',
  // Barri de Jaén: poured rubber, volcanic gravel and large hollow sheet (containers, van boxes): that one sounds like any metal underfoot
  caucho: 'caucho', picon: 'picon', chapa: 'metal',
};
/** Surface → casing bounce set suffix ('' hard, '_metal', '_soft', '_wood'). */
const CASING_SURF = {
  metal: '_metal', dirt: '_soft', grass: '_soft', fabric: '_soft', water: '_soft', gravel: '_soft', sand: '_soft',
  wood: '_wood', plastic: '_wood',
  caucho: '_soft', picon: '_soft', chapa: '_metal',
};
export const casingSurface = (s) => CASING_SURF[s] || '';
const IMPACT_SURF = {
  concrete: 'concrete', asphalt: 'concrete', brick: 'brick', plaster: 'plaster', tile: 'tile', metal: 'metal', wood: 'wood',
  glass: 'glass', dirt: 'dirt', grass: 'grass', water: 'water', fabric: 'fabric', flesh: 'flesh', plastic: 'wood',
  cobble: 'concrete', adoquin: 'concrete', stone: 'concrete', sett: 'concrete', sidewalk: 'tile', paving: 'tile',
  gravel: 'dirt', grava: 'dirt', sand: 'dirt',
  caucho: 'caucho', picon: 'picon', chapa: 'chapa',
};
export const footSurface = (s) => FOOT_SURF[s] || 'concrete';
export const impactSurface = (s) => IMPACT_SURF[s] || 'concrete';
