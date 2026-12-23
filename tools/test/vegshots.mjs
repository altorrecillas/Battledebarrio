// Capturas y medidas de la vegetación (agente de VEGETACIÓN). Chromium headless + GPU (WebGL2 vía ANGLE/GL).
// Arranca el juego una vez y recorre varias cámaras fijas sin recargar:
//   node tools/test/vegshots.mjs --base http://127.0.0.1:5174 --q high --extra "&vegtest=1" --out dir --tag t
//        --views "nombre=x,y,z,yaw,pitch;..."            cámaras explícitas (grados)
//        --targets "nombre=x,y,z,r[,g[,yawPared]];..."    4 vistas por objetivo: a favor de luz (F) y contraluz (B),
//                                                          a 1 m y 5 m de la superficie (r = radio, g = suelo); con
//                                                          yawPared (planta de pared) 6 vistas delante de la fachada
//        [--sun x,y,z] (dirección hacia el sol, por defecto la de Calle del Sol)
//        [--wait 1500] espera tras mover la cámara (TRAA, LOD, sombras) · [--w 1920 --h 1080] · [--noshots]
//        [--keepvm] deja el arma en primera persona (por defecto se oculta)
//        [--dists 1,5] distancias (m desde la superficie) de las vistas de --targets/--rowtargets; [--elev k] a partir
//        de 20 m la cámara sube k·d (vistas lejanas por encima de los tejados, como desde una ladera)
//        [--lodab] con --rowtargets, una vista más por planta a su distancia de cambio de LOD con el LOD0 y el
//        LOD1 forzados (capturas _L0/_L1 para comparar el salto)
//        [--solo z0,z1] con --rowtargets (fila a lo largo de z, p. ej. en la avenida): cada planta se mira sola (las
//        demás de la fila se apartan) desde el eje de la fila, a las distancias de --dists, con la cámara dentro
//        de z0..z1; así las vistas a 60 m y las de LOD no las tapan los edificios
//        [--measure ms] mide tiempos de fotograma por vista (avg, mediana, p25, p90, draw calls)
//        [--variants "etiqueta=js@@etiqueta2=js"] por vista, ejecuta cada js y vuelve a medir (A/B en el mismo
//        arranque; mejor alternar A,B,A,B… para cancelar la deriva de una GPU compartida) · [--vshots]
// Con la gráfica compartida entre varios procesos, conviene ponerlos en turno (flock).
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
const base = opt('base', 'http://127.0.0.1:5174');
const q = opt('q', 'high');
const extra = opt('extra', '');
const outDir = opt('out', 'docs/renders/env/_veg');
const tag = opt('tag', 'v');
const wait = Number(opt('wait', 1500));
const measure = Number(opt('measure', 0));
const w = Number(opt('w', 1920));
const h = Number(opt('h', 1080));
const timeout = Number(opt('timeout', 300000));
const noShots = !!opt('noshots', false);
const variants = String(opt('variants', '') || '').split('@@').filter(Boolean).map((s) => {
  const i = s.indexOf('=');
  return { label: s.slice(0, i), js: s.slice(i + 1) };
});

const views = String(opt('views', '') || '').split(';').filter(Boolean).map((s) => {
  const [name, v] = s.split('=');
  const [x, y, z, yaw = 0, pitch = 0] = v.split(',').map(Number);
  return { name, x, y, z, yaw, pitch };
});
const look = (name, cx, cy, cz, x, y, z) => {
  const dx = x - cx;
  const dz = z - cz;
  const yaw = (Math.atan2(-dx, -dz) * 180) / Math.PI;
  const pitch = (Math.atan2(y - cy, Math.hypot(dx, dz)) * 180) / Math.PI;
  return { name, x: cx, y: cy, z: cz, yaw, pitch };
};
const sunDir = String(opt('sun', '-0.84,0.375,0.392')).split(',').map(Number);
const dists = String(opt('dists', '1,5')).split(',').map(Number).filter((d) => d > 0);
const elev = Number(opt('elev', 0));
const camY = (g, d) => g + 1.65 + (d >= 20 ? elev * d : 0);
const sunA = Math.atan2(sunDir[2], sunDir[0]);
/** objetivos {name, x, y, z, r, g, wallYaw} -> vistas F/B a 1 y 5 m (o 6 vistas delante de la pared) */
const addTargets = (list) => {
  for (const { name, x, y, z, r, g = 0, wallYaw } of list) {
    if (Number.isFinite(wallYaw)) {
      const n0 = (wallYaw * Math.PI) / 180;
      for (const [k, off] of [['L', -0.55], ['C', 0], ['R', 0.55]]) {
        for (const dist of dists) {
          const d = r + dist;
          views.push(look(`${name}_${k}${dist}`, x + Math.sin(n0 + off) * d, camY(g, dist), z + Math.cos(n0 + off) * d, x, y, z));
        }
      }
      continue;
    }
    for (const [k, sgn] of [['F', 1], ['B', -1]]) {
      for (const dist of dists) {
        const d = r + dist;
        // ladeado 20° para no tener el sol justo detrás de la cámara o del objeto
        const a = sunA + (sgn > 0 ? 0.35 : -0.35);
        views.push(look(`${name}_${k}${dist}`, x + Math.cos(a) * d * sgn, camY(g, dist), z + Math.sin(a) * d * sgn, x, y, z));
      }
    }
  }
};
if (opt('targets', null)) {
  addTargets(String(opt('targets')).split(';').filter(Boolean).map((t) => {
    const [name, v] = t.split('=');
    const [x, y, z, r, g = 0, wallYaw] = v.split(',').map(Number);
    return { name, x, y, z, r, g, wallYaw };
  }));
}
// --rowtargets [regex]: objetivos sacados de ?vegrow (globalThis.__BDB_VEGROW) tras arrancar; --wallyaw (0)
const rowTargets = opt('rowtargets', null);
const lodViews = [];
if (!views.length) views.push({ name: 'plaza', x: -13.5, y: 1.7, z: 13.5, yaw: -42, pitch: 3 });
fs.mkdirSync(outDir, { recursive: true });

const browser = await puppeteer.launch({
  executablePath: '/usr/bin/chromium',
  args: [
    '--headless=new', '--use-angle=gl', '--ignore-gpu-blocklist', '--enable-gpu', '--enable-webgl',
    '--disable-background-timer-throttling', '--disable-renderer-backgrounding', `--window-size=${w},${h}`,
    ...(measure ? ['--disable-gpu-vsync', '--disable-frame-rate-limit'] : []),
  ],
  defaultViewport: { width: w, height: h, deviceScaleFactor: 1 },
  protocolTimeout: timeout + 60000,
});
const errors = [];
const results = { views: {} };
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
try {
  const page = await browser.newPage();
  page.on('console', (m) => {
    const t = m.type();
    const text = m.text();
    if (t === 'error' || t === 'warning' || opt('log', false)) console.log(`[console.${t}] ${text}`);
    if (t === 'error') errors.push(text);
  });
  page.on('pageerror', (e) => { console.log('[pageerror]', e.message); errors.push(e.message); });
  // sin HMR (otros agentes guardan archivos mientras medimos): socket falso que nunca conecta
  await page.evaluateOnNewDocument(() => {
    const Real = window.WebSocket;
    window.WebSocket = function (url, protocols) {
      const p = [].concat(protocols || []);
      if (p.includes('vite-hmr') || p.includes('vite-ping')) {
        const fake = new EventTarget();
        Object.assign(fake, { readyState: 0, url: String(url), protocol: '', send() {}, close() {} });
        return fake;
      }
      return new Real(url, protocols);
    };
    Object.assign(window.WebSocket, { CONNECTING: 0, OPEN: 1, CLOSING: 2, CLOSED: 3 });
  });
  const v0 = views[0];
  const url = `${base}/?dev=1&nobots=1&quality=${q}&cam=${[v0.x, v0.y, v0.z, v0.yaw, v0.pitch].map((n) => +n.toFixed(3)).join(',')}${extra}`;
  const t0 = Date.now();
  await page.goto(url, { waitUntil: 'domcontentloaded', timeout });
  await page.waitForFunction('window.__BDB_READY === true', { timeout, polling: 250 });
  results.bootMs = Date.now() - t0;
  results.boot = await page.evaluate(() => window.__BDB_BOOT || null);
  await page.addStyleTag({ content: '#ui-root,#click-to-play,#fps,#dev-error,#loading{display:none!important}' });
  await page.evaluate((keepVm) => {
    const e = window.__BDB_ENGINE;
    if (!keepVm && e.vmScene) e.vmScene.visible = false; // sin arma en primera persona
    window.__vegT = [];
    const loop = e._loop.bind(e);
    e._loop = () => { window.__vegT.push(performance.now()); loop(); };
  }, !!opt('keepvm', false));
  if (rowTargets) {
    const row = (await page.evaluate(() => globalThis.__BDB_VEGROW || [])) || [];
    const re = rowTargets === true ? null : new RegExp(rowTargets);
    const wy = Number(opt('wallyaw', 0));
    const before = views.length;
    const solo = opt('solo', null);
    const soloZ = solo ? String(solo).split(',').map(Number) : null;
    // cámara en el eje de la fila (a lo largo de z), del lado que quepa en z0..z1
    const soloCam = (e, d) => {
      const zc = e.pos[2] - d >= soloZ[0] ? e.pos[2] - d : e.pos[2] + d;
      const yc = e.pos[1] + e.size[1] * (/^pot_.*_wall/.test(e.id) ? 0.1 : 0.5);
      return { x: e.pos[0], y: camY(e.pos[1] - (/^pot_.*_wall/.test(e.id) ? 1.4 : 0), d), z: zc, yc };
    };
    if (solo) {
      for (const e of row.filter((e) => !re || re.test(e.id))) {
        for (const d0 of dists) {
          const d = d0 + Math.max(e.size[0], e.size[2]) / 2;
          const c = soloCam(e, d);
          views.push({ ...look(`${e.id}_S${d0}`, c.x, c.y, c.z, e.pos[0], c.yc, e.pos[2]), solo: e.id });
        }
      }
    } else addTargets(row.filter((e) => !re || re.test(e.id)).map((e) => {
      const wallPot = /^pot_.*_wall/.test(e.id);
      const lift = wallPot ? 1.4 : /gitanilla/.test(e.id) ? 0.8 : 0;
      return { name: e.id, x: e.pos[0], y: e.pos[1] + e.size[1] * (wallPot ? 0.1 : 0.5), z: e.pos[2],
        r: Math.max(e.size[0], e.size[2]) / 2, g: e.pos[1] - lift, wallYaw: /_wall_/.test(e.id) ? wy : undefined };
    }));
    if (!opt('views', null) && !opt('targets', null) && views.length > before) views.splice(0, 1);
    if (opt('lodab', false)) {
      // distancia de cambio de LOD de cada planta (props.js: __BDB_PROPLODS, por posición de la instancia)
      const lodOf = await page.evaluate(() => (globalThis.__BDB_PROPLODS || []).flatMap((L) =>
        L.items.map((it) => [it.pos[0], it.pos[2], L.lodDist])));
      for (const e of row.filter((e) => !re || re.test(e.id))) {
        const hit = lodOf.find(([x, z]) => Math.abs(x - e.pos[0]) < 1e-3 && Math.abs(z - e.pos[2]) < 1e-3);
        if (!hit) continue;
        const wall = /_wall_/.test(e.id);
        const a = wall ? Math.PI / 2 - (wy * Math.PI) / 180 : sunA + 0.35;
        // a la distancia de cambio menos 1 m: con el LOD forzado da igual, y la cámara no cae justo en el umbral
        const d = hit[2] - 1;
        const cx = e.pos[0] + (wall ? Math.sin((wy * Math.PI) / 180) * d : Math.cos(a) * d);
        const cz = e.pos[2] + (wall ? Math.cos((wy * Math.PI) / 180) * d : Math.sin(a) * d);
        const yc = e.pos[1] + e.size[1] * 0.5;
        if (solo) {
          const c = soloCam(e, d);
          lodViews.push({ ...look(`${e.id}_LOD${hit[2]}m`, c.x, c.y, c.z, e.pos[0], c.yc, e.pos[2]), lod: true, solo: e.id });
        } else lodViews.push({ ...look(`${e.id}_LOD${hit[2]}m`, cx, camY(e.pos[1], d), cz, e.pos[0], yc, e.pos[2]), lod: true });
      }
    }
  }
  await sleep(wait);
  results.programsAtReady = await page.evaluate(() => window.__BDB_ENGINE.renderer._pipelines?.programs?.fragment?.size ?? null);
  const setCam = (v) => page.evaluate((c) => {
    const p = window.__BDB?.session?.player;
    if (p?.fixedCam) Object.assign(p.fixedCam, c);
  }, { x: v.x, y: v.y, z: v.z, yaw: (v.yaw * Math.PI) / 180, pitch: (v.pitch * Math.PI) / 180 });
  const measureNow = async () => {
    await page.evaluate(() => { window.__vegT.length = 0; });
    await sleep(measure);
    return page.evaluate(() => {
      const t = window.__vegT.slice();
      const d = [];
      for (let i = 1; i < t.length; i++) d.push(t[i] - t[i - 1]);
      d.sort((a, b) => a - b);
      const at = (f) => +(d[Math.min(d.length - 1, Math.floor(d.length * f))] || 0).toFixed(2);
      const s = window.__BDB_STATS?.() || {};
      return { frames: d.length, avgMs: +(d.reduce((a, b) => a + b, 0) / Math.max(1, d.length)).toFixed(2),
        medMs: at(0.5), p25: at(0.25), p90: at(0.9), drawCalls: s.drawCalls, tris: s.triangles };
    });
  };
  // aparta (y = -1000) las mallas instanciadas de las otras plantas de la fila; fill() de props.js no toca la posición
  const soloize = (id) => page.evaluate((keep) => {
    const ids = new Set((globalThis.__BDB_VEGROW || []).map((e) => e.id));
    window.__BDB_ENGINE.scene.traverse((o) => {
      if (!o.isInstancedMesh) return;
      const pid = String(o.name).split(':')[0];
      if (!ids.has(pid)) return;
      o.userData._y0 ??= o.position.y;
      o.position.y = keep && pid !== keep ? -1000 : o.userData._y0;
      o.updateMatrixWorld(true);
    });
  }, id || null);
  for (const v of views) {
    if (v.solo !== undefined) await soloize(v.solo);
    await setCam(v);
    await sleep(wait);
    const file = path.join(outDir, `${tag}_${q}_${v.name}.jpg`);
    if (!noShots) await page.screenshot({ path: file, type: 'jpeg', quality: 92 });
    const r = { file };
    if (measure) {
      r.measure = await measureNow();
      console.log('measure', v.name, JSON.stringify(r.measure));
    }
    for (const va of variants) {
      const ev = await page.evaluate(va.js).catch((e) => 'eval error: ' + e.message);
      if (typeof ev === 'string' && ev.startsWith('eval error')) console.log('[variant]', va.label, ev);
      await sleep(Math.min(wait, 800));
      if (opt('vshots', false)) await page.screenshot({ path: path.join(outDir, `${tag}_${q}_${v.name}_${va.label}.jpg`), type: 'jpeg', quality: 92 });
      if (measure) {
        r[va.label] = await measureNow();
        console.log('measure', `${v.name}:${va.label}`, JSON.stringify(r[va.label]));
      }
    }
    results.views[v.name] = r;
  }
  const forceLod = (want) => page.evaluate((w) => {
    for (const L of globalThis.__BDB_PROPLODS || []) {
      L._d2 ??= L.dist2[0];
      L.dist2[0] = w === 0 ? 1e10 : w === 1 ? 0 : L._d2;
      L.state.fill(-1);
    }
  }, want);
  for (const v of lodViews) {
    if (v.solo !== undefined) await soloize(v.solo);
    await setCam(v);
    for (const w of [0, 1]) {
      await forceLod(w);
      await sleep(Math.max(wait, 1500));
      await page.screenshot({ path: path.join(outDir, `${tag}_${q}_${v.name}_L${w}.jpg`), type: 'jpeg', quality: 92 });
    }
    await forceLod(-1);
  }
  results.programsAtEnd = await page.evaluate(() => window.__BDB_ENGINE.renderer._pipelines?.programs?.fragment?.size ?? null);
  results.stats = await page.evaluate(() => window.__BDB_STATS?.() || null);
} catch (e) {
  console.log('[vegshots error]', e.message);
  process.exitCode = 1;
} finally {
  await browser.close();
}
console.log('[results]', JSON.stringify({ programsAtReady: results.programsAtReady, programsAtEnd: results.programsAtEnd, bootMs: results.bootMs, backend: results.stats?.backend, quality: results.stats?.quality, superSample: results.stats?.superSample }));
console.log('[errors]', errors.length, JSON.stringify(errors.slice(0, 5)));
