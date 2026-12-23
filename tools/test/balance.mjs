// ¿Pelean igual los dos bandos? Partida solo de bots, con el jugador fuera de juego, y recuento por equipo.
//
//   node tools/test/balance.mjs [--url /?map=calle_del_sol&quality=low] [--secs 90] [--ritmo 2] [--detalle]
//                               [--variantes base,orden,lados]
//
// Variantes, una partida cada una: orden = los bots se actualizan en orden inverso; lados = los bandos cambian de lado del mapa.
// Si al cambiar algo la ventaja cambia de bando, ahí está el sesgo. --ritmo acelera el juego (pasos de física más largos).
// Disparos, impactos, bajas, distancia, tiempo de vida y bajas recién reaparecidas de cada bando. Sale con código 1 si hay errores
// o si, con 15 bajas o más, un bando se lleva más del 80 %.
import puppeteer from 'puppeteer-core';
import { servir } from './servidor.mjs';

const args = process.argv.slice(2);
const opt = (k, d) => { const i = args.indexOf('--' + k); if (i < 0) return d; const v = args[i + 1]; return v === undefined || v.startsWith('--') ? true : v; };
const { url } = await servir(opt('url', null), '/?dev=1&quality=low&dynres=0');
const secs = Number(opt('secs', 90));
const browser = await puppeteer.launch({
  executablePath: '/usr/bin/chromium', headless: 'new',
  args: ['--use-angle=gl', '--ignore-gpu-blocklist', '--enable-gpu', '--mute-audio', '--autoplay-policy=no-user-gesture-required',
    '--disable-background-timer-throttling', '--disable-renderer-backgrounding', '--window-size=640,360'],
  defaultViewport: { width: 640, height: 360 }, protocolTimeout: 600000,
});
const page = await browser.newPage();
let errors = 0;
page.on('pageerror', (e) => { errors++; console.log('[pageerror]', e.message.slice(0, 300)); });
page.on('console', (m) => { if (m.type() === 'error') { errors++; if (errors < 8) console.log('[error]', m.text().slice(0, 300)); } });
await page.evaluateOnNewDocument(() => {
  const Real = window.WebSocket;
  window.WebSocket = function (u, p) { return String(p || '').includes('vite') ? { addEventListener() {}, removeEventListener() {}, send() {}, close() {}, readyState: 0 } : new Real(u, p); };
});
await page.goto(url, { waitUntil: 'domcontentloaded' });
await page.waitForFunction('window.__BDB_READY === true && window.__BDB?.session', { timeout: 240000, polling: 200 });

const jugar = (variante, secs, ritmo) => page.evaluate(async ({ variante, secs, ritmo }) => {
  const g = window.__BDB; const e = window.__BDB_ENGINE;
  const sp = (g.world ?? window.__BDB_WORLD).spawnPoints;
  g.__sp ??= { A: sp.A, B: sp.B };
  [sp.A, sp.B] = variante === 'lados' ? [g.__sp.B, g.__sp.A] : [g.__sp.A, g.__sp.B];
  g.quitToMenu(); await new Promise((ok) => setTimeout(ok, 500));
  await g.startMatch({ mode: 'tdm', loadout: { primary: 'toro_ar', secondary: 'bravo_pistol' } });
  const s = g.session;
  if (variante === 'orden') s.bots.bots.reverse();
  e.time.scale = ritmo;
  const pl = s.player ?? window.__BDB_WEAPONS.player;
  // el jugador no cuenta: ni lo ven ni reaparece
  pl.alive = false; pl.health = 0; pl.update = () => {};
  s.match._respawnQueue = s.match._respawnQueue.filter((q) => q.entity !== pl);
  const T = () => ({ disparos: 0, impactos: 0, bajas: 0, muertes: 0, dist: [], vida: [], recien: 0, armas: {} });
  const by = { A: T(), B: T() }; const born = new Map(); const kills = [];
  const now = () => e.time.elapsed; const t0 = now();
  for (const b of s.bots.bots) born.set(b, t0);
  const of = (x) => by[x?.team];
  e.bus.on('weapon:fire', (d) => { const o = of(d.owner ?? d.shooter ?? d.entity); if (o) o.disparos++; });
  e.bus.on('hit', (d) => { const o = of(d.attacker ?? d.shooter ?? d.killer ?? d.owner); if (o) o.impactos++; });
  e.bus.on('bot:spawn', (d) => { const b = d.bot ?? d.entity ?? d; born.set(b, now()); });
  e.bus.on('kill', (d) => {
    const k = of(d.killer); const v = of(d.victim); if (!k || !v) return;
    const dist = d.killer.position.distanceTo(d.victim.position); const vida = now() - (born.get(d.victim) ?? t0);
    if (k !== v) { k.bajas++; k.dist.push(dist); k.armas[d.weaponId] = (k.armas[d.weaponId] || 0) + 1; }
    v.muertes++; v.vida.push(vida); if (vida < 4) v.recien++;
    const f = (p) => p.toArray().map((x) => +x.toFixed(1));
    kills.push([+(now() - t0).toFixed(1), d.killer.name, d.killer.team, d.victim.name, d.weaponId, +dist.toFixed(1), +vida.toFixed(1), f(d.killer.position), f(d.victim.position)]);
  });
  // ¿ven y apuntan? muestreo de cuántos bots de cada bando tienen objetivo y a qué distancia andan del suyo
  const est = { A: { n: 0, obj: 0, mira: 0, espera: 0 }, B: { n: 0, obj: 0, mira: 0, espera: 0 } };
  // tiempo de juego entre dos miradas del mismo bot: si un bando espera más que el otro, el reparto de visión no es justo
  for (const b of s.bots.bots) { const f = b.brain.perceive; b.brain.perceive = function (now, dt) { f.call(this, now, dt); est[b.team].mira++; est[b.team].espera += dt; }; }
  const mues = setInterval(() => { for (const b of s.bots.bots) if (b.alive) { const x = est[b.team]; x.n++; const br = b.brain ?? b; if (br.target ?? b.target) x.obj++; } }, 250);
  while (now() - t0 < secs && s.match.state === 'playing') await new Promise((ok) => setTimeout(ok, 250));
  clearInterval(mues);
  e.time.scale = 1;
  const dif = s.bots.bots.map((b) => `${b.name}:${b.team}:${b.loadout?.primary}`);
  return { by, est, kills, dif, t: now() - t0, fps: e.stats().fps, nombre: Object.keys(s) };
}, { variante, secs, ritmo });
const med = (a) => (a.length ? [...a].sort((x, y) => x - y)[a.length >> 1].toFixed(1) : '-');
let mal = false;
for (const variante of String(opt('variantes', 'base')).split(',')) {
  const r = await jugar(variante, secs, Number(opt('ritmo', 2)));
  console.log(`[${variante}] ${r.t.toFixed(0)} s de juego a ${r.fps} fps · ${r.dif.join('  ')}`);
  for (const k of ['A', 'B']) {
    const x = r.by[k]; const y = r.est[k];
    console.log(`  ${k === 'A' ? 'Lobos  ' : 'Cuervos'} bajas ${x.bajas} · disparos ${x.disparos} · impactos ${x.impactos} · distancia ${med(x.dist)} m · vida ${med(x.vida)} s · muertos al reaparecer ${x.recien}/${x.muertes} · con objetivo ${(100 * y.obj / Math.max(1, y.n)).toFixed(0)} % · mira cada ${(1000 * y.espera / Math.max(1, y.mira)).toFixed(0)} ms · armas ${JSON.stringify(x.armas)}`);
  }
  if (opt('detalle', false)) for (const k of r.kills) console.log('  ' + JSON.stringify(k));
  const tot = r.by.A.bajas + r.by.B.bajas; const mayor = Math.max(r.by.A.bajas, r.by.B.bajas) / Math.max(1, tot);
  const f = tot >= 15 && mayor > 0.8; mal ||= f;
  console.log(`  ${f ? 'FALLA' : 'ok   '} ${r.by.A.bajas}-${r.by.B.bajas}, el bando que más se lleva el ${(mayor * 100).toFixed(0)} %`);
}
await browser.close();
console.log(`${errors} errores`);
process.exit(mal || errors ? 1 : 0);
