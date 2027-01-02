// El juego de principio a fin solo con el mando: sin ?dev=1 y sin un clic ni una tecla. Cada paso se comprueba con el estado real de la partida
// (dónde está el jugador, balas, arma, ajustes guardados), no con que no haya errores.
//   node tools/test/mando.mjs vuelta [perfil]     menú → Ajustes → Mando → Armamento → otro mapa → partida → pausa → morir → fin → menú → otra partida
//   node tools/test/mando.mjs esencial [perfil]   menú → partida → todos los botones → pausa → fin → menú   (perfiles de mando_falso.mjs)
//   node tools/test/mando.mjs raro [perfil]       mando desconocido (raro o raro-ejes): se asignan los botones desde los menús, sin ratón, y se juega
//   node tools/test/mando.mjs casos [perfil]      ya encendido al cargar, A mantenida, gatillo al pausar, deriva, desconexión, teclado y vuelta
//   node tools/test/mando.mjs coste [perfil]      lo que cuesta cada lectura del mando
// Opciones: --out carpeta (capturas) · --map id (mapa con el que se abre; sin él, el menú sale sin mapa y se carga al desplegar. En casos y coste, calle_del_sol) · --otro id (el que se elige en el menú) · --base http://… (servidor ya abierto)
//           --toque ms (en «raro», cuánto se mantiene cada botón al asignarlo: 230, como una persona)
// El navegador de verdad da el sonido y la captura del ratón con un botón del mando; con uno simulado no se puede comprobar.
import puppeteer from 'puppeteer-core';
import fs from 'node:fs';
import path from 'node:path';
import { servir } from './servidor.mjs';
import { ponMandoFalso } from './mando_falso.mjs';

const args = process.argv.slice(2), sueltos = args.filter((a, i) => !a.startsWith('--') && !args[i - 1]?.startsWith('--'));
const opt = (k, d) => { const i = args.indexOf('--' + k); return i < 0 ? d : args[i + 1]; };
const [que = 'vuelta', pedido] = sueltos, perfil = pedido || (que === 'raro' ? 'raro' : 'xbox');
const toque = Number(opt('toque', 230)), out = opt('out', null), mapa = opt('map', ['casos', 'coste'].includes(que) ? 'calle_del_sol' : ''), otro = opt('otro', 'albanchez');
const conVibracion = ['xbox', 'ps5'].includes(perfil);
const { base } = await servir(opt('base', null)), direccion = `${base}/?quality=low${mapa && `&map=${mapa}`}`;

let n = 0, mal = 0, nFoto = 0;
const corto = (v) => (typeof v === 'string' ? v : JSON.stringify(v, (k, x) => (typeof x === 'number' ? +x.toFixed(3) : x)));
const ok = (c, t, v) => { n++; if (!c) mal++; console.log(`${c ? '  bien' : ' FALLA'}  ${t}${v === undefined ? '' : ` · ${corto(v)}`}`); return !!c; };
const parte = (t) => console.log(`— ${t} (${((performance.now() - T0) / 1000).toFixed(0)} s)`);
const T0 = performance.now();

const nav = await puppeteer.launch({ executablePath: '/usr/bin/chromium', headless: 'new', protocolTimeout: 280000, defaultViewport: { width: 1280, height: 720 },
  args: ['--use-angle=gl', '--ignore-gpu-blocklist', '--enable-gpu', '--autoplay-policy=no-user-gesture-required', '--disable-background-timer-throttling',
    '--disable-renderer-backgrounding', '--enable-precise-memory-info', '--window-size=1280,720'] });
const page = await nav.newPage(), errores = [];
page.on('console', (m) => { const t = m.text(); if (m.type() === 'error' && !/Failed to load resource/.test(t)) errores.push(t); if (/^\[mando\]/.test(t)) console.log('       ', t); });
page.on('pageerror', (e) => errores.push(e.stack || e.message));
await ponMandoFalso(page);
await page.evaluateOnNewDocument(() => { // clics y teclas de verdad: con el mando no tiene que haber ninguno
  window.__AJENOS = [];
  for (const t of ['keydown', 'mousedown', 'pointerdown', 'click', 'wheel']) window.addEventListener(t, (e) => { if (e.isTrusted) window.__AJENOS.push(t); }, true);
});

const S = (ms) => new Promise((r) => { setTimeout(r, ms); });
const E = (f, ...a) => page.evaluate(f, ...a);
const M = (k, ...a) => E((q, z) => window.__MANDO[q](...z), k, a);
let cambio = {}; // mando sin asignar: qué botón de verdad hace de cada uno
/** Pulsa y suelta: ms como poco, y lo bastante para que el juego lo lea aunque vaya a tirones (cargando por detrás, un toque corto se puede perder). */
const P = async (k, ms = 80) => {
  await E(async (b, t) => {
    const F = window.__MANDO, m = window.__BDB?.mando, espera = (q) => new Promise((ok) => { setTimeout(ok, q); });
    const lecturas = async (min) => { let l = 0; const quita = m?.alSondear(() => { l++; }), t0 = performance.now(); await espera(min); while (m && l < 3 && performance.now() - t0 < 3000) await espera(5); quita?.(); };
    F.baja(b); await lecturas(t); F.sube(b); await lecturas(50);
  }, cambio[k] || k, ms);
  await S(40);
};
const hasta = (f, ms = 3000, ...a) => page.waitForFunction(f, { timeout: ms, polling: 30 }, ...a).then(() => true, () => false);
const foto = async (nombre) => {
  if (!out) return;
  fs.mkdirSync(out, { recursive: true });
  await page.screenshot({ path: path.join(out, `${que}_${perfil}_${String(++nFoto).padStart(2, '0')}_${nombre}.jpg`), type: 'jpeg', quality: 82 });
};
const acaba = async () => {
  ok(!errores.length, 'sin errores en la consola', [...new Set(errores)].slice(0, 6).map((e) => e.slice(0, 300)));
  await nav.close();
  console.log(`[mando ${que} ${perfil}] ${n - mal}/${n} en ${((performance.now() - T0) / 1000).toFixed(0)} s`);
  process.exit(mal ? 1 : 0); // cierra también el servidor propio
};

/** Lo que de verdad está pasando. */
const est = () => E(() => {
  const j = window.__BDB, p = j?.session?.player, w = j?.session?.weapons?.state, m = j?.mando, $ = (s) => document.querySelector(s);
  return { state: j?.state, juega: !!m?.jugando, activo: !!m?.activo, con: !!m?.conectado, rec: !!m?.reconocido, entrada: document.documentElement.dataset.entrada, clic: $('#click-to-play').style.display === 'flex', lock: !!document.pointerLockElement,
    menu: !!$('.bdb-menu.open'), pausa: !!$('.bdb-pause.open'), panel: $('.bdb-panel h2')?.textContent || '', foco: ($('.nm-foco')?.textContent || '').trim().slice(0, 34), abajo: [...(window.__BDB_ENGINE?.input?.down || [])],
    mapa: j?.world?.id, modo: j?.session?.match?.mode?.id, fin: j?.session?.match?.state, t: window.__BDB_ENGINE?.time?.elapsed, sonido: !!m?.sonidoParado,
    p: p ? { x: p.position.x, y: p.position.y, z: p.position.z, yaw: p.yaw, pitch: p.pitch, v: Math.hypot(p.velocity.x, p.velocity.z), corre: p.sprinting, agachado: p.crouched, desliza: p.sliding, suelo: p.onGround, ads: p.adsFactor, vivo: p.alive, vida: p.health, alto: p.height } : null,
    w: w ? { id: w.weaponId, balas: w.ammo, cargador: w.magSize, reserva: w.reserve, recarga: w.reloading, granadas: w.grenades, cuchillo: w.knife, mira: w.scoped, aire: w.holdingBreath, fuego: w.fireMode } : null };
});

// -------------------------------------------------------------------- menús: solo cruceta y botones
/** Dónde está el foco y dónde lo que se busca: { sel, texto } o { fila } (el control de una línea de Ajustes). */
const donde = (q) => E(({ sel, texto, fila }) => {
  const mide = (e) => { const r = e.getBoundingClientRect(); return { x: r.left + r.width / 2, y: r.top + r.height / 2, h: r.height, w: r.width }; };
  const f = document.querySelector('.nm-foco'), seVe = (e) => e.getClientRects().length > 0, dice = (e) => e.textContent.toUpperCase();
  let e = null;
  if (fila) {
    const r = [...document.querySelectorAll('.bdb-row')].find((x) => x.querySelector('label')?.textContent.startsWith(fila));
    e = r?.querySelector('.bdb-seg .sel, input, [role="switch"]');
    if (r && f && r.contains(f)) e = f;
  } else e = [...document.querySelectorAll(sel)].find((x) => seVe(x) && (!texto || dice(x).includes(texto.toUpperCase())));
  return { f: f && mide(f), e: e && mide(e), ya: !!e && e === f };
}, q);
/** Lleva el foco hasta ahí como lo haría una persona: mirando hacia dónde cae. Devuelve cuántas pulsaciones ha costado, o −1. */
async function ve(q) {
  let atascos = 0;
  for (let i = 0; i < 40; i++) {
    const d = await donde(q);
    if (d.ya) return i;
    if (!d.e || !d.f) { await S(120); if (++atascos > 4) return -1; continue; }
    const dx = d.e.x - d.f.x, dy = d.e.y - d.f.y, alto = Math.abs(dy) > Math.min(d.e.h, d.f.h) * 0.6;
    const vertical = atascos % 2 ? !alto : alto;
    await P(vertical ? (dy > 0 ? 'DOWN' : 'UP') : (dx > 0 ? 'RIGHT' : 'LEFT'), 60);
    await S(vertical ? 180 : 60); // los paneles se desplazan con suavidad
    const l = await donde(q);
    if (!l.ya && l.f && Math.abs(l.f.x - d.f.x) + Math.abs(l.f.y - d.f.y) < 2 && Math.abs((l.e?.y ?? 0) - d.e.y) < 2) { if (++atascos > 5) return -1; } else atascos = 0;
  }
  return -1;
}
const elige = async (q, t) => { const c = await ve(q); if (!ok(c >= 0, `el mando llega a «${t || q.texto || q.fila}»`, c < 0 ? (await est()).foco : `${c} pulsaciones`)) await foto('no_llega'); await P('A'); await S(150); return c >= 0; };
const cargado = async () => { if (!(await hasta('window.__BDB_READY === true', 200000))) { ok(false, 'el juego carga'); await foto('no_carga'); await acaba(); } };
const enPartida = async () => {
  const si = await hasta('window.__BDB.state === "playing" && window.__BDB.mando.jugando', 200000);
  if (!si) { ok(false, 'se llega a la partida', await est()); await foto('no_empieza'); await acaba(); }
  await E(() => { // cuenta lo que pasa de verdad
    const b = window.__BDB_ENGINE.bus, c = (window.__PASA = {}), p = window.__BDB.session.player;
    if (!window.__CUENTA) { window.__CUENTA = true; for (const t of ['weapon:fire', 'weapon:melee', 'explosion', 'killstreak:activated', 'player:jump', 'player:spawn', 'player:death']) b.on(t, (e) => { if (e?.isPlayer !== false && (!e?.shooter || e.shooter.isPlayer)) window.__PASA[t] = (window.__PASA[t] || 0) + 1; }); }
    p._danyo ??= p.takeDamage; p.takeDamage = () => ({ killed: false }); // los enemigos siguen ahí, pero no estropean la medida
  });
  await S(500);
};
const pasa = (t) => E((k) => window.__PASA[k] || 0, t);

// -------------------------------------------------------------------- en partida
/** Gira con la palanca derecha hasta mirar hacia donde más sitio hay. Devuelve { queda: grados de error, libre: metros }. */
const encara = () => E(async () => {
  const p = window.__BDB.session.player, c = window.__BDB_ENGINE.collision, F = window.__MANDO, V = p.position.constructor, o = p.eyePosition.clone(), g = 57.2958;
  let yaw = 0, libre = 0;
  for (let i = 0; i < 36; i++) {
    const a = (i * Math.PI) / 18; let d = 60;
    for (const y of [-0.9, 0]) for (const s of [-0.3, 0.3]) d = Math.min(d, c.raycast(o.clone().add(new V(Math.cos(a) * s, y, -Math.sin(a) * s)), new V(-Math.sin(a), 0, -Math.cos(a)), 60, { solid: true })?.distance ?? 60);
    if (d > libre) { libre = d; yaw = a; }
  }
  const error = () => { const e = yaw - p.yaw; return Math.atan2(Math.sin(e), Math.cos(e)); };
  for (const t = performance.now(); performance.now() - t < 5000 && Math.abs(error()) > 0.03;) {
    const e = error(), x = Math.min(1, Math.max(0.28, Math.abs(e) * 1.1)) * -Math.sign(e);
    F.palanca('R', x, 0);
    await new Promise((r) => { requestAnimationFrame(r); });
  }
  F.palanca('R', 0, 0);
  await new Promise((r) => { setTimeout(r, 80); });
  return { queda: Math.abs(error()) * g, libre };
});
/** Salta con A y mide lo que sube. */
const salta = () => E(async (a) => { const p = window.__BDB.session.player, y = p.position.y; let alto = 0; window.__MANDO.baja(a); for (const t = performance.now(); performance.now() - t < 700;) { if (performance.now() - t > 80) window.__MANDO.sube(a); alto = Math.max(alto, p.position.y - y); await new Promise((r) => { requestAnimationFrame(r); }); } return alto; }, cambio.A || 'A');
const lejos = (a, b) => Math.hypot(a.x - b.x, a.z - b.z);

/** Todos los botones de la partida, uno a uno. */
async function acciones() {
  let e = await est(), a;
  ok(e.activo && e.entrada === 'mando' && !e.clic && !e.lock, 'jugando sin capturar el ratón y sin el aviso de hacer clic', { clic: e.clic, lock: e.lock });
  ok(await E(() => !!document.querySelector('.bdb-hud .con-mando, .con-mando')), 'el HUD enseña botones del mando');

  const c = await encara(); ok(c.queda < 6, 'mirar: la palanca derecha apunta a donde se quiere', c);
  e = await est(); await M('palanca', 'R', 0, -1); await S(250); await M('palanca', 'R', 0, 0); a = await est(); ok(a.p.pitch > e.p.pitch + 0.15, 'mirar: palanca arriba, mira arriba', a.p.pitch - e.p.pitch);
  await M('palanca', 'R', 0, 1); await S(250); await M('palanca', 'R', 0, 0); await S(60);

  a = await est(); await M('palanca', 'L', 0, -1); await S(900); e = await est(); await M('palanca', 'L', 0, 0);
  const de = -(e.p.x - a.p.x) * Math.sin(a.p.yaw) - (e.p.z - a.p.z) * Math.cos(a.p.yaw), anda = e.p.v;
  ok(de > 2, 'andar: palanca izquierda adelante', `${de.toFixed(1)} m a ${anda.toFixed(1)} m/s`); ok(!e.p.corre, 'andar no es correr'); await S(300);
  a = await est(); await M('palanca', 'L', 1, 0); await S(450); e = await est(); await M('palanca', 'L', 0, 0); ok(lejos(a.p, e.p) > 0.4 || e.p.v > 1, 'andar de lado', lejos(a.p, e.p)); await S(250);

  ok((a = await salta()) > 0.5, 'A: salta', a); await S(400);
  await P('B'); await S(250); ok((await est()).p.agachado, 'B: se agacha'); await P('B'); await S(250); ok(!(await est()).p.agachado, 'B otra vez: se levanta');

  await encara(); await M('palanca', 'L', 0, -1); await S(250); await P('LS', 60); await S(550); e = await est(); ok(e.p.corre && e.p.v > anda * 1.15, 'pulsar la palanca: corre', `${anda.toFixed(1)} → ${e.p.v.toFixed(1)} m/s`);
  await P('B', 60); ok((await est()).p.desliza || await hasta('window.__BDB.session.player.sliding', 200), 'B corriendo: se desliza'); await M('palanca', 'L', 0, 0); await S(1000);
  if ((await est()).p.agachado) await P('B'); await S(300);

  await M('baja', 'LT', 1); await S(700); e = await est(); ok(e.p.ads > 0.95, 'LT: apunta', e.p.ads); if (que !== 'casos') await foto('apuntando'); await M('sube', 'LT'); await S(600); ok((await est()).p.ads < 0.1, 'y al soltarlo deja de apuntar');

  e = await est(); const tiros = await pasa('weapon:fire'), vib = await E(() => window.__MANDO.vibraciones.length);
  await M('baja', 'RT', 1); await S(500); await M('sube', 'RT'); await S(120); a = await est();
  ok(a.w.balas < e.w.balas && (await pasa('weapon:fire')) > tiros, 'RT: dispara y bajan las balas', `${e.w.balas} → ${a.w.balas}`); await S(300); ok((await est()).w.balas === a.w.balas, 'al soltarlo deja de disparar');
  const v2 = await E(() => window.__MANDO.vibraciones.length); ok(conVibracion ? v2 > vib : v2 === vib, conVibracion ? 'vibra al disparar' : 'este mando no vibra y no pasa nada', v2 - vib);

  await P('X'); ok(await hasta('window.__BDB.session.weapons.state.reloading', 500), 'X: recarga'); await hasta('!window.__BDB.session.weapons.state.reloading', 8000); await S(150); e = await est();
  ok(e.w.balas >= e.w.cargador, 'cargador lleno', `${e.w.balas}/${e.w.cargador}`);

  a = e.w.id; await P('Y'); await S(1300); e = await est(); ok(e.w.id !== a, 'Y: cambia de arma', `${a} → ${e.w.id}`); await P('Y'); await S(1300); ok((await est()).w.id === a, 'Y otra vez: la de antes');
  await P('LEFT'); await S(1300); ok((await est()).w.id === 'bravo_pistol', 'cruceta ←: la secundaria'); await P('Y'); await S(1300);

  e = await est(); const b = await pasa('explosion'); await M('baja', 'RB'); await S(350); await M('sube', 'RB'); await S(1100); a = await est(); ok(a.w.granadas === e.w.granadas - 1, 'RB: lanza una granada', `${e.w.granadas} → ${a.w.granadas}`);
  ok(await hasta((k) => (window.__PASA.explosion || 0) > k, 5000, b), 'y explota');
  a = await pasa('weapon:melee'); await P('RS'); await S(250); ok((await pasa('weapon:melee')) > a, 'pulsar la palanca derecha: cuchillo'); await S(1200);

  await E(() => { const s = window.__BDB.session; s.killstreaks._grant(s.player, 'radar'); }); await S(200); a = await pasa('killstreak:activated'); if (que !== 'casos') await foto('racha');
  await P('LB'); await S(150); ok((await pasa('killstreak:activated')) === a + 1 && await E(() => { const s = window.__BDB.session; return !s.player.killstreaks.length && s.killstreaks.radarActive(s.match.mode.teams ? s.player.team : s.player); }), 'LB: usa la racha (radar encendido)');

  await M('baja', 'VIEW'); await S(250); ok(await E(() => document.querySelector('.h-board').classList.contains('on')), 'Vista: puntuaciones'); if (que !== 'casos') await foto('puntuaciones'); await M('sube', 'VIEW'); await S(200); ok(await E(() => !document.querySelector('.h-board').classList.contains('on')), 'y al soltarlo se quitan');
  ok(!(await est()).abajo.length, 'no queda nada pulsado', (await est()).abajo);
}

/** Pausa con Menu, un ajuste desde la pausa y seguir. */
async function pausa() {
  await P('MENU'); await S(250); let e = await est(); ok(e.state === 'paused' && e.pausa && !e.juega, 'Menu: pausa', e.state); ok(/Continuar/.test(e.foco), 'con el foco en Continuar', e.foco);
  const t = e.t; await S(400); ok((await est()).t === t, 'la partida está parada'); await foto('pausa');
  await elige({ sel: '.bdb-pause .m-item', texto: 'Ajustes' }, 'Ajustes'); e = await est(); ok(e.panel === 'Ajustes', 'Ajustes desde la pausa', e.panel);
  ok(await E(() => document.querySelector('.bdb-tab.sel')?.textContent === 'Mando' && document.querySelector('.bdb-pause .m-item.sel')?.textContent === 'Ajustes'), 'se abre en Mando, y el menú marca Ajustes');
  for (let i = 0; i < 5 && !(await E(() => document.querySelector('.bdb-tab.sel')?.textContent === 'Juego')); i++) { await P('LB'); await S(100); }
  const fov = await E(() => window.__BDB.settings.fov); ok((await ve({ fila: 'Campo de visión' })) >= 0, 'llega al campo de visión'); await P('RIGHT'); await S(100);
  const f = await E(() => [window.__BDB.settings.fov, window.__BDB_ENGINE.baseFov, JSON.parse(localStorage.getItem('bdb.settings.v1')).fov]); ok(f.every((x) => x === fov + 1), 'el ajuste se aplica en la partida y se guarda', [fov, ...f]); await P('LEFT');
  await P('B'); await S(200); e = await est(); ok(!e.panel && e.state === 'paused', 'B cierra los ajustes y sigue en pausa', [e.panel, e.foco]);
  const antes = await est(); await ve({ sel: '.bdb-pause .m-item', texto: 'Continuar' }); await P('A'); await S(500); e = await est();
  ok(e.state === 'playing' && e.juega && !e.clic && !e.lock, 'Continuar con A', [e.state, e.clic, e.lock]); ok(Math.abs(e.p.y - antes.p.y) < 0.05 && !e.abajo.length, 'y esa A no hace saltar');
  await P('MENU'); await S(200); await P('MENU'); await S(300); ok((await est()).state === 'playing', 'Menu pausa y Menu sigue');
  await P('MENU'); await S(200); await P('B'); await S(300); e = await est(); ok(e.state === 'playing' && !e.p.agachado, 'B también sigue, y no agacha');
}

/** Última baja de la partida, y vuelta al menú con A. */
async function fin() {
  await M('baja', 'RT', 1); // se acaba disparando, como suele pasar
  const r = await E(() => { const { match: m, player: p, combat: c } = window.__BDB.session; if (m.mode.teams) m.scores.A = m.mode.scoreLimit - 1; else p.kills = m.mode.scoreLimit - 1; const v = c.entities.find((x) => x !== p && x.alive && (!m.mode.teams || x.team !== p.team)); if (v && Number.isFinite(m.mode.scoreLimit)) c.applyDamage(p, v, 5000, { weaponId: 'toro_ar', zone: 'torso', point: v.position.clone() }); if (m.state === 'playing') { m.end(); return 'a la fuerza'; } return 'con la última baja'; });
  await S(500); let e = await est(); ok(e.state === 'ended', 'acaba la partida', r); await P('A'); await S(250); ok((await est()).state === 'ended', 'una A nada más acabar no se salta el resultado'); await foto('fin');
  ok(await E(() => { const b = document.querySelector('.e6'); return !!b && b.getClientRects().length > 0; }), 'el resultado dice «A Continuar»');
  await S(1200); await P('A', 120); await S(700); e = await est(); ok(e.state === 'menu' && e.menu, 'A: vuelve al menú', e.state); ok(!e.panel, 'y esa A no abre nada', e.panel); ok(/Jugar/.test(e.foco), 'con el foco en Jugar (el gatillo sigue apretado)', e.foco); await M('sube', 'RT'); await foto('menu_otra_vez');
}

/** Del menú a la partida sin más: A en Jugar, A en el mapa y A en Desplegar. mantiene: deja la última A apretada. */
async function despliega({ mantiene = false } = {}) {
  ok((await ve({ sel: '.bdb-menu .m-item', texto: 'Jugar' })) >= 0, 'foco en Jugar'); await P('A'); await S(400); let e = await est(); ok(e.panel === 'Jugar', 'A abre Jugar', e.foco);
  await P('A'); await S(250); ok(/Desplegar/.test((await est()).foco), 'A en el mapa ya marcado: pasa a Desplegar', (await est()).foco);
  if (mantiene) await M('baja', 'A'); else await P('A');
  await enPartida();
}
const nadieHaTocado = async () => { const l = await E(() => window.__AJENOS); ok(!l.length, 'ni un clic ni una tecla en todo el recorrido', l); };

// ==================================================================== recorridos
if (que === 'vuelta') {
  await page.goto(direccion, { waitUntil: 'domcontentloaded' }); await cargado(); await S(1200);
  parte('menú'); await M('conecta', perfil); await S(150); ok(!(await est()).con, 'sin pulsar nada, el navegador no enseña el mando'); await P('A'); await S(250);
  let e = await est(); ok(e.con && e.activo && e.rec && /Jugar/.test(e.foco) && !e.panel, 'el primer toque lo despierta y enseña el foco, sin elegir nada', [e.foco, e.panel]); await foto('menu');

  parte('Ajustes → Mando'); await elige({ sel: '.bdb-menu .m-item', texto: 'Ajustes' }, 'Ajustes'); ok(await E(() => document.querySelector('.bdb-tab.sel')?.textContent === 'Mando'), 'con el mando, Ajustes se abre en Mando');
  for (let i = 0; i < 5 && !(await E(() => document.querySelector('.bdb-tab.sel')?.textContent === 'Gráficos')); i++) { await P('RB'); await S(100); }
  ok(await E(() => document.querySelector('.nm-foco')?.matches('.bdb-seg .sel')), 'en Gráficos, el foco va a la calidad que está puesta', (await est()).foco);
  for (let i = 0; i < 5 && !(await E(() => document.querySelector('.bdb-tab.sel')?.textContent === 'Mando')); i++) { await P('RB'); await S(100); }
  ok(await E(() => document.querySelector('.bdb-tab.sel')?.textContent === 'Mando'), 'RB lleva a la pestaña Mando'); ok(await E(() => /listo para jugar/.test(document.querySelector('.ma-que')?.textContent || '')), 'dice que está listo para jugar', await E(() => document.querySelector('.ma-que h4')?.textContent)); await foto('ajustes_mando');
  ok(/Sensibilidad horizontal/.test(await E(() => document.querySelector('.nm-foco')?.closest('.bdb-row')?.textContent || '')), 'y el foco va a la sensibilidad, no a «Asignar botones»');
  const sens = () => E(() => [window.__BDB.settings.mando.sensX, window.__BDB.mando.ajustes.sensX, JSON.parse(localStorage.getItem('bdb.settings.v1'))?.mando?.sensX]);
  ok((await ve({ fila: 'Sensibilidad horizontal' })) >= 0, 'llega a la sensibilidad'); await P('RIGHT'); await P('RIGHT'); let v = await sens(); ok(v.every((x) => Math.abs(x - 1.1) < 1e-6), 'cruceta → la sube, se aplica y se guarda', v); await P('LEFT'); await P('LEFT');
  await M('baja', 'RIGHT'); await S(1500); await M('sube', 'RIGHT'); v = await sens(); ok(v[0] > 1.3, 'mantener la cruceta sigue subiendo', v[0]); await M('palanca', 'L', -1, 0); await hasta('window.__BDB.settings.mando.sensX < 1.02', 4000); await M('palanca', 'L', 0, 0); await S(100); while ((await sens())[0] < 0.99) await P('RIGHT');
  ok((await ve({ fila: 'Invertir eje vertical' })) >= 0, 'llega a invertir el eje'); await P('A'); ok(await E(() => window.__BDB.mando.ajustes.invertirY === true), 'A lo enciende'); await P('A'); ok(await E(() => window.__BDB.mando.ajustes.invertirY === false), 'y lo apaga');
  ok((await ve({ fila: 'Esquema' })) >= 0, 'llega al esquema'); await P('RIGHT'); await P('A'); v = await E(async () => { const { KEYMAP } = await import('/src/config.js'); return [window.__BDB.mando.ajustes.esquema, KEYMAP.crouch.at(-1), KEYMAP.melee.at(-1)]; }); ok(v.join() === 'tactico,PadRS,PadB', 'esquema táctico: agacharse y cuchillo cambiados', v); await P('LEFT'); await P('A'); ok(await E(() => window.__BDB.mando.ajustes.esquema === 'normal'), 'y de vuelta al normal');
  ok((await ve({ sel: '.bdb-panel .bdb-btn', texto: 'Probar botones' })) >= 0, 'llega a Probar botones'); await P('A'); await S(150); await M('baja', 'DOWN'); await M('baja', 'Y'); await S(200);
  v = await E(() => [...document.querySelectorAll('.ma-dibujo [data-p].on')].map((x) => x.dataset.p).sort().join()); ok(v === 'PadDown,PadY', 'se encienden en el dibujo y el menú no se mueve', [v, (await est()).foco]); await foto('probar_botones'); await M('suelta'); await S(80); await M('baja', 'B'); await S(1250); await M('sube', 'B'); await S(150); e = await est(); ok(e.panel === 'Ajustes' && await E(() => !document.querySelector('[data-captura]')), 'mantener B termina la prueba sin cerrar los ajustes', e.panel);
  await elige({ sel: '.bdb-panel .bdb-btn', texto: 'Asignar botones' }, 'Asignar botones'); await P('A'); await S(300); ok(await E(() => /1 de 20/.test(document.querySelector('.ma-paso')?.textContent) && !document.querySelector('.nm-foco')), 'asignando, ningún botón de la tarjeta parece enfocado');
  await M('baja', 'B'); await S(1900); ok(await E(() => !document.querySelector('.ma-asigna')), 'mantener un botón sale de asignar'); await M('sube', 'B'); await S(200); e = await est(); ok(e.panel === 'Ajustes' && await E(() => !Object.keys(window.__BDB.mando.ajustes.asignaciones).length), 'sin cambiar nada ni cerrar los ajustes', e.panel);
  await P('B'); await S(200); e = await est(); ok(!e.panel && /Ajustes/.test(e.foco), 'B vuelve al menú, con el foco en Ajustes', e.foco);

  parte('Armamento'); await elige({ sel: '.bdb-menu .m-item', texto: 'Armamento' }, 'Armamento'); ok((await est()).panel === 'Armamento', 'abre Armamento'); await elige({ sel: '.bdb-wpn', texto: 'Subfusil' }, 'el subfusil');
  v = await E(() => [document.querySelector('.bdb-wpn.sel .w-n')?.textContent, JSON.parse(localStorage.getItem('bdb.loadout.v1'))?.primary]); ok(v[1] === 'chispa_smg', 'arma cambiada y guardada', v); await foto('armamento'); await P('B'); await S(200);

  parte('Jugar en otro mapa'); await elige({ sel: '.bdb-menu .m-item', texto: 'Jugar' }, 'Jugar'); await S(400); const nombre = await E((id) => [...document.querySelectorAll('.bdb-mapcard')].map((c) => [c.querySelector('img')?.src || '', c.querySelector('.mp-n').textContent]).find(([s]) => s.includes(id))?.[1], otro);
  await elige({ sel: '.bdb-mapcard', texto: nombre || otro }, nombre || otro); e = await est(); ok(/Desplegar/.test(e.foco) && await E((id) => window.__BDB.menu.map === id, otro), 'mapa marcado y foco en Desplegar', e.foco); await foto('otro_mapa'); await P('A'); await S(600); await foto('cargando');
  await enPartida(); e = await est(); ok(e.mapa === otro && e.modo === 'tdm' && e.w.id === 'chispa_smg', 'partida en el mapa elegido y con el arma elegida', [e.mapa, e.modo, e.w.id]); await foto('partida');
  parte('la partida'); await acciones(); parte('pausa'); await pausa();

  parte('morir y volver'); await M('palanca', 'L', 0, -1); await M('baja', 'RT', 1); await S(150); await E(() => { const p = window.__BDB.session.player; p.takeDamage = p._danyo; p.invulnerableUntil = 0; const x = window.__BDB.session.combat.entities.find((q) => q.team === 'B'); p.takeDamage(1000, { attacker: x, weaponId: 'toro_ar' }); p.takeDamage = () => ({ killed: false }); });
  await S(700); e = await est(); ok(!e.p.vivo && e.state === 'playing', 'muerto, sin salir de la partida', e.p.vida); await foto('muerto'); for (const k of ['A', 'X', 'Y']) await P(k); ok(await hasta('window.__BDB.session.player.alive', 9000), 'reaparece'); await M('sube', 'RT'); await M('palanca', 'L', 0, 0); await S(500);
  e = await est(); await encara(); const q = await est(); await M('palanca', 'L', 0, -1); await S(700); v = await est(); await M('palanca', 'L', 0, 0); ok(e.p.vida === 100 && lejos(q.p, v.p) > 1.5, 'y se vuelve a mover', lejos(q.p, v.p)); const bal = v.w.balas; await M('baja', 'RT', 1); await S(300); await M('sube', 'RT'); ok((await est()).w.balas < bal, 'y a disparar');
  parte('fin de partida'); await fin();

  parte('segunda partida, otro modo y otra arma'); await P('A'); await S(400); await P('X'); await S(250); ok((await est()).panel === 'Armamento', 'X desde Jugar: Armamento'); await elige({ sel: '.bdb-wpn', texto: 'francotirador' }, 'el de francotirador'); await P('B'); await S(300); ok((await est()).panel === 'Jugar', 'B vuelve a Jugar');
  await elige({ sel: '.bdb-card', texto: 'Todos contra todos' }, 'Todos contra todos'); ok(await ve({ sel: '.bdb-go' }) >= 0, 'foco en Desplegar'); await P('A'); await enPartida(); e = await est(); ok(e.modo === 'ffa' && e.w.id === 'halcon_sr' && e.p.vivo, 'segunda partida: todos contra todos y fusil de precisión', [e.modo, e.w.id, e.mapa]);
  await M('baja', 'LT', 1); await S(1100); ok((await est()).w.mira, 'LT: mira telescópica'); await M('baja', 'LS'); await S(300); ok((await est()).w.aire, 'pulsar la palanca: aguanta la respiración'); await foto('mira'); await M('sube', 'LS'); v = (await est()).w.balas; await P('RT', 120); await S(200); ok((await est()).w.balas === v - 1, 'dispara con la mira'); await M('sube', 'LT'); await S(400);
  const s0 = await est(); await encara(); await M('palanca', 'L', 0, -1); await S(700); await M('palanca', 'L', 0, 0); ok(lejos(s0.p, (await est()).p) > 1.2, 'se mueve');
  await P('MENU'); await S(250); await elige({ sel: '.bdb-pause .m-item', texto: 'Salir' }, 'Salir al menú'); ok(/Seguir/.test((await est()).foco), 'pregunta antes, con el foco en Seguir jugando', (await est()).foco); await P('B'); await S(200); ok((await est()).state === 'paused', 'B: no se sale');
  await elige({ sel: '.bdb-pause .m-item', texto: 'Salir' }, 'Salir al menú'); await elige({ sel: '.bdb-confirm button', texto: 'Abandonar' }, 'Abandonar'); await S(600); e = await est(); ok(e.state === 'menu' && e.menu && !e.panel && /Jugar/.test(e.foco), 'Abandonar: al menú', [e.state, e.foco]);
  await nadieHaTocado(); await acaba();
}

if (que === 'esencial') {
  await page.goto(direccion, { waitUntil: 'domcontentloaded' }); await cargado(); await S(1000); await M('conecta', perfil); await P('A'); await S(250); let e = await est(); ok(e.con && e.rec && e.activo && !!e.foco, 'conectado y reconocido', e.foco);
  // cada botón, el suyo
  await E(() => { window.__BDB.navega.raiz.dataset.captura = ''; }); const malos = [];
  for (const [k, c] of Object.entries({ A: 'PadA', B: 'PadB', X: 'PadX', Y: 'PadY', LB: 'PadLB', RB: 'PadRB', LT: 'PadLT', RT: 'PadRT', VIEW: 'PadView', MENU: 'PadMenu', LS: 'PadLS', RS: 'PadRS', UP: 'PadUp', DOWN: 'PadDown', LEFT: 'PadLeft', RIGHT: 'PadRight' })) {
    await M('baja', k); await hasta((x) => window.__BDB.mando.mantiene(x), 600, c); const r = await E(() => ['PadA', 'PadB', 'PadX', 'PadY', 'PadLB', 'PadRB', 'PadLT', 'PadRT', 'PadView', 'PadMenu', 'PadLS', 'PadRS', 'PadUp', 'PadDown', 'PadLeft', 'PadRight'].filter((x) => window.__BDB.mando.mantiene(x)).join()); if (r !== c) malos.push([k, r]); await M('sube', k); await S(50);
  }
  ok(!malos.length, 'los 16 botones, cada uno el suyo', malos); await E(() => { delete window.__BDB.navega.raiz.dataset.captura; }); await S(150);
  await despliega(); await acciones(); await pausa(); await fin(); await nadieHaTocado(); await acaba();
}

if (que === 'raro') {
  await page.goto(direccion, { waitUntil: 'domcontentloaded' }); await cargado(); await S(1000); await M('conecta', perfil); await P('A'); await S(700);
  let e = await est(); ok(e.con && !e.rec, 'conectado, sin reconocer', e.foco); ok(await E(() => /sin reconocer/i.test(document.querySelector('.av-tarjeta')?.textContent || '')), 'sale el aviso para asignar los botones'); await foto('aviso');
  // Sin asignar, el juego toma por A el primer botón, que en este mando es el de arriba (Y), y por X e Y los otros dos
  if (perfil === 'raro') cambio = { A: 'Y', X: 'A', Y: 'X' };
  const antes = (await est()).foco; await P('DOWN'); ok((await est()).foco !== antes, 'la cruceta ya mueve el foco', [antes, (await est()).foco]);
  await elige({ sel: '.av-tarjeta button', texto: 'Asignar' }, 'Asignar botones, en el aviso'); await S(200); e = await est(); ok(e.panel === 'Ajustes' && await E(() => document.querySelector('.bdb-tab.sel')?.textContent === 'Mando'), 'abre Ajustes → Mando', e.panel);
  await elige({ sel: '.bdb-panel .bdb-btn', texto: 'Asignar botones' }, 'Asignar botones'); await S(200); ok(/Empezar/.test((await est()).foco), 'foco en Empezar', (await est()).foco); await foto('asignar'); await P('A', 120); await S(300);
  const pasos = ['A', 'B', 'X', 'Y', 'LB', 'RB', 'LT', 'RT', 'VIEW', 'MENU', 'UP', 'DOWN', 'LEFT', 'RIGHT', 'LS', 'RS', ['L', 1, 0], ['L', 0, -1], ['R', 1, 0], ['R', 0, -1]];
  let i = 0, dejado = false;
  for (; i < pasos.length; i++) {
    if (i === 4 && !dejado) { // a medias, se mantiene un botón para dejarlo, y se sigue
      dejado = true; const lleva = cambio; await M('baja', 'LB'); await S(1900); await M('sube', 'LB'); await S(200); ok(/Lo dejas/.test(await E(() => document.querySelector('.ma-asigna h4')?.textContent)) && /Seguir/.test((await est()).foco), 'manteniendo un botón pregunta si se deja', (await est()).foco); await foto('lo_dejas'); await P('A', 100); cambio = lleva; await S(200);
      ok(/· 5 de/.test(await E(() => document.querySelector('.ma-paso')?.textContent)), 'y al seguir, vuelve a pedir ese mismo', await E(() => document.querySelector('.ma-paso')?.textContent));
    }
    const k = pasos[i], hay = await E(() => document.querySelector('.ma-paso')?.textContent); if (!new RegExp(`· ${i + 1} de`).test(hay || '')) break;
    if (Array.isArray(k)) await M('palanca', ...k); else await M('baja', k);
    await S(toque); if (Array.isArray(k)) await M('palanca', k[0], 0, 0); else await M('sube', k); if (i === 9) await foto('asignando');
    await hasta((t) => document.querySelector('.ma-paso')?.textContent !== t, 1500, hay); await S(60);
  }
  ok(i === pasos.length, 'los 20 pasos, uno detrás de otro', [i, await E(() => document.querySelector('.ma-asigna p')?.textContent)]); cambio = {}; await foto('asignado');
  await S(300); e = await est(); ok(e.rec, 'ya se reconoce'); await P('A'); await P('DOWN'); await S(150); ok(await E(() => /Pruébalo/.test(document.querySelector('.ma-asigna h4')?.textContent || '')), 'probando, la A no lo cierra');
  await M('baja', 'X'); await S(150); ok(await E(() => [...document.querySelectorAll('.ma-asigna [data-p].on')].map((x) => x.dataset.p).join() === 'PadX'), 'se enciende el que toca'); await M('sube', 'X'); await S(80); await M('baja', 'B'); await S(1250); await M('sube', 'B'); await S(200);
  e = await est(); ok(/Está bien/.test(e.foco), 'mantener B acaba la prueba: foco en Está bien', e.foco); await P('A'); await S(250);
  if (!ok(await E(() => !document.querySelector('.ma-asigna')), 'y la A nueva lo cierra')) { console.log('        sin tocar nada se lee:', corto(await E(() => ['PadUp', 'PadDown', 'PadLeft', 'PadRight', 'PadLT', 'PadRT'].filter((c) => window.__BDB.mando.mantiene(c)))), corto(await E(() => window.__BDB.mando.ajustes.asignaciones))); await acaba(); }
  ok(await E(() => Object.keys(JSON.parse(localStorage.getItem('bdb.settings.v1')).mando.asignaciones).length === 1), 'guardado para ese mando'); await P('B'); await S(250); ok(!(await est()).panel, 'la B nueva vuelve al menú', (await est()).panel);
  await despliega(); await acciones(); await pausa(); await fin();
  // Al volver otro día se acuerda
  await page.reload({ waitUntil: 'domcontentloaded' }); await cargado(); await S(800); await M('conecta', perfil); await P('A'); await S(600); e = await est(); ok(e.rec && await E(() => !document.querySelector('.av-tarjeta')), 'al volver a cargar, sigue asignado y no avisa', e.foco); await P('A'); await S(300); ok((await est()).panel === 'Jugar', 'y la A es la A', (await est()).panel);
  await nadieHaTocado(); await acaba();
}

if (que === 'casos') {
  parte('mando ya encendido antes de cargar, con la A apretada todo el rato'); const previo = await page.evaluateOnNewDocument((p) => { window.__MANDO.conecta(p); window.__MANDO.baja('A'); }, perfil);
  await page.goto(direccion, { waitUntil: 'domcontentloaded' }); await S(1500); ok(await E(() => document.documentElement.dataset.entrada === 'mando' && window.__BDB_READY !== true), 'reconocido mientras carga'); await foto('cargando');
  await cargado(); await S(1000); let e = await est(), v; ok(e.con && e.activo && e.menu && !e.panel && /Jugar/.test(e.foco), 'llega al menú con foco, y la A apretada no elige nada', [e.foco, e.panel]); await M('sube', 'A'); await S(150); await P('A'); await S(300); ok((await est()).panel === 'Jugar', 'al soltarla y pulsar, sí', (await est()).panel); await P('B'); await S(200);
  await page.removeScriptToEvaluateOnNewDocument(previo.identifier);

  parte('deriva de 0,08 en el menú'); v = (await est()).foco; await M('palanca', 'L', 0.08, 0.08); await S(1500); ok((await est()).foco === v, 'no mueve el foco', (await est()).foco); await M('palanca', 'L', 0, 0);

  parte('A apretada al empezar la partida'); await despliega({ mantiene: true }); e = await est(); const y0 = e.p.y, saltos = await pasa('player:jump'); await S(900); e = await est(); ok(e.juega && Math.abs(e.p.y - y0) < 0.05 && (await pasa('player:jump')) === saltos && !e.abajo.includes('PadA'), 'no salta', e.p.y - y0); await M('sube', 'A'); await S(120); v = await salta(); ok(v > 0.5, 'soltando y pulsando, salta', v); await S(500);

  parte('deriva de 0,08 jugando'); await S(1500);
  const deriva = async (l, x, y) => { const a = await est(); await M('palanca', l, x, y); await S(1000); const b = await est(); await S(2500); const c = await est(); await S(2000); const d = await est(); await M('palanca', l, 0, 0); await S(700); return { giro1s: Math.abs(b.p.yaw - a.p.yaw) * 57.3, giro3s: Math.abs(c.p.yaw - a.p.yaw) * 57.3, giroLuego: Math.abs(d.p.yaw - c.p.yaw) * 57.3, anda1s: lejos(a.p, b.p), anda3s: lejos(a.p, c.p), andaLuego: lejos(c.p, d.p), inclina: Math.abs(d.p.pitch - a.p.pitch) * 57.3 }; };
  // En los Xbox por Bluetooth en Linux el sistema ya quita un 12,5 %: ahí 0,08 es casi un 20 % de deriva, y para no perder finura al apuntar se tarda 2 s en darla por tal
  const quitado = await E(() => window.__BDB.mando._f.nucleo); v = await deriva('R', 0.08, 0); ok(quitado ? v.giro3s < 6 && v.giroLuego < 0.05 : v.giro3s < 0.2 && v.giroLuego < 0.05, quitado ? 'palanca derecha: la vista se para sola a los 2 s (grados)' : 'palanca derecha: la vista no se mueve sola (grados)', v);
  v = await deriva('L', 0.08, 0); ok(v.anda3s < 0.05 && v.andaLuego < 0.02, 'palanca izquierda: no anda solo (metros)', v);
  v = await deriva('L', 0.06, 0.06); ok(v.anda3s < 0.05 && v.andaLuego < 0.02, 'lo mismo en diagonal', v);

  parte('gatillo mantenido al pausar'); await E(() => { window.__BDB.session.weapons.slot.ammo = 30; }); await M('baja', 'RT', 1); await S(300); await P('MENU'); await S(200); e = await est(); ok(e.state === 'paused' && e.w.balas < 30, 'pausa disparando', e.w.balas); v = e.w.balas; await S(500); ok((await est()).w.balas === v, 'en pausa no dispara');
  await P('A'); await S(700); e = await est(); ok(e.state === 'playing' && e.w.balas === v, 'al continuar con el gatillo aún apretado no dispara solo', [e.state, v, e.w.balas]); await M('sube', 'RT'); await S(120); await M('baja', 'RT', 1); await S(300); await M('sube', 'RT'); ok((await est()).w.balas < v, 'soltando y apretando, sí');
  await M('baja', 'LT', 1); await S(600); await P('MENU'); await S(200); await P('A'); await S(700); ok((await est()).p.ads < 0.1, 'lo mismo con el de apuntar', (await est()).p.ads); await M('sube', 'LT'); await S(120); await M('baja', 'LT', 1); await S(600); ok((await est()).p.ads > 0.9, 'y vuelve a apuntar'); await M('sube', 'LT'); await S(500);

  parte('se desconecta andando y disparando'); await encara(); await E(() => { window.__BDB.session.weapons.slot.ammo = 30; }); await M('palanca', 'L', 0, -1); await M('baja', 'RT', 1); await S(300); await M('desconecta'); await S(700); e = await est(); ok(e.state === 'paused' && !e.con && !e.abajo.length && !e.activo, 'pausa y no queda nada pulsado', [e.state, e.abajo]); ok(await E(() => /desconectado/i.test(document.querySelector('.bdb-pause').textContent)), 'la pausa lo dice'); await foto('desconectado');
  v = e.w.balas; await S(500); await M('conecta', perfil); await P('A'); await S(300); e = await est(); ok(e.con && e.activo && e.w.balas === v, 'vuelve con cualquier botón', e.state); let toques = 1; while (toques < 4 && (await est()).state !== 'playing') { await P('A'); await S(350); toques++; }
  e = await est(); ok(e.state === 'playing' && e.juega && !e.clic && !e.lock, `y se sigue jugando (${toques} toques de A)`, [e.state, e.clic]); v = await est(); await encara(); v = await est(); await M('palanca', 'L', 0, -1); await S(700); e = await est(); await M('palanca', 'L', 0, 0); ok(lejos(v.p, e.p) > 1.5, 'se mueve', lejos(v.p, e.p));

  parte('teclado a mitad de partida y vuelta'); await encara(); v = await est(); await page.keyboard.down('KeyW'); await S(700); e = await est(); await page.keyboard.up('KeyW'); ok(!e.activo && e.entrada === 'teclado' && lejos(v.p, e.p) > 1.5, 'con W anda y manda el teclado', [e.entrada, lejos(v.p, e.p)]); await S(500); e = await est(); ok(e.state === 'playing' && (e.lock || e.clic), 'ratón capturado, o el aviso para hacer clic', [e.lock, e.clic]);
  ok(await E(() => !document.querySelector('.h-kbd .con-mando') && ![...document.querySelectorAll('[data-tecla]')].some((k) => k.classList.contains('con-mando'))), 'el HUD vuelve a enseñar teclas'); if (e.clic) { await page.mouse.click(640, 360); await S(500); }
  await M('palanca', 'R', 0.7, 0); await S(300); await M('palanca', 'R', 0, 0); e = await est(); ok(e.activo && e.entrada === 'mando' && e.state === 'playing' && !e.clic, 'mover una palanca devuelve el mando', [e.entrada, e.clic]); v = e.w.balas; await M('baja', 'RT', 1); await S(300); await M('sube', 'RT'); ok((await est()).w.balas < v, 'y dispara');
  await P('MENU'); await S(300); e = await est(); ok(e.state === 'paused' && !e.lock && /Continuar/.test(e.foco), 'Menu pausa, suelta el ratón y hay foco', [e.state, e.lock, e.foco]); await P('A'); await S(500); e = await est(); ok(e.state === 'playing' && !e.clic, 'A: sigue', [e.state, e.clic]);

  parte('se desconecta en el resultado y en el menú'); await E(() => window.__BDB.session.match.end()); await S(600); await M('desconecta'); await S(500); await M('conecta', perfil); await P('B'); await S(1300); ok((await est()).state === 'ended', 'sigue el resultado'); await P('A'); await S(700); e = await est(); ok(e.state === 'menu' && /Jugar/.test(e.foco), 'A: al menú', [e.state, e.foco]);
  await M('desconecta'); await S(600); e = await est(); ok(!e.activo && e.menu, 'sin mando, el menú sigue'); await M('conecta', perfil); await P('B'); await S(300); await P('A'); await S(300); ok((await est()).panel === 'Jugar', 'al volver, B lo despierta y A abre Jugar', [(await est()).panel, (await est()).foco]);
  await acaba();
}

if (que === 'coste') {
  await page.goto(direccion, { waitUntil: 'domcontentloaded' }); await cargado(); await S(800); await M('conecta', perfil); await P('A'); await S(300);
  /** µs por lectura, sin contar lo que tarda el propio mando de mentira, y basura que deja con un mando que no crea objetos. */
  const mide = (donde_) => E(async (nombre) => {
    const m = window.__BDB.mando, N = 4000, rep = 5, med = (l) => l.sort((a, b) => a - b)[l.length >> 1], corre = (f) => med(Array.from({ length: rep }, () => { const t = performance.now(); for (let i = 0; i < N; i++) f(); return ((performance.now() - t) / N) * 1000; }));
    const falso = Navigator.prototype.getGamepads, lee = corre(() => navigator.getGamepads()), todo = corre(() => m.sondea(0));
    const fijo = navigator.getGamepads(); Navigator.prototype.getGamepads = () => fijo; const solo = corre(() => m.sondea(0));
    const a = performance.memory?.usedJSHeapSize || 0; for (let i = 0; i < N; i++) m.sondea(0); const basura = ((performance.memory?.usedJSHeapSize || 0) - a) / N; Navigator.prototype.getGamepads = falso;
    // y tal como se juega, fotograma a fotograma
    const real = m.sondea, l = []; m.sondea = function sondea(dt) { const t = performance.now(); real.call(this, dt); l.push(performance.now() - t); }; const f0 = window.__BDB_ENGINE.time.frame, t0 = performance.now(); await new Promise((r) => { setTimeout(r, 3000); }); delete m.sondea;
    return { nombre, us: +solo.toFixed(1), conMandoFalso: +todo.toFixed(1), soloElFalso: +lee.toFixed(1), bytesPorLectura: Math.round(basura), msMediaEnJuego: +(l.reduce((x, y) => x + y, 0) / l.length).toFixed(4), msPeorEnJuego: +Math.max(...l).toFixed(2), fps: Math.round((window.__BDB_ENGINE.time.frame - f0) / ((performance.now() - t0) / 1000)) };
  }, donde_);
  const r = [await mide('menú')]; await ve({ sel: '.bdb-menu .m-item', texto: 'Ajustes' }); await P('A'); for (let i = 0; i < 3; i++) await P('RB'); await S(200); r.push(await mide('Ajustes → Mando')); await P('B'); await S(200); await despliega(); await S(1500);
  await M('palanca', 'R', 0.3, 0); await M('palanca', 'L', 0, -0.4); r.push(await mide('jugando, con las dos palancas')); await M('suelta'); await M('desconecta'); await S(700); await E(() => window.__BDB.resume()); await S(300); r.push(await mide('jugando sin mando'));
  for (const x of r) console.log('       ', JSON.stringify(x)); ok(r[2].us < 100 && r[2].msMediaEnJuego < 0.2, 'jugando cuesta menos de 0,1 ms por fotograma', r[2].us); ok(r[2].bytesPorLectura < 400, 'y casi no deja basura', r[2].bytesPorLectura);
  await acaba();
}

console.log(`no conozco «${que}»: vuelta, esencial, raro, casos o coste`);
await nav.close();
process.exit(2);
