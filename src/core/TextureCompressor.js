// Compresión de texturas en la propia gráfica al cargarlas.
//
// Las imágenes viajan en WebP o JPEG y sin esto se quedan en la gráfica a 4 bytes por texel (una de 2048 con mipmaps, 21 MB).
// Aquí un sombreador las recodifica a bloques de 4 × 4 que la gráfica lee directamente, a 1 byte por texel:
// - BC7 (modo 6: una recta RGBA por bloque, 16 pasos) para color, ORM y recortes con transparencia.
// - BC5 (dos canales independientes de 8 pasos) para normales; la Z se reconstruye al leer (`normalTexel`).
// Cada textura se sube una vez, se codifican todos sus mipmaps en un solo dibujo, se leen y se libera la original.
// Sin soporte de BC7 y BC5 (móviles), las texturas se quedan como estaban. `?bc=0` lo apaga para comparar.
import * as THREE from 'three/webgpu';
import {
  Fn, If, Loop, Break, uniform, uniformArray, textureLoad, screenCoordinate, vec2, vec3, vec4, float, int, ivec2, uint, select, clamp, max, min,
  dot, floor, round, sqrt, mix, step,
} from 'three/tsl';

const MAX_LEVELS = 14;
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
        px.push((kind === 'bc7srgb' ? vec4(toSRGB(tx.rgb), tx.a) : tx).mul(255).toVar());
      }
      const word = int(sc.x.mod(4)).toVar();
      const w = kind === 'bc5' ? [...encodeBC4(px.map((p) => p.x)), ...encodeBC4(px.map((p) => p.y))] : encodeBC7(px);
      return packWord(pick4(word, w).toVar());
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
  constructor(renderer, { parallel = 4 } = {}) {
    this.renderer = renderer;
    const b = renderer.backend;
    this.webgl = !b?.isWebGPUBackend;
    this.supported = this.webgl
      ? !!(b?.gl?.getExtension('EXT_texture_compression_bptc') && b.gl.getExtension('EXT_texture_compression_rgtc'))
      : !!b?.device?.features?.has('texture-compression-bc');
    this.enabled = this.supported;
    this.maxSize = Infinity; // lado máximo en la gráfica (preset): lo que sobre se queda en los mipmaps grandes que no se suben
    this.stats = { textures: 0, before: 0, after: 0, ms: 0, skipped: 0, failed: 0 };
    this._enc = {};
    this._rts = [];
    this._busy = 0;
    this._parallel = parallel;
    this._queue = [];
  }

  _encoder(kind) { return (this._enc[kind] ??= new Encoder(kind, this.webgl)); }

  async _slot() {
    if (this._busy >= this._parallel) await new Promise((r) => this._queue.push(r));
    this._busy++;
  }

  _free() {
    this._busy--;
    this._queue.shift()?.();
    clearTimeout(this._t);
    this._t = setTimeout(() => this.idle(), 2000);
  }

  /**
   * Comprime la textura sin cambiar de objeto: quien ya la tenga asignada no se entera. No hace nada si la gráfica no
   * puede, si es pequeña o si su lado no es múltiplo de 4.
   * @param tex textura con imagen ya decodificada
   * @param normal true: mapa de normales de espacio tangente (BC5)
   */
  async compress(tex, { normal = false } = {}) {
    const im = tex?.image;
    const w = im?.naturalWidth || im?.width || 0, h = im?.naturalHeight || im?.height || 0;
    if (!this.enabled || !tex?.isTexture || tex.isCompressedTexture || tex.isDataTexture || w % 4 || h % 4 || w * h < 128 * 128) { this.stats.skipped++; return tex; }
    await this._slot();
    const t0 = performance.now();
    let src = null, rt = null;
    try {
      const all = Math.floor(Math.log2(Math.max(w, h))) + 1;
      let first = 0;
      while (Math.max(w, h) >> first > this.maxSize && (w >> (first + 1)) % 4 === 0 && (h >> (first + 1)) % 4 === 0) first++;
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
      const srgb = tex.colorSpace === THREE.SRGBColorSpace;
      const enc = this._encoder(normal ? 'bc5' : srgb ? 'bc7srgb' : 'bc7');
      src = tex.clone();
      src.generateMipmaps = true;
      src.minFilter = THREE.LinearMipmapLinearFilter;
      src.anisotropy = 1;
      src.needsUpdate = true;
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
      const data = await r.readRenderTargetPixelsAsync(rt, 0, 0, W * 4, H);
      const mipmaps = levels.map(({ lw, lh, bw, bh, x: bx, y: by }) => {
        const out = new Uint8Array(bw * bh * 16);
        for (let j = 0; j < bh; j++) { const o = ((by + j) * W + bx) * 16; out.set(data.subarray(o, o + bw * 16), j * bw * 16); }
        return { data: out, width: lw, height: lh };
      });
      tex.source = new THREE.TextureSource({ width: levels[0].lw, height: levels[0].lh });
      tex.mipmaps = mipmaps;
      tex.isCompressedTexture = true;
      tex.format = normal ? THREE.RED_GREEN_RGTC2_Format : THREE.RGBA_BPTC_Format;
      tex.type = THREE.UnsignedByteType;
      tex.internalFormat = null;
      tex.generateMipmaps = false;
      tex.flipY = false; // el volteo, si lo había, ya está en los datos
      if (tex.minFilter === THREE.LinearFilter || tex.minFilter === THREE.NearestFilter) mipmaps.length = 1;
      tex.needsUpdate = true;
      const s = this.stats;
      s.textures++; s.before += w * h * 16 / 3; s.after += mipmaps.reduce((a, m) => a + m.data.length, 0); s.ms += performance.now() - t0;
    } catch (e) {
      this.stats.failed++;
      console.warn('[texturas] sin comprimir:', tex.name || im?.src || '', e);
    } finally {
      src?.dispose();
      if (rt) this._rts.push(rt);
      this._free();
    }
    return tex;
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
  }
}
