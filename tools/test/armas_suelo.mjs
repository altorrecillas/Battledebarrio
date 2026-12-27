// Armas en el suelo: se quedan al morir un soldado, se cambian con F o manteniendo X, y recogen munición.
//   node tools/test/armas_suelo.mjs [--map id] [--out carpeta] [--quality low|high] [--webgl 1]
import puppeteer from 'puppeteer-core';
import fs from 'node:fs';
import path from 'node:path';
import { servir } from './servidor.mjs';
import { ponMandoFalso } from './mando_falso.mjs';

const args = process.argv.slice(2), opt = (k, d) => { const i = args.indexOf('--' + k); return i < 0 ? d : args[i + 1]; };
const mapa = opt('map', 'calle_del_sol'), out = opt('out', null), T0 = performance.now();
const { base } = await servir(opt('base', null));
let n = 0, mal = 0; const errores = [];
const ok = (c, t, v) => { n++; if (!c) mal++; console.log(`${c ? '  bien' : ' FALLA'}  ${t}${v === undefined ? '' : ` · ${JSON.stringify(v)}`}`); };
const nav = await puppeteer.launch({ executablePath: '/usr/bin/chromium', headless: 'new', protocolTimeout: 200000, defaultViewport: { width: 1600, height: 900 },
  args: ['--use-angle=gl', '--ignore-gpu-blocklist', '--enable-gpu', '--autoplay-policy=no-user-gesture-required', '--disable-background-timer-throttling', '--disable-renderer-backgrounding', '--window-size=1600,900'] });
const p = await nav.newPage();
p.on('console', (m) => { if (m.type() === 'error' && !/Failed to load resource/.test(m.text())) errores.push(m.text()); });
p.on('pageerror', (e) => errores.push(e.stack || e.message));
await ponMandoFalso(p);
const S = (ms) => new Promise((r) => { setTimeout(r, ms); }), E = (f, ...a) => p.evaluate(f, ...a), M = (k, ...a) => E((q, z) => window.__MANDO[q](...z), k, a);
const hasta = (f, ms = 4000, ...a) => p.waitForFunction(f, { timeout: ms, polling: 30 }, ...a).then(() => true, () => false);
const foto = async (t) => { if (out) { fs.mkdirSync(out, { recursive: true }); await p.screenshot({ path: path.join(out, `${mapa}_${t}.png`) }); } };
await p.goto(`${base}/?dev=1&autostart=1&mode=tdm&map=${mapa}&quality=${opt('quality', 'low')}${opt('webgl') ? '&webgl=1' : ''}`, { waitUntil: 'domcontentloaded' });
await p.waitForFunction('window.__BDB_READY===true && window.__BDB?.state==="playing"', { timeout: 180000, polling: 200 });
const est = () => E(() => {
  const s = __BDB.session, w = s.weapons, L = w.suelo;
  return { arma: w.state.weaponId, balas: w.state.ammo, reserva: w.state.reserve, coge: w.state.coge, lista: L.lista.map((a) => ({ id: a.id, bot: !!a.bot, quieta: a.quieta, y: +(a.c.y - s.player.position.y).toFixed(2), b: a.balas, r: a.reserva, ve: a.malla?.root.visible })),
    aviso: document.querySelector('.h-coge')?.classList.contains('on') ? document.querySelector('.h-coge').innerText.replace(/\s+/g, ' ').trim() : '' };
});
// Los enemigos no molestan: ni disparan ni reaparecen por su cuenta. El jugador es invulnerable.
await E(() => { const s = __BDB.session; s.player.takeDamage = () => ({ killed: false }); s.match.update = () => {}; for (const b of s.bots.bots) { b.brain.act = () => {}; b.brain.think = () => {}; b.hasGoal = false; b.path = null; } });
/** Pone a un soldado con esa arma delante del jugador, mirándole, y lo mata. */
const mata = (id, dist = 1.4) => E(async (arma, d) => {
  const s = __BDB.session, P = s.player, V = P.position.constructor, col = __BDB_ENGINE.collision;
  const bot = s.bots.bots.find((b) => b.alive && b.loadout.primary === arma) || s.bots.bots.find((b) => b.alive);
  if (bot.loadout.primary !== arma) { bot.loadout.primary = arma; await bot.avatar.setWeapon(arma); bot.weapon.setWeapon(arma); }
  let yaw = 0, libre = 0; // hacia donde haya sitio
  for (let i = 0; i < 24; i++) { const a = (i * Math.PI) / 12, h = col.raycast(P.eyePosition, new V(-Math.sin(a), 0, -Math.cos(a)), 12); const l = h ? h.distance : 12; if (l > libre) { libre = l; yaw = a; } }
  P.yaw = yaw; P.pitch = -0.55;
  const q = new V(P.position.x - Math.sin(yaw) * d, P.position.y, P.position.z - Math.cos(yaw) * d); q.y = col.groundHeight(q.x, q.z, P.position.y + 1.2, 6) ?? P.position.y;
  s.bots.respawn(bot, q, yaw + Math.PI);
  await new Promise((r) => { setTimeout(r, 350); });
  s.combat.applyDamage(P, bot, 500, { weaponId: s.weapons.state.weaponId, zone: 'torso', point: bot.boundsCenter.clone(), dir: new V(-Math.sin(yaw), 0, -Math.cos(yaw)), distance: d });
  window.__MUERTO = bot;
  return { arma: bot.loadout.primary, vivo: bot.alive, libre: +libre.toFixed(1) };
}, id, dist);
/** Lo hace reaparecer lejos: su cuerpo se va y el arma se tiene que quedar. */
const levanta = () => E(() => { const s = __BDB.session, b = window.__MUERTO, q = s.match.pickSpawn(b); s.bots.respawn(b, q.position.clone(), q.yaw); });
/** Se acerca al arma y la mira. */
const acerca = (i = -1) => E((k) => {
  const s = __BDB.session, P = s.player, a = s.weapons.suelo.lista.at(k); if (!a) return null;
  const dx = a.c.x - P.position.x, dz = a.c.z - P.position.z, d = Math.hypot(dx, dz), l = Math.max(0, d - 1.15);
  if (d > 0.1) { P.position.x += dx / d * l; P.position.z += dz / d * l; P.yaw = Math.atan2(-dx, -dz); }
  P.pitch = -0.75; P.velocity.set(0, 0, 0); return +d.toFixed(2);
}, i);
const tecla = async (c, ms = 60) => { await E((k) => __BDB_ENGINE.input.simulate(k, true), c); await S(ms); await E((k) => __BDB_ENGINE.input.simulate(k, false), c); };

let e = await est(); const inicial = e.arma;
ok(e.lista.length === 0 && !e.coge, 'al empezar no hay armas en el suelo', e.arma);
ok(await E(() => Object.keys(__BDB.session.weapons.models).length >= 2), 'modelos listos', await E(() => ({ mano: Object.keys(__BDB.session.weapons.models), suelo: Object.fromEntries(Object.entries(__BDB.session.weapons.suelo.libres).map(([k, l]) => [k, l.length])) })));
const otra = await E(() => Object.keys(__BDB.session.weapons.models).find((k) => !['toro_ar', 'bravo_pistol'].includes(k)));
ok(!!otra, 'algún soldado lleva un arma distinta', otra);
let m = await mata(otra); ok(!m.vivo, 'cae un enemigo', m);
await S(2600); await acerca();
ok(await hasta('__BDB.session.weapons.state.coge'), 'el arma del cuerpo se ofrece', (await est()).coge); await S(200); await foto('1_cuerpo');
e = await est(); ok(/^F ?CAMBIAR POR/i.test(e.aviso), 'aviso con la tecla F', e.aviso);
const antes = await E(() => { const a = __BDB.session.weapons.suelo.lista[0]; return a.c.toArray(); });
await levanta(); await S(700); await foto('2_sin_cuerpo');
e = await est(); const des = await E(() => __BDB.session.weapons.suelo.lista[0]?.c.toArray());
ok(e.lista.length === 1 && e.lista[0].ve && !e.lista[0].bot, 'el cuerpo se va y el arma se queda', e.lista);
ok(des && Math.hypot(des[0] - antes[0], des[2] - antes[2]) < 0.15, 'en el mismo sitio', des && +Math.hypot(...des.map((v, i) => v - antes[i])).toFixed(3));
ok(await E(() => { const L = __BDB.session.weapons.suelo; return L._aire(L.lista[0]) < 0.06; }), 'apoyada en el suelo', await E(() => { const L = __BDB.session.weapons.suelo; return +L._aire(L.lista[0]).toFixed(3); }));
await acerca(); await hasta('__BDB.session.weapons.state.coge');
const deja = await est(); await tecla('KeyF');
ok(await hasta((id) => __BDB.session.weapons.state.weaponId === id, 3000, otra), 'F: pasa a la mano', (await est()).arma);
await S(1500); await foto('3_en_la_mano'); e = await est();
ok(e.balas === deja.lista[0].b && e.reserva === deja.lista[0].r, 'con las balas que tenía', [e.balas, e.reserva]);
ok(e.lista.length === 1 && e.lista[0].id === inicial && e.lista[0].quieta && Math.abs(e.lista[0].y) < 0.6, 'la que llevaba queda en el suelo', e.lista);
ok(await E(() => { const w = __BDB.session.weapons; const h = w.vm.model.holder; return h.parent === w.vm.rig && w.vm.model.def.id === w.state.weaponId; }), 'el modelo de la mano es el del arma nueva');
const b0 = e.balas; await E(() => { __BDB.session.player.pitch = 0; }); await tecla('Mouse0', 150); await S(200); ok((await est()).balas < b0, 'dispara', [b0, (await est()).balas]);
await S(700); await acerca(0); await hasta('__BDB.session.weapons.state.coge'); await S(100); await foto('4_vuelta');
// con el mando: un toque recarga, mantener coge
await M('conecta', 'xbox'); await M('pulsa', 'A', 80); await S(900); await acerca(0); await hasta('__BDB.session.weapons.state.coge'); await S(200); await foto('5_mando');
e = await est(); ok(/^MANT/i.test(e.aviso), 'aviso con el mando', e.aviso);
await M('pulsa', 'X', 110); await S(120); e = await est(); ok(e.arma === otra && await E(() => __BDB.session.weapons.state.reloading), 'mando, un toque de X: recarga', e.arma);
await S(300); await M('baja', 'X'); const va = await hasta((id) => __BDB.session.weapons.state.weaponId === id, 3000, inicial); await M('sube', 'X'); ok(va, 'mando, mantener X: coge el arma (y corta la recarga)', (await est()).arma);
await S(1500); e = await est(); ok(!(await E(() => __BDB.session.weapons.state.reloading)) || e.balas === 0, 'y no se pone a recargar al soltar', e.balas);
// munición: una como la que se lleva
await E(() => { const w = __BDB.session.weapons; for (const a of [...w.suelo.lista]) w.suelo.quita(a); w.slot.reserve = 3; });
await mata(inicial, 0.9); await S(1500); await acerca(); await S(400); e = await est();
ok(e.reserva > 3 && !e.coge, 'pisar una igual da munición y no se ofrece', { reserva: e.reserva, lista: e.lista }); await foto('6_municion');
// muchas: nunca más mallas que las previstas
for (let i = 0; i < 9; i++) { await mata(otra, 1 + (i % 4) * 0.7); await S(250); await levanta(); await S(60); }
await S(900); e = await est(); ok(e.lista.length <= 6, 'el número de armas en el suelo tiene tope', e.lista.map((a) => a.id)); ok(e.lista.filter((a) => a.quieta).every((a) => Math.abs(a.y) < 2.5), 'ninguna en el aire ni bajo el suelo', e.lista.map((a) => a.y)); await foto('7_muchas');
ok(await E(() => { const L = __BDB.session.weapons.suelo, V = __BDB.session.player.position.constructor; return L.lista.filter((a) => a.quieta).every((a) => Math.abs(new V(0, 0, -1).applyQuaternion(a.q).y) < 0.75); }), 'ninguna se queda de pie');
ok(await E(() => { const L = __BDB.session.weapons.suelo; return L.lista.filter((a) => a.quieta && a.malla).every((a) => Math.abs(L._aire(a)) < 0.09); }), 'todas apoyadas', await E(() => { const L = __BDB.session.weapons.suelo; return L.lista.map((a) => +L._aire(a).toFixed(3)); }));
// si nadie las recoge, se van solas
ok(await E(() => { const L = __BDB.session.weapons.suelo; return L.lista.every((a) => Math.abs(a.hasta - a.desde - 20) < 0.01); }), 'cada una dura 20 s');
const quedaban = e.lista.length; await E(() => { const L = __BDB.session.weapons.suelo; for (const a of L.lista) if (!a.bot) a.hasta = L.t; });
await S(300); await foto('8_se_hunden'); await S(900); e = await est();
ok(quedaban > 1 && e.lista.every((a) => a.bot), 'pasado su tiempo desaparecen', [quedaban, e.lista.length]);
ok(await E(() => { const L = __BDB.session.weapons.suelo; return Object.values(L.libres).flat().every((v) => !v.root.visible); }), 'y sus mallas quedan libres para otra', await E(() => Object.fromEntries(Object.entries(__BDB.session.weapons.suelo.libres).map(([k, l]) => [k, l.length]))));
await mata(otra, 1.2); await S(900); await levanta(); await S(500);
// morir y reaparecer: se vuelve al equipo elegido
await E(() => { const P = __BDB.session.player; delete P.takeDamage; });
await E(() => { const w = __BDB.session.weapons, a = w.suelo.lista.find((x) => x.id !== w.def.id); w._cambia(a); w._setActive(w.current); });
await S(200); const cogida = (await est()).arma;
await E(() => { const s = __BDB.session; s.player.takeDamage(999, { attacker: s.bots.bots.find((b) => b.team !== s.player.team) }); }); await S(700);
ok(await E(() => !__BDB.session.player.alive), 'el jugador muere'); await E(() => { const s = __BDB.session, q = s.match.pickSpawn(s.player); s.player.respawn(q.position.clone(), q.yaw); }); await S(900);
e = await est(); ok(e.arma === inicial && cogida !== inicial, 'al reaparecer lleva su arma de siempre', [cogida, e.arma]);
const fuga = await E(async () => { __BDB.endSession(); await new Promise((r) => { setTimeout(r, 300); }); let k = 0; __BDB_ENGINE.scene.traverse((o) => { if (/^tp_/.test(o.name)) k++; }); return k; }); ok(fuga === 0, 'al acabar no queda ninguna en la escena', fuga);
ok(!errores.length, 'sin errores en la consola', [...new Set(errores)].slice(0, 5).map((t) => t.slice(0, 300)));
await Promise.race([nav.close(), S(4000)]);
console.log(`[armas_suelo ${mapa}] ${n - mal}/${n} en ${((performance.now() - T0) / 1000).toFixed(0)} s`);
process.exit(mal ? 1 : 0);
