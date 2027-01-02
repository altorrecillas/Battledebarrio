// Battle de Barrio — audio runtime (WebAudio). Contract: docs/ARCHITECTURE.md § Audio.
//
//   const audio = new AudioSystem({ engine, bus });   // subscribes to the game events and plays by itself
//   audio.unlock();                                     // after the first user gesture
//   audio.play(name, { position?, volume?, pitch?, loop?, bus? , ...}) → handle { stop(), setVolume(), ... }
//   audio.setListener(camera); audio.update(dt); audio.setVolumes({ master, sfx, music, ui, ambience })
//
// Graph:  voices → bus inputs (sfx → low-pass → compressor | ui | music | ambience → low-pass) → duck
//         → user volume → master → limiter → destination.  Reverb: per-voice sends → street / plaza / room
//         convolvers (procedural IRs, per-map presets) + geometric early reflections and flutter (Acoustics.js)
//         → sfx bus.  Environment weights (interior / street / plaza) come from the map zones or probe rays.
//         No three.js import: vectors are duck-typed {x,y,z}.
import { SoundBank } from './SoundBank.js';
import { soundDef } from './SoundDefs.js';
import { SOUND_FILES } from './soundManifest.js';
import { Voice, VoiceManager, NULL_HANDLE } from './Voice.js';
import { makeImpulse } from './ReverbIR.js';
import { EventRouter } from './EventRouter.js';
import { Acoustics } from './Acoustics.js';
import { AmbienceDirector } from './Ambience.js';
import { MusicDirector } from './Music.js';
import { SonidoSueltos } from './sueltos.js';

const BUSES = ['sfx', 'ui', 'music', 'ambience'];
const clamp = (x, a, b) => (x < a ? a : x > b ? b : x);

/** Preload order: interface and weapons first, long ambience last (music only when needed). */
function preloadPrio(n) {
  if (/^(foot\.(caucho|picon|mojado)|impact\.(caucho|picon|chapa))/.test(n)) return 99; // solo el Barri de Jaén: los carga su ambiente (Ambience.js, `precarga`)
  if (n.startsWith('ui.')) return 1;
  if (/\.(fire|tail|tail_plaza|tail_cal)$/.test(n) || n.startsWith('foot.') || n.startsWith('impact.') || n.startsWith('bullet.')) return 3;
  if (n.startsWith('player.') || n.startsWith('wpn.') || n.startsWith('casing.') || /^(toro_ar|chispa_smg|bravo_pistol|trueno_sg|halcon_sr)\./.test(n)) return 4;
  if (n.startsWith('explosion.') || n.startsWith('grenade.') || n.startsWith('melee.') || n.startsWith('ks.') || n.startsWith('suelto.')) return 5;
  if (n.startsWith('stinger.')) return 6;
  return 99; // amb.* and music.* load on demand
}

export class AudioSystem {
  constructor({ engine = null, bus = null, base, domUi = true, preload = true } = {}) {
    this.engine = engine;
    this.bus = bus || engine?.bus || null;
    this.bank = new SoundBank(base ? { base } : {});
    this.ctx = null;
    this.unlocked = false;
    this.volumes = { master: 0.9, sfx: 1, music: 0.45, ui: 0.8, ambience: 0.7 };
    this.camera = engine?.camera || null;
    this.listenerPos = { x: 0, y: 1.7, z: 0 };
    this.listenerFwd = { x: 0, y: 0, z: -1 };
    this.listenerUp = { x: 0, y: 1, z: 0 };
    this.voices = new VoiceManager(this);
    this.state = { paused: false, menu: false, dead: false, shock: 0, lowHealth: 0, loud: 0 };
    this.indoor = 0; // = acoustics.w.interior (kept for older callers)
    this.acoustics = new Acoustics(this);
    this.acoustics.onMapChange = (id, preset) => this._onMapChange(id, preset);
    this.acoustics.onOpen = (kind) => this._setIR('plaza', kind, this.revPlaza);
    this._irKind = {};
    this._irs = new Map(); // impulses already made
    this._perf = { ms: 0, max: 0, n: 0 };
    this._ducks = { sfx: [1, 0], music: [1, 0], ambience: [1, 0] };
    this._mix = {};
    this._bags = new Map();
    this._recent = new Map();
    this._pruneT = 0;
    this._sched = [];
    this._warned = new Set();
    this._uiT = -1;
    this._los = { x: 0, y: 0, z: 0 };
    this._losA = { x: 0, y: 0, z: 0 };
    this._domOffs = [];
    this.router = new EventRouter(this);
    this.ambience = new AmbienceDirector(this);
    this.music = new MusicDirector(this);
    this.sueltos = this.bus?.on ? new SonidoSueltos(this, this.bus) : null;
    if (this.bus?.on) this.router.attach(this.bus);
    if (domUi && typeof document !== 'undefined') this._installDomUi();
    if (preload) this.preloadAll();
  }

  /** Every sound a match needs: decoded in the background before the first gesture (OfflineAudioContext), most important first. */
  preloadAll() {
    const names = this.bank.names().filter((n) => preloadPrio(n) < 99);
    names.sort((a, b) => preloadPrio(a) - preloadPrio(b));
    for (const n of names) this.bank.load(n, preloadPrio(n) + 10);
  }

  // ------------------------------------------------------------------ context & graph
  _initContext() {
    const AC = globalThis.AudioContext || globalThis.webkitAudioContext;
    if (!AC) return null;
    let ctx;
    try {
      ctx = new AC({ latencyHint: 'interactive' });
    } catch {
      ctx = new AC();
    }
    this.ctx = ctx;
    this.bank.setContext(ctx);

    const g = (v = 1) => {
      const n = ctx.createGain();
      n.gain.value = v;
      return n;
    };
    const lp = () => {
      const f = ctx.createBiquadFilter();
      f.type = 'lowpass';
      f.frequency.value = 22000;
      f.Q.value = 0.6;
      return f;
    };
    // master: soft bus compression for big fights, then a brick-wall-ish limiter
    this.master = g(this.volumes.master);
    const limiter = ctx.createDynamicsCompressor();
    limiter.threshold.value = -1.5;
    limiter.knee.value = 0;
    limiter.ratio.value = 20;
    limiter.attack.value = 0.001;
    limiter.release.value = 0.12;
    this.master.connect(limiter);
    limiter.connect(ctx.destination);
    this.limiter = limiter;

    this.buses = {};
    for (const name of BUSES) {
      const input = g(1);
      const filter = name === 'sfx' || name === 'ambience' ? lp() : null;
      const duck = g(1);
      const out = g(this._userVol(name));
      let head = input;
      if (filter) {
        head.connect(filter);
        head = filter;
      }
      if (name === 'sfx') {
        const comp = ctx.createDynamicsCompressor();
        comp.threshold.value = -16;
        comp.knee.value = 8;
        comp.ratio.value = 3;
        comp.attack.value = 0.003;
        comp.release.value = 0.25;
        head.connect(comp);
        head = comp;
        // fixed headroom: every bank file is mastered hot
        const pad = g(0.71);
        head.connect(pad);
        head = pad;
      }
      head.connect(duck);
      duck.connect(out);
      out.connect(this.master);
      this.buses[name] = { input, filter, duck, out };
    }

    // environmental reverb (sends from positional voices); return into the sfx bus (gets muffled too):
    // three convolvers (narrow street, plaza, interior) weighted by where the listener is, plus the geometric
    // early reflections / flutter network of Acoustics.js
    this.reverbIn = g(1);
    this.revStreet = g(0.32);
    this.revPlaza = g(0);
    this.revRoom = g(0);
    this._conv = {};
    const P = this.acoustics.preset;
    this._setIR('street', P.street, this.revStreet);
    this._setIR('plaza', P.plaza, this.revPlaza);
    this._setIR('room', P.room, this.revRoom);
    this._irBarranco(P);
    this.revStreet.connect(this.buses.sfx.input);
    this.revPlaza.connect(this.buses.sfx.input);
    this.revRoom.connect(this.buses.sfx.input);
    try {
      this.acoustics.build(ctx, this.reverbIn, this.buses.sfx.input);
    } catch (e) {
      console.warn('[audio] early reflections', e);
    }

    // keep retrying resume() on later gestures if the browser refused the first one
    if (ctx.state !== 'running' && typeof window !== 'undefined') {
      const retry = () => {
        ctx.resume().catch(() => {});
        if (ctx.state === 'running') this._removeRetry?.();
      };
      window.addEventListener('pointerdown', retry, true);
      window.addEventListener('keydown', retry, true);
      this._removeRetry = () => {
        window.removeEventListener('pointerdown', retry, true);
        window.removeEventListener('keydown', retry, true);
        this._removeRetry = null;
      };
      ctx.addEventListener?.('statechange', () => {
        if (ctx.state === 'running') {
          this._removeRetry?.();
          this._onRunning();
        }
      });
    }
    return ctx;
  }

  /** (Re)builds one environmental convolver with a ReverbIR preset; the old node is swapped out. */
  _setIR(slot, kind, out) {
    const ctx = this.ctx;
    if (!ctx || this._irKind[slot] === kind) return;
    let conv;
    try {
      conv = ctx.createConvolver();
      conv.normalize = false;
      if (!this._irs.has(kind)) this._irs.set(kind, makeImpulse(ctx, kind));
      conv.buffer = this._irs.get(kind);
    } catch (e) {
      console.warn('[audio] reverb IR', kind, e);
      return;
    }
    this.reverbIn.connect(conv);
    conv.connect(out);
    const old = this._conv[slot];
    if (old) {
      try {
        this.reverbIn.disconnect(old);
        old.disconnect();
      } catch { /* already gone */ }
    }
    this._conv[slot] = conv;
    this._irKind[slot] = kind;
  }

  /** The ravine's impulse is made beforehand, not in the middle of a match. */
  _irBarranco({ barranco }) {
    if (barranco && !this._irs.has(barranco)) this._irs.set(barranco, makeImpulse(this.ctx, barranco));
  }

  _onMapChange(id, preset) {
    if (this.ctx) {
      this._setIR('street', preset.street, this.revStreet);
      this._setIR('plaza', preset.plaza, this.revPlaza);
      this._setIR('room', preset.room, this.revRoom);
      this._irBarranco(preset);
    }
    this.ambience.onMapChange?.(id);
  }

  /** Call from a user gesture (click/key). Safe to call many times. */
  unlock() {
    if (!this.ctx && !this._initContext()) return Promise.resolve(false);
    const ctx = this.ctx;
    if (ctx.state === 'running') {
      this._onRunning();
      return Promise.resolve(true);
    }
    let p;
    try {
      p = ctx.resume();
    } catch {
      p = null;
    }
    // some browsers start running synchronously
    if (ctx.state === 'running') this._onRunning();
    return Promise.resolve(p)
      .then(() => {
        if (ctx.state === 'running') this._onRunning();
        return ctx.state === 'running';
      })
      .catch(() => false);
  }

  _onRunning() {
    if (this.unlocked) return;
    this.unlocked = true;
    this.music.onUnlock();
    this.ambience.onUnlock();
  }

  now() {
    return this.ctx ? this.ctx.currentTime : (typeof performance !== 'undefined' ? performance.now() / 1000 : 0);
  }

  busInput(name) {
    return (this.buses[name] || this.buses.sfx).input;
  }

  def(name) {
    return soundDef(this.bank.resolve(name) || name);
  }

  duration(name, variant = 0) {
    const info = this.bank.info(name);
    return info ? info.dur[variant] ?? info.dur[0] : 0;
  }

  has(name) {
    return !!this.bank.resolve(name);
  }

  // ------------------------------------------------------------------ playback
  _variant(name, count) {
    if (count <= 1) return 0;
    let bag = this._bags.get(name);
    if (!bag) this._bags.set(name, (bag = { items: [], last: -1 }));
    if (!bag.items.length) {
      const it = [...Array(count).keys()];
      for (let i = it.length - 1; i > 0; i--) {
        const j = (Math.random() * (i + 1)) | 0;
        [it[i], it[j]] = [it[j], it[i]];
      }
      if (it[it.length - 1] === bag.last) [it[0], it[it.length - 1]] = [it[it.length - 1], it[0]];
      bag.items = it;
    }
    const v = bag.items.pop();
    bag.last = v;
    return v;
  }

  /**
   * Plays a sound by name or alias.
   * opts: position {x,y,z} (→ HRTF 3D), volume, pitch (rate multiplier), loop, bus, delay (s), when (ctx time),
   *       offset (s), fadeIn (s), follow (object with .position), motion (t → {x,y,z}), priority, variant,
   *       ref / rolloff / maxDistance, send, occlusion:false, occluded (skip the LOS test), pan (2D −1..1)
   */
  play(name, opts = {}) {
    if (!this.ctx) return NULL_HANDLE;
    const n = this.bank.resolve(name);
    if (!n) {
      if (name && !this._warned.has(name)) {
        this._warned.add(name);
        console.warn('[audio] unknown sound', name);
      }
      return NULL_HANDLE;
    }
    const info = SOUND_FILES[n];
    const def = soundDef(n);
    const now = this.ctx.currentTime;
    const pos = opts.position;
    const spatial = !!pos && opts.spatial !== false && def.spatial !== false;
    const loop = opts.loop ?? info.loop;
    if (spatial && !loop) {
      const L = this.listenerPos;
      const d = Math.hypot(pos.x - L.x, pos.y - L.y, pos.z - L.z);
      if (d > (opts.maxDistance ?? def.max ?? 1e9)) return NULL_HANDLE;
    }
    const cd = opts.cooldown ?? def.cooldown ?? 0;
    if (cd > 0 && !loop) {
      const key = spatial ? `${n}@${Math.round(pos.x * 2)},${Math.round(pos.y * 2)},${Math.round(pos.z * 2)}` : n;
      const last = this._recent.get(key);
      if (last !== undefined && now - last < cd) return NULL_HANDLE;
      this._recent.set(key, now);
    }
    const variant = opts.variant ?? this._variant(n, info.files.length);
    const o = Object.assign({}, opts, { loop });
    if (!spatial) o.position = null;
    if (opts.delay && !opts.when) o.when = now + opts.delay;
    const v = new Voice(this, n, def, o, variant);
    if (!this.voices.admit(v)) return NULL_HANDLE;
    if (opts.occluded === undefined) this.voices.checkStart(v);
    const buf = this.bank.buffer(n, variant);
    if (buf) v.start(buf);
    else {
      v.state = 'pending';
      this.bank.loadVariant(n, variant, 0).then((b) => {
        if (v.state === 'pending') v.start(b);
        else if (v.state === 'cancelled') v._finish();
      });
    }
    return v;
  }

  stop(handle, fade) {
    handle?.stop?.(fade);
  }

  stopAll(fade = 0.1) {
    this.voices.stopAll(null, fade);
  }

  /** Interface sound with click de-duplication (bus ui:* events and DOM clicks may both fire). */
  uiSound(kind, volume = 1) {
    if (!this.ctx) return NULL_HANDLE;
    if (kind !== 'hover' && kind !== 'slider') {
      const t = this.ctx.currentTime;
      if (t - this._uiT < 0.06) return NULL_HANDLE;
      this._uiT = t;
    }
    return this.play('ui.' + kind, { volume });
  }

  /** Runs fn after `delay` seconds of audio time (checked every frame). */
  schedule(delay, fn) {
    this._sched.push({ at: this.now() + delay, fn });
  }

  preload(which, prio = 5) {
    return this.bank.preload(which, prio);
  }

  // ------------------------------------------------------------------ listener, occlusion, environment
  setListener(camera) {
    this.camera = camera || null;
  }

  _updateListener() {
    const cam = this.camera || this.engine?.camera;
    const e = cam?.matrixWorld?.elements;
    if (!e) return;
    const P = this.listenerPos, F = this.listenerFwd, U = this.listenerUp;
    let fx = -e[8], fy = -e[9], fz = -e[10];
    let fl = Math.hypot(fx, fy, fz) || 1;
    let ux = e[4], uy = e[5], uz = e[6];
    let ul = Math.hypot(ux, uy, uz) || 1;
    fx /= fl; fy /= fl; fz /= fl;
    ux /= ul; uy /= ul; uz /= ul;
    const moved = P.x !== e[12] || P.y !== e[13] || P.z !== e[14] || F.x !== fx || F.y !== fy || F.z !== fz || U.x !== ux || U.y !== uy || U.z !== uz;
    P.x = e[12]; P.y = e[13]; P.z = e[14];
    F.x = fx; F.y = fy; F.z = fz;
    U.x = ux; U.y = uy; U.z = uz;
    if (!moved || !this.ctx) return;
    const L = this.ctx.listener;
    const t = this.ctx.currentTime;
    if (L.positionX) {
      L.positionX.setValueAtTime(P.x, t);
      L.positionY.setValueAtTime(P.y, t);
      L.positionZ.setValueAtTime(P.z, t);
      L.forwardX.setValueAtTime(fx, t);
      L.forwardY.setValueAtTime(fy, t);
      L.forwardZ.setValueAtTime(fz, t);
      L.upX.setValueAtTime(ux, t);
      L.upY.setValueAtTime(uy, t);
      L.upZ.setValueAtTime(uz, t);
    } else {
      // Firefox: no AudioParams on the listener
      L.setPosition(P.x, P.y, P.z);
      L.setOrientation(fx, fy, fz, ux, uy, uz);
    }
  }

  /** True when level geometry blocks the straight line listener → p (no collision → never). */
  isOccluded(p, d) {
    const col = this.engine?.collision;
    if (!col || typeof col.lineOfSight !== 'function' || !p) return false;
    if (d === undefined) d = Math.hypot(p.x - this.listenerPos.x, p.y - this.listenerPos.y, p.z - this.listenerPos.z);
    if (d < 0.8) return false;
    this._los.x = p.x;
    this._los.y = p.y + 0.25;
    this._los.z = p.z;
    try {
      return !col.lineOfSight(this.listenerPos, this._los);
    } catch {
      return false;
    }
  }

  /**
   * One occlusion sample for a running voice (0 = clear … 1 = blocked). Rotates between four rays so that the
   * voice's smoothed estimate is a fraction: direct, over a low obstacle, and two side-offset paths at the source
   * (sound bending round a corner). A blocked direct path that can pass through an opening of the zones (doors,
   * arches — only if the map exports them) counts as partly open.
   */
  occlusionSample(v) {
    const col = this.engine?.collision;
    const p = v.pos;
    if (!col || typeof col.lineOfSight !== 'function' || !p) return 0;
    const L = this.listenerPos;
    const d = v.dist;
    if (d < 0.8) return 0;
    const k = (v._ray = ((v._ray ?? -1) + 1) % 4);
    const A = this._losA, B = this._los;
    A.x = L.x; A.y = L.y; A.z = L.z;
    B.x = p.x; B.y = p.y + 0.25; B.z = p.z;
    if (k === 1) {
      A.y += 1.2;
      B.y += 1.6;
    } else if (k >= 2) {
      const dx = p.x - L.x, dz = p.z - L.z;
      const l = Math.hypot(dx, dz) || 1;
      const s = (k === 2 ? 1 : -1) * Math.min(2.2, 0.6 + d * 0.04);
      B.x += (-dz / l) * s;
      B.z += (dx / l) * s;
    }
    let blocked;
    try {
      blocked = !col.lineOfSight(A, B);
    } catch {
      return 0;
    }
    if (blocked && k === 0) {
      const t = this._portal(col, p);
      if (t >= 0) return t;
    }
    return blocked ? 1 : 0;
  }

  /** Path listener → opening → source through a door / arch of the listener's or the source's zone. */
  _portal(col, p) {
    const ac = this.acoustics;
    if (!ac.zones.length) return -1;
    const zl = ac.zone;
    const zs = ac.zoneAt(p);
    if (zl === zs) return -1;
    const ops = [];
    if (zl?.openings?.length) ops.push(...zl.openings);
    if (zs?.openings?.length) ops.push(...zs.openings);
    if (!ops.length) return -1;
    const L = this.listenerPos;
    ops.sort((a, b) => Math.hypot(a.x - L.x, a.z - L.z) - Math.hypot(b.x - L.x, b.z - L.z));
    const B = this._los;
    B.x = p.x; B.y = p.y + 0.25; B.z = p.z;
    for (let i = 0; i < Math.min(2, ops.length); i++) {
      try {
        if (col.lineOfSight(L, ops[i]) && col.lineOfSight(ops[i], B)) return 0.45;
      } catch {
        return -1;
      }
    }
    return -1;
  }

  // ------------------------------------------------------------------ mix state
  _userVol(name) {
    const v = this.volumes[name];
    return clamp(typeof v === 'number' ? v : 1, 0, 1.5);
  }

  setVolumes(v = {}) {
    for (const k of ['master', ...BUSES]) if (typeof v[k] === 'number') this.volumes[k] = v[k];
    if (!this.ctx) return;
    const t = this.ctx.currentTime;
    this.master.gain.setTargetAtTime(this._userVol('master'), t, 0.03);
    for (const name of BUSES) this.buses[name].out.gain.setTargetAtTime(this._userVol(name), t, 0.03);
  }

  /** Temporarily lowers a bus to `level` for `seconds` (recovers smoothly). */
  duck(bus, level, seconds) {
    const d = this._ducks[bus];
    if (!d) return;
    const until = this.now() + seconds;
    if (level < d[0] || this.now() > d[1]) d[0] = level;
    d[1] = Math.max(d[1], until);
  }

  /** Loudness of what just happened near the listener (0..1): ducks the ambience bed. */
  noteLoud(x) {
    this.state.loud = Math.max(this.state.loud, x);
  }

  /** Explosion concussion: muffled world + ringing. s: 0..1 */
  shellShock(s, delay = 0) {
    const st = this.state;
    st.shock = Math.max(st.shock, clamp(s, 0, 1));
    if (s > 0.3) this.play('player.tinnitus', { volume: 0.2 + 0.5 * s, delay, cooldown: 1 });
  }

  _setParam(key, param, value, tc) {
    if (this._mix[key] !== undefined && Math.abs(this._mix[key] - value) <= Math.abs(value) * 0.01 + 1e-4) return;
    this._mix[key] = value;
    param.setTargetAtTime(value, this.ctx.currentTime, tc);
  }

  _updateMix(dt) {
    const st = this.state;
    const now = this.ctx.currentTime;
    st.shock = Math.max(0, st.shock - dt / 3);
    st.loud = Math.max(0, st.loud - dt * 0.8);
    const duckOf = (b) => {
      const d = this._ducks[b];
      if (now > d[1]) d[0] = Math.min(1, d[0] + dt * 0.8);
      return d[0];
    };
    // sfx: low-pass for pause / death / concussion / low health
    let f = 22000;
    if (st.paused) f = Math.min(f, 800);
    if (st.dead) f = Math.min(f, 650);
    if (st.shock > 0) f = Math.min(f, 22000 * Math.pow(350 / 22000, Math.min(1, st.shock * 1.3)));
    if (st.lowHealth > 0) f = Math.min(f, 22000 * Math.pow(6000 / 22000, st.lowHealth));
    this._setParam('sfxF', this.buses.sfx.filter.frequency, f, f < this._mix.sfxF ? 0.03 : 0.25);
    const sfxDuck = (st.paused ? 0.5 : 1) * (st.dead ? 0.7 : 1) * (1 - 0.45 * st.shock) * duckOf('sfx');
    this._setParam('sfxD', this.buses.sfx.duck.gain, sfxDuck, 0.08);
    // ambience: muffled when paused, ducked by nearby action
    this._setParam('ambF', this.buses.ambience.filter.frequency, st.paused ? 900 : st.shock > 0.2 ? 600 : 22000, 0.2);
    const ambDuck = (st.paused ? 0.5 : 1) * (1 - 0.5 * st.loud) * (1 - 0.6 * st.shock) * duckOf('ambience');
    this._setParam('ambD', this.buses.ambience.duck.gain, ambDuck, 0.25);
    this._setParam('musD', this.buses.music.duck.gain, duckOf('music'), 0.3);
    // reverb character follows the listener: narrow street ↔ plaza ↔ interior (Acoustics.js weights)
    const W = this.acoustics.w;
    this.indoor = W.interior;
    this._setParam('revS', this.revStreet.gain, 0.32 * W.street + 0.035 * W.interior, 0.2);
    this._setParam('revP', this.revPlaza.gain, 0.3 * W.plaza, 0.2);
    this._setParam('revR', this.revRoom.gain, 0.4 * W.interior, 0.2);
  }

  update(dt = 1 / 60) {
    if (!this.ctx) return;
    const t0 = typeof performance !== 'undefined' ? performance.now() : 0;
    dt = Math.min(Math.max(dt || 0, 0), 0.25);
    const now = this.ctx.currentTime;
    this._updateListener();
    this.sueltos?.update(dt);
    try {
      this.acoustics.update(dt);
    } catch (e) {
      console.error('[audio] acoustics', e);
    }
    try {
      this.router.update(dt);
      this.ambience.update(dt);
      this.music.update(dt);
    } catch (e) {
      console.error('[audio] update', e);
    }
    this.voices.update(now, now);
    if (this._sched.length) {
      const due = [];
      this._sched = this._sched.filter((s) => (s.at <= now + 0.01 ? (due.push(s), false) : true));
      for (const s of due) {
        try {
          s.fn();
        } catch (e) {
          console.error('[audio] scheduled', e);
        }
      }
    }
    this._updateMix(dt);
    if ((this._pruneT -= dt) <= 0) {
      this._pruneT = 2;
      for (const [k, t] of this._recent) if (now - t > 2) this._recent.delete(k);
    }
    if (t0) {
      const ms = performance.now() - t0;
      const pf = this._perf;
      pf.ms += (ms - pf.ms) * 0.05;
      pf.max = Math.max(pf.max * 0.995, ms);
      pf.n++;
    }
  }

  // ------------------------------------------------------------------ DOM interface sounds
  _installDomUi() {
    const SEL = 'button, [role="button"], a[href], .btn, [data-sfx], select, summary, input[type="checkbox"], input[type="radio"], input[type="range"]';
    const pick = (t) => (t && t.closest ? t.closest(SEL) : null);
    const muted = (el) => el.closest('[data-sfx="none"]') || el.disabled || el.getAttribute('aria-disabled') === 'true';
    let hover = null;
    let sliderT = 0;
    const onOver = (ev) => {
      const el = pick(ev.target);
      if (el === hover) return;
      hover = el;
      if (!el || muted(el) || el.matches('input[type="range"]')) return;
      this.uiSound('hover', 0.55);
    };
    const onClick = (ev) => {
      const el = pick(ev.target);
      if (!el || muted(el) || el.matches('input[type="range"]')) return;
      let s = el.dataset?.sfx;
      if (!s) {
        const txt = (el.textContent || el.getAttribute('aria-label') || '').trim().toLowerCase();
        if (el.matches('input[type="checkbox"], input[type="radio"]')) s = 'toggle';
        else if (el.matches('[data-back], .back, .btn-back') || /^(volver|atr[aá]s|back|cancelar|cancel|cerrar|close|salir)\b/.test(txt)) s = 'back';
        else if (el.matches('[data-confirm], .primary, .btn-primary, [type="submit"]') || /^(jugar|play|empezar|start|aceptar|confirmar|continuar|reanudar)\b/.test(txt)) s = 'confirm';
        else s = 'click';
      }
      this.uiSound(s);
    };
    const onInput = (ev) => {
      const el = ev.target;
      if (!el?.matches?.('input[type="range"]') || muted(el)) return;
      const t = performance.now();
      if (t - sliderT < 70) return;
      sliderT = t;
      this.uiSound('slider', 0.6);
    };
    const add = (type, fn) => {
      document.addEventListener(type, fn, { passive: true });
      this._domOffs.push(() => document.removeEventListener(type, fn));
    };
    add('pointerover', onOver);
    add('click', onClick);
    add('input', onInput);
  }

  // ------------------------------------------------------------------ misc
  stats() {
    const groups = {};
    for (const [g, s] of this.voices.groups) if (s.size) groups[g] = s.size;
    return {
      state: this.ctx?.state || 'none',
      voices: this.voices.count,
      groups,
      stolen: this.voices.stolen,
      rejected: this.voices.rejected,
      indoor: +this.indoor.toFixed(2),
      acoustics: this.acoustics.stats(),
      updateMs: +this._perf.ms.toFixed(3),
      updateMaxMs: +this._perf.max.toFixed(3),
      ...this.bank.stats(),
    };
  }

  dispose() {
    this.router.detach();
    this.sueltos?.dispose();
    for (const off of this._domOffs) off();
    this._domOffs.length = 0;
    this._removeRetry?.();
    this.voices.stopAll(null, 0.02);
    try {
      this.ctx?.close();
    } catch { /* ignore */ }
    this.ctx = null;
  }
}

export default AudioSystem;
