// Prueba automática del controlador del jugador: andar, esprintar, saltar, agacharse.
// Uso: node tools/test/movement.mjs [--url /?dev=1&nobots=1]
import puppeteer from 'puppeteer-core';
import { servir } from './servidor.mjs';

const i = process.argv.indexOf('--url');
const { url } = await servir(i !== -1 ? process.argv[i + 1] : null, '/?dev=1&nobots=1');

const browser = await puppeteer.launch({
  executablePath: '/usr/bin/chromium',
  args: ['--headless=new', '--use-angle=gl', '--ignore-gpu-blocklist', '--enable-gpu', '--window-size=1280,720'],
  defaultViewport: { width: 1280, height: 720 },
});
const page = await browser.newPage();
page.on('pageerror', (e) => console.log('[pageerror]', e.message));
page.on('console', (m) => { if (m.type() === 'error') console.log('[console.error]', m.text()); });
await page.goto(url, { waitUntil: 'domcontentloaded' });
await page.waitForFunction('window.__BDB_READY === true', { timeout: 120000 });

const state = () => page.evaluate(() => {
  const p = window.__BDB?.session?.player;
  if (!p) return null;
  const r = (v) => Math.round(v * 100) / 100;
  return { pos: [r(p.position.x), r(p.position.y), r(p.position.z)], vel: [r(p.velocity.x), r(p.velocity.y), r(p.velocity.z)], onGround: p.onGround, state: p.state, h: r(p.height), health: Math.round(p.health) };
});
const key = (code, down) => page.evaluate((c, d) => window.__BDB_ENGINE.input.simulate(c, d), code, down);
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));

console.log('inicio', JSON.stringify(await state()));
await sleep(500);
console.log('reposo', JSON.stringify(await state()));
await key('KeyW', true);
await sleep(1500);
console.log('andando 1.5s', JSON.stringify(await state()));
await key('ShiftLeft', true);
await sleep(1500);
console.log('esprint 1.5s', JSON.stringify(await state()));
await key('KeyC', true); await sleep(50); await key('KeyC', false);
await sleep(200);
console.log('deslizando', JSON.stringify(await state()));
await sleep(900);
console.log('tras deslizar', JSON.stringify(await state()));
await key('ShiftLeft', false);
await key('KeyW', false);
await key('Space', true); await sleep(50); await key('Space', false);
await sleep(150);
console.log('salto (aire)', JSON.stringify(await state()));
await sleep(900);
console.log('aterrizaje', JSON.stringify(await state()));
await key('KeyD', true);
await sleep(1200);
await key('KeyD', false);
console.log('lateral', JSON.stringify(await state()));
await browser.close();
process.exit(process.exitCode || 0); // cierra también el servidor propio
