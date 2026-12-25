// Viewmodel en 1ª persona: rig colgado de engine.vmCamera (espacio local: −Z adelante, +Y arriba).
// Mezcla de poses (cadera / ADS / esprint / agachado / deslizar / inspección / pared) + capas procedurales
// con muelles (inercia al girar, balanceo al andar sincronizado con la velocidad, respiración, retroceso,
// saltos y aterrizajes) + animaciones procedurales por claves (recarga, corredera, cerrojo, desenfundar,
// cuchillo, granada). El ADS alinea el nodo "ADS" del arma con el ojo (origen de la cámara) y las
// rotaciones en ADS pivotan sobre ese punto para que la mira no se descoloque.
import * as THREE from 'three/webgpu';
import { DEG, Spring, damp, lerp, clamp, track, track3, spline3, smooth01, easeOutBack, easeInCubic, easeOutCubic, wobble } from './anim.js';
import { buildKnife, buildGrenadeMesh, buildArms, aimForearms, loadGearModel } from './WeaponModels.js';
import { KNIFE, FRAG } from './WeaponDefs.js';

const _e = new THREE.Euler(0, 0, 0, 'YXZ');
const _q = new THREE.Quaternion();
const _v = new THREE.Vector3();
const _v2 = new THREE.Vector3();
const _piv = new THREE.Vector3();
const _zAxis = new THREE.Vector3(0, 0, 1);
const _a1 = new THREE.Vector3();
const _a2 = new THREE.Vector3();
const _a3 = new THREE.Vector3();
const _qa = new THREE.Quaternion();
const _qb = new THREE.Quaternion();
const _qi = new THREE.Quaternion();
const _pb = new THREE.Vector3();
const O = { x: 0, y: 0, z: 0 };
const O2 = { x: 0, y: 0, z: 0 };
const O3 = { x: 0, y: 0, z: 0 };
const _m4 = new THREE.Matrix4();
// Codos fijos en el espacio del viewmodel (cámara): el antebrazo siempre llega desde el hombro aunque la
// muñeca gire (tajo de cuchillo, lanzamiento de granada).
const KNIFE_ELBOW = new THREE.Vector3(0.3, -0.42, 0.12);
const NADE_ELBOW = new THREE.Vector3(-0.3, -0.4, 0.12);
const _g = new THREE.Vector3();
const O4 = { x: 0, y: 0, z: 0 };
const ZERO = { x: 0, y: 0, z: 0 };

// Animaciones del cuchillo y la granada con los GLB de brazos horneados. Cada mano (origen = palma) gira
// alrededor del codo de su brazo (el final de la manga), como un antebrazo de verdad: E = desplazamiento del
// codo (m), R = giro alrededor del codo (°, pitch/yaw/roll). Curvas de Hermite (spline3): el tajo y el
// lanzamiento no frenan en las claves intermedias.
export const GEAR_ANIM = {
  // cuchillo, tiempo en s (KNIFE.time 0,62; golpe en KNIFE.hitTime 0,17). Ejes de cámara.
  knife: {
    E: [[0, -0.146, -0.175, 0.085], [0.085, -0.251, -0.117, -0.175], [0.17, -0.057, -0.003, -0.091],
      [0.25, 0.074, 0.099, -0.292], [0.33, 0.091, 0.154, -0.287], [0.46, 0.083, 0.023, -0.038]],
    R: [[0, -20, -25, -20], [0.085, 12, -36, -40], [0.17, -2, -2, -10], [0.25, -12, 36, 12], [0.33, -22, 38, 18],
      [0.46, -45, 15, 10]],
  },


  // granada a dos manos, tiempo normalizado por fase (FRAG.pinTime / throwTime / recoverTime). Cada mano gira
  // alrededor de su codo (rE/rR derecha, lE/lR izquierda, relativos a la cadera, ejes de cámara); gE/gR mueve las
  // dos a la vez (entrada desde abajo y salida), girando alrededor del codo derecho.
  frag: {
    pin: {
      gE: [[0, 0.143, 0.057, 0.104], [0.4, 0, 0, 0]],
      gR: [[0, -30, 8, 12], [0.4, 0, 0, 0]],
      // la derecha aguanta el tirón (se va un poco a la derecha) y luego sube la granada a la pose de cook
      rE: [[0, 0, 0, 0], [0.45, 0, 0, 0], [0.55, 0.004, -0.004, 0.002], [1, -0.03, -0.023, -0.052]],
      rR: [[0, 0, 0, 0], [0.45, 0, 0, 0], [0.55, -2, -2, -3], [1, 8, -4, -6]],
      // la izquierda tira de la anilla por −X (0,011 m sacan el pasador; tira 0,014) en FRAG.pinPullAt (u 0,5) y
      // se aparta con el pasador en el índice
      lE: [[0, 0, 0, 0], [0.45, 0, 0, 0], [0.55, -0.014, 0.001, 0], [0.8, -0.062, 0.009, -0.016], [1, -0.088, 0.01, -0.028]],
      lR: [[0, 0, 0, 0], [0.45, 0, 0, 0], [0.55, 0, 0, 0], [0.8, 5, 12, -10], [1, 8, 16, -14]],
    },
    // granada lista, un poco levantada; la izquierda adelantada con el pasador
    cook: { rE: [-0.03, -0.023, -0.052], rR: [8, -4, -6], lE: [-0.088, 0.01, -0.028], lR: [8, 16, -14] },
    // armado por encima del hombro (0,35), suelta en 0,6 (= FRAG.throwTime·0,6, cuando nace el proyectil) y
    // acompañamiento hacia abajo a la izquierda; la izquierda apunta adelante y luego baja
    throw: {
      rE: [[0, -0.03, -0.023, -0.052], [0.35, -0.025, 0.048, -0.309], [0.6, 0.011, 0.227, -0.048], [1, 0.038, 0.361, -0.104]],
      rR: [[0, 8, -4, -6], [0.35, 55, -30, -30], [0.6, -15, 8, 5], [1, -65, 25, 20]],
      lE: [[0, -0.088, 0.01, -0.028], [0.35, -0.15, 0.013, -0.163], [0.6, -0.102, 0.066, 0.036], [1, -0.137, 0.05, 0.159]],
      lR: [[0, 8, 16, -14], [0.35, 22, 22, -22], [0.6, -15, 18, -10], [1, -45, 10, 0]],
    },
    // salida (las dos manos caen girando hacia abajo) mientras vuelve el arma
    recover: { gE: [[0, 0, 0, 0], [0.5, 0.075, 0.072, 0.166]], gR: [[0, 0, 0, 0], [0.5, -35, 0, 10]] },
  },
};

// Arma durante la recarga con agarres: giro (°) y desplazamiento (m) mientras trabaja la mano en el brocal y en la maneta
const FUSIL = { t: 0.26, rot: [10, 12, -28], pos: [-0.036, 0.07, -0.012], maneta: { rot: [5, 20, -6], pos: [-0.032, 0.042, -0.024] } };
const MUNECA = 20 * DEG; // lo que dobla la muñeca antes de que la mano empiece a girar sobre el arma
const PISTOLA = { t: 0.17, rot: [22, 8, -34], pos: [-0.02, 0.07, 0.0] };

function v3(a) {
  return new THREE.Vector3(a[0], a[1], a[2]);
}

export class Viewmodel {
  constructor({ engine, fx }) {
    this.engine = engine;
    this.fx = fx;
    this.root = new THREE.Group();
    this.root.name = 'vmRoot';
    engine.vmCamera.add(this.root);
    this.rig = new THREE.Group();
    this.rig.name = 'vmRig';
    this.root.add(this.rig);
    this.model = null;
    this.def = null;

    // Muelles procedurales
    this.sw = { yaw: new Spring(70, 11), pitch: new Spring(70, 11), roll: new Spring(60, 10), x: new Spring(80, 12), y: new Spring(80, 12) };
    this.rc = { z: new Spring(300, 24), y: new Spring(260, 22), pitch: new Spring(210, 17), yaw: new Spring(180, 16), roll: new Spring(150, 13), x: new Spring(220, 20) };
    this.land = { y: new Spring(120, 13), pitch: new Spring(110, 12) };
    this.tilt = new Spring(60, 12);

    this.bobPhase = 0;
    this.bobAmp = 0;
    this.sprintBobAmp = 0;
    this.time = 0;
    this.fireT = 10; // tiempo desde el último disparo (corredera de pistola)
    this.scopeHidden = false;

    // Rig del cuchillo (mano derecha + cuchillo). knifeInner orienta la mano para que la hoja apunte a −Z.
    this.knifeRig = new THREE.Group();
    this.knifeRig.name = 'vmKnife';
    const kInner = new THREE.Group();
    kInner.rotation.x = -74 * DEG;
    this.knifeRig.add(kInner);
    const knife = buildKnife();
    knife.rotation.x = 74 * DEG;
    knife.position.set(0, -0.026, 0.008);
    kInner.add(knife);
    const kArms = buildArms(kInner, new THREE.Vector3(), 'knife', { gw: 0.012, gd: 0.015 });
    kArms.getObjectByName('Arm_R').userData.elbow = new THREE.Vector3(0.1, -0.43, -0.03);
    aimForearms(kArms);
    this.kInner = kInner;
    this.kArms = kArms;
    this.knifeRig.visible = false;
    this.root.add(this.knifeRig);
    this._prepare(this.knifeRig);

    // Rig de la granada (mano izquierda + granada)
    this.nadeRig = new THREE.Group();
    this.nadeRig.name = 'vmGrenade';
    this.nadeMesh = buildGrenadeMesh();
    this.nadeMesh.position.set(0, -0.022, 0.004);
    this.nadeRig.add(this.nadeMesh);
    const nArms = buildArms(this.nadeRig, new THREE.Vector3(), 'grenade', { gw: 0.03, gd: 0.03, gripCenter: new THREE.Vector3(0, -0.022, 0.004), gripAngle: 0, gripTop: 0.02 });
    nArms.getObjectByName('Arm_L').userData.elbow = new THREE.Vector3(-0.1, -0.3, 0.35);
    aimForearms(nArms);
    this.nArms = nArms;
    this.nadeRig.visible = false;
    this.root.add(this.nadeRig);
    this._prepare(this.nadeRig);

    // Cuchillo y granada definitivos (knife.glb / frag.glb con brazos horneados): loadGear() sustituye a los
    // rigs procedurales de arriba (que quedan como plan B si faltan los GLB).
    this.gearAnim = GEAR_ANIM;
    this.knifeGlb = null;
    this.fragGlb = null;
    this.nadeLeft = null; // brazo izquierdo + pasador de la granada: se mueve aparte de la mano derecha
    this.spoon = { active: false, t: 0, vel: new THREE.Vector3(), spin: 0, tumble: 0, parent: null };

    // Salidas de animación por frame (aditivas)
    this.out = {
      gunPos: new THREE.Vector3(), gunRot: new THREE.Vector3(),
      handL: new THREE.Vector3(), handR: new THREE.Vector3(),
      magPos: new THREE.Vector3(), magRot: 0, magVisible: true,
      boltPos: new THREE.Vector3(), boltRot: 0, pumpZ: 0, lower: 0,
      chZ: 0, inspectW: 0, shellPos: new THREE.Vector3(), shellVisible: true, shellHeld: false, shellRot: 0, shellIn: 0,
      boltFist: false,
      // gestos de la mano izquierda (0..1): en el cargador, en la maneta y dedos abiertos entre uno y otro (WeaponModels: skinArm)
      gMag: 0, gCh: 0, gOpen: 0,
      gIdx: 0, // índice derecho fuera del guardamonte (0..1)
    };
    // Fundido al cambiar o interrumpir una acción (disparar durante la inspección, cambiar de arma a mitad
    // de recarga...): las salidas parten del último estado en vez de saltar a cero.
    this._act = null;
    this._xfDur = 0.16;
    this._xfT = this._xfDur;
    const snap = () => ({ gunPos: new THREE.Vector3(), gunRot: new THREE.Vector3(), handL: new THREE.Vector3(), handR: new THREE.Vector3(), inspectW: 0, lower: 0, gMag: 0, gCh: 0, gOpen: 0, gIdx: 0 });
    this._snap = snap();
    this._prev = snap();
    this._base = [0, 0, 0, 0, 0, 0];
  }

  _prepare(obj) {
    obj.traverse((o) => {
      if (o.isMesh) {
        o.frustumCulled = false;
        o.castShadow = o.receiveShadow = ![].concat(o.material).some((m) => m?.transparent); // sombra propia (Engine.vmSun)
      }
    });
  }

  /** Coloca el modelo del arma activa (sin animación; el desenfunde lo controla WeaponSystem). */
  setWeapon(model) {
    if (this.model) this.rig.remove(this.model.holder);
    this.model = model;
    this.def = model ? model.def : null;
    if (!model) return;
    this.rig.add(model.holder);
    // cachés de puntos útiles
    const n = model.nodes;
    model.cache = model.cache || {
      magRest: n.Mag ? n.Mag.position.clone() : new THREE.Vector3(0, -0.05, -0.15),
      boltRest: n.Bolt ? n.Bolt.position.clone() : new THREE.Vector3(0.03, 0.05, -0.04),
      pumpRest: n.Pump ? n.Pump.position.clone() : null,
      handLRest: n.Arm_L ? n.Arm_L.position.clone() : model.points.leftHand.clone(),
      handRRest: n.Arm_R ? n.Arm_R.position.clone() : new THREE.Vector3(),
      leftHand: model.points.leftHand.clone(),
      chRest: n.ChargingHandle ? n.ChargingHandle.position.clone() : null,
      shellRest: n.Shell ? n.Shell.position.clone() : null,
      grips: n.Arm_L?.gestures || null,
    };
    for (const s of Object.values(this.rc)) s.reset();
    this._act = null;
    this._xfT = this._xfDur;
    const p = this._prev;
    p.gunPos.set(0, 0, 0); p.gunRot.set(0, 0, 0); p.handL.set(0, 0, 0); p.handR.set(0, 0, 0); p.inspectW = 0; p.lower = 0; p.gMag = p.gCh = p.gOpen = p.gIdx = 0;
  }

  // ------------------------------------------------------------------ eventos
  /** Impulso de retroceso al disparar. */
  kick(def, ads, crouch = 0) {
    const k = def.recoil.kick;
    const m = lerp(1, k.adsMul, ads) * (1 - crouch * 0.12);
    const r = (a) => (Math.random() * 2 - 1) * a;
    this.rc.z.kick(k.back * m * (0.9 + Math.random() * 0.2));
    this.rc.y.kick(k.up * m);
    this.rc.pitch.kick(k.pitch * DEG * m * (0.85 + Math.random() * 0.3));
    this.rc.yaw.kick(r(k.yaw) * DEG * m);
    this.rc.roll.kick(r(k.roll) * DEG * m);
    this.rc.x.kick(r(0.004) * m);
    this.fireT = 0;
  }

  landImpact(speed) {
    const s = clamp(speed / 10, 0, 1.4);
    this.land.y.kick(-0.045 * s);
    this.land.pitch.kick(-4.5 * DEG * s);
  }

  jump() {
    this.land.y.kick(0.018);
    this.land.pitch.kick(2.2 * DEG);
  }

  /** Impulso al empezar a trepar (las manos "empujan" el borde). */
  mantleStart(height = 1) {
    const k = clamp(height / 1.2, 0.5, 1.3);
    this.land.y.kick(-0.03 * k);
    this.land.pitch.kick(-3 * DEG * k);
    this.rc.roll.kick(2.5 * DEG * k);
  }

  flinch(amount = 1) {
    this.rc.roll.kick((Math.random() < 0.5 ? -1 : 1) * 3 * DEG * amount);
    this.rc.pitch.kick(-2 * DEG * amount);
    this.rc.x.kick((Math.random() - 0.5) * 0.01 * amount);
  }

  // ------------------------------------------------------------------ animaciones por acción
  _resetOut() {
    const o = this.out;
    o.gunPos.set(0, 0, 0);
    o.gunRot.set(0, 0, 0);
    o.handL.set(0, 0, 0);
    o.handR.set(0, 0, 0);
    o.magPos.set(0, 0, 0);
    o.magRot = 0;
    o.magVisible = true;
    o.boltPos.set(0, 0, 0);
    o.boltRot = 0;
    o.pumpZ = 0;
    o.lower = 0;
    o.chZ = 0;
    o.inspectW = 0;
    o.shellPos.set(0, 0, 0);
    o.shellVisible = true;
    o.shellHeld = false;
    o.shellIn = 0;
    o.shellRot = 0;
    o.boltFist = false;
    o.gMag = o.gCh = o.gOpen = o.gIdx = 0;
  }

  _animReloadMag(a) {
    if (this.model.cache.grips?.mag) return this._animReloadGrip(a);
    const o = this.out;
    const c = this.model.cache;
    const S = a.stages;
    const tO = S.magOut, tI = S.magIn, tE = S.end;
    const tB = S.bolt ?? -1;
    const t = a.t;
    const pistol = a.style === 'pistol';
    // inclinación del arma (grados)
    const tilt = pistol
      ? [[0, 0, 0, 0], [0.18, 10, 6, -14], [tI + 0.05, 12, 8, -18], [tI + 0.14, 8, 6, -12], ...(tB > 0 ? [[tB - 0.12, 4, -10, 6], [tB + 0.06, 6, -8, 4]] : []), [tE, 0, 0, 0]]
      : [[0, 0, 0, 0], [0.26, 7, 12, -27], [tI + 0.08, 9, 14, -31], [tI + 0.18, 5, 11, -24], ...(tB > 0 ? [[tB - 0.32, 3, 20, -6], [tB + 0.06, 5, 22, -4]] : []), [tE, 0, 0, 0]];
    track3(tilt, t, O);
    o.gunRot.set(O.x * DEG, O.y * DEG, O.z * DEG);
    const pos = pistol
      ? [[0, 0, 0, 0], [0.18, -0.01, 0.02, 0.02], [tI + 0.1, -0.01, 0.025, 0.02], [tE, 0, 0, 0]]
      : [[0, 0, 0, 0], [0.26, -0.03, 0.025, 0.02], [tI + 0.1, -0.035, 0.03, 0.02], [tI + 0.16, -0.03, 0.022, 0.025], [tE, 0, 0, 0]];
    track3(pos, t, O);
    o.gunPos.set(O.x, O.y, O.z);

    // mano izquierda: relativa a su reposo, en el espacio del arma
    const toMag = _v.copy(c.magRest).sub(c.handLRest);
    const mx = toMag.x, my = toMag.y - (pistol ? 0.1 : 0.07), mz = toMag.z;
    const handKeys = [
      [0, 0, 0, 0],
      [Math.max(0.05, tO - 0.22), mx * 0.6, my * 0.5, mz * 0.6],
      [tO, mx, my, mz],
      [tO + 0.08, mx, my - 0.1, mz + 0.02],
      [tO + 0.34, mx - 0.06, my - 0.36, mz + 0.16],
      [tI - 0.3, mx - 0.02, my - 0.28, mz + 0.06],
      [tI - 0.09, mx, my - 0.07, mz + 0.005],
      [tI, mx, my, mz],
      [tI + 0.1, mx, my + 0.008, mz],
    ];
    const P = this.def.vm.parts || {};
    const useCh = tB > 0 && !pistol && c.chRest && P.chTravel;
    if (useCh) {
      // maneta de carga: la mano izquierda la agarra, tira y la suelta (vuelve sola con el cerrojo)
      const g = P.chGrip || [-0.03, 0, 0.01];
      const toCh = _v2.copy(c.chRest).sub(c.handLRest);
      const bx = toCh.x + g[0], by = toCh.y + g[1], bz = toCh.z + g[2];
      const pz = P.chTravel;
      handKeys.push([tB - 0.26, bx, by, bz - 0.01], [tB - 0.1, bx, by, bz], [tB - 0.02, bx, by, bz + pz], [tB + 0.08, bx - 0.01, by + 0.02, bz + pz + 0.03]);
    } else if (tB > 0 && !P.slideStop) {
      const toBolt = _v2.copy(c.boltRest).sub(c.handLRest);
      const bx = toBolt.x + (pistol ? 0 : 0.015), by = toBolt.y + 0.012, bz = toBolt.z + 0.01;
      handKeys.push([tB - 0.22, bx, by, bz], [tB - 0.04, bx, by, bz + 0.06], [tB + 0.06, bx, by + 0.02, bz + 0.08]);
    }
    handKeys.push([tE - 0.12, 0, 0, 0], [tE, 0, 0, 0]);
    track3(handKeys, t, O);
    o.handL.set(O.x, O.y, O.z);

    // cargador
    if (t < tO) {
      o.magPos.set(0, 0, 0);
    } else if (t < tO + 0.08) {
      const u = (t - tO) / 0.08;
      o.magPos.set(0, -0.1 * u, 0.02 * u);
      o.magRot = 10 * DEG * u;
    } else if (t < tO + 0.42) {
      const f = t - tO - 0.08;
      o.magPos.set(-0.03 * f, -0.1 - 4.9 * f * f - 0.4 * f, 0.02 + 0.1 * f);
      o.magRot = (10 + 120 * f) * DEG;
      o.magVisible = t < tO + 0.4;
    } else if (t < tI - 0.32) {
      o.magVisible = false;
    } else if (t < tI) {
      // el cargador nuevo viaja con la mano
      o.magPos.set(o.handL.x - mx, o.handL.y - my, o.handL.z - mz);
      o.magRot = clamp((tI - t) / 0.3, 0, 1) * 18 * DEG;
    }
    // cerrojo / corredera (y maneta de carga, que vuelve de golpe con el cerrojo)
    if (tB > 0) {
      const back = useCh
        ? track([[tB - 0.1, 0], [tB - 0.02, 1], [tB + 0.025, 0]], t)
        : track([[0, pistol ? 1 : 0], [tB - 0.08, pistol ? 1 : 0], [tB - 0.02, 1], [tB + 0.025, 0]], t);
      o.boltPos.set(0, 0, back * (P.boltTravel ?? (pistol ? 0.03 : 0.06)));
      if (useCh) o.chZ = back * P.chTravel;
      if (P.slideStop) {
        // la corredera vuelve sola: pequeño golpe del arma
        const k = track([[tB - 0.02, 0], [tB + 0.03, 1], [tB + 0.2, 0]], t);
        o.gunRot.x += 4 * DEG * k;
        o.gunRot.z -= 3 * DEG * k;
        o.gunPos.z += 0.006 * k;
      }
    }
  }

  /**
   * Recarga con los agarres resueltos de Arm_L (gestos, WEAPONS.md §4.2): la mano va de contacto en contacto (guardamanos,
   * cargador, cargador nuevo, maneta, guardamanos) por una curva continua que solo se detiene donde toca; los dedos se abren
   * al soltar y se cierran al llegar. `a.libera` y `a.vuelve` = cuándo suelta el arma y cuándo la vuelve a sujetar (cerrojo).
   */
  _animReloadGrip(a) {
    const o = this.out, c = this.model.cache, S = a.stages, G = c.grips, t = a.t;
    const P = this.def.vm.parts || {};
    const tO = S.magOut, tI = S.magIn, tE = S.end, tB = S.bolt ?? -1;
    const pistol = a.style === 'pistol';
    const useCh = tB > 0 && !!G.ch && !!c.chRest && !!P.chTravel;
    // ---- arma: sube y se tumba para enseñar el brocal; con una sola mano cabecea un poco, y al meter el cargador da un golpe
    const tM = (tO + tI) * 0.5, R = pistol ? PISTOLA : FUSIL;
    const ch = useCh ? R.maneta : null;
    spline3([[0, 0, 0, 0], [R.t, ...R.rot], [tM, R.rot[0] - 3, R.rot[1] + 1, R.rot[2] - 3], [tI - 0.02, ...R.rot], [tI + 0.05, R.rot[0] + 4, R.rot[1] + 1, R.rot[2] + 3], ...(ch ? [[tB - 0.3, ...ch.rot], [tB - 0.02, ch.rot[0] - 2, ch.rot[1], ch.rot[2]], [tB + 0.06, ch.rot[0] + 2, ch.rot[1] + 2, ch.rot[2] + 2]] : [[tI + 0.18, R.rot[0], R.rot[1], R.rot[2] * 0.8]]), [tE, 0, 0, 0]], t, O, true);
    o.gunRot.set(O.x * DEG, O.y * DEG, O.z * DEG);
    spline3([[0, 0, 0, 0], [R.t, ...R.pos], [tM, R.pos[0], R.pos[1] - 0.007, R.pos[2] + 0.004], [tI - 0.02, ...R.pos], [tI + 0.05, R.pos[0], R.pos[1] + 0.011, R.pos[2] - 0.004], ...(ch ? [[tB - 0.3, ...ch.pos], [tB - 0.02, ch.pos[0], ch.pos[1], ch.pos[2] + 0.008], [tB + 0.06, ch.pos[0], ch.pos[1], ch.pos[2] - 0.006]] : [[tI + 0.18, ...R.pos]]), [tE, 0, 0, 0]], t, O, true);
    o.gunPos.set(O.x, O.y, O.z);
    // ---- mano izquierda, relativa a su reposo, en el espacio del arma. Quinto valor = parada (contacto)
    const m = _v.copy(G.mag.pos).sub(c.handLRest), mx = m.x, my = m.y, mz = m.z;
    const t0 = a.libera ?? 0.03, tC = tO - 0.05, tN = Math.max(tO + 0.24, tI - 0.44); // suelta, coge el cargador, coge el nuevo
    const tV = a.vuelve ?? (useCh ? tE - 0.07 : Math.min(tI + 0.52, tE - 0.07)); // vuelve a sujetar
    const K = [[0, 0, 0, 0], [t0, 0, 0, 0, 1]];
    if (pistol) {
      // el cargador vacío cae solo; la mano baja a por el nuevo y lo empuja con la palma
      K.push([t0 + 0.13, mx * 0.5 - 0.055, my * 0.7 - 0.02, mz * 0.5 + 0.015], [tN, mx - 0.075, my - 0.16, mz + 0.05], [tI - 0.17, mx - 0.002, my - 0.122, mz + 0.024]);
    } else {
      const u = lerp(t0, tC, 0.5);
      K.push([u, mx * 0.45 - 0.045, my * 0.6 - 0.03, mz * 0.5], [tC, mx, my, mz, 1], [tO, mx, my, mz, 1], [tO + 0.1, mx - 0.004, my - 0.09, mz + 0.018], [tN - 0.02, mx - 0.085, my - 0.215, mz + 0.07], [tI - 0.29, mx - 0.055, my - 0.175, mz + 0.045], [tI - 0.16, mx - 0.004, my - 0.1, mz + 0.016]);
    }
    K.push([tI - 0.045, mx, my - 0.02, mz + 0.004], [tI, mx, my, mz, 1], [tI + 0.07, mx, my, mz, 1]);
    const toca = [[-1, t0], ...(pistol ? [] : [[tC, tO + 0.1]]), [tN, tI + 0.07]]; // intervalos con los dedos cerrados
    if (useCh) {
      const h = _v2.copy(G.ch.pos).sub(c.handLRest), bx = h.x, by = h.y, bz = h.z, pz = P.chTravel;
      // rodea el arma por la izquierda, entra por fuera, tira, abre y se aparta antes de que la maneta vuelva
      K.push([lerp(tI + 0.07, tB - 0.24, 0.5), mx - 0.06, (my + by) * 0.5, (mz + bz) * 0.5], [tB - 0.24, bx - 0.035, by + 0.01, bz - 0.012], [tB - 0.15, bx, by, bz, 1], [tB - 0.05, bx, by, bz + pz, 1],
        [tB, bx - 0.03, by + 0.004, bz + pz + 0.012], [tB + 0.12, bx - 0.08, by - 0.035, bz + pz - 0.03]);
      toca.push([tB - 0.15, tB - 0.045]);
      o.gCh = track([[tI + 0.12, 0], [tB - 0.2, 1], [tB + 0.03, 1], [tV - 0.08, 0]], t);
    }
    // última curva: por debajo del guardamanos (pistola: por la izquierda, a envolver la otra mano)
    K.push(pistol ? [lerp(tI + 0.07, tV, 0.55), mx * 0.35 - 0.05, my * 0.45 - 0.01, mz * 0.4 + 0.01] : [lerp(useCh ? tB + 0.12 : tI + 0.07, tV, 0.6), useCh ? -0.03 : mx * 0.35 - 0.035, useCh ? -0.05 : my * 0.35 - 0.04, mz * 0.3 + 0.01], [tV, 0, 0, 0, 1], [tE + 0.01, 0, 0, 0]);
    toca.push([tV, 1e3]);
    spline3(K, t, O, true);
    o.handL.set(O.x, O.y, O.z);
    o.gMag = useCh ? track([[t0, 0], [tC - 0.03, 1], [tI + 0.08, 1], [tB - 0.24, 0]], t) : track([[t0, 0], [pistol ? tN - 0.08 : tC - 0.03, 1], [tI + 0.08, 1], [tV - 0.06, 0]], t);
    for (let i = 1; i < toca.length; i++) { // entre un contacto y el siguiente los dedos se abren y se vuelven a cerrar
      const e = toca[i - 1][1], s = toca[i][0], h = (e + s) * 0.5;
      if (t > e && t < s) o.gOpen = track([[e, 0], [Math.min(e + 0.11, h), 0.9], [Math.max(s - 0.13, h), 0.85], [s - 0.012, 0]], t);
    }
    o.gIdx = track([[0, 0], [0.12, 1], [tE - 0.18, 1], [tE - 0.03, 0]], t);
    // ---- cargador
    if (t < tO) o.magPos.set(0, 0, 0);
    else if (t < tO + 0.08) {
      const u = (t - tO) / 0.08;
      o.magPos.set(0, -0.1 * u, 0.02 * u);
      o.magRot = 10 * DEG * u;
    } else if (t < tN - 0.02) {
      const f = t - tO - 0.08;
      o.magPos.set(-0.03 * f, -0.1 - 4.9 * f * f - 0.4 * f, 0.02 + 0.1 * f);
      o.magRot = (10 + 120 * f) * DEG;
      o.magVisible = f < 0.32;
    } else if (t < tN + 0.03) o.magVisible = false;
    else if (t < tI) { // el nuevo viaja con la mano
      o.magPos.set(o.handL.x - mx, o.handL.y - my, o.handL.z - mz);
      o.magRot = smooth01((tI - 0.16 - t) / 0.2) * 16 * DEG; // derecho antes de entrar en el brocal
    }
    // ---- cerrojo o corredera, y maneta (vuelve de golpe cuando la mano ya la ha soltado)
    if (tB > 0) {
      const back = useCh ? smooth01((t - tB + 0.15) / 0.1) * (1 - smooth01((t - tB - 0.005) / 0.04)) : track([[0, pistol ? 1 : 0], [tB - 0.02, 1], [tB + 0.025, 0]], t);
      o.boltPos.set(0, 0, back * (P.boltTravel ?? (pistol ? 0.03 : 0.06)));
      if (useCh) o.chZ = back * P.chTravel;
      if (P.slideStop) {
        const k = track([[tB - 0.02, 0], [tB + 0.03, 1], [tB + 0.2, 0]], t); // la corredera vuelve sola: pequeño golpe
        o.gunRot.x += 4 * DEG * k;
        o.gunRot.z -= 3 * DEG * k;
        o.gunPos.z += 0.006 * k;
      }
    }
  }

  _animShells(a) {
    // escopeta: start / shell / end (con o sin corredera)
    const o = this.out;
    const c = this.model.cache;
    let w = 1;
    if (a.kind === 'sgStart') w = smooth01(a.t / a.dur);
    if (a.kind === 'sgEnd') w = 1 - smooth01(a.t / Math.min(a.dur, 0.36));
    const SP = this.def.vm.parts?.shellPose;
    const sr = SP ? SP.rot : [7, -12, 30], sp = SP ? SP.pos : [-0.025, 0.03, 0.025];
    o.gunRot.set(sr[0] * DEG * w, sr[1] * DEG * w, sr[2] * DEG * w);
    o.gunPos.set(sp[0] * w, sp[1] * w, sp[2] * w);
    if (c.shellRest && c.grips?.mag && c.grips.ch) return this._shellHand(a);
    const port = _v.copy(c.magRest).sub(c.handLRest);
    const px = port.x - 0.01, py = port.y - 0.035, pz = port.z;
    if (a.kind === 'sgStart') {
      const u = smooth01(a.t / a.dur);
      o.handL.set(px * u, py * u, pz * u);
      o.magVisible = false;
    } else if (a.kind === 'sgShell' && c.shellRest) {
      // GLB: la mano coge el cartucho suelto de la cartuchera lateral (nodo Shell) y lo mete por la ventana
      const t = a.t;
      const sad = _v2.copy(c.shellRest).sub(c.handLRest);
      const g = this.def.vm.parts?.shellGrip || [-0.03, -0.012, 0.004];
      const sx = sad.x + g[0], sy = sad.y + g[1], sz = sad.z + g[2];
      track3([[0, px, py, pz], [0.1, sx, sy, sz], [0.15, sx, sy, sz], [0.25, px - 0.012, py - 0.018, pz + 0.025], [0.3, px, py, pz], [0.45, px, py, pz]], t, O);
      o.handL.set(O.x, O.y, O.z);
      o.magVisible = false;
      if (t < 0.13) {
        // el siguiente cartucho baja a su hueco de la cartuchera
        o.shellPos.set(0, 0.035 * (1 - smooth01(t / 0.1)), 0);
      } else if (t < 0.31) {
        // en la mano: sigue a la palma (respecto a su sitio en la cartuchera), gira hacia el tubo y entra
        const ins = clamp((t - 0.26) / 0.05, 0, 1);
        o.shellHeld = true;
        o.shellRot = -90 * DEG * smooth01((t - 0.15) / 0.1);
        o.shellPos.set(O.x - sad.x - g[0] * 0.6, O.y - sad.y + 0.022 + ins * 0.015, O.z - sad.z - g[2] - ins * 0.06);
      } else o.shellVisible = false;
    } else if (a.kind === 'sgShell') {
      const t = a.t;
      track3([[0, px, py, pz], [0.1, px - 0.05, py - 0.2, pz + 0.07], [0.19, px - 0.005, py - 0.06, pz + 0.03], [0.28, px, py, pz], [0.45, px, py, pz]], t, O);
      o.handL.set(O.x, O.y, O.z);
      // cartucho en la mano → dentro del tubo
      if (t > 0.12 && t < 0.31) {
        o.magVisible = true;
        const ins = clamp((t - 0.26) / 0.05, 0, 1);
        o.magPos.set(O.x - px, O.y - py - 0.01 + ins * 0.02, O.z - pz - ins * 0.05);
      } else o.magVisible = false;
    } else if (a.kind === 'sgEnd') {
      const u = 1 - smooth01(a.t / Math.min(a.dur, 0.36));
      o.handL.set(px * u, py * u, pz * u);
      o.magVisible = false;
      if (a.pump && a.t > 0.3) this._animPump({ t: a.t - 0.3, dur: a.dur - 0.3 }, true);
    }
  }

  /**
   * Cartucho con agarres resueltos: `mag` = pinza por la punta en la cartuchera, `ch` = tumbado bajo la ventana con el pulgar
   * detrás. El cartucho va pegado a la mano (_shellInHand) y solo al entrar se le adelanta.
   */
  _shellHand(a) {
    const o = this.out;
    const c = this.model.cache;
    const t = a.t;
    const g = _v.copy(c.grips.mag.pos).sub(c.handLRest);
    const p = _v2.copy(c.grips.ch.pos).sub(c.handLRest);
    const hx = g.x - 0.02, hy = g.y - 0.055, hz = g.z + 0.02; // espera, por debajo y por fuera de la cartuchera
    o.magVisible = false;
    if (a.kind === 'sgStart') {
      const d = a.dur;
      spline3([[0, 0, 0, 0], [0.4 * d, -0.03, -0.055, 0.07], [d, hx, hy, hz]], t, O, true);
      o.gMag = track([[0.12 * d, 0], [d, 1]], t);
      o.gIdx = smooth01(t / 0.15);
      o.gOpen = track([[0, 0], [0.25 * d, 0.9], [d, 0.6]], t);
    } else if (a.kind === 'sgShell') {
      spline3([[0, hx, hy, hz], [0.09, g.x, g.y, g.z, 1], [0.12, g.x, g.y, g.z, 1], [0.145, g.x - 0.028, g.y - 0.006, g.z + 0.004], [0.18, g.x - 0.026, g.y - 0.045, g.z + 0.012], [0.235, p.x, p.y - 0.006, p.z + 0.008],
        [0.25, p.x, p.y, p.z, 1], [0.3, p.x, p.y + 0.012, p.z - 0.028, 1], [0.36, p.x - 0.02, p.y - 0.035, p.z + 0.01], [0.45, hx, hy, hz]], t, O, true);
      o.gMag = o.gIdx = 1;
      o.gCh = track([[0.13, 0], [0.235, 1], [0.33, 1], [0.45, 0]], t);
      o.gOpen = track([[0, 0.6], [0.085, 0], [0.3, 0], [0.37, 0.5], [0.45, 0.6]], t);
      if (t < 0.11) o.shellPos.set(0, 0.035 * (1 - smooth01(t / 0.06)), 0); // el siguiente cartucho baja a su hueco
      else if (t < 0.31) { o.shellHeld = true; o.shellIn = smooth01((t - 0.25) / 0.05); }
      else o.shellVisible = false;
    } else {
      const d = Math.min(a.dur, 0.36);
      spline3([[0, hx, hy, hz], [0.66 * d, -0.018, -0.034, 0.03], [d, 0, 0, 0]], t, O, true);
      o.gMag = track([[0, 1], [0.7 * d, 0]], t);
      o.gIdx = 1 - smooth01(t / (0.9 * d));
      o.gOpen = track([[0, 0.6], [0.4 * d, 0.9], [0.72 * d, 0.6], [d, 0]], t);
    }
    o.handL.set(O.x, O.y, O.z);
    if (a.kind === 'sgEnd' && a.pump && t > 0.3) this._animPump({ t: t - 0.3, dur: a.dur - 0.3 }, true);
  }

  /** el cartucho en la mano: su sitio respecto a la palma pasa del de la cartuchera al de la ventana según gira la mano */
  _shellInHand(o) {
    const n = this.model.nodes, c = this.model.cache, G = c.grips;
    const SP = this.def.vm.parts?.shellPort || { pos: [0, -0.012, -0.15], tilt: 12 };
    const en = (g, pos, quat, P, Q) => { Q.copy(g.quat).invert(); P.copy(pos).sub(g.pos).applyQuaternion(Q); Q.multiply(quat); };
    en(G.mag, c.shellRest, this.model.rest.get('Shell').quat, _a1, _qa);
    _a3.fromArray(SP.pos);
    en(G.ch, _a3, _qi.setFromAxisAngle(_a2.set(1, 0, 0), (90 + SP.tilt) * DEG), _a2, _qb);
    const w = o.gCh, h = n.Arm_L;
    n.Shell.position.copy(_a1).lerp(_a2, w).applyQuaternion(h.quaternion).add(h.position);
    n.Shell.quaternion.copy(h.quaternion).multiply(_qa.slerp(_qb, w));
    n.Shell.position.y += 0.012 * o.shellIn; // el pulgar lo mete en el depósito
    n.Shell.position.z -= 0.03 * o.shellIn;
  }

  _animPump(a, additive = false) {
    const o = this.out;
    const t = a.t;
    const back = track([[0, 0], [0.1, 0], [0.24, 1], [0.3, 1], [0.44, 0]], t);
    o.pumpZ = back * (this.def.vm.parts?.pumpTravel ?? 0.085);
    o.handL.z += o.pumpZ;
    const kick = track([[0, 0], [0.14, 0], [0.26, 1], [0.48, 0]], t);
    if (!additive) {
      o.gunRot.x += 2.5 * DEG * kick;
      o.gunRot.z += 5 * DEG * kick;
      o.gunPos.y += 0.006 * kick;
    }
  }

  _animBolt(a) {
    // cerrojo del francotirador tras cada disparo (mano derecha al pomo)
    const o = this.out;
    const c = this.model.cache;
    const t = a.t, d = a.dur;
    const s = d / 1.05;
    const BP = this.def.vm.parts?.boltPose;
    const br = BP ? BP.rot : [-3, 8, 12], bp = BP ? BP.pos : [-0.012, 0, 0];
    track3([[0, 0, 0, 0], [0.16 * s, br[0], br[1], br[2]], [0.85 * s, br[0], br[1] + 1, br[2] + 1], [d, 0, 0, 0]], t, O);
    o.gunRot.set(O.x * DEG, O.y * DEG, O.z * DEG);
    const gk = track([[0, 0], [0.16 * s, 1], [0.85 * s, 1], [d, 0]], t);
    o.gunPos.set(bp[0] * gk, bp[1] * gk, bp[2] * gk);
    const lift = track([[0.2 * s, 0], [0.3 * s, 1], [0.7 * s, 1], [0.8 * s, 0]], t);
    const pull = track([[0.3 * s, 0], [0.45 * s, 1], [0.55 * s, 1], [0.68 * s, 0]], t);
    const P = this.def.vm.parts || {};
    o.boltRot = lift * ((P.boltLift ?? 62) - (P.boltClear?.lift ?? 0) * (1 - pull)) * DEG;
    o.boltPos.set(0, 0, pull * (P.boltTravel ?? 0.075));
    const reach = track([[0, 0], [0.18 * s, 1], [0.88 * s, 1], [d, 0]], t);
    this._handToKnob(reach, lift, pull);
  }

  /** Mano derecha al pomo del cerrojo, siguiendo su giro y recorrido (o una aproximación sin GLB). */
  /**
   * Mano derecha al pomo del cerrojo. Con `Arm_R_Bolt` (puño cerrado, WEAPONS.md §4.1) el agarre pasa del de la
   * mano abierta (`knobGripOpen`) al del puño (`knobGrip`) mientras sube la palanca, y el puño sustituye a la mano
   * abierta solo con la palanca casi arriba (lift ≥ 0,7) y la mano en el pomo. Con el cerrojo delante (pull 0) el puño
   * pasaría por dentro del ocular: `parts.boltClear` lo baja y lo separa mientras no está atrás.
   */
  _handToKnob(reach, lift = 0, pull = 1) {
    const o = this.out;
    const c = this.model.cache;
    const kb = this.model.boltKnob;
    if (kb) {
      const P = this.def.vm.parts || {};
      const gf = P.knobGrip || [0.02, -0.03, 0.03];
      const fist = !!this.model.nodes.Arm_R_Bolt && !!P.knobGripOpen;
      const go = fist ? P.knobGripOpen : gf;
      const k = fist ? smooth01(clamp(lift / 0.7, 0, 1)) : 1;
      const cl = P.boltClear?.hand, away = cl ? k * (1 - pull) : 0;
      const gx = lerp(go[0], gf[0], k) + (cl ? cl[0] * away : 0), gy = lerp(go[1], gf[1], k) + (cl ? cl[1] * away : 0), gz = lerp(go[2], gf[2], k);
      _v.copy(kb).applyAxisAngle(_zAxis, o.boltRot).add(c.boltRest).add(o.boltPos).sub(c.handRRest);
      o.handR.set((_v.x + gx) * reach, (_v.y + gy) * reach, (_v.z + gz) * reach);
      if (fist && lift >= 0.7 && reach > 0.9) o.boltFist = true;
    } else {
      const knob = _v.copy(c.boltRest).sub(c.handRRest).add(_v2.set(0.045, -0.006, 0.006));
      const lift = o.boltRot / (62 * DEG);
      o.handR.set(knob.x * reach, knob.y * reach + lift * 0.02 * reach, knob.z * reach + o.boltPos.z * reach);
    }
  }

  _animBoltMag(a) {
    // recarga del francotirador: cerrojo atrás, cargador, cerrojo adelante
    const o = this.out;
    const c = this.model.cache;
    const S = a.stages;
    const t = a.t;
    // manivela abajo: `boltSeat` si la definición lo trae (el sonido del cierre sale antes, en `boltClose`)
    const bc = S.boltSeat ?? S.boltClose;
    track3([[0, 0, 0, 0], [0.3, 5, 10, -22], [bc - 0.1, 7, 12, -24], [bc + 0.1, 2, 8, 6], [S.end, 0, 0, 0]], t, O);
    o.gunRot.set(O.x * DEG, O.y * DEG, O.z * DEG);
    const gk = track([[0, 0], [0.3, 1], [S.end - 0.2, 1], [S.end, 0]], t), gm = c.grips?.mag ? track([[0.3, 0], [S.magOut - 0.2, 1], [S.magIn + 0.15, 1], [bc - 0.1, 0]], t) : 0;
    o.gunPos.set(-0.02 * gk, 0.02 * gk + 0.045 * gm, -0.02 * gm); // con agarre en el cargador el fusil sube: se ve trabajar la mano
    const lift = track([[S.bolt - 0.15, 0], [S.bolt - 0.05, 1], [bc - 0.05, 1], [bc + 0.05, 0]], t);
    const pull = track([[S.bolt - 0.05, 0], [S.bolt + 0.08, 1], [bc - 0.18, 1], [bc - 0.05, 0]], t);
    const P = this.def.vm.parts || {};
    o.boltRot = lift * ((P.boltLift ?? 62) - (P.boltClear?.lift ?? 0) * (1 - pull)) * DEG;
    o.boltPos.set(0, 0, pull * (P.boltTravel ?? 0.075));
    const reachR = track([[0, 0], [S.bolt - 0.2, 1], [S.bolt + 0.14, 1], [S.bolt + 0.32, 0], [bc - 0.3, 0], [bc - 0.12, 1], [bc + 0.12, 1], [S.end - 0.1, 0]], t);
    this._handToKnob(reachR, lift, pull);
    // mano izquierda al cargador (la pose del arma la fija este método, no la de recarga de fusil)
    const gx = o.gunRot.x, gy = o.gunRot.y, gz = o.gunRot.z;
    const qx = o.gunPos.x, qy = o.gunPos.y, qz = o.gunPos.z;
    const bz = o.boltPos.z, brot = o.boltRot, hx = o.handR.x, hy = o.handR.y, hz = o.handR.z;
    // la izquierda no suelta el fusil hasta que la derecha vuelve a la empuñadura, y lo sujeta antes de que vaya a cerrar
    this._animReloadMag({ t, stages: { magOut: S.magOut, magIn: S.magIn, end: S.end }, style: 'mag', libera: S.bolt + 0.31, vuelve: bc - 0.31 });
    o.gIdx = 1 - reachR; // la mano del cerrojo va abierta como se ajustó al pomo
    o.gunRot.set(gx, gy, gz);
    o.gunPos.set(qx, qy, qz);
    o.boltPos.set(0, 0, bz);
    o.boltRot = brot;
    o.handR.set(hx, hy, hz);
  }

  _animInspect(a) {
    const o = this.out;
    const t = a.t;
    const w = track([[0, 0], [0.45, 1], [2.75, 1], [3.3, 0]], t);
    const ik = this.def.vm.parts?.inspectK ?? 1;
    const yaw = track([[0.45, 0], [1.35, -16], [2.15, 14], [2.75, 0]], t) * ik;
    const roll = track([[0.45, 0], [1.5, 10], [2.35, -8], [2.75, 0]], t) * ik;
    const pitch = track([[0.45, 0], [1.2, 4], [2.0, -3], [2.75, 0]], t);
    o.inspectW = o.gIdx = w;
    o.gunRot.x += pitch * DEG;
    o.gunRot.y += yaw * DEG;
    o.gunRot.z += roll * DEG;
  }

  _animKnife(a) {
    if (this.knifeGlb) return this._animKnifeGlb(a);
    const o = this.out;
    const t = a.t;
    const T = KNIFE.time;
    o.lower = Math.max(o.lower, track([[0, 0], [0.08, 1], [T - 0.16, 1], [T, 0]], t));
    const rig = this.knifeRig;
    rig.visible = t < T - 0.02;
    // entrada desde abajo-derecha → carga a la derecha (anticipación) → tajo por el centro → seguimiento
    // abajo-izquierda → se recoge visible → sale por abajo mientras vuelve el arma
    track3([[0, 0.2, -0.3, -0.24], [0.085, 0.13, -0.05, -0.3], [0.17, 0.0, -0.08, -0.42], [0.25, -0.14, -0.17, -0.36],
      [0.38, -0.07, -0.16, -0.34], [0.48, 0.0, -0.2, -0.32], [T, 0.1, -0.46, -0.24]], t, O);
    rig.position.set(O.x, O.y, O.z);
    track3([[0, 5, 30, -40], [0.085, 12, 40, -38], [0.17, -6, 32, -70], [0.25, -22, 18, -86],
      [0.38, -12, 22, -66], [0.48, -6, 18, -56], [T, -10, 10, -50]], t, O2);
    _e.set(O2.x * DEG, O2.y * DEG, O2.z * DEG, 'YXZ');
    rig.quaternion.setFromEuler(_e);
    this._aimElbow(rig, this.kInner, this.kArms, KNIFE_ELBOW);
  }

  /** Reorienta el antebrazo hacia un codo fijo en espacio de cámara (la mano puede girar libremente). */
  _aimElbow(rig, inner, arms, elbowRoot) {
    rig.updateMatrix();
    if (inner) {
      inner.updateMatrix();
      _m4.multiplyMatrices(rig.matrix, inner.matrix);
    } else _m4.copy(rig.matrix);
    _m4.invert();
    for (const arm of arms.children) {
      if (arm.userData.elbow) arm.userData.elbow.copy(elbowRoot).applyMatrix4(_m4);
    }
    aimForearms(arms);
  }

  _animGrenade(a) {
    if (this.fragGlb) return this._animFragGlb(a);
    const o = this.out;
    const rig = this.nadeRig;
    rig.visible = true;
    let pos;
    let rot;
    const ring = this.nadeMesh.getObjectByName('PinRing');
    if (a.phase === 'pin') {
      const u = a.t / FRAG.pinTime;
      o.lower = Math.max(o.lower, 0.7 * smooth01(u));
      pos = track3([[0, -0.24, -0.36, -0.28], [1, -0.11, -0.065, -0.3]], u, O);
      rot = track3([[0, 20, 30, 30], [1, 5, 10, 8]], u, O2);
      if (ring) ring.visible = u < 0.75;
      this.nadeMesh.visible = true;
    } else if (a.phase === 'cook') {
      o.lower = Math.max(o.lower, 0.7);
      const b = Math.sin(this.time * 3) * 0.004;
      pos = O; O.x = -0.11; O.y = -0.065 + b; O.z = -0.3;
      rot = O2; O2.x = 5; O2.y = 10; O2.z = 8;
      if (ring) ring.visible = false;
      this.nadeMesh.visible = true;
    } else if (a.phase === 'throw') {
      const u = a.t / FRAG.throwTime;
      o.lower = Math.max(o.lower, lerp(0.7, 1, smooth01(u)));
      pos = track3([[0, -0.11, -0.065, -0.3], [0.35, -0.17, -0.0, -0.12], [0.62, -0.05, 0.06, -0.55], [1, -0.04, -0.32, -0.5]], u, O);
      rot = track3([[0, 5, 10, 8], [0.35, 40, 20, 10], [0.62, -25, 0, 0], [1, -40, 0, 0]], u, O2);
      this.nadeMesh.visible = u < 0.6;
      if (ring) ring.visible = false;
    } else {
      // recuperación
      const u = a.t / FRAG.recoverTime;
      o.lower = Math.max(o.lower, 1 - smooth01(u));
      rig.visible = false;
      return;
    }
    rig.position.set(pos.x, pos.y, pos.z);
    _e.set(rot.x * DEG, rot.y * DEG, rot.z * DEG, 'YXZ');
    rig.quaternion.setFromEuler(_e);
    this._aimElbow(rig, null, this.nArms, NADE_ELBOW);
  }

  // ------------------------------------------------------------------ cuchillo y granada (GLB)
  /** Carga knife.glb y frag.glb una vez y sustituye a los procedurales. Hay que esperarlo antes del precalentamiento. */
  loadGear(engine) {
    if (!this._gearP) {
      this._gearP = Promise.all([loadGearModel(engine, 'knife'), loadGearModel(engine, 'frag')])
        .then(([k, f]) => {
          if (k) this._setKnifeGlb(k);
          if (f) this._setFragGlb(f);
        })
        .catch((e) => console.warn('[weapons] cuchillo/granada GLB', e));
    }
    return this._gearP;
  }

  _setKnifeGlb(m) {
    if (!m.armRig?.Arm_R || !m.nodes.Tip) return;
    for (const ch of [...this.knifeRig.children]) this.knifeRig.remove(ch);
    this.knifeRig.add(m.root);
    this.knifeGlb = m;
  }

  _setFragGlb(m) {
    const n = m.nodes;
    if (!m.armRig?.Arm_R || !m.armRig?.Arm_L || !n.Body || !n.Pin || !n.Spoon) return;
    for (const ch of [...this.nadeRig.children]) this.nadeRig.remove(ch);
    this.nadeRig.add(m.root);
    // La mano izquierda (con el índice en la anilla) y el pasador se mueven aparte de la derecha. La raíz del GLB
    // y Arms son identidad, así que sus poses locales valen igual dentro del grupo nuevo.
    const grp = new THREE.Group();
    grp.name = 'vmGrenadeHands';
    this.root.add(grp);
    grp.add(this.nadeRig);
    const left = new THREE.Group();
    left.name = 'vmGrenadeLeft';
    for (const k of ['Arm_L', 'LeftHand', 'Pin']) if (n[k]) left.add(n[k]);
    left.visible = false;
    grp.add(left);
    this.nadeGroup = grp;
    this.nadeLeft = left;
    // codo derecho en la pose de cadera (pivote de la entrada y la salida)
    const hip = FRAG.vm.hip;
    _e.set(hip.rot[0] * DEG, hip.rot[1] * DEG, hip.rot[2] * DEG, 'YXZ');
    m.pivot = m.armRig.Arm_R.elbow.clone().applyQuaternion(_q.setFromEuler(_e)).add(_v.fromArray(hip.pos));
    this.spoon.parent = n.Spoon.parent;
    // centro del cuerpo de la granada en el espacio local de Body (para que el proyectil nazca donde se ve)
    if (!n.Body.geometry.boundingBox) n.Body.geometry.computeBoundingBox();
    m.bodyCenter = n.Body.geometry.boundingBox.getCenter(new THREE.Vector3());
    this.fragGlb = m;
  }

  /** Pose de un rig con origen en la palma girado alrededor del codo: cadera + desplazamiento del codo + giro (ejes de cámara). */
  _pivotPoseTo(outP, outQ, elbow, hip, dE, dR) {
    _e.set(hip.rot[0] * DEG, hip.rot[1] * DEG, hip.rot[2] * DEG, 'YXZ');
    _qb.setFromEuler(_e);
    _a1.copy(elbow).applyQuaternion(_qb);
    _a1.x += hip.pos[0] + dE.x; _a1.y += hip.pos[1] + dE.y; _a1.z += hip.pos[2] + dE.z;
    _e.set(dR.x * DEG, dR.y * DEG, dR.z * DEG, 'YXZ');
    _qa.setFromEuler(_e);
    outQ.copy(_qa).multiply(_qb);
    _a2.copy(elbow).applyQuaternion(outQ);
    outP.copy(_a1).sub(_a2);
  }

  /** Transformación rígida de un grupo: giro dR (°, ejes de cámara) alrededor de pivot y desplazamiento dE. */
  _groupPose(obj, pivot, dE, dR) {
    _e.set(dR.x * DEG, dR.y * DEG, dR.z * DEG, 'YXZ');
    obj.quaternion.setFromEuler(_e);
    obj.position.copy(pivot).applyQuaternion(obj.quaternion).negate().add(pivot);
    obj.position.x += dE.x; obj.position.y += dE.y; obj.position.z += dE.z;
  }

  /** Tajo con knife.glb: el antebrazo horneado gira alrededor del codo (no se desliza en bloque por la pantalla). */
  _animKnifeGlb(a) {
    const o = this.out;
    const t = a.t;
    const T = KNIFE.time;
    o.lower = Math.max(o.lower, track([[0, 0], [0.08, 1], [0.2, 1], [0.47, 0]], t)); // el arma sube mientras el cuchillo sale
    const rig = this.knifeRig;
    rig.visible = t < T - 0.02;
    const A = this.gearAnim.knife;
    spline3(A.E, t, O);
    spline3(A.R, t, O2);
    this._pivotPoseTo(rig.position, rig.quaternion, this.knifeGlb.armRig.Arm_R.elbow, KNIFE.vm.hip, O, O2);
  }

  /**
   * Granada con frag.glb, a dos manos. pin: el arma baja, sube la granada y el índice izquierdo saca el pasador
   * (−X local, luego se retira con él). cook: granada lista, la izquierda adelantada. throw: armado por encima del
   * hombro y lanzamiento; al nacer el proyectil (a.thrown) la granada desaparece y la palanca sale despedida.
   */
  _animFragGlb(a) {
    const o = this.out;
    const m = this.fragGlb;
    const n = m.nodes;
    const A = this.gearAnim.frag;
    const grp = this.nadeGroup, rig = this.nadeRig, left = this.nadeLeft;
    const hip = FRAG.vm.hip;
    const eR = m.armRig.Arm_R.elbow, eL = m.armRig.Arm_L.elbow;
    // pose de cada mano: claves de la fase (o constantes en cook); el grupo, en la entrada y la salida
    let rE = A.cook.rE, rR = A.cook.rR, lE = A.cook.lE, lR = A.cook.lR, keys = null, u = 0;
    O.x = O.y = O.z = O2.x = O2.y = O2.z = 0;
    let visible = true;
    if (a.phase === 'pin') {
      u = clamp(a.t / FRAG.pinTime, 0, 1);
      // granada nueva: cuerpo, palanca y pasador en su sitio
      if (!n.Body.visible || this.spoon.active || n.Spoon.parent !== this.spoon.parent) this._resetFrag();
      o.lower = Math.max(o.lower, track([[0, 0], [0.35, 1], [1, 1]], u));
      spline3(A.pin.gE, u, O); spline3(A.pin.gR, u, O2);
      keys = A.pin;
    } else if (a.phase === 'throw') {
      u = clamp(a.t / FRAG.throwTime, 0, 1);
      o.lower = Math.max(o.lower, 1);
      keys = A.throw;
      if (a.thrown) this._releaseFrag();
    } else if (a.phase === 'recover') {
      // vuelve el arma; las manos salen desde el final del lanzamiento (o desde cook si explotó en la mano)
      u = clamp(a.t / FRAG.recoverTime, 0, 1);
      o.lower = Math.max(o.lower, track([[0, 1], [0.2, 1], [1, 0]], u));
      this._releaseFrag();
      spline3(A.recover.gE, u, O); spline3(A.recover.gR, u, O2);
      if (!a.inHand) {
        const k = A.throw.rE.length - 1;
        rE = A.throw.rE[k].slice(1); rR = A.throw.rR[k].slice(1); lE = A.throw.lE[k].slice(1); lR = A.throw.lR[k].slice(1);
      }
      visible = u < 0.5;
    } else {
      o.lower = Math.max(o.lower, 1);
    }
    this._groupPose(grp, m.pivot, O, O2);
    if (keys) {
      spline3(keys.rE, u, O3); spline3(keys.rR, u, O4);
    } else {
      O3.x = rE[0]; O3.y = rE[1]; O3.z = rE[2]; O4.x = rR[0]; O4.y = rR[1]; O4.z = rR[2];
      if (a.phase === 'cook') {
        // la granada lista respira un poco
        const b = Math.sin(this.time * 2.6) * 0.003;
        O3.y += b; O4.x += b * 150;
      }
    }
    this._pivotPoseTo(rig.position, rig.quaternion, eR, hip, O3, O4);
    if (keys) {
      spline3(keys.lE, u, O3); spline3(keys.lR, u, O4);
    } else {
      O3.x = lE[0]; O3.y = lE[1]; O3.z = lE[2]; O4.x = lR[0]; O4.y = lR[1]; O4.z = lR[2];
      if (a.phase === 'cook') O3.y += Math.sin(this.time * 2.1 + 1.3) * 0.004;
    }
    this._pivotPoseTo(left.position, left.quaternion, eL, hip, O3, O4);
    rig.visible = left.visible = visible;
  }

  /** Granada nueva en la mano: cuerpo visible, palanca enganchada y pasador en el bloque. */
  _resetFrag() {
    const m = this.fragGlb;
    const n = m.nodes;
    n.Body.visible = true;
    const sp = n.Spoon;
    if (sp.parent !== this.spoon.parent) this.spoon.parent.add(sp);
    const r = m.rest.get('Spoon');
    sp.position.copy(r.pos);
    sp.quaternion.copy(r.quat);
    sp.visible = true;
    this.spoon.active = false;
    const rp = m.rest.get('Pin');
    n.Pin.position.copy(rp.pos);
    n.Pin.quaternion.copy(rp.quat);
    n.Pin.visible = true;
  }

  /** Suelta la granada: el cuerpo desaparece (ya es el proyectil) y la palanca sale despedida girando. */
  _releaseFrag() {
    const n = this.fragGlb.nodes;
    if (!n.Body.visible) return;
    n.Body.visible = false;
    const sp = n.Spoon;
    // primero salta sobre la bisagra (+Z local) y luego vuela suelta
    sp.rotateZ(35 * DEG);
    sp.updateWorldMatrix(true, false);
    this.root.attach(sp);
    const S = this.spoon;
    S.active = true;
    S.t = 0;
    S.vel.set(0.9 + Math.random() * 0.3, 1.7 + Math.random() * 0.4, 0.2 - Math.random() * 0.4);
    S.spin = 26 + Math.random() * 8;
    S.tumble = 6 + Math.random() * 6;
  }

  _updateSpoon(dt) {
    const S = this.spoon;
    if (!S.active || !this.fragGlb) return;
    const sp = this.fragGlb.nodes.Spoon;
    S.t += dt;
    // gravedad en el espacio de la cámara (el rig cuelga de la cámara del viewmodel)
    _g.set(0, -9.8, 0).applyQuaternion(_q.copy(this.engine.vmCamera.quaternion).invert());
    S.vel.addScaledVector(_g, dt);
    sp.position.addScaledVector(S.vel, dt);
    sp.rotateZ(S.spin * dt);
    sp.rotateX(S.tumble * dt);
    if (S.t > 0.7) {
      S.active = false;
      sp.visible = false;
    }
  }

  /** Punta del cuchillo en NDC de la pantalla (para lanzar el golpe hacia donde se ve la hoja), o null. */
  knifeTipNDC(out) {
    const tip = this.knifeGlb?.nodes.Tip;
    if (!tip || !this.knifeRig.visible) return null;
    tip.updateWorldMatrix(true, false);
    tip.getWorldPosition(out);
    return out.project(this.engine.vmCamera);
  }

  /** Centro de la granada del viewmodel en NDC (el proyectil nace donde se ve), o null. */
  grenadeNDC(out) {
    const m = this.fragGlb;
    if (!m || !this.nadeRig.visible || !m.nodes.Body.visible) return null;
    m.nodes.Body.updateWorldMatrix(true, false);
    out.copy(m.bodyCenter).applyMatrix4(m.nodes.Body.matrixWorld);
    return out.project(this.engine.vmCamera);
  }

  // ------------------------------------------------------------------ bucle
  /**
   * @param {number} dt
   * @param {object} c contexto: { ads, sprint, crouch, slide, mantle, air, speed, lateral, lookYawVel, lookPitchVel,
   *   wall, action, draw (0..1), slideLocked, scoped, hidden, moving }
   */
  update(dt, c) {
    if (!this.model) return;
    this.time += dt;
    this.fireT += dt;
    const def = this.def;
    const vm = def.vm;
    const model = this.model;
    const ads = c.ads;
    const nads = 1 - ads;
    this._ads = ads;
    this._corre = c.sprint * nads;
    this._resetOut();
    const o = this.out;

    // visibilidad (mira telescópica / muerto)
    const hidden = !!c.hidden;
    this.root.visible = !hidden;
    this.knifeRig.visible = false;
    if (!(c.action && c.action.kind === 'grenade')) {
      this.nadeRig.visible = false;
      if (this.nadeLeft) this.nadeLeft.visible = false;
    }
    this._updateSpoon(dt);

    // acciones
    const a = c.action;
    if (a) {
      switch (a.kind) {
        case 'reload': this._animReloadMag(a); break;
        case 'boltmag': this._animBoltMag(a); break;
        case 'sgStart': case 'sgShell': case 'sgEnd': this._animShells(a); break;
        case 'pump': this._animPump(a); break;
        case 'bolt': this._animBolt(a); break;
        case 'inspect': this._animInspect(a); break;
        case 'knife': this._animKnife(a); break;
        case 'grenade': this._animGrenade(a); break;
        default: break;
      }
    }
    // pistola: corredera atrás al disparar / bloqueada sin munición
    if (def.class === 'pistol') {
      const blow = clamp(1 - this.fireT / 0.06, 0, 1);
      const lock = c.slideLocked ? 1 : 0;
      o.boltPos.z = Math.max(o.boltPos.z, Math.max(blow, lock) * (vm.parts?.boltTravel ?? 0.028));
    }
    // fundido si la acción cambió o se interrumpió (p. ej. disparar a mitad de la inspección)
    if (a !== this._act) {
      this._act = a;
      const p = this._prev, q = this._snap;
      q.gunPos.copy(p.gunPos); q.gunRot.copy(p.gunRot); q.handL.copy(p.handL); q.handR.copy(p.handR);
      q.inspectW = p.inspectW; q.lower = p.lower; q.gMag = p.gMag; q.gCh = p.gCh; q.gOpen = p.gOpen; q.gIdx = p.gIdx;
      // cada cartucho empieza donde acabó el anterior: fundirlo retrasaría la mano y cogería el cartucho en el aire
      this._xfT = a?.kind === 'sgShell' && this.model.cache.grips?.ch ? this._xfDur : 0;
    }
    if (this._xfT < this._xfDur) {
      this._xfT += dt;
      const k = smooth01(Math.min(1, this._xfT / this._xfDur));
      const q = this._snap;
      o.gunPos.lerpVectors(q.gunPos, o.gunPos, k);
      o.gunRot.lerpVectors(q.gunRot, o.gunRot, k);
      o.handL.lerpVectors(q.handL, o.handL, k);
      o.handR.lerpVectors(q.handR, o.handR, k);
      o.inspectW = lerp(q.inspectW, o.inspectW, k);
      o.lower = lerp(q.lower, o.lower, k);
      o.gMag = lerp(q.gMag, o.gMag, k);
      o.gCh = lerp(q.gCh, o.gCh, k);
      o.gOpen = lerp(q.gOpen, o.gOpen, k);
      o.gIdx = lerp(q.gIdx, o.gIdx, k);
    }
    {
      const p = this._prev;
      p.gunPos.copy(o.gunPos); p.gunRot.copy(o.gunRot); p.handL.copy(o.handL); p.handR.copy(o.handR);
      p.inspectW = o.inspectW; p.lower = o.lower; p.gMag = o.gMag; p.gCh = o.gCh; p.gOpen = o.gOpen; p.gIdx = o.gIdx;
    }

    // ---------------- pose base ----------------
    const hip = vm.hip;
    const adsP = model.points.ads;
    const eye = def.ads.eyeOffset || [0, 0, 0];
    let px = lerp(hip.pos[0], -adsP.x + eye[0], ads);
    let py = lerp(hip.pos[1], -adsP.y + eye[1], ads);
    let pz = lerp(hip.pos[2], -adsP.z + eye[2], ads);
    let rx = hip.rot[0] * DEG * nads, ry = hip.rot[1] * DEG * nads, rz = hip.rot[2] * DEG * nads;

    const blendPose = (pose, w) => {
      if (w <= 0.0001 || !pose) return;
      px = lerp(px, pose.pos[0], w); py = lerp(py, pose.pos[1], w); pz = lerp(pz, pose.pos[2], w);
      rx = lerp(rx, pose.rot[0] * DEG, w); ry = lerp(ry, pose.rot[1] * DEG, w); rz = lerp(rz, pose.rot[2] * DEG, w);
    };
    // agachado: desplazamiento relativo
    if (c.crouch > 0 && vm.crouch) {
      const w = c.crouch * nads;
      px += (vm.crouch.pos[0] - hip.pos[0]) * w; py += (vm.crouch.pos[1] - hip.pos[1]) * w; pz += (vm.crouch.pos[2] - hip.pos[2]) * w;
      rz += vm.crouch.rot[2] * DEG * w;
    }
    // pose "base" (sin esprint / deslizar / inspección ni capas): los codos de los brazos horneados se anclan
    // a ella para que los antebrazos no barran la pantalla cuando el arma gira mucho
    const B = this._base;
    B[0] = px; B[1] = py; B[2] = pz; B[3] = rx; B[4] = ry; B[5] = rz;
    blendPose(vm.slide, c.slide * nads);
    blendPose(vm.sprint, c.sprint * nads);
    if (o.inspectW) blendPose(vm.inspect, o.inspectW * nads);
    const add = (dx, dy, dz, drx, dry, drz) => {
      px += dx; py += dy; pz += dz; rx += drx; ry += dry; rz += drz;
      B[0] += dx; B[1] += dy; B[2] += dz; B[3] += drx; B[4] += dry; B[5] += drz;
    };

    // pared cercana: el arma se recoge
    if (c.wall > 0) {
      const w = c.wall * (1 - ads * 0.6);
      add(-0.02 * w, -0.05 * w, 0.1 * w, 32 * DEG * w, 0, -8 * DEG * w);
    }
    // desenfundar / enfundar
    const draw = c.draw ?? 1;
    if (draw < 1) {
      const e = 1 - (c.drawing ? easeOutBack(draw, 1.2) : easeInCubic(draw));
      add(0.02 * e, -0.24 * e, 0.04 * e, -38 * DEG * e, 8 * DEG * e, 24 * DEG * e);
    }
    // trepar / saltar obstáculo: inmersión corta del arma (abajo-derecha, cañón ~25° abajo, algo de giro)
    const mw = c.mantle || 0;
    if (mw > 0.001) {
      const e = mw * mw * (3 - 2 * mw);
      add(0.045 * e, -0.04 * e, 0.025 * e, -25 * DEG * e, 8 * DEG * e, 15 * DEG * e);
    }
    // bajar el arma (cuchillo / granada)
    if (o.lower > 0) {
      const e = easeOutCubic(o.lower);
      add(0.03 * e, -0.2 * e, 0.05 * e, -25 * DEG * e, 0, 12 * DEG * e);
    }

    // ---------------- capas procedurales ----------------
    const swayK = vm.swayLook * lerp(1, 0.22, ads);
    // inercia al girar
    const yv = clamp(c.lookYawVel, -12, 12);
    const pv = clamp(c.lookPitchVel, -12, 12);
    this.sw.yaw.target = clamp(-yv * 0.011, -0.09, 0.09) * swayK;
    this.sw.pitch.target = clamp(pv * 0.009, -0.07, 0.07) * swayK;
    this.sw.roll.target = clamp(yv * 0.012, -0.1, 0.1) * swayK;
    this.sw.x.target = clamp(-yv * 0.0018, -0.014, 0.014) * swayK;
    this.sw.y.target = clamp(-pv * 0.0016, -0.012, 0.012) * swayK;
    const mass = vm.mass || 1;
    for (const s of Object.values(this.sw)) {
      s.k = 75 / mass;
      s.d = 11 / Math.sqrt(mass);
      s.update(dt);
    }

    // balanceo al moverse (fase ligada a la distancia recorrida, como los pasos)
    const moving = c.speed > 0.4 && !c.air && c.slide < 0.5;
    const stride = c.sprint > 0.5 ? 2.15 : c.crouch > 0.5 ? 1.25 : 1.7;
    this.bobPhase += (c.speed / stride) * Math.PI * dt;
    const walkAmp = moving ? clamp(c.speed / 4.6, 0, 1.2) : 0;
    this.bobAmp = damp(this.bobAmp, walkAmp * (1 - c.sprint), 7, dt);
    this.sprintBobAmp = damp(this.sprintBobAmp, moving ? c.sprint : 0, 6, dt);
    const ph = this.bobPhase;
    const bk = vm.bob * lerp(1, 0.14, ads);
    const bx = Math.sin(ph) * 0.0075 * this.bobAmp * bk;
    const by = (Math.cos(ph * 2) * 0.5 - 0.5) * 0.0065 * this.bobAmp * bk;
    const broll = Math.sin(ph) * 1.3 * DEG * this.bobAmp * bk;
    const byaw = Math.cos(ph) * 0.8 * DEG * this.bobAmp * bk;
    // esprint: figura de 8 más amplia con rotaciones
    const sb = this.sprintBobAmp * vm.bob;
    const sx = Math.sin(ph) * 0.022 * sb;
    const sy = (Math.cos(ph * 2) * 0.5 - 0.5) * 0.02 * sb;
    const sroll = Math.sin(ph) * 5 * DEG * sb;
    const spitch = Math.cos(ph * 2) * 3 * DEG * sb;
    const syaw = Math.cos(ph) * 3.5 * DEG * sb;

    // respiración
    const br = vm.breath * lerp(1, 0.45, ads) * (c.holdBreath ? 0.15 : 1);
    const bt = this.time * 1.25;
    const brY = Math.sin(bt) * 0.0011 * br;
    const brX = Math.sin(bt * 0.5 + 1.3) * 0.0006 * br;
    const brP = Math.sin(bt + 0.6) * 0.22 * DEG * br;
    const brYaw = wobble(this.time * 0.35, 4.1) * 0.12 * DEG * br;

    // inclinación lateral al desplazarse
    this.tilt.target = clamp(-c.lateral * 0.011, -0.06, 0.06) * lerp(1, 0.3, ads);
    this.tilt.update(dt);

    // retroceso + aterrizaje
    for (const s of Object.values(this.rc)) s.update(dt);
    this.land.y.update(dt);
    this.land.pitch.update(dt);

    const rc = this.rc;
    const landK = lerp(1, 0.35, ads);
    const PX = px + o.gunPos.x + this.sw.x.x + bx + sx + brX + rc.x.x;
    const PY = py + o.gunPos.y + this.sw.y.x + by + sy + brY + rc.y.x + this.land.y.x * landK;
    const PZ = pz + o.gunPos.z + rc.z.x;
    const RX = rx + o.gunRot.x + this.sw.pitch.x + spitch + brP + rc.pitch.x + this.land.pitch.x * landK;
    const RY = ry + o.gunRot.y + this.sw.yaw.x + byaw + syaw + brYaw + rc.yaw.x;
    const RZ = rz + o.gunRot.z + this.sw.roll.x + broll + sroll + rc.roll.x + this.tilt.x;

    // composición con pivote (empuñadura en cadera → ojo/ADS apuntando)
    _e.set(RX, RY, RZ, 'YXZ');
    _q.setFromEuler(_e);
    _piv.set(adsP.x * ads, adsP.y * ads, adsP.z * ads);
    _v.copy(_piv).applyQuaternion(_q);
    this.rig.position.set(PX + _piv.x - _v.x, PY + _piv.y - _v.y, PZ + _piv.z - _v.z);
    this.rig.quaternion.copy(_q);
    if (model.hasArms && model.armRig) this._elbowAnchors(model.armRig, _piv);

    // ---------------- nodos animados ----------------
    const n = model.nodes;
    const rest = model.rest;
    const c0 = model.cache;
    if (n.Mag && rest.has('Mag')) {
      const r = rest.get('Mag');
      n.Mag.position.copy(r.pos).add(o.magPos);
      n.Mag.quaternion.copy(r.quat);
      if (o.magRot) n.Mag.rotateX(o.magRot);
      n.Mag.visible = def.class === 'shotgun' ? o.magVisible && a && a.kind === 'sgShell' : o.magVisible;
    }
    if (n.Bolt && rest.has('Bolt')) {
      const r = rest.get('Bolt');
      n.Bolt.position.copy(r.pos).add(o.boltPos);
      n.Bolt.quaternion.copy(r.quat);
      if (o.boltRot) n.Bolt.rotateZ(o.boltRot);
    }
    if (n.Pump && rest.has('Pump')) {
      const r = rest.get('Pump');
      n.Pump.position.copy(r.pos);
      n.Pump.position.z += o.pumpZ;
      // escopeta: el cerrojo va unido a la bomba por las barras de acción
      if (vm.parts?.boltWithPump && n.Bolt && rest.has('Bolt')) n.Bolt.position.z += o.pumpZ;
    }
    if (n.ChargingHandle && rest.has('ChargingHandle')) {
      const r = rest.get('ChargingHandle');
      n.ChargingHandle.position.copy(r.pos);
      n.ChargingHandle.position.z += o.chZ;
    }
    if (n.Shell && rest.has('Shell')) {
      const r = rest.get('Shell');
      n.Shell.position.copy(r.pos).add(o.shellPos);
      n.Shell.quaternion.copy(r.quat);
      if (o.shellRot) n.Shell.rotateX(o.shellRot);
      n.Shell.visible = o.shellVisible;
    }
    this._poseArm('Arm_L', o.handL);
    this._gestures(o);
    if (o.shellHeld && n.Shell && model.cache.grips?.ch) this._shellInHand(o);
    this._poseArm('Arm_R', o.handR);
    // visor telescópico: su retícula solo se enciende al acercar el ojo (de lado se veía como una cruz naranja)
    if (n.Reticle && this.def.ads.scope) n.Reticle.visible = this._ads > 0.5;
    const fistNode = n.Arm_R_Bolt;
    if (fistNode && n.Arm_R) {
      // mismo origen y reposo que Arm_R: copia su transformación (la de _poseArm) y cambia de malla
      if (o.boltFist) {
        fistNode.position.copy(n.Arm_R.position);
        fistNode.quaternion.copy(n.Arm_R.quaternion);
      }
      fistNode.visible = o.boltFist;
      n.Arm_R.visible = !o.boltFist;
    }
    if (!model.hasArms && n.Arms && (o.handL.lengthSq() > 1e-8 || o.handR.lengthSq() > 1e-8 || this._armsDirty)) {
      aimForearms(n.Arms);
      this._armsDirty = o.handL.lengthSq() > 1e-8 || o.handR.lengthSq() > 1e-8;
    }
    void c0;
  }

  /**
   * Codo de cada brazo horneado con el arma en la pose base, expresado en el espacio actual del arma: si el
   * arma gira (esprint, inspección, recarga, retroceso) el antebrazo pivota en la palma hacia ese codo.
   */
  _elbowAnchors(armRig, piv) {
    const B = this._base;
    _e.set(B[3], B[4], B[5], 'YXZ');
    _qb.setFromEuler(_e);
    _a1.copy(piv).applyQuaternion(_qb);
    _pb.set(B[0] + piv.x - _a1.x, B[1] + piv.y - _a1.y, B[2] + piv.z - _a1.z);
    _qi.copy(this.rig.quaternion).invert();
    for (const k in armRig) {
      const r = armRig[k];
      if (!r.anchor) r.anchor = new THREE.Vector3();
      r.anchor.copy(r.elbow).applyQuaternion(_qb).add(_pb).sub(this.rig.position).applyQuaternion(_qi);
    }
  }

  /**
   * Coloca un brazo con la mano desplazada `off` (espacio del arma). Brazos procedurales: se traslada la mano
   * y aimForearms reorienta el antebrazo. Brazos horneados del GLB (sin huesos): el brazo entero gira
   * alrededor de un codo que acompaña a medias a la mano, así la manga no se desliza en bloque por la pantalla.
   */
  _poseArm(name, off) {
    const model = this.model;
    const nd = model.nodes[name];
    const r = model.rest.get(name);
    if (!nd || !r) return;
    const rig = model.hasArms && model.armRig ? model.armRig[name] : null;
    if (!rig) {
      nd.position.copy(r.pos).add(off);
      return;
    }
    const P = this.def.vm.parts;
    const PA = P?.[name]; // ajustes por brazo (p. ej. Arm_R del cerrojo: casi traslación pura)
    const follow = PA?.follow ?? P?.elbowFollow ?? 0.45;
    const anchor = rig.anchor ? (PA?.anchor ?? P?.elbowAnchor ?? 0.55) : 0;
    // Mano con esqueleto que está agarrada al arma (el guardamanos se mueve con la corredera): la palma no gira sobre la
    // pieza, la que dobla es la muñeca; lo que pase de MUNECA lo gira la mano. Al soltarse gira el brazo entero.
    const B = nd.isSkinnedMesh ? nd.skeleton.bones : null;
    const suelta = B ? smooth01(Math.hypot(off.x, off.y, off.z - (name === 'Arm_L' ? this.out.pumpZ : 0)) / 0.05) : 1;
    _a1.copy(rig.hand);
    if (B) _a1.addScaledVector(B[1].position, 1 - suelta).addScaledVector(B[0].position, 1 - suelta); // articulación de la muñeca
    _a3.copy(_a1).add(off); // mano destino
    _a1.sub(rig.elbow).normalize();
    _a2.copy(rig.elbow); // codo: anclado a medias a la pose base y acompañando a medias a la mano
    if (anchor > 0) _a2.lerp(rig.anchor, anchor);
    _a2.addScaledVector(off, follow);
    // en ADS el codo se abre (el antebrazo no tapa la mira al pegar la culata a la cara)
    const ae = P?.adsElbow?.[name];
    if (ae && this._ads > 0) { _a2.x += ae[0] * this._ads; _a2.y += ae[1] * this._ads; _a2.z += ae[2] * this._ads; }
    _a2.subVectors(_a3, _a2).normalize();
    _qa.setFromUnitVectors(_a1, _a2);
    if (B) {
      const g = 2 * Math.acos(clamp(_qa.w, -1, 1));
      _qb.copy(_qa); // giro total del antebrazo
      _qa.identity().slerp(_qb, lerp(Math.max(0, 1 - MUNECA / Math.max(g, 1e-4)), 1, suelta)); // parte que gira la mano
      B[1].quaternion.copy(_qa).invert().multiply(_qb);
    }
    nd.quaternion.copy(_qa).multiply(r.quat);
    // la palma (origen del nodo) cae exactamente en el destino
    _a1.copy(rig.hand).sub(r.pos).applyQuaternion(_qa);
    nd.position.copy(rig.hand).add(off).sub(_a1);
  }

  /**
   * Gestos de las manos: los dedos y la muñeca pasan a la postura del gesto y la mano gira hasta la orientación con la que se
   * resolvió contra la pieza; la palma ya está donde manda `handL`. `gOpen` abre los dedos sobre lo que haya. En la derecha,
   * `gIdx` (y correr) saca el índice del guardamonte.
   */
  _gestures(o) {
    const L = this.model.nodes.Arm_L, G = L?.gestures;
    if (G) {
      const B = L.skeleton.bones;
      for (let i = 2; i < B.length; i++) B[i].quaternion.identity(); // 0 = la mano (gira el nodo), 1 = el antebrazo (_poseArm)
      this._mixGesture(L, B, G.mag, o.gMag);
      this._mixGesture(L, B, G.ch, o.gCh);
      if (G.libre && o.gOpen > 0) for (let i = 2; i < B.length; i++) B[i].quaternion.slerp(G.libre.q[i], o.gOpen);
    }
    const dedo = this.model.nodes.Arm_R?.gestures?.dedo;
    const w = Math.max(o.gIdx, this._corre);
    if (dedo) for (let i = 2; i < 5; i++) this.model.nodes.Arm_R.skeleton.bones[i].quaternion.identity().slerp(dedo.q[i], w);
  }

  _mixGesture(nd, B, g, w) {
    if (!g || !(w > 0)) return;
    nd.quaternion.slerp(g.quat, w);
    for (let i = 1; i < B.length; i++) B[i].quaternion.slerp(g.q[i], w); // 0 = la mano, que ya gira con el nodo
  }

  /** Posición de un nodo del arma en coordenadas de la escena del viewmodel (= mundo). */
  nodeWorld(name, out) {
    const nd = this.model?.nodes[name];
    if (!nd) return out.set(0, 0, 0);
    nd.updateWorldMatrix(true, false);
    return nd.getWorldPosition(out);
  }

  dispose() {
    this.root.removeFromParent();
  }
}
