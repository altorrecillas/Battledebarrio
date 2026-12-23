// Ruido procedural rápido (CPU) para generar texturas de efectos y para movimientos procedurales.
// Sin asignaciones en las funciones de evaluación.

/** PRNG determinista (mulberry32). Devuelve una función () => [0, 1). */
export function mulberry32(seed) {
  let a = seed >>> 0;
  return function rand() {
    a = (a + 0x6d2b79f5) >>> 0;
    let t = a;
    t = Math.imul(t ^ (t >>> 15), t | 1);
    t ^= t + Math.imul(t ^ (t >>> 7), t | 61);
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  };
}

const PERM = new Uint8Array(512);
const GRAD = new Float32Array(256 * 2);
(function init() {
  const rand = mulberry32(1337);
  const p = new Uint8Array(256);
  for (let i = 0; i < 256; i++) p[i] = i;
  for (let i = 255; i > 0; i--) {
    const j = Math.floor(rand() * (i + 1));
    const t = p[i];
    p[i] = p[j];
    p[j] = t;
  }
  for (let i = 0; i < 512; i++) PERM[i] = p[i & 255];
  for (let i = 0; i < 256; i++) {
    const a = rand() * Math.PI * 2;
    GRAD[i * 2] = Math.cos(a);
    GRAD[i * 2 + 1] = Math.sin(a);
  }
})();

function fade(t) {
  return t * t * t * (t * (t * 6 - 15) + 10);
}

/** Ruido de gradiente 2D en [-1, 1] (aprox.). */
export function noise2(x, y) {
  const xi = Math.floor(x);
  const yi = Math.floor(y);
  const xf = x - xi;
  const yf = y - yi;
  const X = xi & 255;
  const Y = yi & 255;
  const g00 = PERM[X + PERM[Y]] * 2;
  const g10 = PERM[X + 1 + PERM[Y]] * 2;
  const g01 = PERM[X + PERM[Y + 1]] * 2;
  const g11 = PERM[X + 1 + PERM[Y + 1]] * 2;
  const n00 = GRAD[g00] * xf + GRAD[g00 + 1] * yf;
  const n10 = GRAD[g10] * (xf - 1) + GRAD[g10 + 1] * yf;
  const n01 = GRAD[g01] * xf + GRAD[g01 + 1] * (yf - 1);
  const n11 = GRAD[g11] * (xf - 1) + GRAD[g11 + 1] * (yf - 1);
  const u = fade(xf);
  const v = fade(yf);
  const nx0 = n00 + u * (n10 - n00);
  const nx1 = n01 + u * (n11 - n01);
  return (nx0 + v * (nx1 - nx0)) * 1.41;
}

/** fBm 2D en [-1, 1] aprox. */
export function fbm2(x, y, octaves = 5, lacunarity = 2.0, gain = 0.5) {
  let sum = 0;
  let amp = 0.5;
  let norm = 0;
  for (let i = 0; i < octaves; i++) {
    sum += noise2(x, y) * amp;
    norm += amp;
    x = x * lacunarity + 17.13;
    y = y * lacunarity + 9.71;
    amp *= gain;
  }
  return sum / norm;
}

/** Ruido "ridged" en [0, 1]. */
export function ridged2(x, y, octaves = 4) {
  let sum = 0;
  let amp = 0.5;
  let norm = 0;
  for (let i = 0; i < octaves; i++) {
    const n = 1 - Math.abs(noise2(x, y));
    sum += n * n * amp;
    norm += amp;
    x = x * 2.03 + 5.3;
    y = y * 2.03 + 1.7;
    amp *= 0.5;
  }
  return sum / norm;
}

/** Ruido 1D suave en [-1, 1] (para balanceos procedurales). */
export function noise1(x) {
  return noise2(x, 0.5);
}

export function clamp01(v) {
  return v < 0 ? 0 : v > 1 ? 1 : v;
}

export function smoothstep(a, b, x) {
  const t = clamp01((x - a) / (b - a));
  return t * t * (3 - 2 * t);
}

export function lerp(a, b, t) {
  return a + (b - a) * t;
}
