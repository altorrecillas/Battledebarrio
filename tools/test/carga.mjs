// El camino normal, sin ?map: el menú se abre sin ningún mapa, se elige uno, se carga con una sola barra y se juega.
//   node tools/test/carga.mjs [parte…] [--mapa calle_del_sol] [--otro mp_plaza] [--dist carpeta] [--fotos carpeta]
// Partes (todas si no se dice ninguna; cada una cabe en un turno de la gráfica):
//   barra     sin navegador: la barra con fases rápidas, lentas y atascadas
//   camino    menú sin pedir nada de los mapas → desplegar → jugar → menú → repetir → otro mapa
//   cortes    se va la red a media carga: «Reintentar» sigue con el mismo mapa y modo, sin recargar la página; «Volver al menú», también
//   piezas    la red falla solo para unos archivos (las láminas que comparten los coches y las plantas, los sonidos) y luego vuelve: no falta nada
//   muda      la red ni llega ni se corta: la barra espera y se dice
//   grafica   se pierde la gráfica a media carga: se reabre y sigue sola con lo mismo, y no se queda dando vueltas
//   tapada    se cambia de pestaña a media carga
//   ahorro    con ahorro de datos no se adelanta nada
//   primera   primera visita de un equipo sin medir, y calidad sin mapa
//   directo   ?map=<id>, como siempre
// Se prueba la versión compilada (en desarrollo no hay lista de archivos ni hilo de descargas): la compila aquí mismo salvo que se dé --dist.
// Sale con código 1 si algo no es como debe.
import puppeteer from 'puppeteer-core';
import http from 'node:http'; import fs from 'node:fs'; import os from 'node:os'; import path from 'node:path'; import { fileURLToPath, pathToFileURL } from 'node:url';

const RAIZ = fileURLToPath(new URL('../../', import.meta.url)), PARTES = ['barra', 'camino', 'cortes', 'piezas', 'muda', 'grafica', 'tapada', 'ahorro', 'primera', 'directo'];
const args = process.argv.slice(2), op = {}, quiere = [];
for (let i = 0; i < args.length; i++) if (args[i].startsWith('--')) op[args[i].slice(2)] = args[++i]; else quiere.push(args[i]);
const MAPA = op.mapa || 'calle_del_sol', OTRO = op.otro || 'mp_plaza';
const S = (ms) => new Promise((r) => { setTimeout(r, ms); }), t0 = Date.now(), T = () => `${((Date.now() - t0) / 1000).toFixed(0).padStart(4)} s`;
let mal = 0;
const es = (que, sale, debe = true) => { const ok = JSON.stringify(sale) === JSON.stringify(debe); if (!ok) mal++; console.log(`${T()} ${ok ? 'bien ' : 'MAL  '} ${que}${ok ? '' : `: ${JSON.stringify(sale)}, y tenía que ser ${JSON.stringify(debe)}`}`); return ok; };
const toca = (p) => !quiere.length || quiere.includes(p);
for (const p of quiere) if (!PARTES.includes(p)) { console.log(`no hay parte «${p}»: ${PARTES.join(', ')}`); process.exit(2); }

// ------------------------------------------------------------------------------------------------------------------ la barra, sola
if (toca('barra')) {
  const { Barra } = await import(pathToFileURL(path.join(RAIZ, 'src/core/Barra.js')).href);
  const prueba = (que, fases, pasos) => { // pasos: [fase, segundos que tarda de verdad, avance(x) o null]
    let t = 0; const v = [], b = new Barra(fases, (p) => v.push(p), () => t);
    for (const [n, dura, k = (x) => x] of pasos) { b.avanza(n); for (let x = 0; x < 1; x += 0.1 / dura) { t += 0.1; if (k) b.avanza(n, k(x)); else b.tic(); } b.acaba(n); }
    const fin = v.at(-1), total = pasos.reduce((s, [, d]) => s + d, 0), media = v[Math.floor(v.length / 2)]; b.fin();
    es(`${que}: no baja nunca`, v.every((p, i) => !i || p >= v[i - 1]));
    es(`${que}: llega casi al final antes de acabar (${Math.round(fin * 100)} %) y por la mitad lleva el ${Math.round(media * 100)} %`, fin > 0.9 && fin < 1 && media > 0.2 && media < 0.85);
    es(`${que}: acaba en 1`, v.at(-1), 1); return total;
  };
  const F = { mundo: 7, sombreadores: 14, reflejos: 2, despliegue: 2.5, final: 3 };
  prueba('como estaba previsto', F, [['mundo', 7], ['sombreadores', 14], ['reflejos', 2], ['despliegue', 2.5], ['final', 3]]);
  prueba('red lenta', F, [['mundo', 90], ['sombreadores', 14], ['reflejos', 2], ['despliegue', 2.5], ['final', 3]]);
  prueba('equipo cuatro veces más lento', F, [['mundo', 28], ['sombreadores', 56], ['reflejos', 8], ['despliegue', 10], ['final', 12]]);
  prueba('fases que no dicen cómo van', F, [['mundo', 7, null], ['sombreadores', 14, null], ['reflejos', 2, null], ['despliegue', 2.5, null], ['final', 3, null]]);
  prueba('un avance que arranca a golpes', F, [['mundo', 12, (x) => (x < 0.5 ? 0 : x)], ['sombreadores', 20, (x) => x * x], ['reflejos', 2], ['despliegue', 1], ['final', 1]]);
  let t = 0; const v = [], b = new Barra(F, (p) => v.push(p), () => t); // se corta, espera un minuto con el aviso puesto y se repite la fase
  for (let i = 0; i < 40; i++) { t += 0.1; b.avanza('mundo', i / 80); } b.para(); const p = b.p; t += 60; b.anade(F); b.sigue();
  for (let i = 0; i < 70; i++) { t += 0.1; b.avanza('mundo', i / 70); }
  es('corte y reintento: sigue desde donde estaba, sin bajar ni saltar', [v.every((x, i) => !i || x >= v[i - 1]), v[41] - p < 0.02], [true, true]); b.para();
}
if (!PARTES.slice(1).some(toca)) fin();

// ------------------------------------------------------------------------------------------------------------------ servidor: lo compilado y public/, y la red que se corta
function fin() { console.log(mal ? `\n${mal} mal` : '\ntodo bien'); process.exit(mal ? 1 : 0); }
let dist = op.dist && path.resolve(op.dist);
if (!dist) {
  const { build } = await import('vite');
  dist = path.join(os.tmpdir(), `bdb-carga-${process.pid}`);
  process.on('exit', () => fs.rmSync(dist, { recursive: true, force: true }));
  await build({ root: RAIZ, logLevel: 'error', build: { outDir: dist, copyPublicDir: false, emptyOutDir: true } });
  console.log(`${T()} compilado`);
}
const TIPOS = { '.html': 'text/html; charset=utf-8', '.js': 'text/javascript', '.css': 'text/css', '.json': 'application/json', '.wasm': 'application/wasm', '.webp': 'image/webp', '.jpg': 'image/jpeg', '.png': 'image/png', '.svg': 'image/svg+xml' };
const red = { cortada: false, pedidos: [], lenta: 0, sin: null, muda: false }, tubos = new Set();
const servidor = http.createServer(async (req, res) => {
  const ruta = decodeURIComponent(req.url.split('?')[0]), f = [dist, path.join(RAIZ, 'public')].map((d) => path.join(d, ruta === '/' ? 'index.html' : ruta)).find((x) => fs.existsSync(x) && fs.statSync(x).isFile());
  red.pedidos.push(ruta);
  if (red.sin?.test(ruta)) { red.fallos = (red.fallos || 0) + 1; req.socket.destroy(); return; }
  if (red.lenta && ruta.startsWith('/assets/')) await S(red.lenta);
  while (red.muda) await S(50);
  if (!f) { res.writeHead(404, { 'Content-Type': 'text/html' }); res.end('no'); return; }
  res.writeHead(200, { 'Content-Type': TIPOS[path.extname(f)] || 'application/octet-stream', 'Content-Length': fs.statSync(f).size, 'Cache-Control': 'no-cache' });
  if (req.method === 'HEAD') res.end(); else fs.createReadStream(f).pipe(res);
});
servidor.on('connection', (s) => { if (red.cortada) { s.destroy(); return; } tubos.add(s); s.on('close', () => tubos.delete(s)); s.on('error', () => {}); });
await new Promise((r) => { servidor.listen(0, '127.0.0.1', r); });
const BASE = `http://127.0.0.1:${servidor.address().port}/`;
const corta = (si) => { red.cortada = si; if (si) for (const s of tubos) s.destroy(); };
const deMapas = (l = red.pedidos) => [...new Set(l.filter((u) => u.startsWith('/assets/env/')))];

// ------------------------------------------------------------------------------------------------------------------ el navegador
async function abre(consulta = '?quality=low', { antes = null, menu = true } = {}) {
  red.pedidos.length = 0; red.lenta = 0; red.sin = null; red.muda = false; corta(false);
  const perfil = fs.mkdtempSync(path.join(os.tmpdir(), 'bdb-carga-nav-'));
  const nav = await puppeteer.launch({ executablePath: '/usr/bin/chromium', headless: 'new', userDataDir: perfil, protocolTimeout: 280000, defaultViewport: { width: 1280, height: 720 },
    args: ['--use-angle=gl', '--ignore-gpu-blocklist', '--enable-gpu', '--autoplay-policy=no-user-gesture-required', '--window-size=1280,720'] });
  const p = (await nav.pages())[0], errores = [];
  p.on('console', (m) => { if (m.type() === 'error' && !/Failed to load resource|net::ERR/.test(m.text())) errores.push(m.text().slice(0, 300)); if (op.todo) console.log('     ', m.text().slice(0, 200)); });
  p.on('pageerror', (e) => errores.push(e.message.slice(0, 300)));
  await p.evaluateOnNewDocument(() => { // todo lo que enseña la pantalla de carga, para mirarlo después
    window.__carga = []; window.__abierta = Date.now();
    document.addEventListener('DOMContentLoaded', () => {
      const l = document.getElementById('loading'), b = document.getElementById('loading-bar');
      const mira = () => { const ve = !l.classList.contains('hidden'); window.__carga.push([Math.round(performance.now()), ve, parseFloat(b.style.width) || 0, l.classList.contains('aviso'), document.getElementById('loading-msg').textContent]); };
      new MutationObserver(mira).observe(l, { subtree: true, attributes: true, childList: true, characterData: true }); mira();
    });
  });
  if (antes) await p.evaluateOnNewDocument(antes);
  await p.goto(BASE + consulta, { waitUntil: 'domcontentloaded' });
  const v = { nav, p, errores,
    est: () => p.evaluate(() => { const g = window.__BDB, l = document.getElementById('loading'), ve = (id) => { const e = document.getElementById(id); return !!e && e.getClientRects().length > 0 && getComputedStyle(e).visibility === 'visible'; };
      return { estado: g?.state, mundo: g?.world?.id ?? null, motor: g?.engine?.world?.id ?? null, modo: g?.session?.mode ?? null, carga: !l.classList.contains('hidden'), aviso: l.classList.contains('aviso') ? document.getElementById('loading-msg').textContent : '', retry: ve('loading-retry'), volver: ve('loading-volver'), abierta: window.__abierta }; }),
    hasta: (f, seg = 120, ...a) => p.waitForFunction(f, { timeout: seg * 1000, polling: 60 }, ...a).catch(async (e) => { // se dice cómo estaba y se acaba: lo demás ya no vale
      console.log(`${T()} MAL   esperando «${String(f).slice(0, 120)}»: ${JSON.stringify(await v.est().catch(() => e.message))}\n       ${errores.join('\n       ')}`); await nav.close().catch(() => {}); process.exit(1); }),
    menu: () => v.hasta('window.__BDB_READY === true && __BDB.state === "menu"', 60),
    juega: (seg = 200) => v.hasta('window.__BDB?.session && __BDB.state === "playing" && !__BDB._desplegando && document.getElementById("loading").classList.contains("hidden")', seg),
    pulsa: async (sel) => { const h = await p.waitForSelector(sel, { visible: true, timeout: 20000 }); await h.evaluate((e) => e.scrollIntoView({ block: 'center' })); await S(80); await h.click(); },
    /** Jugar → modo → mapa → Desplegar, con el ratón. */
    async elige(mapa, modo = 1, veces = 1) {
      await v.pulsa('.m-item.primary'); await S(500); await v.pulsa(`.bdb-modes .bdb-card:nth-child(${modo})`); await v.pulsa(`.bdb-mapcard:has(img[src*="/${mapa}."])`); await S(250);
      if (veces > 1) { const h = await p.waitForSelector('.bdb-go'); await h.click({ count: veces }); } else await v.pulsa('.bdb-go');
    },
    /** Lo que ha hecho la barra desde la última vez que se preguntó. */
    async barra() { const l = await p.evaluate(() => { const x = window.__carga; window.__carga = x.slice(-1); return x; }); return resume(l); },
    foto: (n) => op.fotos && p.screenshot({ path: path.join(op.fotos, `carga_${n}.jpg`), type: 'jpeg', quality: 80 }),
    async cierra() { es('sin errores por consola', errores, []); await nav.close().catch(() => {}); fs.rmSync(perfil, { recursive: true, force: true }); } };
  if (menu) await v.menu();
  return v;
}
/** De lo apuntado: cuántas esperas ha habido (veces que la pantalla sale), si la barra ha bajado en alguna y a cuánto llegaba al quitarse. */
function resume(l) {
  let esperas = 0, bajadas = 0, antes = null, ultimo = 0;
  for (const [, ve, p, aviso] of l) { if (ve && !antes?.[0]) { esperas++; ultimo = 0; } if (ve || antes?.[0]) { if (antes?.[0] && p < ultimo - 0.05) bajadas++; ultimo = Math.max(ultimo, p); } antes = [ve, aviso]; }
  return { esperas, bajadas, ultimo: Math.round(ultimo) };
}

// ------------------------------------------------------------------------------------------------------------------ el camino
if (toca('camino')) {
  console.log('\n— camino —');
  const v = await abre(), { p } = v;
  let e = await v.est();
  es('el menú sale sin mapa', [e.estado, e.mundo, e.motor, e.carga], ['menu', null, null, false]);
  es('y sin haber pedido nada de ninguno', deMapas(), []);
  await v.hasta('__BDB._armas', 60); await S(1500);
  es('con el menú delante se traen los soldados y las armas', ['characters/soldado.glb', 'characters/movimiento.bdm', 'weapons/toro_ar.glb', 'weapons/arms.glb'].filter((f) => !red.pedidos.includes(`/assets/${f}`)), []);
  es('y de los mapas, nada todavía', deMapas(), []);
  const vueltas = await p.evaluate(async () => { const E = __BDB.engine, P = E.pipeline.constructor.prototype, r = P.render; let n = 0; P.render = function (...a) { n++; return r.apply(this, a); }; const a = E.time.frame, m = __BDB.mando, s = m.sondea; let l = 0; m.sondea = function (...x) { l++; return s.apply(this, x); }; await new Promise((ok) => { setTimeout(ok, 700); }); P.render = r; delete m.sondea; return [E.time.frame - a > 15, l > 15, n]; });
  es('el bucle sigue (y lee el mando) sin dibujar la escena vacía', vueltas, [true, true, 0]);
  await v.foto('menu'); await v.barra();

  await v.elige(MAPA, 2, 2); // doble clic en «Desplegar»
  await v.hasta('!document.getElementById("loading").classList.contains("hidden")', 5); await S(1500); await v.foto('cargando');
  await v.juega(); e = await v.est();
  es('se juega en el mapa y el modo elegidos', [e.mundo, e.motor, e.modo], [MAPA, MAPA, 'ffa']);
  es('una sola espera, una barra que no baja y que acaba en 100', await v.barra(), { esperas: 1, bajadas: 0, ultimo: 100 });
  es('solo se ha pedido ese mapa', deMapas().filter((u) => u.startsWith('/assets/env/maps/') && !u.includes(`/${MAPA}`)), []);
  es('el ratón entra capturado: sin otro clic', await p.evaluate(() => [!!document.pointerLockElement, __BDB.engine.paused]), [true, false]);
  const ms = await p.evaluate(async () => { const l = []; let a = performance.now(); while (l.length < 180) { await new Promise((ok) => { requestAnimationFrame(ok); }); const b = performance.now(); l.push(b - a); a = b; } return l.sort((x, y) => x - y); });
  console.log(`       primeros 180 fotogramas: la mitad por debajo de ${ms[90].toFixed(0)} ms, el peor ${ms.at(-1).toFixed(0)}; más de 50 ms: ${ms.filter((x) => x > 50).length}`);
  await v.foto('partida');

  await p.evaluate(() => __BDB.quitToMenu()); await S(1500); e = await v.est();
  es('al volver, el mapa sigue cargado', [e.estado, e.mundo], ['menu', MAPA]);
  await p.evaluate(() => __BDB._listo?.promesa); await v.barra(); let n = red.pedidos.length; const t = Date.now();
  await v.elige(MAPA); await v.juega(60); e = await v.est();
  console.log(`       repetir mapa: ${((Date.now() - t) / 1000).toFixed(1)} s contando los clics`);
  es('repetir mapa no baja nada', [e.mundo, e.modo, deMapas(red.pedidos.slice(n))], [MAPA, 'tdm', []]);
  es('una espera y sin bajadas', await v.barra(), { esperas: 1, bajadas: 0, ultimo: 100 });
  await p.evaluate(() => __BDB.quitToMenu()); await S(800); await p.evaluate(() => __BDB._listo?.promesa); await v.barra(); n = red.pedidos.length;

  const viejo = await p.evaluateHandle(() => new WeakRef(__BDB.world.root));
  await v.elige(OTRO); await v.juega(); e = await v.est();
  es('otro mapa', [e.mundo, e.motor, await p.evaluate((w) => __BDB.engine.scene.children.filter((o) => /^world:/.test(o.name)).length, viejo)], [OTRO, OTRO, 1]);
  es('una espera y sin bajadas', await v.barra(), { esperas: 1, bajadas: 0, ultimo: 100 });
  es('los soldados y las armas no se bajan otra vez', red.pedidos.slice(n).filter((u) => /^\/assets\/(characters|weapons)\//.test(u)), []);
  await v.cierra();
}

// ------------------------------------------------------------------------------------------------------------------ cortes de red
if (toca('cortes')) {
  console.log('\n— cortes —');
  const v = await abre(), { p } = v, { abierta } = await v.est();
  await v.elige(MAPA, 2); await v.hasta('__BDB.engine.assets.delMapa.hechos > 8', 60); corta(true);
  await v.hasta('document.getElementById("loading").classList.contains("aviso")', 90); let e = await v.est(); await v.foto('corte');
  es('corte a media carga: aviso con las dos salidas', [/cortado la descarga del mapa/.test(e.aviso), e.retry, e.volver, e.mundo], [true, true, true, null]);
  es('y el ratón suelto para pulsarlas', await p.evaluate(() => !!document.pointerLockElement), false);
  await v.pulsa('#loading-retry'); await S(1500); e = await v.est(); // sin red todavía: otra vez el aviso
  await v.hasta('document.getElementById("loading").classList.contains("aviso")', 90); es('reintentar sin red: se vuelve a decir', true); corta(false);
  await v.pulsa('#loading-retry'); await v.juega(); e = await v.est();
  es('con la red de vuelta sigue con el mismo mapa y modo, sin recargar', [e.mundo, e.modo, e.abierta === abierta], [MAPA, 'ffa', true]);
  es('la barra tampoco baja por eso', (await v.barra()).bajadas, 0);
  es('y el mundo es uno solo y entero', await p.evaluate(() => [__BDB.engine.scene.children.filter((o) => /^world:/.test(o.name)).length, __BDB.world.piezas.count > 100, __BDB.engine.collision.ready]), [1, true, true]);
  await p.evaluate(() => __BDB.quitToMenu()); await S(500);

  await v.elige(OTRO, 1); await v.hasta('__BDB.engine.assets.delMapa.pedidos > __BDB.engine.assets.delMapa.hechos + 20', 60); corta(true);
  await v.hasta('document.getElementById("loading").classList.contains("aviso")', 90);
  await v.pulsa('#loading-volver'); await v.hasta('document.getElementById("loading").classList.contains("hidden")', 20); await S(700); e = await v.est();
  es('«Volver al menú»: menú sin mapa', [e.estado, e.mundo, e.motor, e.abierta === abierta], ['menu', null, null, true]); await v.foto('corte_menu');
  corta(false); await v.barra();
  await v.elige(MAPA, 3); await v.juega(); e = await v.est();
  es('y desde ahí se entra en otro', [e.mundo, e.modo, await v.barra()], [MAPA, 'practice', { esperas: 1, bajadas: 0, ultimo: 100 }]);
  v.errores.length = 0; // lo que haya dicho la consola de los cortes
  await v.cierra();
}

// ------------------------------------------------------------------------------------------------------------------ unos archivos sí y otros no
if (toca('piezas')) {
  console.log('\n— piezas sueltas —');
  const v = await abre(), { p } = v, { abierta } = await v.est(), LAMINAS = /\/env\/props\/mp_(coches|costa)_\w+\.webp/;
  const sinTextura = () => p.evaluate(async () => { // lo que dice el archivo de cada modelo frente a lo que lleva su material
    const mal = [];
    for (const [k, pr] of __BDB.engine.assets._cache) {
      const g = k.startsWith('gltf:') && await pr.catch(() => null); if (!g?.parser) continue;
      g.scene.traverse((o) => { for (const m of [].concat(o.material || [])) { const d = g.parser.json.materials?.[g.parser.associations?.get(m)?.materials]; if (d && ((d.pbrMetallicRoughness?.baseColorTexture && !m.map) || (d.normalTexture && !m.normalMap))) mal.push(`${k.split('/').pop()}:${m.name}`); } });
    }
    return [...new Set(mal)]; });
  red.sin = /\/assets\/audio\/(weapons|footsteps)\//; // un corte que solo pilla a los sonidos, con el menú delante
  await v.elige('mp_plaza', 2); red.sin = /\/assets\/audio\/(weapons|footsteps)\/|\/env\/props\/mp_(coches|costa)_\w+\.webp/;
  await v.hasta('document.getElementById("loading").classList.contains("aviso")', 90);
  es('faltan las láminas de los coches y de las plantas: se dice, no se juega sin ellas', /cortado la descarga del mapa/.test((await v.est()).aviso));
  const mudos = await p.evaluate(() => __BDB.audio.bank.cut.size); red.sin = null;
  await v.pulsa('#loading-retry'); await v.hasta('document.getElementById("loading").classList.contains("aviso") || (__BDB.state === "playing" && document.getElementById("loading").classList.contains("hidden"))', 200);
  let e = await v.est(); es('con la red bien basta con reintentar una vez', [e.aviso, e.mundo, e.modo, e.abierta === abierta], ['', 'mp_plaza', 'ffa', true]);
  es('y el ratón entra capturado', await p.evaluate(() => [!!document.pointerLockElement, __BDB.engine.paused]), [true, false]);
  es('ninguna pieza sin su textura', await sinTextura(), []);
  await v.hasta('!__BDB.audio.bank.cut.size && !__BDB.audio.bank.active', 60); es(`los ${mudos} sonidos que no llegaron se piden otra vez solos`, [mudos > 0, await p.evaluate(() => __BDB.audio.bank.failed.size)], [true, 0]);
  await p.evaluate(() => __BDB.quitToMenu()); await S(500); await v.elige(MAPA); await v.juega(); // otro mapa, para que la Plaza se vuelva a cargar
  await v.cierra();
  const w = await abre('?quality=low&almacen=0'); await w.barra(); await w.elige('mp_plaza'); while (!red.pedidos.some((u) => LAMINAS.test(u))) await S(5);
  red.sin = LAMINAS; red.fallos = 0; for (const s of tubos) s.destroy(); await S(1500); red.sin = null; const fallos = red.fallos; await w.juega(); e = await w.est();
  es(`un corte de segundo y medio en las láminas (${fallos} peticiones falladas) ni se nota`, [fallos > 0, (await w.barra()).esperas, await w.p.evaluate(() => [...__BDB.engine.assets._cache.keys()].filter((k) => k.startsWith('gltf:') && /coche|furgon/.test(k)).length > 0)], [true, 1, true]);
  w.errores.length = 0; await w.cierra();
}
if (toca('muda')) { console.log('\n— red muda —');
  const v = await abre(); await v.barra(); red.lenta = 300;
  await v.elige(MAPA); while (deMapas().length < 30) await S(5); red.muda = true; await S(4500);
  const mira = () => v.p.evaluate(() => [parseFloat(document.getElementById('loading-bar').style.width), document.getElementById('loading-nota').textContent]), [a, dice] = await mira(); await S(4000); const [b] = await mira(); red.muda = false; red.lenta = 0;
  es(`sin que llegue nada la barra no sigue (${a} → ${b} %) y se dice: «${dice}»`, [b - a < 1, /esperando a la red/.test(dice)], [true, true]);
  await v.juega(); es('y al volver la red se acaba sin más', await v.barra(), { esperas: 1, bajadas: 0, ultimo: 100 }); v.errores.length = 0; await v.cierra();
}

// ------------------------------------------------------------------------------------------------------------------ la gráfica
if (toca('grafica')) {
  console.log('\n— gráfica —');
  const v = await abre(), { p } = v;
  const pierde = () => p.evaluate(() => { const gl = __BDB.engine.renderer.backend.gl; gl.getExtension('WEBGL_lose_context').loseContext(); });
  let { abierta } = await v.est();
  await v.elige(MAPA, 2); await v.hasta('__BDB.engine.assets.delMapa.hechos > 8', 60); await pierde();
  await v.hasta('document.getElementById("loading").classList.contains("aviso")', 20); let e = await v.est();
  es('se pierde la gráfica a media carga: se dice y se reinicia', [/gráfica/.test(e.aviso), e.volver], [true, false]); await v.foto('grafica');
  await v.hasta((a) => window.__abierta && window.__abierta !== a, 30, abierta); ({ abierta } = await v.est());
  await v.juega(); e = await v.est();
  es('al volver sigue solo con el mismo mapa y modo', [e.mundo, e.modo], [MAPA, 'ffa']);
  es('sin dejar nada apuntado', await p.evaluate(() => [sessionStorage.getItem('bdb.despliegue'), __BDB._retomado]), [null, 0]);
  await p.evaluate(() => __BDB.quitToMenu()); await S(500);
  // y si se pierde siempre: se para, no se queda reiniciándose
  let reinicios = 0;
  await v.elige(OTRO, 1);
  for (; reinicios < 8; reinicios++) {
    await v.hasta('window.__BDB?._desplegando && __BDB.engine?.assets?.delMapa.hechos > 4', 60); await pierde();
    await v.hasta('document.getElementById("loading").classList.contains("aviso")', 20); e = await v.est();
    if (e.retry) break; // ya no lo intenta solo: lo deja en manos del jugador
    await v.hasta((a) => window.__abierta && window.__abierta !== a, 30, abierta); ({ abierta } = await v.est());
    await v.hasta('window.__BDB_READY === true', 60); if (!(await p.evaluate(() => !!__BDB._desplegando))) break; // ha vuelto al menú
  }
  es(`perdiéndola siempre, se para (${reinicios} reinicios)`, reinicios < 5); console.log(`       ${JSON.stringify(await v.est())}`);
  v.errores.length = 0;
  await v.cierra();
}

// ------------------------------------------------------------------------------------------------------------------ lo demás
if (toca('tapada')) { console.log('\n— pestaña tapada —'); // pestaña de fondo: el navegador no da fotogramas y los temporizadores van a uno por segundo
  const v = await abre('?quality=low', { antes: () => {
    let tapada = false, n = 1e6; const raf = window.requestAnimationFrame.bind(window), st = window.setTimeout.bind(window), vivos = new Map();
    Object.defineProperty(document, 'hidden', { get: () => tapada }); Object.defineProperty(document, 'visibilityState', { get: () => (tapada ? 'hidden' : 'visible') });
    window.requestAnimationFrame = (f) => { const id = ++n, pide = () => raf((t) => { if (!tapada && vivos.delete(id)) f(t); }); vivos.set(id, pide); if (!tapada) pide(); return id; };
    window.cancelAnimationFrame = (id) => { vivos.delete(id); };
    window.setTimeout = (f, ms = 0, ...a) => st(f, tapada ? Math.max(ms, 1000) : ms, ...a);
    window.__tapa = (si) => { tapada = si; document.dispatchEvent(new Event('visibilitychange')); if (!si) for (const pide of [...vivos.values()]) pide(); };
  } }), { p } = v;
  await v.elige(MAPA); await v.hasta('__BDB.engine.assets.delMapa.hechos > 8', 60); const t = Date.now(); await p.evaluate(() => __tapa(true));
  for (let i = 0; i < 300 && await p.evaluate(() => !(__BDB.session && !__BDB._desplegando)); i++) await S(500);
  const e = await v.est(); es(`tapada a media carga, acaba igual (${((Date.now() - t) / 1000).toFixed(0)} s)`, [e.estado, e.mundo, e.carga], ['playing', MAPA, false]);
  await p.evaluate(() => __tapa(false)); await S(1500); es('y al volver la partida anda', await p.evaluate(async () => { const a = __BDB.engine.time.frame; await new Promise((ok) => { setTimeout(ok, 800); }); return __BDB.engine.time.frame > a + 5; }));
  await v.cierra();
}
if (toca('ahorro')) { console.log('\n— ahorro de datos —'); // se paga por datos: en el menú no se baja nada que no se haya pedido
  const v = await abre('?quality=low', { antes: () => { Object.defineProperty(Navigator.prototype, 'connection', { get: () => ({ saveData: true, effectiveType: '4g', addEventListener() {} }) }); } }), { p } = v;
  await S(4000); es('ahorro de datos: ni mapas, ni soldados, ni armas, ni sonidos de partida', red.pedidos.filter((u) => /^\/assets\/(env|characters|weapons|audio\/(weapons|impacts|footsteps))\//.test(u)), []);
  await v.elige(MAPA); await v.juega(); const e = await v.est(); es('y se juega igual', [e.estado, e.mundo, (await v.barra()).bajadas], ['playing', MAPA, 0]);
  await S(2500); es('con sus sonidos', red.pedidos.some((u) => u.startsWith('/assets/audio/weapons/')));
  await v.cierra();
}
if (toca('primera')) { console.log('\n— primera visita —'); // sin ?quality: la prueba corta del equipo, que necesita un mapa, se hace con el primero que se juega
  const v = await abre('?webgl=1'), { p } = v;
  es('primera visita: falta por medir y el menú ya está', await p.evaluate(() => [__BDB.equipo.porMedir, __BDB.world]), [true, null]);
  const pide = async (re, seg) => { for (let i = 0; i < seg * 10 && !red.pedidos.some((u) => re.test(u)); i++) await S(100); return red.pedidos.some((u) => re.test(u)); };
  es('sin medir, los soldados y las armas solo se descargan: aún no se sabe con qué texturas', [await pide(/characters\/soldado\.glb/, 15), await p.evaluate(() => !!__BDB._comunes)], [true, false]);
  await v.pulsa('.m-item.primary'); await S(1500);
  const carteles = () => p.evaluate(() => Object.fromEntries([...document.querySelectorAll('.bdb-mapcard')].map((c) => [c.querySelector('img')?.src.split('/').pop().split('.')[0], c.querySelector('.mp-e').dataset.que]))), dicen = [];
  for (let i = 0; i < 12; i++) { dicen.push(...Object.values(await carteles())); await S(300); }
  es('con Jugar abierto y sin pulsar ninguna tarjeta, ninguna dice que se esté descargando', [...new Set(dicen)], ['falta']); red.lenta = 400;
  await v.pulsa(`.bdb-mapcard:has(img[src*="/${OTRO}."])`); await S(2600); let c = await carteles(); es('y al pulsar una, solo esa', Object.keys(c).filter((k) => c[k] === 'baja'), [OTRO]); red.lenta = 0;
  await v.pulsa('.p-close');
  es('«Volver a medir» sin mapa se deja para cuando lo haya', await p.evaluate(() => __BDB.equipo.vuelveAMedir()), 'Se medirá al entrar en el próximo mapa'); await p.evaluate(() => { __BDB.equipo.pendiente = false; });
  await p.evaluate(() => __BDB.applySettings({ quality: 'medium', autoQuality: true })); await S(300); es('cambiar la calidad sin mapa no enseña ninguna carga', [(await v.est()).carga, await p.evaluate(() => __BDB.engine.preset === __BDB.engine.pipeline.preset)], [false, true]);
  await v.barra(); await v.elige(MAPA); await v.juega(); const e = await v.est();
  es('se ha medido antes de empezar', [e.mundo, await p.evaluate(() => [__BDB.equipo.porMedir, !!window.__BDB_EQUIPO, !!JSON.parse(localStorage.getItem('bdb.equipo.v1'))?.calidad])], [MAPA, [false, true, true]]);
  es('dentro de la misma espera', await v.barra(), { esperas: 1, bajadas: 0, ultimo: 100 });
  await v.cierra();
  // un equipo flojo de verdad: la prueba le baja la calidad, y los soldados y las armas tienen que ir con ella
  const w = await abre('?webgl=1', { antes: () => { localStorage.clear(); } }); await S(3000);
  const de = await w.p.evaluate(() => { const q = __BDB.equipo; q.prueba = async () => ({ js: 8, grafica: 60, ms: 60, hz: 60, n: 70, dura: 1 }); return __BDB.settings.quality; });
  await w.elige(MAPA); await w.juega();
  const t = await w.p.evaluate(() => { let lado = 0, n = 0; for (const ro of __BDB.engine.renderer._objects._renderObjects) { const m = ro.material; if (!/^M_Soldier|^M_arms/.test(m?.name || '')) continue; n++; for (const b of ro.getBindings()) for (const x of b.bindings) if (x.isSampledTexture && x.texture?.mipmaps?.length) lado = Math.max(lado, x.texture.mipmaps[0].width); } return { calidad: __BDB.settings.quality, tope: __BDB.engine.preset.texMax ?? null, n, lado }; });
  es(`la prueba baja de ${de} a ${t.calidad}: soldados y brazos con texturas de ${t.lado} de lado (${t.n} dibujos)`, [t.calidad !== de, t.n > 0, t.lado > 0 && t.lado <= t.tope], [true, true, true]);
  await w.cierra();
}
if (toca('directo')) { console.log('\n— ?map —'); const v = await abre(`?quality=low&map=${MAPA}`), e = await v.est(); es('?map=<id> sigue cargándolo al abrir', [e.estado, e.mundo, e.carga], ['menu', MAPA, false]); await v.elige(MAPA); await v.juega(60); es('y se juega', (await v.est()).mundo, MAPA); await v.cierra(); }
fin();
