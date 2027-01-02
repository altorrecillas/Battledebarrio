// Flujo completo de la interfaz: menú → JUGAR → modo → Desplegar → partida → pausa → fin de partida → menú.
// Uso: node tools/test/flow.mjs [--base http://127.0.0.1:PUERTO, si ya hay servidor] [--out docs/renders/flow]
import puppeteer from 'puppeteer-core';
import { servir } from './servidor.mjs';
import fs from 'node:fs';
import path from 'node:path';

const args = process.argv.slice(2);
const opt = (k, d) => { const i = args.indexOf('--' + k); return i < 0 ? d : args[i + 1]; };
const { base } = await servir(opt('base', null));
const outDir = opt('out', 'docs/renders/flow');
fs.mkdirSync(outDir, { recursive: true });
const W = 1600; const H = 900;

const browser = await puppeteer.launch({
  executablePath: '/usr/bin/chromium',
  headless: 'new',
  args: ['--use-angle=gl', '--ignore-gpu-blocklist', '--enable-gpu', '--autoplay-policy=no-user-gesture-required',
    '--disable-background-timer-throttling', '--disable-renderer-backgrounding', `--window-size=${W},${H}`],
  defaultViewport: { width: W, height: H, deviceScaleFactor: 1 },
  protocolTimeout: 600000,
});
const errors = [];
const page = await browser.newPage();
page.on('console', (m) => {
  if (m.type() === 'error') { errors.push(m.text()); console.log('[console.error]', m.text().slice(0, 300)); }
});
page.on('pageerror', (e) => { errors.push(e.message); console.log('[pageerror]', e.message); });
await page.evaluateOnNewDocument(() => {
  const Real = window.WebSocket;
  window.WebSocket = function (u, p) {
    const pr = [].concat(p || []);
    if (pr.includes('vite-hmr') || pr.includes('vite-ping')) { const f = new EventTarget(); Object.assign(f, { readyState: 0, send() {}, close() {} }); return f; }
    return new Real(u, p);
  };
});
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
let n = 0;
const shot = async (name) => {
  const f = path.join(outDir, `${String(++n).padStart(2, '0')}_${name}.jpg`);
  await page.screenshot({ path: f, type: 'jpeg', quality: 85 });
  console.log('[flow] captura', f);
};
const clickText = async (selector, text) => {
  const ok = await page.evaluate((sel, t) => {
    const els = [...document.querySelectorAll(sel)];
    const b = els.find((e) => e.textContent.toUpperCase().includes(t.toUpperCase()) && e.offsetParent !== null);
    if (!b) return false;
    b.click();
    return true;
  }, selector, text);
  console.log(`[flow] clic "${text}" → ${ok ? 'ok' : 'NO ENCONTRADO'}`);
  return ok;
};

await page.goto(`${base}/?fps=1&quality=high`, { waitUntil: 'domcontentloaded' });
await page.waitForFunction('window.__BDB_READY === true', { timeout: 180000, polling: 250 });
await sleep(2500);
await shot('menu');
if (await page.evaluate(() => window.__BDB.world)) { errors.push('el menú se ha abierto con un mapa ya cargado'); process.exitCode = 1; }

await clickText('button', 'JUGAR');
await sleep(1200);
await shot('jugar');

await clickText('button', 'ARMAMENTO');
await sleep(1000);
await shot('armamento');
await page.keyboard.press('Escape');
await sleep(500);
const panelOpen = await page.evaluate(() => !!document.querySelector('.bdb-panel'));
console.log(`[flow] Escape cierra el panel → ${panelOpen ? 'NO (sigue abierto)' : 'ok'}`);
if (panelOpen) await clickText('button', 'Cerrar');
await sleep(500);

await clickText('button', 'AJUSTES');
await sleep(1000);
await shot('ajustes');
await clickText('button', 'Cerrar');
await sleep(500);

await clickText('button', 'JUGAR');
await sleep(800);
await clickText('button', 'Desplegar');
await sleep(2500);
await shot('cargando');
await page.waitForFunction('window.__BDB.session && window.__BDB.state === "playing" && document.getElementById("loading").classList.contains("hidden")', { timeout: 200000, polling: 250 });
await sleep(6000);
await shot('partida');

await page.evaluate(() => window.__BDB.pause());
await sleep(1200);
await shot('pausa');
await page.evaluate(() => window.__BDB.resume());
await sleep(1500);

// Fin de partida forzado
await page.evaluate(() => { const m = window.__BDB.session.match; m.scores.A = 75; m.end?.('A'); });
await sleep(3500);
await shot('fin');
await page.evaluate(() => window.__BDB.quitToMenu());
await sleep(3000);
await shot('vuelta_menu');

const state = await page.evaluate(() => ({ state: window.__BDB.state, session: !!window.__BDB.session, systems: window.__BDB_ENGINE.systems?.length }));
console.log('[flow] estado final', JSON.stringify(state));
console.log(`[flow] errores: ${errors.length}`);
for (const e of [...new Set(errors)].slice(0, 10)) console.log('  -', e.slice(0, 300));
await browser.close();
process.exit(process.exitCode || 0); // cierra también el servidor propio
