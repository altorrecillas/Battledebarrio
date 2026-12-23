// Arma de un bot: cadencia, ráfagas, dispersión, retroceso, cargador y recarga por etapas, usando las
// mismas definiciones que el jugador (src/weapons/WeaponDefs.js) y emitiendo los mismos eventos
// (weapon:fire con origin en la boca del cañón + hitPoint, weapon:reload por etapas) para que el
// audio y los FX funcionen igual que con el jugador.
import * as THREE from 'three/webgpu';
import { getWeaponDef, fireInterval, recoilPatternAt } from '../weapons/WeaponDefs.js';

const DEG = Math.PI / 180;
const _dir = new THREE.Vector3();
const _r = new THREE.Vector3();
const _u = new THREE.Vector3();
const UP = new THREE.Vector3(0, 1, 0);

export class BotWeapon {
  constructor(bot, id) {
    this.bot = bot;
    this.setWeapon(id);
  }

  setWeapon(id) {
    this.def = getWeaponDef(id);
    this.id = this.def.id;
    this.ammo = this.def.magSize;
    this.cooldown = 0;
    this.reloadT = -1;
    this.reloadPlan = null;
    this.shotIndex = 0;
    this.bloom = 0;
    this.lastShotT = -10;
    this.cycleT = 0;
  }

  get reloading() {
    return this.reloadT >= 0;
  }

  get empty() {
    return this.ammo <= 0;
  }

  get interval() {
    return fireInterval(this.def);
  }

  /** Distancia efectiva preferida (para el comportamiento). */
  get idealRange() {
    const c = this.def.class;
    return c === 'shotgun' ? 8 : c === 'smg' ? 16 : c === 'sniper' ? 55 : c === 'pistol' ? 14 : 28;
  }

  get maxRange() {
    const c = this.def.class;
    return c === 'shotgun' ? 22 : c === 'smg' ? 45 : c === 'sniper' ? 160 : c === 'pistol' ? 40 : 95;
  }

  /** Dispersión actual en grados. moving01: 0..1, aimed: 0..1 (apuntando quieto). */
  spreadDeg(moving01, crouched, aimed, mul = 1) {
    const s = this.def.spread || {};
    const base = THREE.MathUtils.lerp(s.hip ?? 2, s.ads ?? 0.2, aimed);
    let v = base + (s.move ?? 1) * moving01 + this.bloom;
    if (crouched) v *= s.crouchMul ?? 0.85;
    return Math.min(v, (s.max ?? 6) + 2) * mul;
  }

  canFire(now) {
    return !this.reloading && this.ammo > 0 && now >= this.cooldown && this.cycleT <= 0;
  }

  /**
   * Dispara desde origin (ojo) hacia aimPoint con la dispersión indicada. Devuelve la patada de
   * retroceso { pitch, yaw } en radianes que el bot aplicará a su puntería.
   */
  fire(ctx, origin, aimPoint, spreadDeg, muzzle) {
    const def = this.def;
    const bot = this.bot;
    const now = ctx.time;
    _dir.subVectors(aimPoint, origin).normalize();
    _r.crossVectors(_dir, UP);
    if (_r.lengthSq() < 1e-6) _r.set(1, 0, 0);
    _r.normalize();
    _u.crossVectors(_r, _dir).normalize();
    const ang = Math.random() * Math.PI * 2;
    const rad = Math.tan(spreadDeg * DEG) * Math.sqrt(Math.random());
    _dir.addScaledVector(_r, Math.cos(ang) * rad).addScaledVector(_u, Math.sin(ang) * rad).normalize();
    let results = null;
    try {
      results = ctx.combat.fire(bot, def, origin, _dir);
    } catch (e) {
      console.error('[ai] combat.fire', e);
    }
    const first = Array.isArray(results) && results.length ? results[0] : null;
    this.ammo--;
    this.cooldown = now + fireInterval(def);
    this.lastShotT = now;
    const fromMuzzle = muzzle || origin;
    const end = first ? first.point : _u.copy(origin).addScaledVector(_dir, def.range || 300);
    const vdir = end.clone().sub(fromMuzzle).normalize();
    ctx.bus.emit('weapon:fire', {
      shooter: bot, weaponId: def.id, origin: fromMuzzle.clone(), dir: vdir, isPlayer: false,
      hitPoint: first ? first.point.clone() : null, ammo: this.ammo, position: bot.position.clone(),
    });
    // ciclo de corredera / cerrojo
    if (def.pumpTime || def.boltTime) {
      this.cycleT = (def.pumpDelay || def.boltDelay || 0.1) + (def.pumpTime || def.boltTime);
    }
    // retroceso
    const s = def.spread || {};
    this.bloom = Math.min((s.max ?? 5) - (s.hip ?? 2) + 1, this.bloom + (s.perShot ?? 0.25));
    const pat = def.recoil ? recoilPatternAt(def, this.shotIndex) : [0.4, 0];
    const r = def.recoil || {};
    const mul = this.shotIndex === 0 ? (r.firstShotMul ?? 1) : 1;
    this.shotIndex++;
    return {
      pitch: (pat[0] + (Math.random() * 2 - 1) * (r.randomV ?? 0.05)) * mul * DEG,
      yaw: (pat[1] + (Math.random() * 2 - 1) * (r.randomH ?? 0.05)) * mul * DEG,
    };
  }

  /** Empieza la recarga (con etapas y eventos de audio). Devuelve la duración. */
  startReload(ctx) {
    const def = this.def;
    if (this.reloading || this.ammo >= def.magSize) return 0;
    const R = def.reload || {};
    const empty = this.ammo <= 0;
    let plan;
    if (R.style === 'shells') {
      const need = def.magSize - this.ammo;
      const n = Math.max(1, need);
      const stages = [];
      for (let i = 0; i < n; i++) stages.push({ t: R.start + i * R.perShell + R.shellInsert, stage: 'magIn', shell: true, add: 1, sound: def.sounds?.shellIn });
      let end = R.start + n * R.perShell + R.end;
      if (empty) {
        stages.push({ t: end - R.end + (R.endPumpSfx ?? 0.54), stage: 'bolt', sound: def.sounds?.pump }); // como en WeaponSystem (sgEnd)
        end += R.endPump || 0.6;
      }
      plan = { dur: end, stages };
    } else {
      const S = (empty ? R.empty : R.tactical) || R.tactical || { time: 2.2, magOut: 0.4, magIn: 1.3, end: 2.2 };
      const stages = [];
      const order = R.style === 'boltmag' ? ['bolt', 'magOut', 'magIn', 'boltClose'] : ['magOut', 'magIn', 'bolt'];
      for (const st of order) {
        if (S[st] == null) continue;
        const stage = st === 'boltClose' ? 'bolt' : st;
        stages.push({ t: S[st], stage, sub: st, refill: st === 'magIn', sound: def.sounds?.[stage === 'bolt' ? 'bolt' : st] });
      }
      plan = { dur: S.time || S.end || 2.2, stages };
    }
    plan.empty = empty;
    this.reloadPlan = plan;
    this.reloadT = 0;
    this.shotIndex = 0;
    ctx.bus.emit('weapon:reload', { shooter: this.bot, weaponId: def.id, stage: 'start', empty, isPlayer: false, position: this.bot.position.clone() });
    return plan.dur;
  }

  cancelReload(ctx) {
    if (!this.reloading) return;
    this.reloadT = -1;
    this.reloadPlan = null;
    ctx.bus.emit('weapon:reload', { shooter: this.bot, weaponId: this.def.id, stage: 'cancel', isPlayer: false });
  }

  update(dt, ctx) {
    const def = this.def;
    const s = def.spread || {};
    // recuperación de la floración y del índice de patrón
    if (ctx.time - this.lastShotT > (s.recoveryDelay ?? 0.08)) {
      this.bloom = Math.max(0, this.bloom - (s.recovery ?? 8) * dt);
      if (ctx.time - this.lastShotT > 0.35) this.shotIndex = 0;
    }
    if (this.cycleT > 0) this.cycleT -= dt; // corredera / cerrojo (el audio lo reproduce con weapon:fire)
    if (this.reloading) {
      const p = this.reloadPlan;
      const t0 = this.reloadT;
      this.reloadT += dt;
      for (const st of p.stages) {
        if (t0 < st.t && this.reloadT >= st.t) {
          if (st.add) this.ammo = Math.min(def.magSize, this.ammo + st.add);
          if (st.refill) this.ammo = def.magSize;
          ctx.bus.emit('weapon:reload', { shooter: this.bot, weaponId: def.id, stage: st.stage, sub: st.sub, shell: !!st.shell, empty: p.empty, isPlayer: false, sound: st.sound, position: this.bot.position.clone() });
        }
      }
      if (this.reloadT >= p.dur) {
        if (!p.stages.some((x) => x.refill || x.add)) this.ammo = def.magSize;
        this.reloadT = -1;
        this.reloadPlan = null;
        ctx.bus.emit('weapon:reload', { shooter: this.bot, weaponId: def.id, stage: 'end', isPlayer: false, position: this.bot.position.clone() });
      }
    }
  }
}
