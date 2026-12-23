// Cerebro de un bot: percepción (vista con cono y detección progresiva, oído, avisos del equipo),
// selección de objetivo y decisiones por utilidad (combatir, cubrirse, recargar, flanquear,
// cazar, patrullar/apoyar, retirarse, granadas) + control de tiro por ráfagas.
//
// Se mueven como gente entrenada: por parejas (uno abre y el otro va detrás, a un lado), al cazar se turnan (uno avanza y el
// otro cubre), miran a donde lleva el camino y barren la esquina antes de llegar, bajan el paso cerca del peligro, van
// agachados junto a los muros bajos, tras una cobertura se asoman por el lado y se paran a mirar al llegar a un sitio.
import * as THREE from 'three/webgpu';
import { FRAG } from '../weapons/WeaponDefs.js';
import { Bot, wrapPi } from './Bot.js';
import { MARCHA } from './difficulty.js';

const _v = new THREE.Vector3();
const _v2 = new THREE.Vector3();
const _v3 = new THREE.Vector3();
const _dir = new THREE.Vector3();
const _aim = new THREE.Vector3();
const _right = new THREE.Vector3();
const UP = new THREE.Vector3(0, 1, 0);
const DEG = Math.PI / 180;

const lim = (x, a, b) => (x < a ? a : x > b ? b : x);
const rand = (a, b) => a + Math.random() * (b - a);

export class BotBrain {
  constructor(bot, mgr) {
    this.bot = bot;
    this.mgr = mgr;
    this.reset();
    this._ph = [Math.random() * 10, Math.random() * 10, Math.random() * 10, Math.random() * 10];
  }

  reset() {
    this.mode = 'roam';
    this.target = null;
    this.trackT = 0;
    this.burstLeft = 0;
    this.pauseUntil = 0;
    this.strafeSign = Math.random() < 0.5 ? -1 : 1;
    this.strafeUntil = 0;
    this.cover = null; // { pos, until, state }
    this.coverCheckT = 0;
    this.crouchUntil = 0;
    this.grenadeCd = this.mgr.time + rand(6, 14);
    this.grenadeAct = null;
    this.evadeGoal = null;
    this.evadeUntil = 0;
    this.roamUntil = 0;
    this.lookAt = null;
    this.lookUntil = 0;
    this.huntPos = null;
    this.flank = null;
    this.headAim = false;
    this.lastThink = 0;
    this.spottedLineT = 0;
    this.sigueA = null; // compañero al que acompaña
    this.leSigue = null; // y quién le acompaña a él
    this.miraPareja = 0;
    this.sigueHasta = 0;
    this.lado = Math.random() < 0.5 ? -1 : 1; // por qué lado le acompaña
    this.saltaHasta = -10; // turno de avance por saltos
    this.prisa = 0; // m/s de la ronda
    this.paradaHasta = 0;
    this.vistazo = null; // { yaw, pitch, hasta }: a dónde mira mientras no hay nadie
    this.agachaHasta = 0;
    this.veSitio = false; // ¿tiene a la vista el sitio donde cree que está el rival?
    this.empuje = false; this.empujeHasta = 0; this.empujeA = null; this.acercaHasta = 0;
    this.corre = false; // corre mirando a donde va, no a quien le dispara
    if (this.bot) { this.bot.pausa = false; this.bot.asomoObj = 0; }
  }

  // ------------------------------------------------------------------ memoria
  rec(e) {
    let r = this.bot.memory.get(e);
    if (!r) {
      r = { e, pos: new THREE.Vector3(), seenT: -100, firstSeenT: -100, visible: false, awareness: 0, heardT: -100, heardPos: new THREE.Vector3() };
      this.bot.memory.set(e, r);
    }
    return r;
  }

  hear(e, pos, now, noise = 0) {
    if (!e || !e.alive) return;
    const r = this.rec(e);
    r.heardT = now;
    r.heardPos.copy(pos);
    if (noise > 0) r.heardPos.add(_v.set(rand(-noise, noise), 0, rand(-noise, noise)));
    r.awareness = Math.max(r.awareness, 0.35);
  }

  /** Granada cerca: correr a un punto alejado (respeta el tiempo de reacción). */
  evade(pos, now) {
    if (now < (this.evadeUntil || 0)) return;
    const bot = this.bot;
    const nav = this.mgr.nav;
    _dir.subVectors(bot.position, pos).setY(0);
    if (_dir.lengthSq() < 1e-4) _dir.set(Math.random() - 0.5, 0, Math.random() - 0.5);
    _dir.normalize();
    let goal = null;
    for (let i = 0; i < 4 && !goal; i++) {
      const a = (i - 1.5) * 0.5;
      const c = Math.cos(a), s = Math.sin(a);
      _v.set(_dir.x * c - _dir.z * s, 0, _dir.x * s + _dir.z * c).multiplyScalar(8).add(bot.position);
      goal = nav.ready ? nav.closest(_v, new THREE.Vector3(), { x: 2, y: 3, z: 2 }) : _v.clone();
      if (goal && goal.distanceTo(pos) < 5) goal = null;
    }
    if (!goal) return;
    const react = rand(this.mgr.diff.reaction[0], this.mgr.diff.reaction[1]);
    this.evadeUntil = now + react + 2.2;
    this.evadeGoal = goal;
    this.evadeStart = now + react;
    this.cover = null;
    this.mgr.voice(bot, 'grenadeIncoming', 0.6);
  }

  onDamaged(attacker, now) {
    if (!attacker || attacker === this.bot || !attacker.alive) return;
    const r = this.rec(attacker);
    r.heardT = now;
    r.heardPos.copy(attacker.position);
    r.awareness = Math.max(r.awareness, 0.75);
    // girarse hacia el atacante
    this.lookAt = attacker.position.clone();
    this.lookUntil = now + 1.2;
    if (this.cover && this.cover.state === 'hold') this.cover.until = Math.min(this.cover.until, now + 0.3);
  }

  // ------------------------------------------------------------------ percepción (≈ 7 Hz)
  perceive(now, dtTick) {
    const bot = this.bot;
    const mgr = this.mgr;
    const D = mgr.diff;
    const combat = mgr.combat;
    const cosHalf = Math.cos((D.fov * 0.5) * DEG);
    const yaw = bot.aimYaw;
    const fx = -Math.sin(yaw), fz = -Math.cos(yaw);
    const ents = combat.entities;
    for (let i = 0; i < ents.length; i++) {
      const e = ents[i];
      if (e === bot || !e.alive || !combat.isHostile(bot, e)) {
        if (!e.alive) bot.memory.delete(e);
        continue;
      }
      const r = this.rec(e);
      const eye = e.eyePosition || e.position;
      _dir.subVectors(eye, bot.eyePosition);
      const dist = _dir.length();
      const recentlyHit = bot.lastAttacker === e && now - bot.lastDamageTime < 1.5;
      if (dist > D.viewDist && !recentlyHit) {
        r.visible = false;
        r.awareness = Math.max(0, r.awareness - dtTick * 0.3);
        continue;
      }
      const hx = _dir.x / (dist || 1), hz = _dir.z / (dist || 1);
      const hl = Math.hypot(hx, hz) || 1;
      const cosA = (hx * fx + hz * fz) / hl;
      const inFov = cosA > cosHalf || dist < 3.2 || recentlyHit;
      if (!inFov) {
        r.visible = false;
        r.awareness = Math.max(0, r.awareness - dtTick * 0.25);
        continue;
      }
      mgr.takeLOS();
      Bot.targetPoint(e, true, _v);
      let los = mgr.collision.lineOfSight(bot.eyePosition, _v);
      if (!los) {
        mgr.takeLOS();
        Bot.targetPoint(e, false, _v);
        los = mgr.collision.lineOfSight(bot.eyePosition, _v);
      }
      if (!los) {
        if (r.visible) r.lostT = now;
        r.visible = false;
        r.awareness = Math.max(0, r.awareness - dtTick * 0.2);
        continue;
      }
      // detección progresiva: rápida de cerca, lenta a distancia, más rápida si se mueve o dispara
      const moving = Math.hypot(e.velocity?.x || 0, e.velocity?.z || 0) > 1.2 ? 1.6 : 1;
      const crouch = e.crouched || e.state === 'crouch' ? 0.6 : 1;
      const central = cosA > 0.94 ? 1.5 : 1;
      const firing = now - (e._lastFireT ?? -10) < 1.0 ? 3 : 1;
      const rate = D.detectMul * 9 / Math.max(1, Math.pow(dist / 12, 1.6)) * moving * crouch * central * firing * (recentlyHit ? 4 : 1);
      r.awareness = Math.min(1, r.awareness + rate * dtTick);
      if (r.awareness >= 1) {
        if (!r.visible) {
          r.firstSeenT = now;
          this.mgr.reportSighting(bot, e, now);
          if (now - this.spottedLineT > 6) {
            this.spottedLineT = now;
            mgr.voice(bot, 'spotted');
          }
        }
        r.visible = true;
        r.pos.copy(e.position);
        r.seenT = now;
      }
    }
  }

  // ------------------------------------------------------------------ decisiones (≈ 4 Hz)
  think(now) {
    const bot = this.bot;
    const mgr = this.mgr;
    const D = mgr.diff;
    const w = bot.weapon;
    this.lastThink = now;

    // objetivo
    let best = null, bestScore = -1e9;
    let known = null, knownT = -1e9;
    let visibleCount = 0;
    for (const r of bot.memory.values()) {
      const e = r.e;
      if (!e.alive) continue;
      const d = e.position.distanceTo(bot.position);
      if (r.visible) {
        visibleCount++;
        let s = 120 - d;
        if (e === this.target) s += 25;
        if (e === bot.lastAttacker && now - bot.lastDamageTime < 3) s += 35;
        if (e.isPlayer) s += 3;
        if (s > bestScore) { bestScore = s; best = r; }
      } else {
        const t = Math.max(r.seenT, r.heardT);
        const t2 = t + (r === this.huntRec && this.mode !== 'roam' ? 2.5 : 0); // no cambiar de presa a cada ruido
        if (now - t < 9 && t2 > knownT) { knownT = t2; known = r; }
      }
    }
    const prevTarget = this.target;
    this.target = best ? best.e : null;
    if (this.target !== prevTarget) {
      this.trackT = 0;
      this.headAim = Math.random() < D.headChance;
      this.burstLeft = 0;
    }
    const hp = bot.health / bot.maxHealth;
    const underFire = now - bot.lastDamageTime < 1.6;

    // ¿recargar?
    if (!w.reloading && w.ammo < w.def.magSize) {
      const low = w.ammo <= Math.max(1, Math.floor(w.def.magSize * 0.25));
      if (w.empty || (!best && low) || (!best && !known && w.ammo < w.def.magSize * 0.7)) this._reload();
    }

    // modo
    const prevMode = this.mode;
    if (best) {
      if (hp < 0.35 && underFire && D.coverSkill > Math.random() * 0.8) this.mode = 'retreat';
      else this.mode = 'combat';
    } else if (known && this.cover && now - Math.max(known.seenT, known.heardT) < 8) {
      this.mode = 'cubierto'; // tras la cobertura no se ve al rival: eso no es haberlo perdido
      this.huntRec = known;
    } else if (known) {
      this.mode = 'hunt';
      this.huntRec = known;
    } else if (this.mode !== 'roam') {
      this.mode = 'roam';
      this.roamUntil = 0;
      bot.stop();
    }

    if (this.mode === 'combat' && prevMode !== 'combat' && prevMode !== 'cubierto') this.combatStart = now;
    bot.wantSprint = false;
    bot.pausa = false;
    this.corre = false;
    if (!this.cover) bot.asomoObj = 0;
    if (this.mode !== 'roam') { this.sigueA = null; this.paradaHasta = 0; }
    // huida de granada: tiene prioridad sobre el resto durante ~2 s
    if (this.evadeGoal && now < this.evadeUntil) {
      if (now >= this.evadeStart) {
        bot.strafeDir.set(0, 0, 0);
        bot.wantCrouch = false;
        bot.wantSprint = true;
        bot.setGoal(this.evadeGoal, MARCHA.esprint);
        this.corre = true;
      }
      return;
    }
    this.evadeGoal = null;
    switch (this.mode) {
      case 'combat': this._planCombat(now, best, underFire, visibleCount); break;
      case 'retreat': this._planRetreat(now, best); break;
      case 'cubierto': bot.strafeDir.set(0, 0, 0); if (!this._cubierto(now, this._sitio(known))) this._planHunt(now, known); break;
      case 'hunt': this._planHunt(now, known); break;
      default: this._planRoam(now); break;
    }
  }

  _reload() {
    const bot = this.bot;
    const dur = bot.weapon.startReload(this.mgr.ctx);
    if (dur > 0) {
      bot.avatar?.playReload(dur);
      this.mgr.voice(bot, 'reload', 0.5);
    }
  }

  _planCombat(now, r, underFire, visibleCount) {
    const bot = this.bot;
    const mgr = this.mgr;
    const D = mgr.diff;
    const w = bot.weapon;
    const e = r.e;
    const d = e.position.distanceTo(bot.position);
    const ideal = w.idealRange;
    bot.strafeDir.set(0, 0, 0);

    // --- granada en un tiroteo atascado: rival a media distancia, agachado o tras cobertura, desde hace un rato
    if (!this.grenadeAct && bot.grenades > 0 && now > this.grenadeCd && mgr.canThrowGrenades && d > 10 && d < 28 &&
        now - (this.combatStart ?? now) > 4 && (e.crouched || this.cover?.state === 'hold' || this.cover?.state === 'peek')) {
      if (Math.random() < D.grenadeChance * 0.6 && this._startGrenade(e.position, now)) return;
      this.grenadeCd = now + rand(4, 8);
    }

    // --- cobertura: bajo fuego con poca vida o recargando expuesto
    const wantCover = (underFire && bot.health < 70 && Math.random() < D.coverSkill) || (w.reloading && d < 45 && Math.random() < D.coverSkill);
    if (this.cover && this._cubierto(now, r.pos)) return;
    if (wantCover && now > this.coverCheckT) {
      this.coverCheckT = now + 1.5;
      const c = mgr.findCover(bot, e.eyePosition || e.position, 14);
      if (c) {
        this.cover = { pos: c.pos, crouch: c.crouch, state: 'moving', until: now + 6, veces: 0 };
        bot.setGoal(c.pos, MARCHA.carrera);
        this._cubierto(now, r.pos);
        return;
      }
    }

    // --- empujar si superamos en número o el objetivo está tocado
    const allies = mgr.countAllies(bot, 18);
    if (now > this.empujeHasta || this.empujeA !== e) { // se decide y se mantiene un rato: ni titubeos ni idas y venidas
      this.empujeHasta = now + rand(1.6, 3.2);
      this.empujeA = e;
      this.empuje = (allies >= visibleCount + 1 && bot.health > 60) || (e.health !== undefined && e.health < 35 && Math.random() < 0.75);
    }
    const push = this.empuje;
    const sigue = now < this.acercaHasta;
    const strafeSpeed = D.strafeSpeed;
    if (w.def.class === 'sniper') {
      // francotirador: quieto, agachado, a distancia
      bot.stop();
      bot.wantCrouch = d > 20;
      if (d < 15) this._moveAway(e, MARCHA.trote);
      return;
    }
    if (d > ideal * (sigue ? 1.25 : 1.7) || (push && d > ideal * (sigue ? 0.5 : 0.75))) {
      if (!sigue) this.acercaHasta = now + rand(1.2, 2.4);
      // acercarse disparando
      this._approach(e.position, Math.min(d - ideal * 0.8, 12), push ? MARCHA.trote : 2.4);
      bot.wantCrouch = false;
      return;
    }
    if (d < ideal * 0.45 && w.def.class !== 'shotgun') {
      this._moveAway(e, strafeSpeed);
      return;
    }
    // strafe lateral
    bot.stop();
    if (now > this.strafeUntil) {
      this.strafeSign = Math.random() < 0.55 ? -this.strafeSign : this.strafeSign;
      this.strafeUntil = now + rand(0.9, 2) / Math.max(0.3, D.strafeSkill);
      if (Math.random() < D.crouchChance && d > 12) this.crouchUntil = now + rand(1.5, 3.5);
      if (Math.random() > D.strafeSkill) this.strafeSign = 0;
    }
    bot.wantCrouch = now < this.crouchUntil;
    if (this.strafeSign !== 0 && !bot.wantCrouch) {
      _dir.subVectors(e.position, bot.position).setY(0).normalize();
      _right.set(-_dir.z, 0, _dir.x).multiplyScalar(this.strafeSign);
      _v.copy(bot.position).addScaledVector(_right, 1.6);
      if (mgr.nav.ready && !mgr.nav.walkableLine(bot.position, _v)) {
        this.strafeSign = -this.strafeSign;
        _right.negate();
      }
      bot.strafeDir.copy(_right).multiplyScalar(strafeSpeed);
    }
  }

  /** Dónde cree que está alguien a quien no ve. */
  _sitio(r) { return r.seenT >= r.heardT ? r.pos : r.heardPos; }

  /**
   * Tras una cobertura: correr hasta ella mirando a dónde se va, agacharse al llegar, aguantar (y recargar) y asomarse: por
   * encima si es baja, dando un paso al lado si es alta. Devuelve false si ya no hay cobertura que valga.
   */
  _cubierto(now, amenaza) {
    const bot = this.bot;
    const c = this.cover;
    if (!c) return false;
    if (c.state === 'moving') {
      const queda = bot.restante(8);
      this.corre = queda > 2.5 && bot.moveSpeed > 3;
      bot.wantCrouch = c.crouch && queda < 1;
      if (bot.atGoal || bot.position.distanceTo(c.pos) < 0.4) {
        c.state = 'hold';
        c.until = now + rand(0.9, 2.2);
        bot.stop();
      } else if (now > c.until) { this.cover = null; return false; }
      return true;
    }
    if (c.state === 'hold') {
      bot.wantCrouch = c.crouch;
      bot.asomoObj = 0;
      if (now > c.until && !bot.weapon.reloading) {
        c.state = 'peek';
        c.until = now + rand(1.5, 3.2);
        c.veces = (c.veces || 0) + 1;
        const p = c.crouch ? null : this._salida(c, amenaza);
        if (p) { bot.setGoal(p, MARCHA.andar); bot.asomoObj = c.lado; } else if (!c.crouch) { this.cover = null; return false; }
        bot.wantCrouch = false;
      }
      return true;
    }
    // asomado
    bot.wantCrouch = false;
    const tocado = now - bot.lastDamageTime < 0.5;
    if (now > c.until || (tocado && bot.health < 55)) {
      bot.asomoObj = 0;
      if (c.veces >= 3 || (!tocado && bot.health > 60 && Math.random() < 0.6)) { this.cover = null; return false; }
      c.state = 'moving';
      c.until = now + 3;
      bot.setGoal(c.pos, MARCHA.alerta);
    }
    return true;
  }

  /** Paso al lado desde el que se ve la amenaza sin separarse de la pared. Deja en c.lado hacia dónde (+1 = derecha). */
  _salida(c, amenaza) {
    const { nav, collision } = this.mgr;
    if (!nav.ready) return null;
    _dir.subVectors(amenaza, c.pos).setY(0).normalize();
    _v2.copy(amenaza); _v2.y += 1.3;
    for (const d of [0.55, 0.85, 1.2]) for (const s of [this.lado, -this.lado]) {
      const p = new THREE.Vector3(c.pos.x - _dir.z * s * d, c.pos.y, c.pos.z + _dir.x * s * d);
      if (!nav.walkableLine(c.pos, p)) continue;
      _v.set(p.x, p.y + 1.58, p.z);
      this.mgr.stats.los++;
      if (collision.lineOfSight(_v, _v2)) { c.lado = s; return p; }
    }
    return null;
  }

  /** Compañero más cercano en el mismo modo. */
  _companero(modo, radio) {
    const bot = this.bot;
    if (bot.team == null) return null;
    let mejor = null, m2 = radio * radio;
    for (const b of this.mgr.bots) {
      if (b === bot || !b.alive || b.team !== bot.team || b.brain.mode !== modo) continue;
      const d2 = b.position.distanceToSquared(bot.position);
      if (d2 < m2) { m2 = d2; mejor = b; }
    }
    return mejor;
  }

  /** Avance por saltos: ¿me toca moverme? Mientras uno avanza, el otro se queda quieto y cubre. */
  _turno(now) {
    if (now < this.saltaHasta) return true;
    const o = this._companero('hunt', 14);
    if (!o) return true;
    if (now < o.brain.saltaHasta) return false;
    if (now - this.saltaHasta < 0.5) return false; // que salga primero el otro
    this.saltaHasta = now + rand(1.6, 2.8);
    return true;
  }

  /** ¿Hay un muro bajo entre el peligro y yo? Entonces, agachado. */
  _muroBajo(now, amenaza) {
    const p = this.bot.position;
    for (const c of this.mgr._covers || []) {
      if (c.height > 1.45) continue;
      const dx = c.pos.x - p.x, dz = c.pos.z - p.z;
      if (dx * dx + dz * dz > 1.7 || Math.abs(c.pos.y - p.y) > 1) continue;
      if (c.normal && ((amenaza.x - p.x) * c.normal.x + (amenaza.z - p.z) * c.normal.z) / (Math.hypot(amenaza.x - p.x, amenaza.z - p.z) || 1) > -0.3) continue;
      this.agachaHasta = now + 0.9;
      break;
    }
    return now < this.agachaHasta;
  }

  _approach(target, step, speed) {
    const bot = this.bot;
    _dir.subVectors(target, bot.position).setY(0);
    const len = _dir.length();
    if (len < 0.5) return;
    _dir.normalize();
    _v.copy(bot.position).addScaledVector(_dir, Math.max(2, step));
    const p = this.mgr.nav.closest(_v, _v2) || _v;
    bot.setGoal(p, speed);
  }

  _moveAway(e, speed) {
    const bot = this.bot;
    _dir.subVectors(bot.position, e.position).setY(0).normalize();
    _v.copy(bot.position).addScaledVector(_dir, 4);
    const p = this.mgr.nav.closest(_v, _v2);
    if (p) bot.setGoal(p, speed);
  }

  _planRetreat(now, r) {
    const bot = this.bot;
    const mgr = this.mgr;
    bot.strafeDir.set(0, 0, 0);
    if (this.cover && this._cubierto(now, r.pos)) return;
    if (now > this.coverCheckT) {
      this.coverCheckT = now + 1.2;
      const c = mgr.findCover(bot, r.e.eyePosition || r.e.position, 18);
      if (c) {
        this.cover = { pos: c.pos, crouch: c.crouch, state: 'moving', until: now + 8, veces: 0 };
        bot.setGoal(c.pos, MARCHA.carrera);
        this._cubierto(now, r.pos);
        bot.wantSprint = bot.position.distanceTo(c.pos) > 6;
        return;
      }
      this._moveAway(r.e, MARCHA.trote);
    }
  }

  _planHunt(now, r) {
    const bot = this.bot;
    const mgr = this.mgr;
    const D = mgr.diff;
    bot.strafeDir.set(0, 0, 0);
    bot.wantCrouch = false;
    this.cover = null;
    const pos = this._sitio(r);
    const age = now - Math.max(r.seenT, r.heardT);
    _v2.copy(pos); _v2.y += 1.3;
    this.mgr.stats.los++;
    this.veSitio = mgr.collision.lineOfSight(bot.eyePosition, _v2);
    // granada si se escondió hace poco a distancia media
    const dist = pos.distanceTo(bot.position);
    if (!this.grenadeAct && bot.grenades > 0 && now > this.grenadeCd && age < 4 && dist > 8 && dist < 30 && mgr.canThrowGrenades) {
      if (Math.random() < D.grenadeChance) {
        if (this._startGrenade(pos, now)) return;
      }
      this.grenadeCd = now + rand(3, 6);
    }
    if (!this.huntPos || this.huntPos.distanceToSquared(pos) > 4) {
      this.huntPos = pos.clone();
      this.flank = null;
      // flanqueo: si hay aliados presionando la zona, rodear
      if (dist > 14 && Math.random() < D.flankChance * (mgr.countAllies(bot, 30) > 0 ? 1.5 : 0.6)) {
        _dir.subVectors(pos, bot.position).setY(0).normalize();
        _right.set(-_dir.z, 0, _dir.x).multiplyScalar(Math.random() < 0.5 ? -1 : 1);
        _v.copy(pos).addScaledVector(_right, rand(9, 15)).addScaledVector(_dir, -rand(2, 6));
        const p = mgr.nav.closest(_v, new THREE.Vector3(), { x: 4, y: 4, z: 4 });
        if (p) this.flank = p;
      }
      const goal = this.flank || mgr.nav.closest(pos, new THREE.Vector3(), { x: 3, y: 4, z: 3 }) || pos;
      bot.setGoal(goal, this.flank ? MARCHA.carrera : MARCHA.trote);
    } else if (this.flank && bot.atGoal) {
      this.flank = null;
      bot.setGoal(mgr.nav.closest(pos, new THREE.Vector3()) || pos, MARCHA.trote);
    } else if (bot.atGoal && age > 3) {
      // nada aquí: olvidar
      r.seenT = r.heardT = -100;
      this.mode = 'roam';
      this.roamUntil = 0;
      return;
    }
    // de lejos se corre; cerca, con el arma en la cara, agachado si hay un muro bajo y turnándose con el compañero
    const cerca = dist < 13;
    if (!this.flank) bot.moveSpeed = cerca ? MARCHA.alerta : dist > 30 ? MARCHA.carrera : MARCHA.trote;
    else bot.moveSpeed = cerca ? MARCHA.trote : MARCHA.carrera;
    bot.wantCrouch = dist > 6 && dist < 40 && age < 6 && this._muroBajo(now, pos);
    bot.pausa = !this.flank && dist > 7 && dist < 34 && !this._turno(now);
  }

  _planRoam(now) {
    const bot = this.bot;
    const mgr = this.mgr;
    bot.strafeDir.set(0, 0, 0);
    bot.wantCrouch = false;
    this.cover = null;
    if (this._acompana(now)) return;
    if (now < this.paradaHasta) { bot.wantCrouch = this.paradaBaja; return; }
    if (!bot.hasGoal || bot.atGoal || now > this.roamUntil) {
      if (bot.hasGoal && bot.atGoal && this.roamUntil > 0) { // ha llegado: un momento para mirar alrededor
        bot.stop();
        this.paradaHasta = now + rand(0.8, 2.4);
        this.paradaBaja = Math.random() < 0.35;
        this.vistazo = null;
        this.roamUntil = 0;
        return;
      }
      const g = mgr.pickRoamGoal(bot);
      if (g) {
        const lejos = g.distanceTo(bot.position);
        this.sprinting = lejos > 28 && Math.random() < 0.45;
        this.prisa = this.sprinting ? MARCHA.esprint : lejos > 16 || Math.random() < 0.5 ? MARCHA.carrera : MARCHA.trote;
        bot.setGoal(g, this.prisa);
        this.roamUntil = now + 28;
        this._empareja(now);
      } else {
        this.roamUntil = now + 2;
      }
    }
    if (now > this.miraPareja) { this.miraPareja = now + rand(1.5, 3); if (this._empareja(now)) return; }
    if (bot.hasGoal) {
      const queda = bot.restante(14);
      bot.wantSprint = this.sprinting && queda > 10;
      bot.moveSpeed = queda < 5 ? MARCHA.alerta : this.sprinting && queda < 10 ? MARCHA.trote : this.prisa;
      // si le siguen, no se despega: afloja hasta que el otro llega
      const s = this.leSigue;
      if (s && (s.brain.sigueA !== bot || !s.alive)) this.leSigue = null;
      else if (s) {
        const d = s.position.distanceTo(bot.position);
        if (d > 7) bot.wantSprint = false;
        bot.moveSpeed = Math.min(bot.moveSpeed, d > 9 ? MARCHA.alerta : d > 5.8 ? MARCHA.trote : 4.4);
      }
    }
  }

  /** ¿Alguien cerca va a lo suyo? Mejor los dos juntos: el que está más atrás sigue al otro. */
  _empareja(now) {
    const bot = this.bot;
    if (this.sigueA || (this.leSigue && this.leSigue.brain.sigueA === bot)) return false;
    const o = this._companero('roam', 22);
    if (!o || o.brain.sigueA || !o.hasGoal || (o.brain.leSigue && o.brain.leSigue.brain.sigueA === o) || Math.random() > 0.8) return false;
    // si el otro va por detrás según su propia marcha, ya se emparejará él
    const v = Math.hypot(o.velocity.x, o.velocity.z);
    if (v > 0.6 && ((bot.position.x - o.position.x) * o.velocity.x + (bot.position.z - o.position.z) * o.velocity.z) / v > 5) return false;
    this.sigueA = o;
    this.sigueHasta = now + rand(18, 32);
    o.brain.leSigue = bot;
    return true;
  }

  /** Va detrás de su compañero, a un lado y a unos metros. Devuelve false si no acompaña a nadie. */
  _acompana(now) {
    const o = this.sigueA;
    if (!o) return false;
    const bot = this.bot;
    const d = o.position.distanceTo(bot.position);
    if (!o.alive || o.brain.mode !== 'roam' || now > this.sigueHasta || d > 32) { this.sigueA = null; this.roamUntil = 0; bot.stop(); return false; }
    const v = Math.hypot(o.velocity.x, o.velocity.z);
    if (v > 0.6) (this._rumboO ??= new THREE.Vector3()).set(o.velocity.x / v, 0, o.velocity.z / v);
    const f = this._rumboO;
    if (!f) return true;
    // 3,8 m por detrás y 1,8 a un lado
    _v.copy(o.position).addScaledVector(f, -3.8);
    _v.x += -f.z * 1.8 * this.lado; _v.z += f.x * 1.8 * this.lado;
    const p = this.mgr.nav.closest(_v, _v2) || _v;
    const falta = p.distanceTo(bot.position);
    if (falta > 1.1 && (!bot.hasGoal || bot.goal.distanceToSquared(p) > 1.2)) bot.setGoal(p, MARCHA.trote);
    bot.wantSprint = falta > 12 && v > 4;
    bot.moveSpeed = falta > 4 ? MARCHA.carrera : falta > 1.6 ? Math.max(MARCHA.trote, Math.min(MARCHA.carrera, v + 1)) : Math.max(MARCHA.andar, v * 0.92);
    return true;
  }

  // ------------------------------------------------------------------ granadas
  _startGrenade(pos, now) {
    const bot = this.bot;
    const g = this._solveThrow(pos);
    if (!g) return false;
    bot.grenades--;
    this.grenadeCd = now + rand(14, 24);
    this.grenadeAct = { t: 0, vel: g, pinned: false, thrown: false };
    bot.avatar?.playGrenade();
    bot.stop();
    this.mgr.voice(bot, 'grenade');
    return true;
  }

  _throwOrigin(out) {
    const bot = this.bot;
    return out.set(bot.eyePosition.x, bot.eyePosition.y + 0.1, bot.eyePosition.z)
      .addScaledVector(_v3.set(Math.cos(bot.aimYaw), 0, -Math.sin(bot.aimYaw)), 0.25);
  }

  _solveThrow(target) {
    const g = FRAG.gravity || 16;
    const o = this._throwOrigin(new THREE.Vector3());
    const dx = target.x - o.x, dz = target.z - o.z;
    const x = Math.hypot(dx, dz);
    const y = target.y + 0.2 - o.y;
    const vmax = FRAG.throwSpeed || 17.5;
    const N = 6;
    for (const v of [Math.min(vmax, 7 + x * 0.55), Math.min(vmax, 9 + x * 0.6), vmax]) {
      const v2 = v * v;
      const disc = v2 * v2 - g * (g * x * x + 2 * y * v2);
      if (disc < 0) continue;
      const roots = [(v2 - Math.sqrt(disc)) / (g * x), (v2 + Math.sqrt(disc)) / (g * x)];
      for (const tan of roots) {
        const ang = Math.atan(tan);
        const vx = Math.cos(ang) * v, vy = Math.sin(ang) * v;
        // comprobar la trayectoria por tramos (el último, ya cayendo junto al objetivo, puede tocar: rebota)
        const T = x / Math.max(0.1, vx);
        let ok = true;
        let prev = o.clone();
        for (let i = 1; i < N && ok; i++) {
          const t = (T * i) / N;
          const p = new THREE.Vector3(o.x + (dx / x) * vx * t, o.y + vy * t - 0.5 * g * t * t, o.z + (dz / x) * vx * t);
          if (!this.mgr.collision.lineOfSight(prev, p)) ok = false;
          prev = p;
        }
        if (ok) return new THREE.Vector3((dx / x) * vx, vy, (dz / x) * vx);
      }
    }
    return null;
  }

  _updateGrenade(dt) {
    const a = this.grenadeAct;
    const bot = this.bot;
    a.t += dt;
    if (!a.pinned && a.t > 0.15) {
      a.pinned = true;
      this.mgr.bus.emit('grenade:pin', { shooter: bot, position: bot.position.clone(), isPlayer: false });
    }
    if (!a.thrown && a.t > 0.75) {
      a.thrown = true;
      const o = this._throwOrigin(new THREE.Vector3());
      this.mgr.bus.emit('grenade:spawn', { thrower: bot, origin: o, velocity: a.vel.clone(), fuse: FRAG.fuse, isPlayer: false });
    }
    if (a.t > 1.25) this.grenadeAct = null;
  }

  // ------------------------------------------------------------------ por frame: mirar, apuntar, disparar
  act(dt, now) {
    const bot = this.bot;
    const mgr = this.mgr;
    const D = mgr.diff;
    const w = bot.weapon;
    w.update(dt, mgr.ctx);
    if (this.grenadeAct) this._updateGrenade(dt);

    let aiming = 0.35;
    let desiredYaw = bot.aimYaw;
    let desiredPitch = 0;
    let haveAim = false;
    const r = this.target ? bot.memory.get(this.target) : null;
    let dist = 30;
    if (this.mode === 'combat' && r) {
      const e = r.e;
      if (r.visible) {
        this.trackT += dt;
        Bot.targetPoint(e, this.headAim, _aim);
      } else {
        _aim.copy(r.pos).add(_v.set(0, 1.3, 0));
      }
      dist = _aim.distanceTo(bot.eyePosition);
      // error de puntería: grande al empezar, se reduce siguiendo al objetivo
      const decay = Math.exp(-this.trackT / D.trackTime);
      const lat = this._lateralSpeed(e);
      const self = Math.min(1, Math.hypot(bot.velocity.x, bot.velocity.z) / 4.6);
      const flinch = now - bot.lastDamageTime < 0.5 ? 2.2 : 0;
      const errDeg = D.aimErrorMinDeg + (D.aimErrorDeg - D.aimErrorMinDeg) * decay + D.moveErrorDeg * (lat / 5) + self * 1.2 + flinch;
      const t = now;
      const ex = Math.sin(t * 1.7 + this._ph[0]) * 0.6 + Math.sin(t * 3.1 + this._ph[1]) * 0.4;
      const ey = Math.sin(t * 1.3 + this._ph[2]) * 0.6 + Math.sin(t * 2.6 + this._ph[3]) * 0.4;
      const errM = Math.tan(errDeg * DEG) * dist;
      _dir.subVectors(_aim, bot.eyePosition).normalize();
      _right.crossVectors(_dir, UP).normalize();
      _v.crossVectors(_right, _dir).normalize();
      _aim.addScaledVector(_right, ex * errM).addScaledVector(_v, ey * errM * 0.6);
      haveAim = true;
      aiming = r.visible ? 1 : 0.7;
    } else if ((this.mode === 'hunt' && this.veSitio || this.mode === 'cubierto') && this.huntRec) {
      _aim.copy(this._sitio(this.huntRec)).add(_v.set(0, 1.3, 0));
      haveAim = true;
      aiming = 0.75;
    } else if (this.mode === 'retreat' && r) {
      _aim.copy(r.pos).add(_v.set(0, 1.3, 0));
      haveAim = true;
      aiming = 0.6;
    } else if (this.lookAt && now < this.lookUntil) {
      _aim.copy(this.lookAt).add(_v.set(0, 1.3, 0));
      haveAim = true;
      aiming = 0.6;
    }
    if (haveAim) {
      _dir.subVectors(_aim, bot.eyePosition);
      desiredYaw = Math.atan2(-_dir.x, -_dir.z);
      desiredPitch = Math.atan2(_dir.y, Math.hypot(_dir.x, _dir.z));
    }
    // corriendo a cubrirse o a otra parte se mira a donde se va, salvo que el rival esté por delante
    const hs = Math.hypot(bot.velocity.x, bot.velocity.z);
    const anda = bot.hasGoal && !bot.pausa && !bot.atGoal;
    if (haveAim && anda && (this.corre || this.mode === 'hunt') && bot.delante(1.6 + hs * 0.35, _v)) {
      const ir = Math.atan2(-(_v.x - bot.position.x), -(_v.z - bot.position.z));
      if (Math.abs(wrapPi(desiredYaw - ir)) > (this.corre ? 0.95 : 1.15)) { haveAim = false; if (this.corre) aiming = 0; }
    }
    if (!haveAim) this._mirada(now, hs, anda);
    if (!haveAim) {
      desiredYaw = this._mYaw ?? bot.aimYaw;
      desiredPitch = (this._mPitch ?? -0.05) + Math.sin(now * 0.4 + this._ph[0]) * 0.02;
      if (this.mode === 'hunt') aiming = 0.6;
      else if (this.mode === 'roam' && !this.corre) aiming = hs > 2.6 ? 0.1 : 0.35;
    }
    if (bot.weapon.reloading || this.grenadeAct) aiming = Math.min(aiming, 0.2);
    if (bot.wantSprint) aiming = 0;
    bot.aiming += (aiming - bot.aiming) * (1 - Math.exp(-8 * dt));
    // para disparar, tan rápido como sepa; para mirar alrededor, con calma
    const turn = haveAim ? D.turnRate * (dist < 6 ? 1.6 : 1) : this.mode === 'hunt' || this.corre ? 3.6 : 2.4;
    bot.updateAim(dt, desiredYaw, desiredPitch, turn, haveAim ? 60 : 16);

    // ---- disparo
    if (this.mode !== 'combat' || !r || !r.visible || w.reloading || this.grenadeAct || bot.wantSprint) return;
    if (now < r.firstSeenT + this._reaction()) return;
    if (w.empty) { this._reload(); return; }
    // ¿la mira está cerca del objetivo?
    Bot.targetPoint(r.e, false, _v2);
    _dir.subVectors(_v2, bot.eyePosition);
    const dTrue = _dir.length();
    const wantYaw = Math.atan2(-_dir.x, -_dir.z);
    const wantPitch = Math.atan2(_dir.y, Math.hypot(_dir.x, _dir.z));
    const off = Math.hypot(wrapPi(wantYaw - bot.aimYaw), wantPitch - bot.aimPitch);
    const allow = Math.atan2(0.55, dTrue) + 2.5 * DEG;
    if (off > allow) return;
    if (dTrue > w.maxRange) return;
    if (now < this.pauseUntil) return;
    if (this.burstLeft <= 0) this.burstLeft = this._burstSize(dTrue);
    if (!w.canFire(now)) return;
    // disparar
    const moving = Math.min(1, Math.hypot(bot.velocity.x, bot.velocity.z) / 4.6);
    const still = moving < 0.15 ? 1 : moving < 0.5 ? 0.5 : 0;
    const aimed = (w.def.class === 'sniper' ? still : still * 0.85) * (this.trackT > 0.25 ? 1 : 0.5);
    const spread = w.spreadDeg(moving, bot.crouched, aimed, D.spreadMul);
    bot.fireDirection(_dir);
    _v.copy(bot.eyePosition).addScaledVector(_dir, 200);
    const muzzle = bot.avatar ? bot.avatar.muzzleWorld(_v3) : null;
    const kick = w.fire(mgr.ctx, bot.eyePosition, _v, spread, muzzle);
    bot._lastFireT = now;
    const comp = D.recoilComp;
    bot.recoilPitch += kick.pitch * (1 - comp * 0.6);
    bot.recoilYaw += -kick.yaw * (1 - comp * 0.6);
    bot.avatar?.fireKick(w.def.class === 'sniper' || w.def.class === 'shotgun' ? 1.6 : 1);
    this.burstLeft--;
    if (this.burstLeft <= 0) this.pauseUntil = now + this._burstPause(dTrue);
  }

  /**
   * A dónde mirar sin nadie a la vista: andando, a lo que descubre el camino unos metros más allá (así barre cada esquina
   * antes de doblarla) con algún vistazo a los lados; parado, un barrido con pausas hacia donde hay más vista. Deja el
   * resultado en _mYaw/_mPitch.
   */
  _mirada(now, hs, anda) {
    const bot = this.bot;
    const g = this.vistazo;
    if (anda && bot.delante(3 + hs * 0.6, _v3)) {
      const dx = _v3.x - bot.position.x, dz = _v3.z - bot.position.z;
      const l = Math.hypot(dx, dz);
      if (l > 0.5) {
        const ir = Math.atan2(-dx, -dz);
        this._mPitch = lim(Math.atan2(_v3.y - bot.position.y, l) * 0.7, -0.5, 0.5) - 0.04;
        if (g && now < g.hasta && g.anda) { this._mYaw = wrapPi(ir + g.yaw); return; }
        if (!g || !g.anda || now > g.otro) this.vistazo = { anda: true, yaw: rand(0.5, 1) * (Math.random() < 0.5 ? -1 : 1), hasta: hs < 4 ? now + rand(0.5, 0.9) : 0, otro: now + rand(2.8, 6) };
        this._mYaw = ir;
        return;
      }
    }
    if (g && !g.anda && now < g.hasta) return;
    // parado: de tres direcciones al azar, la que más lejos deja ver
    const base = this._mBase = g && !g.anda ? this._mBase : bot.yaw;
    let mejor = bot.aimYaw, lejos = -1;
    for (let i = 0; i < 3; i++) {
      const y = base + rand(-1.5, 1.5);
      if (Math.abs(wrapPi(y - bot.aimYaw)) < 0.35) continue;
      _dir.set(-Math.sin(y), 0, -Math.cos(y));
      const h = this.mgr.collision.raycast(bot.eyePosition, _dir, 30, { solid: true });
      const d = (h ? h.distance : 30) * rand(0.6, 1);
      if (d > lejos) { lejos = d; mejor = y; }
    }
    this._mYaw = wrapPi(mejor);
    this._mPitch = rand(-0.1, 0.03);
    this.vistazo = { anda: false, yaw: 0, hasta: now + rand(0.8, 1.9), otro: 0 };
  }

  _reaction() {
    const D = this.mgr.diff;
    if (this._reactFor !== this.target) {
      this._reactFor = this.target;
      this._react = rand(D.reaction[0], D.reaction[1]);
    }
    return this._react;
  }

  _burstSize(d) {
    const c = this.bot.weapon.def.class;
    const m = this.mgr.diff.burstMul;
    if (c === 'shotgun' || c === 'sniper') return 1;
    if (c === 'pistol') return d < 10 ? 3 : 2;
    const close = c === 'smg' ? 14 : 9;
    if (d < close) return Math.round(rand(6, 12) * m);
    if (d < 30) return Math.max(2, Math.round(rand(3, 6) * m));
    return Math.max(1, Math.round(rand(2, 3) * m));
  }

  _burstPause(d) {
    const c = this.bot.weapon.def.class;
    const m = this.mgr.diff.pauseMul;
    if (c === 'sniper') return rand(0.6, 1.4) * m;
    if (c === 'shotgun') return rand(0.05, 0.25) * m;
    if (d < 10) return rand(0.12, 0.3) * m;
    if (d < 30) return rand(0.25, 0.55) * m;
    return rand(0.45, 0.9) * m;
  }

  _lateralSpeed(e) {
    const bot = this.bot;
    const v = e.velocity;
    if (!v) return 0;
    _dir.subVectors(e.position, bot.position).setY(0).normalize();
    const along = v.x * _dir.x + v.z * _dir.z;
    const lx = v.x - _dir.x * along, lz = v.z - _dir.z * along;
    return Math.hypot(lx, lz);
  }
}
