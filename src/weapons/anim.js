// Utilidades de animación procedural: muelles amortiguados, pistas de claves suavizadas y curvas.
// Sin asignaciones en el bucle.

export const DEG = Math.PI / 180;

export function clamp(v, a, b) {
  return v < a ? a : v > b ? b : v;
}

export function lerp(a, b, t) {
  return a + (b - a) * t;
}

/** Suavizado exponencial independiente del framerate. */
export function damp(a, b, lambda, dt) {
  return a + (b - a) * (1 - Math.exp(-lambda * dt));
}

export function smooth01(t) {
  t = clamp(t, 0, 1);
  return t * t * (3 - 2 * t);
}

export function smoother01(t) {
  t = clamp(t, 0, 1);
  return t * t * t * (t * (t * 6 - 15) + 10);
}

export function easeOutCubic(t) {
  t = clamp(t, 0, 1);
  return 1 - Math.pow(1 - t, 3);
}

export function easeInCubic(t) {
  t = clamp(t, 0, 1);
  return t * t * t;
}

export function easeInOutSine(t) {
  t = clamp(t, 0, 1);
  return -(Math.cos(Math.PI * t) - 1) / 2;
}

export function easeOutBack(t, s = 1.4) {
  t = clamp(t, 0, 1) - 1;
  return t * t * ((s + 1) * t + s) + 1;
}

/**
 * Muelle amortiguado escalar (Euler semi-implícito con subpasos).
 * k = rigidez (1/s²), d = amortiguamiento (1/s). Impulsos con kick(v).
 */
export class Spring {
  constructor(k = 200, d = 20, x = 0) {
    this.k = k;
    this.d = d;
    this.x = x;
    this.v = 0;
    this.target = 0;
  }

  /** Impulso que produce un pico aproximado de `amount` (independiente de k). */
  kick(amount) {
    this.v += amount * Math.sqrt(this.k);
  }

  update(dt) {
    let rem = dt;
    while (rem > 1e-6) {
      const h = Math.min(rem, 1 / 240);
      const a = -this.k * (this.x - this.target) - this.d * this.v;
      this.v += a * h;
      this.x += this.v * h;
      rem -= h;
    }
    if (!Number.isFinite(this.x)) { this.x = this.target; this.v = 0; }
    return this.x;
  }

  reset(x = 0) {
    this.x = x;
    this.v = 0;
    this.target = x;
  }
}

/** Tres muelles con los mismos parámetros. */
export class Spring3 {
  constructor(k = 200, d = 20) {
    this.x = new Spring(k, d);
    this.y = new Spring(k, d);
    this.z = new Spring(k, d);
  }

  setParams(k, d) {
    this.x.k = this.y.k = this.z.k = k;
    this.x.d = this.y.d = this.z.d = d;
  }

  update(dt) {
    this.x.update(dt);
    this.y.update(dt);
    this.z.update(dt);
  }

  reset() {
    this.x.reset();
    this.y.reset();
    this.z.reset();
  }
}

/**
 * Evalúa una pista de claves [[t, v], ...] (t creciente) con interpolación suave.
 * Antes de la primera clave devuelve su valor; después de la última, el de la última.
 */
export function track(keys, t) {
  const n = keys.length;
  if (t <= keys[0][0]) return keys[0][1];
  if (t >= keys[n - 1][0]) return keys[n - 1][1];
  for (let i = 1; i < n; i++) {
    const k1 = keys[i];
    if (t <= k1[0]) {
      const k0 = keys[i - 1];
      const u = (t - k0[0]) / Math.max(1e-6, k1[0] - k0[0]);
      return k0[1] + (k1[1] - k0[1]) * smoother01(u);
    }
  }
  return keys[n - 1][1];
}

/**
 * Pista vectorial con curva de Hermite y tangentes de Catmull-Rom según el tiempo, «auto-clamped» por componente:
 * la velocidad es continua en las claves intermedias de un barrido (tajos y lanzamientos con inercia, sin frenar
 * en cada clave) y cero en los extremos, en las mesetas (dos claves iguales = pausa, sin pasarse) y en la primera
 * y la última clave. Claves [t, x, y, z, parada]; escribe en out. Con `parada` la mano se detiene en esa clave (contacto).
 * `limita`: limita la tangente para no pasarse de las claves cuando un tramo corto va junto a uno largo.
 */
export function spline3(keys, t, out, limita = false) {
  const n = keys.length;
  if (t <= keys[0][0] || n === 1) { const k = keys[0]; out.x = k[1]; out.y = k[2]; out.z = k[3]; return out; }
  if (t >= keys[n - 1][0]) { const k = keys[n - 1]; out.x = k[1]; out.y = k[2]; out.z = k[3]; return out; }
  let i = 1;
  while (i < n - 1 && t > keys[i][0]) i++;
  const k0 = keys[i - 1], k1 = keys[i];
  const h = Math.max(1e-6, k1[0] - k0[0]);
  const u = (t - k0[0]) / h, u2 = u * u, u3 = u2 * u;
  const h00 = 2 * u3 - 3 * u2 + 1, h10 = u3 - 2 * u2 + u, h01 = -2 * u3 + 3 * u2, h11 = u3 - u2;
  const kp = i >= 2 ? keys[i - 2] : null, kn = i + 1 < n ? keys[i + 1] : null;
  const tan = (a, b, d, c) => { // tangente en b, entre a y d
    if (!a || !d || b[4] || (b[c] - a[c]) * (d[c] - b[c]) <= 0) return 0;
    const m = (d[c] - a[c]) / Math.max(1e-6, d[0] - a[0]);
    if (!limita) return m;
    const l = 3 * Math.min(Math.abs(b[c] - a[c]) / Math.max(1e-6, b[0] - a[0]), Math.abs(d[c] - b[c]) / Math.max(1e-6, d[0] - b[0]));
    return clamp(m, -l, l);
  };
  const val = (c) => {
    const m0 = tan(kp, k0, k1, c), m1 = tan(k0, k1, kn, c);
    return h00 * k0[c] + h10 * h * m0 + h01 * k1[c] + h11 * h * m1;
  };
  out.x = val(1); out.y = val(2); out.z = val(3);
  return out;
}

/** Pista vectorial: claves [t, x, y, z]. Escribe en out (objeto con x, y, z). */
export function track3(keys, t, out) {
  const n = keys.length;
  let a = keys[0];
  let b = keys[0];
  let u = 0;
  if (t <= keys[0][0]) {
    a = b = keys[0];
  } else if (t >= keys[n - 1][0]) {
    a = b = keys[n - 1];
  } else {
    for (let i = 1; i < n; i++) {
      if (t <= keys[i][0]) {
        a = keys[i - 1];
        b = keys[i];
        u = smoother01((t - a[0]) / Math.max(1e-6, b[0] - a[0]));
        break;
      }
    }
  }
  out.x = a[1] + (b[1] - a[1]) * u;
  out.y = a[2] + (b[2] - a[2]) * u;
  out.z = a[3] + (b[3] - a[3]) * u;
  return out;
}

/** Ruido 1D suave y barato (suma de senos) en [-1, 1]. */
export function wobble(t, seed = 0) {
  return (Math.sin(t * 1.0 + seed) * 0.5 + Math.sin(t * 2.31 + seed * 1.7) * 0.3 + Math.sin(t * 4.17 + seed * 2.3) * 0.2);
}
