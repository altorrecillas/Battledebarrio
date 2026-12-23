// Mide la carga: del arranque al menú y de «Desplegar» a jugar (Chromium headless, WebGL2).
//
//   node tools/world/test/arranque.mjs [--url "/?quality=high&dynres=0&map=albanchez"] [--perfil] [--texturas 40] [--descargas 25]
//                                      [--veces 2] [--pausa 0] [--guarda carpeta]
//
// Marcas de window.__BDB_BOOT, lo que se baja (bytes y por qué archivo), memoria de texturas y nº de programas.
//   --perfil      perfil de CPU de cada tramo: funciones propias y totales que más tardan
//   --texturas N  las N texturas más grandes de la gráfica, con su dueño
//   --descargas N los N archivos más pesados
//   --veces N     despliega N veces seguidas (la segunda ya tiene todo en caché)
//   --pausa S     espera S segundos en el menú antes de desplegar (deja acabar lo que se prepara de fondo)
//   --guarda DIR  deja ahí los .cpuprofile para abrirlos en las herramientas del navegador
//   --webgpu      con WebGPU en la gráfica (en Chromium de Linux hace falta pedirle Vulkan; sin eso solo hay WebGL2)
//   --cpu         sin gráfica (SwiftShader): lentísimo, pero valida cualquiera de los dos caminos sin turno de gpu.sh. Con
//                 --w 480 --h 270 y «taskset -c 0-3»; de los tiempos solo valen los de JavaScript
//   --programas   lista los programas de sombreado: material, tamaño y cuántas mallas lo usan; y los que se crean al desplegar
//   --porque      cuenta los objetos que three rehace porque ha cambiado la clave de su sombreador, y qué parte de la clave ha cambiado
//   --listo       antes de desplegar espera a que acabe lo que el menú prepara por detrás
//   --mapa ID · --calidad low|medium|high|ultra · --extra '&k=v'
//   --escalon N   arranca en el escalón N de GpuGuard (1: texturas de 1024 como mucho; 2: 512 y WebGL2)
//   --foto DIR    deja una captura del menú y otra de la partida
//   --menu        se queda en el menú (no despliega)
import puppeteer from 'puppeteer-core';
import { servir } from '../../test/servidor.mjs';
import { fotograma } from './fotograma.mjs';
import fs from 'node:fs';
import path from 'node:path';

const argv = process.argv.slice(2);
const opts = {};
for (let i = 0; i < argv.length; i++) if (argv[i].startsWith('--')) { const k = argv[i].slice(2); opts[k] = ['perfil', 'log', 'webgpu', 'cpu', 'programas', 'menu', 'listo', 'porque'].includes(k) ? true : argv[++i]; }
const { url } = await servir(opts.url, `/?quality=${opts.calidad || 'high'}&dynres=0&map=${opts.mapa || 'albanchez'}${opts.extra || ''}`);
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
const W = Number(opts.w || 1920), H = Number(opts.h || 1080);
const browser = await puppeteer.launch({
  executablePath: '/usr/bin/chromium', headless: 'new',
  args: [...{
    webgl: ['--use-angle=gl'],
    webgpu: ['--enable-unsafe-webgpu', '--enable-features=Vulkan', '--use-angle=vulkan', '--disable-vulkan-surface'], // sin superficie: con pantalla virtual no la hay
    cpu: ['--use-angle=swiftshader', '--enable-unsafe-swiftshader', '--disable-gpu-watchdog'],
    webgpucpu: ['--enable-unsafe-webgpu', '--use-webgpu-adapter=swiftshader', '--use-angle=swiftshader', '--disable-gpu-watchdog'],
  }[(opts.webgpu ? 'webgpu' : '') + (opts.cpu ? 'cpu' : '') || 'webgl'], '--ignore-gpu-blocklist', '--enable-gpu', '--autoplay-policy=no-user-gesture-required', '--disable-background-timer-throttling',
    '--disable-renderer-backgrounding', '--disable-backgrounding-occluded-windows', `--window-size=${W},${H}`],
  defaultViewport: { width: W, height: H, deviceScaleFactor: 1 }, protocolTimeout: 1800000,
});
const page = await browser.newPage();
let errors = 0;
const t0 = Date.now();
page.on('console', (m) => {
  const s = m.text();
  if (m.type() === 'error') { errors++; if (errors < 10) console.log('[error]', s.slice(0, 400)); }
  else if (opts.log || /^\[(boot|engine|world|nav|ai|collision|sondas|probes|texturas|carga)\]/.test(s)) console.log(`${((Date.now() - t0) / 1000).toFixed(1).padStart(6)} s ${s.slice(0, 420)}`);
});
page.on('pageerror', (e) => { errors++; console.log('[pageerror]', e.message.slice(0, 400)); });
const cdp = await page.createCDPSession();
await cdp.send('Network.enable');
const reqs = new Map();
let fase = 'menú';
cdp.on('Network.requestWillBeSent', (e) => reqs.set(e.requestId, { url: e.request.url, fase, t: e.timestamp }));
cdp.on('Network.loadingFinished', (e) => { const r = reqs.get(e.requestId); if (r) { r.bytes = e.encodedDataLength; r.fin = e.timestamp; } });

const nombre = (f) => `${f.functionName || '(anónima)'} ${f.url.replace(/^https?:\/\/[^/]+\//, '').replace(/\?.*$/, '').replace(/^.*node_modules\//, '').replace(/^.*\/deps\//, 'deps/')}:${f.lineNumber + 1}`;
function resume(p, titulo) {
  const byId = new Map(p.nodes.map((n) => [n.id, n]));
  const self = new Map(), dt = p.timeDeltas;
  p.samples.forEach((id, i) => self.set(id, (self.get(id) || 0) + (dt[i] || 0)));
  const padre = new Map();
  for (const n of p.nodes) for (const c of n.children || []) padre.set(c, n.id);
  const propio = {}, total = {};
  for (const [id, us] of self) {
    const n = byId.get(id), k = nombre(n.callFrame);
    propio[k] = (propio[k] || 0) + us;
    const vistos = new Set();
    for (let q = id; q !== undefined; q = padre.get(q)) { const kk = nombre(byId.get(q).callFrame); if (!vistos.has(kk)) { vistos.add(kk); total[kk] = (total[kk] || 0) + us; } }
  }
  const lista = (o, n) => Object.entries(o).sort((a, b) => b[1] - a[1]).slice(0, n).map(([k, v]) => `    ${(v / 1000).toFixed(0).padStart(7)} ms  ${k}`).join('\n');
  console.log(`\n== perfil ${titulo}: ${((p.endTime - p.startTime) / 1e6).toFixed(1)} s\n  propio\n${lista(propio, 30)}\n  total\n${lista(total, 60)}\n`);
}
const perfil = async (titulo, f) => {
  if (!opts.perfil) return f();
  await cdp.send('Profiler.enable');
  await cdp.send('Profiler.setSamplingInterval', { interval: 500 });
  await cdp.send('Profiler.start');
  const r = await f();
  const { profile } = await cdp.send('Profiler.stop');
  if (opts.guarda) { fs.mkdirSync(opts.guarda, { recursive: true }); fs.writeFileSync(path.join(opts.guarda, `${titulo}.cpuprofile`), JSON.stringify(profile)); }
  resume(profile, titulo);
  return r;
};
const memoria = () => page.evaluate(() => {
  const e = window.__BDB_ENGINE, m = e.renderer.info.memory;
  return { texturasMB: Math.round(m.texturesSize / 1048576), texturas: m.textures, bufferesMB: Math.round((m.attributesSize + m.indexAttributesSize) / 1048576), geometrias: m.geometries, programas: e.renderer._pipelines?.programs?.fragment?.size, montonMB: Math.round((performance.memory?.usedJSHeapSize || 0) / 1048576), cargados: e.assets.loaded, compresor: e.assets.compressor.stats };
});

// seguimiento de texturas desde el principio, para saber de quién es cada una
if (opts.escalon) await page.evaluateOnNewDocument((n) => { try { sessionStorage.setItem('bdb.grafica', JSON.stringify({ n, t: Date.now() })); } catch (e) { /* about:blank */ } }, Number(opts.escalon));
await page.evaluateOnNewDocument(() => {
  const Real = window.WebSocket;
  window.WebSocket = function (u, p) { return String(p || '').includes('vite') ? { addEventListener() {}, removeEventListener() {}, send() {}, close() {}, readyState: 0 } : new Real(u, p); };
  window.__TEX = new Map();
  let eng;
  Object.defineProperty(window, '__BDB_ENGINE', {
    configurable: true, get: () => eng,
    set(e) {
      eng = e;
      // cuánto espera y trabaja cada paso de las texturas (suma de todas, que van en paralelo)
      const C = e.assets.compressor, Tm = (window.__PASOS = {});
      const mide = (o, k, n) => { const f = o[k]; if (f) o[k] = async function (...a) { const t = performance.now(), m = (Tm[n] ??= { veces: 0, ms: 0, juntas: 0, max: 0, fin: 0 }); m.veces++; m.max = Math.max(m.max, ++m.juntas); try { return await f.apply(this, a); } finally { m.juntas--; m.ms = Math.round(m.ms + performance.now() - t); m.fin = Math.round(performance.now()); } }; };
      mide(C, 'compress', 'comprimir'); mide(C, '_slot', 'esperar turno'); mide(C, '_sobran', 'medir detalle'); mide(e.renderer, 'readRenderTargetPixelsAsync', 'leer de la gráfica');
      mide(e.assets, '_baja', 'descargar'); mide(window, 'createImageBitmap', 'descodificar'); mide(e.assets.gltfLoader, 'parseAsync', 'leer glTF');
      const O = e.renderer._objects, crea = O.createRenderObject, vistos = new Map();
      window.__PORQUE = {};
      O.createRenderObject = function (nodes, geometries, renderer, object, material, scene, camera, lightsNode, ctx, ...r) {
        const ro = crea.call(this, nodes, geometries, renderer, object, material, scene, camera, lightsNode, ctx, ...r);
        try {
          const env = nodes.getEnvironmentNode?.(scene);
          const k = { material: ro.getMaterialCacheKey(), geometría: ro.getGeometryCacheKey?.(), luces: lightsNode?.getCacheKey(true), entorno: env?.getCacheKey(), contexto: `${renderer.contextNode?.id}.${renderer.contextNode?.version}`, sombra: object.receiveShadow, versión: material.version };
          const id = `${object.id}|${material.id}|${ctx.id}|${lightsNode?.id}`, antes = vistos.get(id);
          if (antes) { const q = Object.keys(k).filter((x) => k[x] !== antes[x]).join('+') || 'nada'; const c = `${window.__BDB_BOOT ? Object.keys(window.__BDB_BOOT).pop() : ''}: ${q}`; (window.__PORQUE[c] ??= {}); window.__PORQUE[c][material.name || material.type] = (window.__PORQUE[c][material.name || material.type] || 0) + 1; }
          vistos.set(id, k);
        } catch (err) { window.__PORQUE.error = String(err); }
        return ro;
      };
      const info = e.renderer.info, oc = info.createTexture.bind(info), od = info.destroyTexture.bind(info), ou = info.updateTexture?.bind(info);
      const apunta = (t) => window.__TEX.set(t, info.memoryMap.get(t)?.size ?? 0);
      info.createTexture = (t, o) => { oc(t, o); apunta(t); };
      info.destroyTexture = (t) => { od(t); window.__TEX.delete(t); };
      if (ou) info.updateTexture = (t, o) => { ou(t, o); apunta(t); };
    },
  });
});

await perfil('menu', async () => {
  await page.goto(url, { waitUntil: 'domcontentloaded' });
  await page.waitForFunction('window.__BDB_READY === true', { timeout: opts.cpu ? 1700000 : 280000, polling: 100 });
});
console.log('pasos de carga', JSON.stringify(await page.evaluate(() => window.__PASOS)));
console.log('menú', JSON.stringify(await page.evaluate(() => window.__BDB_BOOT)), JSON.stringify(await memoria()));
const programas = () => page.evaluate(() => {
  const p = window.__BDB_ENGINE.renderer._pipelines, l = [];
  for (const [k, f] of [['v', p.programs.vertex], ['f', p.programs.fragment]]) for (const x of f.values()) l.push({ k, n: x.name || '', b: x.code?.length || 0, u: x.usedTimes });
  return l;
});
if (opts.programas) for (const x of (await programas()).filter((x) => x.k === 'f').sort((a, b) => b.b - a.b)) console.log(`  ${String(x.b).padStart(7)} letras x${x.u} ${x.n}`);
const foto = async (n) => {
  if (!opts.foto) return;
  fs.mkdirSync(opts.foto, { recursive: true });
  const f = path.join(opts.foto, `${n}.png`);
  await page.screenshot({ path: f });
  if (opts.webgpu) fs.writeFileSync(f.replace(/png$/, 'jpg'), await fotograma(page)); // el .png solo trae el marcador
};
if (opts.pausa) await sleep(Number(opts.pausa) * 1000);
if (opts.listo) await page.evaluate(() => window.__BDB._listo?.promesa);
if (opts.listo || opts.pausa) console.log('menú, preparado', JSON.stringify(await page.evaluate(() => window.__BDB_BOOT)), JSON.stringify(await memoria()));
await foto('menu');
if (opts.programas) await page.evaluate(() => {
  const f = window.__BDB_ENGINE.renderer._pipelines.programs.fragment, set = f.set.bind(f);
  window.__NUEVOS = [];
  f.set = (k, v) => { window.__NUEVOS.push(v.name || '?'); return set(k, v); };
});
for (let v = 1; !opts.menu && v <= Number(opts.veces || 1); v++) {
  fase = `despliegue ${v}`;
  const ms = await perfil(`despliegue_${v}`, () => page.evaluate(async () => { const t = performance.now(); await window.__BDB.startMatch({ mode: 'tdm', loadout: { primary: 'toro_ar', secondary: 'bravo_pistol' } }); return Math.round(performance.now() - t); }));
  console.log(`despliegue ${v}: ${ms} ms`, JSON.stringify(await page.evaluate(() => window.__BDB_BOOT)), JSON.stringify(await memoria()));
  if (opts.programas) console.log(`  programas creados: ${await page.evaluate(() => { const l = window.__NUEVOS; window.__NUEVOS = []; const c = {}; for (const n of l) c[n] = (c[n] || 0) + 1; return `${l.length} · ${Object.entries(c).map(([k, n]) => (n > 1 ? `${k}×${n}` : k)).join(', ')}`; })}`);
  if (v < Number(opts.veces || 1)) { await page.evaluate(() => window.__BDB.quitToMenu()); await sleep(1000); }
}
await sleep(1500);
if (!opts.menu) { console.log('en partida', JSON.stringify(await memoria())); await foto('partida'); }
if (opts.texturas) {
  const l = await page.evaluate(() => {
    const e = window.__BDB_ENGINE, own = new Map();
    const ruta = (o) => { const p = []; for (let q = o; q && p.length < 4; q = q.parent) p.unshift(q.name || q.type); return p.join('/'); };
    for (const sc of [e.scene, e.vmScene]) sc?.traverse((o) => {
      for (const m of [].concat(o.material || [])) for (const k in m) { const t = m[k]; if (t?.isTexture && !own.has(t)) own.set(t, `${m.name || m.type}.${k} · ${ruta(o)}`); }
    });
    return [...window.__TEX].map(([t, b]) => ({ mb: b / 1048576, n: t.name || '', w: t.image?.width, h: t.image?.height, d: t.image?.depth, fmt: t.format, type: t.type, bc: !!t.isCompressedTexture, rt: !!t.isRenderTargetTexture, prof: !!t.isDepthTexture, own: own.get(t) || '', src: String(t.source?.data?.src || t.userData?.url || '').split('/').slice(-2).join('/') })).sort((a, b) => b.mb - a.mb);
  });
  const sum = (f) => l.filter(f).reduce((a, x) => a + x.mb, 0).toFixed(0);
  console.log(`\ntexturas: ${l.length}, ${sum(() => true)} MB · de pantalla y sombras ${sum((x) => x.rt || x.prof)} MB · comprimidas ${sum((x) => x.bc)} MB · sin comprimir ${sum((x) => !x.bc && !x.rt && !x.prof)} MB`);
  for (const x of l.slice(0, Number(opts.texturas))) console.log(`  ${x.mb.toFixed(1).padStart(6)} MB ${x.w}x${x.h}${x.d > 1 ? 'x' + x.d : ''} ${x.bc ? 'BC' : x.rt ? 'RT' : x.prof ? 'PROF' : 'sin'} ${x.fmt}/${x.type} ${x.n} ${x.src} ${x.own}`);
  if (opts.guarda) { fs.mkdirSync(opts.guarda, { recursive: true }); fs.writeFileSync(path.join(opts.guarda, 'texturas.json'), JSON.stringify(l, null, 1)); }
}
if (opts.descargas) {
  const l = [...reqs.values()].filter((r) => r.bytes).map((r) => ({ ...r, f: r.url.replace(/^https?:\/\/[^/]+\//, '').replace(/\?.*$/, '') }));
  const grupos = {};
  for (const r of l) { const g = r.f.startsWith('assets/') ? r.f.split('/').slice(0, 3).join('/') : 'código'; (grupos[g] ??= [0, 0]); grupos[g][0] += r.bytes; grupos[g][1]++; }
  console.log(`\ndescargas: ${l.length} archivos, ${(l.reduce((a, r) => a + r.bytes, 0) / 1048576).toFixed(0)} MB`);
  for (const [g, [b, n]] of Object.entries(grupos).sort((a, b) => b[1][0] - a[1][0])) console.log(`  ${(b / 1048576).toFixed(1).padStart(6)} MB ${n} · ${g}`);
  for (const r of l.sort((a, b) => b.bytes - a.bytes).slice(0, Number(opts.descargas))) console.log(`    ${(r.bytes / 1048576).toFixed(2).padStart(6)} MB ${r.fase} ${r.f}`);
  if (opts.guarda) fs.writeFileSync(path.join(opts.guarda, 'descargas.json'), JSON.stringify(l.map(({ f, bytes, fase, t, fin }) => ({ f, bytes, fase, t, fin })), null, 1));
}
if (opts.porque) for (const [c, l] of Object.entries(await page.evaluate(() => window.__PORQUE))) console.log(`rehechos tras ${c} → ${typeof l === 'string' ? l : `${Object.values(l).reduce((a, b) => a + b, 0)}: ${Object.entries(l).sort((a, b) => b[1] - a[1]).slice(0, 14).map(([k, n]) => `${k}×${n}`).join(', ')}`}`);
console.log(`(${errors} errores)`);
await browser.close();
process.exit(errors ? 1 : 0);
