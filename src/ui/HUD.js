// HUD de Battle de Barrio (DOM/CSS sobre el canvas). Todo en español.
//   const hud = new HUD({ engine, bus, player, weapons, match, world }); hud.show(); hud.update(dt); hud.dispose();
// Retícula dinámica (dispersión real), marcas de impacto (normal/cabeza/baja), munición, salud, indicadores de
// daño direccionales, granadas cercanas, feed de bajas, +puntos, marcador con colores de equipo y reloj,
// minimapa (aliados, disparos enemigos, radar CHIVATO), tabla (Tab), muerte con cuenta atrás, final de partida,
// rachas de bajas (tarjetas + inventario junto a la munición), marca y nombre de los compañeros a la vista,
// avisos del mando y guía de la primera partida con él. Las teclas y los botones que se enseñan los dibuja glifos.js.
import * as THREE from 'three/webgpu';
import { el, uiRoot, fmtTime, esc, TEAM_UI } from './dom.js';
import { icon, weaponIcon } from './icons.js';
import { tecla, boton, enlazaGlifos } from './glifos.js';
import { Minimap } from './hud/Minimap.js';
import { KillFeed } from './hud/KillFeed.js';
import { Scoreboard } from './hud/Scoreboard.js';
import { TeamMarks } from './hud/TeamMarks.js';
import { weaponDisplayName, WEAPONS } from '../weapons/WeaponDefs.js';
import { KILLSTREAKS } from '../game/Killstreaks.js';

const DEG = Math.PI / 180;
const FIRE_MODE = { auto: 'AUTO', semi: 'SEMI', pump: 'CORREDERA', bolt: 'CERROJO', burst: 'RÁFAGA' };
// Guía de la primera partida con mando
const GUIA_VISTA = 'bdb.mando.guia';
const GUIA = [['mover', 'Moverse'], ['mirar', 'Mirar'], ['fire', 'Disparar'], ['ads', 'Apuntar'], ['jump', 'Saltar'], ['crouch', 'Agacharse'],
  ['sprint', 'Correr'], ['reload', 'Recargar'], ['swap', 'Cambiar arma'], ['grenade', 'Granada'], ['melee', 'Cuchillo'], ['pause', 'Pausa']];
const _v = new THREE.Vector3();
const _f = new THREE.Vector3();
const _o = new THREE.Vector3();

function killerWeaponName(id) {
  if (KILLSTREAKS[id]) return KILLSTREAKS[id].name;
  return weaponDisplayName(id);
}

export class HUD {
  constructor({ engine, bus, player, weapons, match, world }) {
    this.engine = engine;
    this.bus = bus || engine.bus;
    this.player = player;
    this.weapons = weapons || null;
    this.match = match || null;
    this.world = world || engine.world || null;
    this.time = 0;
    this._frame = 0;
    this._last = {};
    enlazaGlifos({ mando: engine.mando, bus: this.bus });
    this._build();
    this._offs = [];
    this._subscribe();
  }

  // ------------------------------------------------------------------ construcción
  _build() {
    const root = el('div.bdb-ui.bdb-hud');
    this.root = root;

    this.vign = el('div.h-vign');
    root.append(this.vign);

    // marcas de los compañeros: debajo de todo lo demás
    this.mates = new TeamMarks({ engine: this.engine, player: this.player, match: this.match, weapons: this.weapons, world: this.world });
    root.append(this.mates.el);

    // retícula
    this.cross = el('div.h-cross', null, [el('i.ch-t'), el('i.ch-b'), el('i.ch-l'), el('i.ch-r'), el('i.ch-d'), el('i.ch-ring')]);
    this.chT = this.cross.querySelector('.ch-t');
    this.chB = this.cross.querySelector('.ch-b');
    this.chL = this.cross.querySelector('.ch-l');
    this.chR = this.cross.querySelector('.ch-r');
    this.chRing = this.cross.querySelector('.ch-ring');
    root.append(this.cross);
    this.reloadRing = el('div.h-reload', { html: '<svg viewBox="0 0 46 46"><circle class="bg" cx="23" cy="23" r="20"/><circle class="fg" cx="23" cy="23" r="20" stroke-dasharray="125.66" stroke-dashoffset="125.66"/></svg>' });
    this.reloadFg = this.reloadRing.querySelector('.fg');
    root.append(this.reloadRing);
    this.hint = el('div.h-hint');
    root.append(this.hint);
    // arma del suelo que se puede coger
    this.coge = el('div.h-coge', { html: `<div class="c-l"><span class="c-m">Mantén</span>${tecla('interact', { clase: 'bdb-kbd' })}<span>Cambiar por</span><b></b></div><div class="c-a"></div><div class="c-b"><i></i></div>` });
    this.cogeN = this.coge.querySelector('b');
    this.cogeA = this.coge.querySelector('.c-a');
    this.cogeB = this.coge.querySelector('.c-b i');
    root.append(this.coge);

    // marca de impacto
    this.hitm = el('div.h-hitm');
    for (let i = 0; i < 4; i++) {
      const l = el('i');
      const a = 45 + i * 90;
      l.style.transform = `rotate(${a}deg) translateY(-11px)`;
      this.hitm.append(l);
    }
    this.hitm.append(el('div.hm-d'));
    this.hitmLines = [...this.hitm.querySelectorAll('i')];
    root.append(this.hitm);
    this.hitT = 0;
    this.hitDur = 0.25;

    // indicadores de daño
    this.dmgWrap = el('div.h-dmg');
    this.dmgInd = [];
    for (let i = 0; i < 6; i++) {
      const d = el('div.di', { html: '<svg viewBox="-100 -100 200 200"><path d="M-32.2 -79.7 A86 86 0 0 1 32.2 -79.7 L26.7 -73.3 A78 78 0 0 0 -26.7 -73.3 Z" fill="rgba(255,46,30,0.92)"/><path d="M-7 -88.5 L0 -95 L7 -88.5 Z" fill="rgba(255,90,70,0.95)"/></svg>' });
      this.dmgWrap.append(d);
      this.dmgInd.push({ el: d, t: 0, from: new THREE.Vector3(), attacker: null, k: 0 });
    }
    root.append(this.dmgWrap);

    // granadas e impactos de rachas cercanos
    this.nadeWrap = el('div.h-nade');
    this.nadeInd = [];
    for (let i = 0; i < 6; i++) {
      const g = el('div.gi', { html: `<div class="ar"></div><div class="gc">${icon('frag', 'g')}</div>` });
      this.nadeWrap.append(g);
      this.nadeInd.push({ el: g, ar: g.querySelector('.ar'), ico: g.querySelector('svg'), on: false, kind: 'frag' });
    }
    root.append(this.nadeWrap);
    this.incoming = []; // { position, t, kind }

    // arriba: marcador
    this.score = el('div.h-score');
    this.scA = el('div.sc-team.a', { html: '<div class="sc-top"><span class="sc-name"></span><span class="sc-val">0</span></div><div class="sc-bar"><i></i></div>' });
    this.scMid = el('div.sc-mid', { html: '<div class="sc-time">10:00</div><div class="sc-mode"></div>' });
    this.scB = el('div.sc-team.b', { html: '<div class="sc-top"><span class="sc-val">0</span><span class="sc-name"></span></div><div class="sc-bar"><i></i></div>' });
    this.score.append(this.scA, this.scMid, this.scB);
    root.append(this.score);

    // minimapa
    this.minimap = new Minimap({ engine: this.engine, world: this.world, player: this.player, match: this.match, bus: this.bus });
    root.append(this.minimap.el);

    // feed
    this.feed = new KillFeed({ player: this.player, match: this.match });
    root.append(this.feed.el);

    // +puntos
    this.pops = el('div.h-pops');
    root.append(this.pops);

    // tarjetas de rachas
    this.cards = el('div.h-cards');
    root.append(this.cards);
    this.banner = el('div.h-banner');
    root.append(this.banner);

    // salud
    this.health = el('div.h-health', { html: '<div class="hp-n">100</div><div class="hp-col"><div class="hp-k"><span class="hp-team"></span><span>SALUD</span></div><div class="hp-bar"><div class="lag"></div><div class="fill"></div><div class="hp-segs"></div></div></div>' });
    this.hpN = this.health.querySelector('.hp-n');
    this.hpFill = this.health.querySelector('.fill');
    this.hpLag = this.health.querySelector('.lag');
    this.hpTeam = this.health.querySelector('.hp-team');
    root.append(this.health);
    this.hpLagV = 100;

    // arma
    this.weap = el('div.h-weap', { html: `
      <div class="w-streaks"></div>
      <div class="w-ico"></div>
      <div class="w-name"><span class="w-n"></span><span class="w-mode"></span></div>
      <div class="w-row"><div class="w-ammo">0</div><div class="w-res">0</div></div>
      <div class="w-pips"></div>
      <div class="w-eq"><div class="w-streakbar"></div><div class="eq nade">${icon('frag')}<span>2</span>${tecla('grenade')}</div><div class="eq knife">${icon('knife')}${tecla('melee')}</div></div>` });
    this.wStreaks = this.weap.querySelector('.w-streaks');
    this.wIco = this.weap.querySelector('.w-ico');
    this.wName = this.weap.querySelector('.w-n');
    this.wMode = this.weap.querySelector('.w-mode');
    this.wAmmo = this.weap.querySelector('.w-ammo');
    this.wRes = this.weap.querySelector('.w-res');
    this.wPips = this.weap.querySelector('.w-pips');
    this.wNade = this.weap.querySelector('.eq.nade');
    this.wNadeN = this.wNade.querySelector('span');
    this.wStreakBar = this.weap.querySelector('.w-streakbar');
    root.append(this.weap);

    // avisos del mando: conectado o desconectado, sonido parado por el navegador y la guía de la primera partida
    this.aviso = el('div.h-aviso');
    this.mudo = el('div.h-mudo', { html: `${icon('mudo')}<span>Sin sonido: pulsa una tecla o haz clic</span>` });
    root.append(this.aviso, this.mudo);
    this.avisoT = 0;
    this.guiaT = 0;
    this.guia = null;
    try { this._guiaVista = localStorage.getItem(GUIA_VISTA) === '1'; } catch { this._guiaVista = false; }

    // tabla
    this.board = new Scoreboard({ player: this.player, match: this.match });
    root.append(this.board.el);

    // muerte
    this.death = el('div.h-death', { html: '<div class="dd"><div class="d1">HAS CAÍDO</div><div class="d2"></div><div class="d3"></div><div class="d4"><div class="bar"><i></i></div><div class="t"></div></div></div>' });
    this.dName = this.death.querySelector('.d2');
    this.dInfo = this.death.querySelector('.d3');
    this.dBar = this.death.querySelector('.d4 .bar i');
    this.dT = this.death.querySelector('.d4 .t');
    root.append(this.death);
    this.deathTotal = 3;

    // final
    this.end = el('div.h-end');
    root.append(this.end);
    this.endT = 0;

    uiRoot().appendChild(root);
  }

  // ------------------------------------------------------------------ eventos
  _subscribe() {
    const on = (t, f) => this._offs.push(this.bus.on(t, f));
    on('hit', (e) => this._onHit(e));
    on('kill', (e) => this._onKill(e));
    on('player:damaged', (e) => this._onDamaged(e));
    on('player:death', (e) => this._onDeath(e));
    on('player:spawn', () => this._onSpawn());
    on('weapon:municion', (e) => this._pop('Munición', `+${e.balas}`));
    on('match:end', (e) => this._onEnd(e));
    on('mando:conectado', (e) => this._avisa('Mando conectado', e?.reconocido === false ? 'Asigna sus botones en Ajustes' : (e?.nombre || '').replace(/^Mando( de |$)/, '')));
    on('mando:desconectado', () => this._avisa('Mando desconectado', '', 'mal'));
    on('weapon:fire', (e) => {
      if (!e || e.isPlayer || !e.shooter || e.shooter === this.player) return;
      const teams = !!this.match?.mode?.teams;
      if (teams && e.shooter.team === this.player.team) return;
      this.minimap.ping(e.shooter, e.shooter.position || e.origin);
    });
    on('killstreak:earned', (e) => {
      if (!e?.isPlayer) return;
      const d = e.def || KILLSTREAKS[e.kind];
      this._card('ready', `RACHA DE ${d?.kills ?? ''} BAJAS`, `${d?.name || ''} LISTO`, `Pulsa ${tecla('streak')} para usarlo`);
    });
    on('killstreak:activated', (e) => {
      if (!e) return;
      const d = e.def || KILLSTREAKS[e.kind];
      const teams = !!this.match?.mode?.teams;
      const name = d?.name || '';
      if (e.isPlayer) {
        this._card('friend', 'RACHA ACTIVADA', name, e.kind === 'radar' ? 'Enemigos visibles en el minimapa' : 'Fuego en camino');
      } else if (teams && e.team === this.player.team) {
        this._card('friend', `${esc(e.entity?.name || 'Aliado')} ha pedido`, `${name} ALIADO`, e.kind === 'radar' ? 'Enemigos visibles en el minimapa' : 'Fuego amigo en camino');
      } else {
        this._card('enemy', '¡ATENCIÓN!', `¡${name} ENEMIGO!`, e.kind === 'radar' ? 'Te tienen localizado' : '¡Ponte a cubierto!');
      }
    });
    on('killstreak:incoming', (e) => {
      if (!e?.position) return;
      this.incoming.push({ position: e.position.clone ? e.position.clone() : new THREE.Vector3().copy(e.position), t: (e.eta ?? 1.3) + 0.2, kind: e.kind, team: e.team });
      if (this.incoming.length > 12) this.incoming.shift();
    });
  }

  _card(kind, k1, k2, k3) {
    const c = el('div.kc', { class: `kc ${kind}`, html: `<div class="k1">${k1}</div><div class="k2">${k2}</div><div class="k3">${k3}</div>` });
    this.cards.append(c);
    while (this.cards.children.length > 2) this.cards.firstChild.remove();
    setTimeout(() => c.remove(), 3700);
  }

  _avisa(texto, detalle = '', cls = '') {
    this.avisoT = 0;
    this.aviso.classList.remove('on');
    if (this.engine.paused || this.ended) return; // en la pausa lo dice el menú (NavegaMando)
    this.aviso.className = `h-aviso on ${cls}`;
    this.aviso.innerHTML = `${icon('mando')}<b>${esc(texto)}</b>${detalle ? `<span>${esc(detalle)}</span>` : ''}`;
    this.avisoT = 4;
  }

  /** Avisos del mando y guía; con la partida en pausa no corre su tiempo, que entonces no se ven. */
  _updateMando(dt, jugando) {
    const m = this.engine.mando;
    this._setVis('mudo', this.mudo, !!m?.sonidoParado && !this.ended);
    if (this.engine.paused) return;
    if (this.avisoT > 0 && (this.avisoT -= dt) <= 0) this.aviso.classList.remove('on');
    if (this._guiaVista) return;
    const on = !!m?.activo && jugando;
    if (on && !this.guia) {
      this.guia = el('div.h-guia', { html: GUIA.map(([a, t]) => `<div>${tecla(a)}<span>${t}</span></div>`).join('') });
      this.root.append(this.guia);
    }
    if (!this.guia) return;
    this._setVis('guia', this.guia, on);
    if (!on) return;
    this.guiaT += dt;
    if (Math.abs(m.mueve.x) + Math.abs(m.mueve.y) > 0.4) this._seMovio = true;
    if (this.engine.input.action('fire')) this._disparo = true;
    if (this.guiaT < 8 && !(this._seMovio && this._disparo && this.guiaT > 3)) return;
    this._guiaVista = true;
    try { localStorage.setItem(GUIA_VISTA, '1'); } catch { /* sin almacén: volverá a salir */ }
    this.guia.classList.add('fuera');
    setTimeout(() => this.guia.remove(), 500);
  }

  _pop(label, value, cls = '') {
    const p = el('div.pp', { class: `pp ${cls}`, html: `<b>${value}</b><span>${label}</span>` });
    this.pops.append(p);
    while (this.pops.children.length > 3) this.pops.firstChild.remove();
    setTimeout(() => p.remove(), 950);
  }

  _onHit(e) {
    if (!e || e.attacker !== this.player || e.target === this.player) return;
    const kill = !!e.killed;
    const head = !!e.headshot;
    this.hitT = kill ? 0.45 : 0.25;
    this.hitDur = this.hitT;
    this.hitm.className = `h-hitm${kill ? ' kill' : ''}${head ? ' head' : ''}`;
  }

  _onKill(e) {
    if (!e) return;
    this.feed.add(e);
    if (e.killer === this.player && e.victim !== this.player) {
      const ks = KILLSTREAKS[e.weaponId];
      if (e.headshot) this._pop('A la cabeza', '+150', 'hs');
      else if (ks) this._pop(ks.name, '+100');
      else if (e.weaponId === 'knife') this._pop('Cuchillo', '+100');
      else if (e.explosive || e.weaponId === 'frag') this._pop('Explosión', '+100');
      else this._pop('Baja', '+100');
      const s = this.player.streak || 0;
      if (s >= 2 && !Object.values(KILLSTREAKS).some((k) => k.kills === s)) {
        setTimeout(() => this._pop('Racha', `×${s}`), 220);
      }
    }
  }

  _onDamaged(e) {
    if (!e) return;
    const amt = e.amount || 10;
    const u = this.engine.pipeline?.u;
    if (u?.damage) u.damage.value = Math.min(0.8, (u.damage.value || 0) + amt / 75);
    else this._dmgDom = Math.min(1, (this._dmgDom || 0) + amt / 45);
    const from = e.fromPosition || e.attacker?.position;
    if (!from) return;
    // reutiliza el indicador del mismo atacante o el más antiguo
    let slot = this.dmgInd.find((d) => d.attacker && d.attacker === e.attacker && d.t > 0);
    if (!slot) slot = this.dmgInd.reduce((a, b) => (a.t <= b.t ? a : b));
    slot.from.copy(from);
    slot.attacker = e.attacker || null;
    slot.t = 1.8;
    slot.k = Math.min(1, 0.45 + amt / 40);
  }

  _onDeath(e) {
    if (e && e.player && e.player !== this.player) return;
    const k = e?.killer;
    const self = !k || k === this.player;
    const teams = !!this.match?.mode?.teams;
    const col = !self && teams ? (TEAM_UI[k.team]?.text || '#fff') : '#fff';
    this.dName.innerHTML = self ? 'Has caído' : `<span style="color:${col}">${esc(k.name || 'Enemigo')}</span>`;
    const wid = e?.weaponId;
    this.dInfo.innerHTML = self
      ? `${weaponIcon(wid || 'explosion')}<span>${esc(killerWeaponName(wid) || '')}</span>`
      : `<span>Te ha eliminado con</span>${weaponIcon(wid)}<span>${esc(killerWeaponName(wid))}</span>${e?.headshot ? '<span class="hs">A la cabeza</span>' : ''}`;
    this.death.querySelector('.d1').textContent = self ? 'BAJA PROPIA' : 'ABATIDO';
    this.deathTotal = Math.max(0.5, this.match?.respawnTimeLeft?.(this.player) || this.match?.mode?.respawnDelay || 3);
    this.death.classList.add('on');
    this.board.set(false);
  }

  _onSpawn() {
    this.death.classList.remove('on');
    for (const d of this.dmgInd) d.t = 0;
    this.hpLagV = 100;
  }

  _onEnd(e) {
    if (!e) return;
    this.ended = true;
    this.aviso.classList.remove('on');
    this.death.classList.remove('on');
    const teams = !!e.mode?.teams;
    let title = 'DERROTA';
    let cls = 'lose';
    if (teams && !e.winner) { title = 'EMPATE'; cls = ''; }
    else if (e.playerWon) { title = 'VICTORIA'; cls = 'win'; }
    const sc = e.scores || {};
    const scoreLine = teams
      ? `<span class="a">${TEAM_UI.A.short} ${sc.A ?? 0}</span><span>—</span><span class="b">${sc.B ?? 0} ${TEAM_UI.B.short}</span>`
      : `<span>${esc((e.winner && e.winner.name) || '')}</span><span style="opacity:.6">gana la partida</span>`;
    const list = e.participants || []; // todos: por equipos son doce
    const rows = list.map((p, i) => `<div class="row${p === this.player ? ' me' : ''}" style="animation-delay:${0.4 + i * 0.06}s"><span>${i + 1}</span><span>${esc(p === this.player ? (p.name || 'Tú') : p.name || 'Soldado')}</span><span>${p.kills || 0}</span><span>${p.deaths || 0}</span><span>${p.score || 0}</span></div>`).join('');
    this.end.innerHTML = `<div class="e1">FIN DE LA PARTIDA · ${esc(e.mode?.name || '')}</div><div class="e2 ${cls}">${title}</div><div class="e3">${scoreLine}</div>
      <div class="e4"><div class="row hd"><span>#</span><span>JUGADOR</span><span>BAJAS</span><span>MUERTES</span><span>PUNTOS</span></div>${rows}</div><div class="e5"><button type="button" class="e6"><i data-boton="PadA">${boton('PadA')}</i><span>Continuar</span></button>Volviendo al menú en <b class="cd">12</b> s</div>`;
    this.endCd = this.end.querySelector('.cd');
    this.end.querySelector('.e6').addEventListener('click', () => this.bus.emit('match:continuar', {}));
    this.endT = 12;
    this.end.classList.add('on');
    this.board.set(false);
  }

  // ------------------------------------------------------------------ bucle
  update(dt) {
    if (!this.visible) return;
    this.time += dt;
    this._frame++;
    const p = this.player;
    const ws = this.weapons?.state;
    const alive = p.alive !== false;
    const ended = this.ended || this.match?.state === 'ended';

    // ---- tabla (Tab)
    const tab = !ended && this.engine.input?.action?.('scoreboard');
    this.board.set(!!tab, dt);

    // ---- retícula / munición
    const showCombat = alive && !ended && !!ws?.ready;
    this._setVis('cross', this.cross, showCombat);
    this._setVis('weap', this.weap, showCombat);
    if (showCombat) {
      this._updateCrosshair(dt, ws);
      this._updateWeapon(ws);
    } else {
      this.reloadRing.style.opacity = '0';
      this.hint.style.opacity = '0';
    }
    this._updateCoge(showCombat && !tab && !ws.scoped ? ws : null);
    this._setVis('health', this.health, alive && !ended);
    this._updateMando(dt, showCombat && !tab && !ws.scoped);

    // ---- marcas de los compañeros
    this.mates.update(dt, alive && !ended && !tab && !!this.match?.mode?.teams && this.engine.settings.teamNames !== false);

    // ---- marca de impacto
    if (this.hitT > 0) {
      this.hitT -= dt;
      const k = Math.max(0, this.hitT / this.hitDur);
      const grow = 1 + (1 - k) * 0.35;
      this.hitm.style.opacity = Math.min(1, k * 2.2).toFixed(3);
      this.hitm.style.transform = `scale(${grow.toFixed(3)})`;
    } else if (this.hitm.style.opacity !== '0') this.hitm.style.opacity = '0';

    // ---- salud
    this._updateHealth(dt);

    // ---- indicadores de daño y granadas
    this._updateDamage(dt);
    this._updateNades(dt);

    // ---- viñeta DOM de respaldo
    if (this._dmgDom > 0) {
      this._dmgDom = Math.max(0, this._dmgDom - dt * 1.2);
      this.vign.style.opacity = this._dmgDom.toFixed(3);
    }
    const u = this.engine.pipeline?.u;
    if (u?.damage && u.damage.value > 0) u.damage.value = Math.max(0, u.damage.value - dt * 1.35);

    // ---- marcador, feed, minimapa
    this._updateScore();
    this.feed.update(dt);
    this._setVis('mini', this.minimap.el, !ended);
    if (!ended) this.minimap.update(dt);

    // ---- muerte
    if (this.death.classList.contains('on')) {
      const left = this.match?.respawnTimeLeft?.(p) ?? 0;
      const k = 1 - Math.min(1, left / this.deathTotal);
      this.dBar.style.width = `${(k * 100).toFixed(1)}%`;
      const txt = left > 0.05 ? `Reapareces en ${Math.ceil(left)}` : 'Reapareciendo…';
      if (txt !== this._lastDeathTxt) { this.dT.textContent = txt; this._lastDeathTxt = txt; }
      if (alive) this.death.classList.remove('on');
    }
    // ---- final
    if (this.endT > 0) {
      this.endT -= dt;
      const s = String(Math.max(0, Math.ceil(this.endT)));
      if (this.endCd && this.endCd.textContent !== s) this.endCd.textContent = s;
    }
  }

  _setVis(key, node, v) {
    if (this._last['vis_' + key] === v) return;
    this._last['vis_' + key] = v;
    node.style.display = v ? '' : 'none';
  }

  _updateCrosshair(dt, ws) {
    const cam = this.engine.camera;
    const H = window.innerHeight;
    const tanHalf = Math.tan((cam.fov * DEG) / 2);
    const spreadPx = (Math.tan(ws.spread || 0) / tanHalf) * (H / 2);
    const gapT = Math.max(4, spreadPx);
    this._gap = this._gap == null ? gapT : this._gap + (gapT - this._gap) * Math.min(1, dt * 18);
    const g = this._gap;
    this.mates.hueco = g + 9;
    const def = WEAPONS[ws.weaponId];
    const sg = !!def && def.pellets > 1;
    let op = ws.crosshair ?? 1;
    if (ws.scoped) op = 0;
    const L = 9;
    if (Math.abs(g - (this._lastG ?? -1)) > 0.05) {
      this._lastG = g;
      this.chT.style.transform = `translateY(${(-g - L).toFixed(1)}px)`;
      this.chB.style.transform = `translateY(${g.toFixed(1)}px)`;
      this.chL.style.transform = `translateX(${(-g - L).toFixed(1)}px)`;
      this.chR.style.transform = `translateX(${g.toFixed(1)}px)`;
    }
    if (sg) {
      const sp = (def.pelletSpread != null ? Math.tan(def.pelletSpread * (1 - (ws.ads || 0) * 0.25)) : 0.07) / tanHalf * (H / 2) + g * 0.35;
      const r = Math.max(10, sp);
      if (Math.abs(r - (this._lastR ?? -1)) > 0.2) {
        this._lastR = r;
        Object.assign(this.chRing.style, { width: `${(r * 2).toFixed(1)}px`, height: `${(r * 2).toFixed(1)}px`, transform: `translate(${(-r).toFixed(1)}px, ${(-r).toFixed(1)}px)` });
      }
    }
    if (this._last.sg !== sg) { this._last.sg = sg; this.cross.classList.toggle('sg', sg); }
    const o = op.toFixed(2);
    if (this._last.cop !== o) { this._last.cop = o; this.cross.style.opacity = o; }

    // ¿a quién se apunta? (un rayo cada 4 fotogramas): roja sobre un enemigo, azul sobre un compañero
    if ((this._frame & 3) === 0) {
      let enemy = false;
      let mate = null;
      const combat = this.weapons?.combat;
      if (combat?.hitscan) {
        cam.getWorldPosition(_o);
        // adonde irá la bala: con la mira telescópica, el centro de la retícula se mueve
        _f.set(Math.tan(this.weapons.swayX || 0), Math.tan(this.weapons.swayY || 0), -1).applyQuaternion(cam.quaternion).normalize();
        const c = this.mates.bajoLaMira(_o, _f);
        if (c || op > 0.05) {
          const h = combat.hitscan(_o, _f, 140, { shooter: this.player });
          enemy = !!(h && h.kind === 'entity');
          if (c && !enemy && !(h && h.distance < c.t)) mate = c.m;
        }
      }
      this.mates.mira(mate);
      if (this._last.enemy !== enemy) { this._last.enemy = enemy; this.cross.classList.toggle('enemy', enemy); }
      if (this._last.mate !== !!mate) { this._last.mate = !!mate; this.cross.classList.toggle('mate', !!mate); }
    }

    // anillo de recarga + avisos
    const rl = ws.reloading ? ws.reloadProgress : -1;
    if (rl >= 0) {
      this.reloadRing.style.opacity = '1';
      this.reloadFg.setAttribute('stroke-dashoffset', (125.66 * (1 - rl)).toFixed(2));
    } else if (this.reloadRing.style.opacity !== '0') this.reloadRing.style.opacity = '0';
    let hint = '';
    let hcls = '';
    let accion = '';
    if (!ws.reloading && !ws.switching) {
      if (ws.noAmmo && ws.reserve <= 0) { hint = 'SIN MUNICIÓN · CAMBIA DE ARMA '; accion = 'swap'; hcls = 'bad'; }
      else if (ws.lowAmmo && ws.reserve > 0) { hint = 'RECARGA '; accion = 'reload'; hcls = 'warn'; }
      else if (ws.noAmmo && ws.reserve > 0) { hint = 'RECARGANDO'; hcls = 'warn'; }
    }
    if (ws.cooking > 0) { accion = ''; hint = `GRANADA · ${Math.max(0, (1 - ws.cooking) * 3.5).toFixed(1)} s`; hcls = ws.cooking > 0.65 ? 'bad' : 'warn'; }
    if (hint !== this._last.hint) {
      this._last.hint = hint;
      this.hint.innerHTML = accion ? hint + tecla(accion, { clase: 'bdb-kbd' }) : hint;
      this.hint.className = `h-hint ${hcls}`;
      this.hint.style.opacity = hint ? '1' : '0';
    }
  }

  /** Aviso de «cambiar por…» cuando hay un arma a los pies. */
  _updateCoge(ws) {
    const L = this._last, id = ws?.coge || null, k = id ? ws.cogiendo : 0;
    if (L.coge !== id) {
      L.coge = id;
      if (id) { this.cogeN.textContent = WEAPONS[id].name; this.cogeA.innerHTML = weaponIcon(id); }
      this.coge.classList.toggle('on', !!id);
    }
    if (L.cogeK !== k) { L.cogeK = k; this.cogeB.style.transform = `scaleX(${k.toFixed(3)})`; }
  }

  _updateWeapon(ws) {
    const L = this._last;
    if (L.wid !== ws.weaponId) {
      L.wid = ws.weaponId;
      this.wIco.innerHTML = weaponIcon(ws.weaponId);
      this.wName.textContent = ws.name || '';
      L.mag = -1;
    }
    const mode = FIRE_MODE[ws.fireMode] || '';
    if (L.mode !== mode) { L.mode = mode; this.wMode.textContent = mode; }
    if (L.ammo !== ws.ammo) {
      L.ammo = ws.ammo;
      this.wAmmo.textContent = String(ws.ammo);
    }
    const ammoCls = ws.noAmmo ? 'w-ammo out' : ws.lowAmmo ? 'w-ammo low' : 'w-ammo';
    if (L.ammoCls !== ammoCls) { L.ammoCls = ammoCls; this.wAmmo.className = ammoCls; }
    if (L.res !== ws.reserve) { L.res = ws.reserve; this.wRes.textContent = String(ws.reserve); }
    // pips del cargador
    const mag = Math.min(40, ws.magSize || 0);
    if (L.mag !== mag) {
      L.mag = mag;
      this.wPips.innerHTML = '<i></i>'.repeat(mag);
      this._pips = [...this.wPips.children];
      L.pipAmmo = -1;
    }
    if (L.pipAmmo !== ws.ammo && this._pips) {
      L.pipAmmo = ws.ammo;
      const n = this._pips.length;
      for (let i = 0; i < n; i++) this._pips[i].className = i < Math.min(ws.ammo, n) ? '' : 'e';
    }
    if (L.nades !== ws.grenades) {
      L.nades = ws.grenades;
      this.wNadeN.textContent = String(ws.grenades);
      this.wNade.classList.toggle('zero', ws.grenades <= 0);
    }
    // rachas en inventario + progreso
    const inv = this.player.killstreaks || [];
    const key = inv.join(',');
    if (L.inv !== key) {
      L.inv = key;
      this.wStreaks.innerHTML = inv.map((k, i) => `<div class="st">${icon(k === 'radar' ? 'radar' : k === 'mortar' ? 'mortar' : 'barrage')}<span>${esc(KILLSTREAKS[k]?.name || k)}</span>${i === inv.length - 1 ? tecla('streak') : ''}</div>`).join('');
    }
    const st = this.player.streak || 0;
    if (L.streak !== st) {
      L.streak = st;
      let h = '';
      for (let i = 1; i <= 7; i++) h += `<i class="${i <= st ? 'on' : ''}" style="${i === 3 || i === 5 ? 'margin-right:4px' : ''}"></i>`;
      this.wStreakBar.innerHTML = `${st > 0 ? `<span style="margin-right:6px">RACHA ${st}</span>` : ''}${h}`;
    }
  }

  _updateHealth(dt) {
    const p = this.player;
    const hp = Math.max(0, Math.round(p.health ?? 100));
    const L = this._last;
    if (L.hp !== hp) {
      L.hp = hp;
      this.hpN.textContent = String(hp);
      this.hpFill.style.width = `${hp}%`;
      this.health.classList.toggle('low', hp <= 35);
    }
    // barra de "daño reciente" que alcanza a la real
    if (this.hpLagV > hp) this.hpLagV = Math.max(hp, this.hpLagV - dt * 40);
    else this.hpLagV = hp;
    const lw = `${this.hpLagV.toFixed(1)}%`;
    if (L.lag !== lw) { L.lag = lw; this.hpLag.style.width = lw; }
    const teams = !!this.match?.mode?.teams;
    const tkey = teams ? p.team : 'ffa';
    if (L.team !== tkey) {
      L.team = tkey;
      const T = TEAM_UI[p.team];
      this.hpTeam.textContent = teams && T ? T.short : 'LIBRE';
      this.hpTeam.style.background = teams && T ? T.color : 'rgba(255,255,255,.18)';
    }
  }

  _relAngle(pos) {
    const cam = this.engine.camera;
    cam.getWorldDirection(_f);
    _f.y = 0;
    _f.normalize();
    _v.copy(pos).sub(this.player.position);
    _v.y = 0;
    if (_v.lengthSq() < 1e-6) return 0;
    _v.normalize();
    const rx = -_f.z, rz = _f.x; // derecha
    return Math.atan2(_v.x * rx + _v.z * rz, _v.x * _f.x + _v.z * _f.z);
  }

  _updateDamage(dt) {
    for (const d of this.dmgInd) {
      if (d.t <= 0) {
        if (d.shown) { d.shown = false; d.el.style.opacity = '0'; }
        continue;
      }
      d.t -= dt;
      if (d.attacker?.alive && d.attacker.position) d.from.copy(d.attacker.position);
      const a = this._relAngle(d.from);
      const k = Math.min(1, d.t / 0.6) * d.k;
      d.el.style.opacity = k.toFixed(3);
      d.el.style.transform = `rotate(${(a / DEG).toFixed(1)}deg)`;
      d.shown = true;
    }
  }

  _updateNades(dt) {
    const p = this.player;
    const list = [];
    const live = this.weapons?.grenades?.active || [];
    for (const g of live) {
      const d = g.position.distanceTo(p.position);
      if (d < 8.5) list.push({ pos: g.position, d, kind: 'frag' });
    }
    for (let i = this.incoming.length - 1; i >= 0; i--) {
      const q = this.incoming[i];
      q.t -= dt;
      if (q.t <= 0) { this.incoming.splice(i, 1); continue; }
      const d = q.position.distanceTo(p.position);
      if (d < 16) list.push({ pos: q.position, d, kind: 'blast' });
    }
    const alive = p.alive !== false;
    for (let i = 0; i < this.nadeInd.length; i++) {
      const ind = this.nadeInd[i];
      const it = alive ? list[i] : null;
      if (!it) {
        if (ind.on) { ind.on = false; ind.el.classList.remove('on'); }
        continue;
      }
      if (!ind.on) { ind.on = true; ind.el.classList.add('on'); }
      if (ind.kind !== it.kind) {
        ind.kind = it.kind;
        ind.el.querySelector('.gc').innerHTML = icon(it.kind === 'frag' ? 'frag' : 'blast', 'g');
      }
      const a = this._relAngle(it.pos);
      const R = 118;
      const x = Math.sin(a) * R, y = -Math.cos(a) * R;
      const pulse = 0.75 + 0.25 * Math.sin(this.time * (it.d < 4 ? 18 : 9));
      ind.el.style.transform = `translate(${x.toFixed(1)}px, ${y.toFixed(1)}px) scale(${(1.05 - Math.min(1, it.d / 10) * 0.25).toFixed(3)})`;
      ind.el.style.opacity = pulse.toFixed(3);
      ind.ar.style.transform = `rotate(${(a / DEG).toFixed(1)}deg)`;
      ind.ar.style.transformOrigin = '7px 34px';
    }
  }

  _updateScore() {
    const m = this.match;
    if (!m) { this._setVis('score', this.score, false); return; }
    const L = this._last;
    const teams = !!m.mode?.teams;
    const limit = m.mode?.scoreLimit;
    const finite = Number.isFinite(limit);
    let a, b, an, bn, leadA, leadB;
    if (teams) {
      const pt = this.player.team === 'B' ? 'B' : 'A';
      const ot = pt === 'A' ? 'B' : 'A';
      a = m.scores?.[pt] ?? 0;
      b = m.scores?.[ot] ?? 0;
      an = TEAM_UI[pt].short;
      bn = TEAM_UI[ot].short;
      if (L.teamCols !== pt) {
        L.teamCols = pt;
        this.scA.querySelector('.sc-name').style.color = TEAM_UI[pt].text;
        this.scA.querySelector('.sc-bar i').style.background = TEAM_UI[pt].color;
        this.scB.querySelector('.sc-name').style.color = TEAM_UI[ot].text;
        this.scB.querySelector('.sc-bar i').style.background = TEAM_UI[ot].color;
      }
    } else {
      const st = m.standings ? m.standings() : [];
      const me = this.player;
      a = me.kills || 0;
      an = 'TÚ';
      const best = st.find((e) => e !== me);
      const leader = st[0];
      if (leader === me) { b = best?.kills || 0; bn = best ? `2º ${best.name || ''}` : '—'; }
      else { b = leader?.kills || 0; bn = leader ? `LÍDER ${leader.name || ''}` : '—'; }
    }
    leadA = a > b;
    leadB = b > a;
    const key = `${an}|${a}|${bn}|${b}`;
    if (L.score !== key) {
      L.score = key;
      this.scA.querySelector('.sc-name').textContent = an;
      this.scA.querySelector('.sc-val').textContent = String(a);
      this.scB.querySelector('.sc-name').textContent = bn;
      this.scB.querySelector('.sc-val').textContent = String(b);
      this.scA.classList.toggle('lead', leadA);
      this.scB.classList.toggle('lead', leadB);
      this.scA.querySelector('.sc-bar i').style.width = finite ? `${Math.min(100, (a / limit) * 100)}%` : '0';
      this.scB.querySelector('.sc-bar i').style.width = finite ? `${Math.min(100, (b / limit) * 100)}%` : '0';
      if (!teams && L.ffaCols !== true) {
        L.ffaCols = true;
        this.scA.querySelector('.sc-name').style.color = '#f6f2e8';
        this.scA.querySelector('.sc-bar i').style.background = '#f2b33d';
        this.scB.querySelector('.sc-name').style.color = '#ffad85';
        this.scB.querySelector('.sc-bar i').style.background = '#ff6a2a';
      }
    }
    const t = fmtTime(m.timeLeft);
    if (L.time !== t) {
      L.time = t;
      const te = this.scMid.querySelector('.sc-time');
      te.textContent = t;
      te.classList.toggle('urgent', Number.isFinite(m.timeLeft) && m.timeLeft <= 30);
    }
    const mode = finite ? `${m.mode?.id === 'ffa' ? 'Libre' : 'Equipos'} · ${limit}` : 'Práctica';
    if (L.modeTxt !== mode) { L.modeTxt = mode; this.scMid.querySelector('.sc-mode').textContent = mode; }
  }

  // ------------------------------------------------------------------ API
  show() {
    this.visible = true;
    this.root.classList.add('on');
  }

  hide() {
    this.visible = false;
    this.root.classList.remove('on');
  }

  dispose() {
    for (const off of this._offs) off();
    this._offs = [];
    this.mates.dispose();
    const u = this.engine.pipeline?.u;
    if (u?.damage) u.damage.value = 0;
    this.root.remove();
  }
}
