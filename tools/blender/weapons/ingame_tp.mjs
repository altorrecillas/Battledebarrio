// Capturas de los soldados (bots) con el arma de 3ª persona en la mano, DENTRO DEL JUEGO: comprueba que los LOD
// de public/assets/weapons/tp/ siguen cuadrando con las manos y que la partida carga sin errores de consola.
//
//   node tools/blender/weapons/ingame_tp.mjs [--base http://127.0.0.1:5180] [--quality ultra] [--tag after]
//        [--out docs/renders/weapons/ingame] [--weapons toro_ar,chispa_smg,trueno_sg,halcon_sr] [--dist 2.1]
//
// Para cada arma busca un bot vivo que la lleve, pone la cámara delante de él (algo a su derecha), congela el
// tiempo y captura. Salida: <out>/tp_<arma>_<tag>.png y una línea [errors] N.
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
const base = opt('base', 'http://127.0.0.1:5180');
const quality = opt('quality', 'ultra');
const tag = opt('tag', 'after');
const outDir = opt('out', 'docs/renders/weapons/ingame');
const weapons = String(opt('weapons', 'toro_ar,chispa_smg,trueno_sg,halcon_sr')).split(',').filter(Boolean);
const dist = Number(opt('dist', 2.1));
const W = Number(opt('w', 1920));
const H = Number(opt('h', 1080));
fs.mkdirSync(outDir, { recursive: true });

const browser = await puppeteer.launch({
  executablePath: '/usr/bin/chromium',
  args: ['--headless=new', '--use-angle=gl', '--ignore-gpu-blocklist', '--enable-gpu', '--enable-webgl',
    '--disable-background-timer-throttling', '--disable-renderer-backgrounding', `--window-size=${W},${H}`],
  defaultViewport: { width: W, height: H, deviceScaleFactor: 1 },
  protocolTimeout: 600000,
});
const errors = [];
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
try {
  const page = await browser.newPage();
  page.on('console', (m) => { if (m.type() === 'error') { errors.push(m.text()); console.log('[console.error]', m.text().slice(0, 400)); } });
  page.on('pageerror', (e) => { errors.push(e.message); console.log('[pageerror]', e.message); });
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
  await page.goto(`${base}/?dev=1&quality=${quality}&dynres=0`, { waitUntil: 'domcontentloaded', timeout: 180000 });
  await page.waitForFunction('window.__BDB_READY === true && !!window.__BDB_WEAPONS && window.__BDB_WEAPONS.ready && !!window.__BDB_AI',
    { timeout: 300000, polling: 250 });
  await page.waitForFunction('window.__BDB_AI.bots.filter((b) => b.alive).length > 3', { timeout: 120000, polling: 250 });
  await sleep(4000);
  await page.addStyleTag({ content: '#ui-root, #fps, #click-to-play { opacity: 0 !important; }' }).catch(() => {});
  console.log('[bots]', JSON.stringify(await page.evaluate(() => {
    const c = {};
    for (const b of window.__BDB_AI.bots) if (b.alive) c[b.weapon.id] = (c[b.weapon.id] || 0) + 1;
    return c;
  })));
  for (const wid of weapons) {
    // el tiempo corre un momento para que el bot elegido quede en una pose de juego, y se congela
    await page.evaluate(() => { window.__BDB_ENGINE.time.scale = 1; });
    await sleep(700);
    const info = await page.evaluate((wid, dist) => {
      const eng = window.__BDB_ENGINE, ws = window.__BDB_WEAPONS, ai = window.__BDB_AI;
      const p = ws.player;
      let best = null, bd = 1e9;
      for (const b of ai.bots) {
        if (!b.alive || b.weapon.id !== wid) continue;
        const d = b.position.distanceTo(p.position);
        if (d < bd) { bd = d; best = b; }
      }
      if (!best) return null;
      eng.time.scale = 0;
      const pos = best.visualPos && best.visualPos.lengthSq() > 0 ? best.visualPos : best.position;
      const fx = -Math.sin(best.yaw), fz = -Math.cos(best.yaw);        // hacia donde mira el cuerpo
      const rx = Math.cos(best.yaw), rz = -Math.sin(best.yaw);         // su derecha
      const cx = pos.x + fx * dist * 0.82 + rx * dist * 0.57, cz = pos.z + fz * dist * 0.82 + rz * dist * 0.57;
      p.position.set(cx, pos.y, cz);
      p.velocity.set(0, 0, 0);
      p.yaw = Math.atan2(-(pos.x - cx), -(pos.z - cz));
      p.pitch = -0.10;
      ws.vm.rig.visible = false;
      return { bot: best.id ?? best.name ?? '?', team: best.team, pos: pos.toArray().map((v) => +v.toFixed(2)), yaw: +best.yaw.toFixed(2) };
    }, wid, dist);
    if (!info) { console.log('[tp]', wid, 'sin bot vivo con esa arma'); continue; }
    // con el tiempo congelado la cámara no sigue al jugador: un paso mínimo de tiempo y otra vez a cero
    await page.evaluate(() => { window.__BDB_ENGINE.time.scale = 0.02; });
    await sleep(350);
    await page.evaluate(() => { window.__BDB_ENGINE.time.scale = 0; });
    await sleep(450);
    const f = path.join(outDir, `tp_${wid}_${tag}.png`);
    await page.screenshot({ path: f, type: 'png' });
    console.log('[tp]', wid, JSON.stringify(info), 'saved', f);
  }
  console.log('[stats]', JSON.stringify(await page.evaluate(() => window.__BDB_ENGINE.stats())));
} finally {
  console.log('[errors]', errors.length);
  await browser.close();
}
