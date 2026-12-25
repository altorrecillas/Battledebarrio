// Impactos sin muerte: la parte alcanzada acusa el golpe y vuelve a su sitio como lo haría un cuerpo (muelles amortiguados
// por partes sobre la pose ya animada), más lo que el golpe le hace al andar: un paso de recuperación y, en la pierna, cojera.
//
//   const imp = new Impactos(avatar);
//   imp.deshacer();                     antes de avatar.update(): devuelve la pose limpia que se guardó
//   avatar.update(dt, s);
//   imp.aplicar(dt);                    después: suma las sacudidas, recoloca el arma y las cajas de impacto
//   const r = imp.golpe({ dir, zona, danyo, arma, punto, distancia, explosion });
//        r.empuje    Vector3 (m/s) que el cuerpo recibe: el paso de recuperación
//        r.traspie   s durante los que las piernas no mandan del todo
//        r.cojera    0..1 con la que empieza a cojear (0 si no es en la pierna)   r.lado 'l' | 'r' | null
//   imp.limpia()                        al reaparecer
//   Si el avatar trae motor de movimiento (o cojeraPropia), la cojera la anda él: aquí solo se lleva la cuenta.
//   impulsoDe(arma, danyo, distancia)   N·s con los que un disparo empuja a un cuerpo (también lo usa el muñeco)
import * as THREE from 'three/webgpu';
import { rotateBoneWorld, solveTwoBone } from './ik.js';

const UP = new THREE.Vector3(0, 1, 0);
const _a = new THREE.Vector3();
const _b = new THREE.Vector3();
const _c = new THREE.Vector3();
const _p = new THREE.Vector3();
const _eje = new THREE.Vector3();
const _q = new THREE.Quaternion();
const _q2 = new THREE.Quaternion();
const _m = new THREE.Matrix4();
const _m2 = new THREE.Matrix4();
const _pieL = new THREE.Vector3();
const _pieR = new THREE.Vector3();
const lim = (x, a, b) => (x < a ? a : x > b ? b : x);

// Empuje por disparo a bocajarro (N·s). Mucho más que el momento real de una bala (4 N·s): en una partida el golpe
// tiene que leerse a quince metros. Con la distancia cae hasta el 60 %.
const EMPUJE = { bravo_pistol: 22, chispa_smg: 20, toro_ar: 30, trueno_sg: 64, halcon_sr: 60, knife: 26 };
export function impulsoDe(arma, danyo = 25, distancia = 10) {
  let j = EMPUJE[arma] ?? lim(12 + danyo * 0.45, 14, 60);
  if (arma === 'trueno_sg') j *= lim(danyo / 60, 0.3, 1.1); // según los perdigones que han dado
  return j * (1 - 0.4 * lim((distancia - 8) / 60, 0, 1));
}

/** Muelle vectorial amortiguado: x en rad (o m), w en rad/s. */
class Muelle {
  constructor(hz, amort, tope) { this.k = (hz * 2 * Math.PI) ** 2; this.c = 2 * amort * hz * 2 * Math.PI; this.tope = tope; this.x = new THREE.Vector3(); this.v = new THREE.Vector3(); this.vivo = false; }
  golpe(x, y, z) { this.v.x += x; this.v.y += y; this.v.z += z; const l = this.v.length(), m = this.tope * Math.sqrt(this.k) * 1.8; if (l > m) this.v.multiplyScalar(m / l); this.vivo = true; }
  paso(dt) {
    if (!this.vivo) return;
    for (let t = Math.min(dt, 0.2); t > 1e-6; t -= 1 / 120) {
      const h = Math.min(t, 1 / 120);
      this.v.addScaledVector(this.x, -this.k * h).multiplyScalar(1 / (1 + this.c * h));
      this.x.addScaledVector(this.v, h);
    }
    const l = this.x.length();
    if (l > this.tope) this.x.multiplyScalar(this.tope / l);
    if (l < 4e-4 && this.v.lengthSq() < 1e-4) { this.vivo = false; this.x.set(0, 0, 0); this.v.set(0, 0, 0); }
  }
  cero() { this.x.set(0, 0, 0); this.v.set(0, 0, 0); this.vivo = false; }
}

const TOCADOS = ['pelvis', 'spine_01', 'spine_02', 'spine_03', 'neck_01', 'Head', 'clavicle_l', 'clavicle_r', 'upperarm_l', 'upperarm_r', 'lowerarm_l', 'lowerarm_r', 'thigh_l', 'thigh_r', 'calf_l', 'calf_r', 'foot_l', 'foot_r'];

export class Impactos {
  constructor(avatar) {
    this.avatar = avatar;
    this.tronco = new Muelle(2.3, 0.5, 0.36); // giro del tronco (vector de giro en el mundo)
    this.cabeza = new Muelle(3, 0.45, 0.45);
    this.brazo = { l: new Muelle(2.1, 0.5, 0.75), r: new Muelle(2.4, 0.55, 0.5) };
    this.pierna = { l: new Muelle(2.0, 0.6, 0.09), r: new Muelle(2.0, 0.6, 0.09) }; this._cede = [0, 0]; // m que cede cada rodilla (en y)
    this.cojera = 0; // 0..1
    this.lado = null;
    this._dura = 3;
    this._q = new Float32Array(TOCADOS.length * 4);
    this._pel = new THREE.Vector3();
    this._puesto = false;
    this._pisa = 0;
    this.res = { empuje: new THREE.Vector3(), traspie: 0, cojera: 0, lado: null };
  }

  get activo() {
    return this.tronco.vivo || this.cabeza.vivo || this.brazo.l.vivo || this.brazo.r.vivo || this.pierna.l.vivo || this.pierna.r.vivo || (this.cojera > 0.02 && !this.avatar?.cojeraPropia && !this.avatar?.motor);
  }

  limpia() {
    this.deshacer();
    for (const m of [this.tronco, this.cabeza, this.brazo.l, this.brazo.r, this.pierna.l, this.pierna.r]) m.cero();
    this.cojera = 0; this.lado = null; this._pisa = 0; this._cede[0] = this._cede[1] = 0;
  }

  /** Lado del cuerpo más cercano al punto del impacto. */
  _lado(punto, l, r) {
    const b = this.avatar.b;
    if (!punto) return Math.random() < 0.5 ? 'l' : 'r';
    const d = (n) => _c.setFromMatrixPosition(b[n].matrixWorld).distanceToSquared(punto);
    return Math.min(d(l[0]), d(l[1])) < Math.min(d(r[0]), d(r[1])) ? 'l' : 'r';
  }

  golpe({ dir, zona = 'torso', danyo = 20, arma = null, punto = null, distancia = 10, explosion = false } = {}) {
    const R = this.res;
    R.empuje.set(0, 0, 0); R.traspie = 0; R.cojera = 0; R.lado = null;
    const av = this.avatar;
    if (!dir || av?.dead) return R;
    const J = explosion ? lim(danyo * 1.1, 15, 80) : impulsoDe(arma, danyo, distancia);
    const k = J / 30; // 1 = fusil de asalto de cerca
    const dl = Math.hypot(dir.x, dir.z) || 1;
    const dx = dir.x / dl, dz = dir.z / dl;
    // empujar algo hacia d es girarlo alrededor de (arriba × d)
    const ex = dz, ez = -dx;
    const azar = 0.85 + Math.random() * 0.3;
    const g = k * azar;
    let paso = (0.42 + (danyo > 40 ? 0.25 : 0)) * k;
    if (zona === 'head') {
      this.cabeza.golpe(ex * 8 * g, (Math.random() - 0.5) * 6 * g, ez * 8 * g);
      this.tronco.golpe(ex * 3.2 * g, 0, ez * 3.2 * g);
      paso *= 0.7;
    } else if (zona === 'arm' || zona === 'leg') {
      const brazo = zona === 'arm';
      const l = brazo ? this._lado(punto, ['upperarm_l', 'lowerarm_l'], ['upperarm_r', 'lowerarm_r']) : this._lado(punto, ['thigh_l', 'calf_l'], ['thigh_r', 'calf_r']);
      const s = l === 'l' ? 1 : -1; // el hombro izquierdo empujado hacia atrás gira el tronco a la izquierda
      const yaw = av?.root.rotation.y ?? 0;
      const atras = -(dx * -Math.sin(yaw) + dz * -Math.cos(yaw)); // 1 = el golpe viene de frente
      if (brazo) {
        this.brazo[l].golpe(ex * 7 * g, s * atras * 4 * g, ez * 7 * g);
        this.tronco.golpe(ex * 2.2 * g, s * atras * 5.5 * g, ez * 2.2 * g);
        paso *= 0.6;
      } else {
        this.pierna[l].golpe(0, -(0.75 + 0.45 * g), 0);
        this.tronco.golpe(ex * -2.2 * g, 0, ez * -2.2 * g); // las piernas se van y el tronco se queda
        R.lado = this.lado = l;
        R.cojera = lim(0.45 + danyo / 60, 0.5, 1);
        this.cojera = Math.max(this.cojera, R.cojera);
        this._dura = lim(1.8 + danyo / 18, 2, 4.2);
        paso *= 0.75;
      }
    } else {
      // tronco: se dobla con el golpe y gira según lo descentrado que haya dado
      let giro = (Math.random() - 0.5) * 0.12;
      if (punto && av?.b && !explosion) { _a.setFromMatrixPosition(av.b.spine_03.matrixWorld); giro = lim((punto.z - _a.z) * dx - (punto.x - _a.x) * dz, -0.2, 0.2); }
      this.tronco.golpe(ex * 6 * g, giro * 40 * g, ez * 6 * g);
      this.cabeza.golpe(ex * -4.2 * g, 0, ez * -4.2 * g); // la cabeza llega tarde
      const c = 0.2 + 0.26 * g;
      this.pierna.l.golpe(0, -c, 0); this.pierna.r.golpe(0, -c, 0);
    }
    paso = lim(paso, 0, 1.25);
    if (paso > 0.22) { R.empuje.set(dx * paso, 0, dz * paso); R.traspie = lim(0.2 + 0.14 * k, 0.2, 0.42); }
    return R;
  }

  /** Devuelve los huesos a la pose de la animación. Hay que llamarlo antes de cada avatar.update(). */
  deshacer() {
    if (!this._puesto) return;
    this._puesto = false;
    const b = this.avatar.b;
    for (let i = 0; i < TOCADOS.length; i++) b[TOCADOS[i]]?.quaternion.fromArray(this._q, i * 4);
    b.pelvis.position.copy(this._pel);
  }

  /** Suma las sacudidas a la pose recién animada. `ver` = false: solo avanzan los muelles. */
  aplicar(dt, ver = true) {
    if (this.cojera > 0) { this.cojera = Math.max(0, this.cojera - dt / this._dura); if (this.cojera === 0) this.lado = null; }
    const { tronco, cabeza, brazo, pierna } = this;
    tronco.paso(dt); cabeza.paso(dt); brazo.l.paso(dt); brazo.r.paso(dt); pierna.l.paso(dt); pierna.r.paso(dt);
    const av = this.avatar;
    if (!ver || !av || av.dead || !this.activo) return;
    const b = av.b;
    for (let i = 0; i < TOCADOS.length; i++) b[TOCADOS[i]]?.quaternion.toArray(this._q, i * 4);
    this._pel.copy(b.pelvis.position);
    this._puesto = true;
    const arma = av.weapon?.root;
    if (arma) { b.hand_r.updateWorldMatrix(true, false); _m.copy(b.hand_r.matrixWorld).invert().multiply(arma.matrixWorld);
      if (brazo.r.vivo) { b.hand_l.updateWorldMatrix(true, false); _m2.copy(arma.matrixWorld).invert().multiply(b.hand_l.matrixWorld); } // la izquierda, desde el arma
    } // el arma, vista desde la mano

    // ---- piernas: la cadera baja y los pies se quedan donde estaban
    // (con un pelo de retraso: la rodilla casi recta se dobla muy deprisa con poco que baje la cadera)
    const kc = 1 - Math.exp(-dt * 26), C = this._cede;
    C[0] += (-Math.min(0, pierna.l.x.y) - C[0]) * kc; C[1] += (-Math.min(0, pierna.r.x.y) - C[1]) * kc;
    let bajaL = C[0], bajaR = C[1];
    if (this.cojera > 0.02 && !av.cojeraPropia && !av.motor) { // cojera: al cargar el peso en la pierna mala, la rodilla cede y el tronco se vence
      const malo = this.lado === 'l' ? b.foot_l : b.foot_r, bueno = this.lado === 'l' ? b.foot_r : b.foot_l;
      malo.getWorldPosition(_a); bueno.getWorldPosition(_b);
      const pisa = lim((_b.y - _a.y) / 0.08 + 0.4, 0, 1);
      this._pisa += (pisa - this._pisa) * (1 - Math.exp(-14 * dt));
      const c = 0.045 * this.cojera * this._pisa;
      if (this.lado === 'l') bajaL += c; else bajaR += c;
    } else this._pisa = 0;
    const baja = Math.max(bajaL, bajaR);
    if (baja > 1e-3) {
      b.foot_l.getWorldPosition(_pieL); b.foot_r.getWorldPosition(_pieR);
      b.foot_l.getWorldQuaternion(_q); b.foot_r.getWorldQuaternion(_q2);
      b.pelvis.getWorldPosition(_p); _p.y -= baja;
      b.pelvis.parent.worldToLocal(_p); b.pelvis.position.copy(_p);
      // la cadera se vence hacia la pierna que cede
      const yaw = av.root.rotation.y;
      _eje.set(-Math.sin(yaw), 0, -Math.cos(yaw)); // adelante
      const vence = lim((bajaR - bajaL) * 2.2, -0.16, 0.16);
      if (Math.abs(vence) > 1e-3) { gira(b.pelvis, _eje, vence); gira(b.spine_01, _eje, -vence * 0.55); }
      for (const [mu, ge, pi, d, o] of [[b.thigh_l, b.calf_l, b.foot_l, _pieL, _q], [b.thigh_r, b.calf_r, b.foot_r, _pieR, _q2]]) {
        mu.getWorldPosition(_a); ge.getWorldPosition(_b);
        _c.addVectors(_a, d).multiplyScalar(0.5); _c.subVectors(_b, _c);
        _c.addScaledVector(_eje, 0.03); // con la pierna recta manda el frente; sin salto al empezar a doblarla
        _c.normalize().multiplyScalar(0.5).add(_b);
        solveTwoBone(mu, ge, pi, d, _c, 1);
        pi.parent.getWorldQuaternion(QP); pi.quaternion.copy(QP.invert().multiply(o));
      }
    }
    // ---- tronco: repartido por la columna; brazos y arma van con él
    if (tronco.vivo) { rota(b.spine_01, tronco.x, 0.27); rota(b.spine_02, tronco.x, 0.34); rota(b.spine_03, tronco.x, 0.39); }
    if (cabeza.vivo) { rota(b.neck_01, cabeza.x, 0.42); rota(b.Head, cabeza.x, 0.58); }
    if (brazo.r.vivo) { rota(b.upperarm_r, brazo.r.x, 0.55); rota(b.lowerarm_r, brazo.r.x, 0.3); }
    if (arma) {
      b.hand_r.updateWorldMatrix(true, false);
      arma.matrix.multiplyMatrices(b.hand_r.matrixWorld, _m);
      arma.matrixWorld.copy(arma.matrix);
      if (brazo.r.vivo && b.hand_l) { // la izquierda sigue en el guardamanos: donde estaba respecto al arma
        _a.setFromMatrixPosition(_m2.premultiply(arma.matrixWorld));
        b.lowerarm_l.updateWorldMatrix(true, false);
        _b.setFromMatrixPosition(b.lowerarm_l.matrixWorld).addScaledVector(UP, -0.3);
        solveTwoBone(b.upperarm_l, b.lowerarm_l, b.hand_l, _a, _b, 1);
      }
    }
    if (brazo.l.vivo) { rota(b.upperarm_l, brazo.l.x, 0.75); rota(b.lowerarm_l, brazo.l.x, 0.45); }
    av.correctores?.();
    av.model.updateMatrixWorld(true);
    av._updateHitboxes?.();
  }
}

const QP = new THREE.Quaternion();
function gira(h, eje, a) { _q3.setFromAxisAngle(eje, a); rotateBoneWorld(h, _q3, false); }
const _q3 = new THREE.Quaternion();
function rota(h, x, k) {
  const a = x.length();
  if (!h || a * k < 1e-4) return;
  _eje.copy(x).multiplyScalar(1 / a);
  gira(h, _eje, a * k);
}
