// Un solo juego por navegador (src/core/Turno.js): dos pestañas de verdad, sin gráfica y sin cargar el juego. Tarda medio minuto.
//   node tools/test/turno.mjs [--src src] [--fotos carpeta]
import puppeteer from 'puppeteer-core'; import { build } from 'vite';
import http from 'node:http'; import fs from 'node:fs'; import os from 'node:os'; import path from 'node:path'; import { execSync } from 'node:child_process'; import { fileURLToPath } from 'node:url';
const arg = (k, d) => { const i = process.argv.indexOf('--' + k); return i < 0 ? d : process.argv[i + 1]; };
const SRC = path.resolve(arg('src', path.join(path.dirname(fileURLToPath(import.meta.url)), '..', '..', 'src'))), FOTOS = arg('fotos', null);
const RAIZ = fs.mkdtempSync(path.join(os.tmpdir(), 'bdb-turno-')), D = path.join(RAIZ, 'dist'), TT = { html: 'text/html', js: 'application/javascript', css: 'text/css' };
fs.writeFileSync(path.join(RAIZ, 'index.html'), '<!doctype html><html lang="es"><meta charset="utf-8"><title>turno</title><body><div id="ui-root"></div><script type="module" src="./m.js"></script></body></html>');
// lo mismo que hace main.js con el turno, sin el juego
fs.writeFileSync(path.join(RAIZ, 'm.js'), `import { Turno } from ${JSON.stringify(path.join(SRC, 'core/Turno.js'))};
const q = new URLSearchParams(location.search), t0 = performance.now();
window.E = { fase: 'pide', partida: q.has('partida'), veces: 0 };
const t = (window.T = new Turno(async () => { E.fase = 'quitado'; E.veces++; if (!E.partida) { location.reload(); return; } E.fase = 'pausa'; await t.vuelve(); E.fase = 'juega'; }));
t.pide().then(async () => { E.tarda = Math.round(performance.now() - t0); E.fase = 'juega'; E.quitado = t.quitado; });
`);
await build({ root: RAIZ, configFile: false, logLevel: 'error', build: { outDir: D, target: 'es2022' } });
const s = http.createServer((q, r) => { let p = new URL(q.url, 'http://x').pathname; if (p === '/') p = '/index.html'; const f = path.join(D, p); if (!fs.existsSync(f)) { r.writeHead(404); return r.end(); } r.writeHead(200, { 'content-type': TT[path.extname(f).slice(1)] || 'application/octet-stream' }); r.end(fs.readFileSync(f)); });
await new Promise((ok) => s.listen(0, '127.0.0.1', ok)); const base = `http://127.0.0.1:${s.address().port}/`;
const perfil = fs.mkdtempSync(path.join(RAIZ, 'puppeteer_bdb-virtual_turno-')), dor = (ms) => new Promise((r) => setTimeout(r, ms));
const abre = () => puppeteer.launch({ executablePath: '/usr/bin/chromium', headless: true, userDataDir: perfil, args: ['--no-first-run', '--password-store=basic', '--disable-gpu', '--window-size=1280,720'], defaultViewport: { width: 1280, height: 720 } });
let nav = await abre(), mal = 0; const es = (que, sale, espera) => { const ok = JSON.stringify(sale) === JSON.stringify(espera); if (!ok) mal++; console.log(ok ? 'bien' : 'MAL ', que, JSON.stringify(sale), ok ? '' : `se esperaba ${JSON.stringify(espera)}`); };
const pag = async (q = '') => { const p = await nav.newPage(); p.on('pageerror', (e) => { mal++; console.log('EXC', e.message); }); await p.goto(base + q); return p; }, fase = (p) => p.evaluate(() => E.fase), aviso = (p) => p.evaluate(() => document.querySelector('.av-entera h4')?.textContent ?? null), pulsa = async (p) => { await p.bringToFront(); await p.click('.av-entera button'); await dor(400); };
const a = await pag(); await dor(300); es('la primera juega enseguida', [await fase(a), await a.evaluate(() => E.tarda < 100), await aviso(a)], ['juega', true, null]);
await a.reload(); await dor(1000); es('recargar no le quita el sitio', [await fase(a), await aviso(a)], ['juega', null]); console.log('   tarda', await a.evaluate(() => E.tarda), 'ms');
for (let i = 0; i < 10; i++) { await a.reload(); } await dor(1000); es('ni recargar diez veces seguidas', [await fase(a), await aviso(a)], ['juega', null]);
let b = await pag(); await dor(1300); es('la segunda avisa y espera', [await fase(b), await aviso(b)], ['pide', 'Ya está abierto en otra pestaña']); es('la primera sigue', await fase(a), 'juega');
if (FOTOS) await b.screenshot({ path: path.join(FOTOS, 'aviso1.png') });
await pulsa(b); await dor(1500); es('«Jugar aquí»: juega la segunda', [await fase(b), await aviso(b), await b.evaluate(() => E.quitado)], ['juega', null, true]); es('la primera, sin partida, se recarga y avisa', [await fase(a), await aviso(a)], ['pide', 'Ya está abierto en otra pestaña']);
await b.reload(); await dor(1500); es('la que juega recarga con la otra esperando: no pierde el sitio', [await fase(b), await fase(a)], ['juega', 'pide']);
await b.close(); await dor(6500); es('se cierra la segunda y la primera se ve: sigue sola', [await a.evaluate(() => document.hidden), await fase(a), await aviso(a)], [false, 'juega', null]);
await a.close();
{ // dos ventanas a la vista
  const cdp = await nav.target().createCDPSession(), v1 = await pag('?partida'); await dor(300); const [t] = await Promise.all([nav.waitForTarget((t) => t.url().endsWith('?ventana')), cdp.send('Target.createTarget', { url: `${base}?ventana`, newWindow: true })]), v2 = await t.page(); await dor(1500);
  es('dos ventanas: las dos a la vista', [await v1.evaluate(() => document.hidden), await v2.evaluate(() => document.hidden)], [false, false]); es('y la segunda espera', [await fase(v1), await fase(v2)], ['juega', 'pide']);
  for (let i = 0; i < 3; i++) { await v1.reload(); await dor(1500); } es('la que juega recarga tres veces: sigue siendo suya', [await fase(v1), await fase(v2), await v2.evaluate(() => E.veces)], ['juega', 'pide', 0]);
  await v1.close(); await dor(6500); es('se cierra: sigue la otra sola', [await fase(v2), await aviso(v2)], ['juega', null]); await v2.close(); await dor(300);
}
const c = await pag('?partida'); await dor(300); const d = await pag('?partida'); await dor(1300); await pulsa(d); es('con partida a medias, en pausa y con su aviso', [await fase(c), await aviso(c), await fase(d)], ['pausa', 'Has seguido en otra pestaña', 'juega']);
await c.bringToFront(); if (FOTOS) await c.screenshot({ path: path.join(FOTOS, 'aviso2.png') });
await pulsa(c); es('volver a la primera: la otra se queda en pausa', [await fase(c), await fase(d), await aviso(d)], ['juega', 'pausa', 'Has seguido en otra pestaña']);
for (let i = 0; i < 4; i++) { await pulsa(d); await pulsa(c); } es('ida y vuelta ocho veces', [await fase(c), await fase(d), await c.evaluate(() => E.veces)], ['juega', 'pausa', 5]);
await c.evaluate(() => T.pideSitio()); await dor(600); es('no cabe el juego: la otra pestaña suelta lo suyo', [await fase(d), await aviso(d)], ['pide', 'Ya está abierto en otra pestaña']);
// cierre brusco: se mata el proceso de la página que tiene el turno
const cs = await c.createCDPSession(); cs.send('Page.crash').catch(() => {}); await dor(1200); await d.bringToFront(); await dor(6500); es('se cae la pestaña que jugaba: la otra sigue sola', [await fase(d), await aviso(d)], ['juega', null]);
// y se mata el navegador entero
const pid = nav.process().pid; execSync(`kill -9 ${pid}; pkill -9 -f '[p]${path.basename(perfil).slice(1)}' || true`); await dor(800); for (const n of ['SingletonLock', 'SingletonSocket', 'SingletonCookie']) fs.rmSync(path.join(perfil, n), { force: true }); nav = await abre(); const g = await pag(); await dor(1200); es('tras matar el navegador, a la primera', [await fase(g), await aviso(g)], ['juega', null]);
// colgada: la que tiene el turno no responde
const h = await pag('?partida'); await dor(1200); g.evaluate(() => { const t = performance.now(); while (performance.now() - t < 6000); }).catch(() => {}); await dor(200); await pulsa(h); es('la otra está colgada: se le quita igual', [await fase(h), await aviso(h)], ['juega', null]);
// sin cerrojos, o prohibidos
const w = await nav.newPage(); await w.evaluateOnNewDocument(() => { Object.defineProperty(navigator, 'locks', { value: undefined }); }); await w.goto(base); await dor(300); es('navegador sin cerrojos: juega', [await fase(w), await aviso(w)], ['juega', null]);
const v = await nav.newPage(); await v.evaluateOnNewDocument(() => { Object.defineProperty(navigator, 'locks', { value: { request: () => Promise.reject(new DOMException('no', 'SecurityError')) } }); }); await v.goto(base); await dor(300); es('datos del sitio bloqueados: juega', [await fase(v), await aviso(v)], ['juega', null]);
await nav.close(); s.close(); fs.rmSync(RAIZ, { recursive: true, force: true }); console.log(mal ? `${mal} mal` : 'TODO BIEN'); process.exit(mal ? 1 : 0);
