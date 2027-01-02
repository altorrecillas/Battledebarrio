// Agua: andar, agacharse, disparar, lanzar granadas, morir y chocar con el límite dentro del mar. Hace falta un mapa con `mar` en su .json.
//   node tools/test/agua.mjs [--map mp_calas] [--out carpeta] [--quality low|medium|high]      (BDB_MAPAS / BDB_BORRADOR: ver servidor.mjs)
import puppeteer from 'puppeteer-core';
import fs from 'node:fs';
import path from 'node:path';
import { servir } from './servidor.mjs';

const args = process.argv.slice(2), opt = (k, d) => { const i = args.indexOf('--' + k); return i < 0 ? d : args[i + 1]; };
const mapa = opt('map', 'mp_calas'), out = opt('out', null), T0 = performance.now();
const { base } = await servir(opt('base', null));
let n = 0, mal = 0; const errores = [];
const ok = (c, t, v) => { n++; if (!c) mal++; console.log(`${c ? '  bien' : ' FALLA'}  ${t}${v === undefined ? '' : ` · ${JSON.stringify(v)}`}`); };
const nav = await puppeteer.launch({ executablePath: '/usr/bin/chromium', headless: 'new', protocolTimeout: 200000, defaultViewport: { width: 1600, height: 900 },
  args: ['--use-angle=gl', '--ignore-gpu-blocklist', '--enable-gpu', '--autoplay-policy=no-user-gesture-required', '--disable-background-timer-throttling', '--disable-renderer-backgrounding', '--window-size=1600,900'] });
const p = await nav.newPage();
p.setDefaultNavigationTimeout(120000);
p.on('console', (m) => { if (m.type() === 'error' && !/Failed to load resource/.test(m.text())) errores.push(m.text()); });
p.on('pageerror', (e) => errores.push(e.stack || e.message));
const S = (ms) => new Promise((r) => { setTimeout(r, ms); }), E = (f, ...a) => p.evaluate(f, ...a);
const foto = async (t) => { if (out) { fs.mkdirSync(out, { recursive: true }); await p.screenshot({ path: path.join(out, `${mapa}_${t}.png`) }); } };
await p.evaluateOnNewDocument(() => { // sin recarga en caliente a media prueba
  const Real = window.WebSocket;
  window.WebSocket = function (u, q) { return String(q || '').includes('vite') ? { addEventListener() {}, removeEventListener() {}, send() {}, close() {}, readyState: 0 } : new Real(u, q); };
});
await p.goto(`${base}/?dev=1&autostart=1&mode=tdm&map=${mapa}&quality=${opt('quality', 'low')}`, { waitUntil: 'domcontentloaded' });
await p.waitForFunction('window.__BDB_READY===true && window.__BDB?.state==="playing"', { timeout: 280000, polling: 200 });

// Nadie molesta: ni disparan ni se mueven ni reaparecen solos. Y se apunta lo que pasa por el bus
await E(() => {
  const s = __BDB.session, col = __BDB_ENGINE.collision;
  s.player.__danyo = s.player.takeDamage; s.player.takeDamage = () => ({ killed: false }); s.match.update = () => {};
  for (const b of s.bots.bots) { b.brain.act = () => {}; b.brain.think = () => {}; b.hasGoal = false; b.path = null; }
  window.__OYE = { agua: [], impact: [], footstep: [], explosion: [] };
  for (const k in __OYE) __BDB_ENGINE.bus.on(k, (e) => __OYE[k].push({ s: e.surface, y: (e.point || e.position)?.y, f: e.fuerza, h: e.hondo, p: !!e.isPlayer }));
  // dónde se puede estar de pie: por hondura y dentro del límite
  const B = __BDB_WORLD.bounds;
  window.__SITIOS = [];
  for (let z = B.min.z; z < B.max.z; z += 0.5) for (let x = B.min.x; x < B.max.x; x += 0.5) {
    if (!__BDB_WORLD.dentro({ x, z })) continue;
    const y = col.groundHeight(x, z, 1.9, 5); if (y === null || y > 0.05) continue;
    const h = col.agua.hondo(x, y, z); if (h > 0) __SITIOS.push({ x, y, z, h });
  }
});
ok(await E(() => !!__BDB_ENGINE.collision.agua), 'el mapa tiene mar');
const tope = await E(() => ({ n: __SITIOS.length, m2: __SITIOS.length / 4, hondo: +Math.max(0, ...__SITIOS.map((s) => s.h)).toFixed(2) }));
ok(tope.n > 20 && tope.hondo < 1.15, 'hay agua donde se puede entrar y no pasa del muslo', tope);

/** Pone al jugador donde haya esa agua, mirando hacia donde siga habiendo la misma, y devuelve el sitio. */
const ponte = (h, tol = 0.12) => E((hh, t) => {
  const s = __BDB.session, P = s.player, L = __SITIOS.filter((q) => Math.abs(q.h - hh) < t); if (!L.length) return null;
  let mejor = null, v = -1;
  for (const q of L) for (let k = 0; k < 8; k++) { const a = (k * Math.PI) / 4; let m = 0; for (let d = 0.5; d < 5; d += 0.5) { const x = q.x - Math.sin(a) * d, z = q.z - Math.cos(a) * d; if (!L.some((r) => Math.hypot(r.x - x, r.z - z) < 0.4)) break; m = d; } if (m > v) { v = m; mejor = { ...q, a }; } }
  P.respawn(P.position.clone().set(mejor.x, mejor.y + 0.05, mejor.z), mejor.a); P.pitch = -0.1;
  return { x: mejor.x, z: mejor.z, hondo: +mejor.h.toFixed(2), recto: v, yaw: mejor.a };
}, h, tol);
const tecla = (c, d) => E((k, v) => __BDB_ENGINE.input.simulate(k, v), c, d);
const rapidez = async (corre) => { // la mejor de las medidas mientras anda recto
  if (corre) await tecla('ShiftLeft', true);
  await tecla('KeyW', true);
  const v = await E(async () => { const P = __BDB.session.player; let m = []; for (let i = 0; i < 45; i++) { await new Promise(requestAnimationFrame); m.push([Math.hypot(P.velocity.x, P.velocity.z), P.hondo]); } m.sort((a, b) => b[0] - a[0]); return m[4]; });
  await tecla('KeyW', false); await tecla('ShiftLeft', false); return v;
};
// ---- andar
const seco = await E(() => { const s = __BDB.session, q = s.match.pickSpawn(s.player); s.player.respawn(q.position.clone(), q.yaw); return true; }) && (await S(400), await rapidez(false))[0];
for (const [h, k, t] of [[0.27, 0.8, 'por el tobillo y la pantorrilla'], [0.7, 0.6, 'por el muslo']]) {
  const q = await ponte(h); if (!q) { ok(false, `no hay sitio con ${h} m de agua`); continue; }
  await S(350); const [v, hh] = await rapidez(false);
  ok(Math.abs(v / seco - k) < 0.05, `velocidad ${t}`, { hondo: +hh.toFixed(2), v: +v.toFixed(2), parte: +(v / seco).toFixed(2), sitio: q });
}
ok(await E(() => __OYE.footstep.some((e) => e.p && e.s === 'water' && e.h > 0.1)), 'los pasos suenan a agua', await E(() => __OYE.footstep.filter((e) => e.p).length));
ok(await E(() => __BDB_WORLD.mar.anillos.length > 0), 'deja anillos', await E(() => __BDB_WORLD.mar.anillos.length));
await ponte(0.7); await S(300); await tecla('KeyC', true); await S(80); await tecla('KeyC', false); await S(400);
ok(await E(() => !__BDB.session.player.crouched && __BDB.session.player.eyePosition.y > 0.5), 'con el agua por el muslo no se agacha', await E(() => +__BDB.session.player.eyePosition.y.toFixed(2)));
await ponte(0.27); await S(300); await tecla('KeyC', true); await S(80); await tecla('KeyC', false); await S(500);
ok(await E(() => __BDB.session.player.crouched && __BDB.session.player.eyePosition.y > 0.3), 'con poca agua sí, y los ojos quedan fuera', await E(() => +__BDB.session.player.eyePosition.y.toFixed(2)));
await tecla('KeyC', true); await S(80); await tecla('KeyC', false); await S(300);
// ---- salpicadura de un paso, de cerca
await ponte(0.4, 0.2); await E(() => { __BDB.session.player.pitch = -0.75; }); await S(300); await tecla('KeyW', true); await S(600); await foto('1_paso'); await tecla('KeyW', false);
// ---- balas
await ponte(0.5, 0.15); await S(300);
await E(() => { const P = __BDB.session.player; P.yaw = -Math.PI / 2; P.pitch = -0.22; __OYE.impact.length = 0; }); await S(200);
await tecla('Mouse0', true); await S(450); await foto('2_balas'); await tecla('Mouse0', false); await S(150);
const im = await E(() => ({ agua: __OYE.impact.filter((e) => e.s === 'water').length, fondo: __OYE.impact.filter((e) => e.s !== 'water' && e.y < -0.02).length }));
ok(im.agua > 1 && !im.fondo, 'las balas levantan surtidores y no dan en el fondo', im);
// ---- casquillos
await S(1500);
ok(await E(() => { const f = __BDB.session.weapons.fx; return Object.values(f.worldShells).some((s) => { for (let i = 0; i < s.count; i++) if (s.mojado[i]) return true; return false; }); }), 'los casquillos se hunden');
// ---- granada
await E(() => { const s = __BDB.session, P = s.player, V = P.position.constructor; __OYE.agua.length = __OYE.explosion.length = 0; window.__G = s.weapons.grenades.throw({ thrower: P, origin: P.eyePosition.clone(), velocity: new V(6, 2.5, 0), fuse: 3.2, isPlayer: true }); });
await S(900); await foto('3_granada_entra'); await S(1700);
const gr = await E(() => { const g = window.__G.position, f = __BDB_ENGINE.collision.groundHeight(g.x, g.z, g.y + 0.5, 4); return { agua: __OYE.agua.length, y: +g.y.toFixed(2), fondo: f === null ? null : +f.toFixed(2), vel: +window.__G.velocity.length().toFixed(2) }; });
ok(gr.agua >= 1 && gr.y < 0 && (gr.fondo === null || Math.abs(gr.y - gr.fondo) < 0.12), 'la granada salpica, se frena y se va al fondo', gr);
await p.waitForFunction('__OYE.explosion.length>0', { timeout: 6000, polling: 20 }).catch(() => {}); await S(260); await foto('4_explosion');
ok(await E(() => __OYE.explosion.length > 0), 'y estalla');
// ---- un cuerpo
await ponte(0.35, 0.2); await S(200);
await E(() => {
  const s = __BDB.session, P = s.player, V = P.position.constructor; __OYE.agua.length = 0;
  const q = __SITIOS.filter((r) => r.h > 0.45 && Math.hypot(r.x - P.position.x, r.z - P.position.z) > 2.2).sort((a, b) => Math.hypot(a.x - P.position.x, a.z - P.position.z) - Math.hypot(b.x - P.position.x, b.z - P.position.z))[0];
  const b = (window.__MUERTO = s.bots.bots.find((x) => x.alive)); P.yaw = Math.atan2(P.position.x - q.x, P.position.z - q.z); P.pitch = -0.3;
  s.bots.respawn(b, new V(q.x, q.y + 0.03, q.z), P.yaw + Math.PI); window.__Q = q;
});
await S(600); await foto('5_bot_en_el_agua');
await E(() => { const s = __BDB.session, P = s.player, b = window.__MUERTO, V = P.position.constructor; s.combat.applyDamage(P, b, 500, { weaponId: s.weapons.state.weaponId, zone: 'torso', point: b.boundsCenter.clone(), dir: new V(-Math.sin(P.yaw), 0, -Math.cos(P.yaw)), distance: 2.5 }); });
await S(700); await foto('6_cae'); await S(6500); await foto('7_en_el_fondo');
const cu = await E(() => { const m = window.__MUERTO.muneco, q = window.__Q; if (!m) return null; const P = m.P, y = []; for (let i = 0; i < 16; i++) y.push(P[i * 3 + 1]); const f = __BDB_ENGINE.collision.groundHeight(m.centro.x, m.centro.z, m.centro.y + 0.6, 4); return { quieto: m.quieto, mojado: m.moja, seFue: +Math.hypot(m.centro.x - q.x, m.centro.z - q.z).toFixed(2), sobreElFondo: +(m.centro.y - f).toFixed(2), alto: +(Math.max(...y) - Math.min(...y)).toFixed(2), avisos: __OYE.agua.length }; });
ok(cu && cu.quieto && cu.mojado && cu.seFue < 2.5 && cu.sobreElFondo < 0.45 && cu.sobreElFondo > -0.1 && cu.avisos > 0, 'el cuerpo cae al agua, se posa en el fondo y se queda quieto', cu);
// ---- un bot anda por el agua igual de despacio que una persona
const vb = await E(async () => {
  const s = __BDB.session, b = s.bots.bots.find((x) => x.alive && x !== window.__MUERTO), V = s.player.position.constructor, hondas = __SITIOS.filter((q) => q.h > 0.55 && q.h < 0.9);
  let a = null, c = null, v = 0; for (const q of hondas) for (const r of hondas) { const d = Math.hypot(q.x - r.x, q.z - r.z); if (d > v && d < 9 && [0.25, 0.5, 0.75].every((t) => hondas.some((w) => Math.hypot(w.x - q.x - (r.x - q.x) * t, w.z - q.z - (r.z - q.z) * t) < 0.5))) { v = d; a = q; c = r; } }
  if (!a) return null; s.bots.respawn(b, new V(a.x, a.y + 0.03, a.z), 0); const steer = b._steer; b._steer = function () { const dx = c.x - this.position.x, dz = c.z - this.position.z, l = Math.hypot(dx, dz) || 1; this.desiredVel.set((dx / l) * 4, 0, (dz / l) * 4); this.velMax = 4; };
  b.wantCrouch = true; let m = 0, agach = false; for (let i = 0; i < 60; i++) { await new Promise(requestAnimationFrame); m = Math.max(m, b.hondo > 0.45 ? Math.hypot(b.velocity.x, b.velocity.z) : 0); agach ||= b.crouched && b.hondo > 0.45; } b._steer = steer; b.wantCrouch = false; return { v: +m.toFixed(2), pedida: 4, agach };
});
ok(vb && vb.v <= 2.55 && vb.v > 1.9 && !vb.agach, 'un bot va al 60 % y no se agacha bajo el agua', vb);
// ---- el límite, mar adentro
await ponte(0.5, 0.3); await S(200); await E(() => { __BDB.session.player.yaw = -Math.PI / 2; __BDB.session.player.pitch = 0; }); await tecla('KeyW', true); await S(5000); await foto('8_limite'); await tecla('KeyW', false);
const li = await E(() => { const P = __BDB.session.player; return { x: +P.position.x.toFixed(1), z: +P.position.z.toFixed(1), hondo: +P.hondo.toFixed(2), ojos: +P.eyePosition.y.toFixed(2), suelo: P.onGround }; });
ok(li.hondo < 1.15 && li.ojos > 0.4 && li.suelo, 'contra el límite se para de pie y con la cabeza fuera', li);
// ---- morir en el agua
await ponte(0.7, 0.2); await S(200); await E(() => { const s = __BDB.session, P = s.player; P.takeDamage = P.__danyo; P.takeDamage(999, { attacker: s.bots.bots.find((b) => b.team !== P.team && b.alive) }); }); await S(1500); await foto('9_muerto');
ok(await E(() => !__BDB.session.player.alive && __BDB_ENGINE.camera.position.y > 0.2), 'al morir, la cámara queda a flote', await E(() => +__BDB_ENGINE.camera.position.y.toFixed(2)));
ok(!errores.length, 'sin errores en la consola', [...new Set(errores)].slice(0, 5).map((t) => t.slice(0, 300)));
await Promise.race([nav.close(), S(4000)]);
console.log(`[agua ${mapa}] ${n - mal}/${n} en ${((performance.now() - T0) / 1000).toFixed(0)} s`);
process.exit(mal ? 1 : 0);
