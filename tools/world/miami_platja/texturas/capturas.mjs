// Las texturas de costa en el motor (banco src/world/MaterialLab.js), servidas desde el borrador: a 50 cm, a 2 m y a 15 m, con luz
// rasante y de frente, y con charcos.
//
//   BDB_BORRADOR=<borrador> bash <turnos>/gpu.sh light node tools/world/miami_platja/texturas/capturas.mjs --mats mp_panot,mp_rojo
//        [--map albanchez] [--out carpeta] [--views 50cm,2m] [--tint 1,0.9,0.75] [--alfa 0.5] [--charco] [--w 1280 --h 720]
//
// Hace lo mismo que tools/test/matshots.mjs con dos cosas más: espera la primera carga sin prisa (con la máquina ocupada, Vite tarda más de
// 30 s en contestar) y puede encharcar el suelo con un mapa de desgaste de prueba (--charco: <borrador>/assets/env/maps/mp_prueba_wear.png).
import puppeteer from 'puppeteer-core';
import fs from 'node:fs';
import path from 'node:path';
import { execFileSync } from 'node:child_process';
import { servir } from '../../../test/servidor.mjs';

const args = process.argv.slice(2);
const opt = (k, d) => { const i = args.indexOf('--' + k); return i < 0 ? d : args[i + 1]; };
const mats = opt('mats', 'mp_panot').split(',');
const out = path.resolve(opt('out', '/tmp/bdb-mats'));
const solo = (opt('views', '') || '').split(',').filter(Boolean);
const tint = (opt('tint', null) || '1,1,1').split(',').map(Number);
const alfa = Number(opt('alfa', 1));
const charco = args.includes('--charco');
const W = Number(opt('w', 1280)); const H = Number(opt('h', 720));
// metros; la casa del banco va de (0, 0) a (12, −8) y el sol entra por el oeste-suroeste
const VISTAS = {
  ground: {
    '50cm': { from: [-3, 0.45, 4], to: [-2.75, 0, 3.75] },
    '2m': { from: [-3, 1.65, 6], to: [-2.0, 0, 4.8] },
    '15m': { from: [-4, 1.65, 17], to: [-1.5, 0.2, 2] },
    contraluz: { from: [2, 0.45, 5], to: [-8, 0.1, 9.6] },
    favor: { from: [-9, 0.6, 11], to: [2, 0.0, 6] },
    sombra: { from: [14.2, 1.65, -8.6], to: [13.4, 0, -6.6] },
  },
  wall: {
    '50cm': { from: [2.45, 1.5, 0.5], to: [2.25, 1.42, 0] },
    '2m': { from: [3.2, 1.65, 2.0], to: [2.0, 1.5, 0] },
    '15m': { from: [4.0, 1.65, 15], to: [5.2, 3.0, 0] },
    frente: { from: [-2.0, 1.65, -3.4], to: [0, 1.5, -4.0] },
    esquina: { from: [-5.2, 1.65, 6.2], to: [0.6, 2.4, 0] },
    sombra: { from: [15.2, 1.65, -5.4], to: [12, 1.7, -3.2] },
  },
};
const { base } = await servir(opt('url', null));
fs.mkdirSync(out, { recursive: true });
const browser = await puppeteer.launch({
  executablePath: '/usr/bin/chromium',
  headless: 'new',
  args: ['--use-angle=gl', '--ignore-gpu-blocklist', '--enable-gpu', '--disable-background-timer-throttling', '--disable-renderer-backgrounding',
    '--disable-backgrounding-occluded-windows', `--window-size=${W},${H}`],
  defaultViewport: { width: W, height: H, deviceScaleFactor: 1 },
  protocolTimeout: 240000,
});
let errores = 0;
try {
  const page = await browser.newPage();
  page.on('console', (m) => { if (m.type() === 'error') { errores++; if (errores < 9) console.log('[error]', m.text().slice(0, 400)); } });
  page.on('pageerror', (e) => { errores++; console.log('[pageerror]', String(e).slice(0, 400)); });
  await page.evaluateOnNewDocument(() => { // sin recarga en caliente: otros guardan archivos a la vez
    const Real = window.WebSocket;
    window.WebSocket = function (u, p) {
      if (String(p || '').includes('vite')) return { addEventListener() {}, removeEventListener() {}, send() {}, close() {}, readyState: 0 };
      return new Real(u, p);
    };
  });
  const t0 = Date.now();
  await page.goto(`${base}/?matlab=1&map=${opt('map', 'albanchez')}&quality=${opt('quality', 'ultra')}&dynres=0&ss=0`, { waitUntil: 'domcontentloaded', timeout: 200000 });
  await page.waitForFunction('window.__BDB_READY === true', { timeout: 200000, polling: 200 });
  console.log(`cargado en ${((Date.now() - t0) / 1000).toFixed(0)} s`);
  for (const mat of mats) {
    const r = await page.evaluate(async (m, t, a, ch) => {
      const lab = window.__BDB_LAB;
      const mundo = window.__BDB.world;
      if (ch) mundo.materials.bake.wear = { file: 'mp_prueba_wear.png' };
      const res = await lab.show(m, { tint: t });
      mundo.root.traverse((o) => {
        if (!o.isMesh || !o.geometry.attributes.color) return;
        const c = o.geometry.attributes.color;
        for (let i = 0; i < c.count; i++) c.setW(i, a);
        c.needsUpdate = true;
        if (!ch || !o.userData.ground) return;
        const p = o.geometry.attributes.position; const q = o.geometry.attributes.uv1;  // 8 m de lado de la máscara
        for (let i = 0; i < p.count; i++) q.setXY(i, p.getX(i) / 40 + 0.5, p.getZ(i) / 40 + 0.5);
        q.needsUpdate = true;
      });
      return res;
    }, mat, tint, alfa, charco);
    const files = [];
    for (const v of Object.keys(VISTAS[r.kind]).filter((x) => !solo.length || solo.includes(x))) {
      await page.evaluate((x) => {
        const c = window.__BDB_ENGINE.camera;
        c.position.set(...x.from); c.lookAt(...x.to); c.updateMatrixWorld();
      }, VISTAS[r.kind][v]);
      await new Promise((res) => setTimeout(res, files.length ? 900 : 2500));
      const f = path.join(out, `${mat}${charco ? '_charco' : ''}_${v}.jpg`);
      await page.screenshot({ path: f, type: 'jpeg', quality: 90 });
      files.push(f);
    }
    if (files.length > 1) execFileSync('python3', [new URL('../../../test/montage.py', import.meta.url).pathname, path.join(out, `${mat}${charco ? '_charco' : ''}_hoja.jpg`), '2', ...files]);
    console.log(mat, r.kind, 'tile', r.def.tile, 'pom', r.def.pom ?? 0);
  }
} finally {
  await browser.close();
}
console.log(errores ? `ERRORES DE CONSOLA: ${errores}` : 'sin errores de consola', '→', out);
process.exit(errores ? 1 : 0);
