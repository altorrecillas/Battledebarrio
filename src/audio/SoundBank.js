// Lazy loading + decode cache for the generated sound bank (public/assets/audio, see soundManifest.js).
// Works before the AudioContext exists: decoding then goes through an OfflineAudioContext, and an
// AudioBuffer can be played by any context. Requests are prioritised (lower = sooner).
import { SOUND_FILES, SOUND_ALIASES } from './soundManifest.js';
import { soundDef } from './SoundDefs.js';
import { descarga } from '../core/descarga.js';

const RETRY = 10e3; // ms until what the network cut is asked for again
const DEFAULT_BASE = ((typeof import.meta !== 'undefined' && import.meta.env && import.meta.env.BASE_URL) || '/') + 'assets/audio/';

export class SoundBank {
  constructor({ base = DEFAULT_BASE, concurrency = 6 } = {}) {
    this.base = base;
    this.concurrency = concurrency;
    this.ctx = null;
    this._decoders = new Map(); // sampleRate -> OfflineAudioContext
    this.buffers = new Map(); // file -> AudioBuffer
    this.jobs = new Map(); // file -> { promise, prio, started }
    this.queue = [];
    this.active = 0;
    this.failed = new Set(); // missing or broken: never asked again
    this.cut = new Map(); // file -> job, lost to a network cut: asked again until they arrive
    globalThis.addEventListener?.('online', () => this._retry());
    this.bytes = 0;
    this.decodedBytes = 0;
  }

  /** Canonical name for a sound name or alias (null if unknown). */
  resolve(name) {
    if (!name) return null;
    if (SOUND_FILES[name]) return name;
    const a = SOUND_ALIASES[name];
    return a && SOUND_FILES[a] ? a : null;
  }

  info(name) {
    const n = this.resolve(name);
    return n ? SOUND_FILES[n] : null;
  }

  names() {
    return Object.keys(SOUND_FILES);
  }

  setContext(ctx) {
    this.ctx = ctx;
  }

  _decoder(rate) {
    const Off = globalThis.OfflineAudioContext || globalThis.webkitOfflineAudioContext;
    // decode at the requested rate (24 kHz for band-limited long sounds) — the real context resamples on playback
    if (!rate && this.ctx) return this.ctx;
    const sr = rate || 48000;
    let d = this._decoders.get(sr);
    if (!d && Off) {
      try {
        d = new Off(2, 1, sr);
      } catch {
        d = null;
      }
      if (d) this._decoders.set(sr, d);
    }
    return d || this.ctx;
  }

  /** Buffer for variant i of a sound, or null when not decoded yet (call load()). */
  buffer(name, i = 0) {
    const n = this.resolve(name);
    if (!n) return null;
    const f = SOUND_FILES[n].files[i];
    return (f && this.buffers.get(f)) || null;
  }

  isLoaded(name) {
    const n = this.resolve(name);
    if (!n) return false;
    return SOUND_FILES[n].files.every((f) => this.buffers.has(f) || this.failed.has(f));
  }

  /** Loads every variant of a sound. Resolves to the decoded buffers (missing ones as null). */
  load(name, prio = 5) {
    const n = this.resolve(name);
    if (!n) return Promise.resolve([]);
    const rate = soundDef(n).sr || 0;
    return Promise.all(SOUND_FILES[n].files.map((f) => this._loadFile(f, prio, rate)));
  }

  /** Loads only one variant (fast path for the first play). */
  loadVariant(name, i, prio = 0) {
    const n = this.resolve(name);
    if (!n) return Promise.resolve(null);
    const f = SOUND_FILES[n].files[i];
    return f ? this._loadFile(f, prio, soundDef(n).sr || 0) : Promise.resolve(null);
  }

  /** Background preload: names (or a predicate on names), lower prio first. */
  preload(which, prio = 8) {
    const list = typeof which === 'function' ? this.names().filter(which) : [].concat(which || []);
    return Promise.all(list.map((n) => this.load(n, prio)));
  }

  /** Drops decoded buffers of a sound (e.g. the menu theme while playing). */
  unload(name) {
    const n = this.resolve(name);
    if (!n) return;
    for (const f of SOUND_FILES[n].files) {
      const b = this.buffers.get(f);
      if (b) this.decodedBytes -= b.length * b.numberOfChannels * 4;
      this.buffers.delete(f);
      if (this.jobs.get(f)?.done) this.jobs.delete(f);
    }
  }

  _loadFile(file, prio, rate) {
    if (this.buffers.has(file)) return Promise.resolve(this.buffers.get(file));
    if (this.failed.has(file)) return Promise.resolve(null);
    let job = this.jobs.get(file);
    if (job) {
      if (prio < job.prio && !job.started) {
        job.prio = prio;
        this.queue.sort((a, b) => a.prio - b.prio);
      }
      return job.promise;
    }
    job = { file, prio, rate, started: false, done: false };
    job.promise = new Promise((resolve) => {
      job.resolve = resolve;
    });
    this.jobs.set(file, job);
    this.queue.push(job);
    this.queue.sort((a, b) => a.prio - b.prio);
    this._pump();
    return job.promise;
  }

  _pump() {
    while (this.active < this.concurrency && this.queue.length) {
      const job = this.queue.shift();
      job.started = true;
      this.active++;
      this._fetchDecode(job)
        .then((buf) => {
          if (buf) {
            this.buffers.set(job.file, buf);
            this.decodedBytes += buf.length * buf.numberOfChannels * 4;
            this.cut.delete(job.file);
          } else if (job.cut) {
            this.jobs.delete(job.file);
            this.cut.set(job.file, job);
            this._timer ??= setTimeout(() => this._retry(), RETRY);
          } else {
            this.failed.add(job.file);
          }
          job.done = true;
          job.resolve(buf || null);
        })
        .finally(() => {
          this.active--;
          this._pump();
        });
    }
  }

  /** Whoever asked for these has already been told null (a late shot is worse than none), but the next one will sound. */
  _retry() {
    clearTimeout(this._timer);
    this._timer = null;
    for (const { file, prio, rate } of this.cut.values()) this._loadFile(file, prio, rate);
  }

  async _fetchDecode(job) {
    try {
      const data = await descarga(this.base + job.file, 'arrayBuffer', { fondo: true });
      this.bytes += data.byteLength;
      const dec = this._decoder(job.rate);
      if (!dec) return null;
      return await new Promise((resolve, reject) => {
        const p = dec.decodeAudioData(data, resolve, reject);
        if (p && typeof p.then === 'function') p.then(resolve, reject);
      });
    } catch (e) {
      job.cut = !!e?.corte;
      if (!this.cut.has(job.file)) console.warn('[audio] could not load', job.file, e?.message || e);
      return null;
    }
  }

  stats() {
    return {
      files: this.buffers.size,
      failed: this.failed.size,
      pending: this.queue.length + this.active,
      downloadedKB: Math.round(this.bytes / 1024),
      decodedMB: +(this.decodedBytes / 1048576).toFixed(1),
    };
  }
}
