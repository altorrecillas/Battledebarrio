// Brillo (bloom) y luz media de la exposición local en tres pases en vez de quince.
//
// El BloomNode de three dibuja 12 pases (corte, cinco tamaños × dos direcciones y suma) y la exposición local otros tres. En pantalla
// apenas gastan gráfica, pero cada pase cuesta procesador (preparar el dibujo, un envío a la gráfica), y ahí es donde el juego va justo.
// Aquí los cinco tamaños van juntos en una sola textura (atlas): un pase horizontal, otro vertical, y la suma se hace en el pase final.
//   1. corte: lo que pasa del umbral, a media resolución; en el alfa, log2 de la luz. Sus mipmaps dan los tamaños menores.
//   2-3. desenfoque de los cinco tamaños a la vez. En three cada tamaño parte del anterior ya desenfocado: el ancho de cada uno
//        se calcula aquí para que el resultado encadenado sea el mismo (las varianzas se suman).
// El alfa del cuarto tamaño (120×67) es la luz media de cada zona de la pantalla, la que usa la exposición local.
import * as THREE from 'three/webgpu';
import {
  Fn, If, Loop, array, clamp, context, float, int, ivec2, log2, luminance, max, mix, passTexture, safeHalfFloat, screenUV, smoothstep, texture, uniform, uv, vec2, vec3, vec4,
} from 'three/tsl';

const N = 5;
const RADIOS = [6, 10, 14, 18, 22]; // los de BloomNode (su sigma es un tercio)
const FACTOR = [1.0, 0.8, 0.6, 0.4, 0.2];
const SIGMA_LUZ = 13 / 3; // gaussianBlur(…, 5) de three: núcleo de 13 y un tercio de sigma
const HUECO = 2;
const _quad = new THREE.QuadMesh();
const _size = new THREE.Vector2();
let _state;

// ---- núcleos: pares de puntos vecinos leídos de una vez (filtro lineal). [distancia, peso del brillo, peso de la luz]
const NUCLEOS = (() => {
  const taps = [], ini = [], num = [], centro = [], energia = [];
  let prev = 0, e = 1;
  for (let i = 0; i < N; i++) {
    const s = RADIOS[i] / 3;
    // energía que deja pasar el núcleo de three, que no está normalizado
    let suma = 0; for (let j = 0; j < RADIOS[i]; j++) suma += (j ? 2 : 1) * 0.39894 * Math.exp((-0.5 * j * j) / (s * s)) / s;
    e *= suma * suma;
    energia.push(e);
    const S = Math.hypot(s, prev / 2);
    prev = S;
    const R = Math.round(S * 2.85), g = (j, q) => Math.exp((-0.5 * j * j) / (q * q));
    let a = 1, b = 1; for (let j = 1; j <= R; j++) { a += 2 * g(j, S); if (j <= 12) b += 2 * g(j, SIGMA_LUZ); }
    ini.push(taps.length); centro.push([1 / a, 1 / b]);
    for (let j = 1; j <= R; j += 2) {
      const w0 = g(j, S), w1 = j < R ? g(j + 1, S) : 0, l0 = j <= 12 ? g(j, SIGMA_LUZ) : 0, l1 = j + 1 <= 12 ? g(j + 1, SIGMA_LUZ) : 0;
      taps.push([(j * w0 + (j + 1) * w1) / (w0 + w1), (w0 + w1) / a, (l0 + l1) / b]);
    }
    num.push(taps.length - ini[i]);
  }
  return { taps, ini, num, centro, energia };
})();

export class BloomAtlas {
  /** @param entrada nodo de textura con la imagen HDR ya compuesta */
  constructor(entrada, strength, radius, threshold) {
    this.strength = uniform(strength);
    this.radius = uniform(radius);
    this.threshold = uniform(threshold);
    this.nodo = new AtlasNode(entrada, this.threshold);
  }

  /** Brillo que se suma a la imagen en este píxel. */
  brillo() {
    return Fn(() => {
      const c = vec3(0).toVar();
      for (let i = 0; i < N; i++) {
        const k = mix(float(FACTOR[i]), float(1.2 - FACTOR[i]), this.radius).mul(NUCLEOS.energia[i]);
        c.addAssign(this.nodo.lee(i, screenUV).rgb.mul(k));
      }
      return c.mul(this.strength);
    })();
  }

  /** log2 de la luz media alrededor de este píxel (sin exposición). */
  luzMedia() { return this.nodo.lee(this.nodo.sitioLuz, screenUV).a; }

  dispose() { this.nodo.dispose(); }
}

class AtlasNode extends THREE.Node {
  static get type() { return 'BloomAtlasNode'; }

  constructor(entrada, threshold) {
    super('vec4');
    this.updateBeforeType = THREE.NodeUpdateType.FRAME;
    this.entrada = entrada;
    this.threshold = threshold;
    const rt = (nombre) => { const t = new THREE.RenderTarget(1, 1, { depthBuffer: false, type: THREE.HalfFloatType }); t.texture.name = nombre; return t; };
    this._corte = rt('Bloom / corte');
    this._corte.texture.generateMipmaps = true;
    this._corte.texture.mipmaps.push({}, {}, {}, {}, {}); // solo los cinco tamaños que se leen
    this._corte.texture.minFilter = THREE.LinearMipmapLinearFilter;
    this._h = rt('Bloom / atlas horizontal');
    this._v = rt('Bloom / atlas');
    this.sitios = Array.from({ length: N }, () => uniform(new THREE.Vector4(0, 0, 1, 1))); // esquina y tamaño de cada nivel, en puntos
    this.sitioLuz = uniform(new THREE.Vector4(0, 0, 1, 1)); // el del nivel del que sale la luz media: unos 120 puntos de ancho en cualquier pantalla
    this.lado = uniform(new THREE.Vector2(1, 1));
    this.escala = uniform(new THREE.Vector2(1, 1)); // el corte se rellena hasta un múltiplo de 16: así cada mitad es exacta
    this._de = '';
    this._tex = passTexture(this, this._v.texture);
    this._mat = ['corte', 'horizontal', 'vertical'].map((n) => { const m = new THREE.NodeMaterial(); m.name = `BloomAtlas_${n}`; return m; });
  }

  /** Lee un nivel del atlas sin tocar al vecino. */
  lee(i, p) {
    const s = i.isNode ? i : this.sitios[i];
    return this._tex.sample(s.xy.add(clamp(p.div(this.escala).mul(s.zw), vec2(0.5), s.zw.sub(0.5))).div(this.lado)).level(0);
  }

  setSize(width, height) {
    const w0 = Math.max(1, Math.floor(width / 2)), h0 = Math.max(1, Math.floor(height / 2)), de = `${w0}x${h0}`;
    if (this._de === de) return;
    this._de = de;
    let w = Math.ceil(w0 / 16) * 16, h = Math.ceil(h0 / 16) * 16;
    this.escala.value.set(w / w0, h / h0);
    this._corte.setSize(w, h);
    const d = [];
    for (let i = 0; i < N; i++) { d.push([w, h]); w = Math.max(1, w >> 1); h = Math.max(1, h >> 1); }
    const x1 = d[0][0] + HUECO, y1 = d[1][1] + HUECO, x2 = x1 + d[2][0] + HUECO, y2 = y1 + d[3][1] + HUECO;
    const xy = [[0, 0], [x1, 0], [x1, y1], [x2, y1], [x2, y2]];
    const W = Math.max(...xy.map((q, i) => q[0] + d[i][0])), H = Math.max(...xy.map((q, i) => q[1] + d[i][1]));
    xy.forEach((q, i) => this.sitios[i].value.set(q[0], q[1], d[i][0], d[i][1]));
    this.sitioLuz.value.copy(this.sitios[Math.min(N - 1, Math.max(2, Math.round(Math.log2(d[0][0] / 120))))].value);
    this.lado.value.set(W, H);
    this._h.setSize(W, H);
    this._v.setSize(W, H);
  }

  updateBefore({ renderer }) {
    _state = THREE.RendererUtils.resetRendererState(renderer, _state);
    renderer.getDrawingBufferSize(_size);
    this.setSize(_size.x, _size.y);
    renderer.setClearColor(0x000000, 0);
    [this._corte, this._h, this._v].forEach((rt, i) => {
      renderer.setRenderTarget(rt);
      _quad.material = this._mat[i];
      _quad.name = this._mat[i].name;
      _quad.render(renderer);
    });
    THREE.RendererUtils.restoreRendererState(renderer, _state);
  }

  setup(builder) {
    const ctx = context(builder.getSharedContext());
    const [corte, hor, ver] = this._mat;
    corte.fragmentNode = Fn(() => {
      const c = safeHalfFloat(this.entrada.sample(uv().mul(this.escala).min(1))).toConst();
      const l = luminance(c.rgb).toConst();
      return vec4(c.rgb.mul(smoothstep(this.threshold, this.threshold.add(0.01), l)), log2(max(luminance(c.rgb.min(64)), 1e-3)));
    })();
    const { taps, ini, num, centro } = NUCLEOS;
    const pasada = (lee, eje) => Fn(() => {
      const px = uv().mul(this.lado).toConst();
      const s = vec4(0).toVar(), desde = int(0).toVar(), cuantos = int(0).toVar(), nivel = float(0).toVar(), c0 = vec2(0).toVar();
      let cadena = null;
      this.sitios.forEach((q, i) => {
        const pon = () => { s.assign(q); desde.assign(ini[i]); cuantos.assign(num[i]); nivel.assign(i); c0.assign(vec2(...centro[i])); };
        const dentro = px.x.greaterThan(q.x).and(px.y.greaterThan(q.y)).and(px.x.lessThan(q.x.add(q.z))).and(px.y.lessThan(q.y.add(q.w)));
        cadena = cadena ? cadena.ElseIf(dentro, pon) : If(dentro, pon);
      });
      const T = array(taps.map((t) => vec3(...t)));
      const p = px.sub(s.xy).toConst();
      const sum = lee(p, s, nivel).mul(vec4(vec3(c0.x), c0.y)).toVar();
      Loop({ start: int(0), end: cuantos, type: 'int', condition: '<' }, ({ i }) => {
        const t = T.element(desde.add(i)).toConst();
        const o = eje.mul(t.x).toConst();
        sum.addAssign(lee(p.add(o), s, nivel).add(lee(p.sub(o), s, nivel)).mul(vec4(vec3(t.y), t.z)));
      });
      return sum;
    })();
    const origen = texture(this._corte.texture), medio = texture(this._h.texture);
    hor.fragmentNode = pasada((p, s, nivel) => origen.sample(p.div(max(s.zw, 1))).level(nivel), vec2(1, 0));
    ver.fragmentNode = pasada((p, s) => medio.sample(s.xy.add(clamp(p, vec2(0.5), max(s.zw.sub(0.5), 0.5))).div(this.lado)).level(0), vec2(0, 1));
    for (const m of this._mat) { m.contextNode = ctx; m.needsUpdate = true; }
    return this._tex;
  }

  dispose() {
    super.dispose();
    for (const t of [this._corte, this._h, this._v]) t.dispose();
    for (const m of this._mat) m.dispose();
  }
}
