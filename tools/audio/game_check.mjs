// Integration check inside the real game (?dev=1 auto-starts a match): the AudioSystem unlocks on the first
// gesture, follows the camera and plays what the gameplay emits. Output is muted.
// Usage: node tools/audio/game_check.mjs [--url http://127.0.0.1:5177/?dev=1] [--seconds 12]
import puppeteer from 'puppeteer-core';
import { freezeViteHmr } from './no_hmr.mjs';

const args = process.argv.slice(2);
const opt = (n, d) => (args.includes('--' + n) ? args[args.indexOf('--' + n) + 1] : d);
const URL = opt('url', 'http://127.0.0.1:5177/?dev=1');
const SECONDS = Number(opt('seconds', 12));

const browser = await puppeteer.launch({
  executablePath: '/usr/bin/chromium',
  args: ['--headless=new', '--mute-audio', '--use-angle=gl', '--ignore-gpu-blocklist', '--enable-gpu', '--enable-webgl',
    '--autoplay-policy=no-user-gesture-required', '--disable-background-timer-throttling', '--disable-renderer-backgrounding', '--window-size=1280,720'],
  defaultViewport: { width: 1280, height: 720 },
  protocolTimeout: 300000,
});
const errors = [];
const audioLogs = [];
try {
  const page = await browser.newPage();
  await freezeViteHmr(page);
  page.on('console', (m) => {
    const t = m.text();
    if (m.type() === 'error') errors.push(t);
    if (/audio/i.test(t)) audioLogs.push(`[${m.type()}] ${t}`);
  });
  page.on('pageerror', (e) => errors.push('pageerror: ' + e.message));
  await page.goto(URL, { waitUntil: 'domcontentloaded', timeout: 180000 });
  await page.waitForFunction('window.__BDB_READY === true', { timeout: 180000, polling: 500 });
  const pre = await page.evaluate(() => {
    const a = window.__BDB?.audio;
    if (!a) return { audio: false };
    // count what gets played from now on
    window.__audioPlays = {};
    const orig = a.play.bind(a);
    a.play = (name, o) => {
      const h = orig(name, o);
      if (h && h.id) window.__audioPlays[name] = (window.__audioPlays[name] || 0) + 1;
      return h;
    };
    window.__busCount = {};
    const bus = window.__BDB.engine.bus;
    window.__fires = [];
    bus.on('weapon:fire', (e) => {
      const L = a.listenerPos;
      const o = e.origin || e.shooter?.position;
      if (window.__fires.length < 400) window.__fires.push([e.weaponId, e.isPlayer, o ? Math.round(Math.hypot(o.x - L.x, o.y - L.y, o.z - L.z)) : null, +(a.ctx ? a.ctx.currentTime : -1).toFixed(2)]);
    });
    for (const t of ['weapon:fire', 'footstep', 'impact', 'hit', 'kill', 'explosion', 'land', 'weapon:reload', 'fx:shell', 'match:start', 'player:spawn']) {
      bus.on(t, () => (window.__busCount[t] = (window.__busCount[t] || 0) + 1));
    }
    return { audio: true, state: a.ctx ? a.ctx.state : 'none', stats: a.stats() };
  });
  // a real user gesture → main.js calls audio.unlock()
  await page.mouse.click(640, 360);
  await page.keyboard.press('KeyW');
  await new Promise((r) => setTimeout(r, 1500));
  // the player fires a few rounds and walks (synthetic input through the real systems)
  await page.mouse.down();
  await new Promise((r) => setTimeout(r, 900));
  await page.mouse.up();
  await page.keyboard.down('KeyW');
  await new Promise((r) => setTimeout(r, 2000));
  await page.keyboard.up('KeyW');
  await page.keyboard.press('KeyR');
  await new Promise((r) => setTimeout(r, Math.max(0, SECONDS * 1000 - 4400)));
  const post = await page.evaluate(() => {
    const a = window.__BDB.audio;
    return {
      state: a.ctx ? a.ctx.state : 'none',
      listener: a.listenerPos,
      indoor: a.indoor,
      stats: a.stats(),
      plays: window.__audioPlays,
      bus: window.__busCount,
      volumes: a.volumes,
      fires: window.__fires,
    };
  });
  console.log(JSON.stringify({ pre, post, errors: errors.slice(0, 20), audioLogs: audioLogs.slice(0, 20) }, null, 1));
} finally {
  await browser.close();
}
