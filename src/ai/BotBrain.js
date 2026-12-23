// Cerebro de un bot: percepción (vista con cono y detección progresiva, oído, avisos del equipo),
// selección de objetivo y decisiones por utilidad (combatir, cubrirse, recargar, flanquear,
// cazar, patrullar/apoyar, retirarse, granadas) + control de tiro por ráfagas.
import * as THREE from 'three/webgpu';
import { FRAG } from '../weapons/WeaponDefs.js';
import { Bot, wrapPi } from './Bot.js';

const _v = new THREE.Vector3();
const _v2 = new THREE.Vector3();
const _v3 = new THREE.Vector3();
const _dir = new THREE.Vector3();
const _aim = new THREE.Vector3();
const _right = new THREE.Vector3();
const UP = new THREE.Vector3(0, 1, 0);
const DEG = Math.PI / 180;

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
        if (now - t < 9 && t > knownT) { knownT = t; known = r; }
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
    } else if (known) {
      this.mode = 'hunt';
      this.huntRec = known;
    } else if (this.mode !== 'roam') {
      this.mode = 'roam';
      this.roamUntil = 0;
      bot.stop();
    }

    if (this.mode === 'combat' && prevMode !== 'combat') this.combatStart = now;
    bot.wantSprint = false;
    // huida de granada: tiene prioridad sobre el resto durante ~2 s
    if (this.evadeGoal && now < this.evadeUntil) {
      if (now >= this.evadeStart) {
        bot.strafeDir.set(0, 0, 0);
        bot.wantCrouch = false;
        bot.wantSprint = true;
        bot.setGoal(this.evadeGoal, 6.8);
      }
      return;
    }
    this.evadeGoal = null;
    switch (this.mode) {
      case 'combat': this._planCombat(now, best, underFire, visibleCount); break;
      case 'retreat': this._planRetreat(now, best); break;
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
    if (this.cover) {
      const c = this.cover;
      if (c.state === 'moving') {
        if (bot.atGoal || bot.position.distanceTo(c.pos) < 0.6) {
          c.state = 'hold';
          c.until = now + rand(1.2, 2.8);
          bot.stop();
        }
        bot.wantCrouch = false;
        return;
      }
      if (c.state === 'hold') {
        bot.wantCrouch = c.crouch;
        if (now > c.until && !w.reloading) {
          c.state = 'peek';
          c.until = now + rand(1.5, 3.5);
          bot.wantCrouch = c.crouch && Math.random() < 0.5 ? true : false;
        }
        return;
      }
      if (c.state === 'peek') {
        bot.wantCrouch = false;
        if (now > c.until) this.cover = null;
        else return;
      }
    }
    if (wantCover && now > this.coverCheckT) {
      this.coverCheckT = now + 1.5;
      const c = mgr.findCover(bot, e.eyePosition || e.position, 14);
      if (c) {
        this.cover = { pos: c.pos, crouch: c.crouch, state: 'moving', until: now + 6 };
        bot.setGoal(c.pos, 5.2);
        bot.wantCrouch = false;
        return;
      }
    }

    // --- empujar si superamos en número o el objetivo está tocado
    const allies = mgr.countAllies(bot, 18);
    const push = (allies >= visibleCount + 1 && bot.health > 60) || (e.health !== undefined && e.health < 35 && Math.random() < 0.5);
    const strafeSpeed = D.strafeSpeed;
    if (w.def.class === 'sniper') {
      // francotirador: quieto, agachado, a distancia
      bot.stop();
      bot.wantCrouch = d > 20;
      if (d < 15) this._moveAway(e, 3.0);
      return;
    }
    if (d > ideal * 1.7 || (push && d > ideal * 0.6)) {
      // acercarse disparando
      this._approach(e.position, Math.min(d - ideal * 0.8, 12), push ? 3.6 : 2.6);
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
      this.strafeUntil = now + rand(0.6, 1.8) / Math.max(0.3, D.strafeSkill);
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
    if (this.cover && this.cover.state !== 'peek') {
      if (this.cover.state === 'moving' && (bot.atGoal || bot.position.distanceTo(this.cover.pos) < 0.6)) {
        this.cover.state = 'hold';
        this.cover.until = now + rand(2.5, 4.5);
        bot.stop();
      }
      bot.wantCrouch = this.cover.state === 'hold' && this.cover.crouch;
      if (this.cover.state === 'hold' && now > this.cover.until) this.cover.state = 'peek';
      return;
    }
    if (now > this.coverCheckT) {
      this.coverCheckT = now + 1.2;
      const c = mgr.findCover(bot, r.e.eyePosition || r.e.position, 18);
      if (c) {
        this.cover = { pos: c.pos, crouch: c.crouch, state: 'moving', until: now + 8 };
        bot.setGoal(c.pos, 5.6);
        bot.wantSprint = bot.position.distanceTo(c.pos) > 6;
        return;
      }
      this._moveAway(r.e, 4.6);
    }
  }

  _planHunt(now, r) {
    const bot = this.bot;
    const mgr = this.mgr;
    const D = mgr.diff;
    bot.strafeDir.set(0, 0, 0);
    bot.wantCrouch = false;
    this.cover = null;
    const pos = r.seenT >= r.heardT ? r.pos : r.heardPos;
    const age = now - Math.max(r.seenT, r.heardT);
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
      bot.setGoal(goal, this.flank ? 4.6 : 3.4);
    } else if (this.flank && bot.atGoal) {
      this.flank = null;
      bot.setGoal(mgr.nav.closest(pos, new THREE.Vector3()) || pos, 3.2);
    } else if (bot.atGoal && age > 3) {
      // nada aquí: olvidar
      r.seenT = r.heardT = -100;
      this.mode = 'roam';
      this.roamUntil = 0;
    }
  }

  _planRoam(now) {
    const bot = this.bot;
    const mgr = this.mgr;
    bot.strafeDir.set(0, 0, 0);
    bot.wantCrouch = false;
    this.cover = null;
    if (!bot.hasGoal || bot.atGoal || now > this.roamUntil) {
      const g = mgr.pickRoamGoal(bot);
      if (g) {
        const far = g.distanceTo(bot.position) > 28;
        bot.setGoal(g, 4.6);
        bot.wantSprint = far && Math.random() < 0.45;
        this.sprinting = bot.wantSprint;
        this.roamUntil = now + 25;
      } else {
        this.roamUntil = now + 2;
      }
    } else {
      bot.wantSprint = !!this.sprinting && bot.distToGoal() > 10;
    }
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
    } else if (this.mode === 'hunt' && this.huntRec) {
      const rr = this.huntRec;
      _aim.copy(rr.seenT >= rr.heardT ? rr.pos : rr.heardPos).add(_v.set(0, 1.3, 0));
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
    } else {
      const vx = bot.desiredVel.x, vz = bot.desiredVel.z;
      if (vx * vx + vz * vz > 0.5) desiredYaw = Math.atan2(-vx, -vz);
      desiredPitch = -0.06 + Math.sin(now * 0.4 + this._ph[0]) * 0.04;
    }
    if (bot.weapon.reloading || this.grenadeAct) aiming = Math.min(aiming, 0.2);
    if (bot.wantSprint) aiming = 0;
    bot.aiming += (aiming - bot.aiming) * (1 - Math.exp(-8 * dt));
    const turn = D.turnRate * (dist < 6 ? 1.6 : 1);
    bot.updateAim(dt, desiredYaw, desiredPitch, turn);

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
