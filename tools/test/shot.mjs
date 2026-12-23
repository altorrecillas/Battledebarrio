// Captura de pantalla automática con Chromium headless + GPU NVIDIA (WebGL2 vía ANGLE/GL).
// Uso: node tools/test/shot.mjs --url "/?dev=1" --out docs/renders/x.png [--wait 8000] [--w 1600] [--h 900]
//      [--ready] (espera a window.__BDB_READY === true antes de contar --wait) [--eval "js"] [--frames N] [--log]
import puppeteer from 'puppeteer-core';
import { servir } from './servidor.mjs';
import fs from 'node:fs';
import path from 'node:path';

const args = process.argv.slice(2);
const opt = (name, def) => {
  const i = args.indexOf('--' + name);
  if (i === -1) return def;
  const v = args[i + 1];
  return v === undefined || v.startsWith('--') ? true : v;
};

const { url } = await servir(opt('url', null), '/?dev=1');
const out = opt('out', 'docs/renders/shot.png');
const wait = Number(opt('wait', 6000));
const width = Number(opt('w', 1600));
const height = Number(opt('h', 900));
const waitReady = !!opt('ready', false);
const evalJs = opt('eval', null);
const timeout = Number(opt('timeout', 120000));

fs.mkdirSync(path.dirname(path.resolve(out)), { recursive: true });

const browser = await puppeteer.launch({
  executablePath: '/usr/bin/chromium',
  args: [
    '--headless=new',
    '--use-angle=gl',
    '--ignore-gpu-blocklist',
    '--enable-gpu',
    '--enable-webgl',
    '--autoplay-policy=no-user-gesture-required',
    '--disable-background-timer-throttling',
    '--disable-renderer-backgrounding',
    `--window-size=${width},${height}`,
    ...(opt('uncapped', false) ? ['--disable-gpu-vsync', '--disable-frame-rate-limit'] : []),
  ],
  defaultViewport: { width, height, deviceScaleFactor: 1 },
  protocolTimeout: timeout + 60000,
});

const errors = [];
try {
  const page = await browser.newPage();
  page.on('console', (m) => {
    const t = m.type();
    const text = m.text();
    if (t === 'error' || t === 'warning' || opt('log', false)) console.log(`[console.${t}] ${text}`);
    if (t === 'error') errors.push(text);
  });
  page.on('pageerror', (e) => { console.log('[pageerror]', e.message); errors.push(e.message); });
  if (!opt('hmr', false)) {
    // Sin HMR de Vite: otros agentes guardan archivos mientras probamos y la página se recargaría a mitad
    // de la captura. Un socket falso que nunca conecta ni se cierra evita también el "polling for restart".
    await page.evaluateOnNewDocument(() => {
      const Real = window.WebSocket;
      window.WebSocket = function (url, protocols) {
        const p = [].concat(protocols || []);
        if (p.includes('vite-hmr') || p.includes('vite-ping')) {
          const fake = new EventTarget();
          Object.assign(fake, { readyState: 0, url: String(url), protocol: '', send() {}, close() {} });
          return fake;
        }
        return new Real(url, protocols);
      };
      Object.assign(window.WebSocket, { CONNECTING: 0, OPEN: 1, CLOSING: 2, CLOSED: 3 });
    });
  }
  await page.goto(url, { waitUntil: 'domcontentloaded', timeout });
  if (waitReady) {
    await page.waitForFunction('window.__BDB_READY === true', { timeout, polling: 250 });
  }
  if (evalJs) {
    const r = await page.evaluate(evalJs).catch((e) => 'eval error: ' + e.message);
    if (r !== undefined) console.log('[eval]', typeof r === 'string' ? r : JSON.stringify(r, null, 1));
  }
  await new Promise((r) => setTimeout(r, wait));
  const stats = await page.evaluate(() => (window.__BDB_STATS ? window.__BDB_STATS() : null)).catch(() => null);
  if (stats) console.log('[stats]', JSON.stringify(stats));
  const bench = await page.evaluate(() => window.__BDB_BENCH || null).catch(() => null);
  if (bench) console.log('[bench]', JSON.stringify(bench));
  await page.screenshot({ path: out, type: out.endsWith('.jpg') ? 'jpeg' : 'png' });
  console.log('saved', out);
} catch (e) {
  console.log('[shot error]', e.message);
  process.exitCode = 1;
} finally {
  await browser.close();
}
if (errors.length) console.log(`(${errors.length} console errors)`);
process.exit(process.exitCode || 0); // cierra también el servidor propio
