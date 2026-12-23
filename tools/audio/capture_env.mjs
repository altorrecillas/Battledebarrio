// Records the runtime's acoustic response in four synthetic spaces (headless Chromium, output muted):
// narrow street (6 m between facades), plaza (40 m), interior (6 × 6 × 3 m, zone 'interior') and an Albanchez
// lime-washed alley (4 m, map id 'albanchez'). A fake world/collision is injected into the dev page so the
// zones, probe rays, early-reflection/flutter network and per-map presets all run as in game.
// → tools/audio/_build/capture/env.wav + env.json (marks, acoustics stats per space).
// Usage: node tools/audio/capture_env.mjs [--url http://127.0.0.1:5179]
import puppeteer from 'puppeteer-core';
import { freezeViteHmr } from './no_hmr.mjs';
import fs from 'node:fs';
import path from 'node:path';

const args = process.argv.slice(2);
const BASE = args.includes('--url') ? args[args.indexOf('--url') + 1] : 'http://127.0.0.1:5179';
const OUT = path.resolve('tools/audio/_build/capture');
fs.mkdirSync(OUT, { recursive: true });

const browser = await puppeteer.launch({
  executablePath: '/usr/bin/chromium',
  args: ['--headless=new', '--mute-audio', '--autoplay-policy=no-user-gesture-required', '--disable-background-timer-throttling', '--disable-renderer-backgrounding'],
  protocolTimeout: 300000,
});
const errors = [];
try {
  const page = await browser.newPage();
  await freezeViteHmr(page);
  page.on('console', (m) => m.type() === 'error' && errors.push(m.text()));
  page.on('pageerror', (e) => errors.push(e.message));
  await page.goto(`${BASE}/dev/audio.html`, { waitUntil: 'load' });
  await page.waitForFunction('!!window.audio');
  await page.click('#unlock');
  await page.waitForFunction('window.audio.ctx && window.audio.ctx.state === "running"');
  await page.waitForFunction('window.audio.bank.stats().pending === 0', { timeout: 90000, polling: 250 });
  const result = await page.evaluate(async () => {
    const a = window.audio;
    const bus = window.bus;
    const ctx = a.ctx;
    await a.bank.preload((n) => n.startsWith('amb.'), 0);
    const L = { x: 0, y: 1.7, z: 0 };
    a.listenerPos.x = 0; a.listenerPos.y = 1.7; a.listenerPos.z = 0;
    const player = { isPlayer: true, team: 'A', alive: true, health: 100, maxHealth: 100, position: L };
    bus.emit('player:spawn', { player });
    // box room: walls at x = ±hx, z = ±hz (Infinity = open), ceiling at y = top
    const box = (hx, hz, top = Infinity) => ({
      raycast(o, d, max) {
        let best = Infinity;
        const tryPlane = (axis, w) => {
          const dd = d[axis];
          if (Math.abs(dd) < 1e-6 || !Number.isFinite(w)) return;
          const t = (w - o[axis]) / dd;
          if (t > 0 && t < best) best = t;
        };
        tryPlane('x', d.x > 0 ? hx : -hx);
        tryPlane('z', d.z > 0 ? hz : -hz);
        tryPlane('y', d.y > 0 ? top : -Infinity);
        return best <= max ? { distance: best, point: null, normal: null, surface: 'plaster' } : null;
      },
      lineOfSight: () => true,
      surfaceBelow: () => 'concrete',
    });
    const spaces = [
      { label: 'street 6 m', id: 'calle_del_sol', col: box(3, Infinity), rooms: [{ id: 's', kind: 'street', min: [-3, -1, -200], max: [3, 14, 200] }] },
      { label: 'plaza 40 m', id: 'calle_del_sol', col: box(20, 20), rooms: [{ id: 'p', kind: 'plaza', min: [-20, -1, -20], max: [20, 14, 20] }] },
      { label: 'interior 6x6x3', id: 'calle_del_sol', col: box(3, 3, 3.2), rooms: [{ id: 'i', kind: 'interior', min: [-3, 0, -3], max: [3, 3.2, 3] }] },
      { label: 'albanchez alley 4 m', id: 'albanchez', col: box(2, Infinity), rooms: [{ id: 'c', kind: 'street', min: [-2, -1, -200], max: [2, 14, 200] }] },
    ];
    const chunks = [[], []];
    const sp = ctx.createScriptProcessor(4096, 2, 2);
    a.limiter.connect(sp);
    const sink = ctx.createGain();
    sink.gain.value = 0;
    sp.connect(sink);
    sink.connect(ctx.destination);
    let rec = false;
    sp.onaudioprocess = (ev) => {
      if (!rec) return;
      for (let c = 0; c < 2; c++) chunks[c].push(new Float32Array(ev.inputBuffer.getChannelData(c)));
    };
    const marks = [];
    const stats = [];
    const sleep = (s) => new Promise((r) => setTimeout(r, s * 1000));
    let t0 = 0;
    const mark = (label) => marks.push([+(ctx.currentTime - t0).toFixed(3), label]);
    a.ambience.setMode('off');
    for (const S of spaces) {
      a.engine = { world: { id: S.id, rooms: S.rooms, audioEmitters: [] }, collision: S.col };
      await sleep(2.5); // probe + weights settle (0.25 / 0.6 s smoothing)
      if (!rec) {
        rec = true;
        t0 = ctx.currentTime;
      }
      stats.push({ label: S.label, ...a.acoustics.stats(), ir: { ...a._irKind } });
      mark(S.label + ': player AR single shots x3');
      // no brass (the casing fallback would land inside the decay being measured)
      a.router._lastFxShell = 1e12;
      for (let i = 0; i < 3; i++) {
        bus.emit('weapon:fire', { shooter: player, weaponId: 'toro_ar', origin: L, dir: { x: 0, y: 0, z: -1 }, isPlayer: true, ammo: 20 });
        await sleep(1.6);
      }
      mark(S.label + ': bot pistol 12 m x2');
      for (let i = 0; i < 2; i++) {
        bus.emit('weapon:fire', { shooter: { isPlayer: false, position: { x: 0, y: 0, z: -12 } }, weaponId: 'bravo_pistol', origin: { x: 0, y: 1.5, z: -12 }, dir: { x: 1, y: 0, z: 0 }, isPlayer: false, ammo: 5 });
        await sleep(1.4);
      }
    }
    // Albanchez ambience bed for a few seconds
    a.engine = { world: { id: 'albanchez', rooms: spaces[3].rooms, audioEmitters: [] }, collision: spaces[3].col };
    a.ambience.setMode('game');
    mark('albanchez ambience');
    await sleep(8);
    stats.push({ label: 'albanchez ambience', beds: Object.keys(a.ambience.beds), map: a.ambience.mapId });
    rec = false;
    sp.disconnect();
    const n = chunks[0].reduce((s, c) => s + c.length, 0);
    const pcm = new Int16Array(n * 2);
    let k = 0;
    for (let i = 0; i < chunks[0].length; i++) {
      const L0 = chunks[0][i], R0 = chunks[1][i];
      for (let j = 0; j < L0.length; j++) {
        pcm[k++] = Math.max(-32768, Math.min(32767, Math.round(L0[j] * 32767)));
        pcm[k++] = Math.max(-32768, Math.min(32767, Math.round(R0[j] * 32767)));
      }
    }
    const bytes = new Uint8Array(pcm.buffer);
    let bin = '';
    for (let i = 0; i < bytes.length; i += 0x8000) bin += String.fromCharCode.apply(null, bytes.subarray(i, i + 0x8000));
    return { sr: ctx.sampleRate, frames: n, marks, stats, b64: btoa(bin), audio: a.stats() };
  });
  const data = Buffer.from(result.b64, 'base64');
  const hdr = Buffer.alloc(44);
  hdr.write('RIFF', 0);
  hdr.writeUInt32LE(36 + data.length, 4);
  hdr.write('WAVE', 8);
  hdr.write('fmt ', 12);
  hdr.writeUInt32LE(16, 16);
  hdr.writeUInt16LE(1, 20);
  hdr.writeUInt16LE(2, 22);
  hdr.writeUInt32LE(result.sr, 24);
  hdr.writeUInt32LE(result.sr * 4, 28);
  hdr.writeUInt16LE(4, 32);
  hdr.writeUInt16LE(16, 34);
  hdr.write('data', 36);
  hdr.writeUInt32LE(data.length, 40);
  fs.writeFileSync(path.join(OUT, 'env.wav'), Buffer.concat([hdr, data]));
  fs.writeFileSync(path.join(OUT, 'env.json'), JSON.stringify({ sr: result.sr, frames: result.frames, marks: result.marks, stats: result.stats, audio: result.audio, errors }, null, 1));
  console.log(JSON.stringify({ seconds: result.frames / result.sr, marks: result.marks, stats: result.stats, errors }, null, 1));
} finally {
  await browser.close();
}
