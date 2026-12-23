// Piel, pelo, ojos, boca y guantes de los soldados (NodeMaterial: WebGPU y WebGL2).
//
// Todo lo de la cabeza y las manos vive en un solo atlas de 6 casillas (una por cara) y en la misma malla que el uniforme.
// La parte entera de la coordenada u dice de qué es cada triángulo (CLASE) y la fraccionaria, dónde leer el atlas:
//   0 uniforme · 1 piel y boca · 2 ojo · 3 mechones de pelo (alfa recortada) · 4 guante
// Texturas propias: el color del atlas de cabezas, y la mitad derecha de la normal y del ORM que ya usa el uniforme.
//   color.a: piel = 1 - 0,45·pelo; mechones = cobertura   ·   orm: r oclusión, g rugosidad, b transluminiscencia
//
// Uso con cualquier material físico (el que une las partes lo llama después de poner los nodos de la tela):
//   const tela = (n) => ({ color, normal: n.normalTexel, rugosidad: n.orm.g, ao: n.orm.r, especular, brillo, brilloRug });
//   const m = new MaterialSoldado(); conectaPiel(m, { cabeza, bodyN, bodyORM }, tela);
// o, si el material ya tiene su propio modelo de luz: conectaPiel(m, tex, tela) y luzPiel(m.piel, args) dentro de su direct().
import * as THREE from 'three/webgpu';
import {
  texture, uv, vec2, vec3, float, mix, normalMap, normalView, normalViewGeometry, positionViewDirection, diffuseColor, If, clamp, smoothstep,
  positionView, fract, floor, dot, sqrt, pow, log2, max, uniform, renderGroup, screenCoordinate, interleavedGradientNoise,
} from 'three/tsl';
import { normalTexel } from '../../core/TextureCompressor.js';

export const CLASE = { UNIFORME: 0, PIEL: 1, OJO: 2, PELO: 3, GUANTE: 4 };
const INV_PI = 1 / Math.PI;
const COLUMNAS = 3, FILAS = 2;
// centro y radio del iris dentro de la casilla (px), como en tools/characters/blender/hs_cabeza.py (RECT.ojo)
const OJO_PX = { x: 1237, y: 125, iris: 37, ancho: 1365, alto: 2048 };

// Hebras finas: con antialias temporal el recorte de alfa se reparte entre fotogramas (bordes suaves); sin él, recorte fijo.
const fotograma = uniform(0).setGroup(renderGroup).onRenderUpdate(({ frameId }) => frameId % 64);
/** 1 con TRAA (preset.traa), 0 con FXAA o nada. Lo pone quien crea los materiales: tramadoPelo.value = preset.traa ? 1 : 0. */
export const tramadoPelo = uniform(1).setGroup(renderGroup);

/** 1 si la clase del téxel es n. */
const es = (clase, n) => clase.sub(n).abs().lessThan(0.5).select(float(1), float(0));

/**
 * Nodos de la cabeza y las manos.
 * @param {{cabeza: THREE.Texture, bodyN: THREE.Texture, bodyORM: THREE.Texture, suelto?: boolean}} tex
 *   bodyN / bodyORM: atlas combinado [uniforme | cabezas]; con suelto = true son solo la mitad de las cabezas.
 */
export function nodosPiel(tex) {
  const U = uv();
  const clase = floor(U.x.add(1e-4)).toVar('claseSoldado');
  const esCabeza = clase.greaterThan(0.5).select(float(1), float(0)).toVar('esCabeza');
  const esPiel = es(clase, CLASE.PIEL);
  const esOjo = es(clase, CLASE.OJO);
  const esPelo = es(clase, CLASE.PELO);
  const esGuante = es(clase, CLASE.GUANTE);
  const f = fract(U.x);

  // --- marco de la superficie por derivadas (u y v de glTF): dirección de la hebra y paralaje del iris
  const dpx = positionView.dFdx(), dpy = positionView.dFdy();
  const duv0 = U.dFdx(), duv1 = U.dFdy();
  const N = normalViewGeometry;
  const p1 = dpy.cross(N), p0 = N.cross(dpx);
  const dirU = p1.mul(duv0.x).add(p0.mul(duv1.x)).normalize();
  const dirV = p1.mul(duv0.y).add(p0.mul(duv1.y)).normalize();

  // --- iris hundido bajo la córnea: la vista refractada desplaza la lectura
  // cobertura constante al alejarse: los mipmaps van borrando las hebras y el recorte a 0,5 las haría desaparecer
  const lado = 4096;
  const mip = float(0.5).mul(log2(max(dot(duv0, duv0), dot(duv1, duv1)).mul(lado * lado).max(1)));
  const local = vec2(f.mul(COLUMNAS).fract().mul(OJO_PX.ancho).sub(OJO_PX.x), U.y.mul(FILAS).fract().mul(OJO_PX.alto).sub(OJO_PX.y));
  const enIris = smoothstep(1.12, 0.75, local.length().div(OJO_PX.iris)).mul(esOjo);
  const V = positionViewDirection;
  const desvio = vec2(V.dot(dirU), V.dot(dirV)).mul(enIris).mul(-9.5 / 4096);
  const uvC = vec2(f, U.y).add(desvio);
  // atlas combinado: el uniforme (clase 0) lee la mitad izquierda y la cabeza la derecha con la misma lectura
  const uvN = tex.suelto ? uvC : vec2(uvC.x.mul(0.5).add(esCabeza.mul(0.5)), uvC.y);

  const c = texture(tex.cabeza, uvC);
  const tN = texture(tex.bodyN, uvN);
  const o = texture(tex.bodyORM, uvN);
  const pelo = c.a.oneMinus().div(0.45).clamp().mul(esPiel).toVar('peloPiel');      // barba y cráneo pintados
  // la grasa y el sudor se leen de la rugosidad: donde baja, sube el segundo lóbulo
  const grasa = smoothstep(0.50, 0.30, o.g).mul(esPiel);
  // en los huecos (boca, narinas, oreja) la luz rebota en carne: lo que llega es más rojo cuanto más tapado está
  const hueco = smoothstep(0.55, 0.05, o.r).mul(esPiel);
  const n = {
    clase, esCabeza, esPiel, esOjo, esPelo, esGuante, pelo, dirV,
    color: c.rgb.mul(mix(vec3(1), vec3(1.15, 0.52, 0.40), hueco)),
    alfa: mix(float(1), c.a.mul(mip.mul(mix(float(0.32), float(0.06), tramadoPelo)).add(1)), esPelo),
    normalTexel: normalTexel(tN, tex.bodyN),
    orm: o,
    texNormal: tex.bodyN,
    texelN: tN,
    rugosidad: o.g,
    ao: mix(o.r, o.r.mul(0.6).add(0.4), esPelo),
    // F0: piel 2,8 %; pelo casi nada (lleva su propio brillo); ojo 2,5 %; guante de cuero y tela 3 %
    // en la boca y los huecos la oclusión apaga también el reflejo
    especular: float(0.70).mul(esPiel).mul(smoothstep(0.08, 0.5, o.r)).mul(pelo.mul(-0.55).add(1)).add(esPelo.mul(0.12)).add(esOjo.mul(0.65)).add(esGuante.mul(0.6)),
    barniz: esOjo.add(mix(float(0.12), float(0.62), grasa).mul(esPiel).mul(pelo.oneMinus()).mul(smoothstep(0.08, 0.5, o.r))),
    barnizRug: mix(o.g.mul(0.62).clamp(0.12, 0.6), float(0.035), esOjo),
    brillo: c.rgb.mul(1.2).add(0.02).mul(pelo).add(c.rgb.mul(0.5).add(0.012).mul(esGuante)),
    brilloRug: mix(float(0.42), float(0.65), esGuante),
    dispersion: esPiel.mul(pelo.mul(-0.8).add(1)).add(esOjo.mul(0.45)).toVar('dispersion'),
    trans: o.b.mul(esPiel),
  };
  return n;
}

/** Suma a la luz directa lo propio de la piel (dispersión por canal, contraluz) y del pelo (brillo a lo largo de la hebra). */
export function luzPiel(n, { lightDirection, lightColor, reflectedLight }) {
  If(n.esCabeza.greaterThan(0.5), () => {
    const L = lightDirection;
    const Nf = normalView, Ng = normalViewGeometry;
    // --- dispersión: el rojo viaja más → normal más borrosa y más luz pasado el terminador
    const nl = Nf.dot(L), ng = Ng.dot(L);
    const w = vec3(0.28, 0.13, 0.07).mul(n.trans.mul(0.9).add(0.8));
    const ndl = vec3(mix(ng, nl, 0.35), mix(ng, nl, 0.72), mix(ng, nl, 0.88));
    const perfil = ndl.add(w).clamp().div(pow(w.add(1), vec3(1.55)));
    const dif = perfil.sub(vec3(nl.clamp())).mul(n.dispersion);
    // --- contraluz en orejas, aletas de la nariz y párpados
    const h = L.add(Ng.mul(0.3)).normalize();
    const back = pow(positionViewDirection.dot(h.negate()).clamp(), float(3)).mul(1.1).add(ng.negate().clamp().mul(0.22)).mul(n.trans);
    reflectedLight.directDiffuse.addAssign(dif.add(vec3(1.0, 0.24, 0.11).mul(back)).mul(lightColor).mul(diffuseColor.rgb).mul(INV_PI));
    // --- pelo: dos brillos desplazados a lo largo de la hebra (Kajiya-Kay)
    const H = L.add(positionViewDirection).normalize();
    const t1 = n.dirV.add(Ng.mul(0.10)).normalize(), t2 = n.dirV.sub(Ng.mul(0.16)).normalize();
    const s1 = sqrt(clamp(float(1).sub(pow(dot(t1, H), float(2))), 0, 1)), s2 = sqrt(clamp(float(1).sub(pow(dot(t2, H), float(2))), 0, 1));
    const ilum = ng.mul(0.6).add(0.4).clamp();
    const kk = vec3(pow(s1, float(70)).mul(0.009)).add(diffuseColor.rgb.mul(pow(s2, float(14)).mul(0.24)));
    reflectedLight.directSpecular.addAssign(kk.mul(n.esPelo).mul(ilum).mul(lightColor));
    // las tarjetas dejan pasar algo de luz entre hebras
    reflectedLight.directDiffuse.addAssign(diffuseColor.rgb.mul(ng.mul(0.35).add(0.35).clamp().sub(nl.clamp().mul(0.3))).mul(n.esPelo).mul(lightColor).mul(INV_PI * 0.6));
  });
}

export class ModeloSoldado extends THREE.PhysicalLightingModel {
  direct(args, builder) {
    super.direct(args, builder);
    const n = builder.material.piel;
    if (n) luzPiel(n, args);
  }
}

export class MaterialSoldado extends THREE.MeshPhysicalNodeMaterial {
  static get type() {
    return 'MaterialSoldado';
  }

  constructor(params) {
    super(params);
    this.piel = null;
  }

  setupLightingModel() {
    return new ModeloSoldado(this.useClearcoat, this.useSheen, this.useIridescence, this.useAnisotropy, this.useTransmission, this.useDispersion);
  }

  copy(source) {
    super.copy(source);
    this.piel = source.piel;
    return this;
  }
}

/**
 * Une en un material los nodos de la tela (clase 0) con los de la cabeza y las manos.
 * tela: { color, normal (téxel 0..1, ya con normalTexel), rugosidad, ao, especular, brillo, brilloRug, metal, barniz, alfa } — lo que falte
 * vale lo neutro. Puede ser una función (n) => ({…}): con el atlas combinado, n.normalTexel y n.orm ya valen también para el uniforme,
 * así que no hace falta leer otra vez esas texturas:
 *   conectaPiel(m, { cabeza, bodyN, bodyORM }, (n) => ({ color: texture(uniforme, uv()).rgb, normal: n.normalTexel, rugosidad: n.orm.g, ao: n.orm.r }));
 */
export function conectaPiel(m, tex, tela = {}) {
  const n = nodosPiel(tex);
  if (typeof tela === 'function') tela = tela(n);
  const k = n.esCabeza;
  const une = (a, b) => (a ? mix(a, b, k) : b);
  m.piel = n;
  m.colorNode = une(tela.color, n.color);
  m.opacityNode = une(tela.alfa, n.alfa);
  m.alphaTest = 0.5;
  const ruido = interleavedGradientNoise(screenCoordinate.xy.add(fotograma.mul(5.588238)));
  m.alphaTestNode = mix(float(0.5), ruido.mul(0.72).add(0.14), n.esPelo.mul(tramadoPelo));
  // los mapas se hornean con +Y hacia arriba y la v de glTF va hacia abajo: por eso el -1
  m.normalNode = normalMap(une(tela.normal, n.normalTexel), vec2(1, -1));
  m.roughnessNode = une(tela.rugosidad, n.rugosidad).clamp(0.06, 1);
  m.metalnessNode = tela.metal ? tela.metal.mul(k.oneMinus()) : float(0);
  m.aoNode = une(tela.ao, n.ao);
  m.specularIntensityNode = une(tela.especular, n.especular);
  m.sheenNode = une(tela.brillo, n.brillo);
  m.sheenRoughnessNode = une(tela.brilloRug, n.brilloRug);
  m.clearcoatNode = tela.barniz ? mix(tela.barniz, n.barniz, k) : n.barniz.mul(k);
  m.clearcoatRoughnessNode = n.barnizRug;
  // la córnea es lisa aunque el iris tenga relieve; en la piel el barniz sigue el poro
  m.clearcoatNormalNode = mix(normalView, normalViewGeometry, n.esOjo).normalize();
  // los mechones no proyectan sombra: a la resolución de la cascada solo ensucian la cara
  m.maskShadowNode = n.esPelo.lessThan(0.5);
  return m;
}
