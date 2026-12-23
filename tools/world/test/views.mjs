// Capturas del mapa desde una lista fija de vistas con UNA sola carga de página (Chromium headless, WebGL2).
// Cambia la cámara fija del jugador (__BDB.session.player.fixedCam) entre vistas, espera a que la
// autoexposición y el TRAA se asienten y guarda <out>/<prefix>_<vista>.jpg + <out>/<prefix>_stats.json
// (draw calls, triángulos y ms por vista).
//
//   node tools/world/test/views.mjs --base http://127.0.0.1:5177 --out docs/renders/world --prefix before \
//        [--set main|close] [--views menu0,barin] [--quality ultra] [--w 1920 --h 1080] [--wait 2600] [--clean] [--extra "&fx=-traa"]
// --clean oculta el arma y la interfaz (capturas del mundo); sin él se ve como en partida.
// --maps <dir> sirve los archivos del mapa (json/glb/lightmap) desde <dir> en vez de public/assets/env/maps.
// --noshot solo mide (tiempo de GPU por vista con EXT_disjoint_timer_query_webgl2, mediana de ~1,5 s).
// --ab low|medium|nopom|noshadow|nowear  coste diferencial: alterna CADA FRAME los materiales del nivel entre los
//   actuales (B) y una variante sin rasgos (A); con la GPU compartida es la única medida estable.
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

const D = 180 / Math.PI;
/** cámara (yaw/pitch en grados) que mira de `from` a `to` (yaw 0 = −Z, +90 = −X; pitch + arriba) */
const look = (from, to) => {
  const dx = to[0] - from[0], dy = to[1] - from[1], dz = to[2] - from[2];
  return [...from, Math.atan2(-dx, -dz) * D, Math.atan2(dy, Math.hypot(dx, dz)) * D];
};

// Vistas: menú (inicio de cada travelling), interiores y detalles de desgaste / humedad / luces.
export const VIEWS = {
  menu0: look([-5.0, 2.4, 6.5], [8.0, 3.0, -10.0]),
  menu1: look([-40.5, 1.8, 30.0], [-40.0, 4.0, -20.0]),
  menu2: look([35.0, 2.6, 36.0], [33.5, 4.0, -20.0]),
  menu3: look([-24.0, 1.7, -25.0], [-28.0, 6.0, -24.0]),
  barin: look([-19.6, 1.65, 5.6], [-27.0, 1.6, -1.5]),
  barback: look([-22.0, 1.65, 1.0], [-35.5, 1.4, 3.0]),
  sniperin: look([25.6, 1.65, 4.0], [18.5, 2.0, 13.0]),
  sniper1: look([26.0, 5.85, 13.5], [16.0, 5.2, 4.0]),
  zaguan: look([-36.2, 1.65, -27.5], [-28.0, 1.5, -27.5]),
  arch: look([15.0, 1.65, -10.5], [27.0, 1.8, -10.5]),
  market: look([-10.0, 1.65, -55.0], [-14.0, 2.0, -68.0]),
  shops: look([-38.4, 1.65, -14.0], [-44.0, 2.2, -4.0]),
  facade: look([-6.0, 1.65, 9.0], [-6.5, 3.4, 15.0]),
  sidewalk: look([29.6, 1.65, -2.0], [29.6, 0.0, 1.2]),
  parking: look([-22.0, 1.65, 54.0], [-27.0, 0.0, 49.4]),
  fountain: look([-2.0, 1.65, 6.8], [-2.0, 0.2, 1.0]),
  alley: look([-33.0, 1.65, 27.7], [-12.0, 2.0, 27.7]),
  west: look([-40.5, 1.65, -20.0], [-40.5, 2.0, 20.0]),
};

// Primeros planos por superficie (definición): a ~1 m, a ~3 m y rasante.
export const CLOSE = {
  cobble_1m: look([-41.5, 0.85, -30.0], [-41.5, 0.0, -30.55]),
  cobble_3m: look([-41.5, 1.65, -27.5], [-41.5, 0.0, -30.0]),
  cobble_graze: look([-41.5, 1.65, -22.0], [-41.5, 0.0, -34.0]),
  sidewalk_1m: look([29.4, 1.0, -15.0], [29.4, 0.15, -15.55]),
  sidewalk_3m: look([29.4, 1.8, -12.5], [29.4, 0.15, -15.0]),
  sidewalk_graze: look([28.6, 1.8, -12.0], [28.6, 0.15, -24.0]),
  asphalt_1m: look([34.2, 0.85, -16.0], [34.2, 0.0, -16.55]),
  asphalt_3m: look([34.2, 1.65, -13.5], [34.2, 0.0, -16.0]),
  asphalt_graze: look([34.2, 1.65, -14.0], [34.2, 0.0, -26.0]),
  paving_1m: look([-8.0, 0.85, -4.0], [-8.0, 0.0, -4.55]),
  paving_3m: look([-8.0, 1.65, -1.5], [-8.0, 0.0, -4.0]),
  paving_graze: look([-8.0, 1.65, 4.0], [-8.0, 0.0, -8.0]),
  plaster_1m: look([-6.3, 1.6, 14.0], [-6.3, 1.6, 15.0]),
  plaster_3m: look([-6.3, 1.65, 12.0], [-6.3, 1.9, 15.0]),
  plaster_graze: look([-4.8, 1.65, 14.45], [-10.8, 2.0, 15.0]),
  plasterold_1m: look([-16.8, 1.6, -14.0], [-16.8, 1.6, -15.0]),
  plasterold_3m: look([-16.8, 1.65, -12.0], [-16.8, 1.9, -15.0]),
  plasterold_graze: look([-12.8, 1.65, -14.45], [-18.0, 2.0, -15.0]),
  stone_1m: look([-6.3, 1.2, 14.1], [-6.3, 0.4, 15.0]),
  stone_3m: look([-6.3, 1.65, 12.2], [-6.3, 0.5, 15.0]),
  stone_graze: look([-4.8, 0.9, 14.5], [-10.8, 0.4, 15.0]),
  brick_1m: look([-9.5, 1.65, -68.6], [-9.5, 1.65, -69.6]),
  brick_3m: look([-9.5, 1.65, -66.6], [-9.5, 1.9, -69.6]),
  brick_graze: look([-8.2, 1.65, -69.15], [-11.0, 1.9, -69.6]),
  tile_1m: look([-25.0, 0.85, 4.0], [-25.0, 0.0, 3.45]),
  tile_3m: look([-25.0, 1.65, 6.0], [-25.0, 0.0, 3.5]),
  tile_graze: look([-20.0, 1.65, 4.0], [-32.0, 0.0, 4.0]),
  door_1m: look([-43.0, 1.5, 24.37], [-44.0, 1.4, 24.37]),
  door_3m: look([-41.0, 1.6, 24.37], [-44.0, 1.5, 24.37]),
  door_graze: look([-42.6, 1.6, 27.0], [-44.0, 1.2, 24.37]),
};
// Rasgos nuevos (desgaste, mojado/SSR, luces prácticas, banderines, interiores de tienda, vegetación del kit)
export const FEAT = {
  fountain_wet: look([-2.0, 1.1, 8.0], [-2.0, 0.0, 3.4]),
  gutter: look([-40.0, 1.5, 12.5], [-40.5, 0.0, 6.5]),
  avenue_puddle: look([33.6, 1.6, 23.5], [31.7, 0.1, 18.0]),
  ac_drip: look([-40.2, 1.7, -12.2], [-43.9, 2.4, -12.4]),
  wall_base: look([-40.6, 1.2, -18.0], [-43.9, 0.4, -16.0]),
  patio_bunting: look([-29.0, 1.7, -27.5], [-19.0, 4.4, -28.5]),
  bar_lamps: look([-20.0, 1.65, 6.0], [-27.0, 2.9, -1.0]),
  shops_lit: look([-40.2, 1.65, -16.5], [-46.0, 1.5, -20.0]),
  fountain_ring: look([2.6, 1.5, -4.6], [-0.6, 0.0, -2.2]),
  metro: look([17.5, 0.9, -46.6], [17.5, -2.4, -53.5]),
  plaza_trees: look([4.0, 1.7, 6.0], [-10.0, 2.5, -10.0]),
  sills: look([-38.5, 1.7, 2.0], [-43.9, 5.5, 6.0]),
  // defectos señalados por el coordinador (cafetera del bar, escaparates de la avenida, malla de obra, marquesina)
  bar_counter: look([-23.0, 1.65, 0.6], [-24.4, 1.2, -2.1]),
  avenue_shops: look([38.5, 1.65, 10.5], [42.3, 1.5, 9.5]),
  scaffold_net: look([33.0, 1.7, 44.0], [27.0, 4.5, 59.5]),
  scaffold_close: look([27.5, 1.7, 55.5], [26.0, 3.8, 58.9]),
  shelter_back: look([44.5, 1.65, 9.5], [41.0, 1.4, 6.0]),
  shelter_front: look([37.0, 1.65, 3.0], [40.8, 1.5, 6.0]),
  shelter_side: look([39.0, 1.65, 11.5], [41.3, 1.4, 6.0]),
  bar_machine: look([-23.1, 1.62, -0.95], [-23.65, 1.25, -2.0]),
  bar_machine_back: look([-24.4, 1.62, -2.95], [-23.6, 1.3, -1.85]),
  bar_register: look([-28.5, 1.6, -1.0], [-29.35, 1.22, -2.03]),
  bar_register_back: look([-28.7, 1.62, -2.95], [-29.35, 1.25, -1.95]),
  fountain_water: look([1.4, 1.7, -2.6], [-1.4, 0.2, -0.4]),
  fountain_grazing: look([4.2, 1.65, 3.5], [-6.0, 0.5, -1.5]),
  // segunda revisión del coordinador: almacén junto a la plaza, Zapatería Marín, botellero, dorsos de rótulos
  storeroom: [20.0, 1.65, 4.0, 34.4, -6.0],
  zapateria: [-8.0, 1.65, 2.0, 90.0, -4.0],
  bar_bottles: look([-24.2, 1.62, -0.7], [-25.6, 2.0, -3.2]),
  fence_back: look([8.0, 1.65, 50.5], [2.0, 1.2, 49.0]),
  scaffold_sign_back: look([28.0, 1.65, 59.3], [28.0, 3.0, 57.4]),
  storeroom_close: look([18.2, 1.55, 5.2], [15.6, 0.4, 3.6]),
  crates_street: look([-19.4, 1.6, 30.8], [-21.0, 0.4, 28.9]),
  zapateria_close: look([-15.6, 1.6, -5.6], [-18.4, 1.2, -7.2]),
  libreria_close: look([-30.0, 1.6, 46.4], [-31.1, 1.2, 43.7]),
  fruteria_close: look([-37.4, 1.6, 65.4], [-38.5, 1.1, 68.3]),
  mupi_south: [35.0, 1.65, 0.0, 180.0, -3.0],
  // tercera revisión (coordinador): bóveda del pasaje plaza-avenida y su boca en la avenida (yaw 2,0 / 1,9 rad)
  passage_vault: [24.0, 1.65, -10.0, 114.6, 12.0],
  passage_mouth_east: [36.0, 1.65, -10.0, 108.9, 4.0],
  // mobiliario del kit (cuarta revisión): las 8 vistas del informe
  kit_plaza: look([5.5, 1.65, 12.8], [-4.0, 0.7, 3.0]),
  kit_avenue: look([34.3, 1.65, -15.2], [36.2, 0.7, -25.0]),
  kit_containers: look([-26.6, 1.6, 28.9], [-30.6, 0.6, 26.9]),
  kit_terrace: look([-11.9, 1.65, 7.8], [-15.6, 0.6, 1.8]),
  kit_market: look([-8.6, 1.65, -63.4], [-13.6, 0.8, -68.3]),
  kit_obra: look([37.0, 1.65, 50.2], [28.8, 0.6, 56.6]),
  kit_rooftops: look([-19.5, 16.6, 63.2], [-24.6, 13.6, 73.6]),
  asphalt_cracks: [35.0, 1.65, 0.0, 180.0, -28.0],
  bar_tiles: look([-24.5, 1.65, 5.6], [-25.5, 1.0, -2.0]),
  bar_table_close: look([-27.0, 1.5, 3.3], [-28.5, 0.65, 1.8]),
};
const SETS = { main: VIEWS, close: CLOSE, feat: FEAT };

const base = opt('base', 'http://127.0.0.1:5177');
const outDir = opt('out', 'docs/renders/world');
const prefix = opt('prefix', 'view');
const quality = opt('quality', 'ultra');
const width = Number(opt('w', 1920));
const height = Number(opt('h', 1080));
const wait = Number(opt('wait', 2600));
const clean = !!opt('clean', false);
const extra = opt('extra', '');
const ALL = { ...VIEWS, ...CLOSE, ...FEAT };
const names = opt('views', null) ? String(opt('views')).split(',') : Object.keys(SETS[opt('set', 'main')] || VIEWS);
const timeout = 180000;

fs.mkdirSync(path.resolve(outDir), { recursive: true });
const first = ALL[names[0]];
const url = `${base}/?dev=1&nobots=1&quality=${quality}&cam=${first.map((v) => v.toFixed(3)).join(',')}${extra}`;
console.log('[views]', url);

const browser = await puppeteer.launch({
  executablePath: '/usr/bin/chromium',
  args: ['--headless=new', '--use-angle=gl', '--ignore-gpu-blocklist', '--enable-gpu', '--enable-webgl',
    '--autoplay-policy=no-user-gesture-required', '--disable-background-timer-throttling',
    '--disable-renderer-backgrounding', `--window-size=${width},${height}`],
  defaultViewport: { width, height, deviceScaleFactor: 1 },
  protocolTimeout: timeout + 60000,
});
const errors = [];
const stats = {};
try {
  const page = await browser.newPage();
  page.on('console', (m) => {
    const t = m.type();
    if (t === 'error' || t === 'warning' || opt('log', false)) console.log(`[console.${t}] ${m.text()}`);
    if (t === 'error') errors.push(m.text());
  });
  page.on('pageerror', (e) => { console.log('[pageerror]', e.message); errors.push(e.message); });
  // --maps <dir>: sirve assets/env/maps/<archivo> desde <dir> si existe ahí (probar una compilación del mapa
  // hecha con build_map.py --out <dir> sin tocar public/ mientras otros agentes juegan)
  const mapsDir = opt('maps', null);
  if (mapsDir) {
    await page.setRequestInterception(true);
    const types = { '.json': 'application/json', '.glb': 'model/gltf-binary', '.webp': 'image/webp', '.png': 'image/png' };
    page.on('request', (req) => {
      const m = /\/assets\/env\/maps\/([^?#/]+)/.exec(req.url());
      const f = m && path.join(path.resolve(mapsDir), m[1]);
      if (f && fs.existsSync(f)) {
        req.respond({ status: 200, contentType: types[path.extname(f)] || 'application/octet-stream', body: fs.readFileSync(f) });
      } else req.continue();
    });
  }
  await page.evaluateOnNewDocument(() => {   // sin HMR de Vite (otros agentes guardan archivos a la vez)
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
  await page.evaluateOnNewDocument(() => {   // tiempo de GPU por frame (EXT_disjoint_timer_query_webgl2)
    const T = (window.__WT = { ms: [], msA: [], msB: [], pending: [], on: false, ab: null, flip: false });
    const raf = window.requestAnimationFrame.bind(window);
    window.requestAnimationFrame = (cb) => raf((t) => {
      const gl = window.__BDB_ENGINE?.renderer?.backend?.gl;
      const ext = gl && (T.ext ??= gl.getExtension('EXT_disjoint_timer_query_webgl2'));
      let q = null;
      let tag = 0;
      if (T.on && T.ab) {
        T.flip = !T.flip;
        tag = T.flip ? 1 : 2;
        for (const o of T.ab) o.material = T.flip ? o.userData.matA : o.userData.matB;
      }
      if (T.on && ext && !T.active) { q = gl.createQuery(); gl.beginQuery(ext.TIME_ELAPSED_EXT, q); T.active = true; }
      try { cb(t); } finally {
        if (q) {
          gl.endQuery(ext.TIME_ELAPSED_EXT); T.active = false; T.pending.push([q, tag]);
        }
        if (gl && ext) {
          while (T.pending.length && gl.getQueryParameter(T.pending[0][0], gl.QUERY_RESULT_AVAILABLE)) {
            const [q0, tg] = T.pending.shift();
            if (!gl.getParameter(ext.GPU_DISJOINT_EXT)) {
              const v = gl.getQueryParameter(q0, gl.QUERY_RESULT) / 1e6;
              (tg === 1 ? T.msA : tg === 2 ? T.msB : T.ms).push(v);
              if (tg) (T.seq ??= []).push([tg, v]);
            }
            gl.deleteQuery(q0);
          }
        }
      }
    });
  });
  await page.goto(url, { waitUntil: 'domcontentloaded', timeout });
  await page.waitForFunction('window.__BDB_READY === true', { timeout, polling: 250 });
  if (clean) {
    await page.evaluate(() => {
      const e = window.__BDB_ENGINE;
      if (e?.vmScene) e.vmScene.visible = false;
      for (const id of ['ui-root', 'fps', 'click-to-play', 'dev-error']) {
        const el = document.getElementById(id);
        if (el) el.style.visibility = 'hidden';
      }
    });
  }
  const abMode = opt('ab', null);
  if (abMode) {
    const n = await page.evaluate(async (mode) => {
      const FEAT = {
        low: { detail: false, pom: false, pomShadow: false, wear: false },
        medium: { detail: true, pom: false, pomShadow: false },
        nopom: { pom: false, pomShadow: false },
        noshadow: { pomShadow: false },
        nowear: { wear: false },
      }[mode];
      const lib = window.__BDB_MATLIB;
      const eng = window.__BDB_ENGINE;
      const lib2 = new lib.constructor(eng, lib.defs, { bake: lib.bake, features: FEAT });
      lib2.u = lib.u;
      const meshes = [];
      eng.scene.traverse((o) => { if (o.isMesh && o.material?.type === 'LevelMaterial' && o.material.name) meshes.push(o); });
      for (const o of meshes) {
        o.userData.matB = o.material;
        o.userData.matA = await lib2.get(o.material.name, o.material.userData.lightMap || null);
      }
      for (const o of meshes) o.material = o.userData.matA;
      await eng.renderer.compileAsync(eng.scene, eng.camera);
      for (const o of meshes) o.material = o.userData.matB;
      window.__WT.ab = meshes;
      return meshes.length;
    }, abMode);
    console.log(`[views] A/B "${abMode}": ${n} mallas del nivel alternan cada frame (A = variante, B = actual)`);
  }
  const progs0 = await page.evaluate(() => window.__BDB_ENGINE?.renderer?._pipelines?.programs?.fragment?.size ?? null);
  for (const name of names) {
    const v = ALL[name];
    if (!v) { console.log('[views] vista desconocida', name); continue; }
    await page.evaluate((c) => {
      const p = window.__BDB?.session?.player;
      if (p) p.fixedCam = { x: c[0], y: c[1], z: c[2], yaw: c[3] * Math.PI / 180, pitch: c[4] * Math.PI / 180 };
    }, v);
    await new Promise((r) => setTimeout(r, wait));
    await page.evaluate(() => { const W = window.__WT; W.ms = []; W.msA = []; W.msB = []; W.seq = []; W.on = true; });
    await new Promise((r) => setTimeout(r, abMode ? Number(opt("abms", 4000)) : 1500));
    const gpu = await page.evaluate(() => {
      const W = window.__WT; W.on = false;
      if (W.ab) for (const o of W.ab) o.material = o.userData.matB;
      const med = (arr) => { const a = arr.slice().sort((x, y) => x - y); return a.length ? +a[a.length >> 1].toFixed(3) : null; };
      if (W.ab) {
        const A = med(W.msA), B = med(W.msB);
        // diferencias emparejadas (frames contiguos A→B): cancelan la deriva de la carga de otros procesos
        const d = [];
        for (let i = 1; i < W.seq.length; i++) if (W.seq[i - 1][0] === 1 && W.seq[i][0] === 2) d.push(W.seq[i][1] - W.seq[i - 1][1]);
        d.sort((x, y) => x - y);
        const lo = Math.floor(d.length * 0.2), hi = Math.ceil(d.length * 0.8);
        const trim = d.slice(lo, hi);
        const tmean = trim.length ? trim.reduce((x, y) => x + y, 0) / trim.length : null;
        return { n: d.length, A, B, median: B, diff: d.length ? +d[d.length >> 1].toFixed(3) : null, tmean: tmean !== null ? +tmean.toFixed(3) : null };
      }
      const a = W.ms.slice().sort((x, y) => x - y);
      return a.length ? { n: a.length, median: +a[a.length >> 1].toFixed(3), mean: +(a.reduce((x, y) => x + y, 0) / a.length).toFixed(3) } : null;
    });
    const s = await page.evaluate(() => (window.__BDB_STATS ? window.__BDB_STATS() : null));
    if (s) s.gpu = gpu;
    // llamadas de dibujo en 40 frames seguidos: las capas de sombra no se repintan todas en cada frame
    if (s) s.dc = await page.evaluate(async () => {
      const out = [];
      for (let i = 0; i < 40; i++) {
        await new Promise((r) => requestAnimationFrame(r));
        const t = window.__BDB_STATS?.();
        if (t) out.push(t.drawCalls);
      }
      out.sort((x, y) => x - y);
      return out.length ? { min: out[0], mean: Math.round(out.reduce((x, y) => x + y, 0) / out.length), max: out[out.length - 1] } : null;
    });
    stats[name] = s;
    const file = path.join(outDir, `${prefix}_${name}.jpg`);
    if (!opt('noshot', false)) await page.screenshot({ path: file, type: 'jpeg', quality: 90 });
    const abTxt = gpu && gpu.diff !== undefined ? ` | A ${gpu.A} ms, B ${gpu.B} ms, coste B-A: mediana ${gpu.diff} ms, media recortada ${gpu.tmean} ms (${gpu.n} pares)` : '';
    console.log(`[views] ${name.padEnd(16)} ${s ? `${s.drawCalls} dc (40 frames: ${s.dc ? `${s.dc.min}/${s.dc.mean}/${s.dc.max}` : '?'}), ${(s.triangles / 1e6).toFixed(2)} M tris, cpu ${s.frameMs} ms, gpu ${gpu ? gpu.median : '?'} ms${abTxt}` : ''} -> ${file}`);
  }
  const progs1 = await page.evaluate(() => window.__BDB_ENGINE?.renderer?._pipelines?.programs?.fragment?.size ?? null);
  stats._programs = { afterLoad: progs0, afterViews: progs1 };
  console.log('[views] programas de fragmento', progs0, '->', progs1);
} finally {
  fs.writeFileSync(path.join(outDir, `${prefix}_stats.json`), JSON.stringify({ stats, errors }, null, 1));
  await browser.close();
}
console.log(errors.length ? `[views] ${errors.length} errores` : '[views] sin errores');
