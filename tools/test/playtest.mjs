// Partida automática: el jugador apunta al enemigo visible más cercano y dispara, se mueve por el mapa,
// y se registran los eventos de la partida, errores y capturas periódicas.
// Uso: node tools/test/playtest.mjs [--url URL] [--secs 40] [--shots 5] [--out docs/renders/playtest] [--w 1280 --h 720]
import puppeteer from 'puppeteer-core';
import { servir } from './servidor.mjs';
import fs from 'node:fs';
import path from 'node:path';

const args = process.argv.slice(2);
const opt = (k, d) => {
  const i = args.indexOf('--' + k);
  if (i < 0) return d;
  const v = args[i + 1];
  return v === undefined || v.startsWith('--') ? true : v;
};
const { url } = await servir(opt('url', null), '/?dev=1&fps=1&quality=high');
const secs = Number(opt('secs', 40));
const nShots = Number(opt('shots', 5));
const outDir = opt('out', 'docs/renders/playtest');
const width = Number(opt('w', 1280));
const height = Number(opt('h', 720));
fs.mkdirSync(outDir, { recursive: true });

const browser = await puppeteer.launch({
  executablePath: '/usr/bin/chromium',
  headless: 'new',
  args: [
    '--use-angle=gl', '--ignore-gpu-blocklist', '--enable-gpu', '--enable-unsafe-swiftshader=false',
    '--autoplay-policy=no-user-gesture-required',
    '--disable-background-timer-throttling', '--disable-renderer-backgrounding', '--disable-backgrounding-occluded-windows',
    `--window-size=${width},${height}`,
  ],
  defaultViewport: { width, height, deviceScaleFactor: 1 },
  protocolTimeout: 600000,
});

const errors = [];
const page = await browser.newPage();
page.on('console', (m) => {
  const t = m.type();
  if (t === 'error' || t === 'warning') {
    const text = m.text();
    if (/deprecated|WebGPU is not available|No available adapters|PCFSoftShadowMap/i.test(text)) return;
    console.log(`[console.${t}] ${text.slice(0, 300)}`);
    if (t === 'error') errors.push(text);
  }
});
page.on('pageerror', (e) => { console.log('[pageerror]', e.message); errors.push(e.message); });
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

const t0 = Date.now();
await page.goto(url, { waitUntil: 'domcontentloaded', timeout: 180000 });
await page.waitForFunction('window.__BDB_READY === true && window.__BDB && window.__BDB.session', { timeout: 180000, polling: 250 });
console.log(`[playtest] listo en ${((Date.now() - t0) / 1000).toFixed(1)} s`);

// Instrumentación + "piloto automático" dentro de la página
await page.evaluate(() => {
  const g = window.__BDB;
  const e = window.__BDB_ENGINE;
  const bus = e.bus;
  const log = (window.__PT = { counts: {}, kills: [], deaths: 0, maxFrameMs: 0, frames: 0, slowFrames: 0, firstEvents: [], hitches: [], recent: [] });
  const watch = ['kill', 'hit', 'player:death', 'player:damaged', 'player:spawn', 'weapon:fire', 'weapon:reload', 'explosion',
    'killstreak:earned', 'killstreak:activated', 'match:tick', 'impact', 'footstep', 'grenade:throw', 'bot:spawn', 'bot:death'];
  for (const ev of watch) {
    bus.on(ev, (d) => {
      log.counts[ev] = (log.counts[ev] || 0) + 1;
      if (ev !== 'footstep' && ev !== 'match:tick') { log.recent.push(ev); if (log.recent.length > 6) log.recent.shift(); }
      if (ev === 'kill') {
        log.kills.push(`${d.killer?.name ?? '?'} → ${d.victim?.name ?? '?'}${d.headshot ? ' (HS)' : ''} [${d.weaponId ?? d.weapon ?? ''}]`);
      }
      if (log.firstEvents.length < 12 && ev !== 'footstep' && ev !== 'match:tick' && ev !== 'weapon:fire' && ev !== 'impact') {
        log.firstEvents.push(ev);
      }
    });
  }
  // Coste de CPU por sistema (y del render) en el frame anterior: se adjunta a cada tirón
  const cost = {};
  const wrapSystems = () => e.systems.forEach((sy, i) => {
    if (sy.__ptWrapped) return;
    sy.__ptWrapped = true;
    const name = (sy.name || sy.constructor?.name || 'sys' + i) + ':' + (sy.priority ?? 0);
    const orig = sy.update.bind(sy);
    sy.update = (...a) => { const t0 = performance.now(); try { return orig(...a); } finally { cost[name] = (cost[name] || 0) + performance.now() - t0; } };
  });
  wrapSystems();
  setInterval(wrapSystems, 1000);
  // Operaciones del backend (subidas de texturas/búferes, draws, finishRender...) con su coste por frame
  const be = e.renderer.backend;
  for (const fn of ['createTexture', 'updateTexture', 'generateMipmaps', 'createAttribute', 'updateAttribute', 'createIndexAttribute',
    'draw', 'beginRender', 'finishRender', 'createProgram', 'createRenderPipeline', 'createBindings', 'updateBindings', 'clear', 'copyTextureToBuffer']) {
    if (typeof be[fn] !== 'function') continue;
    const orig = be[fn].bind(be);
    be[fn] = (...a) => { const t0 = performance.now(); try { return orig(...a); } finally { const k = 'be.' + fn; cost[k] = (cost[k] || 0) + performance.now() - t0; cost['#' + fn] = (cost['#' + fn] || 0) + 1; } };
  }
  const pipe = e.pipeline;
  const origRender = pipe.render.bind(pipe);
  pipe.render = (...a) => { const t0 = performance.now(); try { return origRender(...a); } finally { cost.RENDER = (cost.RENDER || 0) + performance.now() - t0; } };
  // Frame time
  let last = performance.now();
  e.addSystem({
    priority: 0, runWhenPaused: true,
    update: () => {
      const now = performance.now();
      const ms = now - last; last = now;
      log.frames++;
      if (log.frames > 30) {
        log.maxFrameMs = Math.max(log.maxFrameMs, ms);
        if (ms > 33) {
          log.slowFrames++;
          (log.slowTimes ||= []).push(now);
          while (log.slowTimes.length && now - log.slowTimes[0] > 500) log.slowTimes.shift();
          if (log.slowTimes.length >= 3 && !log.burst) {
            const cam = e.camera;
            const dir = cam.getWorldDirection(cam.position.clone());
            const bots = (window.__BDB.session.bots?.bots || []).filter((b) => b.alive !== false);
            const near = bots.filter((b) => b.position.distanceTo(cam.position) < 15).length;
            const inView = bots.filter((b) => { const d = b.position.clone().sub(cam.position); const dist = d.length(); return dist < 40 && d.normalize().dot(dir) > 0.6; }).length;
            log.burst = { t: +(now / 1000).toFixed(1), ms: Math.round(ms), pos: cam.position.toArray().map((v) => +v.toFixed(1)), dir: dir.toArray().map((v) => +v.toFixed(2)),
              near, inView, tris: e.renderer.info.render.triangles, calls: e.renderer.info.render.drawCalls ?? e.renderer.info.render.calls };
          }
        }
        if (ms > 45 && log.hitches.length < 20) {
          const top = Object.entries(cost).filter(([k]) => !k.startsWith('#')).sort((a, b) => b[1] - a[1]).slice(0, 5).map(([k, v]) => `${k}=${v.toFixed(1)}`).join(' ')
            + ' | n:' + ['draw', 'updateAttribute', 'updateTexture', 'createTexture', 'createAttribute', 'updateBindings'].map((f) => `${f}=${cost['#' + f] || 0}`).join(',');
          const pls = e.renderer._pipelines;
          const progs = pls?.programs ? (pls.programs.fragment?.size ?? 0) : -1;
          let lights = 0; e.scene.traverse((o) => { if (o.isLight && o.visible) lights++; });
          log.hitches.push(`${(now / 1000).toFixed(1)}s ${Math.round(ms)}ms [${log.recent.join(',')}] ${top} progs=${progs} pipes=${pls?.caches?.size ?? -1} lights=${lights}`);
        }
      }
      log.recent.length = 0;
      for (const k in cost) delete cost[k];
    },
  });

  // Piloto automático del jugador
  const input = e.input;
  const tmp = { x: 0, y: 0, z: 0 };
  let strafeT = 0;
  let nav_t = 0; let route = null; let routeIdx = 0;
  let fireHeld = false;
  const setKey = (code, down) => input.simulate(code, down);
  e.addSystem({
    priority: 9,
    update: (dt) => {
      const s = g.session;
      if (!s || !s.player) return;
      const p = s.player;
      if (!p.alive) { if (fireHeld) { setKey('Mouse0', false); fireHeld = false; } setKey('KeyW', false); return; }
      const col = e.collision;
      let best = null; let bestD = 1e9;
      for (const ent of s.combat.entities) {
        if (ent === p || !ent.alive) continue;
        if (s.match.mode.teams && ent.team === p.team) continue;
        const tgt = ent.eyePosition || ent.position;
        const d = tgt.distanceTo(p.eyePosition);
        if (d > 80 || d >= bestD) continue;
        tmp.x = tgt.x; tmp.y = tgt.y - 0.25; tmp.z = tgt.z;
        if (!col.lineOfSight(p.eyePosition, tmp)) continue;
        best = ent; bestD = d;
      }
      if (best) {
        const tgt = best.eyePosition || best.position;
        const dx = tgt.x - p.eyePosition.x; const dy = (tgt.y - 0.3) - p.eyePosition.y; const dz = tgt.z - p.eyePosition.z;
        const yaw = Math.atan2(-dx, -dz);
        const pitch = Math.atan2(dy, Math.hypot(dx, dz));
        // giro con algo de suavizado (no instantáneo)
        let dyaw = yaw - p.yaw; dyaw = Math.atan2(Math.sin(dyaw), Math.cos(dyaw));
        p.yaw += dyaw * Math.min(1, dt * 12);
        p.pitch += (pitch - p.pitch) * Math.min(1, dt * 12);
        const onTarget = Math.abs(dyaw) < 0.06;
        if (onTarget !== fireHeld) { setKey('Mouse0', onTarget); fireHeld = onTarget; }
        setKey('Mouse1', bestD > 15);
        setKey('KeyW', false); setKey('ShiftLeft', false);
        route = null;
        strafeT += dt;
        const left = Math.sin(strafeT * 1.7) > 0;
        setKey('KeyA', left); setKey('KeyD', !left);
      } else {
        if (fireHeld) { setKey('Mouse0', false); fireHeld = false; }
        setKey('Mouse1', false); setKey('KeyA', false); setKey('KeyD', false);
        // Navegar con la navmesh de la IA hacia el enemigo vivo más cercano (o un punto aleatorio)
        const nav = s.bots?.nav;
        nav_t -= dt;
        if (nav?.ready && (nav_t <= 0 || !route || routeIdx >= route.length)) {
          nav_t = 2.5;
          let goal = null; let gd = 1e9;
          for (const ent of s.combat.entities) {
            if (ent === p || !ent.alive || (s.match.mode.teams && ent.team === p.team)) continue;
            const d = ent.position.distanceTo(p.position);
            if (d < gd) { gd = d; goal = ent.position; }
          }
          if (!goal) goal = nav.randomPoint(p.position.clone());
          route = nav.path(p.position, goal) || null;
          routeIdx = route && route.length > 1 ? 1 : 0;
        }
        if (route && routeIdx < route.length) {
          const wp = route[routeIdx];
          const dx = wp.x - p.position.x; const dz = wp.z - p.position.z;
          if (Math.hypot(dx, dz) < 0.8) routeIdx++;
          const yaw = Math.atan2(-dx, -dz);
          let dyaw = yaw - p.yaw; dyaw = Math.atan2(Math.sin(dyaw), Math.cos(dyaw));
          p.yaw += dyaw * Math.min(1, dt * 6);
          p.pitch *= 0.9;
          setKey('KeyW', Math.abs(dyaw) < 1.2);
          setKey('ShiftLeft', Math.abs(dyaw) < 0.3);
        } else {
          setKey('KeyW', false);
        }
      }
      if (p.weapons?.current?.ammo === 0 || s.weapons?.current?.ammo === 0) setKey('KeyR', true); else setKey('KeyR', false);
    },
  });
});

const shotEvery = secs / nShots;
const tEnd = Date.now() + secs * 1000;
let nextShot = Date.now() + shotEvery * 1000;
let hitchShots = 0;
for (let i = 1; i <= nShots;) {
  await new Promise((r) => setTimeout(r, 250));
  // Captura en el momento de una racha de frames lentos (3 en medio segundo), hasta 4
  const burst = await page.evaluate(() => { const b = window.__PT.burst; window.__PT.burst = null; return b; });
  if (burst && hitchShots < 4) {
    hitchShots++;
    const hf = path.join(outDir, `hitch_${String(hitchShots).padStart(2, '0')}.jpg`);
    await page.screenshot({ path: hf, type: 'jpeg', quality: 85 });
    console.log(`[playtest] tirón ${hf} ${JSON.stringify(burst)}`);
  }
  if (Date.now() < nextShot && Date.now() < tEnd) continue;
  nextShot += shotEvery * 1000;
  const file = path.join(outDir, `pt_${String(i).padStart(2, '0')}.jpg`);
  await page.screenshot({ path: file, type: 'jpeg', quality: 85 });
  const st = await page.evaluate(() => {
    const s = window.__BDB.session; const p = s.player;
    const f = (v) => v ? `${v.x.toFixed(1)},${v.y.toFixed(1)},${v.z.toFixed(1)}` : '-';
    return { hp: Math.round(p.health), alive: p.alive, pos: f(p.position), score: s.match.scores, stats: window.__BDB_STATS?.() };
  });
  console.log(`[playtest] t=${(i * shotEvery).toFixed(0)}s ${file} hp=${st.hp} alive=${st.alive} pos=${st.pos} score=${JSON.stringify(st.score)} fps=${st.stats?.fps} dc=${st.stats?.drawCalls} tris=${st.stats ? (st.stats.triangles / 1e6).toFixed(2) + 'M' : '-'}`);
  i++;
}

const summary = await page.evaluate(() => {
  const s = window.__BDB.session;
  const pt = window.__PT;
  const standings = s.match.standings ? s.match.standings().slice(0, 12).map((r) => `${r.name ?? r.entity?.name}:${r.kills ?? '?'}/${r.deaths ?? '?'}`) : null;
  const pl = s.player;
  return { player: { kills: pl.kills, deaths: pl.deaths, score: pl.score }, hitches: pt.hitches, counts: pt.counts, kills: pt.kills.slice(0, 25), totalKills: pt.kills.length, maxFrameMs: Math.round(pt.maxFrameMs), slowFrames: pt.slowFrames, frames: pt.frames, firstEvents: pt.firstEvents, standings, bots: s.bots?.bots?.length };
});
console.log('[playtest] resumen', JSON.stringify(summary, null, 1));
console.log(`[playtest] errores: ${errors.length}`);
for (const e of [...new Set(errors)].slice(0, 15)) console.log('  -', e.slice(0, 300));
await browser.close();
process.exit(process.exitCode || 0); // cierra también el servidor propio
