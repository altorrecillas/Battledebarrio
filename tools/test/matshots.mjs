// Capturas de materiales en el motor real (banco src/world/MaterialLab.js), con el sol y el cielo de un mapa.
//
//   bash <turnos>/gpu.sh light node tools/test/matshots.mjs --mats plaster,brick [--map albanchez] [--out carpeta]
//        [--views detalle,cerca,esquina,calle,sombra] [--tint 1,0.95,0.9] [--mode lm|vc|nb] [--quality ultra] [--url http://127.0.0.1:PUERTO, si ya hay servidor]
//
// Muros: detalle, cerca, esquina, calle, sombra. Suelos: detalle, pies, andando, rasante, sombra.
// Escribe <material>_<vista>.jpg (1600 × 900) y, con dos o más vistas, <material>_hoja.jpg con todas juntas.
import puppeteer from 'puppeteer-core';
import { servir } from './servidor.mjs';
import { execFileSync } from 'node:child_process';
import fs from 'node:fs';
import path from 'node:path';

const args = process.argv.slice(2);
const opt = (k, d) => { const i = args.indexOf('--' + k); return i < 0 ? d : args[i + 1]; };
const mats = (opt('mats', 'plaster')).split(',');
const out = path.resolve(opt('out', '/tmp/bdb-mats'));
const only = opt('views', '')?.split(',').filter(Boolean);
const tint = opt('tint', null)?.split(',').map(Number);
const W = Number(opt('w', 1600)); const H = Number(opt('h', 900));
const { base } = await servir(opt('url', null));
const url = `${base}/?matlab=1&map=${opt('map', 'albanchez')}&quality=${opt('quality', 'ultra')}&dynres=0&ss=0${opt('extra', '')}`;
fs.mkdirSync(out, { recursive: true });

const browser = await puppeteer.launch({
  executablePath: '/usr/bin/chromium',
  headless: 'new',
  args: ['--use-angle=gl', '--ignore-gpu-blocklist', '--enable-gpu', '--disable-background-timer-throttling', '--disable-renderer-backgrounding',
    '--disable-backgrounding-occluded-windows', `--window-size=${W},${H}`],
  defaultViewport: { width: W, height: H, deviceScaleFactor: 1 },
  protocolTimeout: 240000,
});
let errors = 0;
try {
  const page = await browser.newPage();
  page.on('console', (m) => { if (m.type() === 'error') { errors++; if (errors < 9) console.log('[error]', m.text().slice(0, 500)); } });
  page.on('pageerror', (e) => { errors++; console.log('[pageerror]', String(e).slice(0, 500)); });
  // sin recarga en caliente: otros agentes guardan archivos a la vez
  await page.evaluateOnNewDocument(() => {
    const Real = window.WebSocket;
    window.WebSocket = function (u, p) {
      if (String(p || '').includes('vite')) return { addEventListener() {}, removeEventListener() {}, send() {}, close() {}, readyState: 0 };
      return new Real(u, p);
    };
  });
  await page.goto(url, { waitUntil: 'domcontentloaded' });
  await page.waitForFunction('window.__BDB_READY === true', { timeout: 200000, polling: 200 });
  for (const mat of mats) {
    const r = await page.evaluate((m, t, mode) => __BDB_LAB.show(m, { tint: t || undefined, mode }), mat, tint, opt('mode', 'lm'));
    const views = only.length ? r.views.filter((v) => only.includes(v)) : r.views;
    const files = [];
    for (const v of views) {
      await page.evaluate((x) => __BDB_LAB.look(x), v);
      await new Promise((res) => setTimeout(res, files.length ? 900 : 2200)); // la primera compila el sombreador
      const f = path.join(out, `${mat}_${v}.jpg`);
      await page.screenshot({ path: f, type: 'jpeg', quality: 93 });
      files.push(f);
    }
    if (files.length > 1) execFileSync('python3', [new URL('./montage.py', import.meta.url).pathname, path.join(out, `${mat}_hoja.jpg`), '2', ...files]);
    console.log(mat, r.kind, 'tile', r.def.tile, 'pom', r.def.pom ?? 0, '→', files.map((f) => path.basename(f)).join(' '));
  }
} finally {
  await browser.close();
}
console.log(errors ? `ERRORES DE CONSOLA: ${errors}` : 'sin errores de consola', '→', out);
process.exit(errors ? 1 : 0);
