// Entidad bot: contrato de entidad dañable (igual que Player), movimiento con colisión
// (collision.moveCharacter) siguiendo caminos del navmesh, control de la mira (giro limitado,
// error que se reduce al seguir al objetivo, retroceso) y memoria de percepción.
import * as THREE from 'three/webgpu';
import { PLAYER_CONST as P } from '../config.js';
import { slopeFactor } from '../physics/CollisionWorld.js';
import { BotWeapon } from './BotWeapon.js';

const _v = new THREE.Vector3();
const _v2 = new THREE.Vector3();
const _d = new THREE.Vector3();
const UP = new THREE.Vector3(0, 1, 0);
const _stillRes = { onGround: true, hitWall: false, hitCeiling: false };
let _ids = 0;

function wrapPi(a) {
  while (a > Math.PI) a -= Math.PI * 2;
  while (a < -Math.PI) a += Math.PI * 2;
  return a;
}

export class Bot {
  constructor({ manager, team, name, loadout }) {
    this.id = `bot${++_ids}`;
    this.manager = manager;
    this.isBot = true;
    this.isPlayer = false;
    this.team = team ?? null;
    this.name = name || this.id;
    this.alive = false;
    this.position = new THREE.Vector3();
    this.velocity = new THREE.Vector3();
    this.eyePosition = new THREE.Vector3();
    this.boundsCenter = new THREE.Vector3();
    this.yaw = 0; // cuerpo
    this.aimYaw = 0;
    this.aimPitch = 0;
    this.pitch = 0;
    this.maxHealth = P.maxHealth;
    this.health = this.maxHealth;
    this.kills = 0;
    this.deaths = 0;
    this.score = 0;
    this.streak = 0;
    this.onGround = true;
    this.crouched = false;
    this.sprinting = false;
    this.state = 'walk';
    this.moveSpeed01 = 0;
    this.lastDamageTime = -100;
    this.lastAttacker = null;
    this.loadout = loadout || { primary: 'toro_ar', secondary: 'bravo_pistol', grenades: 2 };
    this.weapon = new BotWeapon(this, this.loadout.primary);
    this.weaponId = this.weapon.id;
    this.grenades = this.loadout.grenades ?? 2;
    this.avatar = null;
    this.memory = new Map(); // entity → registro de percepción
    // movimiento
    this.path = null;
    this.pathIdx = 0;
    this.goal = new THREE.Vector3();
    this.hasGoal = false;
    this.moveSpeed = 4.6;
    this.desiredVel = new THREE.Vector3();
    this.strafeDir = new THREE.Vector3();
    this.wantCrouch = false;
    this.wantSprint = false;
    this._stuckT = 0;
    this._lastProgressPos = new THREE.Vector3();
    this._repaths = 0;
    this._stepDist = 0;
    this._airVy = 0;
    this._jumpCd = 0;
    this.groundNormal = new THREE.Vector3(0, 1, 0);
    this.bodyLag = 0; // m: lo que el cuerpo visible va por detrás de un escalón
    this.visualPos = new THREE.Vector3(); // pies del cuerpo visible: sobre la cuesta y sin saltos en los escalones
    // mira
    this.aimPoint = new THREE.Vector3();
    this.hasAimPoint = false;
    this.aimErrYaw = 0;
    this.aimErrPitch = 0;
    this.recoilPitch = 0;
    this.recoilYaw = 0;
    this.aiming = 0;
    this._hbOffsetFrom = new THREE.Vector3();
    this.hitboxes = [];
    this.deathTime = 0;
  }

  // ------------------------------------------------------------------ contrato de entidad
  getHitboxes() {
    return this.hitboxes;
  }

  takeDamage(amount, info = {}) {
    if (!this.alive) return { killed: false };
    const mgr = this.manager;
    const now = mgr.time;
    if (now < (this._spawnProtect || 0) && !info.explosive) amount *= 0.3;
    this.health -= amount * (mgr.diff.damageTakenMul ?? 1);
    this.lastDamageTime = now;
    this.lastAttacker = info.attacker || null;
    this.avatar?.hitReact(info.dir, amount, info.zone);
    mgr.onBotDamaged(this, amount, info);
    if (this.health <= 0) {
      this.health = 0;
      this.alive = false;
      this.deathTime = now;
      this.velocity.set(0, Math.min(0, this.velocity.y), 0);
      this.path = null;
      this.hasGoal = false;
      this.weapon.cancelReload(mgr.ctx);
      this.avatar?.die({ headshot: !!info.headshot, explosive: !!info.explosive, dir: info.dir });
      mgr.onBotKilled(this, info);
      return { killed: true };
    }
    return { killed: false };
  }

  respawn(position, yaw = 0) {
    this.position.copy(position);
    this.velocity.set(0, 0, 0);
    this.yaw = this.aimYaw = yaw;
    this.aimPitch = 0;
    this.health = this.maxHealth;
    this.alive = true;
    this.onGround = true;
    this.groundNormal.set(0, 1, 0);
    this.bodyLag = 0;
    this.crouched = false;
    this.wantCrouch = false;
    this.path = null;
    this.hasGoal = false;
    this.memory.clear();
    this.weapon.setWeapon(this.loadout.primary);
    this.weaponId = this.weapon.id;
    this.grenades = this.loadout.grenades ?? 2;
    this.recoilPitch = this.recoilYaw = 0;
    this._spawnProtect = this.manager.time + 1.0;
    this.lastDamageTime = -100;
    this._updateDerived();
    this.avatar?.revive();
  }

  _updateDerived() {
    const h = this.crouched ? P.crouchHeight : P.height;
    this.eyePosition.set(this.position.x, this.position.y + h - P.eyeOffset, this.position.z);
    this.boundsCenter.set(this.position.x, this.position.y + h * 0.5, this.position.z);
    if (this.avatar && this.avatar._hbReady && this.alive) {
      // usar la cabeza animada como ojo (más fiel a lo que se ve)
      this.avatar.headPosition(_v);
      this.eyePosition.lerp(_v.setY(_v.y + 0.02), 0.6);
    }
  }

  // ------------------------------------------------------------------ navegación
  setGoal(p, speed = 4.6) {
    const nav = this.manager.nav;
    this.moveSpeed = speed;
    if (this.hasGoal && this.goal.distanceToSquared(p) < 0.25 && this.path) return true;
    this.goal.copy(p);
    this.hasGoal = true;
    this._repaths = 0;
    return this._repath(nav);
  }

  _repath(nav) {
    if (!nav?.ready) {
      this.path = [this.goal.clone()];
      this.pathIdx = 0;
      return true;
    }
    const path = nav.path(this.position, this.goal);
    if (!path || path.length === 0) {
      this.path = null;
      this.hasGoal = false;
      return false;
    }
    this.path = path;
    this.pathIdx = path.length > 1 && path[0].distanceToSquared(this.position) < 0.5 ? 1 : 0;
    this._stuckT = 0;
    this._lastProgressPos.copy(this.position);
    return true;
  }

  stop() {
    this.path = null;
    this.hasGoal = false;
  }

  get atGoal() {
    return !this.hasGoal || (this.path && this.pathIdx >= this.path.length);
  }

  distToGoal() {
    return this.hasGoal ? Math.hypot(this.goal.x - this.position.x, this.goal.z - this.position.z) : 0;
  }

  /** Steering: calcula la velocidad deseada (path + strafe + separación). */
  _steer(dt) {
    this.desiredVel.set(0, 0, 0);
    if (this.path && this.pathIdx < this.path.length) {
      let tgt = this.path[this.pathIdx];
      let dx = tgt.x - this.position.x;
      let dz = tgt.z - this.position.z;
      let dist = Math.hypot(dx, dz);
      const last = this.pathIdx === this.path.length - 1;
      // avanzar esquinas
      while (dist < (last ? 0.35 : 0.6) && this.pathIdx < this.path.length) {
        this.pathIdx++;
        if (this.pathIdx >= this.path.length) break;
        tgt = this.path[this.pathIdx];
        dx = tgt.x - this.position.x;
        dz = tgt.z - this.position.z;
        dist = Math.hypot(dx, dz);
      }
      if (this.pathIdx < this.path.length && dist > 1e-3) {
        // anticipar la siguiente esquina (curva suave)
        let sx = dx / dist, sz = dz / dist;
        if (!last && this.pathIdx + 1 < this.path.length && dist < 1.6) {
          const n = this.path[this.pathIdx + 1];
          const nx = n.x - tgt.x, nz = n.z - tgt.z;
          const nl = Math.hypot(nx, nz) || 1;
          const k = 1 - dist / 1.6;
          sx = sx * (1 - k * 0.6) + (nx / nl) * k * 0.6;
          sz = sz * (1 - k * 0.6) + (nz / nl) * k * 0.6;
          const l = Math.hypot(sx, sz) || 1;
          sx /= l; sz /= l;
        }
        let sp = this.moveSpeed;
        const remain = this._remaining(dist);
        if (remain < 1.2) sp *= Math.max(0.35, remain / 1.2);
        this.desiredVel.set(sx * sp, 0, sz * sp);
      }
    }
    // strafe de combate (se suma al camino o actúa solo)
    if (this.strafeDir.lengthSq() > 1e-4) this.desiredVel.add(this.strafeDir);
    // separación con otras entidades
    const ents = this.manager.combat.entities;
    for (let i = 0; i < ents.length; i++) {
      const e = ents[i];
      if (e === this || !e.alive) continue;
      const dx = this.position.x - e.position.x;
      const dz = this.position.z - e.position.z;
      const d2 = dx * dx + dz * dz;
      if (d2 > 1.44 || d2 < 1e-6 || Math.abs(e.position.y - this.position.y) > 1.5) continue;
      const d = Math.sqrt(d2);
      const push = (1.2 - d) / 1.2 * 3.2;
      this.desiredVel.x += (dx / d) * push;
      this.desiredVel.z += (dz / d) * push;
    }
    const maxV = this.crouched ? 2.4 : this.wantSprint ? P.sprintSpeed : Math.max(this.moveSpeed, 2.5);
    const l = Math.hypot(this.desiredVel.x, this.desiredVel.z);
    if (l > maxV) this.desiredVel.multiplyScalar(maxV / l);
  }

  _remaining(firstDist) {
    let r = firstDist;
    for (let i = this.pathIdx; i < this.path.length - 1 && r < 2; i++) r += this.path[i].distanceTo(this.path[i + 1]);
    return r;
  }

  // ------------------------------------------------------------------ actualización por frame
  updateMotion(dt) {
    const mgr = this.manager;
    if (!this.alive) {
      // cuerpo: solo gravedad
      if (!this.onGround) {
        this.velocity.y -= P.gravity * dt;
        const res = mgr.collision.moveCharacter(this.position, this.velocity, dt, { radius: 0.3, height: 0.6, wasOnGround: this.onGround });
        this.onGround = res.onGround;
      }
      this._updateDerived();
      return;
    }
    this._steer(dt);
    // agacharse (si cabe al levantarse)
    if (this.wantCrouch !== this.crouched) {
      if (this.wantCrouch || mgr.collision.capsuleFits?.(this.position, P.radius, P.height) !== false) this.crouched = this.wantCrouch;
    }
    if (this.onGround) this.desiredVel.multiplyScalar(slopeFactor(this.groundNormal, this.desiredVel.x, this.desiredVel.z));
    const accel = this.onGround ? 22 : 4;
    const k = 1 - Math.exp(-accel * dt);
    this.velocity.x += (this.desiredVel.x - this.velocity.x) * k;
    this.velocity.z += (this.desiredVel.z - this.velocity.z) * k;
    if (this.onGround && this.velocity.y <= 0) this.velocity.y = -2;
    else this.velocity.y -= P.gravity * dt;
    const vyBefore = this.velocity.y;
    const wasOnGround = this.onGround;
    // quieto en el suelo: no hace falta resolver colisiones cada frame (se re-asienta cada 0,4 s)
    const hs0 = Math.abs(this.velocity.x) + Math.abs(this.velocity.z);
    const still = wasOnGround && hs0 < 0.04 && Math.abs(this.desiredVel.x) + Math.abs(this.desiredVel.z) < 0.04;
    this._stillT = still ? (this._stillT || 0) + dt : 0;
    let res;
    const { x: x0, y: y0, z: z0 } = this.position;
    if (still && this._stillT < 0.4) {
      this.velocity.x = this.velocity.z = 0;
      res = _stillRes;
    } else {
      if (this._stillT >= 0.4) this._stillT = 0;
      res = mgr.collision.moveCharacter(this.position, this.velocity, dt, {
        radius: P.radius, height: this.crouched ? P.crouchHeight : P.height, wasOnGround, substeps: 2,
      });
    }
    this.onGround = res.onGround;
    this.bodyLag *= Math.exp(-dt * 13);
    if (this.onGround && res.groundNormal) {
      const n = res.groundNormal;
      if (wasOnGround) {
        const jump = this.position.y - y0 + (n.x * (this.position.x - x0) + n.z * (this.position.z - z0)) / Math.max(n.y, 0.3);
        if (Math.abs(jump) > 0.004) this.bodyLag = Math.max(-0.3, Math.min(0.3, this.bodyLag - jump));
      }
      this.groundNormal.lerp(n, 1 - Math.exp(-dt * 12)).normalize();
    }
    if (!wasOnGround) this._airVy = Math.min(this._airVy, vyBefore);
    if (!wasOnGround && this.onGround) {
      const impact = -this._airVy;
      if (impact > 4) mgr.bus.emit('land', { entity: this, position: this.position.clone(), impactSpeed: impact, isPlayer: false });
      this._airVy = 0;
    }
    if (this.onGround) this._airVy = 0;
    if (this.position.y < Math.min(-30, (mgr.world?.bounds?.min.y ?? 0) - 10)) this.takeDamage(1000, { attacker: this, weaponId: 'fall' });

    // atascos: si quiere moverse y no avanza → saltar / recalcular
    const wantMove = this.desiredVel.lengthSq() > 0.5;
    this._jumpCd -= dt;
    if (wantMove) {
      this._stuckT += dt;
      if (this._stuckT > 0.9) {
        const moved = Math.hypot(this.position.x - this._lastProgressPos.x, this.position.z - this._lastProgressPos.z);
        if (moved < 0.35) {
          if (this.onGround && this._jumpCd <= 0 && res.hitWall) {
            this.velocity.y = Math.sqrt(2 * P.gravity * 0.9);
            this.onGround = false;
            this._jumpCd = 1.5;
          } else if (this.hasGoal) {
            this._repaths++;
            if (this._repaths > 2) this.stop();
            else this._repath(mgr.nav);
          }
        }
        this._stuckT = 0;
        this._lastProgressPos.copy(this.position);
      }
    } else {
      this._stuckT = 0;
      this._lastProgressPos.copy(this.position);
    }

    // estado + pasos
    const hs = Math.hypot(this.velocity.x, this.velocity.z);
    this.sprinting = this.wantSprint && hs > 5;
    this.moveSpeed01 = Math.min(1, hs / P.sprintSpeed);
    this.state = !this.onGround ? 'air' : this.sprinting ? 'sprint' : this.crouched ? 'crouch' : 'walk';
    if (this.onGround && hs > 0.8) {
      this._stepDist += hs * dt;
      const stride = this.sprinting ? 2.15 : this.crouched ? 1.25 : 1.7;
      if (this._stepDist >= stride) {
        this._stepDist = 0;
        const surface = mgr.collision.surfaceBelow?.(this.position) || 'concrete';
        mgr.bus.emit('footstep', { entity: this, position: this.position.clone(), surface, speed: hs, isPlayer: false, sprint: this.sprinting, crouch: this.crouched });
      }
    }
    // el cuerpo gira hacia la mira (o hacia donde camina si no apunta)
    let bodyTarget = this.aimYaw;
    if (this.aiming < 0.3 && hs > 1.5) bodyTarget = Math.atan2(-this.velocity.x, -this.velocity.z);
    const dy = wrapPi(bodyTarget - this.yaw);
    const maxTurn = (this.aiming > 0.5 ? 9 : 7) * dt;
    this.yaw = wrapPi(this.yaw + THREE.MathUtils.clamp(dy, -maxTurn, maxTurn));
    if (Math.abs(wrapPi(this.aimYaw - this.yaw)) > 1.1) this.yaw = wrapPi(this.aimYaw - Math.sign(wrapPi(this.aimYaw - this.yaw)) * 1.1);
    this._updateDerived();
  }

  /**
   * Gira la mira hacia (yaw, pitch) deseados con velocidad limitada y retroceso.
   * turnRate en rad/s.
   */
  updateAim(dt, desiredYaw, desiredPitch, turnRate) {
    // recuperación del retroceso (la compensación depende de la dificultad)
    const comp = this.manager.diff.recoilComp;
    const rec = 1 - Math.exp(-(4 + 10 * comp) * dt);
    this.recoilPitch -= this.recoilPitch * rec;
    this.recoilYaw -= this.recoilYaw * rec;
    const dyaw = wrapPi(desiredYaw - this.aimYaw);
    const dp = desiredPitch - this.aimPitch;
    // aproximación suave con velocidad máxima
    const ease = 1 - Math.exp(-14 * dt);
    const maxStep = turnRate * dt;
    this.aimYaw = wrapPi(this.aimYaw + THREE.MathUtils.clamp(dyaw * ease, -maxStep, maxStep));
    this.aimPitch += THREE.MathUtils.clamp(dp * ease, -maxStep, maxStep);
    this.aimPitch = THREE.MathUtils.clamp(this.aimPitch, -1.3, 1.3);
    this.pitch = this.aimPitch + this.recoilPitch;
  }

  /** Dirección de disparo real (mira + retroceso). */
  fireDirection(out) {
    const yaw = this.aimYaw + this.recoilYaw;
    const pitch = this.aimPitch + this.recoilPitch;
    const cp = Math.cos(pitch);
    return out.set(-Math.sin(yaw) * cp, Math.sin(pitch), -Math.cos(yaw) * cp);
  }

  /** detail: 1+ = completo (columna, arma apuntada, IK de manos, cabeza); 0 = solo clips (fuera de pantalla). */
  updateAvatar(dt, full, detail = 1) {
    const av = this.avatar;
    if (!av) return;
    // la cápsula apoya de lado en las cuestas: su punto más bajo queda algo por encima del suelo que hay bajo el centro
    const gap = this.onGround ? P.radius * (1 / Math.max(this.groundNormal.y, 0.6) - 1) : 0;
    this.visualPos.set(this.position.x, this.position.y - gap + this.bodyLag, this.position.z);
    if (full) {
      av.detail = detail;
      av.update(dt, {
        position: this.visualPos, groundNormal: this.groundNormal, yaw: this.yaw, aimYaw: this.aimYaw + this.recoilYaw * 0.5, aimPitch: this.aimPitch + this.recoilPitch * 0.5,
        velocity: this.velocity, onGround: this.onGround, crouch: this.crouched, sprint: this.sprinting,
        aiming: this.aiming,
      });
      av._hbReady = true;
      this._hbOffsetFrom.copy(this.visualPos);
    } else if (av._hbReady) {
      // animación saltada este frame: desplazar las hitboxes con el cuerpo
      _d.subVectors(this.visualPos, this._hbOffsetFrom);
      if (_d.lengthSq() > 1e-8) {
        for (const h of av.hitboxes) {
          if (h.type === 'sphere') h.center.add(_d);
          else { h.a.add(_d); h.b.add(_d); }
        }
        this._hbOffsetFrom.copy(this.visualPos);
        av.root.position.copy(this.visualPos);
        av.root.rotation.y = this.yaw;
      }
    }
    this.hitboxes = av.hitboxes;
  }

  /** Punto a donde disparar en una entidad (cabeza o pecho). */
  static targetPoint(e, head, out) {
    if (e.avatar && e.avatar._hbReady) {
      if (head) return out.copy(e.avatar.hb.head.center);
      const t = e.avatar.hb.torso;
      return out.lerpVectors(t.a, t.b, 0.6);
    }
    if (head) return out.copy(e.eyePosition || e.position).add(_v2.set(0, 0.05, 0));
    const c = e.boundsCenter || e.position;
    return out.copy(c).add(_v2.set(0, 0.25, 0));
  }
}

export { wrapPi, UP };
