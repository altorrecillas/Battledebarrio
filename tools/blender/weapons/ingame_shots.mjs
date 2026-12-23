// Capturas del arma DENTRO DEL JUEGO (lo que cuenta es cómo se ve en el juego, no el render de Cycles).
// Una sesión de Chromium sin interfaz por arma; misma posición, misma vista y tiempo congelado, para poder
// comparar antes/después.
//
//   node tools/blender/weapons/ingame_shots.mjs --weapon toro_ar --tag before
//        [--base http://127.0.0.1:5180] [--quality ultra] [--out docs/renders/weapons/ingame]
//        [--views hip,ads,reload,reloade,sprint,inspect,shade,bolt,knife,frag,timing] [--pos x,y,z] [--yaw deg] [--pitch deg] [--w 1920 --h 1080]
//        [--perf] (mide el coste del viewmodel: frame con y sin arma, alternando)
//        [--hip "x,y,z,rx,ry,rz"] (pose de cadera de prueba, sin tocar WeaponDefs.js)
//        [--vmset "sprint=x,y,z,rx,ry,rz;inspect=..."] (otras poses de def.vm de prueba)
//        [--team B] (jugador en el bando B: main.js se cambia al vuelo, sin tocar el código)  [--hud] (interfaz a la vista)
//        [--arms b] (solo cambia el material de los brazos ya cargados por el de arms_b.glb)
//        vistas extra: adshud (apuntando con la interfaz a la vista), rtime (duración medida de las dos recargas)
//        [--views hips --hips "x,y,z,rx,ry,rz;..."] (varias caderas candidatas en una carga: <arma>_hip<n>_<tag>.png)
//        [--vmperf] (coste aislado del pase del viewmodel: ms por render con y sin arma, GPU sincronizada)
//        vista `timing`: no captura; lista los eventos weapon:reload / weapon:cycle con el instante de la acción
//
// Salida: <out>/<weapon>_<view>_<tag>.png  (y una línea [stats] / [perf] por consola)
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
const weapon = opt('weapon', 'toro_ar');
const tag = opt('tag', 'shot');
const base = opt('base', 'http://127.0.0.1:5180');
const quality = opt('quality', 'ultra');
const outDir = opt('out', 'docs/renders/weapons/ingame');
const views = String(opt('views', 'hip,ads,reload')).split(',').filter(Boolean);
const W = Number(opt('w', 1920));
const H = Number(opt('h', 1080));
const perf = !!opt('perf', false);
const pos = opt('pos', null);
const yaw = opt('yaw', null);
const pitch = opt('pitch', null);
const extra = opt('params', '');
fs.mkdirSync(outDir, { recursive: true });

const isGear = weapon === 'knife' || weapon === 'frag';
const primary = ['toro_ar', 'chispa_smg', 'trueno_sg', 'halcon_sr'].includes(weapon) ? weapon : 'toro_ar';
const url = `${base}/?dev=1&nobots=1&quality=${quality}&weapon=${primary}&dynres=0${extra ? '&' + extra : ''}`;

const browser = await puppeteer.launch({
  executablePath: '/usr/bin/chromium',
  args: ['--headless=new', '--use-angle=gl', '--ignore-gpu-blocklist', '--enable-gpu', '--enable-webgl',
    '--disable-background-timer-throttling', '--disable-renderer-backgrounding', `--window-size=${W},${H}`,
    ...(perf ? ['--disable-gpu-vsync', '--disable-frame-rate-limit'] : [])],
  defaultViewport: { width: W, height: H, deviceScaleFactor: 1 },
  protocolTimeout: 600000,
});
const errors = [];
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
try {
  const page = await browser.newPage();
  page.on('console', (m) => {
    const t = m.type();
    if (t === 'error') { errors.push(m.text()); console.log('[console.error]', m.text().slice(0, 400)); }
  });
  page.on('pageerror', (e) => { errors.push(e.message); console.log('[pageerror]', e.message); });
  // sin HMR: otros agentes guardan archivos y la página se recargaría a mitad de la captura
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
  // qué juego de brazos pide el juego (arms.glb = bando A, arms_b.glb = bando B)
  page.on('request', (r) => { const m = /\/(arms(?:_b)?\.glb)/.exec(r.url()); if (m) console.log('[arms] el juego pide', m[1]); });
  // --team B: el jugador en el bando B SIN tocar el código: se cambia `team: 'A'` de src/main.js al vuelo, en la
  // respuesta del servidor, para probar de punta a punta que ese bando carga sus brazos (WeaponSystem → WeaponModels)
  if (String(opt('team', 'A')).toUpperCase() === 'B') {
    await page.setRequestInterception(true);
    page.on('request', async (req) => {
      try {
        if (/\/src\/main\.js(\?|$)/.test(req.url())) {
          let body = await (await fetch(req.url())).text();
          const n = body.split("team: 'A', name:").length - 1;
          body = body.replace("team: 'A', name:", "team: 'B', name:");
          console.log('[team] main.js servido con el jugador en el bando B (sustituciones: ' + n + ')');
          await req.respond({ status: 200, contentType: 'application/javascript', body });
        } else await req.continue();
      } catch (e) { try { await req.continue(); } catch (_) { /* ya respondida */ } }
    });
  }
  await page.goto(url, { waitUntil: 'domcontentloaded', timeout: 180000 });
  await page.waitForFunction('window.__BDB_READY === true && !!window.__BDB_WEAPONS && window.__BDB_WEAPONS.ready', { timeout: 300000, polling: 250 });
  await sleep(2500);
  // HUD fuera: solo interesa el arma
  // (la mira telescópica del HALCÓN es una capa de la interfaz, .bdb-scope: esa se deja a la vista)
  if (!opt('hud', false)) await page.addStyleTag({ content: 'html:not(.bdb-showhud) #ui-root > *:not(.bdb-scope), html:not(.bdb-showhud) #fps, #click-to-play { opacity: 0 !important; }' }).catch(() => {});
  // --arms b: prueba los brazos del otro bando (arms_b.glb) sin cambiar de bando al jugador
  if (opt('arms', null)) {
    const r = await page.evaluate(async (file) => {
      const eng = window.__BDB_ENGINE, ws = window.__BDB_WEAPONS;
      const g = await eng.assets.gltf(new URL('assets/weapons/' + file, location.href).href);
      let m = null;
      (g.scene || g).traverse((o) => { if (!m && o.isMesh && o.material && o.material.name === 'M_arms') m = o.material; });
      let n = 0;
      const swap = (root) => root && root.traverse((o) => { if (o.isMesh && o.material && o.material.name === 'M_arms') { o.material = m; n++; } });
      swap(ws.vm.root);
      for (const sl of Object.values(ws.slots)) swap(sl && sl.model && sl.model.holder);
      return { found: !!m, meshes: n };
    }, String(opt('arms', '')).toLowerCase() === 'b' ? 'arms_b.glb' : 'arms.glb');
    console.log('[arms]', JSON.stringify(r));
    await sleep(1500);
  }

  const place = async () => page.evaluate((pos, yaw, pitch) => {
    const ws = window.__BDB_WEAPONS;
    const p = ws.player;
    if (pos) { const c = pos.split(',').map(Number); p.position.set(c[0], c[1], c[2]); p.velocity.set(0, 0, 0); }
    if (yaw !== null) p.yaw = Number(yaw) * Math.PI / 180;
    if (pitch !== null) p.pitch = Number(pitch) * Math.PI / 180;
    return { pos: p.position.toArray().map((x) => +x.toFixed(2)), yaw: +(p.yaw * 180 / Math.PI).toFixed(1), pitch: +(p.pitch * 180 / Math.PI).toFixed(1) };
  }, pos, yaw, pitch);
  const key = (code, on) => page.evaluate((c, o) => window.__BDB_WEAPONS.input.simulate(c, o), code, on);
  const tap = async (code, ms = 80) => { await key(code, true); await sleep(ms); await key(code, false); };
  const freeze = (on) => page.evaluate((o) => { window.__BDB_ENGINE.time.scale = o ? 0 : 1; }, on);
  // espera en TIEMPO DE JUEGO (engine.time.elapsed): con la máquina cargada el juego va más lento que el reloj
  // y una espera de reloj congelaría la animación antes de tiempo
  const gsleep = async (ms) => {
    const t0 = await page.evaluate(() => window.__BDB_ENGINE.time.elapsed);
    const lim = Date.now() + Math.max(8000, ms * 12);
    while (Date.now() < lim) {
      const t = await page.evaluate(() => window.__BDB_ENGINE.time.elapsed);
      if ((t - t0) * 1000 >= ms) return;
      await sleep(15);
    }
  };
  const shot = async (view) => {
    const f = path.join(outDir, `${weapon}_${view}_${tag}.png`);
    await sleep(350); // con el tiempo congelado el TRAA converge
    await page.screenshot({ path: f, type: 'png' });
    console.log('saved', f);
  };
  // Reposo exacto del viewmodel: sin respiración ni inercia, para que antes/después coincidan al píxel
  const calm = () => page.evaluate(() => {
    const vm = window.__BDB_WEAPONS.vm;
    window.__BDB_ENGINE.time.scale = 0;
    vm.time = 0; vm.bobPhase = 0; vm.bobAmp = 0; vm.sprintBobAmp = 0;
    for (const g of [vm.sw, vm.rc, vm.land, { t: vm.tilt }]) for (const s of Object.values(g)) { s.x = 0; s.v = 0; s.target = 0; }
  });

  // --hip "x,y,z,rx,ry,rz": prueba una pose de cadera sin tocar WeaponDefs.js (ajuste de encuadre)
  const hipArg = opt('hip', null);
  const applyHip = async () => {
    if (!hipArg) return;
    await page.evaluate((v) => {
      const d = window.__BDB_WEAPONS.vm.def;
      if (!d) return;
      const c = v.split(',').map(Number);
      d.vm.hip.pos = c.slice(0, 3);
      if (c.length >= 6) d.vm.hip.rot = c.slice(3, 6);
    }, hipArg);
  };
  // --vmset "sprint=x,y,z,rx,ry,rz;inspect=...": lo mismo para cualquier otra pose de def.vm
  const vmset = opt('vmset', null);
  const applyVmset = async () => {
    if (!vmset) return;
    await page.evaluate((v) => {
      const d = window.__BDB_WEAPONS.vm.def;
      if (!d) return;
      for (const part of v.split(';')) {
        const [name, vals] = part.split('=');
        const c = vals.split(',').map(Number);
        d.vm[name] = { ...(d.vm[name] || {}), pos: c.slice(0, 3), rot: c.length >= 6 ? c.slice(3, 6) : (d.vm[name]?.rot || [0, 0, 0]) };
      }
    }, vmset);
  };
  console.log('[place]', JSON.stringify(await place()));
  await sleep(600);
  if (weapon === 'bravo_pistol') { await tap('Digit2'); await gsleep(1400); }

  for (const view of views) {
    await freeze(false);
    await place();
    await applyHip();
    await applyVmset();
    if (view === 'hip' || view === 'shade') {
      await gsleep(900);
      await calm();
      await shot(view);
    } else if (view === 'hips') {
      // --hips "x,y,z,rx,ry,rz;x,y,z,rx,ry,rz;...": varias poses de cadera candidatas en una sola carga (hip1, hip2…)
      const cands = String(opt('hips', '')).split(';').filter(Boolean);
      for (let i = 0; i < cands.length; i++) {
        await freeze(false);
        await page.evaluate((v) => {
          const d = window.__BDB_WEAPONS.vm.def;
          const c = v.split(',').map(Number);
          d.vm.hip.pos = c.slice(0, 3);
          if (c.length >= 6) d.vm.hip.rot = c.slice(3, 6);
        }, cands[i]);
        await gsleep(900);
        await calm();
        await shot('hip' + (i + 1));
      }
    } else if (view === 'ads' || view === 'adshud') {
      // adshud = apuntando con la interfaz a la vista (tal y como se ve en partida), en la misma carga de página
      await key('Mouse2', true);
      await gsleep(1100);
      await calm();
      if (view === 'adshud') { await page.evaluate(() => document.documentElement.classList.add('bdb-showhud')); await sleep(350); }
      await shot(view);
      if (view === 'adshud') await page.evaluate(() => document.documentElement.classList.remove('bdb-showhud'));
      await freeze(false);
      await key('Mouse2', false);
      await gsleep(600);
    } else if (view === 'reload') {
      // gasta un cartucho y recarga; congela a mitad (cargador fuera, mano izquierda abajo)
      await tap('Mouse0', 60);
      await gsleep(700);
      await tap('KeyR');
      await gsleep(Number(opt('reloadAt', 620)));
      await freeze(true);
      await shot(view);
      await freeze(false);
      await gsleep(3200);
    } else if (view === 'reloade') {
      // recarga en vacío: congela cuando la mano izquierda acciona la maneta / el cerrojo (def.reload.empty.bolt)
      await page.evaluate(() => { window.__BDB_WEAPONS.slot.ammo = 0; });
      await sleep(250);
      await tap('KeyR');
      await gsleep(Number(opt('reloadEmptyAt', 2150)));
      await freeze(true);
      await shot(view);
      await freeze(false);
      await gsleep(3200);
    } else if (view === 'sprint') {
      await key('KeyW', true); await key('ShiftLeft', true);
      await gsleep(900);
      await freeze(true);
      await shot(view);
      await freeze(false);
      await key('KeyW', false); await key('ShiftLeft', false);
      await gsleep(700);
    } else if (view === 'inspect') {
      await tap('KeyI');
      await gsleep(Number(opt('inspectAt', 1500)));
      await freeze(true);
      await shot(view);
      await freeze(false);
      await gsleep(2200);
    } else if (view === 'timing') {
      // instantes de los eventos de sonido de la recarga, medidos en el tiempo de la propia acción (a.t):
      // HALCÓN -> sub 'boltClose'; TRUENO -> bomba final dentro de 'sgEnd'
      await page.evaluate(() => {
        const ws = window.__BDB_WEAPONS;
        window.__ev = [];
        const rec = (type) => (e) => window.__ev.push({ type, stage: e.stage, sub: e.sub || '', sound: e.sound || '',
          kind: ws.action?.kind || '', t: +(ws.action?.t ?? -1).toFixed(3) });
        ws.bus.on('weapon:reload', rec('reload'));
        ws.bus.on('weapon:cycle', rec('cycle'));
        const s = ws.slot;
        if (ws.def.reload.style === 'shells' || ws.def.reload.perShell) { s.ammo = 0; s.reserve = 1; } else { s.ammo = Math.max(1, s.ammo - 2); }
      });
      await tap('KeyR');
      await sleep(Number(opt('timingMs', 4600)));
      const ev = await page.evaluate(() => ({ ev: window.__ev, reload: window.__BDB_WEAPONS.def.reload }));
      console.log('[timing] reload def', JSON.stringify(ev.reload));
      for (const e of ev.ev) console.log('[timing]', JSON.stringify(e));
    } else if (view === 'rtime') {
      // duración de las recargas en TIEMPO DE JUEGO (táctica y en vacío), junto al valor de WeaponDefs.js.
      // Se mide del inicio de la acción a su último fotograma: el error es de un fotograma como mucho.
      const RL = ['reload', 'sgStart', 'sgShell', 'sgEnd', 'boltmag'];
      const one = async (empty) => {
        await page.evaluate((empty) => {
          const ws = window.__BDB_WEAPONS, s = ws.slot;
          s.reserve = Math.max(s.reserve ?? 0, ws.def.magSize * 2);
          s.ammo = empty ? 0 : Math.max(1, ws.def.magSize - 1);
        }, empty);
        await sleep(250);
        await tap('KeyR');
        return page.evaluate((RL) => new Promise((resolve) => {
          const ws = window.__BDB_WEAPONS, eng = window.__BDB_ENGINE;
          let t0 = null, t1 = null, idle = 0;
          const w0 = performance.now();
          const tick = () => {
            const a = ws.action, el = eng.time.elapsed;
            if (a && RL.includes(a.kind)) { if (t0 === null) t0 = el - a.t; t1 = el; idle = 0; } else if (t0 !== null) idle++;
            if ((t0 !== null && idle > 3) || performance.now() - w0 > 45000) resolve({ s: t0 === null ? null : +(t1 - t0).toFixed(2), ammo: ws.slot.ammo, mag: ws.def.magSize });
            else requestAnimationFrame(tick);
          };
          requestAnimationFrame(tick);
        }), RL);
      };
      const def = await page.evaluate(() => {
        const d = window.__BDB_WEAPONS.def, r = d.reload;
        if (r.style === 'shells') return { id: d.id, tactical: +(r.start + r.perShell + r.end).toFixed(2), empty: +(r.start + r.perShell * d.magSize + r.end + (r.endPump ?? 0)).toFixed(2), note: 'táctica = 1 cartucho; en vacío = tubo entero + corredera' };
        return { id: d.id, tactical: r.tactical.time, empty: r.empty.time };
      });
      const rt = await one(false);
      await gsleep(500);
      const re = await one(true);
      await gsleep(500);
      console.log('[rtime]', JSON.stringify({ arma: def.id, tactica_medida_s: rt.s, tactica_def_s: def.tactical, vacio_medida_s: re.s, vacio_def_s: def.empty, municion: `${re.ammo}/${re.mag}`, nota: def.note || '' }));
    } else if (view === 'bolt') {
      await tap('Mouse0', 60);
      await gsleep(Number(opt('boltAt', 720)));
      await freeze(true);
      await shot(view);
      await freeze(false);
      await gsleep(1500);
    } else if (view === 'knife') {
      // --knifeAt admite varios instantes separados por comas: knife, knife2, knife3… (una puñalada por instante)
      const ats = String(opt('knifeAt', 120)).split(',').map(Number);
      for (let i = 0; i < ats.length; i++) {
        await tap('KeyV');
        await gsleep(ats[i]);
        await freeze(true);
        await shot(i ? view + (i + 1) : view);
        await freeze(false);
        await gsleep(1500);
      }
    } else if (view === 'frag') {
      await key('KeyG', true);
      await gsleep(Number(opt('fragAt', 900)));
      await freeze(true);
      await shot(view);
      await freeze(false);
      await key('KeyG', false);
      await sleep(1600);
    }
  }
  await freeze(false);
  await sleep(500);
  const stats = await page.evaluate(() => window.__BDB_STATS());
  console.log('[stats]', JSON.stringify(stats));

  if (perf) {
    // Coste del viewmodel: frame medio con el arma visible y oculta, alternando (la GPU es compartida y ruidosa).
    await place();
    await sleep(1500);
    const res = await page.evaluate(async () => {
      const ws = window.__BDB_WEAPONS;
      const eng = window.__BDB_ENGINE;
      const measure = (ms) => new Promise((resolve) => {
        let n = 0; const t0 = performance.now();
        const tick = () => { n++; const t = performance.now(); if (t - t0 >= ms) resolve((t - t0) / n); else requestAnimationFrame(tick); };
        requestAnimationFrame(tick);
      });
      const on = [], off = [];
      const vmScene = eng.vmScene;
      const kids = [...vmScene.children];
      for (let i = 0; i < 6; i++) {
        ws.vm.root.visible = true; ws.vm.rig.visible = true;
        await measure(400);
        on.push(await measure(2500));
        ws.vm.rig.visible = false;
        await measure(400);
        off.push(await measure(2500));
      }
      ws.vm.rig.visible = true;
      void kids;
      const med = (a) => [...a].sort((x, y) => x - y)[Math.floor(a.length / 2)];
      return { onMs: on.map((x) => +x.toFixed(3)), offMs: off.map((x) => +x.toFixed(3)), medOn: +med(on).toFixed(3), medOff: +med(off).toFixed(3), delta: +(med(on) - med(off)).toFixed(3), stats: window.__BDB_STATS() };
    });
    console.log('[perf]', JSON.stringify(res));
  }
  if (opt('vmperf', false)) {
    // Coste AISLADO del viewmodel: N renders seguidos de vmScene en el destino MSAA del pase del arma, con el bucle
    // del juego parado y sincronizando con la GPU al final; se resta lo mismo con el arma oculta (limpiar +
    // resolver MSAA). El mínimo de varias tandas es la estimación sin contención (la GPU es compartida).
    await place();
    await sleep(1500);
    const res = await page.evaluate(async () => {
      const eng = window.__BDB_ENGINE, ws = window.__BDB_WEAPONS;
      const r = eng.renderer, rt = eng.pipeline.vmPass.renderTarget;
      r.setAnimationLoop(null);
      await new Promise((k) => setTimeout(k, 300));
      const sync = () => r.readRenderTargetPixelsAsync(rt, 0, 0, 1, 1);
      const batch = async (n) => {
        await sync();
        const t0 = performance.now();
        r.setRenderTarget(rt);
        for (let i = 0; i < n; i++) r.render(eng.vmScene, eng.vmCamera);
        r.setRenderTarget(null);
        await sync();
        return (performance.now() - t0) / n;
      };
      const on = [], off = [];
      let tris = 0;
      ws.vm.rig.traverse((o) => { if (o.isMesh && o.visible && o.geometry) { let v = true; for (let q = o; q; q = q.parent) if (!q.visible) v = false; if (v) tris += (o.geometry.index ? o.geometry.index.count : o.geometry.attributes.position.count) / 3; } });
      for (let i = 0; i < 12; i++) {
        ws.vm.rig.visible = true; await batch(8); on.push(await batch(60));
        ws.vm.rig.visible = false; await batch(8); off.push(await batch(60));
      }
      ws.vm.rig.visible = true;
      eng.renderer.setAnimationLoop(() => eng._loop());
      const srt = (a) => [...a].sort((x, y) => x - y);
      const med = (a) => srt(a)[Math.floor(a.length / 2)];
      const f = (x) => +x.toFixed(3);
      return { rt: [rt.width, rt.height, rt.samples], tris: Math.round(tris), minOn: f(srt(on)[0]), minOff: f(srt(off)[0]), medOn: f(med(on)), medOff: f(med(off)),
        deltaMin: f(srt(on)[0] - srt(off)[0]), deltaMed: f(med(on) - med(off)), quality: window.__BDB_STATS().quality };
    });
    console.log('[vmperf]', JSON.stringify(res));
  }
} catch (e) {
  console.log('[ingame_shots error]', e.message);
  process.exitCode = 1;
} finally {
  await browser.close();
}
console.log(`[errors] ${errors.length}`);
