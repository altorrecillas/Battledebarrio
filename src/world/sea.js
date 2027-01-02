// El mar. Solo existe en los mapas cuyo JSON trae el campo `mar` (tools/world/blender/lvl_costa/cl_mar.py).
//
// Una sola lámina opaca que se dibuja detrás de todo lo opaco y antes que el cielo. Como lo de debajo ya está dibujado, copia la imagen y
// la profundidad y refracta de verdad la arena, las rocas y las piernas de quien anda; lo que no es geometría (mar adentro) se calcula con
// la rejilla del mapa: cota del lecho, distancia a la orilla, distancia a la roca y manchas de pradera. Al ser opaca la recogen sin más los
// reflejos en pantalla, la niebla, las sombras, la oclusión y el suavizado temporal.
//
//   · olas que llegan: trenes paralelos a la orilla, cada uno con su altura, que se empinan, rompen cuando no caben y suben por la arena.
//     La misma cuenta está en JS (sube, moja): de ahí salen los pasos mojados y el sonido.
//   · mar abierto: suma de olas con su velocidad real según la longitud y, encima, rizos de una textura que lleva en su tercer canal la
//     pendiente al cuadrado: lo que el mipmap borra pasa a la rugosidad, y por eso el camino de brillos no parpadea a lo lejos.
//   · arena mojada: una segunda lámina, pegada a la arena y sin profundidad propia, oscurece y abrillanta lo que mojó la última ola.
//
// `nivel` de detalle: 2 Alta y Ultra, 1 Media, 0 Baja (menos olas y rizos, sin cáusticas).
import * as THREE from 'three/webgpu';
import {
  Fn, If, abs, cameraFar, cameraPosition, cameraProjectionMatrix, cameraProjectionMatrixInverse, cameraViewMatrix, cameraWorldMatrix,
  cos, dFdx, dFdy, dot, exp, float, floor, fract, getScreenPosition, getViewPosition, int, length, log, max, min, mix, normalize, output, positionGeometry,
  positionPrevious, positionWorld, pow, pow2, property, reflect, refract, screenUV, sin, smoothstep as sube01, specularColor, specularColorBlended, specularF90, sqrt,
  step, texture, transformNormalToView, uniform, uniformArray, vec2, vec3, vec4, viewportDepthTexture, viewportTexture, Loop,
} from 'three/tsl';
import { comun } from '../render/comun.js';

const G = 9.81;
const T = 4.4; // segundos entre ola y ola
const PEND = 0.16; // caída de la arena bajo el agua
const QC = 0.24; // en qué punto del ciclo llega la cresta a la orilla
const NO = 16; // anillos a la vez (pasos, balas, granadas)
/** smoothstep que también vale con los bordes al revés (WGSL no lo admite): de 1 a 0 cuando a > b. */
const smoothstep = (a, b, x) => {
  if (typeof a === 'number' && typeof b === 'number') return a < b ? sube01(a, b, x) : sube01(b, a, x).oneMinus();
  const k = float(x).sub(a).div(float(b).sub(a)).clamp(0, 1).toVar();
  return k.mul(k).mul(k.mul(-2).add(3));
};
const { sin: seno, sqrt: raiz, floor: suelo, min: menor, max: mayor, exp: ex } = Math;

// ------------------------------------------------------------------------------------------------ las olas que llegan, en JS y en TSL
// La fórmula se escribe una vez con las operaciones que se le pasen: números en JS, nodos en el sombreador.
const JS = { sin: seno, sqrt: raiz, floor: suelo, min: menor, max: mayor, exp: ex, v: (x) => x, add: (...a) => a.reduce((x, y) => x + y), mul: (...a) => a.reduce((x, y) => x * y), sub: (a, b) => a - b, div: (a, b) => a / b };
const SL = { sin, sqrt, floor, min, max, exp, v: (x) => x.toVar(), add: (...a) => a.map((x) => float(x)).reduce((x, y) => x.add(y)), mul: (...a) => a.map((x) => float(x)).reduce((x, y) => x.mul(y)), sub: (a, b) => float(a).sub(b), div: (a, b) => float(a).div(b) };

/** Segundos que tarda la ola en llegar desde s metros mar adentro hasta la orilla. */
const tarda = (o, s) => o.add(o.mul(o.sub(o.sqrt(o.add(0.05, o.mul(0.11, o.min(o.max(s, 0), 12)))), 0.2236), 5.8), o.div(o.max(o.sub(s, 12), 0), 3.4));
/** Cada tramo de playa recibe la ola un poco antes o después. */
const retraso = (o, z) => o.add(o.mul(o.sin(o.add(o.mul(z, 0.071), 1.3)), 0.62), o.mul(o.sin(o.add(o.mul(z, 0.163), 4)), 0.34), o.mul(o.sin(o.add(o.mul(z, 0.41), 0.6)), 0.1));
/** Altura relativa de la ola n en ese tramo: 0,2…1,1. */
const brio = (o, n, z) => o.add(0.64, o.mul(0.25, o.sin(o.add(o.mul(n, 1.93), o.mul(z, 0.045)))), o.mul(0.2, o.sin(o.add(o.mul(n, 3.7), o.mul(z, 0.117), 2))));
/** Hasta dónde sube esa ola por la arena (m) y su forma: ida rápida, vuelta lenta. */
const SUBE = 1.15, BAJA = 2.35;
const alcance = (o, a) => o.add(0.5, o.mul(1.9, a));

/** Metros que ha subido el agua por la arena en (z, t), respecto a la orilla media. Negativo: se ha retirado. */
export function frente(z, t) {
  const g = (t + retraso(JS, z)) / T - QC, n = suelo(g), tau = (g - n) * T;
  const R = alcance(JS, brio(JS, n, z)), u = tau < SUBE ? (tau - SUBE) / SUBE : (tau - SUBE) / BAJA;
  return tau < SUBE ? (R + 0.7) * (1 - u * u) - 0.7 : mayor(R * (1 - u * u), -0.7); // arranca donde se quedó la anterior
}

// ------------------------------------------------------------------------------------------------ rejilla del mapa
const bytes = (s) => Uint8Array.from(atob(s), (c) => c.charCodeAt(0));
/** Coordenada (en nodos) de x en un eje a paso fijo en el centro y cada vez más abierto fuera. Ver nodos() en cl_mar.py. */
const nodoJS = (e, x) => { const d = x - e.c, a = Math.abs(d), h = e.h; return Math.sign(d) * (a <= h ? a : h + e.L * Math.log(1 + (a - h) / e.L)) / e.p + Math.round(h / e.p) + e.menos; };
const nodoSL = (e, x) => { const d = x.sub(e.c).toVar(), a = abs(d).toVar(); return d.sign().mul(min(a, e.h).add(log(max(a.sub(e.h), 0).div(e.L).add(1)).mul(e.L))).div(e.p).add(Math.round(e.h / e.p) + e.menos); };

class Rejilla {
  constructor(r) {
    const { nx, nz } = r, n = nx * nz;
    Object.assign(this, { nx, nz, x: r.x, z: r.z });
    const suma = (s, k) => {
      const d = new Int16Array(bytes(s).buffer), o = new Float32Array(n);
      for (let j = 0, i = 0; j < nz; j++) for (let c = 0, v = 0; c < nx; c++, i++) { v = (v + d[i]) << 16 >> 16; o[i] = v * k; }
      return o;
    };
    this.lecho = suma(r.lecho, 1 / 500);
    this.orilla = suma(r.orilla, 1 / 100);
    const roca = bytes(r.roca), prad = new Int8Array(bytes(r.pradera).buffer), h = THREE.DataUtils.toHalfFloat, d = new Uint16Array(n * 4);
    this.roca = Float32Array.from(roca, (v) => v / 20);
    for (let i = 0; i < n; i++) { d[4 * i] = h(this.lecho[i]); d[4 * i + 1] = h(this.orilla[i]); d[4 * i + 2] = h(this.roca[i]); d[4 * i + 3] = h(prad[i] / 100); }
    const t = (this.tex = new THREE.DataTexture(d, nx, nz, THREE.RGBAFormat, THREE.HalfFloatType));
    t.minFilter = t.magFilter = THREE.LinearFilter;
    t.needsUpdate = true;
  }

  lee(campo, x, z) {
    const i = mayor(0, menor(this.nx - 1.001, nodoJS(this.x, x))), j = mayor(0, menor(this.nz - 1.001, nodoJS(this.z, z)));
    const a = i | 0, b = j | 0, f = i - a, g = j - b, k = b * this.nx + a, m = this[campo];
    return (m[k] * (1 - f) + m[k + 1] * f) * (1 - g) + (m[k + this.nx] * (1 - f) + m[k + this.nx + 1] * f) * g;
  }

  /** (lecho, distancia a la orilla, a la roca, pradera) en p (vec2 xz). */
  nodo(p) { return texture(this.tex, vec2(nodoSL(this.x, p.x).add(0.5).div(this.nx), nodoSL(this.z, p.y).add(0.5).div(this.nz))).level(0); }
}

// ------------------------------------------------------------------------------------------------ texturas calculadas al cargar
function azar(s) { return () => { s = (s + 0x6d2b79f5) | 0; let t = Math.imul(s ^ (s >>> 15), 1 | s); t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t; return ((t ^ (t >>> 14)) >>> 0) / 4294967296; }; }

/** Alturas y pendientes de una suma de olas que casa por los cuatro bordes. k: [mínimo, máximo] en olas por lado. */
function oleaje(N, n, k, abre, semilla, cae) {
  const rnd = azar(semilla), H = new Float32Array(N * N), X = new Float32Array(N * N), Y = new Float32Array(N * N), W = (2 * Math.PI) / N;
  for (let q = 0; q < n; q++) {
    const m = k[0] * (k[1] / k[0]) ** ((q + rnd()) / n), a = (rnd() + rnd() + rnd() - 1.5) * abre;
    const kx = Math.round(m * Math.cos(a)), ky = Math.round(m * Math.sin(a)), kk = Math.hypot(kx, ky);
    if (!kk) continue;
    const s = kk ** -cae, f = rnd() * 6.2832, cx = Math.cos(kx * W), sx = Math.sin(kx * W); // s: pendiente de esta ola
    for (let j = 0, i = 0; j < N; j++) {
      let c = Math.cos(ky * W * j + f) * s, e = Math.sin(ky * W * j + f) * s;
      for (let x = 0; x < N; x++, i++) { H[i] += e / kk; X[i] += c * kx / kk; Y[i] += c * ky / kk; const u = c * cx - e * sx; e = e * cx + c * sx; c = u; }
    }
  }
  return { H, X, Y };
}

/** Rizos: pendiente (rg), pendiente al cuadrado (b) y altura (a), con pendiente media de 1. */
function texRizos(N) {
  const { H, X, Y } = oleaje(N, 54, [3, N / 7], 1.5, 11, 0.42);
  let e = 0, h = 0;
  for (let i = 0; i < N * N; i++) { e += X[i] ** 2 + Y[i] ** 2; h += H[i] ** 2; }
  e = 1 / raiz(e / (N * N)); h = 1 / raiz(h / (N * N));
  const d = new Uint16Array(N * N * 4), F = THREE.DataUtils.toHalfFloat;
  for (let i = 0; i < N * N; i++) { // las crestas, más afiladas que los valles
    const a = H[i] * h, g = e * mayor(0.35, 1 + 0.34 * a), x = X[i] * g, y = Y[i] * g;
    d[4 * i] = F(x); d[4 * i + 1] = F(y); d[4 * i + 2] = F(x * x + y * y); d[4 * i + 3] = F(a);
  }
  const t = new THREE.DataTexture(d, N, N, THREE.RGBAFormat, THREE.HalfFloatType);
  return ajusta(t);
}
function ajusta(t, a = 4) {
  t.wrapS = t.wrapT = THREE.RepeatWrapping;
  t.minFilter = THREE.LinearMipmapLinearFilter; t.magFilter = THREE.LinearFilter;
  t.generateMipmaps = true; t.anisotropy = a; t.needsUpdate = true;
  return t;
}

/** Espuma (r: encaje de celdas grandes, g: burbujas), cáusticas (b, media 1 = 64) y ruido suave (a). */
function texDetalle(N) {
  const d = new Uint8Array(N * N * 4);
  const celdas = (n, semilla, f) => { // distancia a las dos celdas más próximas
    const r = azar(semilla), P = new Float32Array(n * n * 2).map(() => r());
    for (let j = 0, i = 0; j < N; j++) for (let x = 0; x < N; x++, i++) {
      const u = (x / N) * n, v = (j / N) * n, a = suelo(u), b = suelo(v);
      let m = 9, m2 = 9;
      for (let q = -1; q < 2; q++) for (let p = -1; p < 2; p++) {
        const k = 2 * (((b + q + n) % n) * n + ((a + p + n) % n)), X = a + p + P[k] - u, Y = b + q + P[k + 1] - v, w = X * X + Y * Y;
        if (w < m) { m2 = m; m = w; } else if (w < m2) m2 = w;
      }
      f(i, raiz(m), raiz(m2));
    }
  };
  const A = new Float32Array(N * N), B = new Float32Array(N * N);
  const on = oleaje(N, 20, [2, 9], 6.3, 5, 1.3), va = raiz(on.H.reduce((a, v) => a + v * v, 0) / (N * N));
  for (let i = 0; i < N * N; i++) on.H[i] /= va; // ruido suave, de −2 a 2
  celdas(13, 3, (i, a, b) => { A[i] += 0.62 * (1 - menor(1, (b - a) * 2.1)); });
  celdas(29, 7, (i, a, b) => { A[i] += 0.38 * (1 - menor(1, (b - a) * 1.9)); });
  celdas(58, 9, (i, a) => { B[i] = 1 - menor(1, a * 1.25); });
  // cáusticas: se echan rayos por una superficie ondulada y se cuenta dónde caen
  const w = oleaje(N, 26, [3, 11], 6.3, 23, 0.9), C = new Float32Array(N * N);
  let e = 0;
  for (let i = 0; i < N * N; i++) e += w.X[i] ** 2 + w.Y[i] ** 2;
  e = (N / 27) / raiz(e / (N * N));
  for (let j = 0, i = 0; j < N; j++) for (let x = 0; x < N; x++, i++) {
    const X = x + w.X[i] * e + N, Y = j + w.Y[i] * e + N, a = suelo(X), b = suelo(Y), f = X - a, g = Y - b, x0 = a % N, x1 = (a + 1) % N, y0 = (b % N) * N, y1 = ((b + 1) % N) * N;
    C[y0 + x0] += (1 - f) * (1 - g); C[y0 + x1] += f * (1 - g); C[y1 + x0] += (1 - f) * g; C[y1 + x1] += f * g;
  }
  const S = new Float32Array(N * N); // un punto de borrón: el sol mide medio grado
  for (let j = 0, i = 0; j < N; j++) for (let x = 0; x < N; x++, i++) {
    const l = j * N + ((x + N - 1) % N), r = j * N + ((x + 1) % N), u = ((j + N - 1) % N) * N + x, o = ((j + 1) % N) * N + x;
    S[i] = C[i] * 0.36 + (C[l] + C[r] + C[u] + C[o]) * 0.16;
  }
  for (let i = 0; i < N * N; i++) {
    d[4 * i] = 255 * menor(1, mayor(0, A[i] + 0.1 * on.H[i])); d[4 * i + 1] = 255 * menor(1, B[i]);
    d[4 * i + 2] = menor(255, 64 * S[i]); d[4 * i + 3] = 255 * menor(1, mayor(0, 0.5 + 0.2 * on.H[i]));
  }
  return ajusta(new THREE.DataTexture(d, N, N, THREE.RGBAFormat, THREE.UnsignedByteType), 2);
}

// ------------------------------------------------------------------------------------------------ malla
/** Peinada por la orilla: fina de la arena a 12 m mar adentro y cada vez más abierta hasta el horizonte. Y = 0; x, z en metros de mundo. */
function malla(costa, play, nivel, soloOrilla = false) {
  const Z = [], D = [], cz = costa.map((c) => c[0]), cx = costa.map((c) => c[1]);
  const xDe = (z) => {
    if (z <= cz[0]) return cx[0];
    if (z >= cz.at(-1)) return cx.at(-1);
    let a = 0, b = cz.length - 1;
    while (b - a > 1) { const m = (a + b) >> 1; if (cz[m] <= z) a = m; else b = m; }
    return cx[a] + (cx[b] - cx[a]) * (z - cz[a]) / (cz[b] - cz[a]);
  };
  const pz = soloOrilla ? 3 : nivel ? 1.9 : 2.8, pd = soloOrilla ? 0.8 : nivel ? 0.38 : 0.6, z0 = play.z0 - 26, z1 = play.z1 + 30; // la arena mojada es una calca: le basta con taparla
  for (let z = z0; z < z1; z += pz) Z.push(z);
  const fin = soloOrilla ? 300 : 9000;
  for (let z = z1, p = pz; ; p *= 1.35) { Z.push(z); if (z > fin) break; z += p; }
  for (let z = z0, p = pz; z > -fin;) { p *= 1.35; z -= p; Z.unshift(z); }
  for (let d = -9; d < 12; d += d < -3.5 || d > 8 ? 2 * pd : pd) if (!soloOrilla || d < 7) D.push(d); // la malla va alisada: la orilla de verdad se aparta de ella unos metros
  if (!soloOrilla) for (let d = 12, p = pd; ; p *= 1.35) { D.push(d); if (d > 8600) break; d += p; }
  const nd = D.length, pos = new Float32Array(Z.length * nd * 3), ix = [];
  Z.forEach((z, j) => {
    const x0 = xDe(z);
    D.forEach((d, i) => {
      pos.set([x0 + d, 0, z], 3 * (j * nd + i));
      if (!j || !i) return;
      const a = (j - 1) * nd + i - 1, b = a + 1, c = a + nd, e = c + 1;
      ix.push(a, c, b, b, c, e);
    });
  });
  const g = new THREE.BufferGeometry();
  g.setAttribute('position', new THREE.BufferAttribute(pos, 3));
  g.setAttribute('normal', new THREE.BufferAttribute(new Float32Array(pos.length).map((_, i) => (i % 3 === 1 ? 1 : 0)), 3));
  g.setIndex(ix);
  g.boundingSphere = new THREE.Sphere(new THREE.Vector3(), 2e4);
  g.boundingBox = new THREE.Box3(new THREE.Vector3(-9e3, -1, -9e3), new THREE.Vector3(9e3, 1, 9e3));
  return g;
}

// ------------------------------------------------------------------------------------------------ material
/** Como el estándar de three, con el reflejo del agua (2 % de frente) en vez del de un plástico. */
class MarMaterial extends THREE.MeshStandardNodeMaterial {
  static get type() { return 'MarMaterial'; }
  constructor(rasante = 1) { super(); this.rasante = rasante; this.userData.envProbes = false; } // cuánto refleja de lado; refleja el cielo, y lo cercano se lo dan los reflejos en pantalla
  setupSpecular() {
    specularColor.assign(vec3(0.02));
    specularColorBlended.assign(vec3(0.02));
    specularF90.assign(this.rasante);
  }
}

// mar abierto: longitudes de 30 a 1,4 m alrededor de la dirección de llegada (−x), repartidas por el ángulo áureo
const abierto = (n) => Array.from({ length: n }, (_, i) => {
  const u = n > 1 ? i / (n - 1) : 0, L = 30 * (1.4 / 30) ** u, k = (2 * Math.PI) / L;
  const a = Math.PI + (((i * 0.618034 + 0.27) % 1) * 2 - 1) * (0.5 + 0.75 * u);
  const b = a + 1.25 + 0.5 * seno(i * 2.4), kc = k * (0.16 + 0.07 * seno(i * 5.3));
  return { k, w: raiz(G * k), x: Math.cos(a), z: Math.sin(a), cx: Math.cos(b) * kc, cz: Math.sin(b) * kc, s: 0.021 + 0.012 * u, f: (i * 2.713) % 6.28 };
});
// rizos: [metros por tesela, giro, velocidad (m/s), pendiente]
const RIZOS = [[7.9, 2.86, 1.05, 0.07], [2.83, 3.62, 0.66, 0.066], [4.7, 2.2, 0.85, 0.056], [1.07, 3.05, 0.4, 0.055]];

/** Cuántas olas y capas de rizos en Baja, Media y Alta: es casi todo lo que cuesta el mar. */
export const DETALLE = { olas: [5, 8, 11], rizos: [2, 3, 4] };

/** Forma de la lámina: la usan el vértice y el píxel, en el mar y en la arena mojada. */
function forma(mar, pelicula = false) {
  const t = mar.u.t, R = mar.rejilla;
  /** Las olas que llegan en s metros mar adentro y z a lo largo de la playa: altura, cuánto ha roto, y dónde estamos respecto a la cresta. */
  const ola = (s, z, hondo) => {
    const g = t.add(tarda(SL, s)).add(retraso(SL, z)).div(T).toVar(), n = floor(g), q = g.sub(n).toVar();
    const a = brio(SL, n, z).toVar();
    const empina = smoothstep(10, 3.5, s).toVar(), qc = mix(float(0.5), float(QC), empina).toVar();
    const H = a.mul(exp(pow2(s.sub(5.5).div(3.4)).negate()).mul(0.12).add(0.17)).mul(smoothstep(30, 12, s)).toVar();
    const cabe = max(hondo, 0).mul(0.36).add(0.012).toVar(); // más alta que esto, rompe
    const roto = smoothstep(0.8, 1.25, H.div(cabe)).toVar();
    const lado = q.lessThan(qc).select(q.div(qc), float(1).sub(q).div(float(1).sub(qc))).toVar();
    const f = pow(lado.mul(lado).mul(float(3).sub(lado.mul(2))), mix(float(1), float(2.3), empina));
    // el valle, con la altura media de las olas: si fuera la de cada una, al pasar de ola a ola habría un escalón
    const media = H.div(a).mul(0.64);
    return { y: min(H, cabe).mul(f).sub(min(media, cabe).mul(0.33)).toVar(), roto, a, pas: q.sub(qc).toVar(), n, H };
  };
  /** La lengua de agua en la arena: cuánto ha subido, su reloj y cuándo mojó por última vez cada punto. */
  const lengua = (z) => {
    const g = t.add(retraso(SL, z)).div(T).sub(QC).toVar(), n = floor(g).toVar(), tau = g.sub(n).mul(T).toVar();
    const dientes = (k) => sin(z.mul(1.27).add(k.mul(5.1))).mul(0.17).add(sin(z.mul(3.3).add(k.mul(2.3))).mul(0.09)).add(sin(z.mul(0.53).add(k.mul(1.7))).mul(0.2));
    const Rn = alcance(SL, brio(SL, n, z)).toVar(), Ra = alcance(SL, brio(SL, n.sub(1), z)).toVar();
    const v = tau.sub(SUBE).div(tau.lessThan(SUBE).select(float(SUBE), float(BAJA)));
    const va = float(1).sub(v.mul(v));
    const f = tau.lessThan(SUBE).select(Rn.add(0.7).mul(va).sub(0.7), max(Rn.mul(va), -0.7)).add(dientes(n).mul(smoothstep(0, SUBE, tau)).mul(smoothstep(T, SUBE + 1, tau))).toVar();
    return { f, tau, n, Rn: Rn.add(dientes(n)).toVar(), Ra: Ra.add(dientes(n.sub(1))).toVar() };
  };
  /** Altura de la lámina en (s, z). playa: 1 arena, 0 roca (ahí el agua solo sube y baja). */
  const altura = (s, z, lecho, playa, L) => {
    const o = ola(s, z, lecho.negate());
    const x = s.add(L.f).add(playa.oneMinus().mul(3)).toVar(); // junto a la roca no se retira
    const grosor = float(1).sub(exp(max(x, 0).mul(-1.2))).mul(0.045).add(exp(pow2(x.sub(0.45).mul(2.6)).negate()).mul(0.01).mul(smoothstep(SUBE, 0.3, L.tau)));
    const orla = lecho.add(pelicula ? 0.06 : mix(float(-0.012), grosor.add(0.004), step(0, x)));
    const tope = lecho.add(0.006).add(max(x, 0).mul(0.11)); // y en el frente, una cuña: sin escalón, que daba sombra
    return { y: mix(o.y.mul(0.8), min(max(o.y, orla), tope), playa.mul(smoothstep(2.6, 0.9, s))), o, x };
  };
  const esPlaya = (g) => smoothstep(0.4, 2.6, g.z.sub(abs(g.y)));
  const posicion = Fn((_, builder) => {
    const p = positionGeometry.toVar(), y = float(0).toVar();
    const g = R.nodo(p.xz).toVar();
    If(g.y.lessThan(32), () => { y.assign(altura(g.y, p.z, g.x, esPlaya(g), lengua(p.z)).y); });
    const q = vec3(p.x, y.add(mar.cota), p.z).toVar();
    if (builder.needsPreviousData?.()) positionPrevious.assign(q); // sube y baja tan poco que al suavizado le basta con la cámara
    return q;
  });
  return { ola, lengua, altura, esPlaya, posicion };
}
/** Gana a lo que tenga detrás por unos centímetros: `n` píxeles de pendiente. */
const arrima = (m, n) => { m.polygonOffset = true; m.polygonOffsetFactor = -n; m.polygonOffsetUnits = 0; };
const lee = (tex, uv, dx, dy) => texture(tex, uv).grad(dx, dy);

/** Arena recién mojada: oscurece lo que hay debajo y le pone un brillo de espejo que se va secando. No escribe profundidad. */
function materialOrilla(mar) {
  const { u, rejilla: R, detalle, rizos } = mar, m = new MarMaterial(0.42), { lengua, esPlaya, posicion } = forma(mar, true); // la arena mojada es áspera: de lado no llega a espejo
  m.name = 'mar.orilla';
  m.depthWrite = false;
  m.sinContacto = true;
  arrima(m, 14);
  m.positionNode = posicion();
  const mN = property('vec3', 'orN'), mPel = property('float', 'orPel'), mLuz = property('vec3', 'orLuz'), mFondo = property('vec3', 'orFondo');
  m.colorNode = Fn(() => {
    const px = dFdx(positionWorld.xz).toVar(), py = dFdy(positionWorld.xz).toVar();
    // como una calca: se pinta sobre la arena que ya está dibujada, esté unos centímetros por encima o por debajo de la rejilla
    const Q = cameraWorldMatrix.mul(vec4(getViewPosition(screenUV, mar.hondura.sample(screenUV).r, cameraProjectionMatrixInverse), 1)).xyz.toVar(), p = Q.xz;
    const g = R.nodo(p).toVar(), L = lengua(p.y);
    const a = lee(detalle, p.div(1.7), px.div(1.7), py.div(1.7)).toVar(), b = lee(detalle, p.div(6.3).add(0.4), px.div(6.3), py.div(6.3)).a;
    const s = g.y.add(a.a.sub(0.5).mul(0.22)).add(b.sub(0.5).mul(0.5)).toVar(); // el agua no se va igual de todas partes
    const capa = (Rm, edad0) => { // mojado por esa ola: borde suave donde se quedó y secándose desde que se fue
      const r = s.negate().div(max(Rm, 0.05)).toVar(), edad = max(edad0.sub(float(SUBE).add(sqrt(max(float(1).sub(r), 0)).mul(BAJA))), 0);
      return smoothstep(1.04, 0.74, r).mul(exp(edad.mul(-0.27)));
    };
    const sola = smoothstep(SUBE * 0.6, SUBE, L.tau); // la ola de ahora moja cuando ya ha llegado arriba
    const pel = max(capa(L.Rn, L.tau).mul(sola), capa(L.Ra, L.tau.add(T))).mul(esPlaya(g)).mul(smoothstep(0.24, 0.13, abs(Q.y.sub(g.x)))).toVar(); // lo que asoma más (botas, trastos) no es arena
    pel.lessThan(0.012).discard();
    step(0.02, g.y.add(L.f).add(esPlaya(g).oneMinus().mul(3))).greaterThan(0.5).discard(); // ahí está el agua
    const e = 0.8, n = vec2(R.nodo(p.add(vec2(e, 0))).x.sub(g.x), R.nodo(p.add(vec2(0, e))).x.sub(g.x)).div(e);
    const r = lee(rizos, p.div(1.9), px.div(1.9), py.div(1.9)).xy.mul(mix(float(0.05), float(0.012), pel));
    mN.assign(normalize(vec3(n.x.negate().add(r.x), 1, n.y.negate().add(r.y))));
    const V = normalize(cameraPosition.sub(positionWorld)), F = pow(float(1).sub(dot(mN, V).clamp(0.01, 1)), 5).mul(0.4).add(0.02);
    mFondo.assign(mar.imagen.sample(screenUV).rgb);
    mLuz.assign(mFondo.mul(mix(vec3(1), u.moja, smoothstep(0, 0.45, pel))).mul(float(1).sub(F.mul(pel))));
    mPel.assign(pel);
    return vec4(0, 0, 0, 1);
  })();
  m.metalnessNode = float(0);
  m.roughnessNode = mix(float(0.55), float(0.19), smoothstep(0.05, 0.8, mPel));
  m.normalNode = transformNormalToView(mN);
  m.emissiveNode = mLuz;
  m.outputNode = vec4(mix(mFondo, output.rgb, smoothstep(0, 0.12, mPel)), 1);
  return m;
}

function material(mar, sky, S) {
  const { u, rejilla: R, rizos, detalle, nivel, olas: OLAS } = mar, { lengua, altura, esPlaya, posicion } = forma(mar);
  const m = new MarMaterial();
  m.name = 'mar';
  m.sinContacto = true; // la lámina escribe profundidad y se haría sombra a sí misma en el filo (ContactShadows.js)
  const t = u.t;
  m.positionNode = posicion();

  // ---------------------------------------------------------------- color
  const mN = property('vec3', 'marN'), mRug = property('float', 'marRug'), mLuz = property('vec3', 'marLuz'), mVer = property('float', 'marVer'), mFondo = property('vec3', 'marFondo'), mAO = property('float', 'marAO');
  const P = positionWorld, p = P.xz;

  m.colorNode = Fn(() => {
    const haciaP = P.sub(cameraPosition).toVar(), lejos = length(haciaP).toVar(), I = haciaP.div(lejos).toVar(), V = I.negate().toVar();
    const px = dFdx(p).toVar(), py = dFdy(p).toVar();
    const g = R.nodo(p).toVar(), s = g.y.toVar(), playa = esPlaya(g).toVar();
    const L = lengua(p.y);
    // a dónde mira la playa: hacia dónde crece la distancia a la orilla
    const pend = vec2(0).toVar(), sube = float(0).toVar(), roto = float(0).toVar(), pas = float(1).toVar(), brioO = float(0).toVar(), cresta = float(0).toVar(), nOla = float(0).toVar(), xL = float(9).toVar();
    If(s.lessThan(30).and(lejos.lessThan(260)), () => {
      const e = 0.7;
      const gx = R.nodo(p.add(vec2(e, 0))).toVar(), gz = R.nodo(p.add(vec2(0, e))).toVar();
      const ds = vec2(gx.y.sub(s), gz.y.sub(s)).div(e), db = vec2(gx.x.sub(g.x), gz.x.sub(g.x)).div(e);
      const A = altura(s, p.y, g.x, playa, L), paso = 0.06;
      const y2 = altura(s.add(paso), p.y, g.x.add(dot(db, normalize(ds.add(1e-5))).mul(paso)), playa, L).y;
      pend.assign(ds.mul(y2.sub(A.y).div(paso).clamp(-0.9, 0.9)).mul(smoothstep(260, 140, lejos)));
      sube.assign(A.y); roto.assign(A.o.roto); pas.assign(A.o.pas); brioO.assign(A.o.a); cresta.assign(max(A.o.y, 0)); nOla.assign(A.o.n); xL.assign(A.x);
    });
    step(xL, 0).mul(step(s, 1.2)).greaterThan(0.5).discard(); // de aquí arriba, la arena

    // ------------------------------------------------ pendiente: mar abierto, rizos y anillos
    const resto = float(0.0017).toVar(); // pendiente al cuadrado que no cabe en el píxel; de salida, la de los rizos de menos de 2 cm
    const fuera = smoothstep(1.5, 18, s).toVar();
    const ruido = lee(detalle, p.div(97).add(t.mul(0.004)), px.div(97), py.div(97)).a.toVar();
    const racha = lee(detalle, p.div(vec2(311, 173)).add(vec2(t.mul(-0.006), 0.3)), px.div(173), py.div(173)).a.mul(1.1).add(ruido.mul(0.7)).add(0.12).toVar(); // rachas: zonas más rizadas que otras
    const medio = lee(detalle, p.div(13.7).add(vec2(0.13, t.mul(0.006))), px.div(13.7), py.div(13.7)).a.toVar();
    const q = p.add(vec2(ruido, ruido.oneMinus()).mul(2.4)).add(vec2(medio, medio.oneMinus()).mul(0.7)).toVar(), gA = vec2(0).toVar();
    for (const o of OLAS) {
      const pie = abs(px.x.mul(o.x).add(px.y.mul(o.z))).add(abs(py.x.mul(o.x).add(py.y.mul(o.z)))).mul(o.k);
      const corta = sin(q.x.mul(o.cx).add(q.y.mul(o.cz)).add(o.f * 3.1)).mul(0.5).add(0.72); // crestas cortas: cada una aparece, crece y se acaba
      const w = exp(pie.mul(pie).mul(-0.22)).mul(corta).toVar(), f = q.x.mul(o.x * o.k).add(q.y.mul(o.z * o.k)).sub(t.mul(o.w)).add(o.f).toVar();
      gA.addAssign(vec2(o.x, o.z).mul(cos(f).mul(exp(sin(f).sub(1))).mul(w).mul(o.s * 1.75)));
      resto.addAssign(max(float(0.8).sub(w.mul(w)), 0).mul(o.s * o.s * 0.6));
    }
    gA.mulAssign(fuera); resto.assign(resto.sub(0.0017).mul(fuera).add(0.0017));
    const gR = vec2(0).toVar(), calma = mix(float(0.42), float(1), smoothstep(0.1, 7, s)).mul(racha).toVar();
    RIZOS.slice(0, DETALLE.rizos[nivel]).forEach(([d, a, v, k]) => {
      const c = Math.cos(a) / d, e = Math.sin(a) / d, gira = (w) => vec2(w.x.mul(c).add(w.y.mul(e)), w.y.mul(c).sub(w.x.mul(e)));
      const r = lee(rizos, gira(p.add(pend.mul(0.2))).sub(vec2(t.mul(v / d), ruido.mul(0.05))), gira(px), gira(py)).toVar();
      const A0 = calma.mul(k), cerca = smoothstep(d * 30, d * 9, lejos).toVar(), A = A0.mul(cerca); // antes de que se note que la tesela se repite, se apaga
      gR.addAssign(vec2(r.x.mul(c).sub(r.y.mul(e)), r.x.mul(e).add(r.y.mul(c))).mul(d).mul(A));
      resto.addAssign(r.z.sub(dot(r.xy, r.xy).mul(cerca).mul(cerca)).max(0).mul(A0.mul(A0)));
    });
    const gO = vec2(0).toVar(), espumaO = float(0).toVar();
    If(u.nOndas.greaterThan(0).and(lejos.lessThan(70)), () => {
      Loop({ start: int(0), end: int(u.nOndas), type: 'int' }, ({ i }) => {
        const o = u.ondas.element(i), d = p.sub(o.xy).toVar(), edad = t.sub(o.z), r = length(d).add(1e-3).toVar(), c = r.sub(edad.mul(0.85)).toVar(), w = edad.mul(0.16).add(0.14);
        const fz = exp(pow2(c.div(w)).negate()).mul(exp(edad.mul(-1.15))).mul(o.w).mul(smoothstep(0, 0.1, edad));
        gO.addAssign(d.div(r).mul(cos(c.mul(24)).mul(fz).mul(0.3)));
        espumaO.addAssign(smoothstep(edad.mul(0.3).add(0.16), 0, r).mul(exp(edad.mul(-1.7))).mul(o.w));
      });
    });
    const g2 = pend.add(gA).add(gR).add(gO).toVar();

    // ------------------------------------------------ espuma
    const esp = float(0).toVar(), burbuja = float(1).toVar(), turbia = float(0).toVar();
    const fina = lee(detalle, p.div(0.83).add(vec2(0.37, t.mul(0.013))), px.div(0.83), py.div(0.83)).toVar();
    const roca = g.z.add(fina.a.sub(0.5).mul(0.35)).toVar();
    If(s.lessThan(14).or(roca.lessThan(4)).and(lejos.lessThan(900)), () => {
      const zs = vec2(p.y, s.sub(pas.mul(1.4))).toVar(); // el encaje va con la ola
      const gz = vec2(px.y, px.x), gw = vec2(py.y, py.x);
      const enc = lee(detalle, zs.div(vec2(3.1, 2.3)).add(ruido.mul(0.3)), gz.div(2.6), gw.div(2.6)).toVar();
      const trama = enc.r.mul(0.62).add(fina.r.mul(0.38)).toVar();
      const rasga = enc.a.sub(0.5).mul(0.9).add(medio.sub(0.5).mul(1.9)).toVar();
      // rompiente: borde delantero limpio, cola que se deshilacha
      const delante = smoothstep(-0.13, -0.045, pas.add(rasga.mul(0.02))), cola = exp(max(pas, 0).mul(-9)), larga = exp(max(pas, 0).mul(-2.6));
      const fuerza = roto.mul(smoothstep(0.36, 0.72, brioO.add(rasga.mul(0.2)))).mul(smoothstep(0.1, 0.9, s)).mul(playa.mul(0.75).add(0.25));
      const c1 = fuerza.mul(delante).mul(max(cola.mul(1.02), larga.mul(0.5)));
      // lo que va quedando en la zona de rompiente entre ola y ola
      const c2 = smoothstep(6.5, 2, s).mul(smoothstep(-0.2, 0.8, s)).mul(0.2).mul(playa).mul(float(0.7).add(rasga.mul(0.5)));
      // lengua: hilo blanco en el borde y encaje detrás mientras sube
      const sub = smoothstep(SUBE * 1.5, 0.2, L.tau);
      const c3 = playa.mul(step(0, xL)).mul(smoothstep(2.4, 0.8, s)).mul(exp(xL.mul(-9)).mul(0.9).add(exp(xL.mul(-0.95)).mul(sub.mul(0.6).add(0.1))));
      // roca: respira con las olas
      const late = sin(t.mul((2 * Math.PI) / T).add(retraso(SL, p.y).mul(1.43)).add(p.x.mul(0.35)).add(ruido.mul(9))).mul(0.5).add(0.5).toVar();
      const ancho = float(0.14).add(late.mul(0.55)).mul(enc.a.mul(1.2).add(0.2)).toVar();
      const c4 = smoothstep(ancho, ancho.mul(0.2), roca).mul(0.8).add(smoothstep(2.4, 0.2, roca).mul(late.mul(0.3).add(0.1))).mul(step(s, 40));
      const cub = max(max(c1, c2), max(c3, c4)).add(espumaO.mul(0.55)).clamp(0, 1).toVar();
      const nitida = smoothstep(0.35, 0.02, length(px).add(length(py)).mul(0.5)).mul(0.24).add(0.05); // lejos, la trama se funde en su media
      esp.assign(smoothstep(float(1).sub(cub).sub(nitida.mul(0.3)), float(1).sub(cub).add(float(0.36).sub(nitida)), trama.mul(0.9).add(0.05)).mul(smoothstep(0.05, 0.3, cub)).mul(mix(float(0.74), float(1), cub)));
      burbuja.assign(fina.g.mul(0.42).add(enc.r.mul(0.3)).add(enc.a.mul(0.5)).add(0.25).min(1.1));
      turbia.assign(playa.mul(smoothstep(5.5, 0.6, s)).mul(roto.mul(0.55).add(0.3)));
    });

    // ------------------------------------------------ normal
    const N = normalize(vec3(g2.x.negate(), 1, g2.y.negate())).toVar();
    const sig = sqrt(resto).toVar();
    // de lado se ven las caras que miran hacia aquí, no las que se esconden detrás de la ola: sin esto el mar lejano refleja solo el horizonte
    N.assign(normalize(N.add(vec3(V.x, 0, V.z).mul(sig.mul(0.62).mul(smoothstep(0.3, 0.02, V.y))))));
    const Rf = reflect(I, N).toVar();
    If(Rf.y.lessThan(0.015), () => { Rf.y.assign(Rf.y.negate().mul(0.35).add(0.03)); N.assign(normalize(normalize(Rf).add(V))); });
    const nv = dot(N, V).clamp(0.01, 1).toVar();
    const F = pow(float(1).sub(nv), exp(sig.mul(-2.69)).mul(5)).mul(0.98).div(pow(sig, 1.5).mul(22.7).add(1)).add(0.02).toVar();

    // ------------------------------------------------ lo que hay debajo
    const ojo = cameraProjectionMatrixInverse;
    const detras = (uv) => cameraWorldMatrix.mul(vec4(getViewPosition(uv, mar.hondura.sample(uv).r, ojo), 1)).xyz;
    const Q0 = detras(screenUV).toVar();
    // junto a la orilla el agua tiene milímetros y la arena dibujada no va clavada a la rejilla: se descuenta la diferencia
    const desvio = float(0).toVar();
    If(s.lessThan(4).and(lejos.lessThan(260)), () => { const e = Q0.y.sub(R.nodo(Q0.xz).x).toVar(); desvio.assign(e.mul(smoothstep(0.24, 0.13, abs(e))).mul(playa).mul(smoothstep(4, 2.5, s))); });
    const th0 = P.y.sub(Q0.y).add(desvio).toVar(), hay0 = step(length(Q0.sub(cameraPosition)), cameraFar.mul(0.9));
    const D0 = max(P.y.sub(g.x), 0.02).toVar();
    // para torcer el fondo, la lámina sin el rizo más fino: con él, la arena de los pies parecía mármol
    const g3 = pend.add(gA).add(gR.mul(0.5)).add(gO.mul(0.35)), Rt = refract(I, normalize(vec3(g3.x.negate(), 1, g3.y.negate())), float(1 / 1.334)).toVar(), baja = max(Rt.y.negate(), 0.3).toVar();
    const hondo = mix(D0, clampN(th0, 0, 6), hay0).toVar();
    // el rayo refractado corta el fondo en Hp: ese punto ya está dibujado en otro sitio de la pantalla
    const Hp = P.add(Rt.mul(hondo.div(baja))).toVar();
    const th = max(th0, 0).toVar(), Q = Q0.toVar(), real = float(0).toVar(), escena = vec3(0).toVar();
    If(D0.lessThan(2.6).or(hay0.greaterThan(0.5).and(th0.lessThan(2.6))), () => { // más hondo no se llega a ver
      const uvH = getScreenPosition(cameraViewMatrix.mul(vec4(Hp, 1)).xyz, cameraProjectionMatrix).toVar();
      const dentro = smoothstep(0, 0.09, min(min(uvH.x, uvH.x.oneMinus()), min(uvH.y, uvH.y.oneMinus()))).mul(smoothstep(0.004, 0.06, th0));
      uvH.assign(mix(screenUV, uvH.clamp(0, 1), dentro));
      const Q1 = detras(uvH).toVar(), th1 = P.y.sub(Q1.y).add(desvio).toVar();
      const vale = step(0.004, th1).mul(step(lejos.add(0.015), length(Q1.sub(cameraPosition)))).toVar(); // si ahí hay algo por delante del agua, el camino recto
      uvH.assign(mix(screenUV, uvH, vale));
      th.assign(max(mix(th0, th1, vale), 0)); Q.assign(mix(Q0, Q1, vale));
      const hay = step(length(Q.sub(cameraPosition)), cameraFar.mul(0.9));
      escena.assign(mar.imagen.sample(uvH).level(0).rgb);
      // ¿se ve la geometría o el lecho calculado? Donde acaba la malla del fondo, lo segundo
      const [x0, z0, x1, z1] = mar.mallaLecho;
      const enMalla = smoothstep(0, 9, min(min(Q.x.sub(x0), float(x1).sub(Q.x)), min(Q.z.sub(z0), float(z1).sub(Q.z))));
      real.assign(hay.mul(max(smoothstep(2.3, 1.5, th).mul(enMalla), smoothstep(0.9, 0.35, th))));
    });
    const gL = R.nodo(Hp.xz).toVar(), lecho = max(P.y.sub(gL.x), 0.05).toVar();
    const D = mix(lecho, th, real).toVar();
    // luz que baja y vuelve
    const camino = D.div(baja).add(D.mul(1.2)).toVar();
    const Tr = exp(u.absorbe.mul(camino).negate()).toVar();
    // lecho calculado: arena clara, ondulada, y praderas de borde nítido
    const borde = gL.w.add(ruido.sub(0.5).mul(0.2)).add(medio.sub(0.5).mul(0.45)).add(fina.a.sub(0.5).mul(smoothstep(0.5, 0.05, length(px))).mul(0.2));
    const vago = smoothstep(0.04, 0.6, length(px)).mul(0.34).toVar(); // de lejos no quedan ondas que rompan el borde y se veían las casillas de la rejilla, en línea recta
    const prad = smoothstep(vago.negate().sub(0.03), vago.add(0.05), borde).mul(smoothstep(2.2, 4, lecho)).toVar();
    const arena = u.arena.mul(ruido.mul(0.35).add(0.82));
    const suelo2 = mix(arena, u.pradera, prad);

    // ------------------------------------------------ cáusticas sobre lo que se ve de verdad
    const red = float(1).toVar();
    if (nivel > 0) {
      const c = Q.xz.sub(u.solBaja.mul(th)).toVar(), dc = smoothstep(26, 9, lejos).mul(smoothstep(0.02, 0.22, th)).mul(smoothstep(2.6, 0.9, th)).mul(real).toVar();
      If(dc.greaterThan(0.01), () => {
        const a = lee(detalle, c.div(1.9).add(vec2(t.mul(0.021), t.mul(0.034))).add(gR.mul(0.1)), px.div(1.1).add(vec2(0.006, 0)), py.div(1.1).add(vec2(0, 0.006))).b.mul(4);
        const b = lee(detalle, vec2(c.y, c.x.negate()).div(2.35).add(vec2(t.mul(0.03), t.mul(-0.018))), px.div(1.3).add(vec2(0.006, 0)), py.div(1.3).add(vec2(0, 0.006))).b.mul(4);
        const alSol = smoothstep(0.1, 0.42, escena.dot(vec3(0.3, 0.6, 0.1)).div(S)).mul(0.85).add(0.15);
        red.assign(mix(float(1), min(a, b).mul(0.95).add(a.add(b).mul(0.17)).add(0.4).min(2.6), dc.mul(0.72).mul(alSol)));
      });
    }

    // ------------------------------------------------ reparto
    const arriba = float(1).sub(F).mul(float(1).sub(esp)).toVar();
    const limpia = exp(turbia.mul(th).mul(-2)).toVar(), Ta = Tr.mul(limpia).toVar();
    const difuso = u.cuerpo.mul(float(1).sub(Tr)).add(u.revuelta.mul(Tr).mul(float(1).sub(limpia))).add(suelo2.mul(Ta).mul(float(1).sub(real))).mul(u.brillo).mul(arriba).toVar();
    difuso.addAssign(vec3(0.62, 0.65, 0.66).mul(esp).mul(burbuja));
    const moja = mix(vec3(1), u.moja, smoothstep(0.12, 0.3, Q.y)); // la arena que solo está mojada cuando sube la ola
    mLuz.assign(escena.mul(Ta).mul(red).mul(moja).mul(real).mul(arriba));
    // a contraluz la ola deja pasar el sol por la cresta
    const alSol = pow(max(dot(I, u.sol).mul(0.5).add(0.5), 0), 4);
    mLuz.addAssign(u.verde.mul(alSol).mul(smoothstep(0.015, 0.16, cresta)).mul(smoothstep(0.25, -0.15, pas)).mul(arriba).mul(S));
    mN.assign(N);
    mRug.assign(mix(sqrt(sqrt(resto.mul(2).add(0.0016))), float(0.75), esp));
    mAO.assign(smoothstep(0.35, 0.02, th).mul(0.22)); // siempre por debajo de 0,26: así reconoce el agua ContactShadows.js
    mVer.assign(smoothstep(0, 0.012, th0).mul(smoothstep(0, 0.07, xL))); // en el filo, donde el agua no tiene grueso, no se ve
    If(mVer.lessThan(1), () => { mFondo.assign(mar.imagen.sample(screenUV).level(0).rgb); });
    return vec4(difuso, 1);
  })();
  m.metalnessNode = float(0);
  m.roughnessNode = mRug;
  m.normalNode = transformNormalToView(mN);
  m.emissiveNode = mLuz;
  m.aoPantalla = mAO; // Pipeline.js: cuánta oclusión de pantalla admite (el agua honda, nada)

  // el horizonte: entre 700 m y 3,6 km el agua toma el color del mar que trae pintado el cielo, y la línea queda sin costura
  m.outputNode = Fn(() => {
    const c = mix(mFondo, output.rgb, mVer).toVar();
    const d = P.sub(cameraPosition).toVar(), r = length(d.xz).toVar();
    If(r.greaterThan(u.funde.x), () => {
      const dir = normalize(vec3(max(d.x, abs(d.z).mul(0.27)), r.mul(-0.006), d.z)); // a los lados el cielo trae costa pintada: ahí, el mar de al lado
      c.assign(mix(c, sky.lejos(dir), smoothstep(u.funde.x, u.funde.y, r)));
    });
    return vec4(c, 1);
  })();
  return m;
}
const clampN = (x, a, b) => x.clamp(a, b);

// ------------------------------------------------------------------------------------------------ lo que usa el resto del juego
export class Mar {
  constructor(engine, datos, sky, { play, escala = 1 } = {}) {
    this.engine = engine;
    this.cota = datos.cota ?? 0;
    this.andar = datos.andar ?? [[0.1, 0.8], [0.45, 0.6]];
    this.mallaLecho = datos.malla ?? [-1e5, -1e5, 1e5, 1e5];
    this.rejilla = new Rejilla(datos.rejilla);
    this.costa = datos.costa;
    this.play = play;
    this.escala = escala;
    this.t = 100;
    this.anillos = [];
    this.sky = sky;
    const q = sky.sunDir, c = new THREE.Color();
    const col = (hex, k = 1) => { c.set(hex); return new THREE.Vector3(c.r * k, c.g * k, c.b * k); };
    this.u = {
      t: comun(this.t),
      absorbe: comun(new THREE.Vector3(0.34, 0.06, 0.062)), // por metro
      cuerpo: comun(col('#2A6F92', 0.8)), // la luz que devuelve el agua honda
      revuelta: comun(col('#a99f7c', 0.62)), // con arena en suspensión, en la rompiente
      arena: comun(col('#c9b48f', 0.72)),
      moja: comun(new THREE.Vector3(0.62, 0.575, 0.53)), // lo que se oscurece la arena al mojarse
      pradera: comun(col('#2B4A4C', 0.55)),
      brillo: comun(0.8),
      verde: comun(new THREE.Vector3(0.1, 0.42, 0.34)),
      sol: comun(q.clone()),
      solBaja: comun(new THREE.Vector2(q.x, q.z).multiplyScalar(-1 / 1.334 / Math.max(0.3, Math.sqrt(1 - (q.x * q.x + q.z * q.z) / 1.78)))), // por dónde baja el sol dentro del agua, por metro
      funde: comun(new THREE.Vector2(700, 3600)),
      ondas: uniformArray(Array.from({ length: NO }, () => new THREE.Vector4(0, 0, -99, 0))),
      nOndas: uniform(0, 'int'),
    };
    // lo ya dibujado y su profundidad. Un solo nodo de cada y todos leen de él con sample(): con uno por lectura, three copia la pantalla cada vez
    const f = new THREE.FramebufferTexture();
    f.minFilter = f.magFilter = THREE.LinearFilter;
    this.imagen = viewportTexture(screenUV, null, f);
    this.hondura = viewportDepthTexture(screenUV, null, new THREE.DepthTexture(1, 1));
    this.detalle = texDetalle(512);
    this.rizos = texRizos(256);
    this.monta(engine.preset);
  }

  monta(preset) {
    const nivel = preset.ssr || preset.contact ? 2 : preset.traa ? 1 : 0;
    if (this.mesh && nivel === this.nivel) return;
    const padre = this.mesh?.parent;
    this.sueltaMalla();
    this.nivel = nivel;
    this.olas = abierto(DETALLE.olas[nivel]);
    const grupo = (this.mesh = new THREE.Group());
    grupo.name = 'mar';
    const pon = (nombre, g, m, orden) => {
      const o = new THREE.Mesh(g, m);
      o.name = nombre;
      o.renderOrder = orden;
      o.castShadow = o.frustumCulled = o.matrixAutoUpdate = false;
      o.receiveShadow = true;
      o.userData.noCollide = true;
      grupo.add(o);
    };
    // detrás de todo lo opaco y antes que el cielo; la arena mojada, después del agua, que no la tape con la copia que hizo antes
    const todo = malla(this.costa, this.play, nivel), agua = material(this, this.sky, this.escala), lengua = new MarMaterial();
    // la lengua que sube por la arena no escribe profundidad: un escalón de un centímetro daba una raya de sombra por delante
    for (const k of ['positionNode', 'colorNode', 'metalnessNode', 'roughnessNode', 'normalNode', 'emissiveNode', 'outputNode', 'aoPantalla', 'sinContacto']) lengua[k] = agua[k];
    lengua.name = 'mar';
    lengua.depthWrite = false;
    arrima(lengua, 8);
    const [lejos, cerca] = this.parte(todo);
    pon('mar', lejos, agua, 9000);
    pon('mar.lengua', cerca, lengua, 9000.5);
    pon('mar.orilla', malla(this.costa, this.play, nivel, true), materialOrilla(this), 9001);
    padre?.add(grupo);
  }

  /** La malla en dos, con los mismos vértices: la que tiene siempre agua encima y la franja que la ola cubre y descubre. */
  parte(g) {
    const p = g.attributes.position.array, ix = g.index.array, a = [], b = [], seca = new Uint8Array(p.length / 3);
    for (let i = 0; i < seca.length; i++) seca[i] = this.rejilla.lee('orilla', p[3 * i], p[3 * i + 2]) < 0.5 ? 1 : 0;
    for (let i = 0; i < ix.length; i += 3) (seca[ix[i]] || seca[ix[i + 1]] || seca[ix[i + 2]] ? b : a).push(ix[i], ix[i + 1], ix[i + 2]);
    return [a, b].map((l) => { const o = g.clone(); o.setIndex(l); return o; });
  }

  sueltaMalla() {
    if (!this.mesh) return;
    this.mesh.removeFromParent();
    for (const o of this.mesh.children) { o.geometry.dispose(); o.material.dispose(); }
    this.mesh = null;
  }

  /** Metros de agua por encima de un punto (0 = está fuera). */
  hondo(x, y, z) { return y < this.cota && this.rejilla.lee('orilla', x, z) > -0.5 ? this.cota - y : 0; }

  /** Parte de la velocidad que queda al andar con esa agua por encima de los pies. */
  freno(h) {
    let k = 1;
    for (const [d, v] of this.andar) if (h > d) k = v;
    return k;
  }

  /** ¿Pisa mojado? 2 dentro del agua, 1 en la lengua de la ola, 0 seco. y: los pies. */
  moja(x, y, z) {
    if (y < this.cota - 0.02) return 2;
    if (y > this.cota + 0.9) return 0;
    const s = this.rejilla.lee('orilla', x, z);
    return s > -6 && this.rejilla.lee('roca', x, z) > 2 && s > -frente(z, this.t) ? 1 : 0;
  }

  /** Dónde corta la lámina el tramo que sale de `o` en la dirección `d` (unitaria) antes de `max` metros: distancia o −1. Solo de fuera adentro. */
  corta(o, d, max) {
    if (d.y >= -1e-4 || o.y <= this.cota) return -1;
    const r = (this.cota - o.y) / d.y;
    return r < max && this.rejilla.lee('orilla', o.x + d.x * r, o.z + d.z * r) > 0 ? r : -1;
  }

  /** Para el sonido: qué ola rompe en z dentro de `antes` segundos (n cambia en ese momento) y con cuánta fuerza (0,2…1,1). */
  rompe(z, antes = 0) {
    const n = suelo((this.t + antes + retraso(JS, z)) / T - QC);
    return { n, fuerza: brio(JS, n, z) };
  }

  /** x de la línea de agua en z. */
  costaEn(z) {
    const c = this.costa;
    let i = 1;
    while (i < c.length - 1 && c[i][0] < z) i++;
    const [z0, x0] = c[i - 1], [z1, x1] = c[i];
    return x0 + (x1 - x0) * menor(1, mayor(0, (z - z0) / (z1 - z0)));
  }

  /** Un anillo en el agua (pasos, balas, casquillos). fuerza 1 = un paso con el agua por la rodilla. */
  onda(x, z, fuerza = 1) {
    const a = this.anillos;
    if (a.length >= NO) a.shift();
    a.push([x, z, this.t, fuerza]);
    this.sucio = true;
  }

  update(dt) {
    this.t += dt;
    if (this.t > 20000) this.t -= 20000; // que los senos no pierdan precisión
    this.u.t.value = this.t;
    const a = this.anillos;
    while (a.length && (this.t - a[0][2] > 4 || this.t < a[0][2])) { a.shift(); this.sucio = true; }
    if (!this.sucio) return;
    this.sucio = false;
    a.forEach((o, i) => this.u.ondas.array[i].set(...o));
    this.u.nOndas.value = a.length;
  }

  dispose() {
    this.sueltaMalla();
    this.rejilla.tex.dispose();
    this.detalle.dispose();
    this.rizos.dispose();
    this.imagen.dispose();
    this.hondura.dispose();
  }
}

export const creaMar = (engine, datos, sky, op) => new Mar(engine, datos, sky, op);
