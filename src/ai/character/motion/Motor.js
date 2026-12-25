// Une el motor de movimiento con el esqueleto del soldado: lee el reposo de los huesos, mueve Locomotor y CapaArma y escribe
// rotaciones, dedos, arma, cargador, huesos auxiliares (giro, correctores, equipo que cuelga) y la raíz visible.
// No importa three.js: usa los objetos que recibe (sirve igual en Node para las pruebas).
import { clamp, envuelve, qMul, qInvMul, qRot, qRotInv, qEje, qLog, qExp, qMezcla, qNorm, qGiroEje } from './mate.js';
import { Reposo, ROL, H, NR } from './Cuerpo.js';
import { Locomotor } from './Locomotor.js';
import { CapaArma, manoAnatomica } from './CapaArma.js';
import { agarre } from './armas3p.js';

const DEDO = ['index', 'middle', 'ring', 'pinky', 'thumb'];
const _q = new Float64Array(4), _q2 = new Float64Array(4), _q3 = new Float64Array(4), _v = new Float64Array(3), _w = new Float64Array(3);
const PI_Y = Float64Array.of(0, 1, 0, 0);
const _moldes = new WeakMap(); // por base: reposo, adaptador, manos… comunes a los soldados del mismo esqueleto

const arr4 = (q) => Float64Array.of(q.x, q.y, q.z, q.w);
const arr3 = (v) => Float64Array.of(v.x, v.y, v.z);

/** Medidas del esqueleto: todos los huesos en reposo, en el espacio del modelo. Hay que llamarlo antes de animar nada. */
function molde(base, model, bones) {
  let M = _moldes.get(base);
  if (M) return M;
  const rep = {};
  for (const n of ROL) rep[n] = { q: arr4(bones[n].quaternion), t: arr3(bones[n].position) };
  // todo lo que hay entre el modelo y la pelvis
  const raiz = { q: Float64Array.of(0, 0, 0, 1), t: new Float64Array(3) };
  const cad = [];
  for (let o = bones.pelvis.parent; o && o !== model; o = o.parent) cad.unshift(o);
  for (const o of cad) { qRot(_v, 0, raiz.q, 0, arr3(o.position), 0); for (let i = 0; i < 3; i++) raiz.t[i] += _v[i]; qMul(raiz.q, 0, raiz.q, 0, arr4(o.quaternion), 0); }
  const R = new Reposo(rep, raiz);
  const adap = base.adaptador(rep, raiz.q);
  const manos = [0, 1].map((l) => {
    const s = l ? '_r' : '_l', p = (n) => arr3(bones[n + s].position);
    return manoAnatomica(l, p('index_01'), p('middle_01'), p('pinky_01'));
  });
  // ojo derecho respecto a la cabeza, en ejes del cuerpo
  const ojo = Float64Array.of(-0.03, 0.045, 0.085);
  if (bones.eye_r) { const e = arr3(bones.eye_r.position); qRot(ojo, 0, R.G, H.Head * 4, e, 0); }
  const dedos = [0, 1].map((l) => DEDO.map((d) => [1, 2, 3].map((k) => { const b = bones[`${d}_0${k}${l ? '_r' : '_l'}`]; return b ? arr4(b.quaternion) : null; })));
  // huesos auxiliares que existan
  const aux = [];
  for (const [n, b] of Object.entries(bones)) {
    let m;
    const r = { n, q: arr4(b.quaternion), t: arr3(b.position), tipo: null };
    if ((m = /^(upperarm|lowerarm|thigh|calf)_twist_0(\d)_([lr])$/.exec(n))) { r.tipo = 'giro'; r.de = m[1]; r.k = +m[2]; r.s = m[3]; }
    else if ((m = /^corr_(elbow|knee|shoulder|hip)_([lr])$/.exec(n))) { r.tipo = 'corr'; r.de = { elbow: 'lowerarm_', knee: 'calf_', shoulder: 'upperarm_', hip: 'thigh_' }[m[1]] + m[2]; }
    else if (n.startsWith('jig_')) r.tipo = 'jig';
    if (r.tipo) aux.push(r);
  }
  M = { rep, raiz, R, adap, manos, ojo, dedos, aux };
  _moldes.set(base, M);
  return M;
}

export class Motor {
  /** av: SoldierAvatar con inst.bones y model en reposo. */
  constructor(av, base, { semilla = (Math.random() * 1e6) | 0, jig = null, agarres = null } = {}) {
    this.av = av; this.agarres = agarres;
    const b = (this.b = av.b);
    const M = (this.M = molde(base, av.model, b));
    const z = Math.sin(semilla * 91.7 + 3.1) * 9631.7;
    this.escala = 1 + ((z - Math.floor(z)) * 2 - 1) * 0.035; // estatura ±3,5 %
    av.model.scale.setScalar(this.escala);
    this.loco = new Locomotor(base, M.R, { escala: this.escala, adap: M.adap, semilla });
    this.loco.cadencia = 1 + (Math.sin(semilla * 17.3) * 0.5) * 0.08;
    this.capa = new CapaArma(this.loco.c, M.manos, M.ojo, semilla % 997);
    this.hueso = ROL.map((n) => b[n]);
    this.falange = [0, 1].map((l) => DEDO.map((d) => [1, 2, 3].map((k) => b[`${d}_0${k}${l ? '_r' : '_l'}`] || null)));
    this.jig = M.aux.filter((a) => a.tipo === 'jig').map((a) => ({ a, b: b[a.n], ...{ hz: 2.4, amort: 0.28, tope: 0.35 }, ...(jig?.[a.n] || {}), x: 0, z: 0, vx: 0, vz: 0, p: null, v: [0, 0, 0] }));
    for (const j of this.jig) { j.i = -1; for (let o = j.b.parent; o && j.i < 0; o = o.parent) j.i = ROL.indexOf(o.name); }
    // de quién se lee cada auxiliar, resuelto una vez y no en cada fotograma
    this.aux = M.aux.filter((a) => a.tipo !== 'jig').map((a) => {
      const corr = a.tipo === 'corr', lejano = !corr && a.de === 'lowerarm', hijo = corr ? a.de : lejano ? `hand_${a.s}` : `${a.de}_${a.s}`, r = M.rep[hijo].q;
      return { a, b: b[a.n], corr, lejano, h: b[hijo].quaternion, r, ri: Float64Array.of(-r[0], -r[1], -r[2], r[3]), f: lejano ? (a.k === 1 ? 0.34 : 0.67) : -0.6 };
    });
    this.dq = [0, 1].map(() => new Float64Array(60)); this.dAnt = [0, 1].map(() => new Float64Array(20).fill(NaN)); // dedos ya calculados
    this.x = { x: 0, y: 0, z: 0, yaw: 0 };                    // raíz visible
    this.armaP = new Float64Array(3); this.armaQ = Float64Array.of(0, 0, 0, 1); // respecto a la raíz visible, mirando a -Z
    this.magP = new Float64Array(3); this.magQ = Float64Array.of(0, 0, 0, 1);
    this.vyAnt = 0; this.yAnt = 0; this.ay = 0; this.pAnt = 0.95;
    this.eL = { x: 0, y: 0, z: 0, vx: 0, vz: 0, yaw: 0, apunta: 0, agachado: false, esprinta: false, enSuelo: true, n: null, suelo: null, tray: null, cojera: 0, lado: null, lejos: 0 };
    this.eC = { yaw: 0, aimYaw: 0, aimPitch: 0, apunta: 0, esprinta: false, agachado: false, rapidez: 0, wy: 0, ay: 0, asomo: 0, cojera: 0, lejos: 0, frena: 0, arranca: 0, fase: 0, saldra: 0 };
  }

  arma(id, tpl) { this.capa.coge(agarre(id, tpl, this.agarres)); this.def = tpl?.def; }

  reinicia() { this.loco.primera = true; this.capa.reinicia(); this.ay = 0; for (const j of this.jig) { j.x = j.z = j.vx = j.vz = 0; j.p = null; } }

  /** s: el estado de SoldierAvatar.update · suelo: (x, z) → altura o null · lejos 0..2 */
  update(dt, s, suelo, lejos) {
    const e = this.eL, L = this.loco, C = this.capa;
    e.x = s.position.x; e.y = s.position.y; e.z = s.position.z; e.vx = s.velocity.x; e.vz = s.velocity.z;
    e.yaw = s.yaw; e.apunta = s.aiming ?? 0; e.agachado = !!s.crouch; e.esprinta = !!s.sprint; e.enSuelo = s.onGround !== false;
    e.n = s.groundNormal || null; e.suelo = suelo; e.tray = s.trayectoria || null; e.cojera = s.cojera || 0; e.lado = s.ladoCojo; e.lejos = lejos;
    L.paso(dt, e);
    // aceleración vertical del cuerpo: el arma y el equipo pesan
    const c = L.c, y = c.P[1] + L.y;
    if (dt > 0) {
      const v = clamp((y - this.yAnt) / dt, -4, 4), a = clamp((v - this.vyAnt) / dt, -25, 25);
      this.ay += (a - this.ay) * (1 - Math.exp(-dt * 25)); this.vyAnt = v;
    }
    this.yAnt = y;
    const k = this.eC;
    k.yaw = L.yaw; k.aimYaw = s.aimYaw; k.aimPitch = s.aimPitch; k.apunta = e.apunta; k.esprinta = e.esprinta; k.agachado = e.agachado;
    k.rapidez = L.rap; k.wy = L.wy; k.ay = this.ay; k.asomo = s.asomo || 0; k.cojera = e.cojera; k.lejos = lejos;
    k.frena = L.frena; k.arranca = L.arranca; k.saldra = e.tray ? Math.max(Math.abs(e.tray.vel[4]), Math.abs(e.tray.vel[5])) : 0;
    k.fase = clamp((c.P[H.foot_l * 3 + 2] - c.P[H.foot_r * 3 + 2]) / (0.62 * c.e), -1, 1); // + = pie izquierdo delante
    C.paso(dt, k);
    this._escribe(lejos);
    this.correctores();
    if (this.jig.length && lejos === 0) this._cuelga(dt);
  }

  _escribe(lejos) {
    const L = this.loco, c = L.c, E = this.escala, R = this.M;
    c.locales();
    for (let i = 0; i < NR; i++) { ponQ(this.hueso[i].quaternion, c.L, i * 4); }
    // pelvis: del espacio del cuerpo al de su padre
    _v[0] = c.p[0] / E - R.raiz.t[0]; _v[1] = c.p[1] / E - R.raiz.t[1]; _v[2] = c.p[2] / E - R.raiz.t[2];
    qRotInv(_v, 0, R.raiz.q, 0, _v, 0);
    this.b.pelvis.position.set(_v[0], _v[1], _v[2]);
    if (lejos < 2) {
      for (let l = 0; l < 2; l++) {
        // la mano casi siempre está cerrada igual: los giros de los dedos solo se rehacen cuando cambian
        const D = this.capa.dedos[l], A = this.dAnt[l], O = this.dq[l];
        let igual = true;
        for (let i = 0; i < 20; i++) if (A[i] !== D[i]) { A[i] = D[i]; igual = false; }
        for (let f = 0; f < 5; f++) for (let j = 0; j < 3; j++) {
          const h = this.falange[l][f][j], r = R.dedos[l][f][j], o = (f * 3 + j) * 4;
          if (!h) continue;
          if (!igual) {
            qEje(_q, 0, 1, 0, 0, D[f * 3 + j]);
            if (j === 0 && D[15 + f]) { qEje(_q2, 0, 0, 0, 1, D[15 + f]); qMul(_q, 0, _q2, 0, _q, 0); }
            qMul(O, o, r, 0, _q, 0);
          }
          ponQ(h.quaternion, O, o);
        }
      }
    }
    this.x.x = L.x; this.x.y = L.y; this.x.z = L.z; this.x.yaw = L.yaw;
    // arma y cargador: del cuerpo (mira a +Z) a la raíz visible (mira a -Z)
    const W = this.capa.arma;
    qRot(this.armaP, 0, PI_Y, 0, W.p, 0); qMul(this.armaQ, 0, PI_Y, 0, W.q, 0); qNorm(this.armaQ, 0);
    if (this.capa.cargador === 1) { const G = this.capa.mag; qRot(this.magP, 0, PI_Y, 0, G.p, 0); qMul(this.magQ, 0, PI_Y, 0, G.q, 0); qNorm(this.magQ, 0); }
  }

  /** Huesos auxiliares a partir de las rotaciones locales de los principales (vale también con el muñeco articulado). */
  correctores() {
    if (!this.aux.length) return;
    for (const x of this.aux) {
      const p = x.h; _q2[0] = p.x; _q2[1] = p.y; _q2[2] = p.z; _q2[3] = p.w;
      if (x.corr) {
        qInvMul(_q2, 0, x.r, 0, _q2, 0);                      // giro del hueso respecto a su reposo
        _q3[0] = _q3[1] = _q3[2] = 0; _q3[3] = 1; qMezcla(_q2, 0, _q3, 0, _q2, 0, 0.5);
      } else {
        // giro alrededor del hueso: el antebrazo acompaña a la mano; brazo, muslo y gemelo deshacen parte del suyo junto a la raíz
        if (x.lejano) qMul(_q3, 0, _q2, 0, x.ri, 0);          // en ejes del padre
        else qInvMul(_q3, 0, x.r, 0, _q2, 0);                 // en ejes propios
        qEje(_q2, 0, 0, 1, 0, clamp(qGiroEje(_q3, 0, 0, 1, 0), -2.4, 2.4) * x.f);
      }
      qMul(_q, 0, x.a.q, 0, _q2, 0);
      ponQ(x.b.quaternion, _q, 0);
    }
  }

  /** Equipo que cuelga: péndulo amortiguado movido por la aceleración del hueso del que cuelga. */
  _cuelga(dt) {
    if (!(dt > 0)) return;
    const c = this.loco.c, L = this.loco, sy = Math.sin(L.yaw), cy = Math.cos(L.yaw), h = Math.min(dt, 0.05);
    for (const j of this.jig) {
      const i = j.i;
      if (i < 0) continue;
      // punto de enganche en el mundo
      const p = j.b.position; _w[0] = p.x * this.escala; _w[1] = p.y * this.escala; _w[2] = p.z * this.escala;
      qRot(_v, 0, c.G, i * 4, _w, 0);
      const bx = c.P[i * 3] + _v[0], by = c.P[i * 3 + 1] + _v[1], bz = c.P[i * 3 + 2] + _v[2];
      const wx = L.x - cy * bx - sy * bz, wy = L.y + by, wz = L.z + sy * bx - cy * bz;
      if (!j.p) { j.p = [wx, wy, wz]; j.v = [0, 0, 0]; continue; }
      const vx = (wx - j.p[0]) / dt, vy = (wy - j.p[1]) / dt, vz = (wz - j.p[2]) / dt;
      const ax = clamp((vx - j.v[0]) / dt, -30, 30), az = clamp((vz - j.v[2]) / dt, -30, 30);
      j.p = [wx, wy, wz]; j.v = [vx, vy, vz];
      // a ejes del cuerpo
      const al = -cy * ax + sy * az, af = -sy * ax - cy * az, w = 2 * Math.PI * j.hz, n = Math.max(1, Math.ceil(h * 120)), g = h / n;
      for (let q = 0; q < n; q++) {
        j.vx += (-w * w * (j.x + af * 0.055) - 2 * j.amort * w * j.vx) * g; j.x += j.vx * g;
        j.vz += (-w * w * (j.z - al * 0.055) - 2 * j.amort * w * j.vz) * g; j.z += j.vz * g;
      }
      j.x = clamp(j.x, -j.tope, j.tope); j.z = clamp(j.z, -j.tope, j.tope);
      // giro en ejes del cuerpo llevado al padre del hueso (el padre directo es uno de los principales)
      _w[0] = -j.x; _w[1] = 0; _w[2] = j.z; qExp(_q, 0, _w, 0);
      qInvMul(_q2, 0, c.G, i * 4, _q, 0); qMul(_q2, 0, _q2, 0, c.G, i * 4);
      qMul(_q, 0, _q2, 0, j.a.q, 0);
      j.b.quaternion.set(_q[0], _q[1], _q[2], _q[3]);
    }
  }
}

/** Pone un cuaternión sin rehacer los ángulos de Euler del hueso (nadie los lee, y su trigonometría costaba más que la pose). */
export function ponQ(q, a, i) { q._x = a[i]; q._y = a[i + 1]; q._z = a[i + 2]; q._w = a[i + 3]; }
void envuelve; void qLog;
