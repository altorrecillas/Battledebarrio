// Cómo caen los trozos de lo que se rompe: los cascos y el cepellón de una maceta, las tablas de una caja y su fruta.
//
// Es un cálculo mucho más barato que el de los objetos enteros (physics/Sueltos.js), porque no estorban a nadie: cada trozo es un sólido con
// los 16 puntos de su contorno (rotos.json) contra dos planos, el suelo que tiene debajo y la pared hacia la que va, que se vuelven a
// buscar con un rayo cuando ha corrido un palmo. Entre ellos no chocan; solo se apartan del cepellón, y las naranjas unas de otras.
// En un par de segundos está todo quieto y deja de costar.
import * as THREE from 'three/webgpu';

const G = 9.8, ROCE = 0.6, BOTE = 0.12, VUELTAS = 3;
const PASO = 1 / 90; // s, como mucho
const PALMO = 0.12; // m que corre un trozo antes de volver a mirar qué tiene debajo
const _o = new THREE.Vector3(), _d = new THREE.Vector3(), _n = new THREE.Vector3(), _p = new THREE.Vector3();
const ABAJO = new THREE.Vector3(0, -1, 0);
const rnd = (a, b) => a + Math.random() * (b - a);

class Rota {
  constructor(r) {
    const n = r.n, e = r.escala, F = r.M.F, D = (k) => new Float64Array(n * k);
    this.r = r; this.F = F; this.n = n; this.t = 0; this.vivos = n + r.frutas;
    this.P = D(3); this.Q = D(4); this.V = D(3); this.W = D(3); this.m = D(1); this.I = D(3);
    this.suelo = D(4); this.pared = D(4); this.hay = new Uint8Array(n); // planos: n · x = d. hay: 1 suelo, 2 pared
    this.mira = D(3); // dónde estaba la última vez que miró
    this.quieto = new Float32Array(n); this.duerme = new Uint8Array(n); this.son = new Float32Array(n).fill(-1);
    this.pt = F.piezas.map((p) => Float32Array.from(p.puntos.flat(), (v) => v * e));
    for (let k = 0; k < n; k++) {
      const i = k * 16, p = F.piezas[k];
      for (let a = 0; a < 3; a++) { this.P[k * 3 + a] = r.d[i + a]; this.I[k * 3 + a] = 1 / (Math.max(p.inercia[a], 1e-5) * e ** 5 * 1.6); } // algo más perezosos de lo que son: con el paso largo, las láminas finas temblaban
      for (let a = 0; a < 4; a++) this.Q[k * 4 + a] = r.d[i + 4 + a];
      this.m[k] = 1 / (p.masa * e ** 3);
      this.mira[k * 3] = 1e9;
    }
    this.cep = F.piezas.findIndex((p) => p.n === 'cepellon');
    this.tierra = -1; this.pt0 = null; // cuándo cayó la tierra, y dónde
    this.fp = Float64Array.from({ length: r.frutas * 3 }, (_, i) => r.fr[Math.floor(i / 3) * 8 + (i % 3)]);
    this.fv = new Float64Array(r.frutas * 3); this.fs = new Float64Array(r.frutas * 4); this.fm = new Float64Array(r.frutas * 3).fill(1e9); this.fd = new Uint8Array(r.frutas); this.ft = new Float32Array(r.frutas);
  }
}

export class Cascos {
  /**
   * @param {CollisionWorld} colision
   * @param {Trozos} trozos  quien los pinta
   * @param {Function} golpe (clave, familia de sonido, punto, m/s, kg) cuando uno da contra algo
   */
  constructor(colision, trozos, golpe = null) {
    Object.assign(this, { colision, trozos, golpe });
    this.rotas = [];
  }

  get n() { return this.rotas.length; }

  /**
   * Echa a caer los trozos de una pieza recién rota (Trozos.rompe).
   * @param {number[]} v velocidad que llevaba · @param {{dir, empuje}} [bala] · @param {{x,y,z,fuerza}} [onda] explosión
   */
  suelta(r, { v = null, bala = null, onda = null } = {}) {
    const R = new Rota(r), { P, V, W, m, n } = R, i0 = (R.cep < 0 ? 0 : R.cep) * 3, caja = r.M.F.clase === 'caja', e = Math.sqrt(r.escala);
    let cx = P[i0], cy = P[i0 + 1], cz = P[i0 + 2], masa = 0;
    if (R.cep < 0) { cx = cy = cz = 0; for (let k = 0; k < n; k++) { cx += P[k * 3] / n; cy += P[k * 3 + 1] / n; cz += P[k * 3 + 2] / n; } }
    for (let k = 0; k < n; k++) masa += 1 / m[k];
    const empuja = (k, x, y, z, V2, o, ligero) => { // a un trozo o a una fruta: se abre, y se lleva lo que traiga la bala o la onda
      let dx = x - cx, dz = z - cz; const l = Math.hypot(dx, dz) || 1, s = k === R.cep ? 0.1 : rnd(0.35, 0.95) * e * (y < cy ? 0.55 : 1);
      dx /= l; dz /= l;
      V2[o] = (v ? v[0] : 0) + dx * s; V2[o + 1] = (v ? v[1] : 0) + (k === R.cep ? 0 : rnd(0, 0.7) * (y < cy ? 0.3 : 1)); V2[o + 2] = (v ? v[2] : 0) + dz * s;
      if (bala) { const j = Math.min(4, (bala.empuje / masa) * (k === R.cep ? 0.7 : rnd(0.8, 2.6))); V2[o] += bala.dir.x * j; V2[o + 1] += bala.dir.y * j * 0.4; V2[o + 2] += bala.dir.z * j; }
      if (onda) {
        const ax = x - onda.x, ay = y + 0.15 - onda.y, az = z - onda.z, d = Math.max(0.6, Math.hypot(ax, ay, az)), j = Math.min(9, (onda.fuerza * 0.11) / d ** 1.1) * (k === R.cep ? 0.3 : rnd(0.5, 1.15) * ligero) / d;
        V2[o] += ax * j; V2[o + 1] += ay * j; V2[o + 2] += az * j;
      }
    };
    for (let k = 0; k < n; k++) {
      const a = k * 3, g = k === R.cep ? 0.7 : caja ? 2.5 : 5;
      empuja(k, P[a], P[a + 1], P[a + 2], V, a, 1);
      for (let c = 0; c < 3; c++) W[a + c] = rnd(-g, g);
    }
    for (let k = 0; k < r.frutas; k++) empuja(-2, R.fp[k * 3], R.fp[k * 3 + 1], R.fp[k * 3 + 2], R.fv, k * 3, 0.8);
    this.rotas.push(R);
    return R;
  }

  /** Nada más que lo mueva: se queda como esté. */
  recoge() { this.rotas.length = 0; }

  /** Una vez por fotograma. Sin nada cayendo no hace nada. */
  update(dt) {
    if (!this.rotas.length) return;
    const n = Math.min(4, Math.max(1, Math.ceil(dt / PASO))), h = Math.min(dt / n, PASO);
    for (let q = this.rotas.length - 1; q >= 0; q--) {
      const R = this.rotas[q];
      if (R.r.M.rotas.indexOf(R.r) < 0) { this.rotas.splice(q, 1); continue; } // hacía falta su hueco
      for (let s = 0; s < n; s++) this._paso(R, h);
      this._pinta(R);
      if (R.vivos <= 0 && (R.tierra < 0 || R.t - R.tierra > 0.3)) this.rotas.splice(q, 1);
    }
  }

  _pinta(R) {
    const { P, Q, r, n } = R;
    for (let k = 0; k < n; k++) if (R.duerme[k] < 2) { this.trozos.pon(r, k, P[k * 3], P[k * 3 + 1], P[k * 3 + 2], Q[k * 4], Q[k * 4 + 1], Q[k * 4 + 2], Q[k * 4 + 3]); if (R.duerme[k] === 1) R.duerme[k] = 2; }
    for (let k = 0; k < r.frutas; k++) if (R.fd[k] < 2) { const o = k * 8, f = r.fr; this.trozos.ponFruta(r, k, R.fp[k * 3], R.fp[k * 3 + 1], R.fp[k * 3 + 2], f[o + 3], f[o + 4], f[o + 5], f[o + 6]); if (R.fd[k] === 1) R.fd[k] = 2; }
    if (R.tierra >= 0 && R.pt0 && !R.pt0.hecho) { const s = Math.min(1, (R.t - R.tierra) / 0.2); this.trozos.derrama(r, R.pt0.p, R.pt0.n, s); R.pt0.hecho = s >= 1; }
  }

  /** Suelo bajo el punto (x, y, z) en `S` desde `o` como plano; false si no hay. */
  _suelo(S, o, x, y, z, solido = false) {
    const h = this.colision.rayoMapa(_o.set(x, y + 0.12, z), ABAJO, 25, solido);
    if (!h) return false;
    S[o] = h.normal.x; S[o + 1] = h.normal.y; S[o + 2] = h.normal.z; S[o + 3] = h.normal.dot(h.point);
    return h.normal.y > 0.2;
  }

  _mira(R, k) {
    const a = k * 3, x = R.P[a], y = R.P[a + 1], z = R.P[a + 2], vx = R.V[a], vz = R.V[a + 2], v = Math.hypot(vx, vz);
    const hay = this._suelo(R.suelo, k * 4, x, y, z);
    if (!hay && (R.hay[k] & 5) === 1) { // se ha colado por el hueco de una ventana, donde no hay nada: como si diera en el cristal
      R.P[a] = R.mira[a]; R.P[a + 2] = R.mira[a + 2]; R.V[a] *= -0.15; R.V[a + 2] *= -0.15;
      this._suelo(R.suelo, k * 4, R.P[a], y, R.P[a + 2]);
      return;
    }
    R.mira[a] = x; R.mira[a + 1] = y; R.mira[a + 2] = z;
    R.hay[k] = hay ? 1 : this._suelo(R.suelo, k * 4, x, y, z, true) ? 5 : 0; // 4: solo hay suelo de pisar
    if (v < 0.2) return;
    const h = this.colision.rayoMapa(_o.set(x, y + 0.02, z), _d.set(vx / v, 0, vz / v), PALMO * 2 + 0.2 * R.r.escala);
    if (!h || Math.abs(h.normal.y) > 0.7) return;
    R.pared.set([h.normal.x, h.normal.y, h.normal.z, h.normal.dot(h.point)], k * 4);
    R.hay[k] |= 2;
  }

  _paso(R, h) {
    const { P, Q, V, W, m, I, n } = R;
    R.t += h;
    for (let k = 0; k < n; k++) {
      if (R.duerme[k]) continue;
      const a = k * 3, q = k * 4;
      if (Math.abs(P[a] - R.mira[a]) + Math.abs(P[a + 2] - R.mira[a + 2]) > PALMO) this._mira(R, k);
      V[a + 1] -= G * h;
      // matriz del giro, e inversa de la inercia en el mundo
      const x = Q[q], y = Q[q + 1], z = Q[q + 2], w = Q[q + 3];
      M[0] = 1 - 2 * (y * y + z * z); M[1] = 2 * (x * y + w * z); M[2] = 2 * (x * z - w * y);
      M[3] = 2 * (x * y - w * z); M[4] = 1 - 2 * (x * x + z * z); M[5] = 2 * (y * z + w * x);
      M[6] = 2 * (x * z + w * y); M[7] = 2 * (y * z - w * x); M[8] = 1 - 2 * (x * x + y * y);
      const i0 = I[a], i1 = I[a + 1], i2 = I[a + 2];
      J[0] = i0 * M[0] * M[0] + i1 * M[3] * M[3] + i2 * M[6] * M[6]; J[1] = i0 * M[0] * M[1] + i1 * M[3] * M[4] + i2 * M[6] * M[7]; J[2] = i0 * M[0] * M[2] + i1 * M[3] * M[5] + i2 * M[6] * M[8];
      J[3] = i0 * M[1] * M[1] + i1 * M[4] * M[4] + i2 * M[7] * M[7]; J[4] = i0 * M[1] * M[2] + i1 * M[4] * M[5] + i2 * M[7] * M[8]; J[5] = i0 * M[2] * M[2] + i1 * M[5] * M[5] + i2 * M[8] * M[8];
      let toca = 0;
      if (R.hay[k] & 1) toca = this._contra(R, k, R.suelo, h);
      if (R.hay[k] & 2) this._contra(R, k, R.pared, h);
      if (toca && k === R.cep && R.tierra < 0) { // la tierra se queda donde da el cepellón
        const s = k * 4, S = R.suelo, d = S[s] * P[a] + S[s + 1] * P[a + 1] + S[s + 2] * P[a + 2] - S[s + 3];
        R.tierra = R.t;
        R.pt0 = { n: new THREE.Vector3(S[s], S[s + 1], S[s + 2]), p: new THREE.Vector3(P[a] - S[s] * d, P[a + 1] - S[s + 1] * d, P[a + 2] - S[s + 2] * d), hecho: false };
      }
      // el cepellón ocupa sitio: los cascos no se quedan dentro
      if (R.cep >= 0 && k !== R.cep && R.t > 0.1) {
        const c = R.cep * 3, dx = P[a] - P[c], dz = P[a + 2] - P[c + 2], l = Math.hypot(dx, dz), lado = R.F.radio * R.r.escala;
        if (l < lado && l > 1e-3 && Math.abs(P[a + 1] - P[c + 1]) < lado) { const s = 2.5 * h / l; V[a] += dx * s; V[a + 2] += dz * s; }
      }
      const fr = toca ? 1 - 1.6 * h : 1 - 0.15 * h;
      W[a] *= fr; W[a + 1] *= fr; W[a + 2] *= fr;
      if (R.t > 2.5) { const s = 1 - 5 * h; V[a] *= s; V[a + 2] *= s; W[a] *= s; W[a + 1] *= s; W[a + 2] *= s; }
      P[a] += V[a] * h; P[a + 1] += V[a + 1] * h; P[a + 2] += V[a + 2] * h;
      const wx = W[a] * h * 0.5, wy = W[a + 1] * h * 0.5, wz = W[a + 2] * h * 0.5;
      const nx = x + wx * w + wy * z - wz * y, ny = y + wy * w + wz * x - wx * z, nz = z + wz * w + wx * y - wy * x, nw = w - wx * x - wy * y - wz * z, l = 1 / Math.hypot(nx, ny, nz, nw);
      Q[q] = nx * l; Q[q + 1] = ny * l; Q[q + 2] = nz * l; Q[q + 3] = nw * l;
      const v = Math.hypot(V[a], V[a + 1], V[a + 2]), g = Math.hypot(W[a], W[a + 1], W[a + 2]);
      R.quieto[k] = toca && v < 0.12 && g < 0.9 ? R.quieto[k] + h : 0;
      if (R.quieto[k] > 0.2 || (toca && R.t > 6) || R.t > 12) {
        const s = k * 4 + 3, antes = R.suelo[s], ny = R.suelo[k * 4 + 1]; // antes de dormirse, ¿sigue ahí el suelo que miró? (el canto de un muro)
        if (R.t < 11) this._mira(R, k);
        if (R.t < 11 && (!(R.hay[k] & 1) || Math.abs(R.suelo[s] - antes) > 0.03 || Math.abs(R.suelo[k * 4 + 1] - ny) > 0.05)) R.quieto[k] = 0;
        else { R.duerme[k] = 1; R.vivos--; }
      }
    }
    if (R.r.frutas) this._fruta(R, h);
  }

  /** Trozo k contra el plano S[k]: empujones en los puntos que lo pasan. Devuelve si apoya. */
  _contra(R, k, S, h) {
    const { P, V, W, m } = R, a = k * 3, s = k * 4, nx = S[s], ny = S[s + 1], nz = S[s + 2], pt = R.pt[k], np = pt.length / 3, im = m[k];
    const alto = nx * P[a] + ny * P[a + 1] + nz * P[a + 2] - S[s + 3];
    let nc = 0;
    // a este lado, los que están o van a estar por debajo
    const ax = M[0] * nx + M[1] * ny + M[2] * nz, ay = M[3] * nx + M[4] * ny + M[5] * nz, az = M[6] * nx + M[7] * ny + M[8] * nz; // la normal, en los ejes del trozo
    for (let i = 0; i < np; i++) {
      const x = pt[i * 3], y = pt[i * 3 + 1], z = pt[i * 3 + 2], d = alto + ax * x + ay * y + az * z;
      if (d > 0.004) continue;
      if (d < -0.35) return 0; // muy al otro lado: ese plano no es el suyo (el canto de un peldaño)
      const c = nc++ * 9, rx = M[0] * x + M[3] * y + M[6] * z, ry = M[1] * x + M[4] * y + M[7] * z, rz = M[2] * x + M[5] * y + M[8] * z;
      const cx = ry * nz - rz * ny, cy = rz * nx - rx * nz, cz = rx * ny - ry * nx;
      const ix = J[0] * cx + J[1] * cy + J[2] * cz, iy = J[1] * cx + J[3] * cy + J[4] * cz, iz = J[2] * cx + J[4] * cy + J[5] * cz;
      const vn = (V[a] + W[a + 1] * rz - W[a + 2] * ry) * nx + (V[a + 1] + W[a + 2] * rx - W[a] * rz) * ny + (V[a + 2] + W[a] * ry - W[a + 1] * rx) * nz;
      Z[c] = rx; Z[c + 1] = ry; Z[c + 2] = rz; Z[c + 3] = 1 / (im + ix * cx + iy * cy + iz * cz); Z[c + 4] = 0;
      Z[c + 5] = Math.min(1.2, Math.max(0, -d - 0.002) * 12) + (vn < -0.8 ? -vn * BOTE : 0); // a qué velocidad tiene que salir
      if (vn < -0.9 && this.golpe && R.t - R.son[k] > 0.12) { R.son[k] = R.t; _p.set(P[a] + rx, P[a + 1] + ry, P[a + 2] + rz); this.golpe(R.r.orden * 16 + k, R.F.piezas[k].t, _p, -vn, 1 / im); }
    }
    for (let v = 0; v < VUELTAS; v++) for (let q = 0; q < nc; q++) {
      const c = q * 9, rx = Z[c], ry = Z[c + 1], rz = Z[c + 2];
      const vx = V[a] + W[a + 1] * rz - W[a + 2] * ry, vy = V[a + 1] + W[a + 2] * rx - W[a] * rz, vz = V[a + 2] + W[a] * ry - W[a + 1] * rx, vn = vx * nx + vy * ny + vz * nz;
      const p = Math.max(0, Z[c + 4] + (Z[c + 5] - vn) * Z[c + 3]), dp = p - Z[c + 4];
      Z[c + 4] = p;
      // y el roce: en contra de lo que resbala, sin pasarse de la parte que le toca
      const tx = vx - vn * nx, ty = vy - vn * ny, tz = vz - vn * nz, vt = Math.hypot(tx, ty, tz), f = vt > 1e-5 ? Math.min(ROCE * p, vt * Z[c + 3]) / vt / VUELTAS : 0;
      const jx = nx * dp - tx * f, jy = ny * dp - ty * f, jz = nz * dp - tz * f;
      V[a] += jx * im; V[a + 1] += jy * im; V[a + 2] += jz * im;
      const kx = ry * jz - rz * jy, ky = rz * jx - rx * jz, kz = rx * jy - ry * jx;
      W[a] += J[0] * kx + J[1] * ky + J[2] * kz; W[a + 1] += J[1] * kx + J[3] * ky + J[4] * kz; W[a + 2] += J[2] * kx + J[4] * ky + J[5] * kz;
    }
    return nc;
  }

  /** Bolas que ruedan. */
  _fruta(R, h) {
    const { fp: P, fv: V, fs: S, fm: Mi, fd, ft, r } = R, sitios = R.F.fruta.sitios, n = r.frutas, r0 = R.F.fruta.radio * r.escala;
    for (let k = 0; k < n; k++) {
      if (fd[k]) continue;
      const a = k * 3, s = k * 4, ra = r0 * sitios[k][3];
      if (Math.abs(P[a] - Mi[a]) + Math.abs(P[a + 2] - Mi[a + 2]) > PALMO) {
        if (!this._suelo(S, s, P[a], P[a + 1], P[a + 2])) {
          if (Mi[a] < 1e8) { P[a] = Mi[a]; P[a + 2] = Mi[a + 2]; V[a] *= -0.15; V[a + 2] *= -0.15; this._suelo(S, s, P[a], P[a + 1], P[a + 2]); } else S[s + 1] = 0;
        }
        Mi[a] = P[a]; Mi[a + 1] = P[a + 1]; Mi[a + 2] = P[a + 2];
        const v = Math.hypot(V[a], V[a + 2]);
        if (v > 0.2) { // pared: rebota antes de llegar
          const c = this.colision.rayoMapa(_o.set(P[a], P[a + 1], P[a + 2]), _d.set(V[a] / v, 0, V[a + 2] / v), PALMO + ra);
          if (c && Math.abs(c.normal.y) < 0.7) { _n.copy(c.normal); const u = V[a] * _n.x + V[a + 2] * _n.z; if (u < 0) { V[a] -= 1.4 * u * _n.x; V[a + 2] -= 1.4 * u * _n.z; Mi[a] = 1e9; } }
        }
      }
      V[a + 1] -= G * h;
      let toca = false;
      if (S[s + 1] > 0) {
        const d = S[s] * P[a] + S[s + 1] * P[a + 1] + S[s + 2] * P[a + 2] - S[s + 3] - ra;
        if (d < 0.002 && d > -0.3) {
          const u = V[a] * S[s] + V[a + 1] * S[s + 1] + V[a + 2] * S[s + 2], sale = Math.min(1, Math.max(0, -d) * 10) + (u < -0.7 ? -u * 0.3 : 0);
          toca = true;
          if (u < -1 && this.golpe && Math.random() < 0.3) { _p.set(P[a], P[a + 1], P[a + 2]); this.golpe(`f${r.orden}`, 'fruta', _p, -u, 0.2); }
          if (u < sale) { V[a] += (sale - u) * S[s]; V[a + 1] += (sale - u) * S[s + 1]; V[a + 2] += (sale - u) * S[s + 2]; }
          const v = Math.hypot(V[a], V[a + 1], V[a + 2]), f = v > 1e-4 ? Math.max(0, 1 - (0.75 * h) / v) : 0; // lo que frena rodar
          V[a] *= f; V[a + 2] *= f;
        }
      }
      P[a] += V[a] * h; P[a + 1] += V[a + 1] * h; P[a + 2] += V[a + 2] * h;
      const v = Math.hypot(V[a], V[a + 2]);
      if (toca && v > 0.02) { // gira lo que rueda
        const g = (v / ra) * h * 0.5, x = (V[a + 2] / v) * g, z = (-V[a] / v) * g, o = k * 8 + 3, f = r.fr, qx = f[o], qy = f[o + 1], qz = f[o + 2], qw = f[o + 3];
        const nx = qx + x * qw - z * qy, ny = qy + z * qx - x * qz, nz = qz + z * qw + x * qy, nw = qw - x * qx - z * qz, l = 1 / Math.hypot(nx, ny, nz, nw);
        f[o] = nx * l; f[o + 1] = ny * l; f[o + 2] = nz * l; f[o + 3] = nw * l;
      }
      ft[k] = toca && v < 0.06 ? ft[k] + h : 0;
      if (ft[k] > 0.3 || (toca && R.t > 8) || R.t > 12) { fd[k] = 1; R.vivos--; }
    }
    for (let i = 0; i < n; i++) for (let j = i + 1; j < n; j++) {
      if (fd[i] && fd[j]) continue;
      const a = i * 3, b = j * 3, dx = P[b] - P[a], dy = P[b + 1] - P[a + 1], dz = P[b + 2] - P[a + 2], q = r0 * 2.04, d2 = dx * dx + dy * dy + dz * dz;
      if (d2 >= q * q || d2 < 1e-10) continue;
      const d = Math.sqrt(d2), x = dx / d, y = dy / d, z = dz / d, u = (V[b] - V[a]) * x + (V[b + 1] - V[a + 1]) * y + (V[b + 2] - V[a + 2]) * z, p = (q - d) * (fd[i] || fd[j] ? 0.5 : 0.25), w = Math.max(0, -u * 0.6 + 0.02) * 0.5 + Math.min(0.4, (q - d) * 8) * 0.5;
      if (!fd[i]) { P[a] -= x * p; P[a + 1] -= y * p; P[a + 2] -= z * p; V[a] -= x * w; V[a + 1] -= y * w; V[a + 2] -= z * w; }
      if (!fd[j]) { P[b] += x * p; P[b + 1] += y * p; P[b + 2] += z * p; V[b] += x * w; V[b + 1] += y * w; V[b + 2] += z * w; }
    }
  }
}

const M = new Float64Array(9), J = new Float64Array(6), Z = new Float64Array(64 * 9);
