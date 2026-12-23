// Decodes every OGG of the bank inside real browsers and exercises the AudioSystem through the Audio Lab.
// Usage (dev server running): node tools/audio/browser_check.mjs [--url http://127.0.0.1:5177] [--browser chrome|firefox|both]
import puppeteer from 'puppeteer-core';
import { freezeViteHmr } from './no_hmr.mjs';

const args = process.argv.slice(2);
const opt = (name, def) => {
  const i = args.indexOf('--' + name);
  return i === -1 ? def : args[i + 1];
};
const BASE = opt('url', 'http://127.0.0.1:5177');
const which = opt('browser', 'both');

async function launch(kind) {
  if (kind === 'firefox') {
    return puppeteer.launch({
      browser: 'firefox',
      executablePath: '/usr/bin/firefox',
      headless: true,
      extraPrefsFirefox: { 'media.autoplay.default': 0, 'media.autoplay.block-webaudio': false, 'media.volume_scale': '0.0' },
      protocolTimeout: 240000,
    });
  }
  return puppeteer.launch({
    executablePath: '/usr/bin/chromium',
    args: ['--headless=new', '--mute-audio', '--autoplay-policy=no-user-gesture-required', '--disable-background-timer-throttling', '--disable-renderer-backgrounding'],
    protocolTimeout: 240000,
  });
}

async function run(kind) {
  const browser = await launch(kind);
  const errors = [];
  const warnings = [];
  try {
    const page = await browser.newPage();
    await freezeViteHmr(page);
    page.on('console', (m) => {
      const t = m.type();
      if (t === 'error') errors.push(m.text());
      else if (t === 'warn' || t === 'warning') warnings.push(m.text());
    });
    page.on('pageerror', (e) => errors.push('pageerror: ' + e.message));
    await page.goto(`${BASE}/dev/audio.html`, { waitUntil: 'load', timeout: 120000 });
    await page.waitForFunction('!!window.audio', { timeout: 60000 });

    // 1) decode every file at 48 kHz and compare its length with the manifest
    const decode = await page.evaluate(async () => {
      const { SOUND_FILES } = await import('/src/audio/soundManifest.js');
      const out = { files: 0, ok: 0, bad: [], seconds: 0, ms: 0 };
      const t0 = performance.now();
      const jobs = [];
      for (const [name, s] of Object.entries(SOUND_FILES)) {
        s.files.forEach((f, i) => jobs.push({ name, f, dur: s.dur[i], ch: s.ch }));
      }
      const ctx = new OfflineAudioContext(2, 1, 48000);
      let k = 0;
      async function worker() {
        while (k < jobs.length) {
          const j = jobs[k++];
          out.files++;
          try {
            const res = await fetch('/assets/audio/' + j.f);
            const buf = await ctx.decodeAudioData(await res.arrayBuffer());
            const err = Math.abs(buf.duration - j.dur);
            let peak = 0;
            for (let c = 0; c < buf.numberOfChannels; c++) {
              const d = buf.getChannelData(c);
              for (let i = 0; i < d.length; i += 7) peak = Math.max(peak, Math.abs(d[i]));
            }
            if (err > 0.01 || buf.numberOfChannels !== j.ch || !(peak > 0.001)) out.bad.push({ f: j.f, dur: buf.duration, want: j.dur, ch: buf.numberOfChannels, peak });
            else out.ok++;
            out.seconds += buf.duration;
          } catch (e) {
            out.bad.push({ f: j.f, error: String(e) });
          }
        }
      }
      await Promise.all([worker(), worker(), worker(), worker()]);
      out.ms = Math.round(performance.now() - t0);
      out.seconds = Math.round(out.seconds);
      return out;
    });

    // 2) unlock and drive the system with the lab's event buttons
    await page.click('#unlock');
    await page.waitForFunction('window.audio.ctx && window.audio.ctx.state === "running"', { timeout: 20000 });
    const clicks = ['bot toro_ar', 'ráfaga bot AR ×8', 'bala rozando (sniper)', 'jugador trueno_sg', 'ráfaga jugador AR ×12', 'recarga francotirador',
      'impacto metal', 'impacto glass', 'impacto rasante metal', 'granada', 'mortero enemigo', 'radar amigo 12 s', 'hitmarker', 'baja headshot',
      'daño desde la fuente', 'vida baja', 'menú (música)', 'ambiente de juego', 'bot camina (círculo)', 'cuenta atrás', 'inicio partida'];
    const res = await page.evaluate(async (clicks) => {
      const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
      const buttons = [...document.querySelectorAll('#sim button')];
      const missing = [];
      let maxVoices = 0;
      const groups = {};
      for (const label of clicks) {
        const b = buttons.find((x) => x.textContent === label);
        if (!b) {
          missing.push(label);
          continue;
        }
        b.click();
        for (let i = 0; i < 6; i++) {
          await sleep(100);
          const s = window.audio.stats();
          maxVoices = Math.max(maxVoices, s.voices);
          for (const [g, n] of Object.entries(s.groups)) groups[g] = Math.max(groups[g] || 0, n);
        }
      }
      await sleep(3500);
      // play every sound name once (2D) to make sure nothing throws
      const { SOUND_FILES } = await import('/src/audio/soundManifest.js');
      let played = 0;
      for (const name of Object.keys(SOUND_FILES)) {
        const h = window.audio.play(name, { volume: 0.05, loop: false });
        if (h && h.id) played++;
        h?.stop?.(0.05);
      }
      await sleep(1500);
      const st = window.audio.stats();
      return { missing, maxVoices, groups, played, final: st, sampleRate: window.audio.ctx.sampleRate, baseLatency: window.audio.ctx.baseLatency };
    }, clicks);
    return { kind, version: await browser.version(), decode, run: res, errors, warnings: warnings.slice(0, 20) };
  } finally {
    await browser.close();
  }
}

const kinds = which === 'both' ? ['chrome', 'firefox'] : [which];
let failed = false;
for (const k of kinds) {
  try {
    const r = await run(k);
    console.log(JSON.stringify(r, null, 1));
    if (r.decode.bad.length || r.errors.length) failed = true;
  } catch (e) {
    failed = true;
    console.log(JSON.stringify({ kind: k, fatal: String(e && e.stack || e) }));
  }
}
process.exit(failed ? 1 : 0);
