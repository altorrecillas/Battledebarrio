// Granadas de fragmentación: proyectiles con gravedad, rebotes contra el mundo (engine.collision),
// rodadura, espoleta y detonación con combat.explode (que emite 'explosion' → FXSystem la dibuja).
// Cualquiera puede lanzar: weapons.grenades.throw({...}) o bus.emit('grenade:spawn', {...}).
import * as THREE from 'three/webgpu';
import { FRAG } from './WeaponDefs.js';
import { buildGrenadeMesh } from './WeaponModels.js';

const _d = new THREE.Vector3();
const _vt = new THREE.Vector3();
const _axis = new THREE.Vector3();
const _q = new THREE.Quaternion();
const WORLD_SCALE = 1.15; // algo mayor que la real para que se lea a distancia con el FOV del mundo

export class GrenadeSystem {
  constructor({ engine, combat, bus, capacity = 10 }) {
    this.engine = engine;
    this.combat = combat;
    this.bus = bus;
    this.active = []; // { position, velocity, fuse, thrower, mesh, resting, team, def, isPlayer }
    this.pool = [];
    for (let i = 0; i < capacity; i++) {
      const mesh = buildGrenadeMesh();
      mesh.scale.setScalar(WORLD_SCALE);
      mesh.visible = false;
      mesh.traverse((o) => { if (o.isMesh) { o.castShadow = true; o.receiveShadow = true; } });
      engine.scene.add(mesh);
      this.pool.push({ position: new THREE.Vector3(), velocity: new THREE.Vector3(), fuse: 0, thrower: null, mesh, resting: false, bounceT: 0, spin: new THREE.Vector3(), def: FRAG, isPlayer: false, restN: new THREE.Vector3(0, 1, 0), settleQ: new THREE.Quaternion(), settleK: 0 });
    }
    this._halfW = 0; // media anchura del modelo (para posarla tumbada); 0 = modelo provisional, sin asentar
    this._offs = [];
    if (bus) {
      this._offs.push(bus.on('grenade:spawn', (e) => {
        if (e && e.origin && e.velocity) this.throw(e);
      }));
    }
  }

  /**
   * Sustituye la granada provisional por el cuerpo de la PIÑA-5 (nodo Body de frag.glb, sin anilla ni palanca: en
   * vuelo ya están fuera). Centrado en su caja para que gire sobre sí mismo; comparte geometría y material con el
   * viewmodel. Se llama antes del precalentamiento (WeaponSystem.equip) para que su shader ya esté compilado.
   */
  setModel(body) {
    if (!body || this._model === body) return;
    this._model = body;
    const proto = body.clone(true);
    proto.position.set(0, 0, 0);
    proto.quaternion.identity();
    proto.updateMatrixWorld(true);
    const box = new THREE.Box3().setFromObject(proto);
    const size = box.getSize(new THREE.Vector3());
    proto.position.copy(box.getCenter(new THREE.Vector3())).negate();
    // el viewmodel oculta Body al soltar la granada: la copia del mundo va siempre visible
    // y lleva un material sencillo: con los acabados de primera persona, las sondas y las sombras del mapa pasaría de las 16
    // texturas por sombreador de WebGPU (no se dibujaría), y a su tamaño en vuelo no se distingue
    const simple = new Map();
    const deMundo = (m) => {
      if (simple.has(m)) return simple.get(m);
      const w = new THREE.MeshStandardNodeMaterial();
      for (const k of ['map', 'normalMap', 'roughnessMap', 'metalnessMap', 'aoMap', 'roughness', 'metalness', 'side']) if (m[k] !== undefined) w[k] = m[k];
      w.color.copy(m.color);
      w.normalScale.copy(m.normalScale);
      w.name = `${m.name}_mundo`;
      w.userData = { ...m.userData, envProbes: false };
      simple.set(m, w);
      return w;
    };
    proto.traverse((o) => {
      o.visible = true;
      if (!o.isMesh) return;
      o.castShadow = o.receiveShadow = o.frustumCulled = true;
      o.material = Array.isArray(o.material) ? o.material.map(deMundo) : deMundo(o.material);
    });
    this._halfW = Math.min(size.x, size.z) * 0.5 * WORLD_SCALE;
    for (const g of [...this.pool, ...this.active]) {
      const holder = new THREE.Group();
      holder.name = 'frag_world';
      holder.add(proto.clone(true));
      holder.scale.setScalar(WORLD_SCALE);
      holder.position.copy(g.mesh.position);
      holder.quaternion.copy(g.mesh.quaternion);
      holder.visible = g.mesh.visible;
      g.mesh.removeFromParent();
      g.mesh.traverse((o) => { if (o.isMesh) o.geometry?.dispose(); });
      this.engine.scene.add(holder);
      g.mesh = holder;
    }
  }

  /** Lanza una granada. fuse = segundos restantes de espoleta. */
  throw({ thrower = null, origin, velocity, fuse = FRAG.fuse, def = FRAG, isPlayer = false }) {
    let g = this.pool.pop();
    if (!g) {
      // reciclar la más antigua
      g = this.active.shift();
      if (!g) return null;
    }
    g.position.copy(origin);
    g.velocity.copy(velocity);
    g.fuse = fuse;
    g.thrower = thrower;
    g.def = def;
    g.resting = false;
    g.settleK = 0;
    g.bounceT = 0;
    g.moja = false;
    g.isPlayer = isPlayer;
    g.team = thrower?.team ?? null;
    g.spin.set(Math.random() * 14 - 7, Math.random() * 6 - 3, Math.random() * 14 - 7);
    g.mesh.position.copy(origin);
    g.mesh.visible = true;
    this.active.push(g);
    return g;
  }

  _detonate(g) {
    const p = g.position;
    const def = g.def || FRAG;
    if (this.combat?.explode) {
      this.combat.explode(p.clone(), { radius: def.blastRadius, maxDamage: def.maxDamage, attacker: g.thrower, weaponId: def.id || 'frag', innerRadius: def.innerRadius });
    } else if (this.bus) {
      this.bus.emit('explosion', { position: p.clone(), radius: def.blastRadius, attacker: g.thrower, weaponId: def.id || 'frag' });
    }
    g.mesh.visible = false;
  }

  update(dt) {
    if (dt <= 0) return;
    const col = this.engine.collision;
    for (let i = this.active.length - 1; i >= 0; i--) {
      const g = this.active[i];
      g.fuse -= dt;
      if (g.fuse <= 0) {
        this._detonate(g);
        this.active.splice(i, 1);
        this.pool.push(g);
        continue;
      }
      g.bounceT -= dt;
      const def = g.def || FRAG;
      const r = def.radius || 0.045;
      if (!g.resting) {
        const speed = g.velocity.length();
        const steps = Math.min(8, Math.max(1, Math.ceil((speed * dt) / 0.12)));
        const h = dt / steps;
        for (let s = 0; s < steps; s++) {
          const agua = col?.agua, moja = agua ? agua.hondo(g.position.x, g.position.y, g.position.z) > 0 : false;
          if (moja && !g.moja) this.bus?.emit('agua', { position: g.position.clone().setY(agua.cota), fuerza: Math.min(2.2, 0.5 + speed * 0.12) });
          g.moja = moja;
          g.velocity.y -= def.gravity * h * (moja ? 0.45 : 1);
          if (moja) g.velocity.multiplyScalar(1 / (1 + 4.5 * h)); // en el agua se frena y se va al fondo
          const dist = g.velocity.length() * h;
          if (dist < 1e-6) continue;
          _d.copy(g.velocity).normalize();
          const hit = col?.raycast ? col.raycast(g.position, _d, dist + r, { solid: true }) : null;
          if (hit) {
            const n = hit.normal;
            g.position.copy(hit.point).addScaledVector(n, r * 1.02);
            const vn = g.velocity.dot(n);
            _vt.copy(g.velocity).addScaledVector(n, -vn);
            const impact = -vn;
            g.velocity.copy(_vt).multiplyScalar(def.friction ?? 0.55).addScaledVector(n, impact * (def.restitution ?? 0.38));
            g.spin.multiplyScalar(0.6);
            if (impact > 1.2 && g.bounceT <= 0 && this.bus) {
              g.bounceT = 0.08;
              this.bus.emit('grenade:bounce', { position: g.position.clone(), speed: impact, surface: moja ? 'water' : hit.surface, thrower: g.thrower, isPlayer: g.isPlayer });
            }
            if (n.y > 0.6 && g.velocity.length() < 0.55) {
              g.velocity.set(0, 0, 0);
              g.resting = true;
              g.restN.copy(n);
              this._settleTarget(g);
              break;
            }
          } else {
            g.position.addScaledVector(g.velocity, h);
          }
        }
        // fuera del mapa
        if (g.position.y < -50) {
          g.fuse = 0;
        }
      }
      // giro visual
      const sp = g.resting ? 0 : 1;
      if (sp > 0) {
        const wl = g.spin.length();
        if (wl > 1e-3) {
          _axis.copy(g.spin).divideScalar(wl);
          _q.setFromAxisAngle(_axis, wl * dt);
          g.mesh.quaternion.premultiply(_q);
        }
      }
      g.mesh.position.copy(g.position);
      // posada: se tumba de lado (su eje largo en el plano del suelo) y baja hasta apoyar en su costado
      if (g.resting && this._halfW > 0) {
        g.settleK = Math.min(1, g.settleK + dt / 0.2);
        g.mesh.quaternion.rotateTowards(g.settleQ, dt * 9);
        g.mesh.position.addScaledVector(g.restN, -(r * 1.02 - this._halfW - 0.002) * g.settleK);
      }
    }
  }

  /** Orientación de reposo: la mínima rotación que deja el eje largo (Y local) paralelo al suelo. */
  _settleTarget(g) {
    _axis.set(0, 1, 0).applyQuaternion(g.mesh.quaternion);
    _vt.copy(_axis).addScaledVector(g.restN, -_axis.dot(g.restN));
    if (_vt.lengthSq() < 1e-6) _vt.set(1, 0, 0).addScaledVector(g.restN, -g.restN.x);
    _q.setFromUnitVectors(_axis, _vt.normalize());
    g.settleQ.copy(g.mesh.quaternion).premultiply(_q);
  }

  clear() {
    for (const g of this.active) {
      g.mesh.visible = false;
      this.pool.push(g);
    }
    this.active.length = 0;
  }

  dispose() {
    for (const off of this._offs) off();
    this.clear();
    for (const g of this.pool) g.mesh.removeFromParent();
    this.pool = [];
  }
}
