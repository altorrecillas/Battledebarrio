// Varias capturas en una sola sesión del navegador (para iterar poses/efectos sin recargar).
// Uso: node src/weapons/dev/multishot.mjs --url "http://127.0.0.1:5176/?dev=1&nobots=1" --plan plan.json
//   plan.json: [{ "name": "docs/renders/gameplay/x.png", "eval": "js opcional", "wait": 800 }, ...]
// Cada paso ejecuta su eval (puede devolver una promesa) y espera `wait` ms antes de capturar.
import puppeteer from 'puppeteer-core';
import fs from 'node:fs';
import path from 'node:path';

const args = process.argv.slice(2);
const opt = (name, def) => {
  const i = args.indexOf('--' + name);
  if (i === -1) return def;
  const v = args[i + 1];
  return v === undefined || v.startsWith('--') ? true : v;
};
const url = opt('url', 'http://127.0.0.1:5176/?dev=1&nobots=1');
const plan = JSON.parse(fs.readFileSync(opt('plan', 'plan.json'), 'utf8'));
const width = Number(opt('w', 1600));
const height = Number(opt('h', 900));
const timeout = 120000;

const browser = await puppeteer.launch({
  executablePath: '/usr/bin/chromium',
  args: ['--headless=new', '--use-angle=gl', '--ignore-gpu-blocklist', '--enable-gpu', '--enable-webgl',
    '--disable-background-timer-throttling', '--disable-renderer-backgrounding', `--window-size=${width},${height}`],
  defaultViewport: { width, height, deviceScaleFactor: 1 },
  protocolTimeout: timeout * 3,
});
try {
  const page = await browser.newPage();
  page.on('console', (m) => {
    const t = m.type();
    const text = m.text();
    if (t === 'error' || t === 'warning' || text.startsWith('DBG') || text.startsWith('[weapons]')) console.log(`[${t}] ${text}`);
  });
  page.on('pageerror', (e) => console.log('[pageerror]', e.message));
  // Sin HMR de Vite: otros agentes editan archivos y la recarga completa rompería el guion a medias
  await page.evaluateOnNewDocument(() => {
    const Real = window.WebSocket;
    window.WebSocket = function (u, protocols) {
      const p = [].concat(protocols || []);
      if (p.includes('vite-hmr') || p.includes('vite-ping')) {
        const fake = new EventTarget();
        Object.assign(fake, { readyState: 0, url: String(u), protocol: '', send() {}, close() {} });
        return fake;
      }
      return new Real(u, protocols);
    };
    Object.assign(window.WebSocket, { CONNECTING: 0, OPEN: 1, CLOSING: 2, CLOSED: 3 });
  });
  await page.goto(url, { waitUntil: 'domcontentloaded', timeout });
  await page.waitForFunction('window.__BDB_READY === true', { timeout, polling: 250 });
  await new Promise((r) => setTimeout(r, Number(opt('settle', 1500))));
  for (const step of plan) {
    if (step.eval) {
      const res = await page.evaluate(step.eval).catch((e) => `ERR ${e.message}`);
      if (res !== undefined && res !== null) console.log('[eval]', typeof res === 'string' ? res : JSON.stringify(res));
    }
    await new Promise((r) => setTimeout(r, step.wait ?? 600));
    if (step.name) {
      fs.mkdirSync(path.dirname(path.resolve(step.name)), { recursive: true });
      await page.screenshot({ path: step.name, type: step.name.endsWith('.jpg') ? 'jpeg' : 'png', ...(step.clip ? { clip: step.clip } : {}) });
      console.log('saved', step.name);
    }
  }
} catch (e) {
  console.log('[multishot error]', e.message);
  process.exitCode = 1;
} finally {
  await browser.close();
}
