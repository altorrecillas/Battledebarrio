// BotManager: sistema del motor que crea, actualiza y gestiona los bots.
//   BotManager.comun(engine)              → lo que vale en cualquier mapa: soldados y armas, sin mapa cargado
//   BotManager.prepara(engine, world)     → con el menú en pantalla: navmesh, soldados y armas listos antes de desplegar
//   BotManager.suelta(world)              → al cambiar de mapa
//   new BotManager({ engine, world, combat, collision, bus, match, difficulty })
//   await bm.init()                       → navmesh + recursos de personajes
//   await bm.spawn({ team, name, position, yaw, loadout }) → Bot (entidad dañable registrada en combat)
//   bm.respawn(bot, position, yaw)        (lo llama Match tras cada muerte)
//   bm.update(dt)                         (prioridad 30)
//   bm.bots, bm.dispose()
// Rendimiento: percepción (~7 Hz) y decisiones (~4 Hz) escalonadas entre bots, presupuesto de
// rayos de visión por frame y animación con LOD por distancia/visibilidad.
import * as THREE from 'three/webgpu';
import { NavSystem, preparaNav, sueltaNav } from './nav/NavSystem.js';
import { SoldierAssets } from './character/SoldierAssets.js';
import { SoldierAvatar } from './character/SoldierAvatar.js';
import { GrupoMunecos } from './character/Ragdoll.js';
import { Bot } from './Bot.js';
import { BotBrain } from './BotBrain.js';
import { getDifficulty } from './difficulty.js';
import { URLP } from '../config.js';
import { CARGA } from '../core/Carga.js';

const _v = new THREE.Vector3();
const _v2 = new THREE.Vector3();
const _cam = new THREE.Vector3();
const _amb = new THREE.Vector3();
const _frustum = new THREE.Frustum();
const _pm = new THREE.Matrix4();
const _sphere = new THREE.Sphere();

const LOADOUTS = [
  { w: 46, primary: 'toro_ar' },
  { w: 26, primary: 'chispa_smg' },
  { w: 14, primary: 'trueno_sg' },
  { w: 14, primary: 'halcon_sr' },
];

/** Las que pueden llevar. */
export const ARMAS_BOTS = LOADOUTS.map((l) => l.primary);

let _sharedAssets = null;
function recursos(engine) {
  if (!_sharedAssets || _sharedAssets.engine !== engine) _sharedAssets = new SoldierAssets(engine);
  return _sharedAssets;
}

const muestras = new WeakMap(); // mundo → soldados de muestra (prepara)

export class BotManager {
  /**
   * Un soldado de cada aspecto con todas las armas repartidas, para tener hechas sus geometrías, sus texturas y sus materiales. Devuelve el
   * grupo con esos soldados, que no está en la escena. paso(): deja respirar al navegador entre dos trozos; avance(0..1).
   */
  static async comun(engine, { paso = async () => {}, avance = () => {} } = {}) {
    const assets = recursos(engine);
    await assets.load();
    avance(0.3);
    const grupo = new THREE.Group();
    const armas = [...LOADOUTS.map((l) => l.primary), 'bravo_pistol'];
    const lista = ['A', 'B'].flatMap((team) => assets.variantsFor(team).map((variant) => ({ team, variant })));
    for (const [i, { team, variant }] of lista.entries()) {
      await paso();
      const av = new SoldierAvatar({ engine, assets });
      await av.build({ team, variant });
      await paso();
      await av.setWeapon(armas[i % armas.length]);
      av.addedTo(grupo);
      avance(0.3 + 0.6 * (i + 1) / lista.length);
    }
    return grupo;
  }

  /**
   * Adelanta lo que no depende de la partida: la malla de navegación y los soldados de `comun`, con los que main.js compila los
   * sombreadores. Se guardan mientras dure el mapa (sin ellos se soltarían los programas entre partidas).
   */
  static async prepara(engine, world, opciones) {
    const nav = preparaNav(world).catch((e) => console.warn('[ai] navmesh sin preparar:', e.message));
    const grupo = await BotManager.comun(engine, opciones);
    await nav;
    muestras.set(world, grupo);
    return grupo;
  }

  /** El mapa se va: su malla de navegación y los huesos de sus soldados de muestra, también. */
  static suelta(world) {
    if (!world) return;
    sueltaNav(world);
    muestras.get(world)?.traverse((o) => o.skeleton?.dispose());
    muestras.delete(world);
  }

  constructor({ engine, world, combat, collision, bus, match, difficulty } = {}) {
    this.engine = engine;
    this.world = world;
    this.combat = combat;
    this.collision = collision || engine.collision;
    this.bus = bus || engine.bus;
    this.match = match;
    this.priority = 30;
    this.diff = getDifficulty(URLP.get('difficulty') || difficulty);
    this.bots = [];
    this.nav = new NavSystem({ world, collision: this.collision });
    this.assets = null;
    this.time = 0;
    this.frame = 0;
    this.losBudget = 0;
    this.losPerFrame = 30;
    this._reports = [];
    this._offs = [];
    this._variantIdx = { A: 0, B: 0, FFA: 0 };
    this.ctx = { combat, bus: this.bus, time: 0 };
    this.hotspots = [];
    this.stats = { los: 0, think: 0, perceive: 0, anim: 0, ms: 0 };
    this.debug = URLP.has('aidebug');
  }

  async init() {
    const t0 = performance.now();
    this.assets = recursos(this.engine);
    const seeds = [];
    const sp = this.world?.spawnPoints || {};
    for (const k of ['A', 'B', 'FFA']) for (const s of sp[k] || []) seeds.push(s.position);
    await Promise.all([
      this.assets.load(),
      this.nav.build({ seeds }).catch((e) => {
        // sin red no llega el programa que calcula los caminos: no se empieza así (main.js ofrece reintentar)
        if (/dynamically imported module|module script failed/i.test(e.message)) throw Object.assign(e, { corte: true });
        console.error('[ai] navmesh no disponible: los bots se moverán en línea recta', e);
      }),
    ]);
    this._buildHotspots();
    this._buildCovers();
    this._bindEvents();
    // Las granadas las simula el GrenadeSystem de WeaponSystem (evento grenade:spawn)
    this.canThrowGrenades = this.canThrowGrenades ?? !URLP.has('nogrenades');
    window.__BDB_AI = this;
    console.info(`[ai] listo en ${Math.round(performance.now() - t0)} ms (dificultad ${this.diff.id}, navmesh ${this.nav.ready ? this.nav.stats.ms + ' ms' : 'no'})`);
    return this;
  }

  _buildHotspots() {
    const hs = [];
    const sp = this.world?.spawnPoints || {};
    for (const k of ['A', 'B', 'FFA']) for (const s of sp[k] || []) hs.push({ pos: s.position.clone(), kind: k, w: 1 });
    for (const c of this.world?.coverPoints || []) hs.push({ pos: (c.position || c).clone(), kind: 'cover', w: 0.5 });
    for (const h of this.world?.hotspots || []) hs.push({ pos: (h.position || h).clone(), kind: 'hot', w: h.w ?? 2 });
    if (this.nav.ready) {
      for (let i = 0; i < 40; i++) {
        const p = this.nav.randomPoint(new THREE.Vector3());
        if (p) hs.push({ pos: p, kind: 'random', w: 1 });
      }
    }
    // centro del mapa
    const b = this.world?.bounds;
    if (b && !b.isEmpty()) {
      const c = b.getCenter(new THREE.Vector3());
      const p = this.nav.ready ? this.nav.closest(c, new THREE.Vector3(), { x: 12, y: 20, z: 12 }) : c;
      if (p) hs.push({ pos: p, kind: 'center', w: 2 });
    }
    this.hotspots = hs;
  }

  /** Coberturas del nivel útiles (≥ 0,9 m) ya proyectadas sobre el navmesh (una vez, no en cada consulta). */
  _buildCovers() {
    this._covers = [];
    for (const c of this.world?.coverPoints || []) {
      if (c.height !== undefined && c.height < 0.9) continue; // demasiado baja incluso agachado
      const p = c.position || c;
      const pos = this.nav.ready ? this.nav.closest(p, new THREE.Vector3(), { x: 0.8, y: 2, z: 0.8 }) : p.clone();
      if (pos) this._covers.push({ pos, normal: c.normal || null, height: c.height ?? 1.2 });
    }
  }

  _bindEvents() {
    const bus = this.bus;
    const now = () => this.time;
    this._offs.push(bus.on('weapon:fire', (e) => {
      const s = e?.shooter;
      if (!s) return;
      s._lastFireT = now();
      const id = e.weaponId || '';
      const radius = (id === 'halcon_sr' ? 140 : id === 'bravo_pistol' ? 60 : id === 'trueno_sg' ? 85 : 95) * this.diff.hearingMul;
      this._hearAll(s, s.position, radius, 0.06);
    }));
    this._offs.push(bus.on('footstep', (e) => {
      const s = e?.entity;
      if (!s || s.isBot && !s.alive) return;
      const radius = (e.sprint ? 24 : e.crouch ? 5 : 14) * this.diff.hearingMul;
      this._hearAll(s, e.position || s.position, radius, 0.1);
    }));
    this._offs.push(bus.on('explosion', (e) => {
      if (!e?.position) return;
      for (const b of this.bots) {
        if (!b.alive || b.position.distanceTo(e.position) > 70) continue;
        b.brain.lookAt = e.position.clone();
        b.brain.lookUntil = this.time + 1.5;
        if (e.attacker && this.combat.isHostile(b, e.attacker)) b.brain.hear(e.attacker, e.attacker.position, this.time, 4);
      }
    }));
    // granada que rebota cerca → huir (cada bot reacciona una vez por granada, con su tiempo de reacción)
    this._offs.push(bus.on('grenade:bounce', (e) => {
      if (!e?.position) return;
      for (const b of this.bots) {
        // también se apartan de las granadas aliadas (el daño de grupo depende de las reglas del modo)
        if (!b.alive || b.position.distanceToSquared(e.position) > 49) continue;
        b.brain.evade(e.position, this.time);
      }
    }));
    // el jugador recibe daño → sus aliados se enteran de dónde viene
    this._offs.push(bus.on('player:damaged', (e) => {
      const a = e?.attacker;
      if (!a || !a.alive) return;
      const pl = this.match?.player;
      for (const b of this.bots) {
        if (!b.alive || !pl || b.team == null || b.team !== pl.team) continue;
        if (b.position.distanceTo(pl.position) < 45) b.brain.hear(a, a.position, this.time, 2.5);
      }
    }));
  }

  _hearAll(source, pos, radius, noiseK) {
    const r2 = radius * radius;
    for (const b of this.bots) {
      if (!b.alive || b === source || !this.combat.isHostile(b, source)) continue;
      const d2 = b.position.distanceToSquared(pos);
      if (d2 > r2) continue;
      const d = Math.sqrt(d2);
      b.brain.hear(source, pos, this.time, d * noiseK);
    }
  }

  // ------------------------------------------------------------------ spawn
  _pickLoadout(team, requested) {
    if (requested?.primary) return { secondary: 'bravo_pistol', grenades: 2, ...requested };
    // como mucho un francotirador por equipo
    const snipers = this.bots.filter((b) => b.team === team && b.loadout.primary === 'halcon_sr').length;
    const opts = LOADOUTS.filter((l) => !(l.primary === 'halcon_sr' && snipers >= 1));
    let tot = opts.reduce((a, l) => a + l.w, 0);
    let r = Math.random() * tot;
    for (const l of opts) {
      r -= l.w;
      if (r <= 0) return { primary: l.primary, secondary: 'bravo_pistol', grenades: 2 };
    }
    return { primary: 'toro_ar', secondary: 'bravo_pistol', grenades: 2 };
  }

  async spawn({ team = null, name, position, yaw = 0, loadout } = {}) {
    const bot = new Bot({ manager: this, team, name, loadout: this._pickLoadout(team, loadout) });
    bot.brain = new BotBrain(bot, this);
    // aspecto: rotar variantes del equipo
    const key = team === 'A' || team === 'B' ? team : 'FFA';
    const list = this.assets.variantsFor(key);
    const variant = list[this._variantIdx[key]++ % list.length];
    const lookTeam = team ?? (variant.id.startsWith('lobos') ? 'A' : 'B');
    try {
      const av = new SoldierAvatar({ engine: this.engine, assets: this.assets });
      await av.build({ team: lookTeam, variant });
      await av.setWeapon(bot.weapon.id);
      av.addedTo(this.engine.scene);
      bot.avatar = av;
      bot.variant = variant.id;
    } catch (e) {
      console.error('[ai] no se pudo crear el soldado', e);
    }
    this.bots.push(bot);
    this.combat.register(bot);
    bot.respawn(position ? position.clone() : new THREE.Vector3(), yaw);
    // primera pose (hitboxes válidas desde el principio)
    bot.updateAvatar(0, true);
    if (!this._munecos && bot.avatar) (this._munecos = new GrupoMunecos(this.collision)).ensaya(bot.avatar);
    this.bus.emit('bot:spawn', { bot, entity: bot });
    return bot;
  }

  respawn(bot, position, yaw = 0) {
    if (!bot) return;
    this.bus.emit('bot:levanta', { bot, entity: bot }); // el cuerpo aún está en su sitio: ArmasSuelo se queda con su arma
    bot.brain.reset();
    bot.respawn(position.clone(), yaw);
    bot.updateAvatar(0, true);
    if (bot.avatar) bot.avatar.setVisible(true);
    this.bus.emit('bot:spawn', { bot, entity: bot });
  }

  onBotDamaged(bot, amount, info) {
    bot.brain.onDamaged(info.attacker, this.time);
    if (amount > 15) this.voice(bot, 'hurt', 0.35);
  }

  /** Aviso de voz (`bot:voice`) con probabilidad y enfriamiento por bot (2,5 s). */
  voice(bot, line, chance = 1) {
    if (!bot.alive || Math.random() > chance || this.time < (bot._voiceT || 0)) return;
    bot._voiceT = this.time + 2.5;
    this.bus.emit('bot:voice', { entity: bot, line });
  }

  onBotKilled(bot) {
    // Match escucha 'kill' (lo emite Combat) y programa el respawn
    this.bus.emit('bot:death', { bot, entity: bot });
  }

  // ------------------------------------------------------------------ servicios para los cerebros
  /** Apunta una comprobación de visión. Quien empieza a mirar termina, aunque se pase: el límite se aplica en update(). */
  takeLOS() {
    this.losBudget--;
    this.stats.los++;
  }

  reportSighting(bot, enemy, now) {
    for (const b of this.bots) {
      if (b === bot || !b.alive || b.team == null || b.team !== bot.team) continue;
      this._reports.push({ to: b, enemy, pos: enemy.position.clone(), at: now + 0.4 + Math.random() * 0.6 });
    }
  }

  countAllies(bot, radius) {
    let n = 0;
    const r2 = radius * radius;
    for (const e of this.combat.entities) {
      if (e === bot || !e.alive || e.team == null || e.team !== bot.team) continue;
      if (e.position.distanceToSquared(bot.position) < r2) n++;
    }
    return n;
  }

  /**
   * Punto de cobertura respecto a una amenaza: primero los puntos del nivel (world.coverPoints con
   * normal y altura), después muestras del navmesh; se valida con rayos (presupuesto acotado).
   * Devuelve { pos, crouch } o null.
   */
  findCover(bot, threatEye, radius = 14) {
    const nav = this.nav;
    const cands = [];
    const tx = threatEye.x, tz = threatEye.z;
    for (const c of this._covers || []) {
      const p = c.pos;
      const d = Math.hypot(p.x - bot.position.x, p.z - bot.position.z);
      if (d > radius) continue;
      if (c.normal) {
        // la amenaza debe quedar al otro lado del obstáculo
        const dx = tx - p.x, dz = tz - p.z;
        const l = Math.hypot(dx, dz) || 1;
        if ((dx * c.normal.x + dz * c.normal.z) / l > -0.35) continue;
      }
      cands.push({ pos: p, d, pre: true, h: c.height });
    }
    if (nav.ready) {
      for (let i = 0; i < 10; i++) {
        const p = nav.randomAround(bot.position, radius, new THREE.Vector3());
        if (!p) continue;
        const d = p.distanceTo(bot.position);
        if (d < 1.5) continue;
        cands.push({ pos: p, d });
      }
    }
    const tb = Math.hypot(tx - bot.position.x, tz - bot.position.z);
    // preferir cercanos; los del nivel ganan un poco
    cands.sort((a, b) => (a.d - (a.pre ? 3 : 0)) - (b.d - (b.pre ? 3 : 0)));
    let best = null;
    let checks = 0;
    for (const c of cands) {
      if (checks >= 7) break;
      const dt = Math.hypot(c.pos.x - tx, c.pos.z - tz);
      if (dt < Math.min(7, tb * 0.6)) continue; // no acercarse a la amenaza
      // occupied by an ally?
      if (this.bots.some((o) => o !== bot && o.alive && o.brain.cover && o.brain.cover.pos.distanceToSquared(c.pos) < 1.2)) continue;
      checks++;
      const crouchEye = _v.set(c.pos.x, c.pos.y + 1.0, c.pos.z);
      this.stats.los++;
      if (this.collision.lineOfSight(threatEye, crouchEye)) continue;
      const standEye = _v2.set(c.pos.x, c.pos.y + 1.62, c.pos.z);
      this.stats.los++;
      const hiddenStand = !this.collision.lineOfSight(threatEye, standEye);
      const score = c.d - (c.pre ? 3 : 0) + (hiddenStand ? 1.5 : 0);
      if (!best || score < best.score) best = { pos: c.pos, crouch: !hiddenStand, score };
      if (!hiddenStand) break; // cobertura baja (agachado oculto, de pie dispara): ideal
    }
    return best;
  }

  pickRoamGoal(bot) {
    const pl = this.match?.player;
    // aliados del jugador: acompañarle a menudo
    if (pl && pl.alive && bot.team != null && bot.team === pl.team && Math.random() < 0.45 && this.nav.ready) {
      const fwd = _v.set(-Math.sin(pl.yaw || 0), 0, -Math.cos(pl.yaw || 0));
      const c = _v2.copy(pl.position).addScaledVector(fwd, 8 + Math.random() * 8);
      const p = this.nav.randomAround(c, 7, new THREE.Vector3());
      if (p) return p;
    }
    const hs = this.hotspots;
    if (!hs.length) return this.nav.ready ? this.nav.randomAround(bot.position, 30, new THREE.Vector3()) : null;
    const enemyKey = bot.team === 'A' ? 'B' : bot.team === 'B' ? 'A' : null;
    let tot = 0;
    const ws = hs.map((h) => {
      let w = h.w;
      if (h.kind === enemyKey) w *= 2.2;
      if (h.kind === bot.team) w *= 0.25;
      const d = h.pos.distanceTo(bot.position);
      if (d < 8) w *= 0.1;
      tot += w;
      return w;
    });
    let r = Math.random() * tot;
    for (let i = 0; i < hs.length; i++) {
      r -= ws[i];
      if (r <= 0) {
        const base = hs[i].pos;
        const p = this.nav.ready ? this.nav.randomAround(base, 6, new THREE.Vector3()) : base.clone();
        return p || base.clone();
      }
    }
    return hs[0].pos.clone();
  }

  // ------------------------------------------------------------------ bucle
  update(dt) {
    if (!dt) return;
    const t0 = performance.now();
    this.time = this.engine.time.elapsed;
    this.ctx.time = this.time;
    this.frame++;
    this.losBudget = this.losPerFrame;
    this.stats.los = 0;
    const now = this.time;

    // avisos del equipo
    for (let i = this._reports.length - 1; i >= 0; i--) {
      const r = this._reports[i];
      if (now < r.at) continue;
      this._reports.splice(i, 1);
      if (r.to.alive && r.enemy.alive) r.to.brain.hear(r.enemy, r.pos, now, 1.5);
    }
    // radar (racha CHIVATO)
    if (this.match?.radarActive && this.frame % 45 === 0) {
      for (const b of this.bots) {
        if (!b.alive) continue;
        const key = this.match.mode?.teams ? b.team : b;
        if (!this.match.radarActive(key)) continue;
        for (const e of this.combat.entities) if (e.alive && this.combat.isHostile(b, e) && e.position.distanceTo(b.position) < 90) b.brain.hear(e, e.position, now, 3);
      }
    }

    // cámara para LOD
    const cam = this.engine.camera;
    cam.getWorldPosition(_cam);
    _pm.multiplyMatrices(cam.projectionMatrix, cam.matrixWorldInverse);
    _frustum.setFromProjectionMatrix(_pm);
    // zoom (miras): las distancias de LOD se dividen por el aumento respecto al FOV normal
    const fov = cam.fov || 75;
    this._fov0 = Math.max(this._fov0 || 0, fov);
    const zoom = Math.max(1, Math.tan((this._fov0 * Math.PI) / 360) / Math.tan((fov * Math.PI) / 360));

    const n = this.bots.length;
    const probe = this.engine.world?.ambientProbe;
    const P = this._prof || (this._prof = { perceive: 0, think: 0, act: 0, motion: 0, anim: 0 });
    let tA = 0, tB = 0, tC = 0, tD = 0, tE = 0, q;
    // Percepción ~7 Hz, antes de que nadie actúe: todos ven el mismo instante. Mira primero quien más lleva esperando, y si
    // se acaba el presupuesto de visión los demás esperan al fotograma siguiente con su tiempo acumulado. Recorrer la lista
    // en orden daba siempre la vista (y la partida) al bando creado primero.
    for (let i = 0; i < n; i++) {
      const bot = this.bots[i];
      if (bot.alive) bot._pAcc = (bot._pAcc ?? (i / n) * 0.14) + dt;
    }
    q = performance.now();
    while (this.losBudget > 0) {
      let bot = null;
      for (const b of this.bots) if (b.alive && b._pAcc >= 0.14 && (!bot || b._pAcc > bot._pAcc)) bot = b;
      if (!bot) break;
      bot.brain.perceive(now, bot._pAcc);
      bot._pAcc = 0;
      this.stats.perceive++;
    }
    tA += performance.now() - q;
    for (let k = 0; k < n; k++) {
      const i = (k + this.frame) % n; // turno rotatorio: nadie dispara siempre antes que los demás
      const bot = this.bots[i];
      if (bot.alive) {
        // decisión ~4 Hz, escalonada
        bot._tAcc = (bot._tAcc ?? (i / n) * 0.25) + dt;
        if (bot._tAcc >= 0.25) {
          bot._tAcc = 0;
          q = performance.now();
          bot.brain.think(now);
          tB += performance.now() - q;
          this.stats.think++;
        }
        q = performance.now();
        bot.brain.act(dt, now);
        tC += performance.now() - q;
      }
      q = performance.now();
      bot.updateMotion(dt);
      tD += performance.now() - q;
      // animación con LOD: cada frame solo de cerca y en pantalla
      q = performance.now();
      const d = bot.position.distanceTo(_cam) / zoom;
      _sphere.center.copy(bot.position).y += 0.9;
      _sphere.radius = 1.4;
      const vis = _frustum.intersectsSphere(_sphere);
      const hasta = CARGA.animacion;
      let step = vis ? (d < hasta[0] ? 1 : d < hasta[1] ? 2 : d < hasta[2] ? 3 : 4) : 8;
      if (!bot.alive && now - bot.deathTime > 4) step = 1e9; // cadáver quieto
      bot._aAcc = (bot._aAcc || 0) + dt;
      bot._aCnt = (bot._aCnt ?? i) + 1; // fase inicial distinta por bot: no animar a todos en el mismo frame
      const full = bot._aCnt >= step || !bot.avatar?._hbReady;
      // a media tasa y en pantalla (14-32 m): los frames intermedios interpolan entre las dos últimas poses; más
      // lejos (20 y 15 Hz, LOD1-2) la pose se queda quieta entre actualizaciones (la interpolación cuesta ~0,03 ms/bot)
      const interp = this.animInterp !== false && vis && step === 2 && !!bot.avatar?.snapInterp;
      if (full) {
        bot.updateAvatar(Math.min(bot._aAcc, 0.25), true, vis ? 1 : 0);
        if (interp) bot.avatar.snapInterp(!bot._ipOn);
        bot._ipOn = interp;
        bot._ipStep = step;
        bot._aAcc = 0;
        bot._aCnt = 0;
        this.stats.anim++;
      } else {
        bot.updateAvatar(0, false);
        if (bot._ipOn && vis) bot.avatar.interpolate(Math.min(1, bot._aCnt / bot._ipStep));
      }
      if (bot.avatar) bot.avatar.setLod(0, d);
      // luz ambiente del sitio (sonda del lightmap): ~3 muestras por segundo y bot, con las fases repartidas;
      // al reaparecer lejos se fija de golpe en vez de fundirse desde el sitio anterior
      if (probe && bot.avatar) {
        bot._ambAcc = (bot._ambAcc ?? (i / n) * 0.3) + dt;
        const moved = !bot._ambPos || bot._ambPos.distanceToSquared(bot.position) > 9;
        if (bot._ambAcc >= 0.3 || moved) {
          bot._ambAcc = 0;
          _amb.copy(bot.position);
          _amb.y += 1.3;
          bot._ambT = probe.factor(_amb) ?? bot._ambT ?? 1;
          if (moved) { bot._amb = bot._ambT; (bot._ambPos ||= new THREE.Vector3()).copy(bot.position); }
        }
        if (bot._ambAcc === 0 && !moved) bot._ambPos.copy(bot.position);
        bot._amb = (bot._amb ?? bot._ambT) + (bot._ambT - (bot._amb ?? bot._ambT)) * (1 - Math.exp(-4 * dt));
        bot.avatar.setAmbient(bot._amb);
      }
      tE += performance.now() - q;
    }
    const k = 0.05;
    P.perceive += (tA - P.perceive) * k;
    P.think += (tB - P.think) * k;
    P.act += (tC - P.act) * k;
    P.motion += (tD - P.motion) * k;
    P.anim += (tE - P.anim) * k;
    this.stats.ms = performance.now() - t0;
    this.stats.prof = P;
    if (this.debug) this._debugDraw();
  }

  _debugDraw() {
    if (!this._dbg) {
      this._dbg = new THREE.Group();
      this.engine.scene.add(this._dbg);
      this._dbgMat = new THREE.LineBasicMaterial({ color: 0x00ff88 });
    }
    if (this.frame % 10) return;
    for (const c of [...this._dbg.children]) { c.geometry.dispose(); this._dbg.remove(c); }
    for (const b of this.bots) {
      if (!b.alive || !b.path) continue;
      const pts = [b.position.clone().setY(b.position.y + 0.2), ...b.path.slice(b.pathIdx).map((p) => p.clone().setY(p.y + 0.2))];
      if (pts.length < 2) continue;
      const g = new THREE.BufferGeometry().setFromPoints(pts);
      this._dbg.add(new THREE.Line(g, this._dbgMat));
    }
  }

  dispose() {
    for (const off of this._offs) off();
    this._offs = [];
    for (const b of this.bots) {
      this.combat.unregister?.(b);
      b.avatar?.dispose();
    }
    this.bots = [];
    if (this._dbg) this._dbg.removeFromParent();
    this.nav.dispose();
    if (window.__BDB_AI === this) window.__BDB_AI = null;
  }
}

export default BotManager;
