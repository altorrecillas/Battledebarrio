// ¿Quién no suelta la memoria de GPU? Sigue cada textura y cada geometría desde que se crea hasta que se libera.
//
//   node tools/test/leaks.mjs [--url /?quality=medium&dynres=0] [--que partidas|mapas] [--rounds N]
//                             [--to albanchez] [--alias] [--todo]
//
// partidas: menú → partida → menú, varias veces en el mismo mapa.   mapas: cambia de mapa ida y vuelta, sin jugar.
// Las primeras vueltas pueden dejar recursos compartidos (cachés que se reutilizan: la 1.ª entre mapas, las dos primeras
// entre partidas, que alternan fusil); después no debe crecer nada.
// Sale con código 1 si crece. Lista lo que sobrevive, agrupado por dueño. --todo incluye también lo de esas primeras vueltas.
import puppeteer from 'puppeteer-core';
import { servir } from './servidor.mjs';

const argv = process.argv.slice(2);
const opts = {};
for (let i = 0; i < argv.length; i++) if (argv[i].startsWith('--')) { const k = argv[i].slice(2); opts[k] = ['alias', 'todo'].includes(k) ? true : argv[++i]; }
const { url } = await servir(opts.url, '/?quality=medium&dynres=0&map=calle_del_sol');
const what = opts.que || 'partidas';
const base = what === 'partidas' ? 2 : 1; // vueltas que llenan cachés: las partidas alternan dos fusiles
const rounds = Math.max(base + 1, Number(opts.rounds || base + 2));
const to = opts.to || 'albanchez';
const t0 = Date.now();

const browser = await puppeteer.launch({
  executablePath: '/usr/bin/chromium', headless: 'new',
  args: ['--use-angle=gl', '--ignore-gpu-blocklist', '--enable-gpu', '--autoplay-policy=no-user-gesture-required', '--window-size=1280,720'],
  defaultViewport: { width: 1280, height: 720 }, protocolTimeout: 900000,
});
const page = await browser.newPage();
let errors = 0;
page.on('pageerror', (e) => { errors++; console.log('[pageerror]', e.message.slice(0, 300)); });
page.on('console', (m) => { if (m.type() === 'error') { errors++; if (errors < 8) console.log('[error]', m.text().slice(0, 300)); } });
await page.evaluateOnNewDocument(() => {
  const Real = window.WebSocket;
  window.WebSocket = function (u, p) { return String(p || '').includes('vite') ? { addEventListener() {}, removeEventListener() {}, send() {}, close() {}, readyState: 0 } : new Real(u, p); };
});
if (opts.alias) {
  await page.setRequestInterception(true);
  page.on('request', (r) => { const u = r.url(); if (/\/assets\/env\/maps\//.test(u) && u.includes(`/${to}`)) r.continue({ url: u.replace(`/${to}`, '/calle_del_sol') }); else r.continue(); });
}
await page.goto(url, { waitUntil: 'domcontentloaded' });
await page.waitForFunction('window.__BDB_READY === true', { timeout: 240000, polling: 200 });

const res = await page.evaluate(async ({ what, rounds, to }) => {
  const g = window.__BDB; const { engine } = g; const r = engine.renderer; const info = r.info;
  const wait = (ms) => new Promise((s) => setTimeout(s, ms));
  const live = new Map(); let phase = 0;
  const stack = () => new Error().stack.split('\n').slice(3).map((l) => l.trim()).filter((l) => /\/src\//.test(l)).slice(0, 3)
    .map((l) => l.replace(/^at /, '').replace(/https?:\/\/[^/]+\//, '').replace(/\?[tv]=[^:)]+/, '')).join(' < ');
  const oc = info.createTexture.bind(info); const od = info.destroyTexture.bind(info);
  info.createTexture = (t, o) => { oc(t, o); const im = t.image; live.set(t, { phase, kind: 'textura', d: `${t.name || t.constructor.name} ${im?.width ?? im?.length ?? '?'}x${im?.height ?? '?'}${t.isRenderTargetTexture ? ' rt' : ''}${t.isDepthTexture ? ' prof' : ''} ${String(im?.src || t.source?.data?.src || '').split('/').pop()}`, st: stack() }); };
  info.destroyTexture = (t) => { od(t); live.delete(t); };
  const G = r._geometries; const oi = G.initGeometry.bind(G);
  G.initGeometry = (geo) => {
    oi(geo);
    live.set(geo, { phase, kind: 'geometría', d: `${geo.name || geo.type} ${geo.attributes.position?.count ?? '?'} vért.`, st: stack() });
    geo.addEventListener('dispose', () => live.delete(geo));
  };
  // dueño de cada recurso: se busca en las escenas mientras está en uso
  const owners = () => {
    const path = (o) => { const p = []; for (let q = o; q && p.length < 5; q = q.parent) p.unshift(q.name || q.type); return p.join('/'); };
    for (const sc of [engine.scene, engine.vmScene]) sc?.traverse((o) => {
      const e = o.geometry && live.get(o.geometry); if (e && !e.own) e.own = path(o);
      for (const m of [].concat(o.material || [])) for (const k in m) { const v = m[k]; if (v?.isTexture) { const x = live.get(v); if (x && !x.own) x.own = `${path(o)} · ${m.name || m.type}.${k}`; } }
      if (o.skeleton?.boneTexture) { const x = live.get(o.skeleton.boneTexture); if (x && !x.own) x.own = path(o) + ' · huesos'; }
    });
  };
  const count = () => ({ geo: info.memory.geometries, tex: info.memory.textures, mb: Math.round(info.memory.texturesSize / 1048576) });
  const log = [{ paso: 'inicio', ...count() }];
  const home = g.mapId;
  for (let i = 1; i <= rounds; i++) {
    phase = i;
    if (what === 'mapas') {
      await g.switchMap(to); await wait(500); owners();
      await g.switchMap(home); await wait(500); owners();
    } else {
      await g.startMatch({ mode: i % 2 ? 'tdm' : 'ffa', loadout: { primary: i % 2 ? 'toro_ar' : 'chispa_smg', secondary: 'bravo_pistol' } });
      await wait(2500); owners();
      g.quitToMenu(); await wait(700);
    }
    log.push({ paso: `vuelta ${i}`, ...count() });
  }
  const by = {};
  for (const v of live.values()) {
    const k = `[v${v.phase}] ${v.kind} ${v.d}  ←  ${v.own || v.st || '?'}`;
    (by[k] ||= { n: 0, phase: v.phase }).n++;
  }
  return { log, by };
}, { what, rounds, to });
await browser.close();

for (const l of res.log) console.log(`${l.paso.padEnd(9)} ${String(l.geo).padStart(5)} geometrías ${String(l.tex).padStart(5)} texturas ${String(l.mb).padStart(6)} MB`);
const list = Object.entries(res.by).filter(([, v]) => opts.todo || v.phase > base).sort((a, b) => b[1].n - a[1].n);
console.log(`\nSobreviven${opts.todo ? '' : ` (desde la ${base + 1}.ª vuelta)`}: ${list.reduce((s, [, v]) => s + v.n, 0)}`);
for (const [k, v] of list.slice(0, 60)) console.log(`${String(v.n).padStart(4)} × ${k.slice(0, 330)}`);
// la última vuelta deja vivo lo suyo si algo se crea de nuevo en cada una: se compara el total entre vueltas
const a = res.log[base], b = res.log[res.log.length - 1];
// una variante de soldado que sale por azar en una vuelta tardía entra en su caché (acotada): no es una fuga
const vars = Object.entries(res.by).reduce((n, [k, v]) => n + (v.phase > base && /^\[v\d+\] geometría .*\/Soldier(Body|Gear)$/.test(k) ? v.n : 0), 0);
const grow = b.geo - vars > a.geo || b.tex > a.tex;
console.log(`\n${grow ? 'FALLA' : 'ok   '} entre la ${base}.ª y la última vuelta: ${a.geo}→${b.geo} geometrías${vars ? ` (${vars} de variantes de soldado nuevas)` : ''}, ${a.tex}→${b.tex} texturas, ${a.mb}→${b.mb} MB · ${errors} errores · ${((Date.now() - t0) / 1000).toFixed(0)} s`);
process.exit(grow || errors ? 1 : 0);
