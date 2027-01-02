// Banco de pruebas del motor: UNA carga de página y una lista de tareas encadenadas (Chromium headless, WebGL2).
//
//   node tools/test/engine.mjs [--url "/?dev=1&nobots=1&quality=high&dynres=0"] [--extra "&map=albanchez"]
//        [--out carpeta] [--views vistas.json|'[{"n":"bar","p":[x,y,z],"yaw":0,"pitch":0}]'] <tarea> [<tarea> …]
//
// Vista: {"n":"nombre","p":[x,y,z] (los pies; el jugador cae hasta el suelo),"yaw":rad,"pitch":rad} o, con cámara libre,
//        {"n":…,"ojo":[x,y,z],"yaw":…,"pitch":…,"roll":…,"fov":grados en vertical}, que va sin arma ni marcador (añade "arma":true para verlos). yaw 0 = norte (−z), +90° = oeste.
//
// Tareas:
//   info            estadísticas del motor, sondas y número de programas
//   tris            triángulos de un fotograma por pase (sombras, cámara…) y los 25 objetos que más gastan
//   shots           una captura PNG 1080p por vista
//   fotos           compara con fotos: --fotos vistas.json [--solo 047,049] [--fotosdir carpeta]; captura cada vista con el
//                   formato y el campo de su foto y deja <foto>_juego.png (tools/test/pares.py las pone lado a lado)
//   ab:<uniform>    captura cada vista con el uniform del pipeline / sondas en su valor y a 0 (p. ej. ab:probes, ab:ssrStrength)
//   perf            ms por fotograma sin vsync (mediana de tres tandas) en cada vista
//   pases           milisegundos de gráfica del fotograma y de cada pase propio (sombras de contacto, oclusión, reflejos…)
//   abperf:<x>      coste emparejado: alterna x normal / x=0 en tandas intercaladas, con los temporizadores de la gráfica.
//                   Ojo: solo mide lo que x=0 deja de calcular; un efecto que se multiplica por 0 al final cuesta lo mismo
//   walk            anda de la plaza al fondo del bar; ranuras de sondas y salto de imagen entre fotogramas
//   eval:<js>       evalúa JS en la página e imprime el resultado
// Sale con código 1 si hubo errores de consola. --uncapped quita el vsync (lo activan solo perf y abperf).
import puppeteer from 'puppeteer-core';
import { servir } from './servidor.mjs';
import fs from 'node:fs';
import path from 'node:path';

const argv = process.argv.slice(2);
const opts = {};
const tasks = [];
for (let i = 0; i < argv.length; i++) {
  if (argv[i].startsWith('--')) {
    const k = argv[i].slice(2);
    if (['uncapped', 'log', 'clean'].includes(k)) opts[k] = true;
    else opts[k] = argv[++i];
  } else tasks.push(argv[i]);
}
const srv = await servir(opts.url && opts.url + (opts.extra || ''), '/?dev=1&nobots=1&quality=high&dynres=0' + (opts.extra || '')); // --url: completa o solo la ruta
const url = srv.url;
const out = path.resolve(opts.out || '/tmp/bdb-engine-test');
const W = Number(opts.w || 1920);
const H = Number(opts.h || 1080);
const uncapped = opts.uncapped || tasks.some((t) => t.startsWith('perf') || t.startsWith('abperf') || t === 'pases');
let views = [
  { n: 'avenida', p: [35, 0, 0], yaw: 3.1416, pitch: -0.06 },
  { n: 'bar', p: [-24.9, 0, 2.0], yaw: 0.3, pitch: -0.25 },
];
if (opts.views) views = JSON.parse(opts.views.trim().startsWith('[') ? opts.views : fs.readFileSync(opts.views, 'utf8'));
fs.mkdirSync(out, { recursive: true });

const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
const t0 = Date.now();
const browser = await puppeteer.launch({
  executablePath: '/usr/bin/chromium',
  headless: 'new',
  args: ['--use-angle=gl', '--ignore-gpu-blocklist', '--enable-gpu', '--autoplay-policy=no-user-gesture-required',
    '--disable-background-timer-throttling', '--disable-renderer-backgrounding', '--disable-backgrounding-occluded-windows',
    `--window-size=${W},${H}`, ...(uncapped ? ['--disable-gpu-vsync', '--disable-frame-rate-limit'] : [])],
  defaultViewport: { width: W, height: H, deviceScaleFactor: 1 },
  protocolTimeout: 600000,
});
let errors = 0;
const warned = new Map();
const page = await browser.newPage();
page.on('console', (m) => {
  const t = m.type();
  const s = m.text();
  if (t === 'error') { errors++; if (errors <= 12) console.log('[error]', s.slice(0, 600)); return; }
  if (/No available adapters|WebGPU is not/.test(s)) return;
  if (t === 'warn' || t === 'warning') {
    const k = s.replace(/0x[0-9a-f]+/g, '').slice(0, 110);
    const c = (warned.get(k) || 0) + 1;
    warned.set(k, c);
    if (c === 1) console.log('[warn]', s.slice(0, 300));
    return;
  }
  if (opts.log || /^\[engine\]/.test(s)) console.log(s.slice(0, 260));
});
page.on('pageerror', (e) => { errors++; console.log('[pageerror]', e.message.slice(0, 600)); });
// sin recarga en caliente: otros procesos editan src/ a la vez y una recarga a media prueba la invalida
await page.evaluateOnNewDocument(() => {
  const Real = window.WebSocket;
  window.WebSocket = function (u, p) {
    if (String(p || '').includes('vite')) return { addEventListener() {}, removeEventListener() {}, send() {}, close() {}, readyState: 0 };
    return new Real(u, p);
  };
});
await page.goto(url, { waitUntil: 'domcontentloaded', timeout: 150000 }); // con la máquina cargada, servir los módulos pasa de medio minuto
await page.waitForFunction('window.__BDB_READY === true', { timeout: 240000, polling: 200 });
console.log(`listo en ${((Date.now() - t0) / 1000).toFixed(1)} s`);
await page.addStyleTag({ content: '.sin-marcador :is(.bdb-ui, .bdb-hud, #version) { visibility: hidden !important; }' });

const go = (v) => page.evaluate((v, clean) => {
  const p = window.__BDB_WEAPONS.player;
  const e = window.__BDB_ENGINE;
  p.__update ??= p.update;
  p.__fov ??= e.baseFov;
  e.baseFov = v.fov ?? p.__fov;
  const limpio = clean || (v.ojo && !v.arma); // la cámara libre va sin arma ni marcador, salvo "arma": true
  document.documentElement.classList.toggle('sin-marcador', limpio);
  if (e.vmScene) e.vmScene.visible = !limpio;
  if (v.ojo) { // cámara libre: sin física
    p.position.set(v.ojo[0], v.ojo[1] - 1.65, v.ojo[2]);
    // si el jugador había caído fuera de una escena a medio hacer, el filtro de malherido se quedaría puesto
    p.health = 100; e.pipeline.u.lowHealth.value = 0; e.pipeline.u.damage.value = 0;
    p.update = () => {
      e.camera.position.set(...v.ojo);
      e.camera.rotation.set(v.pitch ?? 0, v.yaw, v.roll ?? 0, 'YXZ');
      e.camera.updateMatrixWorld(true);
      e.setWorldFov(e.baseFov);
    };
    return;
  }
  p.update = p.__update;
  p.position.set(...v.p); p.velocity.set(0, 0, 0); p.yaw = v.yaw; p.pitch = v.pitch ?? 0;
}, v, !!opts.clean);
const set = (name, val) => page.evaluate((name, val) => {
  const e = window.__BDB_ENGINE;
  const u = name === 'probes' ? e.probes.u.strength : (e.pipeline.u[name] || e.probes.u[name]);
  if (!u) throw new Error('uniform desconocido: ' + name);
  u.value = val;
}, name, val);
const get = (name) => page.evaluate((name) => {
  const e = window.__BDB_ENGINE;
  return (name === 'probes' ? e.probes.u.strength : (e.pipeline.u[name] || e.probes.u[name]))?.value ?? 1;
}, name);
const frames = (n) => page.evaluate(async (n) => {
  const t = [];
  let last = performance.now();
  await new Promise((res) => {
    const step = (now) => { t.push(now - last); last = now; if (t.length < n) requestAnimationFrame(step); else res(); };
    requestAnimationFrame(step);
  });
  t.shift();
  t.sort((a, b) => a - b);
  return t[Math.floor(t.length / 2)];
}, n);
// milisegundos de gráfica por fotograma según sus propios temporizadores: no los altera que la CPU esté ocupada. null si no los hay
// nodo: solo ese pase de pipeline.nodes (contact, ao, ssr, bloom…); sin él, el fotograma entero
const gpuFrames = (n, nodo = null) => page.evaluate(async (n, nodo) => {
  const { renderer: { backend }, pipeline } = window.__BDB_ENGINE;
  const obj = nodo ? pipeline.nodes[nodo] : pipeline;
  const met = nodo ? 'updateBefore' : 'render';
  if (typeof obj?.[met] !== 'function') return null;
  const out = [];
  const propio = Object.hasOwn(obj, met); const orig = obj[met];
  await new Promise((res) => {
    const fin = setTimeout(res, 15000);
    obj[met] = function (...a) {
      if (out.length >= n) return orig.apply(this, a);
      const t = backend.beginTimer();
      const v = orig.apply(this, a);
      out.push(backend.endTimer(t));
      if (out.length >= n) { clearTimeout(fin); res(); }
      return v;
    };
  });
  if (propio) obj[met] = orig; else delete obj[met];
  const ms = (await Promise.all(out)).map((x) => x?.delta).filter((x) => x > 0).sort((a, b) => a - b);
  return ms.length > n / 2 ? ms[Math.floor(ms.length / 2)] : null;
}, n, nodo);
const median = (a) => [...a].sort((x, y) => x - y)[Math.floor(a.length / 2)];

for (const task of tasks) {
  const k = task.indexOf(':');
  const name = k < 0 ? task : task.slice(0, k);
  let arg = k < 0 ? '' : task.slice(k + 1);
  if (name === 'info') {
    const info = await page.evaluate(() => {
      const e = window.__BDB_ENGINE;
      const prog = [...(e.renderer._pipelines?.programs?.fragment ?? [])]
        .map(([code, st]) => [(code.match(/uniform\s+(?:\w+p\s+)?[iu]?sampler\w+/g) || code.match(/var\s+\w+\s*:\s*sampler/g) || []).length, st.name, (code.match(/uniform\s+\w+\s*\{/g) || code.match(/var<uniform>/g) || []).length]);
      prog.sort((a, b) => b[0] - a[0]);
      return { ...e.stats(), sondas: e.probes?.info?.(), programas: prog.length, masTexturas: prog.slice(0, 5).map((x) => `${x[1]}:${x[0]}`), pasados: prog.filter((x) => x[0] - (e.probes?.info?.().active ? 4 : 0) > 16), masBuferes: [...prog].sort((a, b) => b[2] - a[2]).slice(0, 5).map((x) => `${x[1]}:${x[2]}`), pasadosBuferes: prog.filter((x) => x[2] > 12).map((x) => [x[2], x[1]]) };
    });
    console.log('info', JSON.stringify(info));
    // las sondas de reflexión suman 4 texturas (una por ranura) y main.js las quita donde solo caben 16: no cuentan para el tope
    if (info.pasados.length) { errors++; console.log('[ERROR] WebGPU admite 16 texturas por sombreador y estos materiales no se dibujarían:', JSON.stringify(info.pasados)); }
    if (info.pasadosBuferes.length) { errors++; console.log('[ERROR] WebGPU admite 12 búferes de uniformes por sombreador y estos materiales no se dibujarían:', JSON.stringify(info.pasadosBuferes)); }
  } else if (name === 'tris') {
    for (const v of views) {
      await go(v);
      await sleep(1500);
      const t = await page.evaluate(() => new Promise((res) => {
        const e = window.__BDB_ENGINE, b = e.renderer.backend, draw = b.draw, pases = {}, objs = {};
        const suma = (o, k, n) => { (o[k] ??= [0, 0])[0] += n; o[k][1]++; };
        b.draw = function (ro, ...a) {
          const d = ro.getDrawParameters?.();
          if (d) {
            const n = (d.vertexCount / 3) * (d.instanceCount || 1), c = ro.camera;
            const nombre = (ro.object.name || ro.object.parent?.name || ro.material.name || ro.object.type).replace(/[._]\d+$/, '');
            suma(pases, c.isOrthographicCamera ? `sombra/plano ${Math.round(c.right - c.left)} m` : `cámara ${ro.context.textures?.length ?? 0} salidas`, n);
            suma(objs, nombre, n);
          }
          return draw.call(this, ro, ...a);
        };
        requestAnimationFrame(() => requestAnimationFrame(() => {
          delete b.draw;
          const orden = (o) => Object.entries(o).sort((x, y) => y[1][0] - x[1][0]);
          res({ pases: orden(pases), objs: orden(objs).slice(0, 25) });
        }));
      }));
      const f = (l) => l.map(([k, [n, d]]) => `${(n / 1000).toFixed(0)}k en ${d} · ${k}`).join('\n    ');
      console.log(`tris ${v.n} (dos fotogramas)\n  pases\n    ${f(t.pases)}\n  objetos\n    ${f(t.objs)}`);
    }
  } else if (name === 'shots') {
    for (const v of views) {
      await go(v);
      await sleep(v.wait ?? 1300);
      await page.screenshot({ path: `${out}/${v.n}.png` });
    }
    console.log('capturas en', out);
  } else if (name === 'fotos') {
    const lista = JSON.parse(fs.readFileSync(opts.fotos, 'utf8'));
    const solo = opts.solo?.split(',');
    const rad = Math.PI / 180;
    for (const v of lista.vistas || lista) {
      if (solo && !solo.includes(String(v.foto))) continue;
      const w = v.ancho_px || 1280, h = v.alto_px || 960, k = Math.min(1600 / w, 1200 / h, 1);
      await page.setViewport({ width: Math.round(w * k), height: Math.round(h * k), deviceScaleFactor: 1 });
      await go({ ojo: [v.x, v.y, v.z], yaw: v.yaw * rad, pitch: v.pitch * rad, roll: (v.roll || 0) * rad, fov: v.fov_v });
      await sleep(1800);
      await page.screenshot({ path: `${out}/${v.foto}_juego.png` });
    }
    await page.setViewport({ width: W, height: H, deviceScaleFactor: 1 });
    console.log('vistas de foto en', out);
  } else if (name === 'ab') {
    const normal = await get(arg);
    for (const v of views) {
      await go(v);
      for (const s of [normal, 0]) {
        await set(arg, s);
        await sleep(v.wait ?? 1200);
        await page.screenshot({ path: `${out}/${v.n}_${arg}_${s ? 'on' : 'off'}.png` });
      }
      await set(arg, normal);
    }
    console.log('A/B', arg, 'en', out);
  } else if (name === 'perf') {
    const row = [];
    for (const v of views) {
      await go(v);
      await sleep(1500);
      const r = [];
      for (let i = 0; i < 3; i++) r.push(await frames(240));
      row.push(`${v.n} ${median(r).toFixed(2)} ms (${r.map((x) => x.toFixed(2)).join(' ')})`);
    }
    console.log('perf', row.join(' | '));
  } else if (name === 'pases') {
    for (const v of views) {
      await go(v);
      await sleep(1500);
      const fila = [`total ${(await gpuFrames(60))?.toFixed(2)}`];
      for (const k of await page.evaluate(() => Object.keys(window.__BDB_ENGINE.pipeline.nodes))) {
        const ms = await gpuFrames(40, k);
        if (ms !== null) fila.push(`${k} ${ms.toFixed(2)}`);
      }
      console.log(`pases ${v.n}: ${fila.join(' · ')} ms de gráfica`);
    }
  } else if (name === 'abperf') {
    const row = [];
    let fuente = 'gráfica';
    for (const v of views) {
      await go(v);
      await sleep(1500);
      const normal = await get(arg);
      if (await gpuFrames(10) === null) fuente = 'fotograma';
      const medir = fuente === 'gráfica' ? () => gpuFrames(40) : () => frames(90);
      const on = []; const off = [];
      for (let i = 0; i < 8; i++) {
        await set(arg, normal); await frames(6); on.push(await medir());
        await set(arg, 0); await frames(6); off.push(await medir());
      }
      await set(arg, normal);
      const dif = on.map((x, k) => x - off[k]);
      row.push(`${v.n} on ${median(on).toFixed(2)} off ${median(off).toFixed(2)} Δ ${median(dif).toFixed(2)} ms (de ${Math.min(...dif).toFixed(2)} a ${Math.max(...dif).toFixed(2)})`);
    }
    arg += ` [${fuente}]`;
    console.log('abperf', arg, row.join(' | '));
  } else if (name === 'walk') {
    await page.evaluate(() => {
      const p = window.__BDB_WEAPONS.player;
      window.__wx = -12;
      window.__BDB_ENGINE.addSystem({
        priority: -999,
        update: (dt) => {
          if (window.__walkGo && window.__wx > -34.5) window.__wx -= 3 * Math.min(dt, 0.05);
          p.position.set(window.__wx, 0, 2); p.velocity.set(0, 0, 0); p.yaw = 1.5708; p.pitch = -0.15;
        },
      });
    });
    await sleep(1500);
    await page.evaluate(() => { window.__walkGo = true; });
    let last = '';
    for (let i = 0; i < 60; i++) {
      const s = await page.evaluate(() => ({ x: window.__wx, s: window.__BDB_ENGINE.probes.info().slots.join(' ') }));
      if (s.s !== last) console.log(`x=${s.x.toFixed(1)}  ${s.s}`);
      last = s.s;
      if (s.x <= -34.5) break;
      if (i % 5 === 0) await page.screenshot({ path: `${out}/walk_${String(i).padStart(2, '0')}.jpg`, type: 'jpeg', quality: 85 });
      await sleep(110);
    }
  } else if (name === 'eval') {
    console.log('eval', JSON.stringify(await page.evaluate(arg)));
  } else {
    console.log('tarea desconocida:', task);
  }
}
for (const [k, c] of warned) if (c > 1) console.log(`[warn ×${c}] ${k}`);
console.log(`(${errors} errores de consola, ${((Date.now() - t0) / 1000).toFixed(1)} s)`);
await browser.close();
process.exit(errors ? 1 : 0);
