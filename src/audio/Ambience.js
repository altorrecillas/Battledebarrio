// Ambience per map: stereo beds, positional loops from world.audioEmitters, and random spatial one-shots. The
// map is read from the world (world.id / world.data.id); unknown maps and the menu use DEFAULT_MAP. Reacts to
// combat: birds and cicadas go quiet after gunfire, birds take off after explosions.
//
// MAPS[id] = {
//   beds:     [[name, volume, calm?]]   calm: follows the combat calm (0.25 … 1 of the volume)
//   oneshots: [{ name, w (weight), dist [m], h [m], v (m/s, moving), calm (needs calm), vol, at: [[x, y, z]…] fixed places instead of dist/h,
//              rumbo: [x, z] unit vector it travels along (a road), instead of crossing in front of the listener }]
//   flee:     one-shot played above an explosion (birds taking off)
//   every:    [min, max] seconds between one-shots in game
//   emitters: positional loops the map file does not bring yet [{ sound, position, volume, radius, calma (follows the calm), viento (swells with the gusts) }]
//   soloPartida: emitter sounds that stay silent in the menu
//   olas:     sound of one wave, played where and when the visible ones break (maps with sea)
//   rachas:   wind in gusts { name, vol, every [s], rumbo [x, z] (where it blows to), cosas: what it moves, each in its place
//             [{ name, p (chance per gust), vol, at: [[x, y, z]…], desde (weakest gust that moves it, 0–1), max (places per gust) }],
//             tope (things per gust) }
//   dentro:   share of the beds and gusts that is left indoors (0–1); with `cercanos`, of the emitters too
//   cercanos: { sound: how many of its emitters may sound at once, the nearest ones }. Their voices, if stolen, rest a few seconds instead of fighting for a place
//   precarga: other sounds only this map uses, loaded with its ambience
// }
import { mapIdOf } from './Acoustics.js';

const CALLE_DEL_SOL = {
  beds: [
    ['amb.city', 0.55],
    ['amb.wind', 0.4],
    ['amb.birds', 0.5, true],
  ],
  oneshots: [
    { name: 'amb.sparrow', w: 3, dist: [8, 35], h: [3, 12], calm: true, vol: 0.8 },
    { name: 'amb.swallows', w: 1.2, dist: [12, 40], h: [8, 22], calm: true, vol: 0.75 },
    { name: 'amb.swifts', w: 2, dist: [20, 50], h: [14, 30], v: 18, calm: true, vol: 0.9 },
    { name: 'amb.pigeon_coo', w: 1.5, dist: [6, 22], h: [3, 10], calm: true, vol: 0.8 },
    { name: 'amb.pigeon_flap', w: 0.5, dist: [10, 35], h: [2, 8], calm: true, vol: 0.7 },
    { name: 'amb.dog', w: 1, dist: [50, 140], h: [0, 3], vol: 0.9 },
    { name: 'amb.car_pass', w: 1, dist: [35, 90], h: [0, 1], v: 11, vol: 0.9 },
    { name: 'amb.moped', w: 0.8, dist: [35, 90], h: [0, 1], v: 10, vol: 0.9 },
    { name: 'amb.horn', w: 0.6, dist: [70, 180], h: [0, 2], vol: 0.8 },
    { name: 'amb.shutter', w: 0.4, dist: [25, 70], h: [0, 3], vol: 0.8 },
    { name: 'amb.door', w: 0.5, dist: [25, 80], h: [0, 3], vol: 0.8 },
    { name: 'amb.bell', w: 0.12, dist: [180, 260], h: [20, 30], vol: 0.9 },
  ],
  flee: 'amb.pigeon_flap',
  every: [2.5, 7],
};

// Albanchez: pueblo de montaña de calles estrechas encaladas, muy tranquilo — chicharras, campo con grillos y
// pájaros, golondrinas, viento suave; a lo lejos perros, algún gallo y la campana de la iglesia. Sin tráfico.
const ALBANCHEZ = {
  beds: [
    ['amb.alb.cicadas', 0.5, true],
    ['amb.alb.country', 0.5],
    ['amb.alb.swallows', 0.4, true],
    ['amb.alb.wind', 0.5],
  ],
  oneshots: [
    { name: 'amb.sparrow', w: 3, dist: [6, 30], h: [3, 10], calm: true, vol: 0.85 },
    { name: 'amb.swallows', w: 2.2, dist: [10, 40], h: [8, 25], calm: true, vol: 0.8 },
    { name: 'amb.swifts', w: 1.2, dist: [20, 55], h: [15, 35], v: 18, calm: true, vol: 0.8 },
    { name: 'amb.dog', w: 1, dist: [70, 220], h: [0, 20], vol: 0.85 },
    { name: 'amb.rooster', w: 0.5, dist: [90, 260], h: [0, 25], vol: 0.85 },
    { name: 'amb.bell', w: 0.15, dist: [120, 300], h: [25, 45], vol: 0.95 },
    { name: 'amb.shutter', w: 0.2, dist: [25, 70], h: [0, 3], vol: 0.6 },
    { name: 'amb.door', w: 0.25, dist: [25, 80], h: [0, 3], vol: 0.6 },
  ],
  flee: 'amb.sparrows_flee',
  every: [3, 9],
};

// Plaza de Tarragona, la noche de San Juan: grillos, el mar detrás de la vía y la fiesta siempre en otra parte. Los petardos y los cohetes no
// pueden parecer disparos (tools/audio/gen/verbena.py): graves, sin chasquido, de fuera del mapa y sueltos.
const MP_PLAZA = {
  beds: [
    ['amb.mp.grillos', 0.45, true],
    ['amb.alb.wind', 0.22],
  ],
  oneshots: [
    { name: 'amb.mp.petardo', w: 3, dist: [170, 380], h: [0, 15], vol: 0.4 },
    { name: 'amb.mp.cohete', w: 1.6, dist: [170, 380], h: [30, 80], vol: 0.4 },
    { name: 'amb.mp.autillo', w: 1.1, dist: [35, 95], h: [5, 14], calm: true, vol: 0.55 },
    { name: 'amb.dog', w: 1.3, dist: [80, 240], h: [0, 5], vol: 0.8 },
    { name: 'amb.car_pass', w: 0.9, dist: [120, 260], h: [0, 1], v: 11, vol: 0.8 },
    { name: 'amb.moped', w: 0.6, dist: [120, 260], h: [0, 1], v: 10, vol: 0.7 },
    { name: 'amb.door', w: 0.3, dist: [40, 110], h: [0, 3], vol: 0.5 },
  ],
  flee: null,
  every: [6, 15],
  // los que el mapa no traiga ya en su .json (data.audio.emitters)
  emitters: [
    { sound: 'amb.mp.mar', position: { x: 25, y: 4, z: 330 }, volume: 0.9, radius: 620 },
    { sound: 'amb.mp.gente', position: { x: 70, y: 6, z: 285 }, volume: 0.8, radius: 480 },
    { sound: 'amb.mp.orquesta', position: { x: 19.5, y: 26.5, z: -28.5 }, volume: 0.3, radius: 170 },
    ...[[6.1, 23.6, -31.5], [44.8, 24.2, -86.8], [-40, 19.5, 128], [30.5, 24.4, -94]].map(([x, y, z]) => ({ sound: 'amb.mp.generador', position: { x, y, z }, volume: 0.5, radius: 26 })),
  ],
  soloPartida: ['amb.mp.orquesta'], // en el menú pisaría a su música
};

// Les Cales, una mañana de septiembre: el mar manda abajo y arriba se queda en un rumor. Las olas suenan cuando rompen las que se ven
// (`olas`); las chicharras, cada una en su pino, y callan con los tiros; y la obra parada, una lona y un tubo de andamio.
const ORILLA = [[88, 8], [82, 36], [74, 62], [74, 92], [79, 118], [73, 146], [68, 176]];
const PINOS = [[20, 9, 76], [14, 11, 120], [-24, 13, 97], [-83, 24, 153], [2, 22, 155], [-51, 24, 158]]; // las copas, donde más juntos están
const MP_CALAS = {
  beds: [
    ['amb.alb.wind', 0.3],
  ],
  oneshots: [
    { name: 'amb.cl.gaviota', w: 3, dist: [60, 150], h: [12, 45], v: 7, calm: true, vol: 0.8 },
    { name: 'amb.sparrow', w: 1.6, dist: [8, 35], h: [2, 9], calm: true, vol: 0.6 },
    { name: 'amb.swallows', w: 0.8, dist: [15, 45], h: [10, 25], calm: true, vol: 0.6 },
    { name: 'amb.cl.obra', w: 1.4, at: [[-61, 29, 58], [-64, 23, 51], [-56, 34, 64]], vol: 0.9 },
    { name: 'amb.dog', w: 0.5, dist: [110, 240], h: [10, 25], vol: 0.6 },
    { name: 'amb.car_pass', w: 0.5, at: [[-150, 20, 60], [-130, 20, 140]], vol: 0.5 },
  ],
  flee: 'amb.sparrows_flee',
  every: [4, 11],
  olas: 'amb.cl.ola',
  dentro: 0.36, // en el garaje y en la torre, 9 dB menos
  cercanos: { 'amb.cl.orilla': 3, 'amb.cl.chicharra': 2 },
  emitters: [
    { sound: 'amb.mp.mar', position: { x: 190, y: 1, z: 85 }, volume: 0.8, radius: 620 },
    ...ORILLA.map(([x, z]) => ({ sound: 'amb.cl.orilla', position: { x, y: 0.3, z }, volume: 0.75, radius: 95 })),
    ...PINOS.map(([x, y, z]) => ({ sound: 'amb.cl.chicharra', position: { x, y, z }, volume: 0.6, radius: 70, calma: true })),
  ],
};

// Barri de Jaén, una mañana de febrero después del temporal: no hay chicharras ni golondrinas ni gente. Viento a rachas y lo que cada racha
// mueve en su sitio, canalones que aún gotean, gorriones en los setos y una tórtola en las antenas. Nada de lo que golpea puede pasar por un
// disparo (tools/audio/gen/barrio.py): flojo, sin chasquido y detrás de una racha que ya se ha oído venir. Los sitios están donde se ven desde la
// calle (encima de su objeto, no dentro): dentro de su colisión sonarían siempre tapados.
const BAJANTES = [[-9.6, 26.4, -33], [-10.5, 26.9, -47.4], [10.5, 26.1, -33], [14.7, 26.6, -48.7], [16, 26.8, -65.3], [-21.1, 27.1, -53.9], [-40.1, 27.6, -65.7], [-25.6, 26.4, -35], [-55, 27.5, -65.5], [-54.4, 27.3, -44.9], [-53.9, 27, -28.4], [53, 26.8, -42.2], [-10.6, 26, 44.1], [-9.7, 26.1, 30.1], [-41, 26.3, 48.5], [-56.2, 26.4, 15.1], [-56.4, 26.7, 32.9]];
const CHORROS = [[-14.6, 26.7, -39.3], [63.6, 26.6, -40.8], [2.3, 26.2, 31.3], [-7.8, 27, -54.1]]; // los que aún corren
const POSTES = [[-49.8, 33, -54.4], [-48.8, 33.2, -38.7], [-48.7, 33.4, -17.9], [-49.8, 32.8, 6], [-51.5, 32.4, 24.1], [-54.3, 32.9, 45]];
const SETOS = [[-5.4, 28.5, -25.5], [5.6, 28, -25.5], [-8.2, 28, 15.8], [2.2, 28, 14.9], [-34, 28.4, -22.3], [-32, 28.3, 10], [-13.6, 28, 26], [14.6, 28, 11.8], [38.4, 28, 12.6], [-36, 28.9, -17], [-36, 30, 38], [-32.5, 31, -47]];
const MP_JAEN = {
  beds: [
    ['amb.ja.viento', 0.55],
  ],
  oneshots: [
    { name: 'amb.sparrow', w: 3, at: SETOS, calm: true, vol: 0.8 },
    { name: 'amb.ja.tortola', w: 1.3, at: [[2.2, 34.8, -43.4], [-19.6, 35.9, -47.5], [-5.4, 35, 42.5], [-59.9, 36.2, -41.2], [0.4, 32.4, -45.9]], calm: true, vol: 0.9 },
    { name: 'amb.ja.coche', w: 1.5, at: [[-150, 33, -40], [-150, 33, 0], [-150, 33, 40]], rumbo: [0, 1], v: 17, vol: 0.9 },
    { name: 'amb.dog', w: 1, at: [[-84, 27.5, -14], [-34, 28, -98], [-82, 27, 58]], vol: 0.9 },
    { name: 'amb.bell', w: 0.14, at: [[-60, 48, -240]], vol: 0.95 },
  ],
  flee: 'amb.sparrows_flee',
  every: [4, 11],
  dentro: 0.35,
  precarga: ['foot.caucho.walk', 'foot.caucho.sprint', 'foot.picon.walk', 'foot.picon.sprint', 'foot.mojado', 'impact.caucho', 'impact.picon', 'impact.chapa'],
  rachas: {
    name: 'amb.ja.racha', vol: 0.7, every: [11, 25], rumbo: [0.8, 0.6], tope: 4,
    cosas: [
      // lonas de los puestos plegados, de las vallas, del andamio y de los camiones
      { name: 'amb.ja.lona', p: 0.9, vol: 0.7, max: 2, at: [[-16.7, 29.2, 18.1], [-46.7, 30.4, -31.2], [-43.4, 29.5, 19.8], [41.5, 29.3, 17], [31.5, 28.9, -36.7], [18, 28.7, 3.4], [20, 28, -22], [-26.4, 28.8, -4], [5, 29.1, -20], [5.3, 28.8, -10.3], [5.2, 29, 11.2], [-4.8, 28.2, -28.8], [21.4, 29.6, -30.6], [26, 28.5, -2], [12, 28, -13]] },
      { name: 'amb.ja.persiana', p: 0.55, vol: 0.75, at: [[-3.5, 30.6, -32.7], [-10.3, 31, -38], [-7.6, 31, -47.7], [12.7, 30.6, -34.6], [11.6, 28, -48.8], [-26, 30.9, -38.3], [-26.2, 30.9, -46.2], [-18.6, 30.4, -34.4], [-25.8, 29.9, -69.5], [-54.7, 29.9, -63.2], [-54.3, 32, -49.3], [-54, 31.1, -39.9], [-53.6, 31.4, -26.5], [61.5, 28.3, -40.7], [-8, 30.9, 29.5], [0.9, 30.9, 43.2], [-10.5, 30.9, 41.8], [-55.4, 31, 12.9], [-57.3, 30.6, 40.7]] },
      { name: 'amb.ja.cierre', p: 0.35, vol: 0.7, at: [[12.5, 28.7, -34.7], [-53.3, 29.6, -42.6], [53, 27.7, -43.6], [53.2, 27.6, -59.6]] },
      // contenedores de obra y el autobús
      { name: 'amb.ja.chapa', p: 0.5, vol: 0.7, at: [[37, 28.5, 27], [29.4, 28.5, 17.6], [34, 28.6, -18], [27, 28.7, 28.4], [38.6, 28.6, -25.8], [44.6, 28.7, -26.2], [29.4, 29, -27.8]] },
      { name: 'amb.ja.pino', p: 0.7, vol: 0.8, at: [[-22, 27.2, -20.4], [-21, 27.6, -26]] }, // el caído
      { name: 'amb.ja.columpio', p: 0.8, desde: 0.65, vol: 0.8, at: [[9.6, 28, -9.6]] },
      { name: 'amb.ja.hojas', p: 0.9, vol: 0.7, at: [[-23.8, 26.1, 9.1], [-16.5, 26.2, -14.4], [-15.8, 26, 11.1], [-7.5, 26.2, -2.3], [-25.1, 26.4, -14.1], [-32, 26.2, 6.2], [-31.3, 26, 39.4], [2.1, 26.1, -10.2], [-25.1, 25.9, 31.2], [-40.7, 26.5, -33.3], [10.5, 26, 0.9], [-32.5, 26.5, -47.8], [30.9, 25.9, 15.8], [6.3, 25.9, -30.2], [-42.2, 27.1, -64.2], [-48.8, 26.7, -49.3], [39.5, 26.1, -27.1], [-11.4, 27, -56.4]] },
    ],
  },
  emitters: [
    ...BAJANTES.map(([x, y, z]) => ({ sound: 'amb.ja.goteo', position: { x, y, z }, volume: 0.7, radius: 13 })),
    ...CHORROS.map(([x, y, z]) => ({ sound: 'amb.ja.canalon', position: { x, y, z }, volume: 0.6, radius: 13 })),
    ...POSTES.map(([x, y, z]) => ({ sound: 'amb.ja.cable', position: { x, y, z }, volume: 0.5, radius: 24, viento: true })),
    { sound: 'amb.ja.radio', position: { x: 10.3, y: 27.6, z: -46.8 }, volume: 0.5, radius: 18 }, // estante de detrás de la barra del bar
  ],
  soloPartida: ['amb.ja.radio'], // en el menú pisaría a su música
};

export const MAPS = { calle_del_sol: CALLE_DEL_SOL, albanchez: ALBANCHEZ, mp_plaza: MP_PLAZA, mp_calas: MP_CALAS, mp_jaen: MP_JAEN };
export const DEFAULT_MAP = 'calle_del_sol';
const NADA = { beds: [], oneshots: [] };

const rand = (a, b) => a + Math.random() * (b - a);
const clamp = (x, a, b) => (x < a ? a : x > b ? b : x);

export class AmbienceDirector {
  constructor(audio) {
    this.a = audio;
    this.mode = 'off'; // 'off' | 'menu' | 'game'
    this.beds = {};
    this.emitters = new Map(); // emitter object -> voice
    this.calm = 1;
    this._next = 2;
    this._emT = 0;
    this._bedT = 0;
    this._preloaded = new Set();
    this._reposo = new Map(); // emitter -> time until which a stolen voice is not started again
    this._rotas = [];
    this._rachaT = 5;
    this._racha = null; // { t0, f } the gust that is blowing
    this.mapId = null;
    this.cfg = MAPS[DEFAULT_MAP];
  }

  /** Map config for the current world (unknown ids → default). */
  _sync() {
    const id = mapIdOf(this.a.engine?.world) || (this.a.engine?.vacio ? '' : DEFAULT_MAP); // menu with no map loaded: music only
    if (id === this.mapId) return false;
    this.mapId = id;
    this.cfg = id ? MAPS[id] || MAPS[DEFAULT_MAP] : NADA;
    return true;
  }

  onMapChange() {
    if (this._sync()) this._applyBeds(true);
  }

  setMode(mode) {
    if (mode === this.mode) return;
    this.mode = mode;
    this._applyBeds();
  }

  onUnlock() {
    this._applyBeds();
  }

  _level() {
    return this.mode === 'game' ? 1 : this.mode === 'menu' ? 0.45 : 0;
  }

  _bedVol(vol, calm) {
    return vol * this._level() * this._dentro() * (calm ? 0.25 + 0.75 * this.calm : 1);
  }

  _dentro() {
    return this.cfg.dentro === undefined ? 1 : 1 - (1 - this.cfg.dentro) * (this.a.acoustics?.w.interior ?? 0);
  }

  _applyBeds(mapChanged = false) {
    const a = this.a;
    this._sync();
    if (!a.ctx) return;
    const lvl = this._level();
    const cfg = this.cfg;
    if (lvl > 0 && !this._preloaded.has(this.mapId)) {
      this._preloaded.add(this.mapId);
      const names = new Set([...cfg.beds.map((b) => b[0]), ...cfg.oneshots.map((o) => o.name), ...(cfg.emitters || []).map((e) => e.sound), cfg.flee, cfg.olas, cfg.rachas?.name, ...(cfg.rachas?.cosas || []).map((c) => c.name), ...(cfg.precarga || [])]);
      a.bank.preload((n) => names.has(n), 6);
    }
    const want = new Set(lvl > 0 ? cfg.beds.map((b) => b[0]) : []);
    // beds of another map (or all of them when switching off)
    for (const [name, v] of Object.entries(this.beds)) {
      if (!want.has(name) && v) {
        v.stop(mapChanged ? 1.5 : 2.5);
        delete this.beds[name];
      }
    }
    for (const [name, vol, calm] of cfg.beds) {
      if (!want.has(name)) continue;
      const v = this.beds[name];
      const target = this._bedVol(vol, calm);
      if (!v || !v.playing) this.beds[name] = a.play(name, { loop: true, volume: target, fadeIn: 3, offset: Math.random() * 40 });
      else v.setVolume(target, 1.5);
    }
    if (lvl === 0 || mapChanged) this._stopEmitters();
  }

  onCombat(d) {
    if (d < 150) this.calm = Math.min(this.calm, 0.3);
  }

  onExplosion(p, d) {
    this.calm = 0;
    if (d < 160 && this.mode === 'game' && this.cfg.flee) {
      const pos = { x: p.x + rand(-10, 10), y: p.y + rand(4, 10), z: p.z + rand(-10, 10) };
      this.a.play(this.cfg.flee, { position: pos, volume: 0.8, delay: 0.35 + d / 343 });
    }
  }

  _stopEmitters() {
    for (const v of this.emitters.values()) v?.stop(1);
    this.emitters.clear();
  }

  /** The map's own emitters plus the configured ones whose sound the map does not place. */
  _emitterList(world) {
    if (world !== this._emWorld) {
      this._emWorld = world;
      const own = Array.isArray(world?.audioEmitters) ? world.audioEmitters : null;
      const extra = (this.cfg.emitters || []).filter((e) => !own?.some((o) => o.sound === e.sound));
      this._emList = own || extra.length ? [...(own || []), ...extra] : null;
    }
    return this._emList;
  }

  /** The emitters that may sound: of each sound in `cercanos`, the nearest ones (those already sounding win ties up to 10 m). */
  _cercanos(list, L) {
    const si = new Set(list), por = {}, lejos = (em) => Math.hypot(em.position.x - L.x, em.position.y - L.y, em.position.z - L.z) - (this.emitters.get(em)?.playing ? 10 : 0);
    for (const em of list) if (em?.position && this.cfg.cercanos[em.sound]) (por[em.sound] ??= []).push([lejos(em), em]);
    for (const [s, q] of Object.entries(por)) for (const [, em] of q.sort((x, y) => x[0] - y[0]).slice(this.cfg.cercanos[s])) si.delete(em);
    return si;
  }

  _updateEmitters() {
    const a = this.a;
    const list = this._emitterList(a.engine?.world);
    if (!list) {
      if (this.emitters.size) this._stopEmitters();
      return;
    }
    const L = a.listenerPos;
    const active = new Set();
    const cerca = this.cfg.cercanos && this._cercanos(list, L), dentro = cerca ? this._dentro() : 1, ya = a.ctx?.currentTime ?? 0;
    for (const em of list) {
      if (!em || !em.position || !em.sound || (this.mode !== 'game' && this.cfg.soloPartida?.includes(em.sound))) continue;
      const name = a.bank.resolve(em.sound);
      if (!name) continue;
      const max = em.radius ?? a.def(name).max ?? 40;
      const p = em.position;
      const d = Math.hypot(p.x - L.x, p.y - L.y, p.z - L.z);
      let v = this.emitters.get(em);
      if (em.calma && v?.playing) v.setVolume((em.volume ?? 1) * dentro * (this.calm > 0.6 ? 1 : this.calm * 0.8), this.calm > 0.6 ? 3 : 0.3);
      else if (cerca && v?.playing && Math.abs((v._dentro ?? 1) - dentro) > 0.03) { v._dentro = dentro; v.setVolume((em.volume ?? 1) * dentro, 0.8); }
      if (em.viento && v?.playing) v.setVolume((em.volume ?? 1) * (0.4 + 0.9 * this._soplo()), 0.8);
      if (d < max && !(cerca && !cerca.has(em))) {
        active.add(em);
        if (cerca && !v?.playing && ya < (this._reposo.get(em) ?? 0)) continue;
        if (!v || !v.playing) {
          if (cerca) this._reposo.set(em, ya + 6);
          v = a.play(name, { position: p, loop: true, volume: (em.volume ?? 1) * dentro, fadeIn: 1.5, offset: Math.random() * 30, maxDistance: max * 1.3 });
          if (cerca && v) v._dentro = dentro;
          this.emitters.set(em, v);
        }
      } else if (v && (d > max * 1.15 || cerca)) {
        v.stop(1);
        this.emitters.delete(em);
      } else if (v) active.add(em);
    }
    for (const [em, v] of this.emitters) {
      if (!active.has(em)) {
        v?.stop(1);
        this.emitters.delete(em);
      }
    }
  }

  _oneShot() {
    const a = this.a;
    const calm = this.calm;
    const pool = this.cfg.oneshots.filter((o) => (!o.calm || calm > 0.6) && a.has(o.name));
    let tot = 0;
    for (const o of pool) tot += o.w;
    let r = Math.random() * tot;
    let pick = pool[0];
    for (const o of pool) if ((r -= o.w) <= 0) {
      pick = o;
      break;
    }
    if (!pick) return;
    const L = a.listenerPos;
    const ang = Math.random() * Math.PI * 2;
    const d = pick.at ? 0 : rand(pick.dist[0], pick.dist[1]);
    const at = pick.at?.[Math.floor(Math.random() * pick.at.length)];
    const p = at ? { x: at[0], y: at[1], z: at[2] } : { x: L.x + Math.cos(ang) * d, y: L.y + rand(pick.h[0], pick.h[1]), z: L.z + Math.sin(ang) * d };
    const opts = { position: p, volume: pick.vol * (this.mode === 'menu' ? 0.7 : 1), maxWait: Infinity };
    if (pick.v) {
      // crosses perpendicular to the listener direction
      const side = Math.random() < 0.5 ? 1 : -1;
      const tx = (pick.rumbo ? pick.rumbo[0] : -Math.sin(ang)) * side;
      const tz = (pick.rumbo ? pick.rumbo[1] : Math.cos(ang)) * side;
      const dur = a.duration(pick.name) || 4;
      const v = pick.v;
      opts.motion = (t) => ({ x: p.x + tx * v * (t - dur / 2), y: p.y, z: p.z + tz * v * (t - dur / 2) });
    }
    a.play(pick.name, opts);
  }

  /** How hard the gust is blowing right now, 0–1 (the recordings swell for 3 s and die in 5). */
  _soplo() {
    const r = this._racha;
    if (!r) return 0;
    const t = this.a.now() - r.t0;
    return t < 0 || t > 8 ? 0 : r.f * (t < 3 ? t / 3 : 1 - (t - 3) / 5);
  }

  /** A gust: first the wind and then, as it sweeps past, what it moves around the listener. */
  _rachas(dt) {
    const R = this.cfg.rachas, a = this.a;
    if (!R || a.state.paused || (this._rachaT -= dt) > 0) return;
    this._rachaT = rand(R.every[0], R.every[1]);
    const f = rand(0.45, 1), L = a.listenerPos, lvl = this._level();
    this._racha = { t0: a.now(), f };
    a.play(R.name, { volume: R.vol * f * lvl * this._dentro() });
    let quedan = R.tope ?? Infinity; // voices: the group holds 12, and the loops and the birds need theirs
    for (const c of [...R.cosas].sort(() => Math.random() - 0.5)) {
      if (f < (c.desde ?? 0)) continue;
      const lejos = (a.def(c.name).max ?? 40) * 0.8;
      const sitios = c.at.filter(([x, y, z]) => Math.hypot(x - L.x, y - L.y, z - L.z) < lejos);
      for (let n = c.max ?? 1; n > 0 && quedan > 0 && sitios.length; n--) {
        const [[x, y, z]] = sitios.splice(Math.floor(Math.random() * sitios.length), 1);
        if (Math.random() > c.p * (0.4 + 0.6 * f)) continue;
        quedan--;
        const delay = clamp(2.4 + ((x - L.x) * R.rumbo[0] + (z - L.z) * R.rumbo[1]) / 14 + rand(-0.6, 0.8), 0.4, 6);
        a.play(c.name, { position: { x, y, z }, volume: c.vol * (0.5 + 0.5 * f) * lvl, delay, maxWait: Infinity });
      }
    }
  }

  /** Waves breaking near the listener: three spots of the shoreline, each on its own clock, in step with the water on screen. */
  _olas() {
    const a = this.a, mar = a.engine?.world?.mar;
    if (!this.cfg.olas || !mar || a.state.paused) return;
    const L = a.listenerPos;
    for (let i = 0; i < 3; i++) {
      const z = L.z + (i - 1) * 15, w = mar.rompe(z, 0.5); // the recording breaks half a second in
      if (w.n === this._rotas[i]) continue;
      const primera = this._rotas[i] === undefined;
      this._rotas[i] = w.n;
      const x = mar.costaEn(z);
      if (primera || Math.hypot(x - L.x, L.y, z - L.z) > 90) continue;
      a.play(this.cfg.olas, { position: { x, y: 0.3, z }, volume: this._level() * (0.35 + 0.65 * w.fuerza), pitch: 1.12 - 0.16 * w.fuerza });
    }
  }

  update(dt) {
    const a = this.a;
    if (!a.ctx || this.mode === 'off') return;
    if (this._sync()) this._applyBeds(true);
    this._olas();
    this._rachas(dt);
    this.calm = Math.min(1, this.calm + dt / 30);
    if ((this._bedT -= dt) <= 0) {
      this._bedT = 1;
      for (const [name, vol, calm] of this.cfg.beds) {
        if (!calm && this.cfg.dentro === undefined) continue;
        const v = this.beds[name];
        if (v?.playing) v.setVolume(this._bedVol(vol, calm), 0.8);
      }
    }
    if ((this._emT -= dt) <= 0) {
      this._emT = 0.25;
      this._updateEmitters();
    }
    if ((this._next -= dt) <= 0) {
      const [lo, hi] = this.cfg.every || [2.5, 7];
      this._next = this.mode === 'game' ? rand(lo, hi) : rand(4, 10);
      if (!a.state.paused) this._oneShot();
    }
  }
}
