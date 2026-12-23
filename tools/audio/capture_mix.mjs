// Records the AudioSystem's master output while a scripted combat scenario plays (headless Chromium,
// output muted) → tools/audio/_build/capture/scenario.wav, for objective checks of the runtime mix.
// Usage: node tools/audio/capture_mix.mjs [--url http://127.0.0.1:5177]
import puppeteer from 'puppeteer-core';
import { freezeViteHmr } from './no_hmr.mjs';
import fs from 'node:fs';
import path from 'node:path';

const args = process.argv.slice(2);
const BASE = args.includes('--url') ? args[args.indexOf('--url') + 1] : 'http://127.0.0.1:5177';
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
  // wait for the preload (everything but ambience/music)
  await page.waitForFunction('window.audio.bank.stats().pending === 0', { timeout: 60000, polling: 250 });
  const result = await page.evaluate(async () => {
    const a = window.audio;
    const bus = window.bus;
    const ctx = a.ctx;
    await a.bank.preload((n) => n.startsWith('amb.'), 0);
    const L = { x: 0, y: 1.7, z: 0 };
    const at = (d, ang = 0.6, y = 1.5) => ({ x: Math.sin(ang) * d, y, z: -Math.cos(ang) * d });
    const norm = (v) => {
      const l = Math.hypot(v.x, v.y, v.z);
      return { x: v.x / l, y: v.y / l, z: v.z / l };
    };
    const player = { isPlayer: true, team: 'A', alive: true, health: 100, maxHealth: 100, position: L };
    const bot = { isPlayer: false, team: 'B', position: at(20) };
    bus.emit('player:spawn', { player });
    // tap the master output
    const chunks = [[], []];
    const sp = ctx.createScriptProcessor(4096, 2, 2);
    a.limiter.connect(sp);
    const sink = ctx.createGain();
    sink.gain.value = 0;
    sp.connect(sink);
    sink.connect(ctx.destination);
    let rec = true;
    sp.onaudioprocess = (ev) => {
      if (!rec) return;
      for (let c = 0; c < 2; c++) chunks[c].push(new Float32Array(ev.inputBuffer.getChannelData(c)));
    };
    const marks = [];
    const t0 = ctx.currentTime;
    const sleep = (s) => new Promise((r) => setTimeout(r, s * 1000));
    const mark = (label) => marks.push([+(ctx.currentTime - t0).toFixed(2), label]);
    const fire = (wid, o, miss = 3) => {
      // the router sanity-checks the muzzle against the shooter's position (> 4 m → uses the bot's position)
      bot.position = { x: o.x, y: o.y - 1.5, z: o.z };
      const tgt = { x: L.x + miss, y: L.y, z: L.z };
      bus.emit('weapon:fire', { shooter: bot, weaponId: wid, origin: o, dir: norm({ x: tgt.x - o.x, y: tgt.y - o.y, z: tgt.z - o.z }), isPlayer: false, ammo: 5 });
    };
    a.ambience.setMode('game');
    mark('ambience beds');
    await sleep(4);
    // no random ambience one-shots from here on (beds keep playing): they would pollute the per-segment levels
    a.ambience._next = 1e9;
    mark('player footsteps concrete');
    for (let i = 0; i < 6; i++) {
      bus.emit('footstep', { entity: player, position: L, surface: 'concrete', speed: 4, isPlayer: true });
      await sleep(0.42);
    }
    await sleep(0.5);
    mark('player AR burst x12');
    for (let i = 0; i < 12; i++) {
      bus.emit('weapon:fire', { shooter: player, weaponId: 'toro_ar', origin: L, dir: { x: 0, y: 0, z: -1 }, isPlayer: true, ammo: 20 });
      await sleep(0.092);
    }
    await sleep(1.5);
    mark('bot AR 20 m x3');
    for (let i = 0; i < 3; i++) { fire('toro_ar', at(20), 40); await sleep(0.4); }
    await sleep(0.8);
    mark('bot AR 80 m x3');
    for (let i = 0; i < 3; i++) { fire('toro_ar', at(80, -0.8), 40); await sleep(0.4); }
    await sleep(1.0);
    mark('bot AR 250 m x3');
    for (let i = 0; i < 3; i++) { fire('toro_ar', at(250, 1.8), 40); await sleep(0.4); }
    await sleep(1.5);
    mark('sniper round passing 1 m (from 60 m)');
    fire('halcon_sr', at(60, 0.3), 1);
    await sleep(1.6);
    mark('frag 15 m');
    bus.emit('explosion', { position: at(15, -0.4, 0.3), radius: 7.5, attacker: bot, weaponId: 'frag' });
    await sleep(3.5);
    mark('mortar incoming + impact 40 m');
    const mp = at(40, 2.2, 0.2);
    bus.emit('killstreak:incoming', { position: mp, kind: 'mortar', eta: 1.3, team: 'B', owner: bot });
    await sleep(1.3);
    bus.emit('explosion', { position: mp, radius: 9, attacker: bot, weaponId: 'mortar' });
    await sleep(3.5);
    mark('hitmarker + kill');
    bus.emit('hit', { attacker: player, target: bot, damage: 20, point: at(20) });
    await sleep(0.25);
    bus.emit('hit', { attacker: player, target: bot, damage: 20, point: at(20) });
    await sleep(0.25);
    bus.emit('kill', { killer: player, victim: bot, headshot: false });
    await sleep(1.2);
    mark('bot footsteps 6 m');
    for (let i = 0; i < 6; i++) {
      bus.emit('footstep', { entity: bot, position: at(6, -1.2 + i * 0.1, 0), surface: 'concrete', speed: 4, isPlayer: false });
      await sleep(0.45);
    }
    await sleep(1.5);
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
    return { sr: ctx.sampleRate, frames: n, marks, b64: btoa(bin), stats: a.stats() };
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
  fs.writeFileSync(path.join(OUT, 'scenario.wav'), Buffer.concat([hdr, data]));
  fs.writeFileSync(path.join(OUT, 'scenario.json'), JSON.stringify({ sr: result.sr, frames: result.frames, marks: result.marks, stats: result.stats, errors }, null, 1));
  console.log(JSON.stringify({ seconds: result.frames / result.sr, marks: result.marks, stats: result.stats, errors }, null, 1));
} finally {
  await browser.close();
}
