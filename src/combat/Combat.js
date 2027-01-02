// Resolución de disparos (hitscan), daño por zonas, caída por distancia y explosiones.
import * as THREE from 'three/webgpu';

const _oc = new THREE.Vector3();
const _ab = new THREE.Vector3();
const _ao = new THREE.Vector3();
const _tmp = new THREE.Vector3();
const _dir = new THREE.Vector3();
const _q = new THREE.Quaternion();
const _up = new THREE.Vector3(0, 1, 0);

/** Intersección rayo-esfera: devuelve la distancia t o -1. */
function raySphere(origin, dir, center, radius) {
  _oc.subVectors(origin, center);
  const b = _oc.dot(dir);
  const c = _oc.lengthSq() - radius * radius;
  const h = b * b - c;
  if (h < 0) return -1;
  const s = Math.sqrt(h);
  let t = -b - s;
  if (t < 0) t = -b + s;
  return t >= 0 ? t : -1;
}

/** Intersección rayo-cápsula (segmento a-b, radio r). Devuelve t o -1. (Íñigo Quílez) */
function rayCapsule(origin, dir, a, b, r) {
  _ab.subVectors(b, a);
  _ao.subVectors(origin, a);
  const baba = _ab.dot(_ab);
  const bard = _ab.dot(dir);
  const baoa = _ab.dot(_ao);
  const rdoa = dir.dot(_ao);
  const oaoa = _ao.dot(_ao);
  const A = baba - bard * bard;
  const B = baba * rdoa - baoa * bard;
  const C = baba * oaoa - baoa * baoa - r * r * baba;
  const h = B * B - A * C;
  if (h >= 0 && A > 1e-9) {
    const t = (-B - Math.sqrt(h)) / A;
    const y = baoa + t * bard;
    if (y > 0 && y < baba && t >= 0) return t;
    // tapas esféricas
    const oc = y <= 0 ? _ao : _tmp.subVectors(origin, b);
    const b2 = dir.dot(oc);
    const c2 = oc.dot(oc) - r * r;
    const h2 = b2 * b2 - c2;
    if (h2 > 0) {
      const t2 = -b2 - Math.sqrt(h2);
      if (t2 >= 0) return t2;
    }
  }
  // Origen dentro / casos degenerados: probar las esferas de los extremos
  const ta = raySphere(origin, dir, a, r);
  const tb = raySphere(origin, dir, b, r);
  if (ta < 0) return tb;
  if (tb < 0) return ta;
  return Math.min(ta, tb);
}

export class Combat {
  constructor({ engine, collision, bus }) {
    this.engine = engine;
    this.collision = collision;
    this.bus = bus;
    this.entities = [];
    this.friendlyFire = false;
    this.priority = 50;
  }

  register(entity) {
    if (!this.entities.includes(entity)) this.entities.push(entity);
  }

  unregister(entity) {
    const i = this.entities.indexOf(entity);
    if (i !== -1) this.entities.splice(i, 1);
  }

  enemiesOf(entity) {
    return this.entities.filter((e) => e !== entity && e.alive && (e.team == null || e.team !== entity.team));
  }

  isHostile(a, b) {
    if (!a || !b || a === b) return false;
    if (a.team == null || b.team == null) return true;
    return a.team !== b.team || this.friendlyFire;
  }

  /**
   * Lanza un rayo contra el mundo y las entidades.
   * opts: { ignore: entity, shooter: entity (los aliados del tirador se ignoran si no hay fuego amigo) }
   */
  hitscan(origin, dir, range = 500, { ignore = null, shooter = null } = {}) {
    let best = null;
    const world = this.collision.raycast(origin, dir, range);
    let maxT = world ? world.distance : range;
    if (world) best = { kind: 'world', ...world, entity: null, zone: null };

    for (let i = 0; i < this.entities.length; i++) {
      const e = this.entities[i];
      if (!e.alive || e === ignore || e === shooter) continue;
      if (shooter && !this.isHostile(shooter, e)) continue;
      // Descarte rápido por esfera envolvente
      const c = e.boundsCenter || e.position;
      _tmp.subVectors(c, origin);
      const along = _tmp.dot(dir);
      if (along < -2 || along > maxT + 2) continue;
      const perp2 = _tmp.lengthSq() - along * along;
      if (perp2 > 2.6 * 2.6) continue;

      const boxes = e.getHitboxes();
      for (let j = 0; j < boxes.length; j++) {
        const hb = boxes[j];
        const t = hb.type === 'sphere'
          ? raySphere(origin, dir, hb.center, hb.radius)
          : rayCapsule(origin, dir, hb.a, hb.b, hb.radius);
        if (t >= 0 && t < maxT) {
          maxT = t;
          const point = origin.clone().addScaledVector(dir, t);
          const normal = dir.clone().negate();
          best = { kind: 'entity', point, normal, distance: t, surface: 'flesh', entity: e, zone: hb.zone, object: null };
        }
      }
    }
    return best;
  }

  damageAt(def, distance) {
    const start = def.falloffStart ?? 1e9;
    const end = def.falloffEnd ?? 1e9;
    const minD = def.minDamage ?? def.damage;
    if (distance <= start) return def.damage;
    if (distance >= end) return minD;
    const k = (distance - start) / Math.max(1e-3, end - start);
    return def.damage + (minD - def.damage) * k;
  }

  zoneMultiplier(def, zone) {
    if (zone === 'head') return def.headMultiplier ?? 1.6;
    if (zone === 'arm' || zone === 'leg') return def.limbMultiplier ?? 0.85;
    return def.torsoMultiplier ?? 1;
  }

  /**
   * Resuelve un disparo (o varios perdigones). dir ya incluye la dispersión del arma.
   * Devuelve la lista de impactos.
   */
  fire(shooter, def, origin, dir) {
    const pellets = def.pellets || 1;
    const range = def.range || 400;
    const perTarget = new Map();
    const results = [];
    let impactsEmitted = 0;
    for (let p = 0; p < pellets; p++) {
      _dir.copy(dir);
      if (pellets > 1 && def.pelletSpread) {
        // Distribución en disco para los perdigones
        const a = Math.random() * Math.PI * 2;
        const r = Math.sqrt(Math.random()) * def.pelletSpread;
        const right = _tmp.set(1, 0, 0);
        if (Math.abs(_dir.y) > 0.99) right.set(0, 0, 1);
        const u = new THREE.Vector3().crossVectors(_dir, right).normalize();
        const v = new THREE.Vector3().crossVectors(_dir, u).normalize();
        _dir.addScaledVector(u, Math.cos(a) * r).addScaledVector(v, Math.sin(a) * r).normalize();
      }
      const hit = this.hitscan(origin, _dir, range, { shooter });
      this.collision.objetos?.bala(origin, _dir, hit, def, range, shooter); // macetas, sillas… (world/Sueltos.js)
      // antes del fondo está el agua: salta un surtidor donde entra la bala, y abajo ni polvo ni agujero
      const agua = this.collision.agua, moja = agua ? agua.corta(origin, _dir, hit ? hit.distance : range) : -1;
      if (moja >= 0 && impactsEmitted < 6) {
        impactsEmitted++;
        this.bus.emit('impact', { point: origin.clone().addScaledVector(_dir, moja), normal: _up.clone(), surface: 'water', weaponId: def.id, shooter, object: null, dir: _dir.clone() });
      }
      if (!hit) continue;
      hit.dir = _dir.clone();
      results.push(hit);
      if (hit.kind === 'world') {
        if (moja < 0 && impactsEmitted < 6) {
          impactsEmitted++;
          this.bus.emit('impact', { point: hit.point, normal: hit.normal, surface: hit.surface, weaponId: def.id, shooter, object: hit.object, dir: hit.dir });
        }
      } else {
        const dmg = this.damageAt(def, hit.distance) * this.zoneMultiplier(def, hit.zone);
        const acc = perTarget.get(hit.entity);
        if (acc) {
          acc.damage += dmg;
          if (hit.zone === 'head') acc.zone = 'head';
        } else {
          perTarget.set(hit.entity, { damage: dmg, zone: hit.zone, point: hit.point, dir: hit.dir, distance: hit.distance });
        }
      }
    }
    for (const [target, info] of perTarget) {
      this.applyDamage(shooter, target, info.damage, { weaponId: def.id, zone: info.zone, point: info.point, dir: info.dir, distance: info.distance });
    }
    return results;
  }

  applyDamage(attacker, target, amount, info = {}) {
    if (!target.alive) return { killed: false };
    const headshot = info.zone === 'head';
    const res = target.takeDamage(amount, { attacker, weaponId: info.weaponId, zone: info.zone, point: info.point, dir: info.dir, headshot, explosive: !!info.explosive }) || { killed: false };
    this.bus.emit('hit', {
      attacker, target, damage: amount, zone: info.zone, headshot, point: info.point, dir: info.dir,
      weaponId: info.weaponId, killed: !!res.killed, distance: info.distance, explosive: !!info.explosive,
    });
    if (res.killed) {
      this.bus.emit('kill', { killer: attacker, victim: target, weaponId: info.weaponId, headshot, zone: info.zone, explosive: !!info.explosive });
    }
    return res;
  }

  /** Explosión con daño radial y oclusión por línea de visión. */
  explode(position, { radius = 7, maxDamage = 150, minDamage = 0, attacker = null, weaponId = 'frag_grenade', innerRadius = 1.2, selfDamage = true } = {}) {
    this.bus.emit('explosion', { position: position.clone(), radius, attacker, weaponId });
    const from = position.clone().add(_up.clone().multiplyScalar(0.25));
    for (const e of [...this.entities]) {
      if (!e.alive) continue;
      if (attacker && e === attacker && !selfDamage) continue;
      if (attacker && e !== attacker && !this.isHostile(attacker, e)) continue;
      const center = e.boundsCenter || e.position;
      const d = center.distanceTo(position);
      if (d > radius) continue;
      const chest = (e.eyePosition || center).clone().add(new THREE.Vector3(0, -0.35, 0));
      const feet = e.position.clone().add(new THREE.Vector3(0, 0.3, 0));
      if (!this.collision.lineOfSight(from, chest) && !this.collision.lineOfSight(from, feet)) continue;
      const k = d <= innerRadius ? 1 : 1 - (d - innerRadius) / Math.max(0.01, radius - innerRadius);
      const dmg = minDamage + (maxDamage - minDamage) * Math.pow(Math.max(0, k), 1.4);
      if (dmg <= 0.5) continue;
      const dir = center.clone().sub(position).normalize();
      this.applyDamage(attacker, e, dmg, { weaponId, zone: 'torso', point: center.clone(), dir, explosive: true, distance: d });
    }
    this.collision.objetos?.granada(position, radius); // después: lo que se rompe con ella ha tapado a quien tuviera detrás
  }

  update() {}
}

// Utilidad exportada para quien necesite pruebas de rayos analíticas.
export const RayTests = { raySphere, rayCapsule };
void _q;
