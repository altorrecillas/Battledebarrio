// Muñeco articulado para las muertes: sólidos rígidos con XPBD (Müller y otros, 2020) contra la malla de colisión.
//
//   const muneco = new Ragdoll(collision);
//   Ragdoll.observa(avatar, dt)                        tras cada pose animada: guarda las dos últimas para saber la velocidad
//   muneco.start(avatar, { impulso, punto, hueso, explosion, velocidad, normalSuelo, tono, estilo, mochila })
//        impulso    Vector3 en N·s (dirección de la bala × fuerza)      punto   Vector3 del impacto (mundo; opcional)
//        hueso      nombre del hueso alcanzado ('spine_03', 'thigh_l'…) o zona ('head' | 'torso' | 'arm' | 'leg')
//        explosion  { posicion: Vector3, fuerza (N·s a 1 m), radio }    velocidad  Vector3 del cuerpo (y = null: la que lleve la animación)
//        estilo     'herida' | 'suelo' | 'lacio' (si falta, se elige)   tono   multiplicador de la duración del tono (1)
//   muneco.update(dt) → true mientras se mueve           escribe los huesos y el arma del avatar
//   muneco.quieto, muneco.centro (Vector3 de la pelvis), muneco.golpes [{ punto, fuerza, que }] del último update
//   muneco.dispose()                                     devuelve los huesos a como estaban (reaparición)
//
//   GrupoMunecos(collision, max = 4): reparte muñecos entre los cadáveres y congela el más asentado si no quedan.
//
// 16 piezas (pelvis, abdomen, pecho, cabeza y brazo, antebrazo, mano, muslo, pierna y pie de cada lado) y el arma. Cada pieza lleva
// su masa con el equipo, inercia de cápsula y esferas de contacto. Las articulaciones tienen eje, giro y vaivén limitados según la
// anatomía, medidos desde la postura de enlace del esqueleto (no dependen de los ejes locales de los huesos, solo de sus nombres).
// Al morir los músculos aún tiran (tono): sujetan la postura, las rodillas ceden primero, las manos van a la herida o al suelo, y en
// 0,2-0,6 s queda flojo. Sin asignaciones por fotograma.
import * as THREE from 'three/webgpu';

const RAD = Math.PI / 180;
const G = 9.81;
const SUB = 1 / 540; // paso de integración (s); 9 por fotograma a 60 fps
const MAX_SUB = 27; // como mucho 50 ms por llamada: si el juego se para, la caída se ralentiza en vez de estallar
const VMAX = 13, WMAX = 24;
const RATIO_ROCE = 0.75;

// ------------------------------------------------------------------------------------------------ definición del cuerpo
// Coordenadas en la postura de enlace del modelo: x = izquierda, y = arriba, z = delante (m). [x, y, z, radio]
const LADO = (l) => (l === 'l' ? 1 : -1);
const LADOS = ['l', 'r'];
const AMORTIGUA = 80; // 1/s: cuánto frena el tejido lo que el tronco rebota hacia arriba
const PIEZAS = [
  { id: 'pelvis', hueso: 'pelvis', padre: -1, masa: 15, eje: [0, 1, 0], largo: 0.2, r: 0.14, com: [0, 0.95, 0], esf: [[0.08, 0.935, -0.025, 0.12], [-0.08, 0.935, -0.025, 0.12], [0, 0.965, 0.045, 0.11]] },
  { id: 'abdomen', hueso: 'spine_01', padre: 0, masa: 11, eje: [0, 1, 0], largo: 0.2, r: 0.14, com: [0, 1.12, 0.02], esf: [[0.07, 1.1, 0.06, 0.11], [-0.07, 1.1, 0.06, 0.11], [0, 1.1, -0.02, 0.1]] },
  { id: 'pecho', hueso: 'spine_03', padre: 1, masa: 29, eje: [0, 1, 0], largo: 0.36, r: 0.17, com: [0, 1.31, 0.01], esf: [[0.08, 1.15, 0.1, 0.105], [-0.08, 1.15, 0.1, 0.105], [0.08, 1.38, 0.09, 0.1], [-0.08, 1.38, 0.09, 0.1], [0.09, 1.15, -0.065, 0.11], [-0.09, 1.15, -0.065, 0.11], [0.09, 1.4, -0.06, 0.11], [-0.09, 1.4, -0.06, 0.11]] },
  { id: 'cabeza', hueso: 'Head', ancla: 'neck_01', padre: 2, masa: 6.8, eje: [0, 1, 0], largo: 0.12, r: 0.11, com: [0, 1.69, 0.035], esf: [[0, 1.71, 0.02, 0.115], [0, 1.625, 0.09, 0.062], [0.09, 1.66, 0.03, 0.05], [-0.09, 1.66, 0.03, 0.05]] },
];
for (const l of ['l', 'r']) {
  const s = LADO(l);
  const k = PIEZAS.length;
  PIEZAS.push(
    { id: 'brazo_' + l, hueso: 'upperarm_' + l, fin: 'lowerarm_' + l, padre: 2, masa: 2.9, r: 0.055, esf: [[s * 0.199, 1.433, 0.018, 0.075], [s * 0.369, 1.239, 0.016, 0.05]] },
    { id: 'antebrazo_' + l, hueso: 'lowerarm_' + l, fin: 'hand_' + l, padre: k, masa: 1.7, r: 0.045, esf: [[s * 0.437, 1.174, 0.113, 0.046], [s * 0.5, 1.112, 0.204, 0.037]] },
    { id: 'mano_' + l, hueso: 'hand_' + l, fin: 'middle_01_' + l, padre: k + 1, masa: 0.85, r: 0.04, com: [s * 0.535, 1.07, 0.27], esf: [[s * 0.532, 1.078, 0.258, 0.034], [s * 0.565, 1.03, 0.335, 0.022]] },
    { id: 'muslo_' + l, hueso: 'thigh_' + l, fin: 'calf_' + l, padre: 0, masa: 10.5, r: 0.085, esf: [[s * 0.128, 0.77, 0.01, 0.087], [s * 0.151, 0.546, 0.042, 0.07]] },
    { id: 'pierna_' + l, hueso: 'calf_' + l, fin: 'foot_' + l, padre: k + 3, masa: 4.2, r: 0.06, esf: [[s * 0.169, 0.385, 0.02, 0.063], [s * 0.2, 0.105, 0.012, 0.051]] },
    { id: 'pie_' + l, hueso: 'foot_' + l, fin: 'ball_' + l, padre: k + 4, masa: 1.9, r: 0.045, com: [s * 0.203, 0.055, 0.06], esf: [[s * 0.2, 0.038, -0.022, 0.038], [s * 0.172, 0.032, 0.13, 0.032], [s * 0.234, 0.032, 0.125, 0.032], [s * 0.206, 0.03, 0.185, 0.03]] },
  );
}
const NP = PIEZAS.length; // 16
const NB = NP + 1; // + arma
const ARMA = NP;
const ID = Object.fromEntries(PIEZAS.map((p, i) => [p.id, i]));
const PIE = [ID.pie_l, ID.pie_r], PIERNA = [ID.pierna_l, ID.pierna_r];
const DE_HUESO = {}; // hueso → pieza, también los intermedios
PIEZAS.forEach((p, i) => { DE_HUESO[p.hueso] = i; });
Object.assign(DE_HUESO, { spine_02: 1, neck_01: 3, head: 3, torso: 2, clavicle_l: 2, clavicle_r: 2, ball_l: ID.pie_l, ball_r: ID.pie_r, root: 0 });

// Articulación de cada pieza con su padre. giro: alrededor del eje principal [mín, máx]; a y b: vaivén (elipse de cuadrantes) sobre los
// otros dos ejes. 'bisagra': el eje principal es el de flexión y el vaivén se mide ya flexionado. Grados. par: N·m del músculo con tono
// pleno; freno: roce interno (N·m·s); cede: segundos que tarda en aflojarse.
const J = {
  abdomen: { eje: 'arriba', giro: [-22, 22], a: [-14, 34], b: [-18, 18], par: 190, freno: 7, cede: 0.36 },
  pecho: { eje: 'arriba', giro: [-24, 24], a: [-12, 32], b: [-16, 16], par: 170, freno: 7, cede: 0.38 },
  cabeza: { eje: 'arriba', giro: [-62, 62], a: [-42, 46], b: [-34, 34], par: 26, freno: 1.0, cede: 0.4 },
  brazo: { eje: 'largo', giro: [-75, 75], a: [-48, 112], b: [-52, 96], par: 46, freno: 1.5, cede: 0.18 },
  antebrazo: { bisagra: 'codo', giro: [-44, 98], a: [-34, 34], b: [-6, 6], par: 34, freno: 0.8, cede: 0.19 },
  mano: { eje: 'largo', giro: [-72, 72], a: [-58, 58], b: [-26, 26], par: 7, freno: 0.22, cede: 0.25 },
  muslo: { eje: 'largo', giro: [-34, 34], a: [-112, 18], b: [-24, 42], par: 170, freno: 5, cede: 0.22 },
  pierna: { bisagra: 'rodilla', giro: [-7, 138], a: [-7, 7], b: [-4, 4], par: 150, freno: 3, cede: 0.21 },
  pie: { bisagra: 'tobillo', giro: [-24, 44], a: [-16, 16], b: [-16, 16], par: 80, freno: 1.2, cede: 0.17 },
};
// Choques entre piezas: segmento contra segmento, con el radio algo menor que el visible
const PARES = [
  ['pierna_l', 'pierna_r'], ['muslo_l', 'muslo_r'], ['pie_l', 'pierna_r'], ['pie_r', 'pierna_l'], ['pie_l', 'pie_r'],
  ['antebrazo_l', 'pecho'], ['antebrazo_r', 'pecho'], ['antebrazo_l', 'abdomen'], ['antebrazo_r', 'abdomen'], ['antebrazo_l', 'pelvis'], ['antebrazo_r', 'pelvis'],
  ['mano_l', 'pecho'], ['mano_r', 'pecho'], ['mano_l', 'abdomen'], ['mano_r', 'abdomen'], ['mano_l', 'pelvis'], ['mano_r', 'pelvis'],
  ['mano_l', 'muslo_l'], ['mano_r', 'muslo_r'], ['antebrazo_l', 'antebrazo_r'], ['cabeza', 'brazo_l'], ['cabeza', 'brazo_r'],
  ['arma', 'pecho'], ['arma', 'abdomen'], ['arma', 'pelvis'], ['arma', 'muslo_l'], ['arma', 'muslo_r'], ['arma', 'pierna_l'], ['arma', 'pierna_r'],
];
// segmentos de choque propios (postura de enlace); los demás van de su hueso al siguiente
const TRONCO = { pelvis: [[0.07, 0.95, 0], [-0.07, 0.95, 0], 0.115], abdomen: [[0.06, 1.11, 0.03], [-0.06, 1.11, 0.03], 0.115], pecho: [[0, 1.16, 0.03], [0, 1.4, 0.02], 0.15], cabeza: [[0, 1.65, 0.05], [0, 1.72, 0.02], 0.1] };

// ------------------------------------------------------------------------------------------------ auxiliares sin asignaciones
const _m = new THREE.Matrix4();
const _q = new THREE.Quaternion();
const _q2 = new THREE.Quaternion();
const _v = new THREE.Vector3();
const _v2 = new THREE.Vector3();
const _mArma = new THREE.Matrix4();
const _esc = new THREE.Vector3();
const _caja = new THREE.Box3();
const R = new Float64Array(3); // resultado de gira()

function gira(Q, o, x, y, z) { // R = q·v
  const qx = Q[o], qy = Q[o + 1], qz = Q[o + 2], qw = Q[o + 3];
  const tx = 2 * (qy * z - qz * y), ty = 2 * (qz * x - qx * z), tz = 2 * (qx * y - qy * x);
  R[0] = x + qw * tx + qy * tz - qz * ty;
  R[1] = y + qw * ty + qz * tx - qx * tz;
  R[2] = z + qw * tz + qx * ty - qy * tx;
}
function giraInv(Q, o, x, y, z) { // R = q⁻¹·v
  const qx = -Q[o], qy = -Q[o + 1], qz = -Q[o + 2], qw = Q[o + 3];
  const tx = 2 * (qy * z - qz * y), ty = 2 * (qz * x - qx * z), tz = 2 * (qx * y - qy * x);
  R[0] = x + qw * tx + qy * tz - qz * ty;
  R[1] = y + qw * ty + qz * tx - qx * tz;
  R[2] = z + qw * tz + qx * ty - qy * tx;
}
function suma(Q, o, wx, wy, wz) { // q ← normaliza(q + ½·(w, 0)·q)
  const x = Q[o], y = Q[o + 1], z = Q[o + 2], w = Q[o + 3];
  const nx = x + 0.5 * (wx * w + wy * z - wz * y);
  const ny = y + 0.5 * (wy * w + wz * x - wx * z);
  const nz = z + 0.5 * (wz * w + wx * y - wy * x);
  const nw = w - 0.5 * (wx * x + wy * y + wz * z);
  const k = 1 / Math.sqrt(nx * nx + ny * ny + nz * nz + nw * nw);
  Q[o] = nx * k; Q[o + 1] = ny * k; Q[o + 2] = nz * k; Q[o + 3] = nw * k;
}
const lim = (x, a, b) => (x < a ? a : x > b ? b : x);
const suave = (x) => { x = lim(x, 0, 1); return x * x * (3 - 2 * x); };

// ------------------------------------------------------------------------------------------------ molde (común a todos los muñecos)
/** Medidas del esqueleto en su postura de enlace: se calculan una vez por esqueleto (misma jerarquía y mismas inversas). */
const moldes = new WeakMap();
function molde(avatar) {
  const sk = avatar.inst.skeleton;
  const clave = avatar.assets || sk.boneInverses[0];
  let M = moldes.get(clave);
  if (M && M.nHuesos === sk.bones.length) return M;
  const pos = {}, giro = {};
  sk.bones.forEach((b, i) => {
    const p = new THREE.Vector3(), q = new THREE.Quaternion();
    _m.copy(sk.boneInverses[i]).invert().decompose(p, q, _esc);
    pos[b.name] = p; giro[b.name] = q.normalize();
  });
  const Pz = PIEZAS.map((d, i) => {
    const l = d.id.endsWith('_r') ? -1 : 1;
    const a = pos[d.ancla || d.hueso];
    const b = d.fin && pos[d.fin] ? pos[d.fin] : null;
    // el centro de masas de un miembro, al 45 % de su largo; el resto, medido
    const com = d.com ? new THREE.Vector3(...d.com) : a.clone().lerp(b, 0.45);
    const eje = d.eje ? new THREE.Vector3(...d.eje) : b.clone().sub(a).normalize();
    const largo = d.largo ?? a.distanceTo(b);
    // inercia de cápsula, con suelo: los sólidos finos hacen vibrar el cálculo
    let ip = d.masa * (3 * d.r * d.r + largo * largo) / 12, ia = 0.5 * d.masa * d.r * d.r;
    ip = Math.max(ip * 1.15, 0.0035); ia = Math.max(ia, ip * 0.4);
    const seg = TRONCO[d.id] ? [new THREE.Vector3(...TRONCO[d.id][0]), new THREE.Vector3(...TRONCO[d.id][1]), TRONCO[d.id][2]]
      : d.id.startsWith('mano') ? [a.clone(), a.clone().lerp(b, 1.4), 0.03] : d.id.startsWith('pie_') ? [a.clone().setY(0.05), b.clone().setY(0.045), 0.04]
        : [a.clone(), b.clone(), d.r * 0.88];
    return { ...d, i, l, ancla: a.clone(), com, eje, im: 1 / d.masa, iP: 1 / ip, iA: 1 / ia, qEnlace: giro[d.hueso].clone(), seg };
  });
  // ejes de las articulaciones en la postura de enlace (los de las dos piezas coinciden en ella)
  const X = new THREE.Vector3(1, 0, 0), Y = new THREE.Vector3(0, 1, 0), Z = new THREE.Vector3(0, 0, 1);
  const Jt = [];
  for (const p of Pz) {
    if (p.padre < 0) continue;
    const base = p.id.replace(/_[lr]$/, '');
    const d = J[base];
    let t, a, b;
    let g = d.giro, la = d.a, lb = d.b;
    if (d.bisagra === 'codo') {
      const br = Pz[p.padre].eje;
      t = new THREE.Vector3().crossVectors(br, p.eje);
      if (t.lengthSq() < 0.01) t.crossVectors(br, Z); // brazos rectos en el enlace: dobla hacia delante
      const enl = Math.asin(lim(t.length(), 0, 1)) / RAD; // lo que ya está doblado
      t.normalize();
      a = p.eje.clone(); b = new THREE.Vector3().crossVectors(t, a);
      g = [-enl + 2, 146 - enl];
    } else if (d.bisagra) {
      t = X.clone(); a = p.eje.clone(); b = new THREE.Vector3().crossVectors(t, a).normalize();
      if (d.bisagra === 'tobillo') { a = Y.clone(); b = Z.clone(); }
    } else if (d.eje === 'arriba') { t = Y.clone(); a = X.clone(); b = Z.clone(); }
    else {
      t = p.eje.clone();
      if (base === 'muslo') { a = X.clone(); b = Z.clone().multiplyScalar(p.l); } // a− = levantar; b+ = abrir
      else if (base === 'brazo') { a = new THREE.Vector3().crossVectors(t, Z).normalize(); b = Z.clone().multiplyScalar(p.l); } // a+ = levantar al frente; b+ = levantar de lado
      else { a = new THREE.Vector3().crossVectors(Pz[p.padre - 1].eje, Pz[p.padre].eje).normalize(); b = new THREE.Vector3().crossVectors(t, a).normalize(); }
      a.addScaledVector(t, -a.dot(t)).normalize();
      const c = new THREE.Vector3().crossVectors(t, a);
      b = c.dot(b) < 0 ? c.negate() : c;
    }
    Jt.push({ h: p.i, p: p.padre, bis: !!d.bisagra, t, a, b, lim: [g[0], g[1], la[0], la[1], lb[0], lb[1]].map((x) => x * RAD), par: d.par, freno: d.freno, cede: d.cede });
  }
  M = { nHuesos: sk.bones.length, pos, giro, Pz, Jt };
  // rotación local de reposo de los dedos (para que la mano se afloje)
  M.dedos = [];
  sk.bones.forEach((b, i) => {
    if (!/^(index|middle|ring|pinky|thumb)_/.test(b.name) || !giro[b.parent?.name]) return;
    M.dedos.push({ i, q: giro[b.parent.name].clone().invert().multiply(giro[b.name]) });
  });
  moldes.set(clave, M);
  return M;
}

const PESO_TRI = 17; // a(3) e1(3) e2(3) n(3) d, d00 d01 d11 1/den
const MAX_TRI = 4096;
const MAX_CAND = 40; // triángulos por esfera

export class Ragdoll {
  constructor(collision) {
    this.col = collision;
    this.activo = false;
    this.quieto = true;
    this.moja = false; // ha caído al agua
    this.avatar = null;
    this.espin = [[0, 0, 0], [0, 0, 0]]; // empujón de cada espinilla que se queda de pie: m/s², dirección x, z
    this.centro = new THREE.Vector3();
    this.golpes = [];
    this.t = 0;
    const F = (n) => new Float64Array(n);
    this.P = F(NB * 3); this.Q = F(NB * 4); this.PP = F(NB * 3); this.QP = F(NB * 4);
    this.V = F(NB * 3); this.W = F(NB * 3);
    this.im = F(NB); this.iP = F(NB); this.iA = F(NB);
    this.eL = F(NB * 3); this.eW = F(NB * 3); // eje largo: local y mundo
    this.toca = new Uint8Array(NB);
    // articulaciones: 15 del cuerpo
    const nj = (this.nj = NP - 1);
    this.jh = new Uint8Array(nj); this.jp = new Uint8Array(nj); this.jbis = new Uint8Array(nj);
    this.aP = F(nj * 3); this.aH = F(nj * 3); // anclas en el padre y en el hijo
    this.jt = F(nj * 9); this.jl = F(nj * 6); this.jl0 = F(nj * 6); // ejes t, a, b; límites vigentes y anatómicos
    this.qObj = F(nj * 4); this.par = F(nj); this.freno = F(nj); this.cede = F(nj); this.tono = F(nj);
    // esferas
    const ne = PIEZAS.reduce((a, p) => a + p.esf.length, 0) + 2 + 5;
    this.eb = new Uint8Array(ne); this.el = F(ne * 3); this.er = F(ne); this.ec = F(ne * 3); this.ne = 0;
    this.cn = new Uint8Array(ne); this.ct = new Uint16Array(ne * MAX_CAND); this.cs = new Int8Array(ne * MAX_CAND);
    this.cn0 = new Uint8Array(ne); this.ct0 = new Uint16Array(ne * MAX_CAND); this.cs0 = new Int8Array(ne * MAX_CAND); // los del tramo anterior
    // triángulos cercanos
    this.T = F(MAX_TRI * PESO_TRI); this.nt = 0; this.tb = new Float32Array(MAX_TRI * 6);
    this.reg = F(6); // región recogida
    // pares
    const np = PARES.length;
    this.pa = new Uint8Array(np); this.pb = new Uint8Array(np); this.pr = F(np); this.ph = F(np);
    this.sg = F(NB * 6); this.sr = F(NB); this.sw = F(NB * 6);
    PARES.forEach(([a, b], i) => { this.pa[i] = a === 'arma' ? ARMA : ID[a]; this.pb[i] = ID[b]; });
    this.mano = [{ on: false, t: 0, fin: 0, obj: F(3), en: -1, F: 0 }, { on: false, t: 0, fin: 0, obj: F(3), en: -1, F: 0 }];
    this.locales = null;
  }

  /**
   * Guarda las matrices de los huesos de la última pose animada y de la anterior, para sacar la velocidad de cada pieza al morir.
   * Llamar tras cada avatar.update() con el dt con el que se animó. ~1 µs.
   */
  static observa(avatar, dt) {
    const b = avatar.b;
    if (!b) return;
    let O = avatar._obs;
    if (!O) O = avatar._obs = { a: new Float32Array(NB * 16), b: new Float32Array(NB * 16), dt: 0, n: 0 };
    const x = O.a; O.a = O.b; O.b = x;
    for (let i = 0; i < NP; i++) { const h = b[PIEZAS[i].hueso]; if (h) x.set(h.matrixWorld.elements, i * 16); }
    if (avatar.weapon) x.set(avatar.weapon.root.matrixWorld.elements, ARMA * 16);
    O.dt = dt; O.n++;
  }

  // ---------------------------------------------------------------------------------------------- arranque
  start(avatar, { impulso = null, punto = null, hueso = 'torso', explosion = null, velocidad = null, tono = 1, estilo = null, mochila = false, azar = Math.random } = {}) {
    const M = (this.M = molde(avatar));
    this.avatar = avatar;
    this.dobla ??= new Float64Array(NP - 1);
    this.t = 0; this.resto = 0; this.activo = true; this.quieto = false; this.espin[0][0] = this.espin[1][0] = 0;
    this.golpes.length = 0; this.caido = false; this.armaCaida = false; this.armaSuelta = false; this.agarrado = false;
    this.tToca = -1; this.tocado = 0; this.bajoP = this.bajoC = 1e9; this.vuela = !!explosion; this.hPel = this.hPec = 1; this.vuelco = 0; this.puja = 0; this.dx = this.dz = 0; this.lados = -1; this.eTot = null; this.golpeV = 0; this.golpeI = 0; this.asienta = 0; this.frena = 1; this.kd = 0; this.rapidez = 9;
    this.nt = 0; this.reg.fill(0); this.cn.fill(0); this.cn0.fill(0);
    const { P, Q, V, W } = this;
    const b = avatar.b;
    // El soldado se anima a tasa reducida: entre medias la raíz avanza y el arma, que cuelga de la escena, no. Va donde vaya la mano.
    const armaR = avatar.weapon?.root || null;
    if (armaR) _mArma.copy(b.hand_r.matrixWorld).invert().multiply(armaR.matrixWorld);
    avatar.root.updateWorldMatrix(true, false);
    // estado local de todos los huesos, para devolverlo al reaparecer
    const huesos = avatar.inst.skeleton.bones;
    const n = huesos.length;
    if (!this.locales || this.locales.length !== n * 7) this.locales = new Float64Array(n * 7);
    for (let i = 0; i < n; i++) { huesos[i].position.toArray(this.locales, i * 7); huesos[i].quaternion.toArray(this.locales, i * 7 + 3); }
    this.dedoQ = this.locales; // los dedos parten de aquí

    // ---- piezas en la pose actual
    for (let i = 0; i < NP; i++) {
      const p = M.Pz[i];
      const h = b[p.hueso];
      h.updateWorldMatrix(true, false);
      h.matrixWorld.decompose(_v, _q, _esc);
      _q.normalize().multiply(_q2.copy(p.qEnlace).invert()).normalize();
      _q.toArray(Q, i * 4);
      // centro de masas: el hueso + lo que hay hasta él en el enlace
      const o = M.pos[p.hueso];
      gira(Q, i * 4, p.com.x - o.x, p.com.y - o.y, p.com.z - o.z);
      P[i * 3] = _v.x + R[0]; P[i * 3 + 1] = _v.y + R[1]; P[i * 3 + 2] = _v.z + R[2];
      this.im[i] = p.im; this.iP[i] = p.iP; this.iA[i] = p.iA;
      p.eje.toArray(this.eL, i * 3);
    }
    // ---- arma
    this.arma = armaR;
    let caja = null;
    if (this.arma) {
      caja = cajaArma(avatar.weapon.tpl);
      _mArma.premultiply(b.hand_r.matrixWorld).decompose(_v, _q, _esc);
      _q.normalize().toArray(Q, ARMA * 4);
      gira(Q, ARMA * 4, caja.com.x, caja.com.y, caja.com.z);
      P[ARMA * 3] = _v.x + R[0]; P[ARMA * 3 + 1] = _v.y + R[1]; P[ARMA * 3 + 2] = _v.z + R[2];
      const m = caja.masa, I = m * caja.largo * caja.largo / 12;
      this.im[ARMA] = 1 / m; this.iP[ARMA] = 1 / I; this.iA[ARMA] = 1 / (I * 0.25);
      this.eL[ARMA * 3] = 0; this.eL[ARMA * 3 + 1] = 0; this.eL[ARMA * 3 + 2] = 1;
      this.comArma = caja.com;
    }
    // ---- esferas de contacto
    let e = 0;
    const pon = (i, x, y, z, r) => { this.eb[e] = i; this.el[e * 3] = x; this.el[e * 3 + 1] = y; this.el[e * 3 + 2] = z; this.er[e] = r; e++; };
    for (let i = 0; i < NP; i++) {
      const p = M.Pz[i];
      for (const s of p.esf) pon(i, s[0] - p.com.x, s[1] - p.com.y, s[2] - p.com.z, s[3]);
      if (i === 2 && mochila) for (const s of [0.07, -0.07]) pon(i, s - p.com.x, 1.25 - p.com.y, -0.225 - p.com.z, 0.085);
    }
    if (caja) for (const s of caja.esf) pon(ARMA, s[0] - caja.com.x, s[1] - caja.com.y, s[2] - caja.com.z, s[3]);
    this.ne = e;
    // ---- segmentos de choque propio
    for (let i = 0; i < NP; i++) {
      const p = M.Pz[i];
      for (let k = 0; k < 2; k++) for (let c = 0; c < 3; c++) this.sg[i * 6 + k * 3 + c] = p.seg[k].getComponent(c) - p.com.getComponent(c);
      this.sr[i] = p.seg[2];
    }
    if (caja) { for (let c = 0; c < 3; c++) { this.sg[ARMA * 6 + c] = caja.seg[0].getComponent(c) - caja.com.getComponent(c); this.sg[ARMA * 6 + 3 + c] = caja.seg[1].getComponent(c) - caja.com.getComponent(c); } this.sr[ARMA] = 0.028; }

    // ---- articulaciones: ancladas donde están ahora (sin salto); los límites se abren hasta admitir la pose de partida
    for (let j = 0; j < this.nj; j++) {
      const d = M.Jt[j];
      this.jh[j] = d.h; this.jp[j] = d.p; this.jbis[j] = d.bis ? 1 : 0;
      d.t.toArray(this.jt, j * 9); d.a.toArray(this.jt, j * 9 + 3); d.b.toArray(this.jt, j * 9 + 6);
      const an = b[PIEZAS[d.h].ancla || PIEZAS[d.h].hueso];
      _v.setFromMatrixPosition(an.matrixWorld);
      giraInv(Q, d.p * 4, _v.x - P[d.p * 3], _v.y - P[d.p * 3 + 1], _v.z - P[d.p * 3 + 2]);
      this.aP.set(R, j * 3);
      giraInv(Q, d.h * 4, _v.x - P[d.h * 3], _v.y - P[d.h * 3 + 1], _v.z - P[d.h * 3 + 2]);
      this.aH.set(R, j * 3);
      relativo(Q, d.p * 4, d.h * 4, this.qObj, j * 4);
      grados(this.qObj, j * 4, this.jt, j * 9, d.bis);
      for (let k = 0; k < 6; k++) this.jl0[j * 6 + k] = d.lim[k];
      // apertura inicial: lo que se sale, con un margen
      for (let k = 0; k < 3; k++) {
        const x = DOF[k];
        this.jl[j * 6 + k * 2] = Math.min(d.lim[k * 2], x - 0.03);
        this.jl[j * 6 + k * 2 + 1] = Math.max(d.lim[k * 2 + 1], x + 0.03);
      }
      if (this.jl[j * 6 + 2] < d.lim[2] || this.jl[j * 6 + 3] > d.lim[3] || this.jl[j * 6 + 4] < d.lim[4] || this.jl[j * 6 + 5] > d.lim[5]) for (let k = 2; k < 6; k++) this.jl[j * 6 + k] *= 1.4; // la elipse recorta en diagonal
      this.par[j] = d.par; this.freno[j] = d.freno; this.cede[j] = d.cede;
    }

    // ---- velocidades: las de la animación (dos últimas poses) o, si no hay, la del cuerpo
    const O = avatar._obs;
    const hay = O && O.n >= 2 && O.dt > 1e-4;
    for (let i = 0; i < NB; i++) {
      if (i === ARMA && !this.arma) break;
      V[i * 3] = velocidad?.x ?? 0; V[i * 3 + 1] = velocidad?.y ?? 0; V[i * 3 + 2] = velocidad?.z ?? 0;
      W[i * 3] = W[i * 3 + 1] = W[i * 3 + 2] = 0;
      if (hay) velocidadDe(O, i, this);
    }
    if (hay && velocidad) { // si la animación iba a otra velocidad que el cuerpo (tasa reducida), manda el cuerpo
      const dx = velocidad.x - V[0], dy = velocidad.y == null ? 0 : velocidad.y - V[1], dz = velocidad.z - V[2];
      const f = Math.hypot(dx, dy, dz) > 0.6 ? 1 : 0.4;
      for (let i = 0; i < NB; i++) { V[i * 3] += dx * f; V[i * 3 + 1] += dy * f; V[i * 3 + 2] += dz * f; }
    }

    // ---- golpe
    const pz = this.pieza = DE_HUESO[hueso] ?? this._masCercana(punto, hueso);
    this._estilo(pz, impulso, explosion, tono, estilo, azar);
    if (impulso) {
      const F = impulso.length();
      _v.copy(impulso);
      // el 55 % al hueso alcanzado (en el punto del impacto: por eso gira) y el resto, repartido por el cuerpo según la masa
      if (punto) _v2.copy(punto); else _v2.set(P[pz * 3], P[pz * 3 + 1], P[pz * 3 + 2]);
      this._empuja(pz, _v, _v2, 0.55);
      let mt = 0; for (let i = 0; i < NP; i++) mt += 1 / this.im[i];
      const k = 0.45 / mt;
      for (let i = 0; i < NB; i++) { V[i * 3] += _v.x * k; V[i * 3 + 1] += _v.y * k * 0.6; V[i * 3 + 2] += _v.z * k; }
      this.fuerza = F;
    }
    { // hacia dónde se vence: la del tiro y la que ya llevaba
      let x = (impulso?.x ?? 0) * 0.03 + V[6] * 0.8, z = (impulso?.z ?? 0) * 0.03 + V[8] * 0.8;
      if (explosion) { x = P[0] - explosion.posicion.x; z = P[2] - explosion.posicion.z; }
      const l = Math.hypot(x, z) || 1, a = (azar() - 0.5) * 0.7, c = Math.cos(a), n = Math.sin(a); x /= l; z /= l;
      this.dx = c * x - n * z; this.dz = n * x + c * z; this.costado = azar() < 0.5 ? -1 : 1;
      if (!explosion) for (const [i, k] of EMPUJA) { const q = pz === 3 ? k * 1.5 : k; V[i * 3] += this.dx * q; V[i * 3 + 2] += this.dz * q; } // el tronco sale; los pies se quedan
    }
    if (explosion) this._explosion(explosion, azar);
    for (let i = 0; i < NB; i++) this._topaVel(i);
    this.vArma = Math.max(3, Math.min(8, Math.hypot(V[ARMA * 3], V[ARMA * 3 + 1], V[ARMA * 3 + 2])));
    if (!this.arma) for (let c = 0; c < 3; c++) { P[ARMA * 3 + c] = P[c]; this.V[ARMA * 3 + c] = 0; }

    // ---- distancia inicial de los pares: si ya se tocan (manos en el arma), se separan poco a poco
    this._segmentos();
    for (let k = 0; k < this.pa.length; k++) { const s = this.sr[this.pa[k]] + this.sr[this.pb[k]]; const d = distSeg(this.sw, this.pa[k] * 6, this.pb[k] * 6); this.pr[k] = s; this.ph[k] = Math.min(s, d - 0.002); }
    this._recoge();
    this.centro.set(P[0], P[1], P[2]);
    return this;
  }

  _masCercana(p, zona) {
    const L = zona === 'arm' ? ['brazo_l', 'antebrazo_l', 'brazo_r', 'antebrazo_r'] : zona === 'leg' ? ['muslo_l', 'pierna_l', 'muslo_r', 'pierna_r'] : null;
    if (!L) return 2;
    if (!p) return ID[L[0]];
    let m = ID[L[0]], md = Infinity;
    for (const id of L) { const i = ID[id]; const d = Math.hypot(p.x - this.P[i * 3], p.y - this.P[i * 3 + 1], p.z - this.P[i * 3 + 2]); if (d < md) { md = d; m = i; } }
    return m;
  }

  /** Cómo reacciona el cuerpo: cuánto aguanta cada músculo, qué pierna cede antes y a dónde van las manos. */
  _estilo(pz, impulso, explosion, tono, estilo, azar) {
    const cabeza = pz === 3;
    const quien = PIEZAS[pz].id;
    if (!estilo) estilo = cabeza || explosion ? 'lacio' : azar() < 0.62 ? 'herida' : 'suelo';
    this.estilo = estilo;
    const g = (explosion ? 0.14 : estilo === 'lacio' ? 0.38 : 1) * tono * (0.85 + azar() * 0.4);
    const lado = quien.endsWith('_l') ? 'l' : quien.endsWith('_r') ? 'r' : azar() < 0.5 ? 'l' : 'r';
    for (let j = 0; j < this.nj; j++) {
      const id = PIEZAS[this.jh[j]].id;
      let k = explosion && !/^(cabeza|brazo|antebrazo|mano)/.test(id) ? 1.5 : g; // la explosión lo pilla encogiéndose: se dobla en el aire, cada pierna a su manera
      // una pierna cede antes que la otra: el cuerpo cae girando sobre la que aguanta
      if (/^(muslo|pierna|pie)/.test(id)) k *= id.endsWith(lado) ? 0.6 : 1.15;
      if (/^(muslo|pierna)/.test(quien) && id.endsWith(lado) && /^(muslo|pierna|pie)/.test(id)) k *= 0.4;
      if (/^(brazo|antebrazo|mano)/.test(quien) && id.endsWith(lado) && /^(brazo|antebrazo|mano)/.test(id)) k *= 0.45;
      this.cede[j] *= k;
    }
    // postura a la que tiran los músculos mientras aflojan: encogerse (tronco, caderas y rodillas), no quedarse de palo
    // (cada caída distinta: la pierna que cede se dobla del todo y la otra, a medias; el tronco se cierra si el golpe viene
    // de frente y se arquea si viene por la espalda)
    this.encoge = explosion ? 0.75 : estilo === 'lacio' ? 0.45 : 1;
    let frente = 1;
    if (impulso) { gira(this.Q, 8, 0, 0, 1); const f = (impulso.x * R[0] + impulso.z * R[2]) / (Math.hypot(impulso.x, impulso.z) + 1e-6); frente = f > 0.35 ? -0.9 : f < -0.35 ? 1.15 : 0.6; }
    const tronco = frente * (0.5 + azar() * 0.7), flojo = 1 + azar() * 0.35, firme = 0.2 + azar() * 0.55;
    for (let j = 0; j < this.nj; j++) {
      const id = PIEZAS[this.jh[j]].id;
      const pierna = /^(muslo|pierna|pie)/.test(id);
      this.dobla[j] = ENCOGE[j] * (pierna ? (id.endsWith(lado) ? flojo : firme) * (0.85 + azar() * 0.3) : tronco);
    }
    // el arma: se cae al aflojarse la mano
    this.suelta = explosion ? 0 : estilo === 'lacio' ? 0.03 + azar() * 0.06 : 0.09 + azar() * 0.22;
    if (quien.endsWith('_r') && /mano|brazo/.test(quien)) this.suelta = 0.03;
    // manos
    for (const h of this.mano) h.on = false;
    if (estilo === 'herida') {
      const izq = lado === 'r' || azar() < 0.7 ? 0 : 1; // casi siempre la mano que no lleva el pistolete
      const h = this.mano[izq];
      if (!quien.endsWith(izq ? '_r' : '_l') || !/brazo|mano/.test(quien)) {
        const p = this.M.Pz[pz];
        const f = this._delante(pz);
        h.on = true; h.modo = 'herida'; h.en = pz; h.t = 0.05 + azar() * 0.08; h.fin = 0.75 + azar() * 0.35; h.F = 95;
        // un punto de la cara de delante de la pieza alcanzada
        const alto = /muslo|pierna/.test(p.id) ? 0.05 : p.id === 'pecho' ? -0.06 + azar() * 0.12 : 0;
        h.obj[0] = (izq ? -1 : 1) * (p.i < 3 ? 0.03 : 0); h.obj[1] = alto; h.obj[2] = f;
        if (azar() < 0.35 && this.mano[1 - izq]) { const g2 = this.mano[1 - izq]; g2.on = true; g2.modo = 'herida'; g2.en = pz; g2.t = this.suelta + 0.05; g2.fin = h.fin; g2.F = 80; g2.obj[0] = -h.obj[0]; g2.obj[1] = alto - 0.05; g2.obj[2] = f; }
      }
    } else if (estilo === 'suelo') {
      for (let k = 0; k < 2; k++) { const h = this.mano[k]; h.on = true; h.modo = 'suelo'; h.en = -1; h.t = k ? Math.max(0.12, this.suelta) : 0.08; h.fin = 0.95; h.F = 110; }
    }
    for (let k = 0; k < 2; k++) if (this.mano[k].on) this._afloja(k);
  }

  /** El brazo que va a la herida o al suelo suelta la postura que tenía. */
  _afloja(k) { const o = 4 + k * 6 - 1; this.par[o] *= 0.12; this.par[o + 1] *= 0.12; this.par[o + 2] *= 0.3; }

  _delante(pz) { return pz === 2 ? 0.22 : pz < 2 ? 0.18 : 0.08; }

  _empuja(i, J3, punto, k) { // impulso k·J3 en un punto de la pieza i
    const { P, V, W } = this;
    const rx = lim(punto.x - P[i * 3], -0.25, 0.25), ry = lim(punto.y - P[i * 3 + 1], -0.25, 0.25), rz = lim(punto.z - P[i * 3 + 2], -0.25, 0.25);
    const jx = J3.x * k, jy = J3.y * k, jz = J3.z * k;
    // no más de 9 m/s de golpe a una pieza ligera: el exceso pasa al padre
    let r = Math.min(1, 9 / (Math.hypot(jx, jy, jz) * this.im[i] + 1e-9));
    V[i * 3] += jx * this.im[i] * r; V[i * 3 + 1] += jy * this.im[i] * r; V[i * 3 + 2] += jz * this.im[i] * r;
    const iI = this.iP[i] * 0.7 * r;
    W[i * 3] += (ry * jz - rz * jy) * iI; W[i * 3 + 1] += (rz * jx - rx * jz) * iI; W[i * 3 + 2] += (rx * jy - ry * jx) * iI;
    const pa = PIEZAS[i]?.padre ?? -1;
    if (r < 1 && pa >= 0) this._empuja(pa, J3, punto, k * (1 - r));
  }

  _explosion({ posicion, fuerza = 650, radio = 7 }, azar) {
    const { P, V, W } = this;
    // lanza el cuerpo por el centro (abajo y descentrado: por eso gira) y cada miembro a su aire; nada de tablones
    const D = Math.hypot(P[0] - posicion.x, P[1] - posicion.y, P[2] - posicion.z), sube = lim((1 - D / (radio * 1.1)) * 2.6, 0.7, 2.0), giro = (azar() - 0.5) * 7;
    // la onda viene de abajo: barre las piernas más que el pecho y el cuerpo entero voltea
    const hx = (P[0] - posicion.x), hz = (P[2] - posicion.z), hl = Math.hypot(hx, hz) || 1, ux = hx / hl, uz = hz / hl, vuelta = (2.6 + azar() * 1.8) * sube / 2 * (azar() < 0.8 ? 1 : -1);
    const px = P[0], py = P[1], pz = P[2];
    for (let i = 0; i < NB; i++) {
      let dx = P[i * 3] - posicion.x, dy = P[i * 3 + 1] - posicion.y + 0.35, dz = P[i * 3 + 2] - posicion.z;
      const d = Math.hypot(dx, dy, dz) || 1e-3;
      const k = Math.max(0, 1 - d / (radio * 1.25)) ** 1.3 / Math.max(0.8, d) * fuerza;
      const area = i === ARMA ? 0.05 : i < 4 ? 0.2 : 0.055; // reparto por superficie expuesta
      const suyo = i < 4 ? 1 : 0.6 + azar() * 0.8, dv = Math.min(k * area * this.im[i] * 1.6, 7) * suyo;
      dx /= d; dy /= d; dz /= d;
      V[i * 3] += dx * dv; V[i * 3 + 1] += dy * dv * 0.35 + sube * (i === ARMA ? 0.8 : i === 0 ? 1.2 : i === 2 ? 0.9 : i === 3 ? 0.75 : suyo * 1.05); V[i * 3 + 2] += dz * dv;
      if (i !== ARMA) {
        const alto = P[i * 3 + 1] - py, lejos = (P[i * 3] - px) * ux + (P[i * 3 + 2] - pz) * uz;
        V[i * 3] -= ux * vuelta * alto; V[i * 3 + 2] -= uz * vuelta * alto; V[i * 3 + 1] += vuelta * lejos;
        W[i * 3] -= uz * vuelta; W[i * 3 + 2] += ux * vuelta;
      }
      const s = dv * 0.8 + 1;
      W[i * 3] += (azar() - 0.5) * s + dz * dv * 0.5; W[i * 3 + 1] += (azar() - 0.5) * s + (i < 4 ? giro : 0); W[i * 3 + 2] += (azar() - 0.5) * s - dx * dv * 0.5;
    }
    // el conjunto sube a `sube` m/s, ni más ni menos: los miembros se reparten el resto entre ellos
    let m = 0, y = 0;
    for (let i = 0; i < NP; i++) { m += 1 / this.im[i]; y += V[i * 3 + 1] / this.im[i]; }
    y = sube - y / m;
    for (let i = 0; i < NP; i++) V[i * 3 + 1] += y;
  }

  _topaVel(i) {
    const { V, W } = this;
    let v = Math.hypot(V[i * 3], V[i * 3 + 1], V[i * 3 + 2]);
    if (!(v < 1e4)) { V[i * 3] = V[i * 3 + 1] = V[i * 3 + 2] = 0; v = 0; }
    if (v > VMAX) { v = VMAX / v; V[i * 3] *= v; V[i * 3 + 1] *= v; V[i * 3 + 2] *= v; }
    let w = Math.hypot(W[i * 3], W[i * 3 + 1], W[i * 3 + 2]);
    if (!(w < 1e4)) { W[i * 3] = W[i * 3 + 1] = W[i * 3 + 2] = 0; w = 0; }
    if (w > WMAX) { w = WMAX / w; W[i * 3] *= w; W[i * 3 + 1] *= w; W[i * 3 + 2] *= w; }
  }

  // ---------------------------------------------------------------------------------------------- por fotograma
  /** Avanza la caída y escribe la pose. Devuelve true mientras se mueve. */
  update(dt) {
    if (!this.activo || !this.avatar) return false;
    if (this.quieto || !(dt > 0)) return !this.quieto;
    this.golpes.length = 0;
    this.resto = Math.min(this.resto + dt, MAX_SUB * SUB);
    let n = Math.floor(this.resto / SUB);
    this.resto -= n * SUB;
    const agua = this.col.agua;
    this.moja = !!agua && agua.hondo(this.P[0], this.P[1] - 0.25, this.P[2]) > 0.05; // la pelvis ha llegado al agua
    while (n > 0) {
      const k = Math.min(n, 9);
      this._ajusta(k * SUB);
      this._candidatos(k * SUB);
      for (let i = 0; i < k; i++) this._paso(SUB);
      this.vArma += (2.4 - this.vArma) * Math.min(1, k * SUB * 2.5);
      if (this.armaSuelta) this._topaArma();
      this._impactos();
      n -= k;
    }
    this._reposo(dt);
    this.escribe();
    return !this.quieto;
  }

  /** Tono muscular, límites y objetivos de las manos para el tramo que viene (cambian despacio: basta una vez por tramo). */
  /** Isquiotibiales: con la rodilla recta la cadera no pasa de unos 75°, y al levantar más el muslo la rodilla se dobla (sin espagats). */
  _isquios() {
    const { Q, jt, jl0, M } = this;
    for (const l of LADOS) {
      const jm = ID['muslo_' + l] - 1, jr = ID['pierna_' + l] - 1;
      const cad = -DOFS(Q, this.jp[jm], this.jh[jm], jt, jm, false)[1];
      const rod = DOFS(Q, this.jp[jr], this.jh[jr], jt, jr, true)[0];
      const lm = M.Jt[jm].lim, lr = M.Jt[jr].lim;
      // y ya en el suelo se va estirando: nadie se queda hecho un ovillo
      const est = this.tToca < 0 ? 0 : suave((this.t - this.tToca - 0.1) / 1.1);
      jl0[jm * 6 + 2] = Math.max(lm[2] + (-1.0 - lm[2]) * est, -(1.3 + Math.max(0, rod) * 0.5));
      jl0[jr * 6] = Math.max(lr[0], Math.min(1.2, (cad - 1.2) * 0.9));
    }
  }

  _ajusta(dt) {
    this.t += dt;
    const t = this.t;
    let algo = 0;
    for (let j = 0; j < this.nj; j++) {
      let x = 1 - suave(t / Math.max(0.02, this.cede[j]));
      if (this.tToca >= 0) x = Math.min(x, Math.max(0, 1 - (t - this.tToca) / 0.1)); // en el suelo ya no tira nada
      this.tono[j] = x;
      if (x > 0) algo = 1;
    }
    this.hayTono = algo;
    this._isquios();
    // límites: de los abiertos al empezar a los anatómicos, en medio segundo
    const kl = 1 - Math.exp(-dt * 7);
    for (let i = 0; i < this.nj * 6; i++) this.jl[i] += (this.jl0[i] - this.jl[i]) * kl;
    for (let k = 0; k < this.ph.length; k++) this.ph[k] = Math.min(this.pr[k], this.ph[k] + dt * 0.35);
    if (this.arma && !this.armaSuelta && t > this.suelta) this._sueltaArma();
    this._manos();
    this._vence(dt);
  }

  /** La mano se abre: el arma sale con lo que llevaba y un poco hacia fuera del cuerpo. */
  _sueltaArma() {
    this.armaSuelta = true;
    const { P, V, W } = this, a = ARMA * 3;
    let x = P[a] - P[6], z = P[a + 2] - P[8]; const l = Math.hypot(x, z) || 1; x /= l; z /= l;
    V[a] += x * 0.9 - z * 0.35 * this.costado; V[a + 1] = Math.min(V[a + 1], 0.4); V[a + 2] += z * 0.9 + x * 0.35 * this.costado;
    W[a] *= 0.5; W[a + 1] *= 0.5; W[a + 2] *= 0.5;
  }

  /**
   * Que se caiga de verdad: mientras el tronco siga encima de las piernas (o de los talones) algo lo sigue venciendo hacia donde ya va, y si
   * se queda sentado o de rodillas, hacia un lado. Un cuerpo sin músculo no guarda el equilibrio.
   */
  _vence(dt) {
    const { P, V } = this, t = this.t, suelo = this.tToca >= 0;
    // ya en el suelo, una espinilla que se quede de pie con la bota arriba acaba de caer hacia donde se inclina
    for (let k = 0; k < 2; k++) {
      const e = this.espin[k]; e[0] = 0;
      if (!suelo || t < this.tToca + 0.3 || t > 4) continue;
      const a = PIE[k] * 3, b = PIERNA[k] * 3, x = P[a] - P[b], y = P[a + 1] - P[b + 1], z = P[a + 2] - P[b + 2], l = Math.hypot(x, y, z) || 1, o = Math.hypot(x, z);
      if (y / l < 0.4) continue;
      e[0] = 6 * suave((y / l - 0.4) / 0.25); // m/s² sobre el pie
      if (o > 0.03) { e[1] = x / o; e[2] = z / o; } else { e[1] = -this.dz * this.costado; e[2] = this.dx * this.costado; }
    }
    const gp = this.col?.groundHeight?.(P[0], P[2], P[1] + 0.1, 2.5), gc = this.col?.groundHeight?.(P[6], P[8], P[7] + 0.1, 2.5);
    this.hPel = gp == null ? 0.2 : P[1] - gp; this.hPec = gc == null ? 0.2 : P[7] - gc;
    if (this.tToca < 0 && this.tocado & 12 && t > 0.06) this.tToca = t; // pecho o cabeza
    this.tocado = 0;
    // lo que ya ha bajado no lo vuelve a subir nadie (salvo el vuelo de una explosión)
    if (!this.vuela || (t > 0.3 && V[1] < -0.5)) { this.vuela = false; this.bajoP = Math.min(this.bajoP + dt * 0.02, this.hPec); this.bajoC = Math.min(this.bajoC + dt * 0.02, this.hPel); }
    this.puja = 0;
    if (t < 0.05 || t > 4.5 || (this.hPel < (suelo ? 0.265 : 0.245) && (suelo || this.hPec < 0.33))) { this.vuelco = Math.max(0, this.vuelco - dt); return; }
    const vx = V[6], vz = V[8], v = Math.hypot(vx, vz), ox = P[6] - P[0], oz = P[8] - P[2], o = Math.hypot(ox, oz);
    let x = this.dx * 0.5 + vx * 0.6 + ox * 1.6, z = this.dz * 0.5 + vz * 0.6 + oz * 1.6;
    if (suelo || (t > 0.7 && v < 0.7)) { // atascado: de lado, sobre la cadera
      this.vuelco += dt;
      const ux = o > 0.08 ? ox / o : this.dx, uz = o > 0.08 ? oz / o : this.dz;
      x = -uz * this.costado + ux * 0.25; z = ux * this.costado + uz * 0.25;
      if (this.vuelco > 0.9) { this.costado = -this.costado; this.vuelco = 0; }
    }
    const l = Math.hypot(x, z) || 1;
    this.ex = x / l; this.ez = z / l;
    const pronto = this.estilo === 'lacio' ? 0.1 : 0;
    if (t < 0.08) this.deRodillas = this.hPel < 0.7;
    this.puja = suelo ? 5 : this.deRodillas ? 6.5 : t < 0.7 ? 1.5 + 5 * suave((t - 0.22 + pronto) / 0.25) : 7.5; // m/s² sobre el tronco
  }

  /** A dónde quieren ir las manos: a la herida, o al suelo por delante del pecho mientras se cae. */
  _manos() {
    const { P, Q, V } = this;
    for (let k = 0; k < 2; k++) {
      const h = this.mano[k];
      if (!h.on) continue;
      if (this.t > h.fin) { h.on = false; continue; }
      if (h.modo === 'suelo') {
        // hacia donde cae el pecho, con las manos a la anchura de los hombros
        const s = k ? -1 : 1;
        gira(Q, 8, s * 0.2, 0.05, 0.42);
        const vx = V[6], vz = V[8];
        h.x = P[6] + R[0] + vx * 0.18; h.z = P[8] + R[2] + vz * 0.18;
        h.y = Math.min(P[7] - 0.35, P[7] + R[1] - 0.25);
        // cayendo de espaldas las manos van atrás y abajo
        gira(Q, 8, 0, 0, 1);
        if (R[0] * vx + R[2] * vz < -0.4) { h.x = P[6] + vx * 0.3 + (P[6] - h.x) * 0.2; h.z = P[8] + vz * 0.3 + (P[8] - h.z) * 0.2; h.y = P[7] - 0.55; }
        h.k = this.caido ? 0 : suave((0.9 - Math.max(0, V[7] > -0.3 ? 0.55 : 0)) * 1.2); // ya en el suelo, no hay quien empuje
      } else {
        const i = h.en * 4;
        gira(Q, i, h.obj[0], h.obj[1], h.obj[2]);
        h.x = P[h.en * 3] + R[0]; h.y = P[h.en * 3 + 1] + R[1]; h.z = P[h.en * 3 + 2] + R[2];
        h.k = 1;
      }
    }
  }

  // ---------------------------------------------------------------------------------------------- mundo cercano
  /** Copia los triángulos que rodean al cuerpo (con holgura) a un vector plano; solo al empezar o al salirse de la zona. */
  _recoge() {
    const { P } = this;
    let x0 = 1e9, y0 = 1e9, z0 = 1e9, x1 = -1e9, y1 = -1e9, z1 = -1e9, vm = 0;
    for (let i = 0; i < NB; i++) {
      const x = P[i * 3], y = P[i * 3 + 1], z = P[i * 3 + 2];
      if (x < x0) x0 = x; if (x > x1) x1 = x; if (y < y0) y0 = y; if (y > y1) y1 = y; if (z < z0) z0 = z; if (z > z1) z1 = z;
      vm = Math.max(vm, Math.abs(this.V[i * 3]) + Math.abs(this.V[i * 3 + 2]));
    }
    const g = 0.45 + Math.min(1, vm * 0.12);
    _caja.min.set(x0 - g, y0 - g, z0 - g); _caja.max.set(x1 + g, y1 + g, z1 + g);
    this.reg[0] = _caja.min.x; this.reg[1] = _caja.min.y; this.reg[2] = _caja.min.z; this.reg[3] = _caja.max.x; this.reg[4] = _caja.max.y; this.reg[5] = _caja.max.z;
    // los triángulos que ya estaban en uso se copian primero, en el mismo orden: se conserva por qué cara se tocan
    const n0 = this.nt;
    this.nt = 0;
    const T0 = this.T0 ??= new Float64Array(CONOCIDOS * PESO_TRI);
    let nk = 0;
    if (n0) {
      for (let e = 0; e < this.ne; e++) for (let k = 0; k < this.cn[e]; k++) {
        const t = this.ct[e * MAX_CAND + k], o = t * PESO_TRI;
        let j = 0; for (; j < nk; j++) if (VISTOS[j] === t) break;
        if (j === nk) { if (nk >= CONOCIDOS) { this.cs[e * MAX_CAND + k] = 0; continue; } VISTOS[nk] = t; for (let c = 0; c < PESO_TRI; c++) T0[nk * PESO_TRI + c] = this.T[o + c]; nk++; }
        this.ct[e * MAX_CAND + k] = MARCA + j;
      }
      NUEVO.fill(65535, 0, nk);
    }
    const bvh = this.col?.solidBVH;
    if (!bvh) return;
    const Z = this.col.cercanos?.(_caja);
    if (Z) { // triángulos ya seguidos: sin montar un objeto por cada uno
      const d = Z.d;
      for (let q = 0; q < Z.n;) {
        const fin = q + 7 + d[q + 6] * 9;
        for (q += 7; q < fin; q += 9) this._mete(d[q], d[q + 1], d[q + 2], d[q + 3], d[q + 4], d[q + 5], d[q + 6], d[q + 7], d[q + 8], nk);
      }
    } else bvh.shapecast({
      intersectsBounds: (c) => c.intersectsBox(_caja),
      intersectsTriangle: ({ a, b, c }) => { this._mete(a.x, a.y, a.z, b.x, b.y, b.z, c.x, c.y, c.z, nk); return false; },
    });
    if (n0) for (let e = 0; e < this.ne; e++) for (let k = 0; k < this.cn[e]; k++) { const i = e * MAX_CAND + k; this.ct[i] = this.ct[i] >= MARCA ? NUEVO[this.ct[i] - MARCA] : 65535; }
  }

  /** Guarda un triángulo si toca la zona, con lo que hará falta en cada paso ya calculado. */
  _mete(ax, ay, az, bx, by, bz, cx, cy, cz, nk) {
    const { T, tb, reg } = this;
    const mx0 = Math.min(ax, bx, cx), mx1 = Math.max(ax, bx, cx), my0 = Math.min(ay, by, cy), my1 = Math.max(ay, by, cy), mz0 = Math.min(az, bz, cz), mz1 = Math.max(az, bz, cz);
    if (mx1 < reg[0] || mx0 > reg[3] || my1 < reg[1] || my0 > reg[4] || mz1 < reg[2] || mz0 > reg[5]) return;
    const e1x = bx - ax, e1y = by - ay, e1z = bz - az, e2x = cx - ax, e2y = cy - ay, e2z = cz - az;
    let nx = e1y * e2z - e1z * e2y, ny = e1z * e2x - e1x * e2z, nz = e1x * e2y - e1y * e2x;
    const l = Math.sqrt(nx * nx + ny * ny + nz * nz);
    if (l < 1e-9 || this.nt >= MAX_TRI) return;
    nx /= l; ny /= l; nz /= l;
    const o = this.nt * PESO_TRI;
    T[o] = ax; T[o + 1] = ay; T[o + 2] = az; T[o + 3] = e1x; T[o + 4] = e1y; T[o + 5] = e1z; T[o + 6] = e2x; T[o + 7] = e2y; T[o + 8] = e2z;
    T[o + 9] = nx; T[o + 10] = ny; T[o + 11] = nz; T[o + 12] = nx * ax + ny * ay + nz * az;
    const d00 = e1x * e1x + e1y * e1y + e1z * e1z, d01 = e1x * e2x + e1y * e2y + e1z * e2z, d11 = e2x * e2x + e2y * e2y + e2z * e2z;
    T[o + 13] = d00; T[o + 14] = d01; T[o + 15] = d11; T[o + 16] = 1 / (d00 * d11 - d01 * d01);
    const T0 = this.T0;
    for (let j = 0; j < nk; j++) { const c = j * PESO_TRI; if (NUEVO[j] === 65535 && T0[c] === ax && T0[c + 1] === ay && T0[c + 2] === az && T0[c + 3] === e1x && T0[c + 5] === e1z && T0[c + 6] === e2x && T0[c + 8] === e2z) NUEVO[j] = this.nt; }
    const q = this.nt * 6;
    tb[q] = mx0; tb[q + 1] = my0; tb[q + 2] = mz0; tb[q + 3] = mx1; tb[q + 4] = my1; tb[q + 5] = mz1;
    this.nt++;
  }

  /** Triángulos con los que cada esfera puede tocarse en el próximo tramo, y por qué cara. */
  _candidatos(dt) {
    const { P, Q, V, W, tb, eb, el, er, ec, reg } = this;
    let T = this.T;
    // ¿se sale de la zona recogida?
    const m = 0.2;
    for (let i = 0; i < NB; i++) {
      const o = i * 3;
      if (P[o] - m < reg[0] || P[o + 1] - m < reg[1] || P[o + 2] - m < reg[2] || P[o] + m > reg[3] || P[o + 1] + m > reg[4] || P[o + 2] + m > reg[5]) { this._recoge(); break; }
    }
    T = this.T;
    // los del tramo anterior pasan a ser la referencia: un triángulo ya conocido conserva su cara buena
    let x = this.cn; this.cn = this.cn0; this.cn0 = x; x = this.ct; this.ct = this.ct0; this.ct0 = x; x = this.cs; this.cs = this.cs0; this.cs0 = x;
    const { cn, ct, cs, cn0, ct0, cs0 } = this;
    const nt = this.nt;
    let bi = -1, nl = 0;
    const L = LISTA;
    for (let e = 0; e < this.ne; e++) {
      const i = eb[e];
      if (i !== bi) { // triángulos cuya caja toca la de la pieza
        bi = i; nl = 0;
        let x0 = 1e9, y0 = 1e9, z0 = 1e9, x1 = -1e9, y1 = -1e9, z1 = -1e9;
        for (let f = e; f < this.ne && eb[f] === i; f++) {
          gira(Q, i * 4, el[f * 3], el[f * 3 + 1], el[f * 3 + 2]);
          const x = (ec[f * 3] = P[i * 3] + R[0]), y = (ec[f * 3 + 1] = P[i * 3 + 1] + R[1]), z = (ec[f * 3 + 2] = P[i * 3 + 2] + R[2]), r = er[f];
          if (x - r < x0) x0 = x - r; if (y - r < y0) y0 = y - r; if (z - r < z0) z0 = z - r; if (x + r > x1) x1 = x + r; if (y + r > y1) y1 = y + r; if (z + r > z1) z1 = z + r;
        }
        const g = 0.03 + dt * (Math.abs(V[i * 3]) + Math.abs(V[i * 3 + 1]) + Math.abs(V[i * 3 + 2]) + 0.25 * (Math.abs(W[i * 3]) + Math.abs(W[i * 3 + 1]) + Math.abs(W[i * 3 + 2])));
        this.gBody = g;
        x0 -= g; y0 -= g; z0 -= g; x1 += g; y1 += g; z1 += g;
        for (let t = 0, q = 0; t < nt; t++, q += 6) if (tb[q + 1] <= y1 && tb[q + 4] >= y0 && tb[q] <= x1 && tb[q + 3] >= x0 && tb[q + 2] <= z1 && tb[q + 5] >= z0) L[nl++] = t;
      }
      const g = er[e] + this.gBody, x = ec[e * 3], y = ec[e * 3 + 1], z = ec[e * 3 + 2];
      let n = 0;
      for (let k = 0; k < nl && n < MAX_CAND; k++) {
        const t = L[k], q = t * 6;
        if (tb[q] > x + g || tb[q + 3] < x - g || tb[q + 1] > y + g || tb[q + 4] < y - g || tb[q + 2] > z + g || tb[q + 5] < z - g) continue;
        const o = t * PESO_TRI;
        const d = T[o + 9] * x + T[o + 10] * y + T[o + 11] * z - T[o + 12];
        if (d > g || d < -g) continue;
        let cara = d >= 0 ? 1 : -1;
        for (let j = 0, m0 = cn0[e]; j < m0; j++) if (ct0[e * MAX_CAND + j] === t) { const c0 = cs0[e * MAX_CAND + j]; if (c0 !== cara && dentro(T, o, x, y, z)) cara = c0; break; }
        ct[e * MAX_CAND + n] = t; cs[e * MAX_CAND + n] = cara; n++;
      }
      cn[e] = n;
    }
    if (this.t < 0.3) this._tras_pared();
  }

  /** Al morir pegado a una pared puede haber un brazo al otro lado: su cara buena es la del tronco. */
  _tras_pared() {
    const { P, T, eb, ec, cn, ct, cs } = this;
    for (let e = 0; e < this.ne; e++) {
      const i = eb[e];
      if (i < 3) continue;
      const rf = 2; // pecho
      const ax = P[rf * 3], ay = P[rf * 3 + 1], az = P[rf * 3 + 2];
      // a la altura de la esfera, sobre el eje del cuerpo: las piernas se comparan con la pelvis
      const bajo = i !== ARMA && /muslo|pierna|pie/.test(PIEZAS[i].id);
      const ox = bajo ? P[0] : ax, oy = bajo ? Math.max(ec[e * 3 + 1] + 0.05, P[1] - 0.5) : ay, oz = bajo ? P[2] : az;
      for (let k = 0; k < cn[e]; k++) {
        const o = ct[e * MAX_CAND + k] * PESO_TRI;
        const d1 = T[o + 9] * ox + T[o + 10] * oy + T[o + 11] * oz - T[o + 12];
        const d2 = T[o + 9] * ec[e * 3] + T[o + 10] * ec[e * 3 + 1] + T[o + 11] * ec[e * 3 + 2] - T[o + 12];
        if (d1 * d2 >= 0) continue;
        const u = d1 / (d1 - d2);
        if (dentro(T, o, ox + (ec[e * 3] - ox) * u, oy + (ec[e * 3 + 1] - oy) * u, oz + (ec[e * 3 + 2] - oz) * u)) cs[e * MAX_CAND + k] = d1 > 0 ? 1 : -1;
      }
    }
  }

  // ---------------------------------------------------------------------------------------------- un paso
  _paso(h) {
    const { P, Q, PP, QP, V, W, eL, eW, toca } = this;
    const nb = this.arma ? NB : NP, { puja, ex, ez } = this, pujaC = this.hPel > 0.265 ? 0.7 : 0;
    const ih = 1 / h, moja = this.moja, cota = moja ? this.col.agua.cota : 0;
    for (let k = 0; k < 2; k++) {
      const [f, x, z] = this.espin[k]; if (!f) continue;
      const a = PIE[k] * 3, b = PIERNA[k] * 3; V[a] += x * f * h; V[a + 2] += z * f * h; V[b] += x * f * h * 0.5; V[b + 2] += z * f * h * 0.5;
    }
    for (let i = 0; i < nb; i++) {
      const a = i * 3, c = i * 4;
      V[a + 1] -= G * h;
      if (moja) { // empuje y resistencia del agua: se hunde despacio y se posa en el fondo, sin dar tumbos
        const d = Math.min(1, Math.max(0, (cota - P[a + 1]) * 5 + 0.5)), r = 1 - d * Math.min(0.9, h * 3.2);
        V[a] *= r; V[a + 1] = V[a + 1] * r + G * h * d * (i === ARMA ? 0.2 : 0.82); V[a + 2] *= r;
        W[a] *= r; W[a + 1] *= r; W[a + 2] *= r;
      }
      if (puja && i < 4) { const k = puja * (i === 0 ? pujaC : i === 1 ? 0.5 + pujaC * 0.5 : 1) * h; V[a] += ex * k; V[a + 2] += ez * k; }
      PP[a] = P[a]; PP[a + 1] = P[a + 1]; PP[a + 2] = P[a + 2];
      QP[c] = Q[c]; QP[c + 1] = Q[c + 1]; QP[c + 2] = Q[c + 2]; QP[c + 3] = Q[c + 3];
      P[a] += V[a] * h; P[a + 1] += V[a + 1] * h; P[a + 2] += V[a + 2] * h;
      suma(Q, c, W[a] * h, W[a + 1] * h, W[a + 2] * h);
      gira(Q, c, eL[a], eL[a + 1], eL[a + 2]);
      eW[a] = R[0]; eW[a + 1] = R[1]; eW[a + 2] = R[2];
      toca[i] = 0;
    }
    this._angulos(h);
    if (this.arma && !this.armaSuelta) this._agarre(h);
    this._tirones(h);
    this._anclas();
    this._pares();
    this._contactos(h);
    // velocidades nuevas. Al asentarse, cada paso se queda en una fracción de lo que se movería: se para del todo sin saltos,
    // aunque los topes y los apoyos sigan empujándose entre sí
    const fr = this.frena, libre = this.bajoP > 1e8, alzaP = libre ? 0 : suave((this.hPec - this.bajoP) / 0.03) * 0.96, alzaC = libre ? 0 : suave((this.hPel - this.bajoC) / 0.03) * 0.96; // el tronco ya no se incorpora
    const yace = this.caido, blando = 1 - Math.min(0.9, h * AMORTIGUA), duro = 1 - h * 10;
    for (let i = 0; i < nb; i++) {
      const a = i * 3, c = i * 4;
      if (fr < 1) {
        P[a] = PP[a] + (P[a] - PP[a]) * fr; P[a + 1] = PP[a + 1] + (P[a + 1] - PP[a + 1]) * fr; P[a + 2] = PP[a + 2] + (P[a + 2] - PP[a + 2]) * fr;
        giroPaso(Q, QP, c, GIR);
        Q[c] = QP[c]; Q[c + 1] = QP[c + 1]; Q[c + 2] = QP[c + 2]; Q[c + 3] = QP[c + 3];
        suma(Q, c, GIR[0] * fr, GIR[1] * fr, GIR[2] * fr);
      }
      const alza = i < 2 ? alzaC : i < 4 ? alzaP : 0;
      if (alza > 0 && P[a + 1] > PP[a + 1]) P[a + 1] = PP[a + 1] + (P[a + 1] - PP[a + 1]) * (1 - alza);
      V[a] = (P[a] - PP[a]) * ih; V[a + 1] = (P[a + 1] - PP[a + 1]) * ih; V[a + 2] = (P[a + 2] - PP[a + 2]) * ih;
      // q · qp⁻¹
      const x = Q[c], y = Q[c + 1], z = Q[c + 2], w = Q[c + 3], px = -QP[c], py = -QP[c + 1], pz = -QP[c + 2], pw = QP[c + 3];
      const s = w * pw - x * px - y * py - z * pz < 0 ? -2 * ih : 2 * ih;
      W[a] = (w * px + x * pw + y * pz - z * py) * s; W[a + 1] = (w * py + y * pw + z * px - x * pz) * s; W[a + 2] = (w * pz + z * pw + x * py - y * px) * s;
      const f = toca[i] ? 1 - h * 4 : 1 - h * 0.25;
      W[a] *= f; W[a + 1] *= f; W[a + 2] *= f;
      const g = toca[i] ? 1 - h * 0.6 : 1 - h * 0.08;
      V[a] *= g; V[a + 1] *= g; V[a + 2] *= g;
      // tras el primer golpe contra el suelo el tejido se come el rebote: sin esto, brazos y muslos hacían de pértiga y el
      // tronco se incorporaba solo
      if (yace && V[a + 1] > 0 && i !== ARMA) V[a + 1] *= i < 4 ? blando : duro;
      const v2 = V[a] * V[a] + V[a + 1] * V[a + 1] + V[a + 2] * V[a + 2], w2 = W[a] * W[a] + W[a + 1] * W[a + 1] + W[a + 2] * W[a + 2];
      if (!(v2 < VMAX * VMAX) || !(w2 < WMAX * WMAX)) this._topaVel(i);
    }
    this._roceInterno(h);
    this._energia(h);
  }

  /**
   * Un cuerpo muerto no gana energía: topes, choques propios y apoyos corrigen posiciones y sin esto parte acababa en
   * velocidad (el tronco se incorporaba solo, el arma salía despedida). Lo que sobre se quita a la velocidad de todo el cuerpo.
   */
  _energia(h) {
    const { P, V, W, eW, im, iP, iA } = this;
    let K = 0, U = 0;
    for (let i = 0; i < NP; i++) {
      const a = i * 3;
      const w = W[a] * eW[a] + W[a + 1] * eW[a + 1] + W[a + 2] * eW[a + 2], w2 = W[a] * W[a] + W[a + 1] * W[a + 1] + W[a + 2] * W[a + 2];
      K += 0.5 * ((V[a] * V[a] + V[a + 1] * V[a + 1] + V[a + 2] * V[a + 2]) / im[i] + (w * w) / iA[i] + Math.max(0, w2 - w * w) / iP[i]);
      U += (G * P[a + 1]) / im[i];
    }
    const E = K + U;
    if (this.eTot !== null) {
      const sobra = E - this.eTot - (this.hayTono ? 260 * h : 0) - (this.puja * 60 * 1.2 + (this.espin[0][0] + this.espin[1][0]) * 6) * h; // mientras hay tono, los músculos ponen algo
      if (sobra > 0 && this.vuela) { // lanzado por una explosión: se frena lo que se agita, no el vuelo del conjunto
        let m = 0, x = 0, y = 0, z = 0;
        for (let i = 0; i < NP; i++) { const q = 1 / im[i]; m += q; x += V[i * 3] * q; y += V[i * 3 + 1] * q; z += V[i * 3 + 2] * q; }
        x /= m; y /= m; z /= m;
        const Kc = 0.5 * m * (x * x + y * y + z * z), Kr = Math.max(1e-6, K - Kc), k = Kr > sobra ? Math.sqrt((Kr - sobra) / Kr) : 0;
        for (let i = 0; i < NP; i++) { const q = i * 3; V[q] = x + (V[q] - x) * k; V[q + 1] = y + (V[q + 1] - y) * k; V[q + 2] = z + (V[q + 2] - z) * k; W[q] *= k; W[q + 1] *= k; W[q + 2] *= k; }
        this.eTot = U + Kc + Kr * k * k;
        return;
      }
      if (sobra > 0) {
        const k = K > sobra ? Math.sqrt((K - sobra) / K) : 0;
        for (let a = 0; a < NP * 3; a++) { V[a] *= k; W[a] *= k; }
        this.eTot = U + K * k * k;
        return;
      }
    }
    this.eTot = E;
  }

  /** El arma ya suelta: la mueve el cuerpo, pero no sale volando. */
  _topaArma() {
    const { V, W } = this, a = ARMA * 3;
    const m = this.vArma;
    const v = Math.hypot(V[a], V[a + 1], V[a + 2]);
    if (v > m) { const k = m / v; V[a] *= k; V[a + 1] *= k; V[a + 2] *= k; }
    if (this.t > 0.35 && V[a + 1] > 0.9) V[a + 1] = 0.9;
    const w = Math.hypot(W[a], W[a + 1], W[a + 2]);
    if (w > 9) { const k = 9 / w; W[a] *= k; W[a + 1] *= k; W[a + 2] *= k; }
    // de punta en el suelo no se queda: se vuelca
    const { eW } = this, inc = Math.abs(eW[a + 1]);
    this.armaDePie = inc > 0.34;
    if (inc > 0.3 && this.toca[ARMA]) {
      const s = Math.sign(eW[a + 1]) || 1; let x = s * eW[a + 2], z = -s * eW[a]; const l = Math.hypot(x, z); // eje que baja la punta alta
      if (l > 0.02) { x /= l; z /= l; } else { x = 1; z = 0; }
      const k = 0.35 + inc * 0.35; W[a] += x * k; W[a + 2] += z * k;
    }
  }

  /** Músculos (con par limitado) y topes de las articulaciones. */
  _angulos(h) {
    const { Q, jh, jp, jbis, jt, jl, qObj, tono, par, iP, iA, eW } = this;
    const h2 = h * h;
    const tn = this.hayTono;
    const enc = this.encoge * suave(this.t / 0.22);
    for (let j = 0; j < this.nj; j++) {
      const c = jh[j], p = jp[j], cq = c * 4, pq = p * 4;
      const ax = Q[pq], ay = Q[pq + 1], az = Q[pq + 2], aw = Q[pq + 3], bx = Q[cq], by = Q[cq + 1], bz = Q[cq + 2], bw = Q[cq + 3];
      // giro relativo: conj(padre)·hijo
      let x = aw * bx - ax * bw - ay * bz + az * by, y = aw * by - ay * bw - az * bx + ax * bz, z = aw * bz - az * bw - ax * by + ay * bx, w = aw * bw + ax * bx + ay * by + az * bz;
      if (w < 0) { x = -x; y = -y; z = -z; w = -w; }
      let ex = 0, ey = 0, ez = 0; // corrección en ejes del padre
      const k = tono[j];
      if (tn && k > 0.01) {
        // hacia la postura de la muerte: objetivo·conj(rel)
        const o = j * 4;
        const ox = qObj[o], oy = qObj[o + 1], oz = qObj[o + 2], ow = qObj[o + 3];
        let dx = -ow * x + ox * w - oy * z + oz * y, dy = -ow * y + oy * w - oz * x + ox * z, dz = -ow * z + oz * w - ox * y + oy * x;
        const dw = ow * w + ox * x + oy * y + oz * z;
        const s = dw < 0 ? -2 : 2;
        dx *= s; dy *= s; dz *= s;
        const u = this.dobla[j];
        if (u) { const f = u * enc; const q = j * 9 + (jbis[j] ? 0 : 3); dx += jt[q] * f; dy += jt[q + 1] * f; dz += jt[q + 2] * f; }
        const th = Math.sqrt(dx * dx + dy * dy + dz * dz);
        if (th > 1e-5) {
          const nx = dx / th, ny = dy / th, nz = dz / th;
          const wj = iP[c] + iP[p]; // basta la inercia transversal
          const kk = (par[j] / 0.32) * k;
          let l = th / (wj + 1 / (kk * h2));
          const m = par[j] * k * h2;
          if (l > m) l = m;
          ex = nx * l * wj; ey = ny * l * wj; ez = nz * l * wj;
        }
      }
      // grados de libertad
      const q = j * 9;
      const tx = jt[q], ty = jt[q + 1], tz = jt[q + 2];
      const pr = x * tx + y * ty + z * tz;
      const n = 1 / Math.sqrt(pr * pr + w * w + 1e-18);
      const st = pr * n, ct_ = w * n; // giro qt = (t·st, ct)
      const giro = 2 * Math.atan2(st, ct_);
      const gx = tx * st, gy = ty * st, gz = tz * st;
      let sx, sy, sz, sw;
      if (jbis[j]) { sx = ct_ * x - gx * w - gy * z + gz * y; sy = ct_ * y - gy * w - gz * x + gx * z; sz = ct_ * z - gz * w - gx * y + gy * x; sw = ct_ * w + gx * x + gy * y + gz * z; } // conj(qt)·q
      else { sx = -w * gx + x * ct_ - y * gz + z * gy; sy = -w * gy + y * ct_ - z * gx + x * gz; sz = -w * gz + z * ct_ - x * gy + y * gx; sw = w * ct_ + x * gx + y * gy + z * gz; } // q·conj(qt)
      const sl = Math.sqrt(sx * sx + sy * sy + sz * sz);
      const f = sl < 1e-6 ? 2 : (2 * Math.atan2(sl, sw)) / sl;
      const va = (sx * jt[q + 3] + sy * jt[q + 4] + sz * jt[q + 5]) * f, vb = (sx * jt[q + 6] + sy * jt[q + 7] + sz * jt[q + 8]) * f;
      const l = j * 6;
      const dg = giro < jl[l] ? jl[l] - giro : giro > jl[l + 1] ? jl[l + 1] - giro : 0;
      const ra = va / (va < 0 ? -jl[l + 2] : jl[l + 3]), rb = vb / (vb < 0 ? -jl[l + 4] : jl[l + 5]);
      const e2 = ra * ra + rb * rb;
      let lx = 0, ly = 0, lz = 0, hay = 0;
      if (e2 > 1) {
        const s = 1 / Math.sqrt(e2) - 1;
        const da = va * s, db = vb * s;
        lx = jt[q + 3] * da + jt[q + 6] * db; ly = jt[q + 4] * da + jt[q + 7] * db; lz = jt[q + 5] * da + jt[q + 8] * db;
        hay = 1;
        if (jbis[j]) { // medido ya flexionado: llevarlo a ejes del padre con qt
          const ux = 2 * (gy * lz - gz * ly), uy = 2 * (gz * lx - gx * lz), uz = 2 * (gx * ly - gy * lx);
          const vx = lx + ct_ * ux + gy * uz - gz * uy, vy = ly + ct_ * uy + gz * ux - gx * uz, vz = lz + ct_ * uz + gx * uy - gy * ux;
          lx = vx; ly = vy; lz = vz;
        }
      }
      if (dg !== 0) {
        hay = 1;
        if (jbis[j]) { lx += tx * dg; ly += ty * dg; lz += tz * dg; } else { // el eje de giro, inclinado por el vaivén
          const ux = 2 * (sy * tz - sz * ty), uy = 2 * (sz * tx - sx * tz), uz = 2 * (sx * ty - sy * tx);
          lx += (tx + sw * ux + sy * uz - sz * uy) * dg; ly += (ty + sw * uy + sz * ux - sx * uz) * dg; lz += (tz + sw * uz + sx * uy - sy * ux) * dg;
        }
      }
      if (hay) {
        // el tope manda: quitar del músculo lo que empuje contra él
        const c2 = ex * lx + ey * ly + ez * lz;
        if (c2 < 0) { const s = c2 / (lx * lx + ly * ly + lz * lz); ex -= lx * s; ey -= ly * s; ez -= lz * s; }
        // repartir una corrección grande en varios pasos (pose de partida imposible): 14 rad/s como mucho
        const m = Math.sqrt(lx * lx + ly * ly + lz * lz), mx = 14 * h, s = m > mx ? mx / m : 0.85;
        ex += lx * s; ey += ly * s; ez += lz * s;
      }
      if (ex === 0 && ey === 0 && ez === 0) continue;
      // a mundo y repartir según la inercia de cada pieza en ese eje
      const ux = 2 * (ay * ez - az * ey), uy = 2 * (az * ex - ax * ez), uz = 2 * (ax * ey - ay * ex);
      const wx = ex + aw * ux + ay * uz - az * uy, wy = ey + aw * uy + az * ux - ax * uz, wz = ez + aw * uz + ax * uy - ay * ux;
      const m2 = wx * wx + wy * wy + wz * wz;
      const cp = (eW[p * 3] * wx + eW[p * 3 + 1] * wy + eW[p * 3 + 2] * wz), cc = (eW[c * 3] * wx + eW[c * 3 + 1] * wy + eW[c * 3 + 2] * wz);
      const wp = iP[p] + (iA[p] - iP[p]) * cp * cp / m2, wc = iP[c] + (iA[c] - iP[c]) * cc * cc / m2;
      const fp = wp / (wp + wc), fc = 1 - fp;
      suma(Q, pq, -wx * fp, -wy * fp, -wz * fp);
      suma(Q, cq, wx * fc, wy * fc, wz * fc);
    }
  }

  /** Une cada pieza a su padre por el centro de la articulación. */
  _anclas() {
    const { P, Q, aP, aH, jh, jp, im, iP, iA, eW } = this;
    for (let j = 0; j < this.nj; j++) {
      const c = jh[j], p = jp[j], c3 = c * 3, p3 = p * 3, a = j * 3;
      gira(Q, p * 4, aP[a], aP[a + 1], aP[a + 2]); const px = R[0], py = R[1], pz = R[2];
      gira(Q, c * 4, aH[a], aH[a + 1], aH[a + 2]); const cx = R[0], cy = R[1], cz = R[2];
      let dx = P[c3] + cx - P[p3] - px, dy = P[c3 + 1] + cy - P[p3 + 1] - py, dz = P[c3 + 2] + cz - P[p3 + 2] - pz;
      const d = Math.sqrt(dx * dx + dy * dy + dz * dz);
      if (d < 1e-9) continue;
      dx /= d; dy /= d; dz /= d;
      // brazos de palanca × n
      const ax = py * dz - pz * dy, ay = pz * dx - px * dz, az = px * dy - py * dx;
      const bx = cy * dz - cz * dy, by = cz * dx - cx * dz, bz = cx * dy - cy * dx;
      const ka = (iA[p] - iP[p]) * (eW[p3] * ax + eW[p3 + 1] * ay + eW[p3 + 2] * az), kb = (iA[c] - iP[c]) * (eW[c3] * bx + eW[c3 + 1] * by + eW[c3 + 2] * bz);
      const Ax = iP[p] * ax + eW[p3] * ka, Ay = iP[p] * ay + eW[p3 + 1] * ka, Az = iP[p] * az + eW[p3 + 2] * ka;
      const Bx = iP[c] * bx + eW[c3] * kb, By = iP[c] * by + eW[c3 + 1] * kb, Bz = iP[c] * bz + eW[c3 + 2] * kb;
      const l = d / (im[p] + im[c] + ax * Ax + ay * Ay + az * Az + bx * Bx + by * By + bz * Bz);
      const lp = l * im[p], lc = l * im[c];
      P[p3] += dx * lp; P[p3 + 1] += dy * lp; P[p3 + 2] += dz * lp;
      P[c3] -= dx * lc; P[c3 + 1] -= dy * lc; P[c3 + 2] -= dz * lc;
      suma(Q, p * 4, Ax * l, Ay * l, Az * l);
      suma(Q, c * 4, -Bx * l, -By * l, -Bz * l);
    }
  }

  /** Tirón de fuerza limitada de una pieza (en su centro) hacia un punto. */
  _tira(i, x, y, z, F, h) {
    const { P, im } = this;
    const a = i * 3;
    const dx = x - P[a], dy = y - P[a + 1], dz = z - P[a + 2];
    const d = Math.sqrt(dx * dx + dy * dy + dz * dz);
    if (d < 0.02) return;
    const w = im[i], h2 = h * h;
    const s = Math.min(d / (w + 1 / (F * 6 * h2)), F * h2) * w / d;
    // y freno, para que la mano llegue y no pase de largo
    const vx = P[a] - this.PP[a], vy = P[a + 1] - this.PP[a + 1], vz = P[a + 2] - this.PP[a + 2];
    const f = 9 * h;
    P[a] += dx * s - vx * f; P[a + 1] += dy * s - vy * f; P[a + 2] += dz * s - vz * f;
  }

  _tirones(h) {
    for (let k = 0; k < 2; k++) {
      const m = this.mano[k];
      if (!m.on || this.t < m.t) continue;
      const f = suave((this.t - m.t) / 0.12) * suave((m.fin - this.t) / 0.3) * m.k;
      if (f <= 0.01) continue;
      const i = k ? ID.mano_r : ID.mano_l, a = i * 3, P = this.P;
      const x = P[a], y = P[a + 1], z = P[a + 2];
      this._tira(i, m.x, m.y, m.z, m.F * f, h);
      const c = this.im[2] / this.im[i]; // y el hombro recibe la reacción: el brazo tira del cuerpo, no al revés
      P[6] -= (P[a] - x) * c; P[7] -= (P[a + 1] - y) * c; P[8] -= (P[a + 2] - z) * c;
    }
  }

  /** La mano derecha aún sujeta el arma. */
  _agarre(h) {
    const { P, Q, im } = this;
    const m = ID.mano_r;
    if (!this.agarrado) { // punto del arma (la empuñadura) en ejes de la mano, y orientación relativa
      gira(Q, ARMA * 4, -this.comArma.x, -this.comArma.y, -this.comArma.z);
      giraInv(Q, m * 4, P[ARMA * 3] + R[0] - P[m * 3], P[ARMA * 3 + 1] + R[1] - P[m * 3 + 1], P[ARMA * 3 + 2] + R[2] - P[m * 3 + 2]);
      this.gx = R[0]; this.gy = R[1]; this.gz = R[2];
      relativo(Q, m * 4, ARMA * 4, QA, 0);
      this.agarrado = true;
      this.gq = [QA[0], QA[1], QA[2], QA[3]];
    }
    // orientación: el arma sigue a la mano
    const o = m * 4, a = ARMA * 4;
    const gq = this.gq;
    // q objetivo = mano·gq
    const mx = Q[o], my = Q[o + 1], mz = Q[o + 2], mw = Q[o + 3];
    const tx = mw * gq[0] + mx * gq[3] + my * gq[2] - mz * gq[1], ty = mw * gq[1] + my * gq[3] + mz * gq[0] - mx * gq[2], tz = mw * gq[2] + mz * gq[3] + mx * gq[1] - my * gq[0], tw = mw * gq[3] - mx * gq[0] - my * gq[1] - mz * gq[2];
    const x = Q[a], y = Q[a + 1], z = Q[a + 2], w = Q[a + 3];
    let ex = -tw * x + tx * w - ty * z + tz * y, ey = -tw * y + ty * w - tz * x + tx * z, ez = -tw * z + tz * w - tx * y + ty * x;
    const ew = tw * w + tx * x + ty * y + tz * z;
    const s = (ew < 0 ? -2 : 2) * 0.5;
    ex *= s; ey *= s; ez *= s;
    const fa = this.iP[ARMA] / (this.iP[ARMA] + this.iP[m]);
    suma(Q, a, ex * fa, ey * fa, ez * fa); suma(Q, o, -ex * (1 - fa), -ey * (1 - fa), -ez * (1 - fa));
    // posición
    gira(Q, o, this.gx, this.gy, this.gz); const px = P[m * 3] + R[0], py = P[m * 3 + 1] + R[1], pz = P[m * 3 + 2] + R[2];
    gira(Q, a, -this.comArma.x, -this.comArma.y, -this.comArma.z);
    const dx = px - P[ARMA * 3] - R[0], dy = py - P[ARMA * 3 + 1] - R[1], dz = pz - P[ARMA * 3 + 2] - R[2];
    const ka = im[ARMA] / (im[ARMA] + im[m] * 0.5);
    P[ARMA * 3] += dx * ka; P[ARMA * 3 + 1] += dy * ka; P[ARMA * 3 + 2] += dz * ka;
    P[m * 3] -= dx * (1 - ka); P[m * 3 + 1] -= dy * (1 - ka); P[m * 3 + 2] -= dz * (1 - ka);
    void h;
  }

  _segmentos() {
    const { P, Q, sg, sw } = this;
    for (let i = 0; i < NB; i++) {
      const o = i * 6, a = i * 3;
      gira(Q, i * 4, sg[o], sg[o + 1], sg[o + 2]); sw[o] = P[a] + R[0]; sw[o + 1] = P[a + 1] + R[1]; sw[o + 2] = P[a + 2] + R[2];
      gira(Q, i * 4, sg[o + 3], sg[o + 4], sg[o + 5]); sw[o + 3] = P[a] + R[0]; sw[o + 4] = P[a + 1] + R[1]; sw[o + 5] = P[a + 2] + R[2];
    }
  }

  /** Que los brazos no atraviesen el tronco ni una pierna la otra. */
  _pares() {
    this._segmentos();
    const { P, pa, pb, ph, sw, im } = this;
    const n = pa.length;
    for (let k = 0; k < n; k++) {
      const a = pa[k], b = pb[k];
      if (a === ARMA && !this.arma) continue;
      // descarte rápido por centros
      const dx = P[a * 3] - P[b * 3], dy = P[a * 3 + 1] - P[b * 3 + 1], dz = P[a * 3 + 2] - P[b * 3 + 2];
      if (dx * dx + dy * dy + dz * dz > (a === ARMA ? 0.95 : 0.42)) continue;
      const d = distSeg(sw, a * 6, b * 6);
      if (a === ARMA) { this._arma(k, b, d); continue; }
      const f = ph[k] - d;
      if (f <= 0 || d < 1e-5) continue;
      const nx = SEG[0] / d, ny = SEG[1] / d, nz = SEG[2] / d; // de b hacia a
      const corr = Math.min(f, 0.006);
      this._sepa(a, b, nx, ny, nz, corr, im[a] / (im[a] + im[b]));
    }
  }

  /**
   * El arma contra una pieza b (d: distancia entre sus ejes, en SEG la dirección). Recuerda por qué lado del cuerpo estaba: si se mete, sale
   * por ahí, no por el otro. No sostiene al cuerpo: si queda debajo, se escurre hacia fuera por el suelo.
   */
  _arma(k, b, d) {
    const { P, Q, PP, ph, pr } = this, q = ARMA * 3, L = this.ladoArma ??= new Float64Array(this.pa.length * 3), o = k * 3;
    let nx, ny, nz;
    if (d > 1e-4) { nx = SEG[0] / d; ny = SEG[1] / d; nz = SEG[2] / d; } else { nx = ny = nz = 0; }
    if (this.t < 0.004 || (d > pr[k] * 0.75 && d > 1e-4)) { // a salvo: se anota el lado, en ejes de la pieza
      giraInv(Q, b * 4, nx, ny, nz); L[o] = R[0]; L[o + 1] = R[1]; L[o + 2] = R[2];
      if (d >= ph[k]) return;
    } else {
      gira(Q, b * 4, L[o], L[o + 1], L[o + 2]);
      const m = nx * R[0] + ny * R[1] + nz * R[2], w = m < 0.35 ? 1 : 1 - (m - 0.35) / 0.65; // cuanto más torcido respecto a su lado, más manda el lado
      nx = nx * (m < 0 ? -0.15 : 1 - w) + R[0] * w; ny = ny * (m < 0 ? -0.15 : 1 - w) + R[1] * w; nz = nz * (m < 0 ? -0.15 : 1 - w) + R[2] * w;
      if (m < 0) d = -d;
    }
    let f = ph[k] - d;
    if (f <= 0) return;
    if (this.toca[ARMA] && b < 3 && Math.abs(ny) > 0.55) { // aplastada contra el suelo: se escurre hacia el lado más corto
      let x = P[q] - P[b * 3], z = P[q + 2] - P[b * 3 + 2]; const l = Math.hypot(x, z);
      if (l < 0.03) { x = this.costado; z = 0; } else { x /= l; z /= l; }
      nx = x; ny = 0.05; nz = z; f = Math.min(f, 0.004);
    }
    if (ny < 0 && this.toca[ARMA]) ny = 0; // nunca contra el suelo
    const l = 1 / (Math.hypot(nx, ny, nz) || 1); nx *= l; ny *= l; nz *= l;
    const corr = Math.min(f, this.t < 0.02 ? 0.002 : 0.011);
    this._sepa(ARMA, b, nx, ny, nz, corr, 1);
    const c = corr * 0.85; PP[q] += nx * c; PP[q + 1] += ny * c; PP[q + 2] += nz * c; // casi toda la corrección va sin velocidad
  }

  _sepa(a, b, nx, ny, nz, c, fa) {
    const { P, Q } = this;
    // reparto entre traslación y giro según el brazo de palanca (aproximado: mitad y mitad en los miembros)
    const k = 0.6;
    P[a * 3] += nx * c * fa; P[a * 3 + 1] += ny * c * fa; P[a * 3 + 2] += nz * c * fa;
    P[b * 3] -= nx * c * (1 - fa); P[b * 3 + 1] -= ny * c * (1 - fa); P[b * 3 + 2] -= nz * c * (1 - fa);
    const rx = SEG[3] - P[a * 3], ry = SEG[4] - P[a * 3 + 1], rz = SEG[5] - P[a * 3 + 2];
    const r2 = rx * rx + ry * ry + rz * rz;
    if (r2 > 1e-4) { const s = (k * c * fa) / Math.max(r2, 0.01); suma(Q, a * 4, (ry * nz - rz * ny) * s, (rz * nx - rx * nz) * s, (rx * ny - ry * nx) * s); }
  }

  /** Contacto de las esferas con el mundo, con rozamiento. */
  _contactos(h) {
    const { P, Q, PP, QP, T, eb, el, er, ec, cn, ct, cs, im, iP, iA, eW, toca } = this;
    const rec = 2.2 * h; // lo que se saca por paso de una penetración que ya había
    for (let e = 0; e < this.ne; e++) {
      const n = cn[e];
      if (!n) continue;
      const i = eb[e], a = i * 3, r = er[e];
      const lx = el[e * 3], ly = el[e * 3 + 1], lz = el[e * 3 + 2];
      gira(Q, i * 4, lx, ly, lz);
      let x = P[a] + R[0], y = P[a + 1] + R[1], z = P[a + 2] + R[2];
      let cara = 0;
      for (let vuelta = 0; vuelta < 2; vuelta++) { // primero caras; aristas solo si hace falta
        let arista = 0;
        for (let k = 0; k < n; k++) {
          const o = ct[e * MAX_CAND + k] * PESO_TRI, sg = cs[e * MAX_CAND + k];
          let nx = T[o + 9], ny = T[o + 10], nz = T[o + 11];
          const d = (nx * x + ny * y + nz * z - T[o + 12]) * sg;
          if (d >= r || d < -0.35) continue;
          const vx = x - T[o], vy = y - T[o + 1], vz = z - T[o + 2];
          const d20 = vx * T[o + 3] + vy * T[o + 4] + vz * T[o + 5], d21 = vx * T[o + 6] + vy * T[o + 7] + vz * T[o + 8];
          const u = (T[o + 15] * d20 - T[o + 14] * d21) * T[o + 16], v = (T[o + 13] * d21 - T[o + 14] * d20) * T[o + 16];
          let prof;
          if (u >= -1e-4 && v >= -1e-4 && u + v <= 1.0001) {
            if (vuelta) continue;
            nx *= sg; ny *= sg; nz *= sg; prof = r - d; cara = 1;
          } else {
            if (!vuelta) { arista = 1; continue; }
            const q2 = cercano(T, o, x, y, z);
            if (q2 >= r * r || q2 < 1e-10) continue;
            const q = Math.sqrt(q2);
            nx = (x - CP[0]) / q; ny = (y - CP[1]) / q; nz = (z - CP[2]) / q;
            if ((nx * T[o + 9] + ny * T[o + 10] + nz * T[o + 11]) * sg < -0.1) continue; // ya se ha pasado de cara
            prof = r - q;
          }
          // lo que se ha acercado en este paso; el resto ya estaba dentro y se saca despacio, sin dar velocidad
          const rx = x - nx * r - P[a], ry = y - ny * r - P[a + 1], rz = z - nz * r - P[a + 2];
          gira(QP, i * 4, lx, ly, lz);
          const mx = x - PP[a] - R[0], my = y - PP[a + 1] - R[1], mz = z - PP[a + 2] - R[2]; // movimiento del centro de la esfera
          const mn = mx * nx + my * ny + mz * nz;
          const entra = mn < 0 ? -mn : 0;
          let fuera = prof - entra;
          if (fuera < 0) fuera = 0; else if (fuera > rec) fuera = rec;
          const c = Math.min(prof, entra) + fuera;
          const ax = ry * nz - rz * ny, ay = rz * nx - rx * nz, az = rx * ny - ry * nx;
          const ka = (iA[i] - iP[i]) * (eW[a] * ax + eW[a + 1] * ay + eW[a + 2] * az);
          const Ax = iP[i] * ax + eW[a] * ka, Ay = iP[i] * ay + eW[a + 1] * ka, Az = iP[i] * az + eW[a + 2] * ka;
          const w = im[i] + ax * Ax + ay * Ay + az * Az;
          const l = c / w;
          let gx = Ax * l, gy = Ay * l, gz = Az * l, tx = nx * im[i] * l, ty = ny * im[i] * l, tz = nz * im[i] * l;
          if (fuera > 1e-6) { // la parte que ya estaba dentro mueve también la pose anterior: saca sin dar velocidad
            const f = fuera / c;
            PP[a] += tx * f; PP[a + 1] += ty * f; PP[a + 2] += tz * f;
            suma(QP, i * 4, gx * f, gy * f, gz * f);
          }
          // rozamiento: frena el deslizamiento del punto de apoyo hasta μ·N
          const wq = GIR;
          giroPaso(Q, QP, i * 4, wq);
          let sx = P[a] - PP[a] + wq[1] * rz - wq[2] * ry, sy = P[a + 1] - PP[a + 1] + wq[2] * rx - wq[0] * rz, sz = P[a + 2] - PP[a + 2] + wq[0] * ry - wq[1] * rx;
          const sn = sx * nx + sy * ny + sz * nz;
          sx -= nx * sn; sy -= ny * sn; sz -= nz * sn;
          const sm = Math.sqrt(sx * sx + sy * sy + sz * sz);
          if (sm > 1e-9) {
            const qx = -sx / sm, qy = -sy / sm, qz = -sz / sm;
            const bx = ry * qz - rz * qy, by = rz * qx - rx * qz, bz = rx * qy - ry * qx;
            const kb = (iA[i] - iP[i]) * (eW[a] * bx + eW[a + 1] * by + eW[a + 2] * bz);
            const Bx = iP[i] * bx + eW[a] * kb, By = iP[i] * by + eW[a + 1] * kb, Bz = iP[i] * bz + eW[a + 2] * kb;
            const wt = im[i] + bx * Bx + by * By + bz * Bz;
            const lt = Math.min(sm / wt, RATIO_ROCE * l);
            gx += Bx * lt; gy += By * lt; gz += Bz * lt; tx += qx * im[i] * lt; ty += qy * im[i] * lt; tz += qz * im[i] * lt;
          }
          P[a] += tx; P[a + 1] += ty; P[a + 2] += tz;
          suma(Q, i * 4, gx, gy, gz);
          gira(Q, i * 4, lx, ly, lz);
          x = P[a] + R[0]; y = P[a + 1] + R[1]; z = P[a + 2] + R[2];
          toca[i] = 1; this.tocado |= 1 << i;
          // golpe más fuerte del tramo, para el sonido
          const vn = entra / h;
          if (vn > this.golpeV && vn > 0.8 && (i < 4 || i === ARMA)) { this.golpeV = vn; this.golpeI = i; }
        }
        if (!arista || (vuelta === 0 && cara && r < 0.09)) break;
      }
      ec[e * 3] = x; ec[e * 3 + 1] = y; ec[e * 3 + 2] = z;
    }
  }

  _impactos() {
    if (this.golpeV > 1.4) {
      const i = this.golpeI;
      const arma = i === ARMA;
      if (arma ? !this.armaCaida : !this.caido) {
        if (arma) this.armaCaida = true; else this.caido = true;
        this.golpes.push({ que: arma ? 'arma' : 'cuerpo', fuerza: this.golpeV, punto: new THREE.Vector3(this.P[i * 3], this.P[i * 3 + 1], this.P[i * 3 + 2]) });
      }
    }
    this.golpeV = 0;
  }

  /** Roce interno de las articulaciones: tejido, ropa y equipo. */
  _roceInterno(h) {
    const { W, jh, jp, freno, tono, iP } = this, mas = this.tToca >= 0 ? 1 + 9 * suave((this.t - this.tToca - 0.25) / 0.9) : 1; // y en el suelo cada vez más: carne, no goma
    for (let j = 0; j < this.nj; j++) {
      const c = jh[j] * 3, p = jp[j] * 3;
      const k = freno[j] * (1 + 2.5 * tono[j]) * mas * h;
      const ic = iP[jh[j]], ip = iP[jp[j]];
      const f = k / (1 + k * (ic + ip));
      const x = (W[c] - W[p]) * f, y = (W[c + 1] - W[p + 1]) * f, z = (W[c + 2] - W[p + 2]) * f;
      W[c] -= x * ic; W[c + 1] -= y * ic; W[c + 2] -= z * ic;
      W[p] += x * ip; W[p + 1] += y * ip; W[p + 2] += z * ip;
    }
  }

  /** Se va parando y, cuando ya no se mueve, se congela. */
  _reposo(dt) {
    const alto = this.t < 4.6 && (this.hPel > 0.27 || (this.t < 3.6 && this.espin[0][0] + this.espin[1][0] > 0) || (this.armaSuelta && this.armaDePie && this.t < 3));
    let v = 0;
    const { V, W } = this;
    const nb = this.arma ? NB : NP;
    for (let i = 0; i < nb; i++) v = Math.max(v, Math.hypot(V[i * 3], V[i * 3 + 1], V[i * 3 + 2]) + 0.12 * Math.hypot(W[i * 3], W[i * 3 + 1], W[i * 3 + 2]));
    this.rapidez = v;
    // tumbado (o apoyado con el tronco) y despacio: en unas décimas se va frenando hasta quedar quieto
    const apoya = this.toca[0] || this.toca[1] || this.toca[2];
    // un brazo o una pierna que aún va cayendo no se queda en el aire
    let cae = false;
    if (this.t < 5) for (let i = 4; i < NP; i++) if (!this.toca[i] && V[i * 3 + 1] < -0.1) { cae = true; break; }
    if (alto) this.asienta = Math.max(0, this.asienta - dt * 1.5); // aún no está tumbado, o el arma sigue de pie
    else if (cae && this.asienta < 0.5) this.asienta = Math.max(0, this.asienta - dt * 1.5);
    else if (v > 1.1 && this.t < 3.4) this.asienta = Math.max(0, this.asienta - dt * 2);
    else if ((v < 0.8 && this.tToca >= 0 && this.t > this.tToca + 0.45 && apoya) || this.t > 3.2) this.asienta += dt / 0.5;
    this.frena = this.asienta <= 0 ? 1 : 1 - suave(this.asienta);
    if (this.asienta >= 1 || this.t > 7) { this.quieto = true; V.fill(0); W.fill(0); }
  }

  /** Deja de calcular ya (hace falta el hueco para otro). */
  congela() { if (this.activo) { this.quieto = true; this.V.fill(0); this.W.fill(0); } }

  // ---------------------------------------------------------------------------------------------- pose → huesos
  escribe() {
    const av = this.avatar;
    const { P, Q, M } = this;
    const b = av.b;
    const pel = b.pelvis;
    const pad = pel.parent;
    // orientación de mundo de cada hueso con pieza
    const qw = QH;
    for (let i = 0; i < NP; i++) { _q.fromArray(Q, i * 4).multiply(M.Pz[i].qEnlace); _q.toArray(qw, i * 4); }
    // pelvis: posición y giro respecto a su padre (la raíz del avatar no se mueve)
    const p0 = M.Pz[0], o = M.pos.pelvis;
    gira(Q, 0, o.x - p0.com.x, o.y - p0.com.y, o.z - p0.com.z);
    _v.set(P[0] + R[0], P[1] + R[1], P[2] + R[2]);
    this.centro.copy(_v);
    _m.copy(pad.matrixWorld).invert();
    pel.position.copy(_v.applyMatrix4(_m));
    pad.matrixWorld.decompose(_v, _q2, _esc);
    pel.quaternion.copy(_q2.normalize().invert()).multiply(_q.fromArray(qw, 0));
    const loc = (h, i, qPadre) => { h.quaternion.copy(_q2.copy(qPadre).invert()).multiply(_q.fromArray(qw, i * 4)).normalize(); };
    // columna: spine_01 lleva la pieza del abdomen; spine_02 conserva su giro local y spine_03 cierra con el pecho
    QT.fromArray(qw, 0);
    loc(b.spine_01, 1, QT);
    QT.fromArray(qw, 4).multiply(b.spine_02.quaternion);
    loc(b.spine_03, 2, QT);
    // cuello: reparte el giro de la cabeza (70 % en la base) para que no se quiebre la piel
    QT.fromArray(qw, 8);
    const cu = b.neck_01, ca = b.Head;
    // orientación de mundo del cuello = pecho·enlace del cuello, llevada hacia la de la cabeza
    _q.fromArray(Q, 8).slerp(_q2.fromArray(Q, 12), 0.7).multiply(M.giro.neck_01).normalize();
    QU.copy(_q);
    cu.quaternion.copy(_q2.copy(QT).invert()).multiply(QU).normalize();
    loc(ca, 3, QU);
    for (let s = 0; s < 2; s++) {
      const l = s ? '_r' : '_l', k = 4 + s * 6;
      const cl = b['clavicle' + l];
      QT.fromArray(qw, 8).multiply(cl.quaternion);
      loc(b['upperarm' + l], k, QT);
      loc(b['lowerarm' + l], k + 1, QT.fromArray(qw, k * 4));
      loc(b['hand' + l], k + 2, QT.fromArray(qw, (k + 1) * 4));
      loc(b['thigh' + l], k + 3, QT.fromArray(qw, 0));
      loc(b['calf' + l], k + 4, QT.fromArray(qw, (k + 3) * 4));
      loc(b['foot' + l], k + 5, QT.fromArray(qw, (k + 4) * 4));
    }
    // los dedos se aflojan
    const kd = suave((this.t - this.suelta) / 0.45);
    if (kd > 0 && this.kd !== 1) {
      const hs = av.inst.skeleton.bones;
      for (const d of M.dedos) hs[d.i].quaternion.fromArray(this.locales, d.i * 7 + 3).slerp(d.q, kd * 0.85);
      this.kd = kd;
    }
    av.correctores?.(); // huesos auxiliares (giro de antebrazo, codo, hombro…), si el avatar los tiene
    av.caraMuerta?.();
    av.model.updateMatrixWorld(true);
    if (this.arma) {
      const c = this.comArma;
      gira(Q, ARMA * 4, -c.x, -c.y, -c.z);
      _v.set(P[ARMA * 3] + R[0], P[ARMA * 3 + 1] + R[1], P[ARMA * 3 + 2] + R[2]);
      this.arma.matrix.compose(_v, _q.fromArray(Q, ARMA * 4), _esc.set(1, 1, 1));
      this.arma.matrixWorld.copy(this.arma.matrix);
    }
  }

  dispose() {
    const av = this.avatar;
    if (av && this.locales) {
      const hs = av.inst.skeleton.bones;
      for (let i = 0; i < hs.length; i++) { hs[i].position.fromArray(this.locales, i * 7); hs[i].quaternion.fromArray(this.locales, i * 7 + 3); }
      if (av._obs) av._obs.n = 0;
    }
    this.avatar = null; this.arma = null; this.activo = false; this.quieto = true;
  }
}

// ------------------------------------------------------------------------------------------------ funciones sueltas
const EMPUJA = [[0, 0.25], [1, 0.5], [2, 0.8], [3, 0.8], [4, 0.6], [10, 0.6]]; // m/s de más al recibir el tiro, por pieza
const LISTA = new Uint16Array(MAX_TRI);
const CONOCIDOS = 160, MARCA = 60000;
const VISTOS = new Uint16Array(CONOCIDOS), NUEVO = new Uint16Array(CONOCIDOS);
const CP = new Float64Array(3);
const SEG = new Float64Array(6);
const GIR = new Float64Array(3);
const QA = new Float64Array(4);
const QH = new Float64Array(NP * 4);
const DOF = new Float64Array(3);
const QT = new THREE.Quaternion();
const QU = new THREE.Quaternion();
// cuánto se encoge cada articulación mientras cae (rad, sobre su eje de flexión), en el orden de M.Jt (pieza − 1)
const ENCOGE = new Float64Array(NP - 1);
for (const [id, x] of Object.entries({ abdomen: 0.3, pecho: 0.25, cabeza: 0.3, muslo_l: -0.7, muslo_r: -0.7, pierna_l: 1.1, pierna_r: 1.1, pie_l: -0.2, pie_r: -0.2 })) ENCOGE[ID[id] - 1] = x;

function relativo(Q, p, c, out, o) { // conj(padre)·hijo
  const ax = Q[p], ay = Q[p + 1], az = Q[p + 2], aw = Q[p + 3], bx = Q[c], by = Q[c + 1], bz = Q[c + 2], bw = Q[c + 3];
  out[o] = aw * bx - ax * bw - ay * bz + az * by; out[o + 1] = aw * by - ay * bw - az * bx + ax * bz; out[o + 2] = aw * bz - az * bw - ax * by + ay * bx; out[o + 3] = aw * bw + ax * bx + ay * by + az * bz;
}

/** Grados de libertad [giro, a, b] de un giro relativo. */
/** Grados de libertad actuales de la articulación j (padre p, hijo c). */
function DOFS(Q, p, c, jt, j, bis) { relativo(Q, p * 4, c * 4, QA, 0); return grados(QA, 0, jt, j * 9, bis); }
function grados(q4, o, jt, q, bis) {
  let x = q4[o], y = q4[o + 1], z = q4[o + 2], w = q4[o + 3];
  if (w < 0) { x = -x; y = -y; z = -z; w = -w; }
  const pr = x * jt[q] + y * jt[q + 1] + z * jt[q + 2], n = 1 / Math.sqrt(pr * pr + w * w + 1e-18), st = pr * n, c = w * n;
  const gx = jt[q] * st, gy = jt[q + 1] * st, gz = jt[q + 2] * st;
  let sx, sy, sz, sw;
  if (bis) { sx = c * x - gx * w - gy * z + gz * y; sy = c * y - gy * w - gz * x + gx * z; sz = c * z - gz * w - gx * y + gy * x; sw = c * w + gx * x + gy * y + gz * z; }
  else { sx = -w * gx + x * c - y * gz + z * gy; sy = -w * gy + y * c - z * gx + x * gz; sz = -w * gz + z * c - x * gy + y * gx; sw = w * c + x * gx + y * gy + z * gz; }
  const sl = Math.sqrt(sx * sx + sy * sy + sz * sz), f = sl < 1e-6 ? 2 : (2 * Math.atan2(sl, sw)) / sl;
  DOF[0] = 2 * Math.atan2(st, c);
  DOF[1] = (sx * jt[q + 3] + sy * jt[q + 4] + sz * jt[q + 5]) * f;
  DOF[2] = (sx * jt[q + 6] + sy * jt[q + 7] + sz * jt[q + 8]) * f;
  return DOF;
}

function giroPaso(Q, QP, c, out) { // vector de giro del paso: 2·vec(q·qp⁻¹)
  const x = Q[c], y = Q[c + 1], z = Q[c + 2], w = Q[c + 3], px = -QP[c], py = -QP[c + 1], pz = -QP[c + 2], pw = QP[c + 3];
  const s = w * pw - x * px - y * py - z * pz < 0 ? -2 : 2;
  out[0] = (w * px + x * pw + y * pz - z * py) * s; out[1] = (w * py + y * pw + z * px - x * pz) * s; out[2] = (w * pz + z * pw + x * py - y * px) * s;
}

function dentro(T, o, x, y, z) {
  const vx = x - T[o], vy = y - T[o + 1], vz = z - T[o + 2];
  const a = vx * T[o + 3] + vy * T[o + 4] + vz * T[o + 5], b = vx * T[o + 6] + vy * T[o + 7] + vz * T[o + 8];
  const u = (T[o + 15] * a - T[o + 14] * b) * T[o + 16], v = (T[o + 13] * b - T[o + 14] * a) * T[o + 16];
  return u >= 0 && v >= 0 && u + v <= 1;
}

/** Punto del borde del triángulo más cercano (fuera de la cara): deja CP y devuelve la distancia al cuadrado. */
function cercano(T, o, x, y, z) {
  let m = 1e9;
  const ax = T[o], ay = T[o + 1], az = T[o + 2];
  for (let k = 0; k < 3; k++) {
    // aristas a→b, a→c, b→c
    let ox = ax, oy = ay, oz = az, ex, ey, ez;
    if (k === 0) { ex = T[o + 3]; ey = T[o + 4]; ez = T[o + 5]; } else if (k === 1) { ex = T[o + 6]; ey = T[o + 7]; ez = T[o + 8]; } else { ox += T[o + 3]; oy += T[o + 4]; oz += T[o + 5]; ex = T[o + 6] - T[o + 3]; ey = T[o + 7] - T[o + 4]; ez = T[o + 8] - T[o + 5]; }
    let t = ((x - ox) * ex + (y - oy) * ey + (z - oz) * ez) / (ex * ex + ey * ey + ez * ez);
    t = t < 0 ? 0 : t > 1 ? 1 : t;
    const px = ox + ex * t, py = oy + ey * t, pz = oz + ez * t;
    const d = (x - px) * (x - px) + (y - py) * (y - py) + (z - pz) * (z - pz);
    if (d < m) { m = d; CP[0] = px; CP[1] = py; CP[2] = pz; }
  }
  return m;
}

/** Distancia entre dos segmentos; SEG = vector de b a a y punto del primero (Ericson). */
function distSeg(S, a, b) {
  const px = S[a], py = S[a + 1], pz = S[a + 2], qx = S[b], qy = S[b + 1], qz = S[b + 2];
  const d1x = S[a + 3] - px, d1y = S[a + 4] - py, d1z = S[a + 5] - pz, d2x = S[b + 3] - qx, d2y = S[b + 4] - qy, d2z = S[b + 5] - qz;
  const rx = px - qx, ry = py - qy, rz = pz - qz;
  const A = d1x * d1x + d1y * d1y + d1z * d1z + 1e-12, E = d2x * d2x + d2y * d2y + d2z * d2z + 1e-12, F = d2x * rx + d2y * ry + d2z * rz;
  const c = d1x * rx + d1y * ry + d1z * rz, B = d1x * d2x + d1y * d2y + d1z * d2z, den = A * E - B * B;
  let s = den > 1e-9 ? lim((B * F - c * E) / den, 0, 1) : 0.5;
  let t = (B * s + F) / E;
  if (t < 0) { t = 0; s = lim(-c / A, 0, 1); } else if (t > 1) { t = 1; s = lim((B - c) / A, 0, 1); }
  const x = px + d1x * s, y = py + d1y * s, z = pz + d1z * s;
  SEG[0] = x - qx - d2x * t; SEG[1] = y - qy - d2y * t; SEG[2] = z - qz - d2z * t; SEG[3] = x; SEG[4] = y; SEG[5] = z;
  return Math.sqrt(SEG[0] * SEG[0] + SEG[1] * SEG[1] + SEG[2] * SEG[2]);
}

const _ma = new THREE.Matrix4(), _mb = new THREE.Matrix4(), _qa = new THREE.Quaternion(), _qb = new THREE.Quaternion(), _pa = new THREE.Vector3(), _pb = new THREE.Vector3();
/** Velocidad lineal y angular de una pieza entre las dos últimas poses observadas. */
function velocidadDe(O, i, r) {
  _ma.fromArray(O.a, i * 16).decompose(_pa, _qa, _esc);
  _mb.fromArray(O.b, i * 16).decompose(_pb, _qb, _esc);
  const k = 1 / O.dt;
  _qb.multiply(_qa.invert());
  const s = (_qb.w < 0 ? -2 : 2) * k;
  const wx = lim(_qb.x * s, -14, 14), wy = lim(_qb.y * s, -14, 14), wz = lim(_qb.z * s, -14, 14);
  // del hueso al centro de masas
  const cx = r.P[i * 3] - _pb.x, cy = r.P[i * 3 + 1] - _pb.y, cz = r.P[i * 3 + 2] - _pb.z;
  const cerca = cx * cx + cy * cy + cz * cz < 0.5;
  let vx = (_pb.x - _pa.x) * k, vy = (_pb.y - _pa.y) * k, vz = (_pb.z - _pa.z) * k;
  if (cerca) { vx += wy * cz - wz * cy; vy += wz * cx - wx * cz; vz += wx * cy - wy * cx; }
  const v = Math.hypot(vx, vy, vz);
  if (v > 11) return; // salto de posición (reaparición, teletransporte): no es velocidad
  r.V[i * 3] = vx; r.V[i * 3 + 1] = vy; r.V[i * 3 + 2] = vz;
  r.W[i * 3] = wx; r.W[i * 3 + 1] = wy; r.W[i * 3 + 2] = wz;
}

const cajas = new WeakMap();
/** Caja, masa y esferas de un arma, desde su malla de 3ª persona (−Z = cañón). */
export function cajaArma(tpl) {
  let c = tpl && cajas.get(tpl);
  if (c) return c;
  const bb = new THREE.Box3();
  for (const p of tpl?.lods?.[0] || []) { if (!p.geometry.boundingBox) p.geometry.computeBoundingBox(); bb.union(p.geometry.boundingBox); }
  if (bb.isEmpty()) bb.set(new THREE.Vector3(-0.025, -0.15, -0.55), new THREE.Vector3(0.025, 0.08, 0.25));
  const z0 = bb.min.z, z1 = bb.max.z, L = z1 - z0;
  const cano = tpl?.muzzle?.y ?? 0.04;
  const y1 = Math.min(bb.max.y, cano + 0.05), y0 = bb.min.y;
  const com = new THREE.Vector3(0, cano - 0.03, z0 + L * 0.55);
  c = {
    com, largo: L, masa: lim(1 + L * 3.2, 0.9, 5.5),
    esf: [[0, cano, z0 + 0.025, 0.02], [0, cano - 0.02, z1 - 0.03, 0.026], [0, Math.max(y0 + 0.02, cano - 0.2), z0 + L * 0.55, 0.018], [0, y1 - 0.015, z0 + L * 0.55, 0.018]],
    seg: [new THREE.Vector3(0, cano - 0.01, z0 + 0.03), new THREE.Vector3(0, cano - 0.02, z1 - 0.03)],
  };
  if (tpl) cajas.set(tpl, c);
  return c;
}

/** Muñecos en uso a la vez. Un cadáver ya quieto no ocupa sitio: su pose está en los huesos. */
export class GrupoMunecos {
  constructor(collision, max = 4) { this.col = collision; this.max = max; this.todos = []; }

  get activos() { let n = 0; for (const m of this.todos) if (m.activo && !m.quieto) n++; return n; }

  /** Muñeco para un cadáver nuevo. Si ya hay `max` moviéndose, se congela el que esté más parado. */
  pide() {
    let peor = null, n = 0;
    for (const m of this.todos) if (m.activo && !m.quieto) { n++; if (m.t > 0.7 && (!peor || m.rapidez < peor.rapidez)) peor = m; }
    if (n >= this.max) { if (!peor) return null; peor.congela(); }
    let r = this.todos.find((m) => !m.activo);
    if (!r) { r = new Ragdoll(this.col); this.todos.push(r); }
    r.col = this.col;
    return r;
  }

  /**
   * Caídas de ensayo durante la carga, sin que se vean: sacan las medidas del esqueleto y dan tiempo a que el navegador compile el cálculo. Sin
   * ellas, la primera muerte de la partida se lleva de 5 a 12 ms de más en un solo fotograma. El soldado se queda como estaba.
   */
  ensaya(avatar, pasos = 40) {
    const m = this.pide();
    if (!m) return;
    const arma = avatar.weapon?.root, donde = arma?.matrix.clone();
    const v = { x: 0.5, y: 0, z: 0.5 }, p = avatar.root.position;
    try {
      for (const estilo of ['herida', 'suelo', 'lacio', null]) {
        m.start(avatar, { impulso: _v2.set(20, 0, 20).clone(), velocidad: v, estilo, mochila: true, explosion: estilo ? null : { posicion: { x: p.x + 1.5, y: p.y, z: p.z }, fuerza: 650, radio: 7 } });
        for (let i = 0; i < pasos; i++) m.update(1 / 60);
        m.dispose();
      }
    } catch (e) { console.warn('[ai] ensayo de caída', e); m.dispose(); }
    if (avatar.cara) {
      avatar.cara.setExpresion('neutro');
      for (const k in avatar.cara.peso) avatar.cara.peso[k] = 0; // y la cara de muerto, del todo fuera
    }
    avatar.model.updateMatrixWorld(true);
    if (arma) { arma.matrix.copy(donde); arma.matrixWorld.copy(donde); }
  }

  dispose() { for (const m of this.todos) m.dispose(); this.todos.length = 0; }
}

export const PIEZAS_MUNECO = PIEZAS;
