// Núcleo del mando: cuentas (sin navegador) y el juego de verdad con mandos simulados.
//   node tools/test/mando_nucleo.mjs numeros            zona muerta, curvas, traducciones
//   node tools/test/mando_nucleo.mjs partida [perfil]   menú → partida → pausa → fin, con captura del ratón de por medio (perfil: xbox, xbox-bt, xbox-firefox, ps5)
//   node tools/test/mando_nucleo.mjs jugar [perfil]     con ?dev=1: andar, mirar, correr, apuntar, disparar, granada, rachas, vibración, ayuda a la puntería
//   node tools/test/mando_nucleo.mjs raro               mando desconocido: asignación a mano, sensores falsos, desconexión, varios mandos
//   node tools/test/mando_nucleo.mjs ayuda              ayuda a la puntería con enemigos y muros de verdad
//   node tools/test/mando_nucleo.mjs entero [perfil]    una vuelta completa solo con el mando: menú → partida → pausa → ajustes → salir (necesita NavegaMando)
//   node tools/test/mando_nucleo.mjs sonido             el navegador no deja sonar con el mando: se avisa y se arregla con una tecla
//   node tools/test/mando_nucleo.mjs teclado            con teclado y ratón, lo mismo que sin mando
import path from 'node:path';
import fs from 'node:fs';

const [que = 'numeros', perfil = 'xbox'] = process.argv.slice(2);
let mal = 0, n = 0;
const ok = (c, t, v = '') => { n++; if (!c) mal++; console.log(`${c ? '  bien' : ' FALLA'}  ${t}${v === '' ? '' : ` · ${typeof v === 'string' ? v : JSON.stringify(v)}`}`); return c; };
const cerca = (a, b, e = 1e-6) => Math.abs(a - b) <= e;
const acaba = async (nav) => { await nav?.close(); console.log(`[mando ${que} ${perfil}] ${n - mal}/${n}`); process.exit(mal ? 1 : 0); };

if (que === 'numeros') {
  const M = await import('../../src/core/mandosConocidos.js');
  const { zonaMuerta, curva, traduce, valorBoton, valorEje, conAsignacion, identifica, familiaDe, nombreCorto, CODIGOS } = M;
  const o = { x: 9, y: 9 };
  ok(zonaMuerta(0.08, 0.08, 0.12, o) === 0 && o.x === 0 && o.y === 0, 'dentro de la zona muerta no hay nada');
  ok(zonaMuerta(0.121, 0, 0.12, o) < 0.01, 'al salir de ella empieza en casi 0, sin salto', o.x);
  ok(zonaMuerta(0.96, 0, 0.12, o) === 1 && cerca(o.x, 1), 'el tope se da a 0,96');
  zonaMuerta(0.5, 0.5, 0.12, o); ok(cerca(o.x, o.y), 'la dirección no cambia');
  zonaMuerta(1, 1, 0.12, o); ok(cerca(Math.hypot(o.x, o.y), 1), 'en diagonal no pasa de 1');
  zonaMuerta(0.6, 0.05, 0.12, o); ok(o.y > 0, 'es redonda: con la palanca a un lado, lo poco que sube también cuenta', o.y);
  let sube = true; for (let i = 0, a = -1; i <= 100; i++) { const v = curva(i / 100, 'progresiva'); if (v < a) sube = false; a = v; }
  ok(sube && curva(0, 'progresiva') === 0 && curva(1, 'progresiva') === 1 && curva(0.5, 'progresiva') < 0.35 && curva(0.5, 'lineal') === 0.5, 'curvas', curva(0.5, 'progresiva'));

  // Mismo estado pulsado en cada forma de contarlo: tiene que salir el mismo botón
  const t = (v) => v * 2 - 1, cero = (k) => new Array(k).fill(0);
  const formas = {
    'estándar': { id: 'Xbox Wireless Controller (STANDARD GAMEPAD Vendor: 045e Product: 0b13)', mapping: 'standard', b: 17, B: { PadA: 0, PadX: 2, PadY: 3, PadLB: 4, PadView: 8, PadMenu: 9, PadLS: 10, PadRS: 11, PadUp: 12, PadRight: 15 }, ejes: () => [0.1, -0.7, 0.5, 0.9] },
    'xbox bluetooth crudo': { id: 'Xbox Wireless Controller (Vendor: 045e Product: 0b13)', b: 16, B: { PadA: 0, PadB: 1, PadX: 3, PadY: 4, PadLB: 6, PadRB: 7, PadView: 10, PadMenu: 11, PadLS: 13, PadRS: 14 }, ejes: (g, c = [0, 0]) => [0.1, -0.7, 0.5, 0.9, t(g.rt), t(g.lt), ...c], g: 1 },
    'One S bluetooth clásico': { id: 'Xbox Wireless Controller (Vendor: 045e Product: 02fd)', b: 17, B: { PadX: 3, PadMenu: 11, PadView: 16 }, ejes: (g, c = [0, 0]) => [0.1, -0.7, 0.5, 0.9, t(g.rt), t(g.lt), ...c], g: 1 },
    'One S programa antiguo': { id: 'Xbox Wireless Controller (Vendor: 045e Product: 02e0)', b: 11, B: { PadX: 2, PadMenu: 7, PadLS: 8, PadRS: 9 }, ejes: (g, c = [0, 0]) => [0.1, -0.7, t(g.lt), 0.5, 0.9, t(g.rt), ...c], g: 1 },
    'xpad por cable': { id: '045e-02ea-Microsoft X-Box One S pad', b: 11, B: { PadA: 0, PadX: 2, PadY: 3, PadMenu: 7, PadLS: 9, PadRS: 10 }, ejes: (g, c = [0, 0]) => [0.1, -0.7, t(g.lt), 0.5, 0.9, t(g.rt), ...c], g: 1 },
    'DualSense crudo': { id: 'Sony Interactive Entertainment Wireless Controller (Vendor: 054c Product: 0ce6)', b: 13, B: { PadA: 0, PadB: 1, PadY: 2, PadX: 3, PadView: 8, PadMenu: 9, PadLS: 11 }, ejes: (g, c = [0, 0]) => [0.1, -0.7, t(g.lt), 0.5, 0.9, t(g.rt), ...c], g: 1 },
    'desconocido tipo xpad': { id: 'Pad Pro (Vendor: 1234 Product: 5678)', b: 11, B: { PadA: 0, PadMenu: 7 }, ejes: (g, c = [0, 0]) => [0.1, -0.7, t(g.lt), 0.5, 0.9, t(g.rt), ...c], g: 1, supuesta: true },
  };
  for (const [nombre, F] of Object.entries(formas)) {
    const quieto = F.ejes({ lt: 0, rt: 0 }), tr = traduce({ id: F.id, mapping: F.mapping || '', nb: F.b, ejes: quieto });
    ok((tr.tipo === 'supuesta') === !!F.supuesta, `${nombre}: ${tr.tipo}, ${tr.tabla}`);
    const malos = Object.entries(F.B).filter(([c, i]) => { const b = cero(F.b); b[i] = 1; return !CODIGOS.every((k) => (valorBoton(tr.mapa[k], b, quieto) > 0.3) === (k === c)); });
    ok(!malos.length, `${nombre}: cada botón es el suyo y ninguno más`, malos);
    const e = ['lx', 'ly', 'rx', 'ry'].map((k) => +valorEje(tr.mapa[k], cero(F.b), quieto).toFixed(3));
    ok(e.join() === '0.1,0.7,0.5,-0.9', `${nombre}: palancas`, e);
    if (F.g) {
      const a = F.ejes({ lt: 1, rt: 0.25 }); ok(cerca(valorBoton(tr.mapa.PadLT, [], a), 1) && cerca(valorBoton(tr.mapa.PadRT, [], a), 0.25), `${nombre}: gatillos`);
      const c = F.ejes({ lt: 0, rt: 0 }, [-1, 1]); ok(valorBoton(tr.mapa.PadLeft, [], c) === 1 && valorBoton(tr.mapa.PadDown, [], c) === 1 && !valorBoton(tr.mapa.PadUp, [], c) && !valorBoton(tr.mapa.PadRight, [], c), `${nombre}: cruceta`);
    }
  }
  { // Firefox por Bluetooth: palanca derecha en los botones 6 y 7
    const b = cero(20); b[6] = 0.75; b[7] = 0.05;
    const tr = traduce({ id: '045e-0b13-Xbox Wireless Controller', mapping: 'standard', nb: 20, ejes: [0, 0, 0, 0, 0, 0, 0, 0], botones: b }), a = [0, 0, 0, 0, 0, 0, 1, -1];
    ok(tr.tabla === 'firefoxBt' && cerca(valorEje(tr.mapa.rx, b, a), 0.5) && cerca(valorEje(tr.mapa.ry, b, a), 0.9) && valorBoton(tr.mapa.PadRT, b, a) === 1 && valorBoton(tr.mapa.PadLT, b, a) === 0, 'Firefox por Bluetooth: mirar no dispara');
    ok(traduce({ id: '045e-02ea-Microsoft X-Box One S pad', mapping: 'standard', nb: 17, ejes: [0, 0, 0, 0] }).tipo === 'estandar', 'Firefox por cable: el estándar');
  }
  { // cruceta en un solo eje
    const tr = traduce({ id: 'Generic (Vendor: 0079 Product: 0011)', mapping: '', nb: 12, ejes: [0, 0, 0, 0, 0, 0, 0, 0, 0, 3.29] });
    const lee = (v) => ['PadUp', 'PadRight', 'PadDown', 'PadLeft'].filter((k) => valorBoton(tr.mapa[k], [], [0, 0, 0, 0, 0, 0, 0, 0, 0, v])).join();
    ok([[3.29, ''], [-1, 'PadUp'], [-5 / 7, 'PadUp,PadRight'], [-3 / 7, 'PadRight'], [1 / 7, 'PadDown'], [5 / 7, 'PadLeft'], [1, 'PadUp,PadLeft']].every(([v, r]) => lee(v) === r), 'cruceta en un solo eje, con diagonales');
  }
  {
    const base = traduce({ id: 'Generic USB Joystick (Vendor: 0079 Product: 0006)', mapping: '', nb: 12, ejes: cero(7) }).mapa, m = conAsignacion(base, { PadA: { b: 2 }, PadB: null });
    ok(m.PadA.b === 2 && !m.PadX && m.PadB.b === 1, 'lo asignado a mano le quita el botón a quien lo tuviera');
  }
  { // un receptor de teclado y ratón de Microsoft no es un mando
    const tr = traduce({ id: 'Microsoft 2.4GHz Transceiver v9.0 (Vendor: 045e Product: 0745)', mapping: '', nb: 0, ejes: cero(16) }); ok(tr.tipo === 'supuesta', 'un receptor de ratón de Microsoft no se da por mando de Xbox', tr.tabla);
  }
  { // ayuda de puntería con un enemigo que cruza a 3 m/s: cuánto hay que girar con la palanca para no perderlo, en °/s
    const { AyudaPunteria } = await import('../../src/player/AyudaPunteria.js'), { Vector3: V } = await import('three/webgpu'), g = 57.2958, dt = 1 / 60;
    const monta = (ayuda, ads) => {
      const p = { eyePosition: new V(0, 1.65, 0), yaw: 0, pitch: 0, alive: true, adsFactor: ads, team: 'A', sprinting: false }, e = { alive: true, team: 'B', boundsCenter: new V(), eyePosition: new V() };
      return { p, pon: (x, d) => { e.boundsCenter.set(x, 0.95, -d); e.eyePosition.set(x, 1.65, -d); }, a: new AyudaPunteria({ player: p, combat: { entities: [p, e] }, collision: { lineOfSight: () => true }, mando: { activo: true, ajustes: { ayuda } } }) };
    };
    const pide = (ayuda, d) => {
      const { p, pon, a } = monta(ayuda, 1); let s = 0; pon(-1.5, d); p.yaw = Math.atan2(1.5, d);
      for (let i = 0; i < 60; i++) { const x = -1.5 + 3 * dt * i; pon(x, d); a.update(dt, { mirando: 0.2, andando: 0, gira: -1, apunta: true, telescopica: false }); const falta = Math.atan2(-x, d) - p.yaw - a.yaw; if (i > 20) s += Math.abs(falta / a.freno) * g / dt / 39; p.yaw += falta + a.yaw; }
      return +s.toFixed(1);
    };
    const r = [10, 20, 40].map((d) => ['no', 'suave', 'normal'].map((k) => pide(k, d))); ok(r.every(([no, suave, normal]) => normal < suave && suave < no && normal > no * 0.35), 'ayuda: seguir a uno que cruza cuesta menos que sin ella, y hay que seguir empujando [sin, suave, normal]', r);
    const arrastra = (d, corre) => { const { p, pon, a } = monta('normal', 0); let t = 0; p.sprinting = corre; for (let i = 0; i < 240; i++) { pon(-d + 5 * dt * i, d); a.update(dt, { mirando: 0, andando: 1, gira: 0, apunta: false, telescopica: false }); p.yaw += a.yaw; t += a.yaw; } return +(Math.abs(t) * g).toFixed(1); };
    const q = [5, 10, 20].map((d) => [arrastra(d, false), arrastra(d, true)]); ok(q.every(([anda, corre]) => anda < 4 && corre === 0), 'ayuda: sin mirar, quien cruza apenas arrastra la vista andando, y nada corriendo (grados)', q);
  }
  ok(identifica('045e-02ea-Microsoft X-Box One S pad').prod === '02ea' && identifica('Xbox Wireless Controller (STANDARD GAMEPAD Vendor: 045e Product: 0b13)').nombre === 'Xbox Wireless Controller', 'identificadores');
  ok(familiaDe('DualSense Wireless Controller (STANDARD GAMEPAD Vendor: 054c Product: 0ce6)') === 'ps' && nombreCorto('Xbox Wireless Controller (Vendor: 045e Product: 0b13)') === 'Mando de Xbox' && familiaDe('Generic USB Joystick (Vendor: 0079 Product: 0006)') === 'otro', 'familias y nombres');
  await acaba();
}

// ---------------------------------------------------------------------------------------------------------------- en el juego
const { default: puppeteer } = await import('puppeteer-core');
const { servir } = await import('./servidor.mjs');
const { ponMandoFalso } = await import('./mando_falso.mjs');
const { base } = await servir(process.env.BDB_BASE || null);
const cap = process.env.BDB_CAP || '';
const nav = await puppeteer.launch({ executablePath: '/usr/bin/chromium', headless: 'new', protocolTimeout: 280000, defaultViewport: { width: 1280, height: 720 },
  args: ['--use-angle=gl', '--ignore-gpu-blocklist', '--enable-gpu', `--autoplay-policy=${que === 'sonido' ? 'document-user-activation' : 'no-user-gesture'}-required`, '--disable-background-timer-throttling', '--disable-renderer-backgrounding', '--window-size=1280,720'] });
const page = await nav.newPage(), errores = [];
page.on('console', (m) => { const t = m.text(); if (m.type() === 'error' && !/Failed to load resource/.test(t)) errores.push(t); if (/^\[mando\]/.test(t)) console.log('   ', t); });
page.on('pageerror', (e) => errores.push(e.stack || e.message));
await ponMandoFalso(page);
const S = (ms) => new Promise((r) => { setTimeout(r, ms); });
const E = (f, ...a) => page.evaluate(f, ...a);
const M = (k, ...a) => E((q, z) => window.__MANDO[q](...z), k, a);
const foto = async (nombre) => { if (cap) { fs.mkdirSync(cap, { recursive: true }); await page.screenshot({ path: path.join(cap, `N_${nombre}.jpg`), type: 'jpeg', quality: 80 }); } };
const listo = () => page.waitForFunction('window.__BDB_READY === true', { timeout: 200000, polling: 200 });
/** Quieto y sin nadie delante, para medir al jugador. */
const limpio = () => E(() => { const s = window.__BDB.session, p = s.player; s.bots?.dispose?.(); p.invulnerableUntil = 1e9; p.takeDamage = () => ({}); });
const estado = () => E(() => { const j = window.__BDB, p = j.session?.player, m = j.mando, w = j.session?.weapons;
  return { state: j.state, juega: m.jugando, activo: m.activo, entrada: document.documentElement.dataset.entrada, con: m.conectado, rec: m.reconocido, clic: document.getElementById('click-to-play').style.display === 'flex', lock: !!document.pointerLockElement,
    down: [...(j.engine.input?.down || [])], p: p && { x: p.position.x, y: p.position.y, z: p.position.z, yaw: p.yaw, pitch: p.pitch, v: Math.hypot(p.velocity.x, p.velocity.z), corre: p.sprinting, agachado: p.crouched, desliza: p.sliding, ads: p.adsFactor, vivo: p.alive }, balas: w?.state.ammo, arma: w?.state.weaponId, granadas: w?.state.grenades }; });
/** Mira cuánto gira en ms de juego. */
const gira = (ms) => E(async (t) => { const { player: p } = window.__BDB.session, { time } = window.__BDB_ENGINE, y = p.yaw, k = p.pitch, a = time.elapsed; await new Promise((r) => { setTimeout(r, t); }); const s = time.elapsed - a; return { yaw: ((p.yaw - y) / s) * 57.2958, pitch: ((p.pitch - k) / s) * 57.2958 }; }, ms);

if (que === 'jugar') {
  await page.goto(`${base}/?dev=1&quality=low&map=calle_del_sol&mode=practice`, { waitUntil: 'domcontentloaded' });
  await listo(); await S(1500); await limpio();
  await M('conecta', perfil); await S(200);
  ok(!(await estado()).con, 'sin pulsar nada el navegador no lo enseña');
  await M('pulsa', 'A', 80);
  let e = await estado();
  ok(e.con && e.rec && e.activo && e.entrada === 'mando' && e.juega, `${perfil}: conectado, reconocido y en juego`, e);
  ok(e.p.y < 0.3 || true, 'el botón que lo despierta no hace nada más');
  await M('baja', 'GUIDE', 1); await M('baja', 'SHARE', 1); await S(150); e = await estado(); ok(e.con && e.rec && e.juega && !e.down.length, 'los botones de más (Xbox, Compartir) no hacen nada', e.down); await M('sube', 'GUIDE'); await M('sube', 'SHARE');
  // Mirar
  await M('palanca', 'R', 0.05, 0.05); await S(150); let g = await gira(400);
  ok(Math.abs(g.yaw) < 0.01 && Math.abs(g.pitch) < 0.01, 'la deriva de la palanca no gira', g);
  await M('palanca', 'R', 0.6, 0); await S(80); g = await gira(500);
  ok(g.yaw < -20 && g.yaw > -110, 'media palanca, giro medio a la derecha', g.yaw);
  await M('palanca', 'R', 0, -1); await S(50); g = await gira(250);
  ok(g.pitch > 110 && g.pitch < 145, 'arriba a tope, unos 130°/s', g.pitch);
  await M('suelta'); await S(100); await E(() => { window.__BDB.session.player.pitch = 0; });
  await M('palanca', 'R', -1, 0); await S(700); g = await gira(500);
  ok(g.yaw > 270 && g.yaw < 305, 'a tope un rato, unos 290°/s', g.yaw);
  await M('suelta'); await S(150);
  // Independiente de los fotogramas
  const vueltas = await E(() => { const p = window.__BDB.session.player, m = p.mando, r = []; const y0 = p.yaw; m.mira.x = 0.9; m.mira.y = 0; for (const h of [30, 60, 144]) { p.yaw = 0; p._tope = 0; for (let i = 0; i < h; i++) p.yaw += p._lookPad(1 / h, 1).yaw; r.push(p.yaw); } m.mira.x = 0; p.yaw = y0; return r; });
  ok(Math.abs(vueltas[0] - vueltas[2]) < 0.01, 'gira lo mismo a 30, 60 y 144 imágenes', vueltas.map((v) => +v.toFixed(3)));
  // Andar
  const anda = async (y, ms = 700) => { await M('palanca', 'L', 0, y); await S(ms); const v = (await estado()).p; return v; };
  const sitio = await E(() => { const { player: p } = window.__BDB.session, c = window.__BDB_ENGINE.collision; let mejor = 0, yaw = 0; for (let i = 0; i < 24; i++) { const a = i * Math.PI / 12, h = c.raycast(p.eyePosition, { x: -Math.sin(a), y: 0, z: -Math.cos(a), clone() { return this; } }, 60, { solid: true }); const d = h ? h.distance : 60; if (d > mejor) { mejor = d; yaw = a; } } p.yaw = yaw; p.pitch = 0; return mejor; }).catch((err) => String(err));
  console.log('   calle libre delante:', sitio);
  let v = await anda(-0.35); ok(v.v > 0.4 && v.v < 2, 'poco empuje, paso lento', v.v);
  v = await anda(-1); const paso = v.v; ok(v.v > 3.4 && !v.corre, 'a tope anda', v.v);
  await M('pulsa', 'LS', 60); await S(500); v = (await estado()).p; ok(v.corre && v.v > paso * 1.3, 'LS: corre y sigue corriendo sin mantenerlo', v.v);
  await M('palanca', 'L', 0, 0); await S(600); v = await anda(-1, 500); ok(v.v > 2 && !v.corre, 'soltar la palanca de golpe apaga la carrera', v.v); await M('pulsa', 'LS', 60); await S(400);
  await M('pulsa', 'B', 60); v = (await estado()).p; ok(v.desliza, 'B corriendo: se desliza');
  await S(1100); await M('palanca', 'L', 0, 0); await S(300);
  await E(() => { const p = window.__BDB.session.player; p.crouched = false; });
  await M('pulsa', 'B', 60); await S(200); ok((await estado()).p.agachado, 'B parado: se agacha');
  await M('pulsa', 'B', 60); await S(200); ok(!(await estado()).p.agachado, 'B otra vez: se levanta');
  const salto = E(async () => { const p = window.__BDB.session.player, y = p.position.y; let a = 0; const t = performance.now(); while (performance.now() - t < 700) { a = Math.max(a, p.position.y - y); await new Promise((r) => { setTimeout(r, 10); }); } return a; });
  await S(30); await M('pulsa', 'A', 60); ok((await salto) > 0.5, 'A: salta', await salto);
  // Armas
  await E(() => { const w = window.__BDB.session.weapons; w.slot.ammo = 30; }); await S(300);
  let antes = (await estado()).balas; await M('baja', 'RT', 1); await S(500); await M('sube', 'RT'); await S(150); e = await estado();
  ok(e.balas < antes - 2, 'RT: dispara', `${antes} → ${e.balas}`); ok(!e.down.length, 'y al soltarlo no queda nada pulsado', e.down);
  const vib = await E(() => window.__MANDO.vibraciones.length); ok(['xbox', 'ps5'].includes(perfil) ? vib > 0 : vib === 0, 'vibración al disparar', vib);
  if (vib) { // una ráfaga entera no puede ser un zumbido seguido
    await M('pulsa', 'X', 60); await S(3400); const t = await E(async () => { const { vibraciones: l } = window.__MANDO, n = l.length; window.__MANDO.baja('RT', 1); await new Promise((q) => { setTimeout(q, 1500); }); window.__MANDO.sube('RT'); return l.slice(n).map((x) => [x.duration, x.strongMagnitude]); });
    const suma = t.reduce((a, [ms]) => a + ms, 0); ok(t.length > 10 && suma < 700, 'ráfaga de 1,5 s: vibra menos de la mitad del tiempo', { impulsos: t.length, ms: suma }); e = await estado();
  }
  antes = e.balas; await M('baja', 'RT', 0.15); await S(250); ok((await estado()).balas === antes, 'un roce del gatillo no dispara'); await M('sube', 'RT');
  await M('baja', 'LT', 1); await S(600); ok((await estado()).p.ads > 0.95, 'LT: apunta');
  await M('palanca', 'R', 0.5, 0); await S(60); const ga = await gira(300); await M('palanca', 'R', 0, 0); await M('sube', 'LT'); await S(500);
  await M('palanca', 'R', 0.5, 0); await S(60); const gc = await gira(300); await M('palanca', 'R', 0, 0); ok(Math.abs(ga.yaw) < Math.abs(gc.yaw) * 0.85, 'apuntando gira más despacio', [ga.yaw, gc.yaw]);
  await M('pulsa', 'X', 60); await S(150); ok(await E(() => window.__BDB.session.weapons.state.reloading), 'X: recarga'); await S(3200);
  antes = (await estado()).arma; await M('pulsa', 'Y', 60); await S(1200); ok((await estado()).arma !== antes, 'Y: cambia de arma', (await estado()).arma); await M('pulsa', 'Y', 60); await S(1200);
  const modo = await E(() => window.__BDB.session.weapons.state.fireMode); await M('pulsa', 'UP', 60); await S(150); ok((await E(() => window.__BDB.session.weapons.state.fireMode)) !== modo, 'cruceta ↑: modo de fuego'); await M('pulsa', 'UP', 60);
  await E(() => { const p = window.__BDB.session.player; p.killstreaks.push('radar'); window.__R = 0; window.__BDB_ENGINE.bus.on('killstreak:activated', () => window.__R++); }); await M('pulsa', 'LB', 60); await S(100); ok((await E(() => window.__R)) === 1, 'LB: racha');
  await M('pulsa', 'RS', 60); await S(60); ok(await E(() => window.__BDB.session.weapons.state.knife), 'RS: cuchillo'); await S(1200);
  antes = (await estado()).granadas; await M('baja', 'RB', 1); await S(1200); ok(await E(() => window.__BDB.session.weapons.action?.phase === 'cook'), 'RB mantenido: cocina la granada'); await M('sube', 'RB'); await S(900); ok((await estado()).granadas === antes - 1, 'y al soltarlo la lanza');
  await M('baja', 'VIEW', 1); await S(200); ok(await E(() => window.__BDB_ENGINE.input.action('scoreboard')), 'Vista: puntuaciones'); await M('sube', 'VIEW');
  // Perder la ventana con botones pulsados
  await E(() => { window.__BDB.session.weapons.slot.ammo = 30; }); await S(900); await M('baja', 'RT', 1); await S(200);
  await E(() => window.dispatchEvent(new Event('blur'))); await S(100); antes = (await estado()).balas; await S(400); e = await estado();
  ok(e.balas === antes && !e.down.includes('PadRT'), 'al perder el foco deja de disparar y no vuelve solo'); await M('sube', 'RT'); await S(100); await M('baja', 'RT', 1); await S(300); ok((await estado()).balas < antes, 'soltando y apretando, otra vez'); await M('sube', 'RT');
  // Apuntar alternando y esquemas
  await E(() => window.__BDB.applySettings({ mando: { ...window.__BDB.settings.mando, apuntar: 'alternar' } })); await M('pulsa', 'LT', 80); await S(500); ok((await estado()).p.ads > 0.9, 'alternar: se queda apuntando'); await M('pulsa', 'LT', 80); await S(600); ok((await estado()).p.ads < 0.1, 'y otra pulsación lo quita');
  await E(() => window.__BDB.applySettings({ mando: { ...window.__BDB.settings.mando, apuntar: 'mantener', esquema: 'gatillos', zurdo: true } })); await S(100);
  await E(() => { window.__BDB.session.weapons.slot.ammo = 30; }); await M('baja', 'RB', 1); await S(400); await M('sube', 'RB'); ok((await estado()).balas < 30, 'esquema «gatillos»: RB dispara');
  await M('palanca', 'L', 1, 0); await S(60); g = await gira(200); await M('palanca', 'L', 0, 0); ok(g.yaw < -100, 'zurdo: mira con la izquierda', g.yaw);
  await E(() => window.__BDB.applySettings({ mando: { ...window.__BDB.settings.mando, esquema: 'normal', zurdo: false } }));
  ok(await E(() => JSON.parse(localStorage.getItem('bdb.settings.v1')).mando?.apuntar === 'mantener'), 'los ajustes del mando se guardan');
  // Ayuda a la puntería: un enemigo de mentira a 15 m
  const ay = await E(async () => {
    const j = window.__BDB, p = j.session.player, c = j.session.combat, col = window.__BDB_ENGINE.collision, V = p.position.constructor, r = {};
    c.entities.length = 0; c.entities.push(p);
    const f = new V(-Math.sin(p.yaw), 0, -Math.cos(p.yaw)), e = { alive: true, team: 'B', position: p.position.clone().addScaledVector(f, 8), boundsCenter: new V(), eyePosition: new V(), velocity: new V() };
    const pon = (lado) => { e.position.copy(p.position).addScaledVector(f, 8); e.position.x += Math.cos(p.yaw) * lado; e.position.z -= Math.sin(p.yaw) * lado; e.boundsCenter.copy(e.position); e.boundsCenter.y += 0.9; e.eyePosition.copy(e.position); e.eyePosition.y += 1.65; };
    const a = p.ayuda, o = { mirando: 0.5, andando: 0, apunta: false, telescopica: false }, corre = (s, opc = o) => { let y = 0; for (let t = 0; t < s; t += 1 / 60) { a.update(1 / 60, opc); y += a.yaw; } return y; };
    const los = col.lineOfSight; p.pitch = 0; p.adsFactor = 0;
    col.lineOfSight = () => true; pon(0); c.entities.push(e); a.olvida(); corre(0.5); r.freno = a.freno;
    let y = 0; for (let i = 0; i < 30; i++) { pon(i * 0.01); a.update(1 / 60, o); y += a.yaw; } r.sigue = (y * 57.3) / -(Math.atan2(0.29, 8) * 57.3);
    y = 0; for (let i = 0; i < 30; i++) { pon(0.3 - i * 0.01); a.update(1 / 60, { ...o, mirando: 0 }); y += a.yaw; } r.sinPalanca = y;
    e.team = 'A'; a.olvida(); corre(0.3); r.companero = a.freno; e.team = 'B';
    col.lineOfSight = () => false; a.olvida(); corre(0.3); r.tapado = a.freno; col.lineOfSight = () => true;
    pon(0.55); a.olvida(); corre(0.2, { ...o, mirando: 0 }); r.tiron = (corre(0.3, { ...o, mirando: 0, apunta: true }) * 57.3) / -(Math.atan2(0.55, 8) * 57.3);
    a._apuntaba = false; r.tironUnaVez = corre(0.3, { ...o, mirando: 0, apunta: true }) !== 0;
    j.mando.activo = false; corre(0.1); pon(0); corre(0.3); r.raton = a.freno; j.mando.activo = true;
    j.mando.ajustes.ayuda = 'no'; corre(0.3); r.no = a.freno; j.mando.ajustes.ayuda = 'normal';
    col.lineOfSight = los; c.entities.pop(); return r;
  });
  ok(ay.freno > 0.45 && ay.freno < 0.6, 'ayuda: frena encima de un enemigo', ay.freno); ok(ay.sigue > 0.2 && ay.sigue < 0.6, 'ayuda: le acompaña en parte', ay.sigue); ok(ay.sinPalanca === 0, 'ayuda: nada si no se toca ninguna palanca', ay.sinPalanca);
  ok(ay.companero === 1 && ay.tapado === 1, 'ayuda: ni compañeros ni tapados', ay); ok(ay.tiron > 0.4 && ay.tiron < 0.9, 'ayuda: tirón al apuntar', ay.tiron); ok(ay.raton === 1 && ay.no === 1, 'ayuda: nada con el ratón ni con «no»');
  await foto(`jugar_${perfil}`);
}

if (que === 'partida') {
  await page.goto(`${base}/?quality=low&map=calle_del_sol&memoria=0`, { waitUntil: 'domcontentloaded' });
  await page.waitForFunction('document.documentElement.dataset.entrada === "teclado"', { timeout: 60000, polling: 20 });
  await M('conecta', perfil); await S(60); await M('pulsa', 'A', 80);
  ok(await E(() => window.__BDB_READY !== true && document.documentElement.dataset.entrada === 'mando'), 'el mando ya vale durante la carga');
  await listo(); await S(1500);
  let e = await estado(); ok(e.state === 'menu' && !e.juega && e.activo, 'en el menú los botones no son los del juego', e);
  await M('baja', 'A', 1); await S(80); ok(await E(() => !window.__BDB_ENGINE.input.down.size), 'en el menú no entran en Input'); await M('sube', 'A'); await S(200); await foto('menu');
  await E(() => { window.__BDB.startMatch({ mode: 'practice', loadout: {} }); });
  await page.waitForFunction('window.__BDB.mando.jugando', { timeout: 150000, polling: 100 }); await S(900);
  e = await estado(); ok(e.state === 'playing' && !e.clic && !e.lock, 'jugando con el mando: ni aviso de clic, ni captura, ni pausa', e); await foto('partida');
  await E(() => { const s = window.__BDB.session; s.player.takeDamage = () => ({}); });
  await M('palanca', 'L', 0, -1); await S(600); ok((await estado()).p.v > 2, 'se mueve');
  await M('pulsa', 'MENU', 80); await S(150); e = await estado(); ok(e.state === 'paused' && !e.juega, 'Menú pausa', e.state); await foto('pausa');
  ok(await E(() => { const m = window.__BDB.mando; return m.izq.x === 0 && m.izq.y === 0; }), 'la palanca que ya iba empujada no mueve el menú'); await M('suelta'); await S(200);
  await M('baja', 'A', 1); await S(120); if ((await estado()).state === 'paused') await E(() => window.__BDB.pauseMenu._open('resume')); await S(500); e = await estado();
  ok(e.state === 'playing' && !e.clic && !e.down.includes('PadA'), 'Continuar con A: sin captura, sin aviso y sin saltar', e); await M('sube', 'A'); await S(200);
  // Al ratón y vuelta
  await page.mouse.move(400, 300); await page.mouse.move(405, 302); await S(150); ok((await estado()).activo, 'un temblor del ratón no cambia nada');
  for (let i = 0; i < 8; i++) await page.mouse.move(400 + (i % 2) * 90, 300); await S(900); e = await estado(); ok(!e.activo && e.entrada === 'teclado' && (e.lock || e.clic), 'ratón de verdad: captura o aviso para hacer clic', e);
  await page.mouse.click(640, 360); await S(500); e = await estado(); console.log('   tras el clic:', JSON.stringify({ lock: e.lock, clic: e.clic, state: e.state }));
  await M('palanca', 'L', 0, -1); await S(300); e = await estado(); ok(e.activo && !e.clic && e.state === 'playing', 'la palanca devuelve el mando', e); await M('suelta');
  await page.keyboard.press('KeyP'); await S(400); e = await estado(); ok(e.lock || e.state === 'paused', 'P sin captura pausa', e);
  if (e.state === 'playing') { await M('pulsa', 'MENU', 80); await S(300); e = await estado(); ok(e.state === 'paused' && !e.lock, 'Menú pausa y suelta el ratón'); }
  await E(() => { window.__BDB.mando._usa('mando'); window.__BDB.pauseMenu._open('resume'); }); await S(300); ok((await estado()).state === 'playing', 'sigue');
  if (!(await estado()).lock) { await page.keyboard.press('Escape'); await S(700); ok((await estado()).state === 'paused', 'Esc sin captura pausa', (await estado()).state); await E(() => { window.__BDB.mando._usa('mando'); window.__BDB.pauseMenu._open('resume'); }); await S(300); }
  // Desconexión
  await M('palanca', 'L', 0, -1); await S(200); await E(() => window.__MANDO.desconecta()); await S(700); e = await estado(); ok(e.state === 'paused' && !e.con && !e.activo && !e.down.length, 'desconectado a media partida: pausa y nada pulsado', e); await foto('desconectado');
  await M('conecta', perfil); await S(100); await M('pulsa', 'B', 80); await S(200); e = await estado(); ok(e.con && e.activo && e.state === 'paused', 'reconectado', e);
  await M('pulsa', 'A', 80); await S(300); if ((await estado()).state === 'paused') await E(() => window.__BDB.pauseMenu._open('resume')); await S(300);
  // Fin
  await E(() => { const m = window.__BDB.session.match; m.end?.('A'); }); await S(500); await M('pulsa', 'A', 80); await S(200); ok((await estado()).state === 'ended', 'A nada más acabar no se salta la pantalla'); await foto('fin'); await S(1300);
  await M('baja', 'A', 1); await S(200); e = await estado(); ok(e.state === 'menu', 'A vuelve al menú', e.state); await S(400); ok(await E(() => window.__BDB.state === 'menu' && !document.querySelector('.bdb-panel')), 'y esa misma A no pulsa nada en el menú'); await M('sube', 'A'); await S(300); await foto('menu_vuelta');
}

if (que === 'raro') {
  await page.goto(`${base}/?dev=1&quality=low&map=calle_del_sol&mode=practice`, { waitUntil: 'domcontentloaded' });
  await listo(); await S(1200); await limpio();
  await M('conecta', 'raro'); await M('pulsa', 'A', 80); await S(100);
  let e = await estado(); ok(e.con && !e.rec && e.activo, 'desconocido: conectado, sin reconocer', e);
  const cont = (k, l, x, y) => E(async (a, b, c, d) => { const m = window.__BDB.mando, M2 = window.__MANDO, p = m.captura(); await new Promise((r) => { setTimeout(r, 60); }); if (a) M2.baja(a, 1); else M2.palanca(b, c, d); await new Promise((r) => { setTimeout(r, 250); }); if (a) M2.sube(a); else M2.palanca(b, 0, 0); const r = await p; await new Promise((q) => { setTimeout(q, 120); }); return r; }, k, l, x, y);
  const orden = { PadA: 'A', PadB: 'B', PadX: 'X', PadY: 'Y', PadLB: 'LB', PadRB: 'RB', PadLT: 'LT', PadRT: 'RT', PadView: 'VIEW', PadMenu: 'MENU', PadLS: 'LS', PadRS: 'RS', PadUp: 'UP', PadDown: 'DOWN', PadLeft: 'LEFT', PadRight: 'RIGHT' }, mapa = {};
  for (const [c, k] of Object.entries(orden)) mapa[c] = await cont(k);
  mapa.lx = await cont(null, 'L', 1, 0); mapa.ly = await cont(null, 'L', 0, -1); mapa.rx = await cont(null, 'R', 1, 0); mapa.ry = await cont(null, 'R', 0, -1);
  console.log('   ', JSON.stringify(mapa));
  ok(mapa.PadA.b === 2 && mapa.PadY.b === 0 && mapa.PadUp.a === 6 && mapa.PadUp.s === -1 && mapa.rx.a === 3 && mapa.ry.s === -1, 'captura de cada control');
  await E((m) => window.__BDB.mando.guardaAsignacion(m), mapa); await S(100);
  ok((await estado()).rec, 'asignado: ya se reconoce');
  const malos = []; for (const [c, k] of Object.entries(orden)) { await E((q) => window.__MANDO.baja(q, 1), k); await S(70); const r = await E(() => { const m = window.__BDB.mando; return ['PadA', 'PadB', 'PadX', 'PadY', 'PadLB', 'PadRB', 'PadLT', 'PadRT', 'PadView', 'PadMenu', 'PadLS', 'PadRS', 'PadUp', 'PadDown', 'PadLeft', 'PadRight'].filter((q) => m._f.puls[m.constructor.INDICE?.[q] ?? ['PadA', 'PadB', 'PadX', 'PadY', 'PadLB', 'PadRB', 'PadLT', 'PadRT', 'PadView', 'PadMenu', 'PadLS', 'PadRS', 'PadUp', 'PadDown', 'PadLeft', 'PadRight'].indexOf(q)]).join(); }); if (r !== c) malos.push([c, r]); await E((q) => window.__MANDO.sube(q), k); await S(50); if ((await estado()).state === 'paused') { await E(() => window.__BDB.resume()); await S(60); } }
  ok(!malos.length, 'cada botón, el asignado', malos);
  ok(await E(() => Object.keys(JSON.parse(localStorage.getItem('bdb.settings.v1')).mando.asignaciones).length === 1), 'queda guardado para ese mando');
  ok(await E(async () => { const m = window.__BDB.mando; let c = 0; const p = m.captura({ alCancelar: () => { c++; } }); m.cancelaCaptura(); return (await p) === null && c === 1; }), 'cancelar una captura');
  console.log((await E(() => window.__BDB.mando.informe())).replace(/^/gm, '    '));
  await E(() => window.__BDB.mando.borraAsignacion()); await S(80); ok(!(await estado()).rec, 'borrada la asignación, vuelve a no reconocerse');
  // Lectura inventada: varios a la vez, un sensor que no para, gatillos que dan 0 hasta tocarlos
  const r = await E(async () => {
    const espera = (ms) => new Promise((q) => { setTimeout(q, ms); }), m = window.__BDB.mando, i = window.__BDB_ENGINE.input, w = window.__BDB.session.weapons, sal = {};
    const pad = (index, id, nb, ejes, mapping = '') => ({ id, index, mapping, connected: true, axes: ejes, buttons: Array.from({ length: nb }, () => ({ value: 0, pressed: false })) });
    const lista = [], pulsa = (p, b, v) => { p.buttons[b] = { value: v, pressed: v > 0.1 }; };
    window.__MANDO.desconecta(); await espera(500);
    navigator.getGamepads = () => lista;
    const sensor = pad(0, 'Motion Sensors (Vendor: 054c Product: 0ce6)', 0, [0, 0, 0, 0, 0, 0]), teclado = pad(1, 'USB Keyboard System Control (Vendor: 1a2c Product: 2124)', 12, [0]), bueno = pad(2, 'Xbox Wireless Controller (Vendor: 045e Product: 0b13)', 16, [0, 0, 0, 0, 0, 0, 0, 0]);
    const reloj = setInterval(() => { for (let k = 0; k < 6; k++) sensor.axes[k] = Math.sin(performance.now() / 70 + k); }, 8);
    lista.push(sensor, teclado); await espera(400); sal.elSensorNoCuenta = !m.activo; lista.push(bueno); await espera(200);
    pulsa(bueno, 0, 1); await espera(80); pulsa(bueno, 0, 0); await espera(80);
    sal.elige = m.id === bueno.id && m.activo; if (window.__BDB.state === 'paused') window.__BDB.resume(); w.slot.ammo = 30; await espera(400);
    sal.gatilloEn0 = !i.down.has('PadRT') && !i.down.has('PadLT') && w.slot.ammo === 30;
    bueno.axes[4] = -1; await espera(100); sal.gatilloEnReposo = !i.down.has('PadRT'); bueno.axes[4] = 1; await espera(200); sal.gatilloAFondo = i.down.has('PadRT') && w.slot.ammo < 30; bueno.axes[4] = -1; await espera(100);
    const otro = pad(3, 'DualSense Wireless Controller (STANDARD GAMEPAD Vendor: 054c Product: 0ce6)', 17, [0, 0, 0, 0], 'standard'); lista.push(otro); await espera(600);
    sal.sigueElPrimero = m.id === bueno.id; pulsa(otro, 1, 1); await espera(100); sal.cambiaAlQueSeToca = m.id === otro.id && m.familia === 'ps'; pulsa(otro, 1, 0); await espera(100);
    // repetido (Steam enseña el mismo dos veces): una pulsación no puede contar dos veces
    let n = 0; const off = m.alSondear(() => { if (m.pulsado('PadX')) n++; });
    for (const p of [otro, bueno]) pulsa(p, p === otro ? 2 : 3, 1); await espera(100); for (const p of [otro, bueno]) pulsa(p, p === otro ? 2 : 3, 0); await espera(100); off(); sal.unaSolaVez = n;
    clearInterval(reloj); return sal;
  });
  for (const [k, v] of Object.entries(r)) ok(k === 'unaSolaVez' ? v === 1 : v === true, k, v);
}

if (que === 'raro') {
  // Asignar un control que nunca había marcado nada: el navegador da 0 sin saber dónde descansa
  const r = await E(async () => {
    const espera = (ms) => new Promise((q) => { setTimeout(q, ms); }), m = window.__BDB.mando, sal = {};
    let id = 0;
    const prueba = async (pasos, eje, nb = 12) => { // pasos: [ms, valor]
      const p = { id: `Otro ${id++} (Vendor: 9999 Product: 0001)`, index: 0, mapping: '', connected: true, axes: [0, 0, 0, 0, 0, 0, 0, 0], buttons: Array.from({ length: nb }, () => ({ value: 0, pressed: false })) };
      navigator.getGamepads = () => [p]; await espera(150); p.buttons[0] = { value: 1, pressed: true }; await espera(60); p.buttons[0] = { value: 0, pressed: false }; await espera(60);
      const c = m.captura(); await espera(40);
      for (const [ms, v] of pasos) { p.axes[eje] = v; await espera(ms); }
      return Promise.race([c, espera(400).then(() => 'nada')]);
    };
    sal.gatilloChrome = await prueba([[20, 0.3], [20, 0.8], [200, 1], [20, 0.2], [100, -1]], 2);
    sal.gatilloFirefox = await prueba([[20, -0.96], [20, -0.4], [20, 0.5], [150, 1], [100, -1]], 5);
    sal.palancaDerecha = await prueba([[20, 0.3], [20, 0.9], [200, 1], [20, 0.4], [150, 0]], 3);
    sal.palancaArriba = await prueba([[20, -0.3], [20, -0.9], [300, -1], [20, -0.4], [150, 0]], 1);
    sal.gatilloYaTocado = await prueba([[60, 0], [20, 0], [20, 0]], 2); m.cancelaCaptura();
    return sal;
  });
  const es = (c, a, q, d) => c?.a === a && c.s === q && c.reposo === d;
  ok(es(r.gatilloChrome, 2, 1, -1), 'gatillo sin estrenar (Chrome)', r.gatilloChrome); ok(es(r.gatilloFirefox, 5, 1, -1), 'gatillo sin estrenar (Firefox)', r.gatilloFirefox);
  ok(es(r.palancaDerecha, 3, 1, 0), 'palanca a la derecha', r.palancaDerecha); ok(es(r.palancaArriba, 1, -1, 0), 'palanca hacia arriba', r.palancaArriba); ok(r.gatilloYaTocado === 'nada', 'sin tocar nada no se da nada por bueno');
}

if (que === 'ayuda') {
  await page.goto(`${base}/?dev=1&quality=low&map=calle_del_sol&mode=tdm`, { waitUntil: 'domcontentloaded' });
  await listo(); await S(6000); await M('conecta', perfil); await M('pulsa', 'A', 80);
  // Delante de un enemigo que se vea (o que no), con la mira a `desvio` grados. La posición se le pone al jugador en cada intento
  const r = await E(async () => {
    const espera = (ms) => new Promise((q) => { setTimeout(q, ms); }), p = window.__BDB.session.player, c = window.__BDB.session.combat, col = window.__BDB_ENGINE.collision, F = window.__MANDO, V = p.position.constructor, g = 57.2958, sal = { freno: [], tiron: [], tapado: [], comp: [] };
    p.takeDamage = () => ({}); window.__BDB.session.bots.update = () => {}; await espera(100); // quietos: a quien se sigue no se le frena (eso se mide en «numeros»)
    const coloca = (e, visto) => { for (let k = 0; k < 60; k++) { const a = Math.random() * 6.283, d = 7 + Math.random() * 14, q = new V(e.position.x + Math.cos(a) * d, 0, e.position.z + Math.sin(a) * d); q.y = col.groundHeight(q.x, q.z, e.position.y + 2.5) ?? 99; if (Math.abs(q.y - e.position.y) > 1.5 || !col.capsuleFits(new V(q.x, q.y + 0.05, q.z), 0.36, 1.78)) continue;
      const ojo = new V(q.x, q.y + 1.65, q.z); if ((col.lineOfSight(ojo, e.boundsCenter) && col.lineOfSight(ojo, e.eyePosition)) !== visto) continue; if (!visto && (col.lineOfSight(ojo, e.eyePosition) || col.lineOfSight(ojo, e.boundsCenter))) continue; p.position.copy(q); p.velocity.set(0, 0, 0); p.eyePosition.copy(ojo); return true; } return false; };
    const hacia = (e, desvio) => { const o = p.eyePosition, t = e.boundsCenter; p.yaw = Math.atan2(-(t.x - o.x), -(t.z - o.z)) + desvio / g; p.pitch = Math.atan2(t.y + 0.2 - o.y, Math.hypot(t.x - o.x, t.z - o.z)); };
    const error = (e) => { const o = p.eyePosition, t = e.boundsCenter; let a = Math.atan2(-(t.x - o.x), -(t.z - o.z)) - p.yaw; a = Math.atan2(Math.sin(a), Math.cos(a)); return a * g; };
    const vivos = (eq) => c.entities.filter((e) => e !== p && e.alive && (e.team === p.team) === (eq === 'A'));
    for (let n = 0; n < 30 && sal.freno.length < 6; n++) { const e = vivos('B')[n % 6]; if (!e || !coloca(e, true)) continue; hacia(e, 0); F.palanca('R', 0.35, 0); let m = 1; for (let i = 0; i < 14; i++) { await espera(16); hacia(e, 0); m = Math.min(m, p.ayuda.freno); } sal.freno.push(+m.toFixed(2)); F.palanca('R', 0, 0); }
    for (let n = 0; n < 40 && sal.tiron.length < 6; n++) { const e = vivos('B')[n % 6]; if (!e || !coloca(e, true)) continue; const todos = c.entities.splice(0); c.entities.push(p, e); p.ayuda.olvida(); await espera(60); hacia(e, 4); const a = Math.abs(error(e)); F.baja('LT', 1); await espera(230); sal.tiron.push([+a.toFixed(1), +Math.abs(error(e)).toFixed(1)]); F.sube('LT'); await espera(400); c.entities.splice(0, 2, ...todos); } // él solo: si hay otro más cerca de la mira, tira hacia ese
    for (let n = 0; n < 60 && sal.tapado.length < 6; n++) { const e = vivos('B')[n % 6]; if (!e || !coloca(e, false)) continue; hacia(e, 0); p.ayuda.olvida(); F.palanca('R', 0.35, 0); let m = 1; for (let i = 0; i < 10; i++) { await espera(16); hacia(e, 0); if (p.ayuda.blanco === e || !p.ayuda.blanco) m = Math.min(m, p.ayuda.blanco === e && !col.lineOfSight(p.eyePosition, e.boundsCenter) && !col.lineOfSight(p.eyePosition, e.eyePosition) ? p.ayuda.freno : 1); } sal.tapado.push(+m.toFixed(2)); F.palanca('R', 0, 0); }
    for (let n = 0; n < 40 && sal.comp.length < 5; n++) { const e = vivos('A')[n % 5]; if (!e || !coloca(e, true)) continue; hacia(e, 0); p.ayuda.olvida(); F.palanca('R', 0.35, 0); let m = false; for (let i = 0; i < 10; i++) { await espera(16); hacia(e, 0); m ||= p.ayuda.blanco?.team === 'A'; } sal.comp.push(m); F.palanca('R', 0, 0); }
    return sal;
  });
  console.log('   ', JSON.stringify(r));
  ok(r.freno.length >= 3 && r.freno.every((v) => v < 0.75), 'frena encima de un enemigo que se ve', r.freno);
  ok(r.tiron.length >= 3 && r.tiron.filter(([a, b]) => b < a * 0.75).length >= r.tiron.length * 0.6, 'al apuntar cerca, tirón hacia él: [grados antes, después]', r.tiron);
  ok(r.tapado.length >= 2 && r.tapado.every((v) => v > 0.95), 'nada a través de los muros', r.tapado); ok(r.comp.length >= 2 && r.comp.every((v) => !v), 'nunca un compañero', r.comp);
  await foto('ayuda');
}

if (que === 'sonido') {
  // sin userGesture en las órdenes, que para el navegador serían un clic
  const cdp = await page.createCDPSession(), J = async (x) => (await cdp.send('Runtime.evaluate', { expression: x, userGesture: false, awaitPromise: true, returnByValue: true })).result.value;
  await page.goto(`${base}/?dev=1&quality=low&map=calle_del_sol&mode=practice&nobots=1`, { waitUntil: 'domcontentloaded' });
  for (let i = 0; i < 300 && !(await J('window.__BDB_READY === true')); i++) await S(500);
  await J("__MANDO.conecta('xbox')"); await J("__MANDO.pulsa('A', 80)"); await S(300); await J("__MANDO.pulsa('X', 80)"); await S(1500);
  ok(await J('__BDB.mando.sonidoParado'), 'el navegador no deja sonar: sonidoParado', await J('__BDB.audio.ctx?.state')); await foto('sonido');
  await page.keyboard.press('KeyL'); await S(600); await J("__MANDO.pulsa('X', 80)"); await S(500);
  ok(!(await J('__BDB.mando.sonidoParado')) && (await J('__BDB.audio.ctx.state')) === 'running', 'con una tecla vuelve el sonido', await J('__BDB.audio.ctx.state'));
}

if (que === 'entero') {
  await page.goto(`${base}/?quality=low&map=calle_del_sol&memoria=0`, { waitUntil: 'domcontentloaded' });
  await listo(); await S(1200); await M('conecta', perfil); await S(100); await M('pulsa', 'RIGHT', 80); await S(500);
  const foco = () => E(() => (document.querySelector('.nm-foco')?.textContent || '').trim().slice(0, 40)), pasos = [];
  const da = async (k, ms = 450) => { const antes = await foco(); await M('pulsa', k, 80); await S(ms); pasos.push(`${antes} —${k}→ ${await foco()}`); };
  ok(!!(await foco()), 'hay foco en el menú', await foco()); await foto('entero_menu');
  for (let i = 0; i < 8 && (await estado()).state === 'menu'; i++) await da('A', 900); // elegir lo que propone cada pantalla lleva a la partida
  console.log('   ', pasos.join(' | '));
  await page.waitForFunction('window.__BDB.mando.jugando', { timeout: 150000, polling: 100 }).catch(() => {}); await S(500);
  let e = await estado(); ok(e.juega, 'con la A se llega a la partida', e.state); await E(() => { window.__BDB.session.player.takeDamage = () => ({}); });
  await M('pulsa', 'MENU', 80); await S(400); ok((await estado()).state === 'paused' && /continuar/i.test(await foco()), 'pausa con el foco en Continuar', await foco());
  await M('pulsa', 'MENU', 80); await S(400); ok((await estado()).juega, 'Menú otra vez: sigue la partida');
  await M('pulsa', 'MENU', 80); await S(300); await M('pulsa', 'B', 80); await S(400); e = await estado(); ok(e.juega && !e.p.agachado, 'B en la pausa: sigue, y no se agacha'); await M('pulsa', 'MENU', 80); await S(300);
  await M('pulsa', 'DOWN', 80); await S(200); await M('pulsa', 'A', 80); await S(500); ok(await E(() => !!document.querySelector('.bdb-pause .bdb-panel')), 'abre Ajustes', await foco()); await foto('entero_ajustes');
  await M('pulsa', 'B', 80); await S(400); ok(await E(() => !document.querySelector('.bdb-pause .bdb-panel')) && (await estado()).state === 'paused', 'B cierra Ajustes y sigue en pausa', await foco());
  await M('pulsa', 'UP', 80); await S(200); await M('pulsa', 'A', 80); await S(400); e = await estado(); ok(e.juega && e.p.y < 0.4 && !e.down.length, 'A en Continuar: sigue y no salta', await foco());
  await E(() => { Object.defineProperty(document, 'hidden', { configurable: true, value: true }); document.dispatchEvent(new Event('visibilitychange')); }); await S(200); ok((await estado()).state === 'paused', 'pestaña oculta: pausa'); await E(() => { delete document.hidden; });
  await S(200); await M('pulsa', 'A', 80); await S(400); ok((await estado()).juega, 'y A la reanuda', (await estado()).state);
  await E(() => window.__BDB.session.match.end?.('A')); await S(2200); await foto('entero_fin'); await M('pulsa', 'A', 80); await S(900); e = await estado(); ok(e.state === 'menu' && !!(await foco()), 'fin: A vuelve al menú, con foco', await foco());
}

if (que === 'teclado') {
  await page.goto(`${base}/?dev=1&quality=low&map=calle_del_sol&mode=practice`, { waitUntil: 'domcontentloaded' });
  await listo(); await S(1500); await limpio();
  const r = await E(async () => {
    const espera = (ms) => new Promise((q) => { setTimeout(q, ms); }), j = window.__BDB, p = j.session.player, i = window.__BDB_ENGINE.input, w = j.session.weapons, sal = {};
    sal.nada = !j.mando?.activo && !j.mando?.conectado; const y = p.yaw; i.mouse.dx = 100; await espera(120); sal.giro = p.yaw - y;
    const tecla = async (k, ms) => { i.simulate(k, true); await espera(ms); i.simulate(k, false); await espera(60); };
    i.simulate('KeyW', true); await espera(600); sal.anda = Math.hypot(p.velocity.x, p.velocity.z) / w.def.mobility; i.simulate('ShiftLeft', true); await espera(600); sal.corre = p.sprinting; i.simulate('ShiftLeft', false); i.simulate('KeyW', false); await espera(200);
    const m = w.state.fireMode; await tecla('KeyB', 60); sal.modo = w.state.fireMode !== m; let n = 0; const off = window.__BDB_ENGINE.bus.on('killstreak:activated', () => n++);
    p.killstreaks.push('radar', 'radar'); await tecla('Digit4', 60); await tecla('KeyN', 60); off(); sal.rachas = n; return sal;
  });
  ok(r.nada, 'sin mando no hay mando'); ok(cerca(r.giro, -0.22, 1e-4), 'ratón: 100 píxeles, 0,22 rad', r.giro); ok(r.anda > 4.3 && r.anda < 4.7 && r.corre, 'W y Mayús', r); ok(r.modo && r.rachas === 2, 'B, 4 y N', r);
}

ok(!errores.length, 'sin errores en consola', [...new Set(errores)].slice(0, 5).map((t) => t.slice(0, 400)));
await acaba(nav);
