// Ambience per map: stereo beds, positional loops from world.audioEmitters, and random spatial one-shots. The
// map is read from the world (world.id / world.data.id); unknown maps and the menu use DEFAULT_MAP. Reacts to
// combat: birds and cicadas go quiet after gunfire, birds take off after explosions.
//
// MAPS[id] = {
//   beds:     [[name, volume, calm?]]   calm: follows the combat calm (0.25 … 1 of the volume)
//   oneshots: [{ name, w (weight), dist [m], h [m], v (m/s, moving), calm (needs calm), vol }]
//   flee:     one-shot played above an explosion (birds taking off)
//   every:    [min, max] seconds between one-shots in game
//   emitters: positional loops the map file does not bring yet [{ sound, position, volume, radius }]
//   soloPartida: emitter sounds that stay silent in the menu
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

export const MAPS = { calle_del_sol: CALLE_DEL_SOL, albanchez: ALBANCHEZ, mp_plaza: MP_PLAZA };
export const DEFAULT_MAP = 'calle_del_sol';

const rand = (a, b) => a + Math.random() * (b - a);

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
    this.mapId = null;
    this.cfg = MAPS[DEFAULT_MAP];
  }

  /** Map config for the current world (unknown ids → default). */
  _sync() {
    const id = mapIdOf(this.a.engine?.world) || DEFAULT_MAP;
    if (id === this.mapId) return false;
    this.mapId = id;
    this.cfg = MAPS[id] || MAPS[DEFAULT_MAP];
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
    return vol * this._level() * (calm ? 0.25 + 0.75 * this.calm : 1);
  }

  _applyBeds(mapChanged = false) {
    const a = this.a;
    this._sync();
    if (!a.ctx) return;
    const lvl = this._level();
    const cfg = this.cfg;
    if (lvl > 0 && !this._preloaded.has(this.mapId)) {
      this._preloaded.add(this.mapId);
      const names = new Set([...cfg.beds.map((b) => b[0]), ...cfg.oneshots.map((o) => o.name), ...(cfg.emitters || []).map((e) => e.sound), cfg.flee]);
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

  _updateEmitters() {
    const a = this.a;
    const list = this._emitterList(a.engine?.world);
    if (!list) {
      if (this.emitters.size) this._stopEmitters();
      return;
    }
    const L = a.listenerPos;
    const active = new Set();
    for (const em of list) {
      if (!em || !em.position || !em.sound || (this.mode !== 'game' && this.cfg.soloPartida?.includes(em.sound))) continue;
      const name = a.bank.resolve(em.sound);
      if (!name) continue;
      const max = em.radius ?? a.def(name).max ?? 40;
      const p = em.position;
      const d = Math.hypot(p.x - L.x, p.y - L.y, p.z - L.z);
      let v = this.emitters.get(em);
      if (d < max) {
        active.add(em);
        if (!v || !v.playing) {
          v = a.play(name, { position: p, loop: true, volume: em.volume ?? 1, fadeIn: 1.5, offset: Math.random() * 30, maxDistance: max * 1.3 });
          this.emitters.set(em, v);
        }
      } else if (v && d > max * 1.15) {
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
    const d = rand(pick.dist[0], pick.dist[1]);
    const p = { x: L.x + Math.cos(ang) * d, y: L.y + rand(pick.h[0], pick.h[1]), z: L.z + Math.sin(ang) * d };
    const opts = { position: p, volume: pick.vol * (this.mode === 'menu' ? 0.7 : 1), maxWait: Infinity };
    if (pick.v) {
      // crosses perpendicular to the listener direction
      const side = Math.random() < 0.5 ? 1 : -1;
      const tx = -Math.sin(ang) * side;
      const tz = Math.cos(ang) * side;
      const dur = a.duration(pick.name) || 4;
      const v = pick.v;
      opts.motion = (t) => ({ x: p.x + tx * v * (t - dur / 2), y: p.y, z: p.z + tz * v * (t - dur / 2) });
    }
    a.play(pick.name, opts);
  }

  update(dt) {
    const a = this.a;
    if (!a.ctx || this.mode === 'off') return;
    if (this._sync()) this._applyBeds(true);
    this.calm = Math.min(1, this.calm + dt / 30);
    if ((this._bedT -= dt) <= 0) {
      this._bedT = 1;
      for (const [name, vol, calm] of this.cfg.beds) {
        if (!calm) continue;
        const v = this.beds[name];
        if (v?.playing) v.setVolume(this._bedVol(vol, true), 0.8);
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
