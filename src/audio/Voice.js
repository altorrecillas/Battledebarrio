// One playing sound (source → [lowpass] → gain → [HRTF panner] → bus, + reverb send) and the voice
// manager (global/group limits, priority stealing, budgeted occlusion, air absorption).
import { GROUP_LIMITS, MAX_VOICES } from './SoundDefs.js';

const clamp = (x, a, b) => (x < a ? a : x > b ? b : x);
let _ids = 0;

/** Returned when nothing could be played, so callers never need null checks. */
export const NULL_HANDLE = Object.freeze({
  id: 0, name: null, playing: false, done: Promise.resolve(),
  stop() {}, setVolume() {}, setPitch() {}, setPosition() {},
});

function setParam(param, value, now, tc) {
  if (!param) return;
  if (tc > 0) param.setTargetAtTime(value, now, tc);
  else {
    param.cancelScheduledValues(now);
    param.setValueAtTime(value, now);
  }
}

export function setPannerPosition(p, x, y, z, now) {
  if (p.positionX) {
    // setValueAtTime keeps Chrome & Firefox in sync with the listener updates of the same frame
    p.positionX.setValueAtTime(x, now);
    p.positionY.setValueAtTime(y, now);
    p.positionZ.setValueAtTime(z, now);
  } else p.setPosition(x, y, z);
}

export class Voice {
  /**
   * @param sys   AudioSystem (ctx, buses, reverb, listener, occlusion)
   * @param name  canonical sound name; def: resolved SoundDefs entry
   */
  constructor(sys, name, def, opts, variant) {
    this.sys = sys;
    this.id = ++_ids;
    this.name = name;
    this.def = def;
    this.variant = variant;
    this.group = opts.group || def.group || 'misc';
    this.basePri = opts.priority ?? def.pri ?? 50;
    this.loop = !!opts.loop;
    this.busName = opts.bus || def.bus || 'sfx';
    const pos = opts.position;
    this.spatial = !!pos && opts.spatial !== false && def.spatial !== false;
    this.pos = this.spatial ? { x: pos.x, y: pos.y, z: pos.z } : null;
    this.follow = opts.follow || null;
    this.motion = opts.motion || null;
    this.ref = opts.ref ?? def.ref ?? 3;
    this.roll = opts.rolloff ?? def.roll ?? 1;
    this.max = opts.maxDistance ?? def.max ?? 100;
    this.air = opts.air ?? def.air ?? 1;
    this.sendAmt = opts.send ?? def.send ?? 0;
    this.occlEnabled = this.spatial && opts.occlusion !== false && def.occl !== false;
    // occlusion is a smoothed fraction 0..1 (rotating sub-rays): progressive low-pass, a few dB of level loss,
    // a little more reverb send (the occluded source is heard through the street's reverberation)
    this.occl = opts.occluded ? 0.85 : 0;
    this.occlTarget = this.occl;
    this.occluded = this.occl > 0.5;
    this.occlFreq = opts.occlusionFreq ?? def.occlFreq ?? 950;
    this._uT = 0;
    this.nextOccl = 0;
    const vr = opts.vr ?? def.vr ?? 0;
    const pr = opts.pr ?? def.pr ?? 0;
    this.vol = opts.volume ?? 1;
    this.baseGain = (def.vol ?? 1) * (vr ? 10 ** (((Math.random() * 2 - 1) * vr) / 20) : 1);
    this.rate = (opts.pitch ?? 1) * (pr ? 2 ** (((Math.random() * 2 - 1) * pr) / 12) : 1);
    this.fadeIn = opts.fadeIn || 0;
    this.offset = opts.offset || 0;
    this.pan = opts.pan;
    this.when = opts.when || 0;
    this.maxWait = opts.maxWait ?? (this.loop ? Infinity : 0.25);
    this.state = 'new';
    this.created = sys.now();
    this.startTime = 0;
    this.dist = 0;
    this._lastF = 0;
    this._lastSend = -1;
    this.nodes = null;
    this.done = new Promise((r) => (this._resolveDone = r));
    this.onEnded = opts.onEnded || null;
  }

  get playing() {
    return this.state === 'pending' || this.state === 'playing';
  }

  get priority() {
    if (!this.spatial) return this.basePri;
    return this.basePri - 15 * clamp(this.dist / this.max, 0, 1);
  }

  _position() {
    if (this.motion) {
      const p = this.motion(Math.max(0, this.sys.now() - this.startTime));
      if (p) {
        this.pos.x = p.x;
        this.pos.y = p.y;
        this.pos.z = p.z;
      }
    } else if (this.follow && this.follow.position) {
      const p = this.follow.position;
      this.pos.x = p.x;
      this.pos.y = p.y;
      this.pos.z = p.z;
    }
    return this.pos;
  }

  distance() {
    if (!this.spatial) return 0;
    const L = this.sys.listenerPos;
    const p = this._position();
    const dx = p.x - L.x, dy = p.y - L.y, dz = p.z - L.z;
    this.dist = Math.sqrt(dx * dx + dy * dy + dz * dz);
    return this.dist;
  }

  _filterFreq() {
    const fAir = 22000 / (1 + (this.air * this.dist) / 60);
    const o = this.occl;
    return o > 0.01 ? Math.min(fAir, 22000 * Math.pow(this.occlFreq / 22000, Math.pow(o, 0.8))) : fAir;
  }

  _occlGain() {
    return 1 - 0.4 * this.occl;
  }

  _sendGain() {
    return (this.sendAmt / (1 + this.dist / 60)) * (1 + 0.6 * this.occl);
  }

  /** Builds the node chain and starts playback (buffer must be decoded). */
  start(buffer) {
    const sys = this.sys;
    const ctx = sys.ctx;
    const now = ctx.currentTime;
    if (this.state === 'cancelled' || !buffer) {
      this._finish();
      return;
    }
    if (!this.loop && this.maxWait !== Infinity && sys.now() - this.created > this.maxWait) {
      this._finish(); // arrived too late to be meaningful
      return;
    }
    const src = ctx.createBufferSource();
    src.buffer = buffer;
    src.loop = this.loop;
    src.playbackRate.value = this.rate;
    const n = { src };
    let head = src;
    if (this.spatial) {
      this.distance();
      const f = ctx.createBiquadFilter();
      f.type = 'lowpass';
      f.Q.value = 0.5;
      this._lastF = this._filterFreq();
      f.frequency.value = this._lastF;
      head.connect(f);
      head = f;
      n.filter = f;
    }
    const g = ctx.createGain();
    this._lastOG = this.spatial ? this._occlGain() : 1;
    const target = this.vol * this.baseGain * this._lastOG;
    const t0 = Math.max(now, this.when || 0);
    if (this.fadeIn > 0) {
      g.gain.setValueAtTime(0, t0);
      g.gain.linearRampToValueAtTime(target, t0 + this.fadeIn);
      this._fadeEnd = t0 + this.fadeIn;
    } else g.gain.value = target;
    head.connect(g);
    n.gain = g;
    const out = sys.busInput(this.busName);
    if (this.spatial) {
      const p = ctx.createPanner();
      p.panningModel = this.dist > 120 && this.def.group !== 'gun' ? 'equalpower' : 'HRTF';
      p.distanceModel = 'inverse';
      p.refDistance = this.ref;
      p.rolloffFactor = this.roll;
      p.maxDistance = 100000;
      setPannerPosition(p, this.pos.x, this.pos.y, this.pos.z, now);
      g.connect(p);
      p.connect(out);
      n.panner = p;
      if (this.sendAmt > 0 && sys.reverbIn) {
        const s = ctx.createGain();
        this._lastSend = this._sendGain();
        s.gain.value = this._lastSend * this.vol * this.baseGain;
        n.filter.connect(s);
        s.connect(sys.reverbIn);
        n.send = s;
      }
    } else {
      let o = g;
      if (typeof this.pan === 'number' && ctx.createStereoPanner) {
        const sp = ctx.createStereoPanner();
        sp.pan.value = clamp(this.pan, -1, 1);
        g.connect(sp);
        o = sp;
        n.stereo = sp;
      }
      o.connect(out);
      if (this.sendAmt > 0 && sys.reverbIn) {
        const s = ctx.createGain();
        s.gain.value = this.sendAmt;
        g.connect(s);
        s.connect(sys.reverbIn);
        n.send = s;
      }
    }
    this.nodes = n;
    src.onended = () => this._finish();
    const dur = buffer.duration;
    let off = this.offset;
    if (this.loop) off = ((off % dur) + dur) % dur;
    else if (off >= dur) {
      this._finish();
      return;
    }
    src.start(t0, Math.max(0, off));
    this.startTime = sys.now() + (t0 - now);
    this.state = 'playing';
  }

  /** Per-frame: follow/motion, air absorption, occlusion, reverb send. */
  update(now) {
    const n = this.nodes;
    if (!n || !this.spatial || this.state !== 'playing') return;
    this.distance();
    const dt = this._uT ? Math.min(0.25, Math.max(0, now - this._uT)) : 0;
    this._uT = now;
    if (Math.abs(this.occlTarget - this.occl) > 0.005) {
      this.occl += (this.occlTarget - this.occl) * (1 - Math.exp(-dt / 0.12));
      this.occluded = this.occl > 0.5;
      const og = this._occlGain();
      if (Math.abs(og - this._lastOG) > 0.01) {
        this._lastOG = og;
        if (!(this._fadeEnd > now)) setParam(n.gain.gain, this.vol * this.baseGain * og, now, 0.05);
      }
    }
    if (n.panner && (this.follow || this.motion || this._moved)) {
      this._moved = false;
      setPannerPosition(n.panner, this.pos.x, this.pos.y, this.pos.z, now);
    }
    const f = this._filterFreq();
    if (Math.abs(f - this._lastF) > this._lastF * 0.03) {
      this._lastF = f;
      setParam(n.filter.frequency, f, now, 0.05);
    }
    if (n.send) {
      const s = this._sendGain();
      if (Math.abs(s - this._lastSend) > 0.01) {
        this._lastSend = s;
        setParam(n.send.gain, s * this.vol * this.baseGain, now, 0.1);
      }
    }
  }

  /** One occlusion sample (boolean or 0..1): updates the running estimate the voice glides to. */
  setOccluded(blocked) {
    const x = typeof blocked === 'number' ? blocked : blocked ? 1 : 0;
    this.occlTarget += (x - this.occlTarget) * 0.4;
  }

  /** Immediate occlusion (start-of-voice check, before the first buffer frame). */
  setOcclusionNow(x) {
    this.occl = this.occlTarget = x;
    this.occluded = x > 0.5;
  }

  setVolume(v, ramp = 0.05) {
    this.vol = v;
    const n = this.nodes;
    if (!n || this.state !== 'playing') return;
    const now = this.sys.ctx.currentTime;
    setParam(n.gain.gain, v * this.baseGain * (this.spatial ? this._lastOG ?? 1 : 1), now, ramp / 3);
    if (n.send) setParam(n.send.gain, (this.spatial ? this._lastSend : this.sendAmt) * v * this.baseGain, now, ramp / 3);
  }

  setPitch(r, ramp = 0.05) {
    this.rate = r;
    if (this.nodes && this.state === 'playing') setParam(this.nodes.src.playbackRate, r, this.sys.ctx.currentTime, ramp / 3);
  }

  setPosition(p) {
    if (!this.spatial || !p) return;
    this.follow = null;
    this.motion = null;
    this.pos.x = p.x;
    this.pos.y = p.y;
    this.pos.z = p.z;
    this._moved = true;
  }

  stop(fade = 0.04) {
    if (this.state === 'new' || this.state === 'pending') {
      this.state = 'cancelled';
      return;
    }
    if (this.state !== 'playing') return;
    this.state = 'stopping';
    const n = this.nodes;
    const now = this.sys.ctx.currentTime;
    try {
      n.gain.gain.cancelScheduledValues(now);
      n.gain.gain.setValueAtTime(n.gain.gain.value, now);
      n.gain.gain.setTargetAtTime(0, now, Math.max(0.005, fade / 4));
      n.src.stop(now + fade + 0.02);
    } catch {
      this._finish();
    }
  }

  _finish() {
    if (this.state === 'done') return;
    this.state = 'done';
    const n = this.nodes;
    if (n) {
      for (const k in n) {
        try {
          n[k].disconnect();
        } catch { /* already disconnected */ }
      }
      n.src.onended = null;
    }
    this.nodes = null;
    this.sys.voices.remove(this);
    this._resolveDone();
    if (this.onEnded) {
      try {
        this.onEnded(this);
      } catch (e) {
        console.error(e);
      }
    }
  }
}

export class VoiceManager {
  constructor(sys) {
    this.sys = sys;
    this.all = new Set();
    this.groups = new Map();
    this.occlBudget = 6; // line-of-sight checks per frame for running voices
    this.startBudget = 10; // checks per frame for new one-shots
    this._startChecks = 0;
    this.stolen = 0;
    this.rejected = 0;
  }

  get count() {
    return this.all.size;
  }

  _group(g) {
    let s = this.groups.get(g);
    if (!s) this.groups.set(g, (s = new Set()));
    return s;
  }

  _victim(set, pri) {
    let worst = null;
    for (const v of set) {
      if (v.state === 'stopping' || v.state === 'done') continue;
      if (!worst || v.priority < worst.priority || (v.priority === worst.priority && v.created < worst.created)) worst = v;
    }
    return worst && worst.priority <= pri ? worst : null;
  }

  /** Makes room for a voice; false if it should not play. */
  admit(voice) {
    const pri = voice.priority;
    const g = this._group(voice.group);
    const lim = GROUP_LIMITS[voice.group] ?? 8;
    let live = 0;
    for (const v of g) if (v.state !== 'stopping') live++;
    if (live >= lim) {
      const w = this._victim(g, pri);
      if (!w) {
        this.rejected++;
        return false;
      }
      w.stop(0.025);
      this.stolen++;
    }
    let total = 0;
    for (const v of this.all) if (v.state !== 'stopping') total++;
    if (total >= MAX_VOICES) {
      const w = this._victim(this.all, pri);
      if (!w) {
        this.rejected++;
        return false;
      }
      w.stop(0.025);
      this.stolen++;
    }
    this.all.add(voice);
    g.add(voice);
    return true;
  }

  remove(voice) {
    this.all.delete(voice);
    this.groups.get(voice.group)?.delete(voice);
  }

  /** One line-of-sight test for a new voice (budgeted per frame). */
  checkStart(voice) {
    if (!voice.occlEnabled || this._startChecks >= this.startBudget) return;
    this._startChecks++;
    voice.distance();
    voice.setOcclusionNow(this.sys.isOccluded(voice.pos, voice.dist) ? 0.85 : 0);
    voice.nextOccl = this.sys.now() + 0.15 + Math.random() * 0.1;
  }

  update(now, tNow) {
    this._startChecks = 0;
    let budget = this.occlBudget;
    let due = null;
    for (const v of this.all) {
      if (v.state !== 'playing') continue;
      v.update(now);
      if (v.occlEnabled && v.nextOccl <= tNow) {
        if (!due) due = [];
        due.push(v);
      }
    }
    if (due) {
      due.sort((a, b) => a.nextOccl - b.nextOccl);
      for (const v of due) {
        if (budget-- <= 0) break;
        v.setOccluded(this.sys.occlusionSample ? this.sys.occlusionSample(v) : this.sys.isOccluded(v.pos, v.dist));
        v.nextOccl = tNow + (v.loop ? 0.3 : 0.18) + Math.random() * 0.08;
      }
    }
  }

  stopAll(filter, fade = 0.1) {
    for (const v of [...this.all]) if (!filter || filter(v)) v.stop(fade);
  }
}
