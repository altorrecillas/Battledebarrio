// Soldado animado en 3ª persona.
//  Con la base de capturas (public/assets/characters/movimiento.bdm, docs/assets/MOVIMIENTO.md) lo mueve entero el motor de
//  motion/ (motion matching + pies + capa de arma). Sin ella, el camino de clips de siempre, descrito aquí abajo:
//  - Capa inferior: locomoción por dirección (adelante/atrás/laterales) y velocidad (andar, trotar,
//    correr, esprintar), con reproducción ajustada a la velocidad real y fase sincronizada entre clips.
//  - Capa superior: postura de fusil (idle/andar/correr), recarga, lanzamiento de granada.
//  - Procedural encima: arma colocada en una pose de apuntado (hombro + dirección de mira),
//    IK de dos huesos para ambas manos, columna y cabeza siguen el pitch/yaw de apuntado,
//    retroceso y respuesta a impactos con muelles, giro de cadera al moverse agachado.
//  - Muertes por clip; hitboxes (cabeza/torso/brazos/piernas) desde los huesos.
import * as THREE from 'three/webgpu';
import { rotateBoneAxis, rotateBoneWorld, setBoneWorldQuaternion, solveTwoBone } from './ik.js';
import { WeaponVisual, weaponTemplate } from './WeaponVisuals.js';
import { applyAmbient } from './ambient.js';
import { cargaBase } from './motion/BaseMovimiento.js';
import { Motor } from './motion/Motor.js';
import { turno } from './motion/Locomotor.js';
import { Cargador3p } from './motion/Cargador3p.js';
import { EnMano3p } from './motion/EnMano3p.js';
import { aplanaHuesos } from './huesosPlanos.js';
import { HuesosAux } from './huesosAux.js';
import { CaraExpresion } from './caraExpresion.js';
import { tramadoPelo } from './pielMaterial.js';
import { CARGA } from '../../core/Carga.js';

// base de movimiento: ?mov=0 la apaga (clips antiguos), ?mov=<url> prueba otra
const MOV = (() => {
  try { const p = new URLSearchParams(globalThis.location?.search || '').get('mov'); return p === '0' ? null : p || `${import.meta.env.BASE_URL || '/'}assets/characters/movimiento.bdm`; } catch { return null; }
})();

const UP = new THREE.Vector3(0, 1, 0);
const _m = new THREE.Matrix4();
const _m2 = new THREE.Matrix4();
const _inv = new THREE.Matrix4();
const _v = new THREE.Vector3();
const _v2 = new THREE.Vector3();
const _v3 = new THREE.Vector3();
const _f = new THREE.Vector3();
const _r = new THREE.Vector3();
const _u = new THREE.Vector3();
const _q = new THREE.Quaternion();
const _q2 = new THREE.Quaternion();
const _s = new THREE.Vector3();
const _pos = new THREE.Vector3();
// pies en cuesta / cuerpo tendido
const MAX_FOOT_TILT = THREE.MathUtils.degToRad(30);
const MAX_BODY_TILT = THREE.MathUtils.degToRad(35);
const _qI = new THREE.Quaternion();
const _sfL = new THREE.Vector3();
const _sfR = new THREE.Vector3();
const _sfT = new THREE.Vector3();
const _sfH = new THREE.Vector3();
const _sfK = new THREE.Vector3();
const _sfF = new THREE.Vector3();
const _sfP = new THREE.Vector3();
const _sfN = new THREE.Vector3();
const _sfQ = new THREE.Quaternion();
const _sfQt = new THREE.Quaternion();
const _quat = new THREE.Quaternion();

const damp = THREE.MathUtils.damp;
const clamp = THREE.MathUtils.clamp;
const smooth = (e0, e1, x) => {
  const t = clamp((x - e0) / (e1 - e0), 0, 1);
  return t * t * (3 - 2 * t);
};
/** Peso de acción: por debajo de 0,004 → 0 exacto (el mixer no evalúa acciones con peso 0). */
function snapW(w, target = 0) {
  if (target === 0 && w < 0.004) return 0;
  if (target === 1 && w > 0.996) return 1;
  return w;
}
function wrapPi(a) {
  while (a > Math.PI) a -= Math.PI * 2;
  while (a < -Math.PI) a += Math.PI * 2;
  return a;
}

/**
 * Muelle críticamente amortiguado escalar. Integra en subpasos de ≤ 1/120 s: el LOD de animación
 * agrupa varios frames en un único dt grande y con un paso explícito de 0,1-0,3 s el muelle diverge
 * (w·dt > 2) → el arma salía disparada a 1e6-1e76 m. Además se limita x y v por seguridad.
 */
class Spring {
  constructor(freq = 14, limit = 6) { this.x = 0; this.v = 0; this.w = freq; this.limit = limit; }
  kick(dv) { this.v += dv; }
  update(dt) {
    if (!(dt > 0)) return;
    const n = Math.min(16, Math.ceil(dt * 120));
    const h = dt / n;
    const w = this.w;
    for (let i = 0; i < n; i++) {
      const a = -w * w * this.x - 2 * w * this.v;
      this.v += a * h;
      this.x += this.v * h;
    }
    if (!(Math.abs(this.x) <= this.limit)) this.x = Number.isFinite(this.x) ? Math.sign(this.x) * this.limit : 0;
    if (!(Math.abs(this.v) <= 400)) this.v = 0;
  }
}

// Clips de locomoción usados por la capa inferior
const LOCO_FWD = ['walk_fwd', 'run_fwd', 'jog', 'sprint'];

/** De la articulación de la rodilla a lo que toca el suelo al arrodillarse: con rodilleras, cinco centímetros más (se mira en la malla del equipo). */
const _rodillera = new WeakMap();
function grosorRodilla(inst) {
  const g = inst?.geos?.[0]?.gear, i = inst?.skeleton?.bones.findIndex((b) => b.name === 'calf_r') ?? -1;
  if (!g?.attributes?.position || i < 0) return 0.07;
  let r = _rodillera.get(g);
  if (r === undefined) {
    _v.setFromMatrixPosition(_m.copy(inst.skeleton.boneInverses[i]).invert());
    const A = g.attributes.position; let hay = false;
    for (let j = 0; j < A.count && !hay; j++) hay = Math.abs(A.getX(j) - _v.x) < 0.09 && Math.abs(A.getY(j) - _v.y) < 0.07 && A.getZ(j) - _v.z > 0.1;
    _rodillera.set(g, (r = hay ? 0.108 : 0.059));
  }
  return r;
}

export class SoldierAvatar {
  constructor({ engine, assets }) {
    this.engine = engine;
    this.assets = assets;
    this.root = new THREE.Group();
    this.root.name = 'soldier';
    this.weapon = null;
    this.phase = 0;
    this.time = 0;
    this.dead = false;
    this.aimWeight = 0;
    this.leftIK = 1;
    this.crouch = 0;
    this.air = 0;
    this.twist = 0;
    this.upperW = { idle: 1, walk_fwd: 0, run_fwd: 0, reload: 0, grenade: 0 };
    this.recoilBack = new Spring(22);
    this.recoilPitch = new Spring(18);
    this.flinchX = new Spring(10);
    this.flinchZ = new Spring(10);
    this.headJolt = new Spring(12);
    this.hitboxes = [];
    this._hbReady = false;
    this.visibleLod = 0;
    this._geoLod = 0;
    this.slopeW = 0;
    this._slopeN = new THREE.Vector3(0, 1, 0);
    this._pelvisSaved = new THREE.Vector3();
    this._pelvisMod = false;
    this._baseQ = null;
    this._tilted = false;
  }

  async build({ team, variant }) {
    const inst = await this.assets.instantiate(variant, team);
    this.inst = inst;
    this.model = inst.model;
    this.model.rotation.y = Math.PI; // el GLB mira a +Z; en el juego "adelante" es -Z
    this._baseQ = this.model.quaternion.clone();
    this.root.add(this.model);
    aplanaHuesos(this.model, inst.skeleton);
    const b = inst.bones;
    this.b = b;
    for (const n of ['pelvis', 'spine_01', 'spine_02', 'spine_03', 'neck_01', 'Head', 'upperarm_l', 'lowerarm_l', 'hand_l', 'upperarm_r', 'lowerarm_r', 'hand_r', 'thigh_l', 'calf_l', 'foot_l', 'thigh_r', 'calf_r', 'foot_r', 'middle_01_l', 'middle_01_r', 'clavicle_r', 'clavicle_l']) {
      if (!b[n]) throw new Error('hueso ausente: ' + n);
    }
    this._setupFace();
    const base = MOV && b.index_01_l && b.pinky_01_r ? await cargaBase(MOV) : null;
    if (base) {
      // manifest.agarres: el modelo trae las manos para las que se calcularon los agarres dedo a dedo de manosAgarre.js
      const mf = this.assets.manifest, finos = mf?.agarres ?? (typeof location !== 'undefined' && new URLSearchParams(location.search).get('agarres') === '1');
      const agarres = finos ? (await import('./manosAgarre.js').catch(() => null))?.AGARRES : null;
      this.motor = new Motor(this, base, { jig: mf?.jig, agarres });
      this.motor.loco.rodillera = grosorRodilla(this.inst);
    }
    else this.aux = new HuesosAux(b); // con los clips antiguos: sin el motor nadie mueve los huesos auxiliares
    this.cojeraPropia = !!this.motor; // el motor ya cojea con capturas de cojera (Impactos.js no añade la suya)
    this.mixer = new THREE.AnimationMixer(this.model);
    this._setupActions();
    this._buildHitboxes();
    if (!this.motor) this._calibrate();
    return this;
  }

  /**
   * Ojos y párpados (huesos opcionales del GLB, hijos de Head con la cabeza en el centro del globo). Ejes del
   * modelo expresados en el espacio local de cada hueso en reposo: +θ sobre X del modelo baja el párpado superior
   * (cierra) y mira abajo con el globo; Y del modelo gira la mirada a los lados.
   */
  _setupFace() {
    const b = this.b;
    if (!b.eyelid_up_l || !b.eyelid_up_r || !b.eyelid_lo_l || !b.eyelid_lo_r) { this._face = null; return; }
    this.cara = b.mandibula ? new CaraExpresion(b) : null; // con el esqueleto aún en reposo
    this.model.updateMatrixWorld(true);
    const qm = this.model.getWorldQuaternion(new THREE.Quaternion());
    const mk = (bone) => {
      if (!bone) return null;
      const inv = bone.getWorldQuaternion(new THREE.Quaternion()).invert();
      const ax = new THREE.Vector3(1, 0, 0).applyQuaternion(qm).applyQuaternion(inv).normalize();
      const ay = new THREE.Vector3(0, 1, 0).applyQuaternion(qm).applyQuaternion(inv).normalize();
      return { bone, rest: bone.quaternion.clone(), ax, ay };
    };
    this._face = {
      up: [mk(b.eyelid_up_l), mk(b.eyelid_up_r)],
      lo: [mk(b.eyelid_lo_l), mk(b.eyelid_lo_r)],
      eye: [mk(b.eye_l), mk(b.eye_r)].filter(Boolean),
      on: false,
      blinkT: 1 + Math.random() * 3, // segundos hasta el próximo parpadeo
      blink: -1, // fase del parpadeo en curso (s), -1 = ojos abiertos
      sacT: 0.3 + Math.random(), // próximo movimiento sacádico
      gx: 0, gy: 0, ex: 0, ey: 0, // mirada objetivo / actual (rad)
    };
  }

  /**
   * Parpadeo (cada 2-6 s, 0,22 s, a veces doble), micro-movimientos sacádicos y expresión. Solo LOD0 y de cerca.
   * s: estado de update(), para la expresión (apuntar, esfuerzo, dolor); gritos y golpes los ponen playGrenade() y hitReact().
   */
  _updateFace(dt, active, s = null) {
    const F = this._face;
    if (!F) return;
    if (active) tramadoPelo.value = this.engine?.preset?.traa ? 1 : 0; // las hebras reparten su recorte entre fotogramas si hay antialias temporal
    if (!active) {
      if (F.on && this.cara) { for (const g of F.eye) g.bone.quaternion.copy(g.rest); F.on = false; }
      if (F.on) {
        for (const g of [...F.up, ...F.lo, ...F.eye]) g.bone.quaternion.copy(g.rest);
        F.on = false;
      }
      return;
    }
    F.on = true;
    // parpadeo: cerrar 0,07 s, mantener 0,03 s, abrir 0,12 s
    F.blinkT -= dt;
    if (F.blink < 0 && F.blinkT <= 0) {
      F.blink = 0;
      F.blinkT = Math.random() < 0.15 ? 0.35 : 2 + Math.random() * 4;
    }
    let k = 0;
    if (F.blink >= 0) {
      F.blink += dt;
      const t = F.blink;
      k = t < 0.07 ? t / 0.07 : t < 0.1 ? 1 : t < 0.22 ? 1 - (t - 0.1) / 0.12 : 0;
      k = k * k * (3 - 2 * k);
      if (t >= 0.22) F.blink = -1;
    }
    if (this.blinkHold != null) k = this.blinkHold; // pruebas del laboratorio
    // mirada: saltos rápidos a un punto cercano al frente cada 0,4-2,5 s
    F.sacT -= dt;
    if (F.sacT <= 0) {
      F.sacT = 0.4 + Math.random() * 2.1;
      F.gx = (Math.random() - 0.5) * 0.22;
      F.gy = (Math.random() - 0.5) * 0.12;
    }
    const a = 1 - Math.exp(-dt * 35);
    F.ex += (F.gx - F.ex) * a;
    F.ey += (F.gy - F.ey) * a;
    for (const g of F.eye) {
      _q.setFromAxisAngle(g.ay, F.ex);
      _q2.setFromAxisAngle(g.ax, F.ey);
      g.bone.quaternion.copy(g.rest).multiply(_q).multiply(_q2);
    }
    if (this.cara) {
      const c = this.cara, v = s ? Math.hypot(s.velocity.x, s.velocity.z) : 0;
      this._gesto = Math.max(0, (this._gesto || 0) - dt);
      const g = this._gesto > 0 ? this._gestoN : null;
      c.setExpresion('dolor', g === 'dolor' ? 1 : (s?.cojera || 0) * 0.45);
      c.setExpresion('grito', g === 'grito' ? 0.8 : 0);
      c.setExpresion('apretar', g === 'apretar' ? 0.5 : s?.sprint ? 0.35 : 0);
      c.setExpresion('apuntar', !g && s?.aiming > 0.6 && v < 2.5 ? 1 : 0);
      c.update(dt, { correr: smooth(2.6, 5.5, v), cerrar: k });
      return;
    }
    // el párpado superior acompaña a la mirada vertical; al parpadear baja ~28° y el inferior sube ~5°
    const up = F.ey * 0.6 + k * 0.49;
    const lo = F.ey * 0.3 - k * 0.09;
    for (const g of F.up) g.bone.quaternion.copy(g.rest).multiply(_q.setFromAxisAngle(g.ax, up));
    for (const g of F.lo) g.bone.quaternion.copy(g.rest).multiply(_q.setFromAxisAngle(g.ax, lo));
  }

  _setupActions() {
    const C = this.assets.clips;
    this.lower = {};
    this.upper = {};
    this.full = {};
    const mk = (clip, loop = true) => {
      const a = this.mixer.clipAction(clip);
      a.setLoop(loop ? THREE.LoopRepeat : THREE.LoopOnce, Infinity);
      a.clampWhenFinished = !loop;
      a.enabled = true;
      a.setEffectiveWeight(0);
      a.play();
      return a;
    };
    if (this.motor) { // solo hacen falta las muertes (por si no hay muñeco articulado)
      for (const n of ['death_a', 'death_b', 'death_c', 'death_d']) if (C[n]) this.full[n] = mk(C[n].full, false);
      return;
    }
    for (const n of ['idle', 'walk_fwd', 'run_fwd', 'jog', 'sprint', 'strafe_l', 'strafe_r', 'walk_back', 'crouch_idle', 'crouch_fwd', 'jump_air']) {
      if (C[n]) this.lower[n] = mk(C[n].lower);
    }
    for (const n of ['idle', 'walk_fwd', 'run_fwd']) if (C[n]) this.upper[n] = mk(C[n].upper);
    for (const n of ['reload', 'grenade']) if (C[n]) this.upper[n] = mk(C[n].upper, false);
    for (const n of ['death_a', 'death_b', 'death_c', 'death_d']) if (C[n]) this.full[n] = mk(C[n].full, false);
    // locomoción: tiempo controlado a mano (fase sincronizada)
    this.locoMeta = {};
    for (const n of Object.keys(this.lower)) {
      const meta = C[n].meta || {};
      this.locoMeta[n] = { dur: C[n].full.duration, speed: meta.speed || 1, phase0: meta.phase0 || 0, dir: meta.dir || [0, 1], kind: meta.kind };
      if (meta.kind === 'loco') this.lower[n].timeScale = 0;
    }
    for (const n of ['walk_fwd', 'run_fwd']) if (this.upper[n]) this.upper[n].timeScale = 0;
    // clips laterales por dirección medida (los nombres de origen no son fiables)
    const sl = this.locoMeta.strafe_l;
    const sr = this.locoMeta.strafe_r;
    this.strafeRight = sl && sl.dir[0] > 0 ? 'strafe_l' : 'strafe_r';
    this.strafeLeft = this.strafeRight === 'strafe_l' ? 'strafe_r' : 'strafe_l';
    void sr;
    this.lower.idle.setEffectiveWeight(1);
    this.upper.idle.setEffectiveWeight(1);
  }

  /** Calibra la relación mano-arma con la pose de idle de fusil. */
  _calibrate() {
    const cache = this.assets._calib || (this.assets._calib = {});
    if (!cache.done) {
      for (const a of Object.values(this.lower)) a.setEffectiveWeight(0);
      for (const a of Object.values(this.upper)) a.setEffectiveWeight(0);
      this.lower.idle.setEffectiveWeight(1);
      this.upper.idle.setEffectiveWeight(1);
      this.lower.idle.time = 0.25;
      this.upper.idle.time = 0.25;
      this.mixer.update(0);
      this.model.updateMatrixWorld(true);
      _inv.copy(this.model.matrixWorld).invert();
      const ms = (bone, out) => out.setFromMatrixPosition(bone.matrixWorld).applyMatrix4(_inv);
      const hr = ms(this.b.hand_r, new THREE.Vector3());
      const hl = ms(this.b.hand_l, new THREE.Vector3());
      const mr = ms(this.b.middle_01_r, new THREE.Vector3());
      const ml = ms(this.b.middle_01_l, new THREE.Vector3());
      const grip = hr.clone().lerp(mr, 0.5);
      const palmL = hl.clone().lerp(ml, 0.5);
      // dirección del cañón: de la mano derecha hacia la izquierda, nivelada
      const fwd = palmL.clone().sub(grip).normalize();
      const up = new THREE.Vector3(0, 1, 0);
      up.addScaledVector(fwd, -up.dot(fwd)).normalize();
      const right = new THREE.Vector3().crossVectors(fwd, up).normalize();
      const W = new THREE.Matrix4().makeBasis(right, up, fwd.clone().negate()).setPosition(grip);
      const H = new THREE.Matrix4().multiplyMatrices(_inv, this.b.hand_r.matrixWorld);
      const L = new THREE.Matrix4().multiplyMatrices(_inv, this.b.hand_l.matrixWorld);
      cache.handOffset = new THREE.Matrix4().copy(H).invert().multiply(W); // arma respecto a la mano derecha
      cache.rightInWeapon = new THREE.Matrix4().copy(W).invert().multiply(H); // mano derecha en espacio arma
      cache.leftInWeapon = new THREE.Matrix4().copy(W).invert().multiply(L); // mano izquierda en espacio arma
      // palma izquierda en espacio local de la mano
      cache.palmL = new THREE.Vector3().copy(palmL).applyMatrix4(new THREE.Matrix4().copy(L).invert());
      cache.restLeftPalmInWeapon = palmL.clone().applyMatrix4(new THREE.Matrix4().copy(W).invert());
      cache.done = true;
    }
    this.calib = cache;
  }

  _buildHitboxes() {
    const S = (zone, r) => ({ type: 'sphere', center: new THREE.Vector3(), radius: r, zone });
    const Cp = (zone, r) => ({ type: 'capsule', a: new THREE.Vector3(), b: new THREE.Vector3(), radius: r, zone });
    this.hb = {
      head: S('head', 0.135),
      torso: Cp('torso', 0.2),
      armUL: Cp('arm', 0.065), armLL: Cp('arm', 0.055), armUR: Cp('arm', 0.065), armLR: Cp('arm', 0.055),
      legUL: Cp('leg', 0.095), legLL: Cp('leg', 0.075), legUR: Cp('leg', 0.095), legLR: Cp('leg', 0.075),
    };
    this.hitboxes = Object.values(this.hb);
    // centro de la cabeza en el espacio del hueso Head (pose de reposo)
    this.model.updateMatrixWorld(true);
    const head = this.b.Head;
    const hw = new THREE.Vector3().setFromMatrixPosition(head.matrixWorld);
    const hc = this.assets.manifest?.marks?.head_c;
    // centro de la cabeza: marca del manifiesto (Blender z-arriba → glTF y-arriba), 1 cm más baja para cubrir la
    // barbilla; la esfera de 13,5 cm va de la barbilla a lo alto del casco
    const center = hc
      ? this.model.localToWorld(new THREE.Vector3(hc[0], hc[2] - 0.01, -hc[1]))
      : hw.clone().add(new THREE.Vector3(0, 0.095, 0).applyQuaternion(this.model.getWorldQuaternion(new THREE.Quaternion())));
    this.headLocal = head.worldToLocal(center.clone());
  }

  async setWeapon(id) {
    if (this.weaponId === id && this.weapon) return;
    const tpl = await weaponTemplate(this.engine, id);
    if (this.weapon) this.weapon.dispose();
    this.weapon = new WeaponVisual(tpl, { scene: this.assets.engine?.scene });
    if (this.ambient !== undefined) applyAmbient(this.weapon.mats, this.ambient);
    this.weaponId = id;
    this.root.parent?.add(this.weapon.root);
    this.isPistol = tpl.def?.class === 'pistol';
    if (this.motor) {
      this.cargador?.dispose();
      this.cargador = new Cargador3p(this.weapon);
      this.enMano ||= new EnMano3p();
      this.root.parent?.add(this.enMano.root);
      this.motor.arma(id, tpl);
      return;
    }
    // mano izquierda: desplazar para que la palma caiga sobre el punto LeftHand del arma
    const c = this.calib;
    this.leftTarget = c.leftInWeapon.clone();
    const delta = tpl.leftHand.clone().sub(c.restLeftPalmInWeapon);
    if (tpl.def?.class === 'pistol') {
      // pistola: mano izquierda bajo la empuñadura
      delta.set(0.0, -0.06, 0.03).sub(c.restLeftPalmInWeapon).add(new THREE.Vector3(-0.02, 0, 0));
    }
    _m.makeTranslation(delta.x, delta.y, delta.z);
    this.leftTarget.premultiply(_m);
    this.isPistol = tpl.def?.class === 'pistol';
  }

  addedTo(parent) {
    parent.add(this.root);
    if (this.weapon) parent.add(this.weapon.root);
    if (this.enMano) parent.add(this.enMano.root);
  }

  removeFromScene() {
    this.cargador?.pon(0);
    this.cargador?.root?.removeFromParent();
    this.enMano?.pon(0);
    this.enMano?.root.removeFromParent();
    this.root.removeFromParent();
    this.weapon?.root.removeFromParent();
  }

  // ------------------------------------------------------------------ eventos
  fireKick(strength = 1) {
    if (this.motor) return this.motor.capa.dispara(strength);
    this.recoilBack.kick(0.9 * strength);
    this.recoilPitch.kick(1.6 * strength);
  }

  hitReact(dirWorld, amount = 20, zone = 'torso') {
    if (this.dead || !dirWorld) return;
    this._pon('dolor', 0.35 + Math.min(0.5, amount * 0.012));
    // dirección del impacto en espacio del personaje (x derecha, z adelante)
    const yaw = this.root.rotation.y;
    const fx = -Math.sin(yaw), fz = -Math.cos(yaw);
    const rx = Math.cos(yaw), rz = -Math.sin(yaw);
    const k = clamp(amount / 35, 0.3, 1.4);
    const along = dirWorld.x * fx + dirWorld.z * fz; // >0 empuja hacia delante
    const side = dirWorld.x * rx + dirWorld.z * rz;
    if (this.motor) return this.motor.capa.golpea(-along * 5 * k, -side * 5 * k, zone === 'head' ? 9 * k : 0, amount > 40 ? 0.38 : amount > 22 ? 0.16 : 0);
    this.flinchX.kick(-along * 5 * k);
    this.flinchZ.kick(side * 5 * k);
    if (zone === 'head') this.headJolt.kick(9 * k);
  }

  playReload(duration) {
    this._pon('apretar', duration * 0.8);
    if (this.motor) return this.motor.capa.recarga(duration, this.weapon?.tpl.def);
    if (!this.upper.reload) return;
    const a = this.upper.reload;
    a.reset();
    a.timeScale = a.getClip().duration / Math.max(0.5, duration);
    a.play();
    this._reloadT = duration;
  }

  playGrenade() {
    this._pon('grito', 0.9);
    if (this.motor) return this.motor.capa.granada();
    if (!this.upper.grenade) return;
    const a = this.upper.grenade;
    a.reset();
    a.timeScale = 1.35;
    a.play();
    this._grenadeT = a.getClip().duration / 1.35;
  }

  die(info = {}) {
    if (this.dead) return;
    this.dead = true;
    this.inst.body.frustumCulled = this.inst.gear.frustumCulled = false; // el cuerpo puede caer lejos de su raíz
    if (this.motor) this._mueveMotor();
    const names = Object.keys(this.full);
    let pick = names[Math.floor(Math.random() * names.length)];
    if (info.explosive && this.full.death_a) pick = 'death_a';
    else if (info.headshot && this.full.death_b) pick = 'death_b';
    this.deathAction = this.full[pick];
    this.deathAction.reset();
    this.deathAction.timeScale = info.explosive ? 1.25 : 1.1;
    this.deathAction.setEffectiveWeight(0);
    this.deathAction.play();
    this.deathT = 0;
  }

  /** El jugador se lleva el arma del cuerpo. Vuelve a tener una al reaparecer. */
  quitaArma() {
    this.sinArma = true;
    if (this.weapon) this.weapon.root.visible = false;
  }

  revive() {
    this.dead = false;
    if (this.sinArma) { this.sinArma = false; if (this.weapon) this.weapon.root.visible = this.root.visible; }
    this.inst.body.frustumCulled = this.inst.gear.frustumCulled = true;
    this.deathT = 0;
    this._gesto = 0;
    this.cara?.setExpresion('neutro');
    if (this._baseQ) this.model.quaternion.copy(this._baseQ);
    this._tilted = false;
    for (const a of Object.values(this.full)) { a.setEffectiveWeight(0); a.stop(); a.play(); }
    this.deathAction = null;
    if (this.motor) {
      this._muerte = null;
      this.motor.reinicia();
      return;
    }
    for (const a of Object.values(this.upper)) a.setEffectiveWeight(0);
    this.upper.idle.setEffectiveWeight(1);
    this.upperW = { idle: 1, walk_fwd: 0, run_fwd: 0, reload: 0, grenade: 0 };
    this._reloadT = 0;
    this._grenadeT = 0;
    this.aimWeight = 0;
    this.recoilBack.x = this.recoilBack.v = 0;
    this.recoilPitch.x = this.recoilPitch.v = 0;
    this.flinchX.x = this.flinchX.v = this.flinchZ.x = this.flinchZ.v = 0;
  }

  // ------------------------------------------------------------------ actualización
  /**
   * s: { position, yaw (cuerpo), aimYaw, aimPitch, velocity (mundo), onGround, crouch (bool),
   *      sprint (bool), aiming (0..1), reloading (bool) }
   */
  update(dt, s) {
    this.time += dt;
    if (this.motor) return this._updateMotor(dt, s);
    // la IK de cuesta movió la pelvis el frame anterior: devolverla antes de que el mixer escriba la pose
    if (this._pelvisMod) {
      this.b.pelvis.position.copy(this._pelvisSaved);
      this._pelvisMod = false;
    }
    this.root.position.copy(s.position);
    this.root.rotation.y = s.yaw;

    // velocidad local
    const yaw = s.yaw;
    const fx = -Math.sin(yaw), fz = -Math.cos(yaw);
    const rx = Math.cos(yaw), rz = -Math.sin(yaw);
    const vx = s.velocity.x * rx + s.velocity.z * rz; // derecha
    const vz = s.velocity.x * fx + s.velocity.z * fz; // adelante
    const speed = Math.hypot(vx, vz);

    this.crouch = damp(this.crouch, s.crouch ? 1 : 0, 10, dt);
    this.air = damp(this.air, s.onGround ? 0 : 1, s.onGround ? 14 : 6, dt);
    // velocidad de giro del cuerpo (rad/s, + = izquierda) para los pasos de giro en el sitio
    const dYaw = wrapPi(yaw - (this._yawPrev ?? yaw));
    this._yawPrev = yaw;
    this.turnRate = damp(this.turnRate || 0, dt > 1e-4 ? clamp(dYaw / dt, -10, 10) : 0, 10, dt);

    if (this.dead) {
      this._updateDeath(dt);
    } else {
      this._updateLower(dt, vx, vz, speed, s);
      this._updateUpper(dt, speed, s);
    }
    this.mixer.update(dt);
    const detail = this.detail ?? 2;
    if (this._face) this._updateFace(dt, !this.dead && detail > 0 && this._geoLod === 0 && (this._camDist ?? 0) < 12, s);
    if (!this.dead && detail > 0) {
      this._procedural(dt, s, vx, vz, speed);
      this.aux?.update();
      this.model.updateMatrixWorld(true);
    } else {
      if (this.dead || this._tilted) this._deathTilt(s);
      this.aux?.update();
      this.model.updateMatrixWorld(true);
      this._placeWeaponFromHand();
    }
    this._updateHitboxes();
  }

  // ------------------------------------------------------------------ motor de movimiento (motion/)
  /**
   * `root` sigue siendo el de la simulación (Bot.js lo mueve también entre actualizaciones); la raíz visible del motor, que
   * arranca y frena con inercia, va en la transformación de `model` respecto a él.
   */
  _updateMotor(dt, s) {
    const M = this.motor;
    this.root.position.copy(s.position);
    this.root.rotation.y = s.yaw;
    if (this.dead) return this._updateMuerte(dt, s);
    const detail = this.detail ?? 2, cd = this._camDist ?? 0;
    const lejos = detail === 0 || cd > 45 ? 2 : cd > 18 ? 1 : 0;
    const col = this.engine?.collision;
    if (!this._suelo && col?.groundHeight) this._suelo = (x, z) => col.groundHeight(x, z, this._sueloY + 0.55, 1.2);
    this._sueloY = s.position.y;
    // búsquedas en la base: un cupo por fotograma entre todos los soldados, para que nunca coincidan todas
    const fr = this.engine?.time?.frame ?? performance.now();
    if (turno.fr !== fr) { turno.fr = fr; turno.libre = 2; }
    M.update(dt, s, lejos === 0 && s.onGround ? this._suelo : null, lejos);
    this._raizVisible(M.x.x, M.x.y, M.x.z, M.x.yaw);
    if (this._face) this._updateFace(dt, detail > 0 && this._geoLod === 0 && cd < 12, s);
    this._matrices();
    this._armaMotor(M.armaP, M.armaQ, lejos);
    this._updateHitboxes();
  }

  /**
   * Matrices de mundo de los huesos que alguien lee antes de dibujar (impactos, manos, muñeco, tela). Los dedos y la cara no los
   * lee nadie: el dibujado rehace de todas formas las de todo el soldado.
   */
  _matrices() {
    this.root.updateWorldMatrix(true, false);
    let N = this._nodos;
    if (!N) {
      N = this._nodos = [];
      const mete = (o) => { if (o.isSkinnedMesh || /^(index|middle|ring|pinky|thumb)_/.test(o.name)) return; N.push(o); if (o.name !== 'Head') for (const h of o.children) mete(h); };
      mete(this.model);
    }
    for (let n = 0; n < N.length; n++) {
      const o = N[n], m = o.matrix.elements, w = o.matrixWorld.elements, P = o.parent.matrixWorld.elements, p = o.position, q = o.quaternion, s = o.scale;
      const x = q._x, y = q._y, z = q._z, u = q._w, x2 = x + x, y2 = y + y, z2 = z + z;
      const xx = x * x2, xy = x * y2, xz = x * z2, yy = y * y2, yz = y * z2, zz = z * z2, wx = u * x2, wy = u * y2, wz = u * z2;
      const a = m[0] = (1 - (yy + zz)) * s.x, b = m[1] = (xy + wz) * s.x, c = m[2] = (xz - wy) * s.x;
      const d = m[4] = (xy - wz) * s.y, e = m[5] = (1 - (xx + zz)) * s.y, f = m[6] = (yz + wx) * s.y;
      const g = m[8] = (xz + wy) * s.z, h = m[9] = (yz - wx) * s.z, i = m[10] = (1 - (xx + yy)) * s.z;
      const j = m[12] = p.x, k = m[13] = p.y, l = m[14] = p.z;
      m[3] = m[7] = m[11] = 0; m[15] = 1;
      const A = P[0], B = P[1], C = P[2], D = P[4], E = P[5], F = P[6], G = P[8], H = P[9], I = P[10];
      w[0] = A * a + D * b + G * c; w[1] = B * a + E * b + H * c; w[2] = C * a + F * b + I * c; w[3] = 0;
      w[4] = A * d + D * e + G * f; w[5] = B * d + E * e + H * f; w[6] = C * d + F * e + I * f; w[7] = 0;
      w[8] = A * g + D * h + G * i; w[9] = B * g + E * h + H * i; w[10] = C * g + F * h + I * i; w[11] = 0;
      w[12] = A * j + D * k + G * l + P[12]; w[13] = B * j + E * k + H * l + P[13]; w[14] = C * j + F * k + I * l + P[14]; w[15] = 1;
    }
  }

  /** Coloca `model` en la raíz visible (x, y, z, giro de mundo), esté donde esté `root`. */
  _raizVisible(x, y, z, yaw) {
    const R = this.root, a = R.rotation.y, c = Math.cos(a), n = Math.sin(a);
    const dx = x - R.position.x, dz = z - R.position.z;
    this.model.position.set(c * dx - n * dz, y - R.position.y, n * dx + c * dz);
    this.model.quaternion.setFromAxisAngle(UP, Math.PI + yaw - a);
    this._vis = this._vis || { x, y, z, yaw };
    this._vis.x = x; this._vis.y = y; this._vis.z = z; this._vis.yaw = yaw;
  }

  /**
   * Fotogramas sin animar (lejos o fuera de pantalla): la raíz sigue a la simulación y el cuerpo va con ella. El arma y lo
   * que lleva en la mano no cuelgan de la raíz sino de la escena, así que se les aplica el mismo desplazamiento; si no, se
   * quedan flotando detrás del soldado hasta la siguiente animación (3-8 fotogramas).
   */
  arrastra(pos, yaw) {
    const R = this.root;
    _m.copy(R.matrixWorld).invert();
    R.position.copy(pos);
    R.rotation.y = yaw;
    R.updateWorldMatrix(true, false);
    _m.premultiply(R.matrixWorld);
    const w = this.weapon?.root, c = this.cargador?.root, e = this.enMano?.root;
    if (w) { w.matrix.premultiply(_m); w.matrixWorld.copy(w.matrix); }
    if (c?.visible) { c.matrix.premultiply(_m); c.updateMatrixWorld(true); } // sus piezas tampoco se actualizan solas
    if (e?.visible) { e.matrix.premultiply(_m); e.matrixWorld.copy(e.matrix); }
  }

  /** Arma (y cargador suelto en las recargas) desde la raíz visible. */
  _armaMotor(p, q, lejos) {
    if (!this.weapon) return;
    const V = this._vis;
    _m2.makeRotationY(V.yaw).setPosition(V.x, V.y, V.z);
    if (this.root.parent) _m2.premultiply(this.root.parent.matrixWorld);
    _m.compose(_pos.set(p[0], p[1], p[2]), _quat.set(q[0], q[1], q[2], q[3]), _s.set(1, 1, 1)).premultiply(_m2);
    this.weapon.root.matrix.copy(_m);
    this.weapon.root.matrixWorld.copy(_m);
    if (!this.cargador) return;
    const M = this.motor, e = lejos > 1 ? 0 : M.capa.cargador;
    if (e === 1) _m.compose(_pos.fromArray(M.magP), _quat.fromArray(M.magQ), _s.set(1, 1, 1)).premultiply(_m2);
    this.cargador.ciclo(lejos > 1 ? null : M.capa.acc);
    this.cargador.pon(e, _m);
    const g = lejos > 1 || !this.weapon.root.visible ? 0 : M.capa.enMano, l = g === 2 ? 0 : 1;
    this.enMano.pon(g, l ? this.b.hand_r : this.b.hand_l, M.capa.manos[l]);
  }

  /** Muerte por clip (sin muñeco articulado): el clip entra desde la pose en la que estaba. */
  _mueveMotor() {
    this.cargador?.pon(0);
    this.enMano?.pon(0);
    this.motor.capa.cargador = this.motor.capa.enMano = 0;
    const o = [];
    for (const b of this.inst.skeleton.bones) o.push(b, b.quaternion.clone());
    let armaEnMano = null;
    if (this.weapon) armaEnMano = new THREE.Matrix4().copy(this.b.hand_r.matrixWorld).invert().multiply(this.weapon.root.matrixWorld);
    this._muerte = { o, pelvis: this.b.pelvis.position.clone(), armaEnMano, yaw: this.model.quaternion.clone(), p: this.model.position.clone() };
  }

  _updateMuerte(dt, s) {
    this.deathT += dt;
    const D = this._muerte;
    if (this.deathAction) this.deathAction.setEffectiveWeight(1);
    this.mixer.update(dt);
    const k = smooth(0, 0.28, this.deathT);
    if (D) {
      if (k < 1) {
        for (let i = 0; i < D.o.length; i += 2) D.o[i].quaternion.slerpQuaternions(D.o[i + 1], _q.copy(D.o[i].quaternion), k);
        this.b.pelvis.position.lerpVectors(D.pelvis, _v.copy(this.b.pelvis.position), k);
      }
      this._deathTilt(s);
      this.motor.correctores();
    }
    this.caraMuerta(dt);
    this.root.updateWorldMatrix(true, false);
    this.model.updateMatrixWorld(true);
    if (this.weapon && D?.armaEnMano) {
      _m.multiplyMatrices(this.b.hand_r.matrixWorld, D.armaEnMano);
      this.weapon.root.matrix.copy(_m);
      this.weapon.root.matrixWorld.copy(_m);
    }
    this._updateHitboxes();
  }

  /** Huesos auxiliares (giro y correctores) a partir de los principales; lo llama también el muñeco articulado. */
  correctores() { if (this.motor) this.motor.correctores(); else this.aux?.update(); }

  _pon(gesto, t) { this._gestoN = gesto; this._gesto = t; }

  /** Cara sin vida: la llama el muñeco articulado en cada fotograma, porque entonces nadie llama a update(). */
  caraMuerta(dt = 1 / 60) {
    if (!this.cara || this._geoLod || (this._camDist ?? 0) > 12) return;
    this.cara.setExpresion('neutro');
    this.cara.setExpresion('muerto', 1);
    this.cara.update(dt);
  }

  // ------------------------------------------------------------------ interpolación (animación a tasa reducida)
  /**
   * Guarda la pose recién calculada (B) y deja visible la anterior (A): los frames intermedios mezclan A→B, con un
   * paso de retraso (33-66 ms a 15-30 Hz). Bones y arma (relativa a la raíz). reset = empezar sin mezcla.
   */
  snapInterp(reset = false) {
    const bones = this.inst.skeleton.bones;
    const n = bones.length;
    let I = this._ip;
    if (!I || I.n !== n) {
      I = this._ip = { n, qa: new Float32Array(n * 4), qb: new Float32Array(n * 4), pa: new Float32Array(n * 3),
        pb: new Float32Array(n * 3), wa: new Float32Array(7), wb: new Float32Array(7), valid: false };
    }
    if (I.valid && !reset) { I.qa.set(I.qb); I.pa.set(I.pb); I.wa.set(I.wb); }
    for (let i = 0; i < n; i++) {
      bones[i].quaternion.toArray(I.qb, i * 4);
      bones[i].position.toArray(I.pb, i * 3);
    }
    if (this.motor && !this.dead) {
      const M = this.motor, V = this._vis;
      if (!I.va) { I.va = new Float64Array(4); I.vb = new Float64Array(4); I.cv = false; }
      I.va.set(I.vb);
      I.vb[0] = V.x; I.vb[1] = V.y; I.vb[2] = V.z; I.vb[3] = V.yaw;
      if (!I.cv || reset) { I.va.set(I.vb); I.cv = true; }
      for (let i = 0; i < 3; i++) I.wb[i] = M.armaP[i];
      for (let i = 0; i < 4; i++) I.wb[i + 3] = M.armaQ[i];
    } else if (this.weapon) {
      this.root.updateWorldMatrix(true, false);
      _m.copy(this.root.matrixWorld).invert().multiply(this.weapon.root.matrixWorld);
      _m.decompose(_pos, _quat, _s);
      _pos.toArray(I.wb, 0);
      _quat.toArray(I.wb, 3);
    }
    if (!I.valid || reset) { I.qa.set(I.qb); I.pa.set(I.pb); I.wa.set(I.wb); I.valid = true; }
    else this.interpolate(0);
  }

  /** Pose intermedia (alpha 0 = A, 1 = B): nlerp de cuaterniones, lerp de posiciones; recoloca el arma. */
  interpolate(alpha) {
    const I = this._ip;
    if (!I?.valid) return;
    const bones = this.inst.skeleton.bones;
    const qa = I.qa, qb = I.qb, pa = I.pa, pb = I.pb;
    const a1 = 1 - alpha, mot = this.motor && !this.dead && I.cv;
    for (let i = 0; i < I.n; i++) {
      const j = i * 4;
      const sg = qa[j] * qb[j] + qa[j + 1] * qb[j + 1] + qa[j + 2] * qb[j + 2] + qa[j + 3] * qb[j + 3] < 0 ? -alpha : alpha;
      const x = qa[j] * a1 + qb[j] * sg, y = qa[j + 1] * a1 + qb[j + 1] * sg;
      const z = qa[j + 2] * a1 + qb[j + 2] * sg, w = qa[j + 3] * a1 + qb[j + 3] * sg;
      const l = 1 / (Math.sqrt(x * x + y * y + z * z + w * w) || 1), q = bones[i].quaternion;
      if (mot) { q._x = x * l; q._y = y * l; q._z = z * l; q._w = w * l; } else q.set(x * l, y * l, z * l, w * l);
      const k = i * 3;
      bones[i].position.set(pa[k] * a1 + pb[k] * alpha, pa[k + 1] * a1 + pb[k + 1] * alpha, pa[k + 2] * a1 + pb[k + 2] * alpha);
    }
    if (mot) {
      const A = I.va, B = I.vb;
      this._raizVisible(A[0] * a1 + B[0] * alpha, A[1] * a1 + B[1] * alpha, A[2] * a1 + B[2] * alpha, A[3] + wrapPi(B[3] - A[3]) * alpha);
    }
    if (mot) this._matrices();
    else { this.root.updateWorldMatrix(true, false); this.model.updateMatrixWorld(true); }
    if (mot && this.weapon) {
      const wa = I.wa, wb = I.wb;
      _pos.set(wa[0] * a1 + wb[0] * alpha, wa[1] * a1 + wb[1] * alpha, wa[2] * a1 + wb[2] * alpha);
      _quat.fromArray(wa, 3).slerp(_q.fromArray(wb, 3), alpha);
      this._armaMotor([_pos.x, _pos.y, _pos.z], [_quat.x, _quat.y, _quat.z, _quat.w], 1);
      return;
    }
    if (this.weapon) {
      const wa = I.wa, wb = I.wb;
      _pos.set(wa[0] * a1 + wb[0] * alpha, wa[1] * a1 + wb[1] * alpha, wa[2] * a1 + wb[2] * alpha);
      _quat.fromArray(wa, 3).slerp(_q.fromArray(wb, 3), alpha);
      _m.compose(_pos, _quat, _s.set(1, 1, 1));
      this.weapon.root.matrix.multiplyMatrices(this.root.matrixWorld, _m);
      this.weapon.root.matrixWorld.copy(this.weapon.root.matrix);
    }
  }

  _updateDeath(dt) {
    this.deathT += dt;
    const k = smooth(0, 0.18, this.deathT);
    for (const a of Object.values(this.lower)) a.setEffectiveWeight(snapW(a.getEffectiveWeight() * (1 - k)));
    for (const a of Object.values(this.upper)) a.setEffectiveWeight(snapW(a.getEffectiveWeight() * (1 - k)));
    if (this.deathAction) this.deathAction.setEffectiveWeight(k);
    this.aimWeight = 0;
  }

  _updateLower(dt, vx, vz, speed, s) {
    const L = this.lower;
    const M = this.locoMeta;
    const w = {};
    for (const n of Object.keys(L)) w[n] = 0;
    const move = smooth(0.12, 0.7, speed);
    const crouch = this.crouch;
    const air = this.air;
    // dirección (0 = adelante)
    const ang = Math.atan2(vx, vz);
    let cf = Math.cos(ang), sf = Math.sin(ang);
    let wF = Math.max(0, cf) ** 2, wB = Math.max(0, -cf) ** 2, wR = Math.max(0, sf) ** 2, wL = Math.max(0, -sf) ** 2;
    const tot = wF + wB + wR + wL || 1;
    wF /= tot; wB /= tot; wR /= tot; wL /= tot;
    // reparto de los clips hacia delante por velocidad
    const fwdW = {};
    const fs = [['walk_fwd', M.walk_fwd?.speed || 1.1], ['run_fwd', M.run_fwd?.speed || 2.9], ['jog', M.jog?.speed || 4.6], ['sprint', M.sprint?.speed || 6.8]].filter(([n]) => L[n]);
    if (speed <= fs[0][1]) fwdW[fs[0][0]] = 1;
    else if (speed >= fs[fs.length - 1][1]) fwdW[fs[fs.length - 1][0]] = 1;
    else {
      for (let i = 0; i < fs.length - 1; i++) {
        if (speed >= fs[i][1] && speed <= fs[i + 1][1]) {
          const t = (speed - fs[i][1]) / (fs[i + 1][1] - fs[i][1]);
          fwdW[fs[i][0]] = 1 - t;
          fwdW[fs[i + 1][0]] = t;
        }
      }
    }
    const stand = (1 - crouch) * (1 - air);
    // agachado: un solo clip de avance con giro de cadera (y hacia atrás en reversa)
    let twistTarget = 0;
    let crouchRev = false;
    if (crouch > 0.01) {
      const back = cf < -0.2;
      crouchRev = back;
      const a2 = back ? wrapPi(ang - Math.PI) : ang;
      twistTarget = clamp(a2, -1.2, 1.2) * move;
      w.crouch_idle = crouch * (1 - air) * (1 - move);
      w.crouch_fwd = crouch * (1 - air) * move;
    }
    // carrera lateral: desde ~2,5 m/s las piernas corren hacia donde se mueve el cuerpo (cadera girada hasta 60°)
    // y el tronco sigue apuntando; sustituye al paso lateral acelerado (×2,3), que patinaba
    let twistStand = 0;
    let wF2 = wF, wB2 = wB, wR2 = wR, wL2 = wL;
    const fast = stand * smooth(1.9, 2.8, speed);
    if (fast > 1e-3 && wR + wL > 1e-3) {
      const back = cf < -0.2;
      twistStand = clamp(back ? wrapPi(ang - Math.PI) : ang, -1.05, 1.05) * fast;
      const lat = (wR + wL) * fast;
      wR2 = wR * (1 - fast);
      wL2 = wL * (1 - fast);
      if (back && L.walk_back) wB2 = wB + lat; else wF2 = wF + lat;
    }
    this.twist = damp(this.twist, twistTarget * crouch + twistStand, 8, dt);
    w.idle = stand * (1 - move);
    for (const [n, k] of Object.entries(fwdW)) w[n] = (w[n] || 0) + stand * move * wF2 * k;
    if (L.walk_back) w.walk_back = stand * move * wB2;
    w[this.strafeRight] = (w[this.strafeRight] || 0) + stand * move * wR2;
    w[this.strafeLeft] = (w[this.strafeLeft] || 0) + stand * move * wL2;
    // giro en el sitio: pasos laterales cortos mientras el cuerpo gira parado
    const tr = this.turnRate || 0;
    const turn = stand * (1 - move) * smooth(0.9, 2.6, Math.abs(tr)) * 0.85;
    if (turn > 1e-3) {
      const n = tr > 0 ? this.strafeLeft : this.strafeRight;
      w[n] = (w[n] || 0) + turn;
      w.idle *= 1 - turn;
    }
    if (L.jump_air) w.jump_air = air;

    // fase común: ciclos por segundo ponderados por peso
    let freq = 0, wsum = 0;
    const ts = {};
    for (const n of Object.keys(w)) {
      const m = M[n];
      if (!m || m.kind !== 'loco' || w[n] < 1e-3) continue;
      const maxTs = n.startsWith('strafe') || n === 'walk_back' ? 2.3 : n === 'crouch_fwd' ? 2.4 : 1.8;
      const sp = n.startsWith('strafe') ? Math.max(speed, Math.abs(tr) * 0.35) : speed; // pasos de giro
      const t = clamp(sp / Math.max(0.1, m.speed), 0.55, maxTs);
      ts[n] = t;
      freq += w[n] * t / m.dur;
      wsum += w[n];
    }
    if (wsum > 0) this.phase = (this.phase + (freq / wsum) * dt) % 1;
    for (const n of Object.keys(L)) {
      const a = L[n];
      const m = M[n];
      const target = w[n] || 0;
      const cur = a.getEffectiveWeight();
      a.setEffectiveWeight(snapW(damp(cur, target, 12, dt), target));
      if (m && m.kind === 'loco') {
        let ph = (this.phase + m.phase0) % 1;
        if (n === 'crouch_fwd' && crouchRev) ph = 1 - ph;
        a.time = ph * m.dur;
      }
    }
  }

  _updateUpper(dt, speed, s) {
    const U = this.upper;
    const M = this.locoMeta;
    const reloading = this._reloadT > 0;
    const throwing = this._grenadeT > 0;
    if (reloading) this._reloadT -= dt;
    if (throwing) this._grenadeT -= dt;
    const aim = s.aiming ?? 0;
    const action = throwing ? 'grenade' : reloading ? 'reload' : null;
    const relaxed = (1 - aim) * (1 - this.crouch);
    const t = {};
    t.reload = action === 'reload' ? 1 : 0;
    t.grenade = action === 'grenade' ? 1 : 0;
    const rest = 1 - t.reload - t.grenade;
    const mv = smooth(0.4, 2.0, speed) * relaxed;
    const run = smooth(2.2, 3.5, speed);
    t.walk_fwd = rest * mv * (1 - run);
    t.run_fwd = rest * mv * run;
    t.idle = rest * (1 - mv);
    for (const n of Object.keys(U)) {
      const a = U[n];
      a.setEffectiveWeight(snapW(damp(a.getEffectiveWeight(), t[n] || 0, 10, dt), t[n] || 0));
      if (M[n] && M[n].kind === 'loco') a.time = ((this.phase + M[n].phase0) % 1) * M[n].dur;
    }
    // apuntado procedural (se desactiva al recargar / lanzar)
    const aimTarget = action ? 0 : Math.max(aim, s.sprint ? 0 : 0.35);
    this.aimWeight = damp(this.aimWeight, aimTarget, action ? 14 : 9, dt);
    this.leftIK = damp(this.leftIK, action ? 0 : 1, action ? 16 : 8, dt);
  }

  _placeWeaponFromHand() {
    if (!this.weapon) return;
    _m.multiplyMatrices(this.b.hand_r.matrixWorld, this.calib.handOffset);
    this.weapon.root.matrix.copy(_m);
    this.weapon.root.matrixWorld.copy(_m);
  }

  _procedural(dt, s, vx, vz, speed) {
    const b = this.b;
    const yaw = s.yaw;
    // Nota de rendimiento: las rotaciones no actualizan el subárbol (false); las lecturas de mundo usan
    // getWorldPosition/Quaternion (actualizan los ancestros) o updateWorldMatrix(true, false) explícito.
    // ---- giro de cadera (agachado en movimiento)
    if (Math.abs(this.twist) > 1e-3) {
      rotateBoneAxis(b.pelvis, UP, -this.twist, false);
      rotateBoneAxis(b.spine_01, UP, this.twist, false);
    }
    // ---- pies en cuesta
    this._slopeFeet(dt, s);
    // ---- muelles
    for (const sp of [this.recoilBack, this.recoilPitch, this.flinchX, this.flinchZ, this.headJolt]) sp.update(dt);
    // ---- columna: yaw relativo y pitch de apuntado
    const relYaw = clamp(wrapPi(s.aimYaw - yaw), -1.3, 1.3);
    const pitch = clamp(s.aimPitch, -1.2, 1.2);
    _r.set(Math.cos(s.aimYaw), 0, -Math.sin(s.aimYaw)); // derecha de la mira
    const spines = [b.spine_01, b.spine_02, b.spine_03];
    const yawK = [0.3, 0.3, 0.4];
    const pitchK = [0.18, 0.2, 0.22];
    const flX = this.flinchX.x * 0.07;
    const flZ = this.flinchZ.x * 0.07;
    _f.set(-Math.sin(yaw), 0, -Math.cos(yaw));
    for (let i = 0; i < 3; i++) {
      // una sola rotación combinada por hueso (yaw · pitch · inclinación lateral)
      _q.setFromAxisAngle(UP, relYaw * yawK[i]);
      _q2.setFromAxisAngle(_r, pitch * pitchK[i] * (0.4 + 0.6 * this.aimWeight) + flX * 0.33 + this.recoilPitch.x * 0.012);
      _q.premultiply(_q2);
      if (Math.abs(flZ) > 1e-4) _q.premultiply(_q2.setFromAxisAngle(_f, -flZ * 0.33));
      rotateBoneWorld(spines[i], _q, false);
    }
    // ---- arma
    if (this.weapon) {
      // a) colocada por la mano derecha (clip)
      b.hand_r.updateWorldMatrix(true, false);
      _m.multiplyMatrices(b.hand_r.matrixWorld, this.calib.handOffset);
      _m.decompose(_pos, _quat, _s);
      // b) pose de apuntado
      if (this.aimWeight > 0.001) {
        const aimYaw = s.aimYaw;
        const cp = Math.cos(pitch);
        _f.set(-Math.sin(aimYaw) * cp, Math.sin(pitch), -Math.cos(aimYaw) * cp).normalize();
        _r.crossVectors(_f, UP).normalize();
        _u.crossVectors(_r, _f).normalize();
        const sh = _v.setFromMatrixPosition(b.upperarm_r.matrixWorld);
        const pistol = this.isPistol;
        const fwdD = pistol ? 0.42 : 0.2;
        const upD = pistol ? 0.04 : -0.055;
        const rD = pistol ? -0.16 : -0.035;
        _v2.copy(sh).addScaledVector(_f, fwdD).addScaledVector(_u, upD).addScaledVector(_r, rD);
        // retroceso
        _v2.addScaledVector(_f, -0.045 * this.recoilBack.x);
        _m2.makeBasis(_r, _u, _v3.copy(_f).negate());
        _q.setFromRotationMatrix(_m2);
        _q2.setFromAxisAngle(_r, 0.06 * this.recoilPitch.x);
        _q.premultiply(_q2);
        const k = this.aimWeight;
        _pos.lerp(_v2, k);
        _quat.slerp(_q, k);
      }
      _m.compose(_pos, _quat, _s.set(1, 1, 1));
      this.weapon.root.matrix.copy(_m);
      this.weapon.root.matrixWorld.copy(_m);
      // ---- IK manos
      if (this.aimWeight > 0.01) {
        _m2.multiplyMatrices(_m, this.calib.rightInWeapon);
        _v.setFromMatrixPosition(_m2);
        _v3.setFromMatrixPosition(b.lowerarm_r.matrixWorld).addScaledVector(UP, -0.3).addScaledVector(_r, 0.25);
        solveTwoBone(b.upperarm_r, b.lowerarm_r, b.hand_r, _v, _v3, this.aimWeight);
        _m2.decompose(_v, _q, _s);
        if (this.aimWeight > 0.5) setBoneWorldQuaternion(b.hand_r, _q, false);
      }
      if (this.leftIK > 0.01 && this.leftTarget) {
        _m2.multiplyMatrices(_m, this.leftTarget);
        _v.setFromMatrixPosition(_m2);
        b.lowerarm_l.updateWorldMatrix(true, false);
        _v3.setFromMatrixPosition(b.lowerarm_l.matrixWorld).addScaledVector(UP, -0.35).addScaledVector(_r, -0.2);
        solveTwoBone(b.upperarm_l, b.lowerarm_l, b.hand_l, _v, _v3, this.leftIK);
        if (this.leftIK > 0.5) {
          _m2.decompose(_v, _q, _s);
          setBoneWorldQuaternion(b.hand_l, _q, false);
        }
      }
    }
    // ---- cabeza: completa el pitch y mira al frente
    const headPitch = pitch * 0.35 + this.headJolt.x * 0.05;
    _r.set(Math.cos(s.aimYaw), 0, -Math.sin(s.aimYaw));
    rotateBoneAxis(b.neck_01, _r, headPitch * 0.4, false);
    rotateBoneAxis(b.Head, _r, headPitch * 0.6, false);
  }

  /**
   * Pies en cuesta (detail ≥ 1; sin rayos, basta el plano de s.groundNormal). El suelo bajo cada pie, respecto a la
   * raíz (a ras del suelo bajo el centro del cuerpo), está a dy = -(n.x·dx + n.z·dz) / n.y. La pelvis baja el menor
   * de los dos dy y el otro pie sube con la IK de dos huesos (muslo-gemelo-pie, rodilla en su plano o al frente).
   * El pie en el aire recibe el mismo desplazamiento, así que la zancada no cambia. Los pies se inclinan con la
   * pendiente (tope 30°). En llano (n.y ≥ 0,998) no se toca nada; al entrar o salir de una cuesta se funde en ~0,3 s.
   */
  _slopeFeet(dt, s) {
    const n = s.groundNormal;
    const on = !!(s.onGround && n && n.y < 0.998 && n.y > 0.2);
    if (on) this._slopeN.copy(n);
    this.slopeW = damp(this.slopeW, on ? 1 : 0, 10, dt);
    if (this.slopeW < 0.005) {
      this.slopeW = 0;
      return;
    }
    const k = this.slopeW;
    const N = this._slopeN;
    const b = this.b;
    const R = this.root.position;
    b.foot_l.getWorldPosition(_sfL);
    b.foot_r.getWorldPosition(_sfR);
    const gL = (-(N.x * (_sfL.x - R.x) + N.z * (_sfL.z - R.z)) / N.y) * k;
    const gR = (-(N.x * (_sfR.x - R.x) + N.z * (_sfR.z - R.z)) / N.y) * k;
    const drop = Math.min(gL, gR, 0);
    if (drop < -1e-4) {
      this._pelvisSaved.copy(b.pelvis.position);
      this._pelvisMod = true;
      b.pelvis.getWorldPosition(_sfT);
      _sfT.y += drop;
      b.pelvis.parent.worldToLocal(_sfT); // getWorldPosition ya actualizó la cadena de padres
      b.pelvis.position.copy(_sfT);
    }
    // giro de llano a la pendiente para las plantas (tope 30°)
    _sfN.copy(N);
    if (Math.acos(clamp(N.y, -1, 1)) > MAX_FOOT_TILT) {
      const h = Math.hypot(N.x, N.z) || 1;
      _sfN.set((N.x / h) * Math.sin(MAX_FOOT_TILT), Math.cos(MAX_FOOT_TILT), (N.z / h) * Math.sin(MAX_FOOT_TILT));
    }
    _sfQt.setFromUnitVectors(UP, _sfN);
    if (k < 1) _sfQt.slerp(_qI, 1 - k);
    for (let i = 0; i < 2; i++) {
      const th = i ? b.thigh_r : b.thigh_l;
      const ca = i ? b.calf_r : b.calf_l;
      const ft = i ? b.foot_r : b.foot_l;
      const g = i ? gR : gL;
      ft.getWorldQuaternion(_sfQ); // orientación de la animación, antes de mover la pierna
      if (g - drop > 1e-4) {
        _sfT.copy(i ? _sfR : _sfL);
        _sfT.y += g; // donde lo pone la animación + el suelo bajo el pie
        th.getWorldPosition(_sfH);
        ca.getWorldPosition(_sfK);
        ft.getWorldPosition(_sfF);
        // polo: el plano de la rodilla de la animación; con la pierna recta, al frente del cuerpo
        _sfP.addVectors(_sfH, _sfF).multiplyScalar(0.5);
        _sfP.subVectors(_sfK, _sfP);
        if (_sfP.lengthSq() < 4e-4) _sfP.set(-Math.sin(s.yaw), 0, -Math.cos(s.yaw));
        else _sfP.normalize();
        _sfP.multiplyScalar(0.5).add(_sfK);
        solveTwoBone(th, ca, ft, _sfT, _sfP, 1);
      }
      setBoneWorldQuaternion(ft, _sfQ.premultiply(_sfQt), false);
    }
  }

  /** Cuerpo tendido: al morir en cuesta se inclina con la normal del suelo (tope 35°) para no quedar flotando. */
  _deathTilt(s) {
    const n = s.groundNormal;
    const k = this.dead ? smooth(0.15, 0.8, this.deathT) : 0;
    if (!this._baseQ) return;
    if (!n || n.y >= 0.998 || k <= 0) {
      if (this._tilted) {
        this.model.quaternion.copy(this._muerte?.yaw || this._baseQ);
        this._tilted = false;
      }
      return;
    }
    _sfN.copy(n).applyAxisAngle(UP, -this.root.rotation.y); // a espacio de la raíz (sin el yaw)
    if (Math.acos(clamp(_sfN.y, -1, 1)) > MAX_BODY_TILT) {
      const h = Math.hypot(_sfN.x, _sfN.z) || 1;
      _sfN.set((_sfN.x / h) * Math.sin(MAX_BODY_TILT), Math.cos(MAX_BODY_TILT), (_sfN.z / h) * Math.sin(MAX_BODY_TILT));
    }
    _sfQt.setFromUnitVectors(UP, _sfN);
    if (k < 1) _sfQt.slerp(_qI, 1 - k);
    this.model.quaternion.copy(_sfQt).multiply(this._muerte?.yaw || this._baseQ);
    this._tilted = true;
  }

  _updateHitboxes() {
    const b = this.b;
    const P = (bone, out) => out.setFromMatrixPosition(bone.matrixWorld);
    const hb = this.hb;
    hb.head.center.copy(this.headLocal).applyMatrix4(b.Head.matrixWorld);
    P(b.pelvis, hb.torso.a).y += this.dead ? 0 : 0.1;
    P(b.spine_03, hb.torso.b);
    P(b.neck_01, _v);
    hb.torso.b.lerp(_v, 0.45);
    if (this.dead) hb.torso.a.lerp(hb.torso.b, 0.2);
    P(b.upperarm_l, hb.armUL.a); P(b.lowerarm_l, hb.armUL.b);
    hb.armLL.a.copy(hb.armUL.b); P(b.hand_l, hb.armLL.b);
    P(b.upperarm_r, hb.armUR.a); P(b.lowerarm_r, hb.armUR.b);
    hb.armLR.a.copy(hb.armUR.b); P(b.hand_r, hb.armLR.b);
    P(b.thigh_l, hb.legUL.a); P(b.calf_l, hb.legUL.b);
    hb.legLL.a.copy(hb.legUL.b); P(b.foot_l, hb.legLL.b);
    P(b.thigh_r, hb.legUR.a); P(b.calf_r, hb.legUR.b);
    hb.legLR.a.copy(hb.legUR.b); P(b.foot_r, hb.legLR.b);
    // entrepierna: acortar el inicio del muslo para no solapar con el torso
    hb.legUL.a.lerp(hb.legUL.b, 0.15);
    hb.legUR.a.lerp(hb.legUR.b, 0.15);
  }

  headPosition(out) {
    return out.copy(this.hb.head.center);
  }

  /** Boca del cañón en el mundo (con comprobación: si algo va mal, delante de la cabeza). */
  muzzleWorld(out) {
    if (this.weapon) {
      out.copy(this.weapon.tpl.muzzle).applyMatrix4(this.weapon.root.matrixWorld);
      if (Number.isFinite(out.x + out.y + out.z) && out.distanceToSquared(this.root.position) < 9) return out;
    }
    const yaw = this.root.rotation.y;
    return out.copy(this.hb.head.center).add(_v.set(-Math.sin(yaw) * 0.6, -0.18, -Math.cos(yaw) * 0.6));
  }

  /** LOD por distancia a la cámara: arma (3 niveles) y sombras (las cascadas multiplican los triángulos). */
  setLod(level, camDist) {
    this.visibleLod = level;
    this._camDist = camDist;
    // mallas diezmadas a distancia (la mira ya divide camDist): LOD1 (~13k tris) desde 13 m, LOD2 (~3k) desde 42 m; histéresis de 2-5 m
    const g = this.inst.geos;
    if (g && g.length > 1) {
      const cur = this._geoLod;
      let want = camDist > (cur >= 1 ? 11 : 13) ? 1 : 0;
      if (want === 1 && g.length > 2 && camDist > (cur >= 2 ? 37 : 42)) want = 2;
      if (want !== this._geoLod) {
        this._geoLod = want;
        this.inst.body.geometry = g[want].body;
        this.inst.gear.geometry = g[want].gear;
      }
    }
    if (this.weapon) {
      this.weapon.setLod(camDist < 8 ? 0 : camDist < 25 ? 1 : 2);
      this.weapon.setShadow(camDist < CARGA.sombraArma);
    }
    this.inst.body.castShadow = camDist < CARGA.sombraCuerpo;
    this.inst.gear.castShadow = camDist < CARGA.sombraEquipo;
  }

  setVisible(v) {
    this.root.visible = v;
    if (!v) { this.cargador?.pon(0); this.enMano?.pon(0); }
    if (this.weapon) this.weapon.root.visible = v && !this.sinArma;
  }

  /** Luz ambiente del sitio (factor de la sonda del lightmap, 1 = calle abierta): escala el IBL del soldado y su arma. */
  setAmbient(k) {
    this.ambient = k;
    if (this.inst?.mats) applyAmbient(this.inst.mats, k);
    if (this.weapon?.mats) applyAmbient(this.weapon.mats, k);
  }

  dispose() {
    this.removeFromScene();
    this.mixer.stopAllAction();
    this.mixer.uncacheRoot(this.model);
    // cada malla tiene su esqueleto, con dos texturas de huesos (la actual y la del fotograma anterior)
    this.model.traverse((o) => { if (o.isSkinnedMesh) o.skeleton.dispose(); });
    for (const m of this.inst?.mats || []) m.dispose();
    this.cargador?.dispose();
    this.weapon?.dispose();
  }
}
