// Prueba del selector y del cambio de mapa sin recargar (Chromium headless, WebGL2).
//
//   node tools/test/maps.mjs [--url /?quality=medium&dynres=0] [--out carpeta] [--alias] [--to albanchez] [--rounds 1]
//
// Menú → panel «Jugar» (captura) → elige el otro mapa → despliega → captura → vuelve al menú → primer mapa.
// --alias sirve los ficheros de calle_del_sol como si fueran los del otro mapa (para probar el cambio sin tenerlo).
// Sale con código 1 si hay errores de consola, si el mundo no es el pedido o si la memoria de GPU crece entre vueltas.
import puppeteer from 'puppeteer-core';
import { servir } from './servidor.mjs';
import fs from 'node:fs';
import path from 'node:path';

const argv = process.argv.slice(2);
const opts = {};
for (let i = 0; i < argv.length; i++) if (argv[i].startsWith('--')) { const k = argv[i].slice(2); opts[k] = k === 'alias' ? true : argv[++i]; }
const { url } = await servir(opts.url, '/?quality=medium&dynres=0&map=calle_del_sol');
const out = path.resolve(opts.out || '/tmp/bdb-maps-test');
const to = opts.to || 'albanchez';
const rounds = Number(opts.rounds || 1);
fs.mkdirSync(out, { recursive: true });
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
const t0 = Date.now();
const secs = () => ((Date.now() - t0) / 1000).toFixed(1);

const browser = await puppeteer.launch({
  executablePath: '/usr/bin/chromium', headless: 'new',
  args: ['--use-angle=gl', '--ignore-gpu-blocklist', '--enable-gpu', '--autoplay-policy=no-user-gesture-required', '--window-size=1920,1080'],
  defaultViewport: { width: 1920, height: 1080, deviceScaleFactor: 1 }, protocolTimeout: 600000,
});
const page = await browser.newPage();
let errors = 0;
page.on('console', (m) => {
  const s = m.text();
  if (m.type() === 'error') { errors++; if (errors <= 10) console.log('[error]', s.slice(0, 500)); }
  else if (/^\[(world|sky)\]|createWorld/.test(s)) console.log(s.slice(0, 220));
});
page.on('pageerror', (e) => { errors++; console.log('[pageerror]', e.message.slice(0, 500)); });
await page.evaluateOnNewDocument(() => {
  const Real = window.WebSocket;
  window.WebSocket = function (u, p) {
    if (String(p || '').includes('vite')) return { addEventListener() {}, removeEventListener() {}, send() {}, close() {}, readyState: 0 };
    return new Real(u, p);
  };
});
if (opts.alias) {
  await page.setRequestInterception(true);
  page.on('request', (r) => {
    const u = r.url();
    if (/\/assets\/env\/maps\//.test(u) && u.includes(`/${to}`)) r.continue({ url: u.replace(`/${to}`, '/calle_del_sol') });
    else r.continue();
  });
}
let fail = 0;
const check = (ok, what) => { console.log(`${ok ? 'ok   ' : 'FALLA'} ${what}`); if (!ok) fail++; };
const click = (sel, text) => page.evaluate((sel, text) => {
  const e = [...document.querySelectorAll(sel)].find((x) => !text || x.textContent.includes(text));
  if (!e) throw new Error(`no está: ${sel} «${text}»`);
  if (e.disabled) throw new Error(`desactivado: ${sel} «${text}»`);
  e.click();
}, sel, text);
const state = () => page.evaluate(() => {
  const g = window.__BDB; const i = g.engine.renderer.info.memory;
  return { id: g.world?.id, name: g.world?.name, state: g.state, geo: i.geometries, tex: i.textures, far: g.engine.camera.far, loc: document.querySelector('.mm-loc')?.textContent, tag: document.querySelector('.m-tag')?.textContent };
});

await page.goto(url, { waitUntil: 'domcontentloaded' });
await page.waitForFunction('window.__BDB_READY === true', { timeout: 240000, polling: 200 });
console.log(`menú listo en ${secs()} s`);
await page.evaluate(() => document.fonts.ready);
await click('.m-item', 'Jugar');
await sleep(1200);
await page.screenshot({ path: `${out}/menu_jugar.png` });
const first = await state();
check(first.state === 'menu', `en el menú con ${first.name}`);

const names = await page.evaluate(() => [...document.querySelectorAll('.bdb-mapcard .mp-n')].map((e) => e.textContent));
console.log('mapas ofrecidos:', names.join(', '));
const nameOf = (id) => ({ calle_del_sol: 'Calle del Sol', albanchez: 'Albanchez', mp_plaza: 'Plaza de Tarragona', alb_canos: 'Los Caños', alb_plaza: 'La Plaza', alb_parba: 'La Parba', mp_calas: 'Les Cales', mp_jaen: 'Barri de Jaén' }[id] || id);
const travel = async (id) => {
  const s0 = Date.now();
  await click('.bdb-mapcard', nameOf(id));
  await sleep(150);
  await click('.bdb-go');
  await page.waitForFunction((id) => window.__BDB.world?.id === id && window.__BDB.session && document.getElementById('loading').classList.contains('hidden'), { timeout: 200000, polling: 200 }, id);
  await sleep(1500);
  const s = await state();
  check(s.id === id && s.loc === nameOf(id), `desplegado en ${s.name} en ${((Date.now() - s0) / 1000).toFixed(1)} s (minimapa «${s.loc}», far ${s.far}, ${s.geo} geometrías, ${s.tex} texturas)`);
  await page.screenshot({ path: `${out}/en_${id}.png` });
  await page.evaluate(() => window.__BDB.quitToMenu());
  await sleep(700);
  const m = await state();
  check(m.state === 'menu' && m.tag === `Operación ${nameOf(id)}`, `de vuelta al menú («${m.tag}»)`);
  await click('.m-item', 'Jugar');
  await sleep(400);
  return s;
};
let base = null;
for (let r = 0; r < rounds; r++) {
  await travel(to);
  const s = await travel('calle_del_sol');
  if (!base) base = s;
  else check(s.geo <= base.geo * 1.03 && s.tex <= base.tex * 1.03, `memoria estable entre vueltas (${base.geo}→${s.geo} geometrías, ${base.tex}→${s.tex} texturas)`);
}
check(errors === 0, `${errors} errores de consola`);
await browser.close();
console.log(`${fail ? 'CON FALLOS' : 'TODO BIEN'} en ${secs()} s · capturas en ${out}`);
process.exit(fail ? 1 : 0);
