// Entidad bot: contrato de entidad dañable (igual que Player), movimiento con colisión (collision.moveCharacter) siguiendo
// caminos del navmesh, control de la mira (giro limitado, error que se reduce al seguir al objetivo, retroceso), memoria de
// percepción y muerte por física.
//
// Cómo se mueve: el camino del navmesh se separa de las esquinas y se curva (curva()); cada punto lleva la velocidad a la que
// se puede pasar, así que frena ANTES de la esquina o de la cobertura y no al llegar; la velocidad cambia con aceleración
// limitada y sin tirones; el cuerpo gira con aceleración angular limitada, y la mira no puede adelantarse al cuerpo más de lo
// que da el cuello y la cintura. `trayectoria` es por dónde va a ir en el próximo segundo: con ella el motor de movimiento
// elige el paso (arrancar, frenar, girar) antes de que ocurra.
import * as THREE from 'three/webgpu';
import { PLAYER_CONST as P } from '../config.js';
import { slopeFactor } from '../physics/CollisionWorld.js';
import { BotWeapon } from './BotWeapon.js';
import { MARCHA } from './difficulty.js';
import { Ragdoll, GrupoMunecos } from './character/Ragdoll.js';
import { Impactos, impulsoDe } from './character/Impactos.js';

const _v = new THREE.Vector3();
const _v2 = new THREE.Vector3();
const _d = new THREE.Vector3();
const UP = new THREE.Vector3(0, 1, 0);
const _stillRes = { onGround: true, hitWall: false, hitCeiling: false };
let _ids = 0;

const ARRANCA = 5.2, FRENA = 7.5; // m/s²: lo que da una persona cargada
const PLAN = 3.8; // deceleración con la que se planea la llegada (algo menos que FRENA: sobra margen)
const LATERAL = 4.6; // m/s² en las curvas
const GIRO_MAX = 32; // rad/s² del cuerpo
const CUELLO = 1.2; // rad que la mira puede adelantarse al cuerpo
export const HORIZONTES = [0.2, 0.4, 0.7, 1.0]; // s de la trayectoria que recibe el avatar
const lim = THREE.MathUtils.clamp;

/**
 * Camino de personas a partir de las esquinas del navmesh (que van pegadas a los cantos): separa cada esquina de la pared y
 * la convierte en curva. Lo que no quepa en el navmesh se deja como estaba. Devuelve los puntos nuevos.
 */
function curva(path, nav) {
  const n = path.length;
  if (n < 3 || !nav?.ready) return path;
  const q = path.map((p) => p.clone());
  const out = [q[0]];
  const hasta = Math.min(n - 1, 9); // las primeras; al resto se llega con el camino ya recalculado
  for (let i = 1; i < n; i++) {
    if (i >= hasta) { out.push(q[i]); continue; }
    const a = q[i - 1], b = q[i + 1], c = q[i];
    let ax = c.x - a.x, az = c.z - a.z, bx = b.x - c.x, bz = b.z - c.z;
    const l1 = Math.hypot(ax, az), l2 = Math.hypot(bx, bz);
    if (l1 < 0.15 || l2 < 0.15) { out.push(c); continue; }
    ax /= l1; az /= l1; bx /= l2; bz /= l2;
    const ang = Math.acos(lim(ax * bx + az * bz, -1, 1));
    if (ang < 0.14) { out.push(c); continue; }
    let ex = ax - bx, ez = az - bz; // hacia fuera de la curva: lejos del canto
    const el = Math.hypot(ex, ez) || 1;
    ex /= el; ez /= el;
    const sep = Math.min(0.38, l1 * 0.3, l2 * 0.3) * Math.min(1, ang / 0.8);
    let puesto = 0;
    for (const k of [1, 0.5]) {
      _v.set(c.x + ex * sep * k, c.y, c.z + ez * sep * k);
      if (nav.walkableLine(a, _v) && nav.walkableLine(_v, b)) { c.copy(_v); puesto = sep * k; break; }
    }
    const t = Math.min(1.5, l1 * 0.45, l2 * 0.45);
    if (t < 0.3) { out.push(c); continue; }
    // Bézier cuadrática que a mitad de curva pasa junto a la esquina (como mucho, lo que se ha separado de ella)
    ax = c.x - a.x; az = c.z - a.z; const m1 = Math.hypot(ax, az) || 1; ax /= m1; az /= m1;
    bx = b.x - c.x; bz = b.z - c.z; const m2 = Math.hypot(bx, bz) || 1; bx /= m2; bz /= m2;
    const x0 = c.x - ax * t, z0 = c.z - az * t, y0 = c.y + (a.y - c.y) * (t / m1);
    const x2 = c.x + bx * t, z2 = c.z + bz * t, y2 = c.y + (b.y - c.y) * (t / m2);
    const den = Math.min(puesto, 0.22);
    const cx = 2 * (c.x - ex * den) - (x0 + x2) / 2, cz = 2 * (c.z - ez * den) - (z0 + z2) / 2;
    const tramo = [];
    let ok = true;
    for (let k = 0; k <= 4 && ok; k++) {
      const u = k / 4, w = 1 - u;
      const p = new THREE.Vector3(w * w * x0 + 2 * u * w * cx + u * u * x2, w * w * y0 + 2 * u * w * c.y + u * u * y2, w * w * z0 + 2 * u * w * cz + u * u * z2);
      if (k && !nav.walkableLine(tramo[k - 1], p)) ok = false;
      tramo.push(p);
    }
    if (ok) out.push(...tramo); else out.push(c);
  }
  return out;
}

/** Velocidad máxima (m/s) en cada punto del camino: la que permite la curva y la que deja frenar para lo que viene. */
function perfil(path, out) {
  const n = path.length;
  if (out.length < n) out = new Float32Array(n + 16);
  out[n - 1] = 0;
  for (let i = n - 2; i >= 0; i--) {
    const c = path[i], b = path[i + 1];
    const l2 = Math.hypot(b.x - c.x, b.z - c.z);
    let v = 9;
    if (i > 0) {
      const a = path[i - 1];
      const l1 = Math.hypot(c.x - a.x, c.z - a.z);
      const d = l1 * l2;
      if (d > 1e-6) {
        const ang = Math.acos(lim(((c.x - a.x) * (b.x - c.x) + (c.z - a.z) * (b.z - c.z)) / d, -1, 1));
        if (ang > 0.05) v = Math.max(1.3, Math.sqrt((LATERAL * Math.min(1.2, (l1 + l2) / 2)) / ang));
      }
    }
    out[i] = Math.min(v, Math.sqrt(out[i + 1] ** 2 + 2 * PLAN * l2));
  }
  return out;
}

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
    // inercia
    this._acc = new THREE.Vector3(); // aceleración actual (m/s²)
    this._vp = new Float32Array(24); // velocidad máxima en cada punto del camino
    this._rum = { x: 0, z: 0, v: 0, idx: 0, fin: true }; // salida de _rumbo()
    this._wYaw = 0; // rad/s del cuerpo
    this._girando = false;
    this._recto = true; // ¿se puede ir derecho al punto adelantado?
    this._nRecto = _ids % 5;
    this.pausa = false; // quieto sin perder el camino (cubre al compañero)
    this._cede = 0; // hasta cuándo deja pasar a otro
    this._empuja = 0;
    this._topado = 0;
    this.velMax = MARCHA.trote;
    this.asomo = 0; // −1..1: inclinarse a un lado al asomarse (+ = derecha)
    this.asomoObj = 0;
    // golpes y muerte
    this.muneco = null;
    this.impactos = null;
    this._traspie = 0; // hasta cuándo las piernas no mandan del todo
    this.cojera = 0;
    this.ladoCojo = null;
    this._estado = null; // lo que se pasa al avatar
    this.trayectoria = { t: HORIZONTES, pos: new Float32Array(12), vel: new Float32Array(8), yaw: new Float32Array(4), rapidez: 0, parada: Infinity, giro: 0 };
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
    if (this.health > 0) this._acusa(amount, info);
    mgr.onBotDamaged(this, amount, info);
    if (this.health <= 0) {
      this.health = 0;
      this.alive = false;
      this.deathTime = now;
      this._muere(amount, info);
      this.velocity.set(0, Math.min(0, this.velocity.y), 0);
      this._acc.set(0, 0, 0);
      this.path = null;
      this.hasGoal = false;
      this.weapon.cancelReload(mgr.ctx);
      mgr.onBotKilled(this, info);
      return { killed: true };
    }
    return { killed: false };
  }

  /** Golpe sin muerte: sacudida de la parte alcanzada, paso de recuperación y, en la pierna, unos segundos de cojera. */
  _acusa(amount, info) {
    if (!info.dir || !this.impactos) return;
    const d = info.attacker?.position ? info.attacker.position.distanceTo(this.position) : 10;
    const r = this.impactos.golpe({ dir: info.dir, zona: info.zone, danyo: amount, arma: info.weaponId, punto: info.point, distancia: d, explosion: !!info.explosive });
    this.avatar?.hitReact?.(info.dir, amount, info.zone); // la cara, y el arma que se va del sitio
    if (r.traspie > 0 && this.onGround) {
      const k = this.crouched ? 0.45 : 1;
      this.velocity.x += r.empuje.x * k;
      this.velocity.z += r.empuje.z * k;
      this._traspie = Math.max(this._traspie, this.manager.time + r.traspie * k);
    }
    if (r.cojera > 0) { this.cojera = Math.max(this.cojera, r.cojera); this.ladoCojo = r.lado; }
  }

  /** La muerte: el cuerpo pasa a la física con su pose y su velocidad, y recibe el último golpe. */
  _muere(amount, info) {
    const av = this.avatar;
    if (!av) return;
    const mgr = this.manager;
    const m = av.b && av._hbReady ? (mgr._munecos ??= new GrupoMunecos(mgr.collision)).pide() : null;
    if (!m) { av.die({ headshot: !!info.headshot, explosive: !!info.explosive, dir: info.dir }); return; }
    const V = this.velocity; // en el suelo, velocity.y es el -2 que lo mantiene pegado: el cuerpo no cae con eso, sino con lo que llevaba la animación
    const o = { velocidad: { x: V.x, y: this.onGround && V.y <= 0 ? null : V.y, z: V.z }, hueso: info.zone || 'torso', punto: info.point || null, mochila: av.mochila ?? true };
    if (info.explosive && info.point && info.dir) {
      // Combat no dice dónde estalló: se deduce del daño (falla en unos decímetros)
      const d = 1.2 + 5.8 * (1 - Math.min(1, Math.max(0, amount / 150)) ** (1 / 1.4));
      o.explosion = { posicion: _v2.copy(info.point).addScaledVector(info.dir, -d), fuerza: 650, radio: 7 };
      o.punto = null;
    } else if (info.dir) {
      const d = info.attacker?.position ? info.attacker.position.distanceTo(this.position) : 10;
      o.impulso = _v2.copy(info.dir).normalize().multiplyScalar(impulsoDe(info.weaponId, amount, d) * 1.2);
    }
    try {
      m.start(av, o);
      av.dead = true;
      av.cargador?.pon?.(0); // cargador en la mano a media recarga
      this.muneco = m;
      this._ipOn = false;
    } catch (e) {
      console.error('[ai] caída física', e);
      m.dispose();
      av.die({ headshot: !!info.headshot, explosive: !!info.explosive, dir: info.dir });
    }
  }

  /** Cuerpo en el suelo: avanza la física y lleva con él la posición de la entidad (visibilidad, LOD, sonido). */
  _cae(dt) {
    const m = this.muneco;
    if (m.quieto) return;
    const seco = !m.moja;
    m.update(dt);
    if (seco && m.moja) this.manager.bus.emit('agua', { position: m.centro.clone().setY(this.manager.collision.agua.cota), fuerza: 2.4, entity: this });
    this.position.set(m.centro.x, m.centro.y - 0.12, m.centro.z);
    this.boundsCenter.copy(m.centro);
    this.eyePosition.copy(m.centro);
    this.avatar._updateHitboxes?.();
    for (const g of m.golpes) {
      const surface = this.manager.collision.surfaceBelow?.(g.punto) || 'concrete';
      this.manager.bus.emit(g.que === 'arma' ? 'arma:cae' : 'cuerpo:cae', { entity: this, position: g.punto, fuerza: g.fuerza, surface, weaponId: this.weaponId });
    }
  }

  respawn(position, yaw = 0) {
    this.muneco?.dispose();
    this.muneco = null;
    this.impactos?.limpia();
    this._acc.set(0, 0, 0);
    this._wYaw = 0;
    this._traspie = this._cede = this._empuja = this._topado = 0;
    this.cojera = this.hondo = 0;
    this.ladoCojo = null;
    this.asomo = this.asomoObj = 0;
    this.strafeDir.set(0, 0, 0);
    this.desiredVel.set(0, 0, 0);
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
    let path;
    if (!nav?.ready) path = [this.position.clone(), this.goal.clone()];
    else {
      path = nav.path(this.position, this.goal);
      if (!path || path.length === 0) {
        this.path = null;
        this.hasGoal = false;
        return false;
      }
      path = curva(path, nav);
    }
    this.path = path;
    this._vp = perfil(path, this._vp);
    this.pathIdx = path.length > 1 && path[0].distanceToSquared(this.position) < 0.5 ? 1 : 0;
    this._recto = true;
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

  /** Lo que queda de camino (m), contando como mucho `tope`. */
  restante(tope = 12) {
    const p = this.path;
    if (!p || this.pathIdx >= p.length) return 0;
    let r = Math.hypot(p[this.pathIdx].x - this.position.x, p[this.pathIdx].z - this.position.z);
    for (let i = this.pathIdx; i < p.length - 1 && r < tope; i++) r += Math.hypot(p[i + 1].x - p[i].x, p[i + 1].z - p[i].z);
    return Math.min(r, tope);
  }

  /** Punto del camino a `d` metros por delante (el final si no queda tanto). null si no hay camino. */
  delante(d, out) {
    const p = this.path;
    if (!p || this.pathIdx >= p.length) return null;
    let i = this.pathIdx, x = this.position.x, y = this.position.y, z = this.position.z;
    for (; i < p.length; i++) {
      const l = Math.hypot(p[i].x - x, p[i].z - z);
      if (l >= d) { const k = d / l; return out.set(x + (p[i].x - x) * k, y + (p[i].y - y) * k, z + (p[i].z - z) * k); }
      d -= l; x = p[i].x; y = p[i].y; z = p[i].z;
    }
    return out.set(x, y, z);
  }

  /**
   * Seguir el camino desde (x, z) a `sp` m/s: dirección hacia un punto adelantado (cuanto más rápido, más lejos: así se
   * enlazan las curvas) y velocidad que permite lo que viene. Sirve igual para moverse y para predecir. Escribe this._rum.
   */
  _rumbo(x, z, idx, sp) {
    const r = this._rum;
    const path = this.path;
    const n = path ? path.length : 0;
    r.x = r.z = r.v = 0; r.fin = true;
    let dx = 0, dz = 0, d = 0;
    for (; idx < n; idx++) {
      const t = path[idx];
      dx = t.x - x; dz = t.z - z; d = Math.hypot(dx, dz);
      const last = idx === n - 1;
      if (d < (last ? 0.18 : 0.28 + 0.05 * sp)) continue;
      if (idx > 0 && d < (last ? 0.5 : 1)) { // ya se ha pasado de largo
        const a = path[idx - 1];
        if (dx * (t.x - a.x) + dz * (t.z - a.z) < 0) continue;
      }
      break;
    }
    r.idx = idx;
    if (idx >= n) return r;
    r.fin = false;
    const vf = this._vp[idx];
    r.v = Math.max(idx === n - 1 ? 0.55 : 1, Math.sqrt(vf * vf + 2 * PLAN * Math.max(0, d - 0.12)));
    const L = this._recto ? lim(0.4 + 0.27 * sp, 0.45, 1.7) : 0.4;
    let ax = path[idx].x, az = path[idx].z, falta = L - d;
    for (let j = idx; falta > 0 && j < n - 1; j++) {
      const sx = path[j + 1].x - path[j].x, sz = path[j + 1].z - path[j].z, l = Math.hypot(sx, sz);
      if (l >= falta) { ax = path[j].x + (sx * falta) / l; az = path[j].z + (sz * falta) / l; break; }
      ax = path[j + 1].x; az = path[j + 1].z; falta -= l;
    }
    dx = ax - x; dz = az - z; d = Math.hypot(dx, dz) || 1;
    r.x = dx / d; r.z = dz / d; r.ax = ax; r.az = az;
    return r;
  }

  /** Velocidad a la que se puede ir hacia (dx, dz) mirando a `yaw`: de lado y de espaldas se anda, no se corre. */
  _tope(dx, dz, yaw, max) {
    const c = -(dx * Math.sin(yaw) + dz * Math.cos(yaw)); // 1 = de frente
    if (c > 0.65) return max;
    const lado = Math.min(max, 3.1), atras = Math.min(max, 2.3);
    return c > 0 ? lado + (max - lado) * (c / 0.65) : lado + (atras - lado) * Math.min(1, -c / 0.6);
  }

  /** Velocidad deseada (m/s, mundo): camino + paso lateral de combate, sin atropellar a nadie. */
  _steer() {
    const des = this.desiredVel.set(0, 0, 0);
    this._rum.fin = true;
    const now = this.manager.time;
    const p = this.position;
    const sp = Math.hypot(this.velocity.x, this.velocity.z);
    let max = this.crouched ? MARCHA.agachado : this.wantSprint ? MARCHA.esprint : Math.max(this.moveSpeed, 1.2);
    max *= 1 - 0.38 * this.cojera;
    this.velMax = max;
    if (!this.pausa && this.path && this.pathIdx < this.path.length) {
      const r = this._rumbo(p.x, p.z, this.pathIdx, sp);
      this.pathIdx = r.idx;
      if (!r.fin) {
        // de vez en cuando se comprueba que ir derecho al punto adelantado no se come la esquina
        if (++this._nRecto % 5 === 0) this._recto = r.idx >= this.path.length - 1 || !this.manager.nav.ready || this.manager.nav.walkableLine(p, _v.set(r.ax, p.y, r.az));
        const v = Math.min(r.v, this._tope(r.x, r.z, this.yaw, max));
        des.set(r.x * v, 0, r.z * v);
      }
    }
    if (this.strafeDir.lengthSq() > 1e-4) des.add(this.strafeDir);
    let l = Math.hypot(des.x, des.z);
    if (l > max) { des.multiplyScalar(max / l); l = max; }
    // los demás: quien viene de cara se esquiva por la derecha, detrás de alguien se baja el paso y nadie se pisa
    const fx = l > 0.1 ? des.x / l : 0, fz = l > 0.1 ? des.z / l : 0;
    let cap = max, latx = 0, latz = 0;
    const ents = this.manager.combat.entities;
    for (let i = 0; i < ents.length; i++) {
      const e = ents[i];
      if (e === this || !e.alive) continue;
      const dx = p.x - e.position.x, dz = p.z - e.position.z;
      const d2 = dx * dx + dz * dz;
      if (d2 > 6.25 || d2 < 1e-6 || Math.abs(e.position.y - p.y) > 1.5) continue;
      const d = Math.sqrt(d2);
      if (d < 0.95) { const k = ((0.95 - d) / 0.95) * 2.4; latx += (dx / d) * k; latz += (dz / d) * k; }
      if (l < 0.1) continue;
      const de = -(dx * fx + dz * fz) / d; // 1 = justo delante
      if (de < 0.45) continue;
      const evx = e.velocity?.x || 0, evz = e.velocity?.z || 0;
      const cierra = (fx * l - evx) * (-dx / d) + (fz * l - evz) * (-dz / d);
      if (cierra < 0.3) continue;
      const tc = (d - 0.75) / cierra;
      if (tc > 1.1) continue;
      const k = 1 - Math.max(0, tc) / 1.1;
      const suv = evx * fx + evz * fz;
      if (suv > 0.4) { cap = Math.min(cap, suv + Math.max(0, d - 0.95) * 1.4); if (de < 0.8) continue; }
      // a qué lado: al contrario del que ya ocupa; de frente, cada uno por su derecha
      const lat = -dx * -fz + -dz * fx; // + = el otro está a mi derecha
      const s = lat > 0.22 ? -1 : 1;
      latx += -fz * s * 1.9 * k; latz += fx * s * 1.9 * k;
      // dos en una puerta: el que tiene menos prisa (o el número más alto) espera
      if (sp < 0.35 && d < 1.15 && l > 0.6) {
        this._empuja += this.manager.engine.time.dt || 0.016;
        if (this._empuja > 0.45 && e.isBot && (e._cede || 0) < now && this.id.length * 1e3 + this.id.charCodeAt(this.id.length - 1) > e.id.length * 1e3 + e.id.charCodeAt(e.id.length - 1)) { this._cede = now + 1; this._empuja = 0; }
      } else if (sp > 0.6) this._empuja = 0;
    }
    if (l > cap) { des.multiplyScalar(cap / l); l = cap; }
    if (now < this._cede) des.set(-fx * 0.7, 0, -fz * 0.7);
    des.x += latx; des.z += latz;
    l = Math.hypot(des.x, des.z);
    if (l > max) des.multiplyScalar(max / l);
  }

  /** Lleva la velocidad hacia la deseada con aceleración (y cambio de aceleración) de persona. */
  _acelera(dt) {
    const v = this.velocity, a = this._acc, des = this.desiredVel;
    const dx = des.x - v.x, dz = des.z - v.z, dv = Math.hypot(dx, dz);
    let tope = 3;
    if (this.onGround) {
      const sp = Math.hypot(v.x, v.z);
      const c = sp > 0.3 && dv > 1e-3 ? (dx * v.x + dz * v.z) / (sp * dv) : 1; // −1 = frenando
      tope = c < 0 ? ARRANCA + (FRENA - ARRANCA) * -c : ARRANCA;
      if (this.manager.time < this._traspie) tope *= 0.4;
    }
    const m = dv > 1e-4 ? Math.min(tope, dv / 0.1) / dv : 0;
    const k = 1 - Math.exp(-24 * dt);
    a.x += (dx * m - a.x) * k;
    a.z += (dz * m - a.z) * k;
    if (dv < 0.03 && Math.hypot(a.x, a.z) < 0.5) { v.x = des.x; v.z = des.z; a.x = a.z = 0; return; }
    v.x += a.x * dt;
    v.z += a.z * dt;
  }

  /** Gira el cuerpo hacia `obj` con velocidad y aceleración limitadas: arranca y frena el giro, no salta. */
  _gira(dt, obj, max) {
    const e = wrapPi(obj - this.yaw);
    const ab = Math.abs(e);
    let w = Math.min(max, Math.sqrt(2 * GIRO_MAX * 0.7 * ab), ab * 9);
    if (e < 0) w = -w;
    this._wYaw += lim(w - this._wYaw, -GIRO_MAX * dt, GIRO_MAX * dt);
    this.yaw = wrapPi(this.yaw + this._wYaw * dt);
  }

  /** Hacia dónde quiere mirar el cuerpo: a donde anda, o a donde apunta. */
  _yawObj(hs) {
    if (this.aiming < 0.3 && hs > 0.5) {
      const r = this._rum;
      const c = this.path && !r.fin ? 1 : 0;
      const x = c ? r.x * 1.5 + this.velocity.x / hs : this.velocity.x, z = c ? r.z * 1.5 + this.velocity.z / hs : this.velocity.z;
      return Math.atan2(-x, -z);
    }
    return this.aimYaw;
  }

  /**
   * Por dónde va a ir en el próximo segundo (this.trayectoria): se simula el mismo seguimiento del camino con las mismas
   * aceleraciones. Posiciones de los pies, velocidad y orientación del cuerpo a 0,2, 0,4, 0,7 y 1 s.
   */
  _predice() {
    const T = this.trayectoria, r = this._rum;
    const des = this.desiredVel, n = this.groundNormal, p = this.position;
    let x = p.x, z = p.z, vx = this.velocity.x, vz = this.velocity.z, yaw = this.yaw, w = this._wYaw, idx = this.pathIdx;
    const hay = !this.pausa && this.path && idx < this.path.length && this.manager.time >= this._cede;
    const mira = this.aiming >= 0.3;
    const rx = r.x, rz = r.z, rv = r.v, ri = r.idx, rf = r.fin, rax = r.ax, raz = r.az;
    let para = Infinity, k = 0;
    const h = 0.1;
    for (let i = 1; i <= 10; i++) {
      let dx = des.x, dz = des.z;
      if (hay) {
        const sp = Math.hypot(vx, vz);
        this._rumbo(x, z, idx, sp);
        idx = r.idx;
        const v = r.fin ? 0 : Math.min(r.v, this._tope(r.x, r.z, yaw, this.velMax));
        dx = r.x * v + this.strafeDir.x; dz = r.z * v + this.strafeDir.z;
      }
      const ex = dx - vx, ez = dz - vz, e = Math.hypot(ex, ez);
      if (e > 1e-4) {
        const m = Math.min(1, ((ex * vx + ez * vz < 0 ? FRENA : ARRANCA) * h) / e);
        vx += ex * m; vz += ez * m;
      }
      x += vx * h; z += vz * h;
      const sp = Math.hypot(vx, vz);
      if (sp < 0.12 && para === Infinity && Math.hypot(dx, dz) < 0.12) para = i * h;
      const obj = mira || sp < 0.5 ? this.aimYaw : Math.atan2(-vx, -vz);
      const g = this._girando || mira || sp >= 0.5 ? wrapPi(obj - yaw) : 0;
      const wo = lim(g * 7, -5.5, 5.5);
      w += lim(wo - w, -GIRO_MAX * h, GIRO_MAX * h);
      yaw = wrapPi(yaw + w * h);
      if (i === 2 || i === 4 || i === 7 || i === 10) {
        T.pos[k * 3] = x; T.pos[k * 3 + 2] = z;
        T.pos[k * 3 + 1] = p.y - (n.x * (x - p.x) + n.z * (z - p.z)) / Math.max(n.y, 0.4);
        T.vel[k * 2] = vx; T.vel[k * 2 + 1] = vz;
        T.yaw[k] = yaw;
        k++;
      }
    }
    r.x = rx; r.z = rz; r.v = rv; r.idx = ri; r.fin = rf; r.ax = rax; r.az = raz;
    T.rapidez = Math.hypot(des.x, des.z) > 0.15 ? this.velMax : 0;
    if (para === Infinity && hay) { const q = this.restante(10); if (q < 10) para = Math.max(1, q / Math.max(0.6, Math.min(this.velMax, Math.hypot(vx, vz) + 0.5))); }
    T.parada = para;
    const hs = Math.hypot(this.velocity.x, this.velocity.z);
    T.giro = wrapPi(this._yawObj(hs) - this.yaw);
  }

  // ------------------------------------------------------------------ actualización por frame
  updateMotion(dt) {
    const mgr = this.manager;
    if (!this.alive) {
      if (this.muneco) { this._cae(dt); return; }
      // sin muñeco (clip de muerte): solo gravedad
      if (!this.onGround) {
        this.velocity.y -= P.gravity * dt;
        const res = mgr.collision.moveCharacter(this.position, this.velocity, dt, { radius: 0.3, height: 0.6, wasOnGround: this.onGround });
        this.onGround = res.onGround;
      }
      this._updateDerived();
      return;
    }
    this._steer(dt);
    const agua = mgr.collision.agua; // metros sobre los pies; en el aire, los de donde saltó
    if (!agua) this.hondo = 0;
    else if (this.onGround) this.hondo = agua.hondo(this.position.x, this.position.y, this.position.z);
    // agacharse (si cabe al levantarse; con el agua por el muslo, no)
    const baja = this.wantCrouch && !(this.hondo > 0.45);
    if (baja !== this.crouched) {
      if (baja || mgr.collision.capsuleFits?.(this.position, P.radius, P.height) !== false) this.crouched = baja;
    }
    if (this.hondo > 0) this.desiredVel.multiplyScalar(agua.freno(this.hondo));
    if (this.onGround) this.desiredVel.multiplyScalar(slopeFactor(this.groundNormal, this.desiredVel.x, this.desiredVel.z));
    this._acelera(dt);
    if (this.cojera > 0) { this.cojera = this.impactos ? this.impactos.cojera : 0; if (this.cojera <= 0) this.ladoCojo = null; }
    this.asomo += (this.asomoObj - this.asomo) * (1 - Math.exp(-7 * dt));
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
        radius: P.radius, height: this.crouched ? P.crouchHeight : P.height, wasOnGround, substeps: wasOnGround && hs0 * dt < 0.12 ? 1 : 2, // pasos cortos: con una pasada basta
      });
    }
    this.onGround = res.onGround;
    this.bodyLag *= Math.exp(-dt * (13 + 250 * Math.max(0, Math.abs(this.bodyLag) - 0.07))); // corriendo por una escalera se acumulaba: pasado de 7 cm, se recupera deprisa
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

    // contra una pared no se empuja: se quita la aceleración que va contra ella y, si dura, se recalcula el camino
    if (res.hitWall) {
      const l = Math.hypot(this._acc.x, this._acc.z);
      if (l > 0.1) { const c = Math.max(0, this._acc.x * this.velocity.x + this._acc.z * this.velocity.z) / (Math.hypot(this.velocity.x, this.velocity.z) + 1e-3) / l; this._acc.multiplyScalar(c); }
      this._topado += dt;
      if (this._topado > 0.35 && this.hasGoal && this.path) { this._topado = -0.6; this._repath(mgr.nav); }
    } else if (this._topado > 0) this._topado = Math.max(0, this._topado - dt * 2); else this._topado = Math.min(0, this._topado + dt);

    // atascos: si quiere moverse y no avanza → recalcular; si ni así, saltar
    const wantMove = this.desiredVel.lengthSq() > 0.5 && mgr.time >= this._cede;
    this._jumpCd -= dt;
    if (wantMove) {
      this._stuckT += dt;
      if (this._stuckT > 0.9) {
        const moved = Math.hypot(this.position.x - this._lastProgressPos.x, this.position.z - this._lastProgressPos.z);
        if (moved < 0.35) {
          if (this.onGround && this._jumpCd <= 0 && res.hitWall && this._repaths > 0) {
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
      const stride = this.crouched ? 0.62 + 0.2 * hs : 0.5 + 0.21 * hs; // m por paso: andando 0,8; corriendo 1,6
      if (this._stepDist >= stride) {
        this._stepDist = 0;
        const surface = agua?.moja(this.position.x, this.position.y, this.position.z) ? 'water' : mgr.collision.surfaceBelow?.(this.position) || 'concrete';
        mgr.bus.emit('footstep', { entity: this, position: this.position.clone(), surface, hondo: this.hondo, speed: hs, isPlayer: false, sprint: this.sprinting, crouch: this.crouched || hs < 1.7 });
      }
    }
    // el cuerpo gira hacia donde anda o apunta; parado, los ojos y el tronco miran y los pies solo giran si hace falta
    const obj = this._yawObj(hs);
    const e = Math.abs(wrapPi(obj - this.yaw));
    if (hs > 0.5) this._girando = true;
    else if (e > (this.aiming > 0.9 ? 0.3 : 0.6)) this._girando = true;
    else if (e < 0.06 && Math.abs(this._wYaw) < 0.3) this._girando = false;
    this._gira(dt, this._girando ? obj : this.yaw, this.aiming > 0.5 ? 6.6 : hs > 4 ? 4 : 5.2);
    this._updateDerived();
  }

  /**
   * Gira la mira hacia (yaw, pitch) deseados con velocidad limitada y retroceso.
   * turnRate en rad/s.
   */
  updateAim(dt, desiredYaw, desiredPitch, turnRate, suave = 60) {
    // recuperación del retroceso (la compensación depende de la dificultad)
    const comp = this.manager.diff.recoilComp;
    const rec = 1 - Math.exp(-(4 + 10 * comp) * dt);
    this.recoilPitch -= this.recoilPitch * rec;
    this.recoilYaw -= this.recoilYaw * rec;
    const dyaw = wrapPi(desiredYaw - this.aimYaw);
    const dp = desiredPitch - this.aimPitch;
    // aproximación suave con velocidad máxima
    const maxStep = turnRate * dt;
    // velocidad de giro con arranque y frenada (`suave` en rad/s²)
    const ay = Math.abs(dyaw);
    const wo = Math.sign(dyaw) * Math.min(turnRate, ay * 14, Math.sqrt(1.6 * suave * ay));
    this._wAim = (this._wAim || 0) + THREE.MathUtils.clamp(wo - (this._wAim || 0), -suave * dt, suave * dt);
    let paso = this._wAim * dt;
    if (Math.abs(paso) > ay) { paso = dyaw; this._wAim = 0; }
    // la mira no se adelanta al cuerpo más de lo que giran cintura y cuello
    const rel = wrapPi(this.aimYaw - this.yaw);
    const ease = 1 - Math.exp(-(suave > 30 ? 14 : 7) * dt);
    const tras = rel + paso;
    if (Math.abs(tras) > CUELLO && Math.abs(tras) > Math.abs(rel)) paso = Math.abs(rel) > CUELLO ? 0 : Math.sign(tras) * CUELLO - rel;
    this.aimYaw = wrapPi(this.aimYaw + paso);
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
    if (this.muneco) { this._ipOn = false; return; } // los huesos son de la física: nada de clips ni de interpolar
    // la cápsula apoya de lado en las cuestas: su punto más bajo queda algo por encima del suelo que hay bajo el centro
    const gap = this.onGround ? P.radius * (1 / Math.max(this.groundNormal.y, 0.6) - 1) : 0;
    this.visualPos.set(this.position.x, this.position.y - gap + this.bodyLag, this.position.z);
    if (full) {
      av.detail = detail;
      const im = (this.impactos ??= new Impactos(av));
      im.deshacer();
      if (this.alive) this._predice();
      const e = (this._estado ??= { position: this.visualPos, groundNormal: this.groundNormal, velocity: this.velocity, trayectoria: this.trayectoria });
      e.yaw = this.yaw; e.aimYaw = this.aimYaw + this.recoilYaw * 0.5; e.aimPitch = this.aimPitch + this.recoilPitch * 0.5;
      e.onGround = this.onGround; e.crouch = this.crouched; e.sprint = this.wantSprint && !this.crouched && this.aiming < 0.4; e.aiming = this.aiming;
      e.velMax = this.velMax; e.asomo = this.asomo; e.cojera = this.cojera; e.ladoCojo = this.ladoCojo;
      // la raíz, ya en su sitio: con detail 0 el avatar coloca huesos e impactos a partir de su matriz de mundo
      av.root.position.copy(this.visualPos); av.root.rotation.y = this.yaw; av.root.updateWorldMatrix(true, false);
      av.update(dt, e);
      im.aplicar(dt, detail > 0);
      if (this.alive) Ragdoll.observa(av, dt);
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
        av.arrastra(this.visualPos, this.yaw);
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
