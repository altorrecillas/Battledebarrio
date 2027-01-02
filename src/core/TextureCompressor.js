// Compresión de texturas en la propia gráfica al cargarlas.
//
// Las imágenes viajan en WebP o JPEG y sin esto se quedan en la gráfica a 4 bytes por texel (una de 2048 con mipmaps, 21 MB).
// Aquí un sombreador las recodifica a bloques de 4 × 4 que la gráfica lee directamente, a 1 byte por texel:
// - BC7 (modo 6: una recta RGBA por bloque, 16 pasos) para color, ORM y recortes con transparencia.
// - BC5 (dos canales independientes de 8 pasos) para normales; la Z se reconstruye al leer (`normalTexel`).
// - BC6H (luz en coma flotante) para las sondas de reflexión (`comprimeCubo`).
// Cada textura se sube una vez, se codifican todos sus mipmaps en un solo dibujo y se libera la original. En WebGPU lo codificado pasa
// de una textura a otra dentro de la gráfica (`_pasa`): ni se espera a leerlo, ni se vuelve a subir, ni se queda una copia en la RAM
// (eran 0,9 GB). En WebGL2 se lee, se sube y se olvida. Ojo: como ya no hay copia, una textura comprimida que se suelta (`dispose`)
// no vuelve sola; Assets la saca de su caché para que se cargue otra vez si hace falta.
// Sin soporte de BC7 y BC5 (móviles), las texturas se quedan como estaban. `?bc=0` lo apaga para comparar.
//
// Tamaño: muchas texturas vienen más grandes que el detalle que llevan (un mapa de normales de un coche a 4096 que se dibuja
// igual a 2048). Antes de codificar se mide en la gráfica cuánto se perdería al quitar el nivel grande, y si no se nota
// (LIMITES) no se sube: ocupa la cuarta parte. Al medirse cada imagen, vale para las que lleguen nuevas. `?texauto=0` lo apaga.
import * as THREE from 'three/webgpu';
import {
  Fn, If, Loop, Break, uniform, uniformArray, textureLoad, texture, cubeTexture, screenCoordinate, vec2, vec3, vec4, float, int, ivec2,
  uint, select, clamp, max, min, dot, floor, round, sqrt, mix, step, fract, sin, abs, exp2, log2, ceil,
} from 'three/tsl';

const MAX_LEVELS = 14;
// Error (0..255, media cuadrática por tesela de 1/64 del lado) al leer el nivel siguiente ampliado en vez del grande: lo que
// pueden tener el 10 % y el 1 % peor de las teselas para darlo por invisible. El ruido propio de BC7 ronda 1,5-2,5. En la
// oclusión y la rugosidad se nota menos que en el color. Comparado con capturas a 0,5 m.
const LIMITES = { color: [4.5, 9], normal: [5, 10.5], datos: [10, 15] };
const TESELAS = 64, MUESTRAS = 8, ESCALA = 51; // la medida se guarda en 8 bits: 0..51
const MIN_AJUSTE = 1024; // por debajo de este lado no compensa medir
const _quad = new THREE.QuadMesh();
let _state;

const packWord = (w, k) => vec4(
  float(w.bitAnd(uint(255))), float(w.shiftRight(uint(8)).bitAnd(uint(255))),
  float(w.shiftRight(uint(16)).bitAnd(uint(255))), float(w.shiftRight(uint(24)).bitAnd(uint(255))),
).div(255);
const pick4 = (x, w) => select(x.equal(int(0)), w[0], select(x.equal(int(1)), w[1], select(x.equal(int(2)), w[2], w[3])));

/** 16 texeles (vec4 0..255) → 4 palabras de 32 bits del bloque BC7 en modo 6 */
function encodeBC7(px) {
  const sum = (f) => px.map(f).reduce((a, b) => a.add(b));
  const mean = sum((p) => p).div(16).toVar();
  const d = px.map((p) => p.sub(mean).toVar());
  const opaque = px.map((p) => p.w).reduce((a, b) => min(a, b)).greaterThan(254.5).toVar();
  // eje principal del bloque: covarianza y unas pocas iteraciones de potencia
  const cov = ['x', 'y', 'z', 'w'].map((c) => d.map((v) => v.mul(v[c])).reduce((a, b) => a.add(b)).toVar());
  const v = cov[1].toVar();
  const diag = cov[1].y.toVar();
  ['x', 'z', 'w'].forEach((c, k) => { const row = cov[[0, 2, 3][k]]; If(row[c].greaterThan(diag), () => { v.assign(row); diag.assign(row[c]); }); });
  for (let i = 0; i < 5; i++) {
    const n = vec4(dot(cov[0], v), dot(cov[1], v), dot(cov[2], v), dot(cov[3], v)).toVar();
    const m = max(max(n.x.abs(), n.y.abs()), max(n.z.abs(), n.w.abs()));
    v.assign(n.div(max(m, 1e-6)));
  }
  v.assign(v.div(sqrt(max(dot(v, v), 1e-8))));
  const t = d.map((q) => dot(q, v).toVar());
  const e0 = clamp(mean.add(v.mul(t.reduce((a, b) => min(a, b)))), 0, 255).toVar();
  const e1 = clamp(mean.add(v.mul(t.reduce((a, b) => max(a, b)))), 0, 255).toVar();

  // extremos de 7 bits por canal más un bit común (p); un bloque opaco obliga p = 1 para que el alfa sea 255 exacto
  const quant = (e) => {
    const q = [0, 1].map((p) => clamp(round(e.sub(p).div(2)), 0, 127));
    const r = q.map((x, p) => x.mul(2).add(p).toVar());
    const err = r.map((x) => dot(x.sub(e), x.sub(e)));
    const p = select(opaque.or(err[1].lessThan(err[0])), float(1), float(0)).toVar();
    return { p, r: mix(r[0], r[1], p).toVar() };
  };
  const indices = (a, b) => {
    const L = b.sub(a).toVar();
    const k = float(15).div(max(dot(L, L), 1e-6)).toVar();
    return px.map((p) => clamp(round(dot(p.sub(a), L).mul(k)), 0, 15).toVar());
  };
  const error = (a, b, s) => px.map((p, i) => { const q = mix(a, b, s[i].div(15)).sub(p); return dot(q, q); }).reduce((x, y) => x.add(y)).toVar();

  const q0 = quant(e0), q1 = quant(e1);
  const best = { r0: q0.r, r1: q1.r, p0: q0.p, p1: q1.p };
  best.s = indices(best.r0, best.r1);
  best.e = error(best.r0, best.r1, best.s);
  // mínimos cuadrados: con los índices fijos, los mejores extremos; se queda si mejora
  for (let it = 0; it < 2; it++) {
    const w = best.s.map((s) => s.div(15).toVar());
    const A = w.map((x) => x.oneMinus().mul(x.oneMinus())).reduce((a, b) => a.add(b)).toVar();
    const B = w.map((x) => x.oneMinus().mul(x)).reduce((a, b) => a.add(b)).toVar();
    const C = w.map((x) => x.mul(x)).reduce((a, b) => a.add(b)).toVar();
    const X = px.map((p, i) => p.mul(w[i].oneMinus())).reduce((a, b) => a.add(b)).toVar();
    const Y = px.map((p, i) => p.mul(w[i])).reduce((a, b) => a.add(b)).toVar();
    const det = A.mul(C).sub(B.mul(B)).toVar();
    const inv = float(1).div(max(det, 1e-3));
    const n0 = quant(clamp(X.mul(C).sub(Y.mul(B)).mul(inv), 0, 255).toVar());
    const n1 = quant(clamp(Y.mul(A).sub(X.mul(B)).mul(inv), 0, 255).toVar());
    const s = indices(n0.r, n1.r);
    const e = error(n0.r, n1.r, s);
    If(det.greaterThan(0.01).and(e.lessThan(best.e)), () => {
      best.r0.assign(n0.r); best.r1.assign(n1.r); best.p0.assign(n0.p); best.p1.assign(n1.p); best.e.assign(e);
      best.s.forEach((x, i) => x.assign(s[i]));
    });
  }
  // el índice del primer texel se guarda sin su bit alto: si lo tiene, se intercambian los extremos
  const swap = best.s[0].greaterThan(7.5).toVar();
  const a = select(swap, best.r1, best.r0).toVar(), b = select(swap, best.r0, best.r1).toVar();
  const pa = uint(select(swap, best.p1, best.p0)).toVar(), pb = uint(select(swap, best.p0, best.p1)).toVar();
  const s = best.s.map((x) => uint(select(swap, float(15).sub(x), x)).toVar());
  const A7 = ['x', 'y', 'z', 'w'].map((c) => uint(floor(a[c].div(2))).toVar()), B7 = ['x', 'y', 'z', 'w'].map((c) => uint(floor(b[c].div(2))).toVar());
  const or = (...x) => x.reduce((p, q) => p.bitOr(q));
  const sh = (x, n) => (n ? x.shiftLeft(uint(n)) : x);
  return [
    or(uint(64), sh(A7[0], 7), sh(B7[0], 14), sh(A7[1], 21), sh(B7[1], 28)),
    or(B7[1].shiftRight(uint(4)), sh(A7[2], 3), sh(B7[2], 10), sh(A7[3], 17), sh(B7[3], 24), sh(pa, 31)),
    or(pb, ...s.slice(0, 8).map((x, i) => (i ? sh(x, 4 * i) : sh(x, 1)))),
    or(...s.slice(8).map((x, i) => sh(x, 4 * i))),
  ].map((w) => w.toVar());
}

/** un canal (0..255) → 2 palabras del bloque BC4 */
function encodeBC4(vals) {
  const hi = round(vals.reduce((a, b) => max(a, b))).toVar(), lo = round(vals.reduce((a, b) => min(a, b))).toVar();
  const k = float(7).div(max(hi.sub(lo), 1)).toVar();
  const idx = vals.map((v) => {
    const n = clamp(round(v.sub(lo).mul(k)), 0, 7).toVar();
    // 0 = máximo, 1 = mínimo, 2..7 = del máximo al mínimo; un bloque plano usa siempre el 0
    return uint(select(hi.lessThan(lo.add(0.5)).or(n.greaterThan(6.5)), float(0), select(n.lessThan(0.5), float(1), float(8).sub(n)))).toVar();
  });
  const or = (x) => x.reduce((p, q) => p.bitOr(q));
  const sh = (x, n) => (n > 0 ? x.shiftLeft(uint(n)) : n < 0 ? x.shiftRight(uint(-n)) : x);
  return [
    or([uint(hi), sh(uint(lo), 8), ...idx.slice(0, 6).map((x, i) => sh(x, 16 + 3 * i))]),
    or(idx.slice(5).map((x, i) => sh(x, 3 * (i + 5) - 16))),
  ].map((w) => w.toVar());
}

/** 16 texeles rgb (luz, ≥ 0) → 4 palabras del bloque BC6H sin signo en modo 11: una recta de 10 bits por extremo y 16 pasos */
function encodeBC6(px) {
  // la recta se busca donde interpola la gráfica: sobre los bits del número de 16 bits en coma flotante, casi el logaritmo
  const q = px.map((c) => {
    const v = clamp(c, 0, 65000).toVar();
    const e = floor(log2(max(v, vec3(6.2e-5)))).toVar();
    const h = select(v.lessThan(vec3(6.2e-5)), v.mul(16777216), e.add(15).mul(1024).add(v.mul(exp2(e.negate())).sub(1).mul(1024)));
    return clamp(h.sub(15.5).div(31), 0, 1023).toVar();
  });
  const sum = (l) => l.reduce((a, b) => a.add(b));
  const mean = sum(q).div(16).toVar();
  const d = q.map((c) => c.sub(mean).toVar());
  const cov = ['x', 'y', 'z'].map((c) => sum(d.map((v) => v.mul(v[c]))).toVar());
  const v = cov[1].add(vec3(1e-3)).toVar();
  for (let i = 0; i < 5; i++) {
    const n = vec3(dot(cov[0], v), dot(cov[1], v), dot(cov[2], v)).toVar();
    v.assign(n.div(max(max(n.x.abs(), max(n.y.abs(), n.z.abs())), 1e-6)));
  }
  v.assign(v.div(sqrt(max(dot(v, v), 1e-8))));
  const t = d.map((c) => dot(c, v).toVar());
  // los extremos se redondean hacia fuera: un degradado suave de cielo cae entre dos valores seguidos y usa los 16 pasos entre
  // ellos; redondeados al más cercano saldría a escalones del 3 %
  const p0 = clamp(mean.add(v.mul(t.reduce((a, b) => min(a, b)))), 0, 1023).toVar();
  const p1 = clamp(mean.add(v.mul(t.reduce((a, b) => max(a, b)))), 0, 1023).toVar();
  const sube = v.greaterThanEqual(vec3(0)).toVar();
  const e0 = select(sube, floor(p0), ceil(p0)).toVar(), e1 = select(sube, ceil(p1), floor(p1)).toVar();
  const L = e1.sub(e0).toVar();
  const k = float(15).div(max(dot(L, L), 1e-6)).toVar();
  const s = q.map((c) => clamp(round(dot(c.sub(e0), L).mul(k)), 0, 15).toVar());
  const swap = s[0].greaterThan(7.5).toVar(); // como en BC7: el primer índice va sin su bit alto
  const a = select(swap, e1, e0).toVar(), b = select(swap, e0, e1).toVar();
  const [rw, gw, bw, rx, gx, bx] = [a.x, a.y, a.z, b.x, b.y, b.z].map((x) => uint(x).toVar());
  const ix = s.map((x) => uint(select(swap, float(15).sub(x), x)).toVar());
  const or = (...x) => x.reduce((p, r) => p.bitOr(r));
  const sh = (x, n) => (n ? x.shiftLeft(uint(n)) : x);
  return [
    or(uint(3), sh(rw, 5), sh(gw, 15), sh(bw, 25)),
    or(bw.shiftRight(uint(7)), sh(rx, 3), sh(gx, 13), sh(bx, 23)),
    or(bx.shiftRight(uint(9)), ...ix.slice(0, 8).map((x, i) => (i ? sh(x, 4 * i) : sh(x, 1)))),
    or(...ix.slice(8).map((x, i) => sh(x, 4 * i))),
  ].map((w) => w.toVar());
}

const toSRGB = (c) => mix(c.mul(12.92), c.max(1e-5).pow(1 / 2.4).mul(1.055).sub(0.055), step(0.0031308, c));

class Encoder {
  /** flipY: en WebGL la lectura del destino empieza por la fila de abajo */
  constructor(kind, flipY) {
    this.levels = uniformArray(Array.from({ length: MAX_LEVELS }, () => new THREE.Vector4()), 'vec4'); // x, y, ancho y alto en bloques
    this.count = uniform(1, 'int');
    this.first = uniform(0, 'int');
    this.size = uniform(new THREE.Vector2(4, 4)); // de la textura original
    this.height = uniform(1);
    this.src = textureLoad(new THREE.Texture());
    this.material = new THREE.NodeMaterial();
    this.material.name = `TextureCompressor.${kind}`;
    this.material.depthTest = this.material.depthWrite = false;
    this.material.fragmentNode = Fn(() => {
      const sc = floor(screenCoordinate.xy).toVar();
      if (flipY) sc.y.assign(this.height.sub(1).sub(sc.y));
      const lv = int(0).toVar(), rect = vec4(0, 0, 1, 1).toVar(), inside = int(0).toVar();
      Loop({ start: int(0), end: this.count, type: 'int' }, ({ i }) => {
        const r = this.levels.element(i);
        If(sc.x.greaterThanEqual(r.x.mul(4)).and(sc.y.greaterThanEqual(r.y)).and(sc.x.lessThan(r.x.add(r.z).mul(4))).and(sc.y.lessThan(r.y.add(r.w))), () => {
          lv.assign(i); rect.assign(r); inside.assign(1); Break();
        });
      });
      inside.equal(int(0)).discard();
      const level = lv.add(this.first).toVar();
      const block = vec2(floor(sc.x.div(4)).sub(rect.x), sc.y.sub(rect.y)).toVar();
      const lim = ivec2(max(floor(this.size.div(float(int(1).shiftLeft(uint(level))))), vec2(1)).sub(1)).toVar();
      const px = [];
      for (let j = 0; j < 4; j++) for (let i = 0; i < 4; i++) {
        const c = min(ivec2(block.mul(4).add(vec2(i, j))), lim);
        const tx = this.src.load(c).level(level);
        px.push(kind === 'bc6' ? tx.rgb : (kind === 'bc7srgb' ? vec4(toSRGB(tx.rgb), tx.a) : tx).mul(255).toVar());
      }
      const word = int(sc.x.mod(4)).toVar();
      const w = kind === 'bc5' ? [...encodeBC4(px.map((p) => p.x)), ...encodeBC4(px.map((p) => p.y))] : kind === 'bc6' ? encodeBC6(px) : encodeBC7(px);
      return packWord(pick4(word, w).toVar());
    })();
  }

  dispose() { this.material.dispose(); }
}

/** Un cubo con sus niveles → BC6H. Las seis caras de cada nivel van en fila y los niveles, uno debajo de otro. */
class CodificaCubo {
  constructor(flipY) {
    const nada = new THREE.CubeTexture();
    nada.isRenderTargetTexture = true; // en WebGL el sentido de X depende de esto, y se decide al compilar
    this.nada = nada;
    this.cubo = cubeTexture(nada);
    this.niveles = uniformArray(Array.from({ length: MAX_LEVELS }, () => new THREE.Vector4()), 'vec4'); // y, bloques de lado y texeles de lado
    // hacia dónde crecen en cada cara la columna y la fila guardadas, y su centro (tabla de cubos, común a WebGPU y WebGL). En
    // WebGPU three le cambia el signo a la X al leer (CubeTextureNode): aquí se deshace.
    const mx = flipY ? 1 : -1;
    const caras = [[0, 0, -1, 0, -1, 0, 1, 0, 0], [0, 0, 1, 0, -1, 0, -1, 0, 0], [1, 0, 0, 0, 0, 1, 0, 1, 0], [1, 0, 0, 0, 0, -1, 0, -1, 0], [1, 0, 0, 0, -1, 0, 0, 0, 1], [-1, 0, 0, 0, -1, 0, 0, 0, -1]];
    this.ejes = uniformArray(caras.flatMap((c) => [0, 3, 6].map((i) => new THREE.Vector3(c[i] * mx, c[i + 1], c[i + 2]))), 'vec3');
    this.cuantos = uniform(1, 'int');
    this.alto = uniform(1);
    this.material = new THREE.NodeMaterial();
    this.material.name = 'TextureCompressor.bc6';
    this.material.depthTest = this.material.depthWrite = false;
    this.material.fragmentNode = Fn(() => {
      const sc = floor(screenCoordinate.xy).toVar();
      if (flipY) sc.y.assign(this.alto.sub(1).sub(sc.y));
      const lv = int(0).toVar(), n = vec4(0, 1, 4, 0).toVar(), dentro = int(0).toVar();
      Loop({ start: int(0), end: this.cuantos, type: 'int' }, ({ i }) => {
        const r = this.niveles.element(i);
        If(sc.y.greaterThanEqual(r.x).and(sc.y.lessThan(r.x.add(r.y))).and(sc.x.lessThan(r.y.mul(24))), () => { lv.assign(i); n.assign(r); dentro.assign(1); Break(); });
      });
      dentro.equal(int(0)).discard();
      const bx = floor(sc.x.div(4)).toVar(), cara = floor(bx.div(n.y)).toVar();
      const bloque = vec2(bx.sub(cara.mul(n.y)), sc.y.sub(n.x)).toVar();
      const f = int(cara).mul(int(3)).toVar();
      const X = this.ejes.element(f).toVar(), Y = this.ejes.element(f.add(int(1))).toVar(), Z = this.ejes.element(f.add(int(2))).toVar();
      const px = [];
      for (let j = 0; j < 4; j++) for (let i = 0; i < 4; i++) {
        const c = min(bloque.mul(4).add(vec2(i, j)), vec2(n.z.sub(1))).add(0.5).div(n.z).mul(2).sub(1).toVar();
        px.push(this.cubo.sample(Z.add(X.mul(c.x)).add(Y.mul(c.y))).level(float(lv)).rgb);
      }
      return packWord(pick4(int(sc.x.mod(4)), encodeBC6(px)).toVar());
    })();
  }

  dispose() { this.material.dispose(); }
}

/** Mide lo que se pierde al empezar en el nivel siguiente (R) y en el de después (G): un píxel por tesela de la textura. */
class Medidor {
  constructor() {
    this.first = uniform(0, 'int');
    this.size = uniform(new THREE.Vector2(4, 4)); // del nivel grande
    this.srgb = uniform(0);
    this.mask = uniform(new THREE.Vector4(1, 1, 1, 1)); // canales que cuentan
    this.src = textureLoad(new THREE.Texture());
    this.lee = texture(new THREE.Texture());
    this.material = new THREE.NodeMaterial();
    this.material.name = 'TextureCompressor.detalle';
    this.material.depthTest = this.material.depthWrite = false;
    this.material.fragmentNode = Fn(() => {
      const celda = floor(screenCoordinate.xy).toVar();
      const suma = vec2(0).toVar();
      const ver = (t) => vec4(mix(t.rgb, toSRGB(t.rgb), this.srgb), t.a);
      Loop({ start: int(0), end: int(MUESTRAS * MUESTRAS), type: 'int' }, ({ i }) => {
        const k = vec2(float(i.mod(int(MUESTRAS))), float(i.div(int(MUESTRAS)))).toVar();
        const h = dot(celda.mul(MUESTRAS).add(k), vec2(12.9898, 78.233)).toVar();
        const azar = vec2(fract(sin(h).mul(43758.5453)), fract(sin(h.add(1.7)).mul(24634.6345))); // sin compás con el dibujo
        const c = floor(celda.add(k.add(azar).div(MUESTRAS)).div(TESELAS).mul(this.size)).min(this.size.sub(1)).toVar();
        const uvc = c.add(0.5).div(this.size).toVar();
        const t0 = ver(this.src.load(ivec2(c)).level(this.first)).toVar();
        const error = (n) => {
          const d = abs(ver(this.lee.sample(uvc).level(float(this.first.add(int(n))))).sub(t0)).mul(this.mask).toVar();
          const e = max(max(d.x, max(d.y, d.z)).mul(t0.a), d.w).mul(255); // el color de lo transparente no se ve
          return e.mul(e);
        };
        suma.addAssign(vec2(error(1), error(2)));
      });
      return vec4(sqrt(suma.div(MUESTRAS * MUESTRAS)).div(ESCALA).min(1), 0, 1);
    })();
  }

  dispose() { this.material.dispose(); }
}

/** nombre legible del formato de una textura ya comprimida (para estadísticas) */
export const isBC = (t) => t?.isCompressedTexture === true && (t.format === THREE.RGBA_BPTC_Format || t.format === THREE.RED_GREEN_RGTC2_Format);

/**
 * Normal de una textura en rango 0..1, venga como venga: las BC5 solo guardan X e Y.
 * @param texel nodo vec4/vec3 con la lectura (o una mezcla de lecturas de texturas del mismo tipo)
 * @param tex la textura leída
 */
export function normalTexel(texel, tex) {
  if (tex?.format !== THREE.RED_GREEN_RGTC2_Format) return texel.xyz;
  const xy = texel.xy.toVar();
  const n = xy.mul(2).sub(1);
  return vec3(xy, sqrt(clamp(float(1).sub(dot(n, n)), 0, 1)).mul(0.5).add(0.5));
}

export class TextureCompressor {
  constructor(renderer, { texeles = 36e6 } = {}) {
    this.renderer = renderer;
    const b = renderer.backend;
    this.webgl = !b?.isWebGPUBackend;
    this.supported = this.webgl
      ? !!(b?.gl?.getExtension('EXT_texture_compression_bptc') && b.gl.getExtension('EXT_texture_compression_rgtc'))
      : !!b?.device?.features?.has('texture-compression-bc');
    this.enabled = this.supported;
    this.directo = this.supported && !this.webgl; // sin pasar por la CPU; `?bccpu=1`, por la CPU (para comparar)
    this.maxSize = Infinity; // lado máximo en la gráfica (preset): lo que sobre se queda en los mipmaps grandes que no se suben
    this.suave = false; // true: de dos en dos, con algo en pantalla que no puede ir a tirones
    this.ajusta = true; // quitar los niveles grandes que no aportan detalle
    this.stats = { textures: 0, before: 0, after: 0, ms: 0, skipped: 0, failed: 0, reducidas: 0, ahorro: 0 };
    this._enc = {};
    this._rts = [];
    // sin comprimir, una imagen de 4096 con mipmaps ocupa 85 MB mientras se codifica: el tope es de texeles a la vez, no de imágenes
    this._busy = 0;
    this._texeles = 0;
    this._max = texeles;
    this._queue = [];
  }

  _encoder(kind) { return (this._enc[kind] ??= new Encoder(kind, this.webgl)); }

  async _slot(n) {
    if (this._busy && (this._queue.length || this._texeles + n > this._max || this._busy >= (this.suave ? 2 : 12))) await new Promise((listo) => this._queue.push({ n, listo }));
    else { this._busy++; this._texeles += n; }
  }

  _free(n) {
    this._busy--;
    this._texeles -= n;
    while (this._queue.length && (!this._busy || (this._texeles + this._queue[0].n <= this._max && this._busy < (this.suave ? 2 : 12)))) {
      const q = this._queue.shift();
      this._busy++; this._texeles += q.n; // el sitio se reserva aquí: quien espera ya lo encuentra suyo
      q.listo();
    }
    clearTimeout(this._t);
    this._t = setTimeout(() => this.idle(), 2000);
  }

  /**
   * WebGPU: crea la textura `tex` (ya descrita como comprimida, con sus niveles sin datos) y copia en ella los bloques que hay en `rt`.
   * @param capas [{ capa, nivel, x, y, bw, bh }] con el sitio de cada trozo en bloques
   */
  _pasa(tex, rt, W, H, capas) {
    const r = this.renderer, b = r.backend, { device } = b;
    tex.source.dataReady = false; // three reserva la textura y no intenta subir datos que no hay
    tex.needsUpdate = true;
    r.initTexture(tex);
    const texture = b.get(tex).texture, bytesPerRow = Math.ceil((W * 16) / 256) * 256;
    const buffer = device.createBuffer({ size: bytesPerRow * H, usage: GPUBufferUsage.COPY_SRC | GPUBufferUsage.COPY_DST });
    const enc = device.createCommandEncoder();
    enc.copyTextureToBuffer({ texture: b.get(rt.texture).texture }, { buffer, bytesPerRow }, [W * 4, H]);
    for (const { capa = 0, nivel, x, y, bw, bh } of capas) {
      enc.copyBufferToTexture({ buffer, offset: y * bytesPerRow + x * 16, bytesPerRow, rowsPerImage: bh }, { texture, mipLevel: nivel, origin: [0, 0, capa] }, [bw * 4, bh * 4]);
    }
    device.queue.submit([enc.finish()]);
    buffer.destroy(); // se suelta cuando la gráfica haya acabado con él
  }

  /** WebGL2: sube la textura ya codificada y olvida la copia de la RAM (three la guardaría mientras viviera la textura). */
  _sube(tex) {
    tex.needsUpdate = true;
    this.renderer.initTexture(tex);
    tex.source.dataReady = false;
    for (const m of (tex.isCubeTexture ? tex.image : [tex]).flatMap((x) => x.mipmaps)) m.data = null;
  }

  /** Cuántos niveles grandes sobran (0, 1 o 2) a partir de `first`: ver LIMITES. */
  async _sobran(src, w, h, first, { srgb, clase }) {
    const m = (this._med ??= new Medidor());
    const rt = this._rts.pop() || new THREE.RenderTarget(4, 4, { depthBuffer: false, minFilter: THREE.NearestFilter, magFilter: THREE.NearestFilter });
    rt.setSize(TESELAS, TESELAS);
    try {
      m.src.value = m.lee.value = src;
      m.first.value = first;
      m.size.value.set(w >> first, h >> first);
      m.srgb.value = srgb ? 1 : 0;
      m.mask.value.set(1, 1, clase === 'normal' ? 0 : 1, clase === 'color' ? 1 : 0);
      const r = this.renderer;
      _state = THREE.RendererUtils.resetRendererState(r, _state);
      r.setRenderTarget(rt);
      _quad.material = m.material;
      _quad.name = 'TextureCompressor.detalle';
      _quad.render(r);
      THREE.RendererUtils.restoreRendererState(r, _state);
      const px = await r.readRenderTargetPixelsAsync(rt, 0, 0, TESELAS, TESELAS);
      const [l90, l99] = LIMITES[clase];
      const N = TESELAS * TESELAS;
      const cabe = (c) => {
        const v = new Uint8Array(N);
        for (let i = 0; i < N; i++) v[i] = px[i * 4 + c];
        v.sort();
        const k = ESCALA / 255;
        return v[Math.floor(N * 0.9)] * k <= l90 && v[Math.floor(N * 0.99)] * k <= l99;
      };
      const par = (n) => (w >> (first + n)) % 4 === 0 && (h >> (first + n)) % 4 === 0;
      return cabe(0) && par(1) ? (cabe(1) && par(2) ? 2 : 1) : 0;
    } finally {
      this._rts.push(rt);
    }
  }

  /**
   * Comprime la textura sin cambiar de objeto: quien ya la tenga asignada no se entera. No hace nada si la gráfica no
   * puede, si es pequeña o si su lado no es múltiplo de 4.
   * @param tex textura con imagen ya decodificada
   * @param normal true: mapa de normales de espacio tangente (BC5)
   * @param datos true: oclusión, rugosidad y metal (se pueden reducir algo más que el color sin que se note)
   * @param luz true: panorámica en coma flotante (.hdr) → BC6H, solo su nivel grande
   */
  async compress(tex, { normal = false, datos = false, luz = false } = {}) {
    const im = tex?.image;
    const w = im?.naturalWidth || im?.width || 0, h = im?.naturalHeight || im?.height || 0;
    if (!this.enabled || !tex?.isTexture || tex.isCompressedTexture || (tex.isDataTexture && !(luz && tex.type === THREE.HalfFloatType)) || w % 4 || h % 4 || w * h < 128 * 128) { this.stats.skipped++; return tex; }
    await this._slot(w * h);
    const t0 = performance.now();
    let src = null, rt = null;
    try {
      const all = luz ? 1 : Math.floor(Math.log2(Math.max(w, h))) + 1;
      let first = 0;
      while (!luz && Math.max(w, h) >> first > this.maxSize && (w >> (first + 1)) % 4 === 0 && (h >> (first + 1)) % 4 === 0) first++;
      const srgb = tex.colorSpace === THREE.SRGBColorSpace;
      src = tex.clone();
      src.generateMipmaps = !luz;
      src.minFilter = luz ? THREE.LinearFilter : THREE.LinearMipmapLinearFilter;
      src.anisotropy = 1;
      src.needsUpdate = true;
      const lado = Math.max(w, h) >> first;
      if (this.ajusta && !luz && lado >= MIN_AJUSTE && Math.min(w, h) >> first >= TESELAS * 4) {
        const n = await this._sobran(src, w, h, first, { srgb, clase: normal ? 'normal' : srgb || !datos ? 'color' : 'datos' });
        if (n) { this.stats.reducidas++; this.stats.ahorro += ((w >> first) * (h >> first) - (w >> (first + n)) * (h >> (first + n))) * 4 / 3; first += n; }
      }
      const levels = [];
      let x = 0, y = 0, W = 0, H = 0;
      for (let l = first; l < all; l++) {
        const lw = Math.max(1, w >> l), lh = Math.max(1, h >> l), bw = Math.ceil(lw / 4), bh = Math.ceil(lh / 4);
        levels.push({ lw, lh, bw, bh, x, y });
        W = Math.max(W, x + bw); H = Math.max(H, y + bh);
        // el grande arriba, el segundo debajo y los demás apilados a su derecha: nunca más ancho que el grande (una textura de
        // 8192 llena justo el límite de WebGPU)
        if (l === first) y = bh; else if (l === first + 1) x = bw; else y += bh;
      }
      const enc = this._encoder(luz ? 'bc6' : normal ? 'bc5' : srgb ? 'bc7srgb' : 'bc7');
      rt = this._rts.pop() || new THREE.RenderTarget(4, 4, { depthBuffer: false, minFilter: THREE.NearestFilter, magFilter: THREE.NearestFilter });
      rt.setSize(W * 4, H);
      enc.src.value = src;
      enc.size.value.set(w, h);
      enc.first.value = first;
      enc.count.value = levels.length;
      enc.height.value = H;
      levels.forEach((l, i) => enc.levels.array[i].set(l.x, l.y, l.bw, l.bh));
      const r = this.renderer;
      _state = THREE.RendererUtils.resetRendererState(r, _state);
      r.setRenderTarget(rt);
      _quad.material = enc.material;
      _quad.name = 'TextureCompressor';
      _quad.render(r);
      THREE.RendererUtils.restoreRendererState(r, _state);
      const data = this.directo ? null : await r.readRenderTargetPixelsAsync(rt, 0, 0, W * 4, H);
      const mipmaps = levels.map(({ lw, lh, bw, bh, x: bx, y: by }) => {
        if (!data) return { data: null, width: lw, height: lh };
        const out = new Uint8Array(bw * bh * 16);
        for (let j = 0; j < bh; j++) { const o = ((by + j) * W + bx) * 16; out.set(data.subarray(o, o + bw * 16), j * bw * 16); }
        return { data: out, width: lw, height: lh };
      });
      tex.source = new THREE.TextureSource({ width: levels[0].lw, height: levels[0].lh });
      tex.mipmaps = mipmaps;
      tex.isCompressedTexture = true;
      tex.isDataTexture = false;
      tex.format = luz ? THREE.RGB_BPTC_UNSIGNED_Format : normal ? THREE.RED_GREEN_RGTC2_Format : THREE.RGBA_BPTC_Format;
      tex.type = THREE.UnsignedByteType;
      tex.internalFormat = null;
      tex.generateMipmaps = false;
      tex.flipY = false; // el volteo, si lo había, ya está en los datos
      if (tex.minFilter === THREE.LinearFilter || tex.minFilter === THREE.NearestFilter) mipmaps.length = 1;
      if (data) this._sube(tex);
      else this._pasa(tex, rt, W, H, levels.slice(0, mipmaps.length).map((l, nivel) => ({ nivel, ...l })));
      const s = this.stats;
      s.textures++; s.before += w * h * 16 / 3; s.after += levels.slice(0, mipmaps.length).reduce((a, l) => a + l.bw * l.bh * 16, 0); s.ms += performance.now() - t0;
    } catch (e) {
      this.stats.failed++;
      console.warn('[texturas] sin comprimir:', tex.name || im?.src || '', e);
    } finally {
      src?.dispose();
      if (rt) this._rts.push(rt);
      // sin lectura nadie espera a la gráfica: el sitio se devuelve cuando haya acabado, para no llenarla de imágenes sin comprimir
      if (this.directo) this.renderer.backend.device.queue.onSubmittedWorkDone().finally(() => this._free(w * h));
      else this._free(w * h);
    }
    return tex;
  }

  /**
   * Comprime un cubo prefiltrado (PMREM, 8 bytes por texel) a BC6H, luz en coma flotante a 1 byte por texel: es como los motores
   * grandes guardan sus sondas de reflexión. Devuelve algo que hace las veces del destino de render ({ texture, dispose }) o el
   * mismo si la gráfica no puede; el viejo lo suelta quien llama, cuando haya cambiado el uno por el otro.
   */
  async comprimeCubo(rt) {
    const t = rt?.texture, r = this.renderer;
    if (!this.enabled || !t?.isCubeTexture || t.type !== THREE.HalfFloatType) return rt;
    const lado = rt.width, n = Math.max(1, t.mipmaps.length);
    const enc = (this._bc6 ??= new CodificaCubo(this.webgl));
    const niveles = [];
    let H = 0;
    for (let l = 0; l < n; l++) {
      const s = Math.max(1, lado >> l), b = Math.ceil(s / 4);
      niveles.push({ s, b, y: H });
      enc.niveles.array[l].set(H, b, s, 0);
      H += b;
    }
    const W = niveles[0].b * 6; // en bloques
    const dst = this._rts.pop() || new THREE.RenderTarget(4, 4, { depthBuffer: false, minFilter: THREE.NearestFilter, magFilter: THREE.NearestFilter });
    dst.setSize(W * 4, H);
    enc.cubo.value = t;
    enc.cuantos.value = n;
    enc.alto.value = H;
    _state = THREE.RendererUtils.resetRendererState(r, _state);
    r.setRenderTarget(dst);
    _quad.material = enc.material;
    _quad.name = 'TextureCompressor.bc6';
    _quad.render(r);
    THREE.RendererUtils.restoreRendererState(r, _state);
    enc.cubo.value = enc.nada;
    try {
      const data = this.directo ? null : await r.readRenderTargetPixelsAsync(dst, 0, 0, W * 4, H);
      const caras = [];
      for (let f = 0; f < 6; f++) {
        caras.push({ width: lado, height: lado, mipmaps: niveles.map(({ s, b, y }) => {
          if (!data) return { data: null, width: s, height: s };
          const out = new Uint8Array(b * b * 16);
          for (let j = 0; j < b; j++) { const o = ((y + j) * W + f * b) * 16; out.set(data.subarray(o, o + b * 16), j * b * 16); }
          return { data: out, width: s, height: s };
        }) });
      }
      const c = new THREE.CompressedCubeTexture(caras, THREE.RGB_BPTC_UNSIGNED_Format, THREE.UnsignedByteType);
      Object.assign(c, { name: t.name || 'PMREM', mapping: t.mapping, minFilter: t.minFilter, magFilter: t.magFilter, colorSpace: t.colorSpace, generateMipmaps: false, isPMREMTexture: t.isPMREMTexture });
      if (data) this._sube(c); else this._pasa(c, dst, W, H, [0, 1, 2, 3, 4, 5].flatMap((capa) => niveles.map(({ b, y }, nivel) => ({ capa, nivel, x: capa * b, y, bw: b, bh: b }))));
      // ya está en la gráfica: ahora se hace pasar por el destino de render al que sustituye (mismo sentido de las caras y mismos niveles)
      c.isRenderTargetTexture = true;
      c.mipmaps = caras[0].mipmaps;
      for (const k of caras) for (const m of k.mipmaps) m.data = null;
      return { texture: c, width: lado, height: lado, comprimido: true, dispose: () => c.dispose() };
    } finally {
      this._rts.push(dst);
    }
  }

  /** libera lo que solo hace falta mientras se carga */
  idle() {
    if (this._busy) return;
    for (const rt of this._rts) rt.dispose();
    this._rts.length = 0;
  }

  dispose() {
    clearTimeout(this._t);
    this.idle();
    for (const e of Object.values(this._enc)) e.dispose();
    this._enc = {};
    this._med?.dispose();
    this._med = null;
    this._bc6?.dispose();
    this._bc6 = null;
  }
}
