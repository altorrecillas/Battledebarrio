// Acabados de las armas en primera persona (de calidad Media para arriba; en Baja se ve el GLB tal cual).
//
// Las texturas del arma (4096² por arma, WEAPONS.md §5) tienen un texel cada 0,15-0,3 mm y no dicen de qué está hecho cada
// punto: aluminio anodizado y polímero negros salían del mismo gris. Este sombreador añade, encima de ellas:
//   · mat/<arma>.webp (mismas UV, bdb_lib.bake_class_map): R clase de acabado, G desgaste hasta el metal, B mano / polvo.
//   · mat/grain.webp (make_grain.py): relieve, marcas y desconchones de cinco acabados en teselas de 64 mm, a 0,125 mm por
//     píxel, compartidas por todas las armas en una textura de capas. Se proyecta sobre la pieza por el eje dominante, en su
//     espacio local (las estrías siguen el cañón y se mueven con el cerrojo o el cargador): una sola lectura.
// Con eso cada clase tiene su reflectancia, su rugosidad y su grano. Donde el grano ya no se resuelve, los mipmaps lo borran
// y la rugosidad sube lo que valía, así no parpadea al moverse (el pase del arma lleva MSAA pero no TAA).
// Cristal de las miras: reflejo con el tinte del tratamiento sin multiplicarlo por la transparencia (antes no se veía).
// Brazos (ArmsMaterial) y retícula (dressReticle) también se retocan aquí; la retícula, además, en calidad Baja.
//
// Prueba: ?wepmat=0 lo apaga; ?wepmat=-grain,-wear,-hand,-lens,-arms,-reticle apaga solo una parte.
import * as THREE from 'three/webgpu';
import {
  vec3, vec4, float, int, texture, uniformArray, property, mix, max, min, smoothstep, clamp, select, normalize, dot,
  dFdx, dFdy, log2, positionLocal, normalGeometry, cameraViewMatrix, modelWorldMatrix, materialColor, materialRoughness,
  materialMetalness, materialNormal, materialReference, output,
  diffuseColor, metalness, specularColor, specularColorBlended, specularF90,
} from 'three/tsl';
import { comun } from '../render/comun.js';
import { descarga } from '../core/descarga.js';

const BASE = (import.meta.env && import.meta.env.BASE_URL) || '/';
const DIR = `${BASE}assets/weapons/mat/`;
const OPT = new Set((new URLSearchParams(globalThis.location?.search || '').get('wepmat') || '').split(',').filter(Boolean));
const OFF = OPT.has('0');
const has = (k) => !OPT.has('-' + k);

const TILE = 0.064; // m por repetición del grano
const N = 512; // píxeles por tesela
const LAYERS = 5; // polímero, pintura cerámica, anodizado, fosfatado, mecanizado

// ---------------------------------------------------------------- tabla de acabados (una columna por clase, bdb_lib.FINISH_CLASS)
//                 0 polímero  1 goma   2 madera  3 pintura  4 anodizado 5 fosfatado 6 nitrurado 7 metal visto
// Los negros van neutros (el cielo ya los enfría; con más azul el pavonado salía azul marino y con más ocre, verde oliva) y se
// distinguen por el brillo: a la sombra, sin sol que los separe, es lo único que queda.
const T = {
  layer: /*     */[0, 0, 1, 1, 2, 3, 4, 4],
  scale: /*     */[1.8, 1.4, 0.7, 1, 1.75, 1, 1, 1], // repeticiones por tesela
  turned: /*    */[0, 0, 0, 0, 0, 0, 1, 0], // 1 = estrías alrededor del eje del cañón (torneado) en vez de a lo largo
  tint: [[0.50, 0.50, 0.49], [0.68, 0.68, 0.68], [1, 1, 1], [1, 1, 1], [1.0, 1.01, 1.05], [1.8, 1.76, 1.66], [1.40, 1.36, 1.31], [1, 1, 1]],
  metal: /*     */[0, 0, 0, 0, 0.35, 0.5, 0.6, 0], // metal mínimo
  f0: /*        */[0.036, 0.03, 0.022, 0.045, 0.085, 0.14, 0.15, 0.05], // reflectancia del recubrimiento
  relief: /*    */[0.28, 0.35, 0.10, 0.10, 0.042, 0.085, 0.05, 0.05],
  roughMul: /*  */[0.98, 1, 1, 0.94, 0.68, 0.80, 0.64, 0.80],
  roughAdd: /*  */[0.10, 0.06, 0.26, 0, 0, 0, 0, 0],
  // (madera: aceitada, no barnizada; con menos de 0,2 la culata a contraluz parecía cobre pulido)
  roughMark: /* */[0.12, 0.05, 0.05, 0.10, 0.045, 0.14, 0.07, 0.06], // cuánto cambian la rugosidad las marcas (en el anodizado, más de 0,05 hace piel de naranja)
  markCol: /*   */[0.22, 0.12, 0.05, 0.08, 0.035, 0.18, 0.06, 0.03], // y el color
  scratch: /*   */[0.12, 0, 0.1, 0.30, 0.12, 0.35, 0.14, 0], // cuánto descubren el metal los arañazos
  lost: /*      */[0.10, 0.06, 0.01, 0.05, 0.06, 0.07, 0.03, 0.02], // rugosidad que vale el relieve cuando ya no se ve
  wear: [[0.085, 0.085, 0.087], [0.06, 0.06, 0.06], [0.30, 0.17, 0.08], [0.36, 0.36, 0.35], [0.58, 0.59, 0.61], [0.42, 0.41, 0.39], [0.52, 0.52, 0.53], [0.72, 0.71, 0.69]],
  wearMetal: /* */[0, 0, 0, 0.9, 1, 1, 1, 1],
  wearRough: /* */[0.42, 0.55, 0.5, 0.42, 0.33, 0.36, 0.28, 0.2],
  wearGain: /*  */[0.75, 0.4, 0.5, 0.8, 0.88, 0.95, 0.95, 0.5],
  neutral: /*   */[0.5, 0.5, 0, 0, 0.85, 0.5, 0.95, 0], // cuánto se le quita el azul al negro del atlas (el nitrurado lleva 1,4 veces más azul que rojo)
};
const fill = {
  a: (i) => [...T.tint[i], T.metal[i]],
  b: (i) => [T.f0[i], T.relief[i], T.roughMul[i], T.roughAdd[i]],
  c: (i) => [T.roughMark[i], T.markCol[i], T.scratch[i], T.lost[i]],
  d: (i) => [...T.wear[i], T.wearMetal[i]],
  e: (i) => [T.layer[i], T.scale[i] / TILE, T.turned[i], T.wearRough[i]],
  f: (i) => [T.wearGain[i], T.neutral[i], 0, 0],
};
// OJO: una sola tabla con las seis filas seguidas. Cada uniformArray es un búfer y WebGPU admite 12 por sombreador: con una tabla por
// fila el TORO llegaba a 14 y no se dibujaba (visto en WebGPU real; en WebGL2 no se nota). Lo vigila `engine.mjs info`.
const FILAS = Object.keys(fill);
const U = uniformArray(FILAS.flatMap((k) => Array.from({ length: 8 }, (_, i) => new THREE.Vector4(...fill[k](i)))), 'vec4');
/** tras tocar la tabla en caliente (consola): vuelve a subirla */
const refresh = () => FILAS.forEach((k, f) => { for (let i = 0; i < 8; i++) U.array[f * 8 + i].set(...fill[k](i)); });

// Lo que se calcula una vez por píxel y usan el color, la rugosidad, el metal y la normal (que three construye aparte)
const P = Object.fromEntries('abcdef'.split('').map((k) => [k, property('vec4', `wm_${k}`)]));
const P_REL = property('vec3', 'wm_relief'); // pendiente del grano en el espacio de la pieza
const P_USE = property('vec4', 'wm_use'); // desgaste, canto pulido, polvo, mano
const P_MARK = property('vec3', 'wm_mark'); // marcas (−1…1), arañazo, rugosidad perdida

/** Cobertura por umbral: env (suave) contra n (ruido uniforme): borde de desconchón nítido e irregular. */
const cover = (env, n, w) => smoothstep(n.mul(1 - w), n.mul(1 - w).add(w), env);

function assignSurface(grainTex) {
  const M = materialReference('finishMap', 'texture').rgb.toVar();
  const cls = int(M.r.mul(7).add(0.5)).toVar();
  FILAS.forEach((k, f) => P[k].assign(U.element(cls.add(f * 8))));
  const hand = has('hand') ? max(M.b.sub(0.502), 0).mul(2).toVar() : float(0);
  const dust = has('hand') ? max(float(0.498).sub(M.b), 0).mul(2).toVar() : float(0);

  // proyección por el eje dominante: u sigue el cañón (Z local) salvo en las caras de los extremos
  const p = positionLocal, n = normalGeometry.abs().toVar();
  const isX = n.x.greaterThanEqual(max(n.y, n.z)).toVar(), isY = n.y.greaterThan(n.z).toVar();
  const plane = (v) => select(isX, v.zy, select(isY, v.zx, v.xy));
  const swap = P.e.z.greaterThan(0.5).toVar();
  const turn = (v) => select(swap, v.yx, v).mul(P.e.y);
  const q = turn(plane(p)).toVar();
  const dx = turn(plane(dFdx(p))).toVar(), dy = turn(plane(dFdy(p))).toVar();
  const D = texture(grainTex, q).depth(int(P.e.x)).grad(dx, dy).toVar();
  const g0 = D.xy.mul(2).sub(1).toVar();
  const g = select(swap, g0.yx, g0).mul(P.b.y);
  P_REL.assign(select(isX, vec3(0, g.y, g.x), select(isY, vec3(g.y, 0, g.x), vec3(g.x, g.y, 0))));
  const mark = D.z.mul(2).sub(1).toVar();
  // nivel de mipmap: 0 = un texel por píxel; a partir de 2-3 el grano ya no está en la muestra
  const lod = log2(max(dot(dx, dx), dot(dy, dy)).mul(N * N)).mul(0.5);
  const lost = smoothstep(-0.5, 2.5, lod).mul(P.c.w);
  P_MARK.assign(vec3(mark, smoothstep(0.30, 0.75, mark).mul(P.c.z), lost));

  // el canto primero se pule y, solo donde más se toca o se golpea, salta hasta el metal
  const env = has('wear') ? M.g.mul(P.f.x).toVar() : float(0);
  const worn = cover(smoothstep(0.20, 1.05, env), D.w, 0.3);
  // el polvo se agarra en motas: el mismo ruido de los desconchones lo rompe
  const dirt = dust.mul(D.w.mul(0.7).add(0.65)).clamp(0, 1);
  P_USE.assign(vec4(worn, smoothstep(0.0, 0.35, env), dirt, hand));
}

/** Los nodos son los mismos para todas las armas (cada una pone sus texturas por referencia): un solo programa. */
function makeGraph(grainTex) {
  const grain = has('grain');
  const mark = P_MARK.x, worn = P_USE.x, polished = P_USE.y, dirt = P_USE.z, hand = P_USE.w;
  const bare = grain ? max(worn, P_MARK.y) : worn;
  // solo lo que ya es casi gris: marcados crema, arena, naranja y latón se quedan como están
  const base = materialColor.rgb, chroma = max(max(base.r, base.g), base.b).sub(min(min(base.r, base.g), base.b));
  const grey = P.f.y.mul(smoothstep(0.04, 0.09, chroma).oneMinus());
  let col = mix(base, vec3(dot(base, vec3(0.2126, 0.7152, 0.0722))), grey).mul(P.a.rgb);
  if (grain) col = col.mul(mark.mul(P.c.y).add(1));
  col = mix(col, col.mul(1.5).add(0.006), polished.mul(0.45)); // canto rozado: el recubrimiento, más fino, aclara
  col = col.mul(hand.mul(0.16).oneMinus()); // grasa de la mano
  col = mix(col, P.d.rgb, bare);
  col = mix(col, vec3(0.20, 0.168, 0.125), dirt.mul(0.55));
  let rough = materialRoughness.mul(P.b.z).add(P.b.w);
  if (grain) rough = rough.sub(mark.mul(P.c.x)).add(P_MARK.z);
  rough = rough.sub(polished.mul(0.10)).sub(hand.mul(0.17));
  rough = mix(rough, P.e.w, worn);
  rough = mix(rough, float(0.93), dirt.mul(0.85));
  return {
    pre: () => assignSurface(grainTex),
    color: vec4(col, 1),
    rough: clamp(rough, 0.12, 1),
    metal: mix(max(materialMetalness, P.a.w), P.d.w, bare).mul(dirt.mul(0.85).oneMinus()),
    normal: grain ? normalize(materialNormal.sub(cameraViewMatrix.mul(modelWorldMatrix.mul(vec4(P_REL, 0))).xyz)) : null,
    f0: vec3(mix(P.b.x, float(0.035), dirt)),
  };
}
let _graph = null;
// El arma solo refleja cielo (no ve las fachadas que tiene al lado): con su color entero, lo negro que mira arriba sale azul
// eléctrico. Se apaga el color del reflejo del entorno (no el del sol ni el de la luz difusa). 1 = sin tocar.
const CIELO = comun(0.35);

/** El material del GLB con los acabados encima. */
export class WeaponMaterial extends THREE.MeshStandardNodeMaterial {
  static get type() { return 'WeaponMaterial'; }

  constructor(src, finishMap) {
    super();
    for (const k of ['name', 'map', 'normalMap', 'normalMapType', 'roughnessMap', 'metalnessMap', 'aoMap', 'aoMapIntensity', 'side',
      'roughness', 'metalness', 'envMapIntensity', 'userData']) if (src[k] !== undefined) this[k] = src[k];
    this.color.copy(src.color);
    this.normalScale.copy(src.normalScale);
    this.finishMap = finishMap;
    this.colorNode = _graph.color;
    this.roughnessNode = _graph.rough;
    this.metalnessNode = _graph.metal;
    this.normalNode = _graph.normal;
  }

  setupDiffuseColor(builder) {
    _graph.pre();
    super.setupDiffuseColor(builder);
  }

  setupEnvironment(builder) {
    const env = super.setupEnvironment(builder);
    if (!env) return env;
    const setup = env.setup;
    env.setup = function (b) {
      setup.call(this, b);
      const r = b.context.radiance; // aquí solo lleva el entorno: las luces directas van aparte
      r.assign(mix(vec3(dot(r, vec3(0.2126, 0.7152, 0.0722))), r, CIELO));
    };
    return env;
  }

  setupSpecular() {
    specularColor.assign(_graph.f0);
    specularColorBlended.assign(mix(specularColor, diffuseColor.rgb, metalness));
    specularF90.assign(1);
  }
}

/**
 * Guantes y mangas (M_arms, compartido por todas las armas). Cuero y tela son mates: con la reflectancia de un plástico (0,04 y
 * todo el brillo rasante) el sol de lado dejaba el guante negro del color de la piedra.
 */
export class ArmsMaterial extends THREE.MeshStandardNodeMaterial {
  static get type() { return 'ArmsMaterial'; }

  constructor(src) {
    super();
    for (const k of ['name', 'map', 'normalMap', 'normalMapType', 'roughnessMap', 'metalnessMap', 'aoMap', 'aoMapIntensity', 'side',
      'roughness', 'metalness', 'envMapIntensity', 'userData']) if (src[k] !== undefined) this[k] = src[k];
    this.color.copy(src.color);
    this.normalScale.copy(src.normalScale);
  }

  setupSpecular() {
    specularColor.assign(vec3(ARMS.f0));
    specularColorBlended.assign(mix(specularColor, diffuseColor.rgb, metalness));
    specularF90.assign(mix(ARMS.f90, float(1), metalness)); // las hebillas y el reloj sí brillan
  }
}
const ARMS = { f0: comun(0.026), f90: comun(0.45) };

let _lens = null;
/**
 * Cristal de la mira. Por el lado del ojo: lo que tapa (mapa con alfa) y, aparte, el reflejo entero con el tinte del
 * tratamiento. La cara de delante (−Z del arma) es el espejo de color que se ve al inspeccionar o desde fuera.
 */
export class LensMaterial extends THREE.MeshStandardNodeMaterial {
  static get type() { return 'LensMaterial'; }

  constructor(src, { eye, coat }) {
    super();
    for (const k of ['name', 'map', 'side', 'userData']) this[k] = src[k];
    this.roughness = 0.05;
    this.metalness = 0;
    this.transparent = true;
    this.depthWrite = false;
    this.blending = THREE.CustomBlending;
    this.blendSrc = this.blendSrcAlpha = THREE.OneFactor;
    this.blendDst = this.blendDstAlpha = THREE.OneMinusSrcAlphaFactor;
    this.eye = new THREE.Color(...eye);
    this.coat = new THREE.Color(...coat);
    if (!_lens) {
      const t = materialReference('map', 'texture');
      const front = normalGeometry.z.lessThan(-0.5);
      _lens = {
        color: vec4(select(front, vec3(0.012), t.rgb.mul(t.a)), 1),
        out: vec4(output.rgb, select(front, float(0.72), t.a)),
        f0: select(front, materialReference('coat', 'color'), materialReference('eye', 'color')),
      };
    }
    this.colorNode = _lens.color;
    this.outputNode = _lens.out;
  }

  setupSpecular() {
    specularColor.assign(_lens.f0);
    specularColorBlended.assign(specularColor);
    specularF90.assign(1);
  }
}

// ---------------------------------------------------------------- carga
let _grain = null;
/** Hoja gris de 5 × 3 teselas (relieve, marcas, desconchones) → textura de 5 capas RGBA (pendientes u y v, marcas, desconchones) */
function loadGrain(aniso) {
  _grain ??= (async () => {
    const bmp = await createImageBitmap(await descarga(`${DIR}grain.webp`, 'blob'), { colorSpaceConversion: 'none', premultiplyAlpha: 'none' });
    const cv = document.createElement('canvas');
    cv.width = bmp.width; cv.height = bmp.height;
    const cx = cv.getContext('2d', { willReadFrequently: true });
    cx.drawImage(bmp, 0, 0);
    bmp.close();
    const src = new Uint32Array(cx.getImageData(0, 0, cv.width, cv.height).data.buffer);
    const W = cv.width, data = new Uint8Array(N * N * 4 * LAYERS), h = new Float32Array(N * N), gu = new Float32Array(N * N), gv = new Float32Array(N * N);
    cv.width = cv.height = 0;
    for (let l = 0; l < LAYERS; l++) {
      for (let y = 0, i = 0; y < N; y++) for (let x = 0; x < N; x++, i++) h[i] = src[y * W + l * N + x] & 255;
      let e = 0;
      for (let y = 0, i = 0; y < N; y++) {
        const up = ((y + 1) % N) * N, dn = ((y + N - 1) % N) * N;
        for (let x = 0; x < N; x++, i++) {
          gu[i] = h[y * N + ((x + 1) % N)] - h[y * N + ((x + N - 1) % N)];
          gv[i] = h[up + x] - h[dn + x];
          e += gu[i] * gu[i] + gv[i] * gv[i];
        }
      }
      const k = 0.2 / Math.sqrt(e / (2 * N * N)) * 127.5; // pendiente media: 0,2 del rango; la de verdad la pone `relief`
      const o = l * N * N * 4, m = N * W + l * N, c = 2 * N * W + l * N;
      const u8 = (v) => Math.max(0, Math.min(255, Math.round(v + 127.5)));
      for (let y = 0, i = 0; y < N; y++) for (let x = 0; x < N; x++, i++) {
        data[o + i * 4] = u8(gu[i] * k);
        data[o + i * 4 + 1] = u8(gv[i] * k);
        data[o + i * 4 + 2] = src[m + y * W + x] & 255;
        data[o + i * 4 + 3] = src[c + y * W + x] & 255;
      }
    }
    const t = new THREE.DataArrayTexture(data, N, N, LAYERS);
    t.name = 'weapon-grain';
    t.format = THREE.RGBAFormat;
    t.type = THREE.UnsignedByteType;
    t.wrapS = t.wrapT = THREE.RepeatWrapping;
    t.magFilter = THREE.LinearFilter;
    t.minFilter = THREE.LinearMipmapLinearFilter;
    t.generateMipmaps = true;
    t.anisotropy = Math.min(aniso, 4);
    t.needsUpdate = true;
    return t;
  })().catch((e) => { _grain = null; throw e; });
  return _grain;
}

// ---------------------------------------------------------------- retícula y puntos de la mira
// Con la emisión del GLB (3-8) el mapeo de tonos los llevaba a melocotón o a blanco: se ven más con menos luz y color puro. Un filo
// oscuro alrededor los separa del cielo y de las fachadas claras.
const RETICLE = {
  M_Reticle: { color: [1.75, 0.012, 0.006], edge: 0.00010 },
  M_SightDots: { color: null, edge: 0.00022 },
  dots: { bravo_pistol: [0.10, 1.15, 0.07], trueno_sg: [1.7, 0.16, 0.012] },
};

/** Copia de una malla plana (cara a +Z local, hacia el ojo) ensanchada `w` por sus bordes libres y un pelo más lejos. */
function rimGeometry(geo, w) {
  const pos = geo.attributes.position, idx = geo.index;
  const key = (i) => `${Math.round(pos.getX(i) * 2e5)},${Math.round(pos.getY(i) * 2e5)},${Math.round(pos.getZ(i) * 2e5)}`;
  const id = new Map(), v = [], at = [];
  for (let i = 0; i < pos.count; i++) {
    const k = key(i);
    if (!id.has(k)) { id.set(k, v.length); v.push([pos.getX(i), pos.getY(i), pos.getZ(i), 0, 0]); }
    at.push(id.get(k));
  }
  const tris = [], edges = new Map(), n = idx ? idx.count : pos.count;
  for (let t = 0; t < n; t += 3) {
    const f = [0, 1, 2].map((c) => at[idx ? idx.getX(t + c) : t + c]);
    const [a, b, c] = f.map((i) => v[i]);
    if ((b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0]) <= 1e-12) continue; // solo las caras que mira el ojo
    tris.push(...f);
    for (let e = 0; e < 3; e++) {
      const p = f[e], q = f[(e + 1) % 3], k = Math.min(p, q) * 1e5 + Math.max(p, q);
      if (edges.has(k)) edges.set(k, null); else edges.set(k, [p, q]);
    }
  }
  for (const e of edges.values()) {
    if (!e) continue;
    const a = v[e[0]], b = v[e[1]], x = b[1] - a[1], y = a[0] - b[0], l = Math.hypot(x, y) || 1;
    for (const p of [a, b]) { p[3] += x / l; p[4] += y / l; }
  }
  const out = new Float32Array(v.length * 3);
  v.forEach((p, i) => {
    const l = Math.hypot(p[3], p[4]) || 1;
    out.set([p[0] + (p[3] / l) * w, p[1] + (p[4] / l) * w, p[2] - 0.00006], i * 3);
  });
  const g = new THREE.BufferGeometry();
  g.setAttribute('position', new THREE.BufferAttribute(out, 3));
  g.setIndex(tris);
  return g;
}

const _glow = new Map();
function dressReticle(o, id) {
  const def = RETICLE[o.material.name];
  const rgb = def.color || RETICLE.dots[id];
  if (!rgb || o.userData.rim) return;
  const k = `${o.material.name}:${id}`;
  if (!_glow.has(k)) {
    const m = new THREE.MeshBasicMaterial({ name: o.material.name, side: o.material.side });
    m.color.setRGB(...rgb);
    _glow.set(k, m);
  }
  o.material = _glow.get(k);
  if (!_glow.has('rim')) _glow.set('rim', new THREE.MeshBasicMaterial({ name: 'M_ReticleRim', color: 0x050303, transparent: true, opacity: 0.62, depthWrite: false }));
  const rim = new THREE.Mesh(rimGeometry(o.geometry, def.edge), _glow.get('rim'));
  rim.name = `${o.name}Rim`;
  rim.renderOrder = -1; // antes que el cristal
  rim.castShadow = rim.receiveShadow = rim.frustumCulled = false;
  o.userData.rim = true;
  o.add(rim);
}

// Tratamiento de cada mira (reflectancia de frente por canal): lo que ve el ojo y el espejo de color de la cara delantera
const LENS = {
  toro_ar: { eye: [0.022, 0.040, 0.036], coat: [0.13, 0.30, 0.24] },
  chispa_smg: { eye: [0.046, 0.032, 0.022], coat: [0.42, 0.18, 0.05] },
  halcon_sr: { eye: [0.030, 0.026, 0.050], coat: [0.10, 0.09, 0.30] },
};

const _made = new WeakMap(); // material del GLB → el nuestro
const _parts = new Set(); // { engine, id, mesh, src, own }: en Baja cada malla vuelve al material de su GLB
const active = (engine) => !OFF && engine?.settings?.quality !== 'low';

async function make(engine, src, id) {
  if (src.name === 'M_arms') return new ArmsMaterial(src);
  if (src.name === 'M_Lens') return new LensMaterial(src, LENS[id] || LENS.toro_ar);
  const [finish, grain] = await Promise.all([
    engine.assets.texture(`${DIR}${id}.webp`, { srgb: false, flipY: false, wrap: THREE.ClampToEdgeWrapping }),
    loadGrain(engine.assets.maxAnisotropy || 4),
  ]);
  _graph ??= makeGraph(grain);
  return new WeaponMaterial(src, finish);
}

async function put(e) {
  if (!_made.has(e.src)) _made.set(e.src, make(e.engine, e.src, e.id));
  try {
    e.own = await _made.get(e.src);
    if (active(e.engine) && e.mesh.material === e.src) { e.mesh.material = e.own; e.own.needsUpdate = true; }
  } catch (err) {
    if (_made.delete(e.src)) console.warn(`[weapons] acabados de ${e.id}: se queda con las texturas del GLB`, err);
  }
}

const _engines = new WeakSet();
function watchQuality(engine) {
  if (_engines.has(engine) || !engine.bus?.on) return;
  _engines.add(engine);
  engine.bus.on('engine:quality', () => {
    for (const e of _parts) {
      if (e.engine !== engine) continue;
      if (active(engine)) put(e);
      else if (e.own && e.mesh.material === e.own) { e.mesh.material = e.src; e.src.needsUpdate = true; }
    }
  });
}

/**
 * Pone los acabados a las mallas de un arma recién cargada de su GLB. Si falta su mapa (arma nueva sin hornear), se queda con
 * las texturas del GLB. No toca los brazos (M_arms), la retícula ni los puntos de la mira.
 */
export async function applyWeaponMaterials(engine, root, id) {
  if (OFF || !engine?.assets?.texture) return;
  watchQuality(engine);
  const wait = [], dots = [];
  root.traverse((o) => {
    const src = o.isMesh && !Array.isArray(o.material) ? o.material : null;
    if (src && RETICLE[src.name]?.edge && has('reticle')) { dots.push(o); return; }
    if (!src?.map || !(src.name === `M_${id}` || (src.name === 'M_Lens' && has('lens')))) return;
    const e = { engine, id, mesh: o, src, own: null };
    _parts.add(e);
    if (active(engine)) wait.push(put(e));
  });
  for (const o of dots) dressReticle(o, id);
  await Promise.all(wait);
}

/** Pone el material mate a los brazos (ya con su juego de texturas); en Baja se quedan con el del GLB. */
export async function applyArmsMaterial(engine, meshes) {
  if (OFF || !has('arms')) return;
  watchQuality(engine);
  await Promise.all(meshes.map((mesh) => {
    const e = { engine, id: 'arms', mesh, src: mesh.material, own: null };
    _parts.add(e);
    return active(engine) ? put(e) : null;
  }));
}

/** Suelta lo que es solo de esta copia del arma: el filo de la retícula y los huesos de los brazos. Lo demás lo comparten todas. */
export function sueltaArma(raiz) {
  raiz.traverse((o) => {
    if (o.material?.name === 'M_ReticleRim') o.geometry.dispose();
    o.skeleton?.dispose();
    for (const e of _parts) if (e.mesh === o) _parts.delete(e);
  });
}

if (import.meta.env?.DEV) {
  // consola: tocar T y llamar a refresh(); use(false) enseña el arma como venía en el GLB
  const use = (on) => { for (const e of _parts) if (e.own) { e.mesh.material = on ? e.own : e.src; } };
  globalThis.__BDB_WEPMAT = { T, ARMS, CIELO, RETICLE, glow: _glow, refresh, use, parts: _parts };
}
