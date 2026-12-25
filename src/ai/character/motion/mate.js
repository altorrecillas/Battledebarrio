// Matemática plana del motor de movimiento: cuaterniones (x,y,z,w) y vectores en arrays con desplazamiento. Sin
// objetos ni reservas de memoria por fotograma. Todas las funciones admiten que la salida sea una de las entradas.

/** Longitud de un vector: lo mismo que Math.hypot, que en el bucle de los soldados se nota. */
export const hip = (x, y, z = 0) => Math.sqrt(x * x + y * y + z * z);
export const clamp = (x, a, b) => (x < a ? a : x > b ? b : x);
export const lerp = (a, b, t) => a + (b - a) * t;
export const suave = (a, b, x) => { const t = clamp((x - a) / (b - a), 0, 1); return t * t * (3 - 2 * t); };
export const amortigua = (x, y, l, dt) => y + (x - y) * Math.exp(-l * dt);
export function envuelve(a) {
  a %= Math.PI * 2;
  return a > Math.PI ? a - Math.PI * 2 : a < -Math.PI ? a + Math.PI * 2 : a;
}

export function qMul(o, i, a, ia, b, ib) {
  const ax = a[ia], ay = a[ia + 1], az = a[ia + 2], aw = a[ia + 3];
  const bx = b[ib], by = b[ib + 1], bz = b[ib + 2], bw = b[ib + 3];
  o[i] = aw * bx + ax * bw + ay * bz - az * by;
  o[i + 1] = aw * by - ax * bz + ay * bw + az * bx;
  o[i + 2] = aw * bz + ax * by - ay * bx + az * bw;
  o[i + 3] = aw * bw - ax * bx - ay * by - az * bz;
}

/** o = inv(a) · b */
export function qInvMul(o, i, a, ia, b, ib) {
  const ax = -a[ia], ay = -a[ia + 1], az = -a[ia + 2], aw = a[ia + 3];
  const bx = b[ib], by = b[ib + 1], bz = b[ib + 2], bw = b[ib + 3];
  o[i] = aw * bx + ax * bw + ay * bz - az * by;
  o[i + 1] = aw * by - ax * bz + ay * bw + az * bx;
  o[i + 2] = aw * bz + ax * by - ay * bx + az * bw;
  o[i + 3] = aw * bw - ax * bx - ay * by - az * bz;
}

/** o = a · inv(b) */
export function qMulInv(o, i, a, ia, b, ib) {
  const ax = a[ia], ay = a[ia + 1], az = a[ia + 2], aw = a[ia + 3];
  const bx = -b[ib], by = -b[ib + 1], bz = -b[ib + 2], bw = b[ib + 3];
  o[i] = aw * bx + ax * bw + ay * bz - az * by;
  o[i + 1] = aw * by - ax * bz + ay * bw + az * bx;
  o[i + 2] = aw * bz + ax * by - ay * bx + az * bw;
  o[i + 3] = aw * bw - ax * bx - ay * by - az * bz;
}

export function qNorm(o, i) {
  const l = 1 / (Math.sqrt(o[i] * o[i] + o[i + 1] * o[i + 1] + o[i + 2] * o[i + 2] + o[i + 3] * o[i + 3]) || 1);
  o[i] *= l; o[i + 1] *= l; o[i + 2] *= l; o[i + 3] *= l;
}

export function qRot(o, i, q, iq, v, iv) {
  const x = v[iv], y = v[iv + 1], z = v[iv + 2];
  const qx = q[iq], qy = q[iq + 1], qz = q[iq + 2], qw = q[iq + 3];
  const tx = 2 * (qy * z - qz * y), ty = 2 * (qz * x - qx * z), tz = 2 * (qx * y - qy * x);
  o[i] = x + qw * tx + qy * tz - qz * ty;
  o[i + 1] = y + qw * ty + qz * tx - qx * tz;
  o[i + 2] = z + qw * tz + qx * ty - qy * tx;
}

export function qRotInv(o, i, q, iq, v, iv) {
  const x = v[iv], y = v[iv + 1], z = v[iv + 2];
  const qx = -q[iq], qy = -q[iq + 1], qz = -q[iq + 2], qw = q[iq + 3];
  const tx = 2 * (qy * z - qz * y), ty = 2 * (qz * x - qx * z), tz = 2 * (qx * y - qy * x);
  o[i] = x + qw * tx + qy * tz - qz * ty;
  o[i + 1] = y + qw * ty + qz * tx - qx * tz;
  o[i + 2] = z + qw * tz + qx * ty - qy * tx;
}

export function qEje(o, i, x, y, z, ang) {
  const s = Math.sin(ang * 0.5);
  o[i] = x * s; o[i + 1] = y * s; o[i + 2] = z * s; o[i + 3] = Math.cos(ang * 0.5);
}

/** Arco mínimo de la dirección a a la b (no hace falta que sean unitarias). */
export function qEntre(o, i, ax, ay, az, bx, by, bz) {
  const l = Math.sqrt((ax * ax + ay * ay + az * az) * (bx * bx + by * by + bz * bz)) || 1e-12;
  let w = l + ax * bx + ay * by + az * bz;
  let x, y, z;
  if (w < 1e-6 * l) {
    // opuestas: cualquier eje perpendicular
    w = 0;
    if (Math.abs(ax) > Math.abs(az)) { x = -ay; y = ax; z = 0; } else { x = 0; y = -az; z = ay; }
  } else {
    x = ay * bz - az * by; y = az * bx - ax * bz; z = ax * by - ay * bx;
  }
  const n = 1 / (Math.sqrt(x * x + y * y + z * z + w * w) || 1);
  o[i] = x * n; o[i + 1] = y * n; o[i + 2] = z * n; o[i + 3] = w * n;
}

/** nlerp por el camino corto. */
export function qMezcla(o, i, a, ia, b, ib, t) {
  const d = a[ia] * b[ib] + a[ia + 1] * b[ib + 1] + a[ia + 2] * b[ib + 2] + a[ia + 3] * b[ib + 3];
  const s = d < 0 ? -t : t, r = 1 - t;
  o[i] = a[ia] * r + b[ib] * s; o[i + 1] = a[ia + 1] * r + b[ib + 1] * s;
  o[i + 2] = a[ia + 2] * r + b[ib + 2] * s; o[i + 3] = a[ia + 3] * r + b[ib + 3] * s;
  qNorm(o, i);
}

/** Vector de rotación (eje · ángulo) del giro corto. */
export function qLog(o, i, q, iq) {
  const s = q[iq + 3] < 0 ? -1 : 1;
  const x = q[iq] * s, y = q[iq + 1] * s, z = q[iq + 2] * s, w = q[iq + 3] * s;
  const n = Math.sqrt(x * x + y * y + z * z);
  const k = n < 1e-8 ? 2 : (2 * Math.atan2(n, w)) / n;
  o[i] = x * k; o[i + 1] = y * k; o[i + 2] = z * k;
}

export function qExp(o, i, v, iv) {
  const x = v[iv], y = v[iv + 1], z = v[iv + 2];
  const a = Math.sqrt(x * x + y * y + z * z);
  const k = a < 1e-8 ? 0.5 : Math.sin(a * 0.5) / a;
  o[i] = x * k; o[i + 1] = y * k; o[i + 2] = z * k; o[i + 3] = Math.cos(a * 0.5);
}

/** Cuaternión de la base ortonormal de columnas X, Y, Z. */
export function qBase(o, i, xx, xy, xz, yx, yy, yz, zx, zy, zz) {
  const t = xx + yy + zz;
  let x, y, z, w;
  if (t > 0) {
    const s = 0.5 / Math.sqrt(t + 1);
    w = 0.25 / s; x = (yz - zy) * s; y = (zx - xz) * s; z = (xy - yx) * s;
  } else if (xx > yy && xx > zz) {
    const s = 2 * Math.sqrt(1 + xx - yy - zz);
    w = (yz - zy) / s; x = 0.25 * s; y = (yx + xy) / s; z = (zx + xz) / s;
  } else if (yy > zz) {
    const s = 2 * Math.sqrt(1 + yy - xx - zz);
    w = (zx - xz) / s; x = (yx + xy) / s; y = 0.25 * s; z = (zy + yz) / s;
  } else {
    const s = 2 * Math.sqrt(1 + zz - xx - yy);
    w = (xy - yx) / s; x = (zx + xz) / s; y = (zy + yz) / s; z = 0.25 * s;
  }
  o[i] = x; o[i + 1] = y; o[i + 2] = z; o[i + 3] = w;
}

/** Base con el eje Y a lo largo de d y el eje X lo más cerca posible de h (los dos, direcciones de mundo). */
export function qEjeY(o, i, dx, dy, dz, hx, hy, hz) {
  let l = 1 / (Math.sqrt(dx * dx + dy * dy + dz * dz) || 1);
  dx *= l; dy *= l; dz *= l;
  const p = hx * dx + hy * dy + hz * dz;
  hx -= dx * p; hy -= dy * p; hz -= dz * p;
  l = 1 / (Math.sqrt(hx * hx + hy * hy + hz * hz) || 1);
  hx *= l; hy *= l; hz *= l;
  qBase(o, i, hx, hy, hz, dx, dy, dz, hy * dz - hz * dy, hz * dx - hx * dz, hx * dy - hy * dx);
}

/** Componente de giro (twist) de q alrededor del eje unitario (x,y,z): ángulo con signo. */
export function qGiroEje(q, iq, x, y, z) {
  const p = q[iq] * x + q[iq + 1] * y + q[iq + 2] * z;
  return envuelve(2 * Math.atan2(p, q[iq + 3]));
}

/** Ruido suave 1D (-1..1): suma de senos inconmensurables; barato y continuo. */
export function ruido(t, s) {
  return 0.5 * Math.sin(t * 1.0 + s * 7.13) + 0.3 * Math.sin(t * 2.17 + s * 3.7) + 0.2 * Math.sin(t * 4.31 + s * 1.9);
}

/**
 * Muelle amortiguado de n canales con subpasos (estable con dt grande): x sigue a `obj` con frecuencia w (rad/s) y
 * amortiguamiento z (1 = crítico, < 1 rebota un poco).
 */
export class Muelle {
  constructor(n, w = 14, z = 1) { this.n = n; this.x = new Float64Array(n); this.v = new Float64Array(n); this.obj = new Float64Array(n); this.w = w; this.z = z; }
  fija(vals) { for (let i = 0; i < this.n; i++) { this.x[i] = this.obj[i] = vals ? vals[i] : 0; this.v[i] = 0; } }
  paso(dt, w = this.w, z = this.z) {
    if (!(dt > 0)) return;
    const m = Math.min(24, Math.ceil(dt * Math.max(120, w * 5)));
    const h = dt / m, k = w * w, c = 2 * z * w;
    for (let i = 0; i < this.n; i++) {
      let x = this.x[i], v = this.v[i];
      const o = this.obj[i];
      for (let j = 0; j < m; j++) { v += ((o - x) * k - c * v) * h; x += v * h; }
      if (!(Math.abs(x) < 1e4)) { x = o; v = 0; }
      this.x[i] = x; this.v[i] = v;
    }
  }
}
