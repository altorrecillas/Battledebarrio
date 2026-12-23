// Comprobación funcional del viewmodel DENTRO DEL JUEGO: que con los GLB publicados siguen funcionando el disparo,
// apuntar, la recarga táctica y en vacío, el cambio de arma, el cuchillo, la granada, la inspección y la carrera,
// y que las piezas animables (Mag, Bolt, Pump, ChargingHandle, brazos…) se mueven de verdad.
//
//   node tools/blender/weapons/ingame_check.mjs [--base http://127.0.0.1:5180] [--weapon toro_ar] [--quality high]
//
// Una carga de página por arma principal (la secundaria BRAVO-45 se prueba en la misma carga). Imprime una línea
// [check] por paso con ok/FALLO y, al final, [result] <arma> pasos fallidos y errores de consola.
import puppeteer from 'puppeteer-core';

const args = process.argv.slice(2);
const opt = (name, def) => {
  const i = args.indexOf('--' + name);
  if (i === -1) return def;
  const v = args[i + 1];
  return v === undefined || v.startsWith('--') ? true : v;
};
const base = opt('base', 'http://127.0.0.1:5180');
const weapon = opt('weapon', 'toro_ar');
const quality = opt('quality', 'high');
const W = 1280, H = 720;

const browser = await puppeteer.launch({
  executablePath: '/usr/bin/chromium',
  args: ['--headless=new', '--use-angle=gl', '--ignore-gpu-blocklist', '--enable-gpu', '--enable-webgl',
    '--disable-background-timer-throttling', '--disable-renderer-backgrounding', `--window-size=${W},${H}`],
  defaultViewport: { width: W, height: H, deviceScaleFactor: 1 },
  protocolTimeout: 600000,
});
const errors = [];
const fails = [];
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
try {
  const page = await browser.newPage();
  page.on('console', (m) => { if (m.type() === 'error') { errors.push(m.text()); console.log('[console.error]', m.text().slice(0, 400)); } });
  page.on('pageerror', (e) => { errors.push(e.message); console.log('[pageerror]', e.message); });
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
  await page.goto(`${base}/?dev=1&nobots=1&quality=${quality}&weapon=${weapon}&dynres=0`, { waitUntil: 'domcontentloaded', timeout: 180000 });
  await page.waitForFunction('window.__BDB_READY === true && !!window.__BDB_WEAPONS && window.__BDB_WEAPONS.ready', { timeout: 300000, polling: 250 });
  await sleep(2500);

  // registrador por fotograma: desplazamiento máximo de cada pieza respecto a su reposo, estados y visibilidad
  await page.evaluate(() => {
    const ws = window.__BDB_WEAPONS;
    const RELOADS = ['reload', 'sgStart', 'sgShell', 'sgEnd', 'boltmag'];
    const c = (window.__chk = { kinds: {}, maxAds: 0, moved: {}, boltFist: 0, events: {}, frames: 0, rigMove: 0, rigRest: null, rl0: null, rl1: null });
    for (const ev of ['weapon:fire', 'weapon:reload', 'weapon:cycle', 'weapon:switch', 'weapon:knife', 'weapon:grenade']) {
      ws.bus.on(ev, () => { c.events[ev] = (c.events[ev] || 0) + 1; });
    }
    const tick = () => {
      const m = ws.vm.model;
      c.frames++;
      if (m && m.rest) {
        for (const [k, r] of m.rest) {
          const n = m.nodes[k];
          if (!n) continue;
          const e = c.moved[k] || (c.moved[k] = { d: 0, a: 0 });
          e.d = Math.max(e.d, n.position.distanceTo(r.pos));
          e.a = Math.max(e.a, n.quaternion.angleTo(r.quat));
        }
        if (m.nodes.Arm_R_Bolt && m.nodes.Arm_R_Bolt.visible) c.boltFist++;
      }
      if (!c.rigRest) c.rigRest = ws.vm.rig.position.clone();
      c.rigMove = Math.max(c.rigMove, ws.vm.rig.position.distanceTo(c.rigRest));
      if (ws.action) c.kinds[ws.action.kind] = (c.kinds[ws.action.kind] || 0) + 1;
      // duración de la recarga en tiempo de juego: del inicio de la acción a su último fotograma
      const el = window.__BDB_ENGINE.time.elapsed;
      if (ws.action && RELOADS.includes(ws.action.kind)) {
        if (c.rl0 === null) c.rl0 = el - ws.action.t;
        c.rl1 = el;
      }
      c.maxAds = Math.max(c.maxAds, ws.ads);
      requestAnimationFrame(tick);
    };
    requestAnimationFrame(tick);
  });
  const key = (code, on) => page.evaluate((c, o) => window.__BDB_WEAPONS.input.simulate(c, o), code, on);
  const tap = async (code, ms = 80) => { await key(code, true); await sleep(ms); await key(code, false); };
  const gsleep = async (ms) => {
    const t0 = await page.evaluate(() => window.__BDB_ENGINE.time.elapsed);
    const lim = Date.now() + Math.max(8000, ms * 12);
    while (Date.now() < lim) {
      const t = await page.evaluate(() => window.__BDB_ENGINE.time.elapsed);
      if ((t - t0) * 1000 >= ms) return;
      await sleep(15);
    }
  };
  // espera a que no haya acción en curso (en tiempo de juego, con tope)
  const idle = async (maxMs = 9000) => {
    const t0 = await page.evaluate(() => window.__BDB_ENGINE.time.elapsed);
    const lim = Date.now() + 90000;
    while (Date.now() < lim) {
      const s = await page.evaluate(() => ({ t: window.__BDB_ENGINE.time.elapsed, a: window.__BDB_WEAPONS.action ? window.__BDB_WEAPONS.action.kind : null }));
      if (!s.a) return true;
      if ((s.t - t0) * 1000 > maxMs) return false;
      await sleep(25);
    }
    return false;
  };
  const snap = () => page.evaluate(() => {
    const ws = window.__BDB_WEAPONS, c = window.__chk;
    const out = {
      id: ws.def.id, cur: ws.current, ammo: ws.slot.ammo, mag: ws.def.magSize, nades: ws.grenadeCount, ads: +ws.ads.toFixed(3),
      kinds: { ...c.kinds }, maxAds: +c.maxAds.toFixed(3), events: { ...c.events }, boltFist: c.boltFist, rigMove: +c.rigMove.toFixed(4),
      moved: Object.fromEntries(Object.entries(c.moved).map(([k, v]) => [k, [+(v.d * 1000).toFixed(1), +(v.a * 180 / Math.PI).toFixed(1)]])),
      vmId: ws.vm.def ? ws.vm.def.id : null,
      reloadS: c.rl0 === null ? null : +(c.rl1 - c.rl0).toFixed(2),
    };
    c.kinds = {}; c.maxAds = 0; c.moved = {}; c.boltFist = 0; c.events = {}; c.rigMove = 0; c.rigRest = ws.vm.rig.position.clone();
    c.rl0 = c.rl1 = null;
    return out;
  });
  const check = (name, ok, detail) => {
    console.log(`[check] ${weapon} ${name}: ${ok ? 'ok' : 'FALLO'} ${detail}`);
    if (!ok) fails.push(name);
  };
  const movedMm = (s, k) => (s.moved[k] ? s.moved[k][0] : 0);
  const movedDeg = (s, k) => (s.moved[k] ? s.moved[k][1] : 0);
  const partMoved = (s, k) => movedMm(s, k) > 2 || movedDeg(s, k) > 2;

  await idle();
  await gsleep(600);
  // tiempos de recarga de la definición (WeaponDefs.js) para comparar con lo medido
  const defTimes = (id) => page.evaluate((id) => {
    const ws = window.__BDB_WEAPONS;
    const d = Object.values(ws.slots).map((s) => s && s.def).find((x) => x && x.id === id);
    if (!d) return null;
    const r = d.reload;
    if (r.style === 'shells') return { tactical1: +(r.start + r.perShell + r.end).toFixed(2), emptyFull: +(r.start + r.perShell * d.magSize + r.end + (r.endPump ?? 0)).toFixed(2), perShell: r.perShell };
    return { tactical: r.tactical.time, empty: r.empty.time };
  }, id);
  const dt = await defTimes(weapon);
  const dtp = await defTimes('bravo_pistol');
  let s0 = await snap();
  check('arma activa', s0.id === weapon && s0.vmId === weapon, `id=${s0.id} vm=${s0.vmId} munición=${s0.ammo}/${s0.mag}`);

  // 1) disparo (y ciclo de cerrojo / corredera si lo hay)
  await tap('Mouse0', 60);
  await gsleep(250);
  await idle(4000);
  let s = await snap();
  // (un toque de ratón puede soltar dos o tres disparos en las automáticas: se pide al menos uno)
  check('disparo', s.ammo < s0.ammo && (s.events['weapon:fire'] || 0) >= 1, `munición ${s0.ammo}→${s.ammo}, fire=${s.events['weapon:fire'] || 0}`);
  if (weapon === 'halcon_sr') {
    check('cerrojo tras el disparo', (s.kinds.bolt || 0) > 3 && partMoved(s, 'Bolt') && s.boltFist > 3, `fotogramas bolt=${s.kinds.bolt || 0}, Bolt ${movedMm(s, 'Bolt')} mm/${movedDeg(s, 'Bolt')}°, puño Arm_R_Bolt visible ${s.boltFist} fotogramas`);
  } else if (weapon === 'trueno_sg') {
    check('corredera tras el disparo', (s.kinds.pump || 0) > 3 && partMoved(s, 'Pump'), `fotogramas pump=${s.kinds.pump || 0}, Pump ${movedMm(s, 'Pump')} mm`);
  }
  // (fusil y subfusil no mueven el cierre al disparar: Viewmodel.js solo anima la corredera de la pistola)

  // 2) apuntar
  await key('Mouse2', true);
  await gsleep(1300);
  s = await snap();
  await key('Mouse2', false);
  await gsleep(900);
  const sOff = await snap();
  check('apuntar', s.ads > 0.98 && sOff.ads < 0.05, `ads=${s.ads} al mantener, ${sOff.ads} al soltar`);

  // 3) recarga táctica
  const before = await snap();
  await tap('KeyR');
  await gsleep(300);
  const okT = await idle(12000);
  s = await snap();
  const reloadKinds = Object.keys(s.kinds).join(',');
  const magOrShell = weapon === 'trueno_sg' ? (partMoved(s, 'Shell') || partMoved(s, 'Arm_L')) : partMoved(s, 'Mag');
  check('recarga táctica', okT && s.ammo >= s.mag && magOrShell && partMoved(s, 'Arm_L'),
    `munición ${before.ammo}→${s.ammo}/${s.mag}, estados=${reloadKinds}, Mag ${movedMm(s, 'Mag')} mm, Arm_L ${movedMm(s, 'Arm_L')} mm`);
  console.log(`[reload] ${weapon} táctica: medida ${s.reloadS} s (${before.mag - before.ammo > 0 ? before.mag - before.ammo : 1} cartucho(s) repuestos); definición ${JSON.stringify(dt)}`);

  // 4) recarga en vacío
  await page.evaluate(() => { window.__BDB_WEAPONS.slot.ammo = 0; });
  await sleep(200);
  await tap('KeyR');
  await gsleep(300);
  const okE = await idle(14000);
  s = await snap();
  const boltish = partMoved(s, 'Bolt') || partMoved(s, 'ChargingHandle') || partMoved(s, 'Pump') || partMoved(s, 'Slide');
  console.log(`[reload] ${weapon} en vacío: medida ${s.reloadS} s; definición ${JSON.stringify(dt)}`);
  check('recarga en vacío', okE && s.ammo >= s.mag && boltish,
    `munición 0→${s.ammo}/${s.mag}, estados=${Object.keys(s.kinds).join(',')}, Bolt ${movedMm(s, 'Bolt')} mm/${movedDeg(s, 'Bolt')}°, ChargingHandle ${movedMm(s, 'ChargingHandle')} mm, Pump ${movedMm(s, 'Pump')} mm`);

  // 5) inspección
  await tap('KeyI');
  await gsleep(1500);
  s = await snap();
  check('inspección', (s.kinds.inspect || 0) > 3 && s.rigMove > 0.02, `fotogramas inspect=${s.kinds.inspect || 0}, el arma se desplaza ${(s.rigMove * 1000).toFixed(0)} mm`);
  await tap('Mouse2', 120);
  await gsleep(1200);
  await idle(6000);
  await snap();

  // 6) carrera
  await key('KeyW', true); await key('ShiftLeft', true);
  await gsleep(1100);
  s = await snap();
  await key('KeyW', false); await key('ShiftLeft', false);
  await gsleep(900);
  check('carrera', s.rigMove > 0.02, `el arma se desplaza ${(s.rigMove * 1000).toFixed(0)} mm`);
  await snap();

  // 7) cuchillo
  await tap('KeyV');
  await gsleep(200);
  const k1 = await page.evaluate(() => ({ kind: window.__BDB_WEAPONS.action ? window.__BDB_WEAPONS.action.kind : null, vis: window.__BDB_WEAPONS.vm.knifeRig ? window.__BDB_WEAPONS.vm.knifeRig.visible : null }));
  await idle(4000);
  await gsleep(500);
  s = await snap();
  check('cuchillo', (s.kinds.knife || 0) > 3 && k1.vis === true, `fotogramas knife=${s.kinds.knife || 0}, modelo del cuchillo visible=${k1.vis}`);

  // 8) granada
  const n0 = s.nades;
  await key('KeyG', true);
  await gsleep(900);
  const g1 = await page.evaluate(() => ({ kind: window.__BDB_WEAPONS.action ? window.__BDB_WEAPONS.action.kind : null, vis: window.__BDB_WEAPONS.vm.nadeRig ? window.__BDB_WEAPONS.vm.nadeRig.visible : null }));
  await key('KeyG', false);
  await gsleep(400);
  await idle(5000);
  await gsleep(600);
  s = await snap();
  check('granada', s.nades === n0 - 1 && g1.vis === true, `granadas ${n0}→${s.nades}, estados=${Object.keys(s.kinds).join(',')}, modelo de la granada visible=${g1.vis}`);

  // 9) cambio a la secundaria y vuelta; la pistola dispara y recarga
  await tap('Digit2');
  await gsleep(1500);
  await idle(4000);
  s = await snap();
  check('cambio a secundaria', s.cur === 'secondary' && s.vmId === 'bravo_pistol', `actual=${s.cur}, vm=${s.vmId}`);
  const p0 = s.ammo;
  await tap('Mouse0', 60);
  await gsleep(400);
  s = await snap();
  check('pistola: disparo', s.ammo === p0 - 1 && partMoved(s, 'Bolt'), `munición ${p0}→${s.ammo}, corredera ${movedMm(s, 'Bolt')} mm`);
  await tap('KeyR');
  await gsleep(300);
  const okP = await idle(9000);
  s = await snap();
  check('pistola: recarga', okP && s.ammo >= s.mag && partMoved(s, 'Mag'), `munición →${s.ammo}/${s.mag}, Mag ${movedMm(s, 'Mag')} mm`);
  console.log(`[reload] bravo_pistol táctica: medida ${s.reloadS} s; definición ${JSON.stringify(dtp)}`);
  if (weapon === 'toro_ar') {
    await page.evaluate(() => { window.__BDB_WEAPONS.slot.ammo = 0; });
    await sleep(200);
    await tap('KeyR');
    await gsleep(300);
    await idle(9000);
    s = await snap();
    console.log(`[reload] bravo_pistol en vacío: medida ${s.reloadS} s; definición ${JSON.stringify(dtp)}`);
  }
  await tap('Digit1');
  await gsleep(1500);
  await idle(4000);
  s = await snap();
  check('vuelta a la principal', s.cur === 'primary' && s.vmId === weapon, `actual=${s.cur}, vm=${s.vmId}`);
  console.log('[stats]', JSON.stringify(await page.evaluate(() => window.__BDB_ENGINE.stats())));
} catch (e) {
  fails.push('excepción: ' + e.message);
  console.log('[exception]', e.message);
} finally {
  console.log(`[result] ${weapon} fallos=${fails.length}${fails.length ? ' (' + fails.join('; ') + ')' : ''} errores_consola=${errors.length}`);
  await browser.close();
}
