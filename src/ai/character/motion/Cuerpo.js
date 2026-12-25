// Esqueleto plano del soldado: rotaciones locales y globales en arrays (sin recorrer el grafo de three.js), cinemática
// directa por cadenas e IK analítica de piernas y brazos. Espacio «cuerpo»: metros, Y arriba, +Z adelante, +X a su
// izquierda, origen en el suelo bajo la raíz. No depende de three.js.
import { clamp, suave, qMul, qInvMul, qMulInv, qNorm, qRot, qRotInv, qEje, qEntre, qMezcla, qEjeY, qGiroEje } from './mate.js';

export const ROL = ['pelvis', 'spine_01', 'spine_02', 'spine_03', 'neck_01', 'Head', 'clavicle_l', 'clavicle_r', 'thigh_l', 'calf_l', 'foot_l', 'ball_l',
  'thigh_r', 'calf_r', 'foot_r', 'ball_r', 'upperarm_l', 'lowerarm_l', 'hand_l', 'upperarm_r', 'lowerarm_r', 'hand_r'];
export const H = Object.fromEntries(ROL.map((n, i) => [n, i]));
const PADRE = [-1, 0, 1, 2, 3, 4, 3, 3, 0, 8, 9, 10, 0, 12, 13, 14, 6, 16, 17, 7, 19, 20];
export const NR = ROL.length;
export const PIERNA = [[8, 9, 10, 11], [12, 13, 14, 15]]; // izquierda, derecha
export const BRAZO = [[16, 17, 18], [19, 20, 21]];

const _a = new Float64Array(12), _q = new Float64Array(4), _q2 = new Float64Array(4), _v = new Float64Array(3);

/** Parte inmutable del esqueleto (compartida por los soldados del mismo modelo). rep: { nombre: { q, t } } locales. */
export class Reposo {
  constructor(rep, raiz) {
    this.L = new Float64Array(NR * 4); this.T = new Float64Array(NR * 3);
    this.G = new Float64Array(NR * 4); this.P = new Float64Array(NR * 3);
    this.raizQ = Float64Array.from(raiz.q); this.raizT = Float64Array.from(raiz.t);
    for (let i = 0; i < NR; i++) {
      this.L.set(rep[ROL[i]].q, i * 4); this.T.set(rep[ROL[i]].t, i * 3);
      const p = PADRE[i];
      qMul(this.G, i * 4, p < 0 ? this.raizQ : this.G, p < 0 ? 0 : p * 4, this.L, i * 4);
      qRot(_v, 0, p < 0 ? this.raizQ : this.G, p < 0 ? 0 : p * 4, this.T, i * 3);
      for (let k = 0; k < 3; k++) this.P[i * 3 + k] = (p < 0 ? this.raizT[k] : this.P[p * 3 + k]) + _v[k];
    }
    const d = (a, b) => Math.hypot(this.P[a * 3] - this.P[b * 3], this.P[a * 3 + 1] - this.P[b * 3 + 1], this.P[a * 3 + 2] - this.P[b * 3 + 2]);
    this.muslo = d(H.thigh_l, H.calf_l); this.gemelo = d(H.calf_l, H.foot_l);
    this.brazo = d(H.upperarm_l, H.lowerarm_l); this.antebrazo = d(H.lowerarm_l, H.hand_l);
    this.dedos = [H.ball_l, H.ball_r].map((t) => { const v = Float64Array.of(0, 0, 1); qRotInv(v, 0, this.G, t * 4, v, 0); return v; });
    // hacia dónde mira cada pie en reposo (la misma cuenta que hace Pies.js)
    this.yawPie = [0, 1].map((s) => { const f = PIERNA[s][2] * 3, b = PIERNA[s][3] * 3, P = this.P; return Math.atan2(P[b] - P[f], P[b + 2] - P[f + 2] + 0.1); });
    // hacia dónde dobla la rodilla, en ejes del muslo
    this.frente = [H.thigh_l, H.thigh_r].map((t) => { const v = Float64Array.of(0, 0, 1); qRotInv(v, 0, this.G, t * 4, v, 0); return v; });
    // puntos de apoyo en ejes del pie: talón y bola a ras de suelo con el pie plano
    this.apoyo = [];
    for (let s = 0; s < 2; s++) {
      const f = PIERNA[s][2], b = PIERNA[s][3], P = this.P;
      const t = Float64Array.of(0, -P[f * 3 + 1] + 0.002, -0.07), o = Float64Array.of(P[b * 3] - P[f * 3], -P[f * 3 + 1] + 0.002, P[b * 3 + 2] - P[f * 3 + 2]);
      qRotInv(t, 0, this.G, f * 4, t, 0); qRotInv(o, 0, this.G, f * 4, o, 0);
      const u = Float64Array.of(0, -P[b * 3 + 1] + 0.009, 0.075); // punta (la suela sube un poco): en ejes del hueso de los dedos
      qRotInv(u, 0, this.G, b * 4, u, 0);
      this.apoyo.push({ talon: t, bola: o, punta: u });
    }
    // plano del codo en reposo: normal en ejes del brazo y del antebrazo (la IK conserva la torsión anatómica)
    this.codo = [];
    for (let s = 0; s < 2; s++) {
      const [u, l, h] = BRAZO[s], P = this.P;
      const ux = P[l * 3] - P[u * 3], uy = P[l * 3 + 1] - P[u * 3 + 1], uz = P[l * 3 + 2] - P[u * 3 + 2];
      const lx = P[h * 3] - P[l * 3], ly = P[h * 3 + 1] - P[l * 3 + 1], lz = P[h * 3 + 2] - P[l * 3 + 2];
      const n = Float64Array.of(uy * lz - uz * ly, uz * lx - ux * lz, ux * ly - uy * lx);
      const m = Math.hypot(n[0], n[1], n[2]) || 1;
      n[0] /= m; n[1] /= m; n[2] /= m;
      // giro que lleva la base (Y = hueso, X = normal del plano) al hueso, en reposo
      const bu = new Float64Array(4), bl = new Float64Array(4), cu = new Float64Array(4), cl = new Float64Array(4);
      qEjeY(bu, 0, ux, uy, uz, n[0], n[1], n[2]); qEjeY(bl, 0, lx, ly, lz, n[0], n[1], n[2]);
      qInvMul(cu, 0, bu, 0, this.G, u * 4); qInvMul(cl, 0, bl, 0, this.G, l * 4);
      this.codo.push({ cu, cl });
    }
    this.cadera = (this.P[H.thigh_l * 3 + 1] + this.P[H.thigh_r * 3 + 1]) / 2;
  }
}

export class Cuerpo {
  constructor(reposo, escala = 1) {
    this.r = reposo;
    this.e = escala;
    this.L = Float64Array.from(reposo.L);
    this.G = Float64Array.from(reposo.G);
    this.P = new Float64Array(NR * 3);
    this.T = Float64Array.from(reposo.T, (x) => x * escala);
    this.p = new Float64Array(3); // pelvis (espacio cuerpo)
    for (let i = 0; i < 3; i++) this.p[i] = reposo.P[i] * escala;
    for (let i = 0; i < NR * 3; i++) this.P[i] = reposo.P[i] * escala;
  }

  /** Cinemática directa del hueso i (el padre ya está al día). */
  fk(i) {
    const p = PADRE[i], G = this.G, P = this.P;
    if (p < 0) {
      qMul(G, i * 4, this.r.raizQ, 0, this.L, i * 4);
      P[i * 3] = this.p[0]; P[i * 3 + 1] = this.p[1]; P[i * 3 + 2] = this.p[2];
    } else {
      qMul(G, i * 4, G, p * 4, this.L, i * 4);
      qRot(_v, 0, G, p * 4, this.T, i * 3);
      P[i * 3] = P[p * 3] + _v[0]; P[i * 3 + 1] = P[p * 3 + 1] + _v[1]; P[i * 3 + 2] = P[p * 3 + 2] + _v[2];
    }
  }

  /** Recoloca el hueso i en su padre sin tocar su orientación global. */
  pos(i) {
    const p = PADRE[i], P = this.P;
    qRot(_v, 0, this.G, p * 4, this.T, i * 3);
    P[i * 3] = P[p * 3] + _v[0]; P[i * 3 + 1] = P[p * 3 + 1] + _v[1]; P[i * 3 + 2] = P[p * 3 + 2] + _v[2];
  }

  fkTronco() { for (let i = 0; i < 8; i++) this.fk(i); }
  fkPiernas() { for (let i = 8; i < 16; i++) this.fk(i); }
  fkBrazos() { for (let i = 16; i < 22; i++) this.fk(i); }

  /** Gira el hueso i en ejes del cuerpo (premultiplica su orientación global). */
  gira(i, x, y, z, ang) {
    qEje(_q, 0, x, y, z, ang);
    qMul(this.G, i * 4, _q, 0, this.G, i * 4);
  }

  /** Orientación «anatómica» del hueso: giro respecto a su reposo (X izquierda, Y arriba, Z adelante). */
  delta(i, out, o = 0) { qMulInv(out, o, this.G, i * 4, this.r.G, i * 4); }

  /** Local a partir de las globales. */
  local(i) {
    const p = PADRE[i];
    if (p < 0) qInvMul(this.L, i * 4, this.r.raizQ, 0, this.G, i * 4);
    else qInvMul(this.L, i * 4, this.G, p * 4, this.G, i * 4);
    qNorm(this.L, i * 4);
  }

  locales() { for (let i = 0; i < NR; i++) this.local(i); }

  /** Punto de apoyo del pie s (0 izq., 1 der.): 'talon' | 'bola' | 'punta' (de los dedos), en espacio cuerpo. */
  apoyo(s, cual, out, o = 0) {
    const f = PIERNA[s][cual === 'punta' ? 3 : 2], a = this.r.apoyo[s][cual];
    _v[0] = a[0] * this.e; _v[1] = a[1] * this.e; _v[2] = a[2] * this.e;
    qRot(out, o, this.G, f * 4, _v, 0);
    out[o] += this.P[f * 3]; out[o + 1] += this.P[f * 3 + 1]; out[o + 2] += this.P[f * 3 + 2];
  }

  /**
   * IK de la pierna s: lleva el tobillo a (x,y,z) conservando la orientación global del pie. La rodilla queda en el plano
   * que tenía en la captura; con la pierna casi recta ese plano no dice nada y manda el frente anatómico del muslo.
   */
  piernaIK(s, x, y, z, blando = 0) {
    const [t, c, f, b] = PIERNA[s], G = this.G, P = this.P;
    const l1 = this.r.muslo * this.e, l2 = this.r.gemelo * this.e;
    const hx = P[t * 3], hy = P[t * 3 + 1], hz = P[t * 3 + 2];
    // rodilla actual
    qRot(_a, 0, G, t * 4, this.T, c * 3);
    let kx = _a[0], ky = _a[1], kz = _a[2];
    qRot(_a, 3, G, c * 4, this.T, f * 3);
    let ax = kx + _a[3], ay = ky + _a[4], az = kz + _a[5];
    const la = Math.hypot(ax, ay, az) || 1;
    ax /= la; ay /= la; az /= la;
    let dx = x - hx, dy = y - hy, dz = z - hz;
    const L0 = Math.hypot(dx, dy, dz) || 1e-6;
    dx /= L0; dy /= L0; dz /= L0;
    // casi estirada, un centímetro de tobillo son diez de rodilla: el pie que va por el aire se queda un poco corto (blando 0..1)
    const top = (l1 + l2) * 0.9995, ini = top - 0.055 * this.e;
    let Lb = L0;
    if (blando > 0 && L0 > ini) Lb = L0 + (ini + 0.05 * this.e * (1 - Math.exp(-(L0 - ini) / (0.05 * this.e))) - L0) * blando;
    const L = clamp(Lb, Math.abs(l1 - l2) + 0.02, top);
    // polo: parte de la rodilla perpendicular a cadera-tobillo; se funde con el frente del pie si la pierna está recta
    let p = kx * ax + ky * ay + kz * az;
    let px = kx - ax * p, py = ky - ay * p, pz = kz - az * p;
    qRot(_a, 6, G, t * 4, this.r.frente[s], 0);
    // doblez hacia delante; si la transición la ha dejado recta o pasada hacia atrás, el plano lo pone el muslo
    const lp = px * _a[6] + py * _a[7] + pz * _a[8], w = suave(0.03, 0.1, lp), n = w / (Math.hypot(px, py, pz) || 1);
    px = px * n + _a[6] * (1 - w); py = py * n + _a[7] * (1 - w); pz = pz * n + _a[8] * (1 - w);
    qEntre(_q, 0, ax, ay, az, dx, dy, dz);
    _a[0] = px; _a[1] = py; _a[2] = pz;
    qRot(_a, 0, _q, 0, _a, 0);
    px = _a[0]; py = _a[1]; pz = _a[2];
    p = px * dx + py * dy + pz * dz;
    px -= dx * p; py -= dy * p; pz -= dz * p;
    const lq = 1 / (Math.hypot(px, py, pz) || 1);
    px *= lq; py *= lq; pz *= lq;
    const co = clamp((l1 * l1 + L * L - l2 * l2) / (2 * l1 * L), -1, 1), si = Math.sqrt(1 - co * co);
    const nx = dx * l1 * co + px * l1 * si, ny = dy * l1 * co + py * l1 * si, nz = dz * l1 * co + pz * l1 * si;
    qEntre(_q, 0, kx, ky, kz, nx, ny, nz);
    qMul(G, t * 4, _q, 0, G, t * 4);
    qMul(G, c * 4, _q, 0, G, c * 4); // el gemelo acompaña al muslo y luego apunta al tobillo
    this.pos(c);
    qRot(_a, 0, G, c * 4, this.T, f * 3);
    qEntre(_q, 0, _a[0], _a[1], _a[2], hx + dx * L - P[c * 3], hy + dy * L - P[c * 3 + 1], hz + dz * L - P[c * 3 + 2]);
    qMul(G, c * 4, _q, 0, G, c * 4);
    this.pos(f);
    this.pos(b);
    kx = ky = kz = 0;
  }

  /**
   * IK del brazo s hasta la muñeca (x,y,z) con el codo hacia la dirección (px,py,pz) y la orientación de mano qm.
   * giro: fracción de la torsión de la mano que se lleva el antebrazo. Devuelve la distancia que falta (m).
   */
  brazoIK(s, x, y, z, px, py, pz, qm, giro = 0.42) {
    const [u, l, h] = BRAZO[s], G = this.G, P = this.P, C = this.r.codo[s];
    const l1 = this.r.brazo * this.e, l2 = this.r.antebrazo * this.e;
    const sx = P[u * 3], sy = P[u * 3 + 1], sz = P[u * 3 + 2];
    let dx = x - sx, dy = y - sy, dz = z - sz;
    const L0 = Math.hypot(dx, dy, dz) || 1e-6;
    dx /= L0; dy /= L0; dz /= L0;
    const L = clamp(L0, Math.abs(l1 - l2) + 0.03, (l1 + l2) * 0.998);
    let p = px * dx + py * dy + pz * dz;
    px -= dx * p; py -= dy * p; pz -= dz * p;
    p = Math.hypot(px, py, pz);
    if (p < 1e-4) { px = 0; py = -1; pz = 0; p = 1; }
    px /= p; py /= p; pz /= p;
    const co = clamp((l1 * l1 + L * L - l2 * l2) / (2 * l1 * L), -1, 1), si = Math.sqrt(1 - co * co);
    const ux = dx * co + px * si, uy = dy * co + py * si, uz = dz * co + pz * si; // dirección del brazo
    const fx = dx * L - ux * l1, fy = dy * L - uy * l1, fz = dz * L - uz * l1;     // antebrazo
    // normal del plano del codo, con el mismo sentido que en reposo: brazo × antebrazo
    const nx = uy * fz - uz * fy, ny = uz * fx - ux * fz, nz = ux * fy - uy * fx;
    qEjeY(_q, 0, ux, uy, uz, nx, ny, nz);
    qMul(G, u * 4, _q, 0, C.cu, 0);
    this.pos(l);
    qEjeY(_q, 0, fx, fy, fz, nx, ny, nz);
    qMul(G, l * 4, _q, 0, C.cl, 0);
    this.pos(h);
    if (qm) {
      // el antebrazo se lleva parte de la torsión de la mano (radio y cúbito): sin ella la muñeca se estrangula
      G[h * 4] = qm[0]; G[h * 4 + 1] = qm[1]; G[h * 4 + 2] = qm[2]; G[h * 4 + 3] = qm[3];
      if (giro > 0) {
        qMul(_q2, 0, G, l * 4, this.r.L, h * 4);            // mano neutra respecto al antebrazo
        qMulInv(_q2, 0, G, h * 4, _q2, 0);                   // lo que gira la mano respecto a la neutra
        const lf = 1 / (Math.hypot(fx, fy, fz) || 1);
        // la torsión no tiene un corte en ±180°: se sigue la vuelta más cercana a la del fotograma anterior y el antebrazo no gira de golpe
        const T = (this.torsion ||= new Float64Array([0, 0, 9, 9])); // [vuelta izq., der., aplicada izq., der.]
        let t = qGiroEje(_q2, 0, fx * lf, fy * lf, fz * lf);
        if (T[2 + s] < 9) { t += Math.round((T[s] - t) / (2 * Math.PI)) * 2 * Math.PI; if (Math.abs(t) > Math.PI + 0.9) t -= Math.sign(t) * 2 * Math.PI; }
        T[s] = t;
        const m = clamp(t, -2.2, 2.2) * giro, tope = 7 * (this.dt || 1);
        T[2 + s] = T[2 + s] < 9 ? T[2 + s] + clamp(m - T[2 + s], -tope, tope) : m;
        this.gira(l, fx * lf, fy * lf, fz * lf, T[2 + s]);
      }
    }
    return L0 - L;
  }

  /** Mezcla la orientación global del hueso i hacia q. */
  hacia(i, q, w) { qMezcla(this.G, i * 4, this.G, i * 4, q, 0, w); }
}
