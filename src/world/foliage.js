// Vegetación del kit (árboles, arbustos, macetas): material de follaje para tarjetas con alfa + viento.
// Funciona igual en WebGPU y WebGL2 (solo TSL, sin APIs exclusivas de un backend).
//
//  · Normales "dobladas" hacia fuera de la copa: vienen horneadas en el NORMAL del GLB (tools/blender/env/lib/
//    foliage.py) y aquí NO se invierten en la cara trasera (luz suave y volumétrica en las dos caras).
//  · Translucidez: la luz directa que atraviesa la hoja hacia la cámara (contraluz) + difusa "envuelta".
//  · Variación de color por instancia (instanceColor, lo pone props.js), por rama (fase del atributo _veg) y por
//    zonas de la copa (ruido 3D de baja frecuencia en el mundo, por vértice): manchas más cálidas/claras y más
//    frías/oscuras que rompen el tono uniforme de la copa a media distancia.
//  · Bordes sin dientes de sierra: alfa "afilado" (α−0.5)/fwidth(α) con compensación de mip; con TRAA el umbral
//    se tiembla por píxel y por fotograma (ruido de gradiente entrelazado) y el TRAA lo integra como cobertura
//    parcial (equivalente temporal del alpha-to-coverage, que aquí no existe porque la escena no usa MSAA). Sin
//    TRAA (Baja) el umbral es 0,5 fijo.
//  · Sombras con alfa: el pase de sombras de three usa colorNode.a con material.alphaTest (0,5).
//  · Viento en el vertex shader: flexión del conjunto (peso por altura), balanceo de ramas (fase por rama) y
//    aleteo de hojas (a lo largo de la normal), con ráfagas que recorren el mapa. Pesos en el atributo _wind.
//  · Cambio al impostor (impostors.js): `lejania(rango)` dice, píxel a píxel, cuánto toca ya de impostor; aquí se quitan esos
//    píxeles con el mismo tramado con el que allí se ponen.
import * as THREE from 'three/webgpu';
import {
  Fn, float, vec2, vec3, vec4, attribute, texture, uv, positionLocal, positionGeometry, normalLocal, positionPrevious,
  normalViewGeometry, positionView, positionViewDirection, normalView, dFdx, dFdy, fwidth, max, mix, sin, dot,
  pow, log2, screenCoordinate, interleavedGradientNoise, diffuseContribution, specularColorBlended, specularF90,
  roughness, BRDF_GGX, BRDF_Lambert, diffuseColor, positionWorld, vertexStage, mx_noise_float, DFGLUT, specularColor,
  reflectVector, smoothstep, property, length, clamp,
} from 'three/tsl';
import { comun } from '../render/comun.js';
import { LevelMaterial } from './materials.js';
import { normalTexel } from '../core/TextureCompressor.js';

// ?folamb=0: ambiente de las hojas sin la corrección de Fresnel/horizonte (solo para medir su coste en A/B)
const FOL_AMB = !/[?&]folamb=0\b/.test(globalThis.location?.search || '');

// Ajustes por especie: envoltura de la difusa, translucidez (color relativo al albedo) y brillo.
export const SPECIES = {
  citrus: { wrap: 0.35, trans: [1.08, 1.15, 0.38], transK: 1.25, rough: 1.0, normalScale: 0.6, albedo: 0.92, tone: 1.25, cob: [0.012, -0.004] },
  pittosporum: { wrap: 0.35, trans: [1.08, 1.15, 0.38], transK: 1.0, rough: 1.0, normalScale: 0.55, albedo: 0.95, cob: [-0.023, 0.005] },
  boxwood: { wrap: 0.3, trans: [1.08, 1.15, 0.6], transK: 0.8, rough: 1.1, normalScale: 0.5, albedo: 1.0, cob: [0.014, -0.006] },
  geranium: { wrap: 0.4, trans: [1.08, 1.15, 0.4], transK: 1.1, rough: 1.1, normalScale: 0.55, albedo: 1.1, cob: [-0.025, 0.008] },
  gitanilla: { wrap: 0.4, trans: [1.08, 1.15, 0.4], transK: 1.1, rough: 1.0, normalScale: 0.55, albedo: 1.1, cob: [-0.031, 0.01] },
  // flora de Albanchez (props/dryland.py)
  almond: { wrap: 0.35, trans: [1.08, 1.15, 0.38], transK: 1.0, rough: 1.0, normalScale: 0.5, albedo: 1.0, cob: [-0.012, 0.008] },
  olive: { wrap: 0.3, trans: [1.08, 1.05, 0.6], transK: 0.6, rough: 1.15, normalScale: 0.45, albedo: 1.0, tone: 0.7, cob: [-0.048, 0.017] },
  fig: { wrap: 0.35, trans: [1.08, 1.15, 0.38], transK: 1.1, rough: 1.05, normalScale: 0.6, albedo: 0.95, cob: [-0.006, 0.004] },
  vine: { wrap: 0.35, trans: [1.08, 1.15, 0.38], transK: 1.1, rough: 1.0, normalScale: 0.55, albedo: 1.0, cob: [-0.027, 0.011] },
  bougainvillea: { wrap: 0.4, trans: [1.08, 1.1, 0.6], transK: 1.0, rough: 1.0, normalScale: 0.5, albedo: 1.05, cob: [-0.013, 0.004] },
  esparto: { wrap: 0.45, trans: [1.08, 1, 0.6], transK: 0.7, rough: 1.1, normalScale: 0.3, albedo: 1.0, cob: [-0.007, 0.015] },
  scrub: { wrap: 0.35, trans: [1.08, 1.05, 0.6], transK: 0.5, rough: 1.15, normalScale: 0.4, albedo: 1.0, cob: [-0.053, 0.029] },
  mulberry: { wrap: 0.35, trans: [1.08, 1.15, 0.38], transK: 1.1, rough: 0.95, normalScale: 0.6, albedo: 0.95, cob: [0.007, -0.002] },
  plaza: { wrap: 0.35, trans: [1.08, 1.15, 0.38], transK: 1.0, rough: 1.0, normalScale: 0.5, albedo: 1.0, cob: [0.012, -0.004] },
  // agujas de pino carrasco: más gruesas y cerosas, transmiten menos luz
  pine: { wrap: 0.3, trans: [1.08, 1.05, 0.38], transK: 0.55, rough: 0.95, normalScale: 0.4, albedo: 1.0, tone: 0.8, cob: [-0.016, 0.007] },
  basil: { wrap: 0.4, trans: [1.08, 1.15, 0.38], transK: 1.2, rough: 0.9, normalScale: 0.5, albedo: 1.0, cob: [-0.01, 0.002] },
  tuft: { wrap: 0.45, trans: [1.08, 1, 0.6], transK: 0.7, rough: 1.1, normalScale: 0.3, albedo: 1.05, cob: [-0.031, 0.014] },
  garden: { wrap: 0.4, trans: [1.08, 1.15, 0.38], transK: 1.0, rough: 0.95, normalScale: 0.55, albedo: 1.05, cob: [-0.011, 0.003] },
  default: { wrap: 0.35, trans: [1.08, 1.15, 0.38], transK: 1.0, rough: 1.0, normalScale: 0.55, albedo: 1.0 },
};

/** sesgo de mipmap de las hojas cuando hay TRAA */
const FINO = -0.7;

/** Las hojas del otro lado de la copa (vistas por los huecos) tienen la normal doblada de espaldas a la cámara:
 *  con N·V < 0 el Fresnel del especular se dispara (tarjetas blanquecinas). Se lleva la normal al hemisferio
 *  visible lo justo (N·V >= 0,1) sin tocar las que ya miran a la cámara. */
const visibleHemisphere = (n) => {
  const V = positionView.negate().normalize();
  return n.add(V.mul(max(float(0), float(0.1).sub(n.dot(V))))).normalize();
};

const dPx = /*@__PURE__*/ property('vec3', 'hojaDPx'), dPy = /*@__PURE__*/ property('vec3', 'hojaDPy');
const dUx = /*@__PURE__*/ property('vec2', 'hojaDUx'), dUy = /*@__PURE__*/ property('vec2', 'hojaDUy');

export class FoliageLightingModel extends THREE.PhysicalLightingModel {
  constructor(params) {
    super();
    this.fp = params;
  }

  direct({ lightDirection, lightColor, reflectedLight }) {
    const N = normalView;
    const L = lightDirection;
    const V = positionViewDirection;
    if (this.fp.solHoja) lightColor = lightColor.mul(this.fp.solHoja);
    const ndl = N.dot(L);
    const leafK = this.fp.leafK ?? float(1);
    const w = float(this.fp.wrap).mul(leafK);
    // difusa envuelta (wrap lighting): suaviza el terminador sobre la copa con normales dobladas
    const wrapped = ndl.add(w).div(w.add(1)).max(0);
    reflectedLight.directDiffuse.addAssign(lightColor.mul(wrapped).mul(BRDF_Lambert({ diffuseColor: diffuseContribution })));
    // especular GGX con el N·L real (brillo de las hojas cerosas)
    // (el brillo directo usa su propia rugosidad: la del material se mantiene >= 0,62 para que el SSR no trace hojas)
    // mirando hacia el sol, la normal doblada (la misma en toda la rama) queda rasante y toda la copa se ponía blanca, como nevada: en
    // una copa de verdad cada hoja mira a un lado y a contraluz solo brillan unas pocas
    const VdL = V.dot(L.negate()).clamp();
    const deCara = smoothstep(0.0, 0.7, VdL).mul(leafK).mul(this.fp.leafSun ?? float(0)).oneMinus();
    reflectedLight.directSpecular.addAssign(
      lightColor.mul(ndl.clamp()).mul(deCara).mul(BRDF_GGX({ lightDirection: L, f0: specularColorBlended, f90: specularF90, roughness: this.fp.gloss ?? roughness })),
    );
    // translucidez: luz que atraviesa la hoja hacia el ojo (contraluz) y la que llega por detrás de la copa
    // (difusa transmitida, lambertiana por detrás, + lóbulo hacia delante; normalizada como la difusa: 1/π.
    //  Una hoja a contraluz pleno queda ~1,5x más clara que a favor de luz, nunca quemada)
    const back = N.dot(L.negate()).clamp().mul(0.6).add(pow(VdL, float(4)).mul(0.9));
    reflectedLight.directDiffuse.addAssign(
      lightColor.mul(back).mul(leafK).mul(this.fp.transK).mul(BRDF_Lambert({ diffuseColor: diffuseContribution })).mul(this.fp.transTint),
    );
  }

  /** Ambiente (cielo / sondas). La normal doblada de la tarjeta apunta hacia fuera de la copa y no es la de cada
   *  hoja: en el contorno de la copa queda rasante a la vista (N·V ≈ 0,1) y el Fresnel del cielo (F90 = 1) pintaba
   *  todo el borde de un ribete azul grisáceo «escarchado» y le quitaba esa energía a la difusa. En una copa real
   *  las hojas miran en todas direcciones (N·V medio ≈ 0,5) y el brillo del cielo sale en hojas sueltas. En las
   *  hojas (no en tronco, fruta ni maceta) el término DFG del ambiente usa N·V >= leafNV.
   *  Además, el especular del ambiente de las hojas es el cielo abierto (sin sondas: envProbes = false), pero lo que
   *  una hoja refleja cerca del horizonte son fachadas, otras copas o el monte, no cielo azul: el reflejo se
   *  ocluye según lo que suba el vector reflejado (pleno por encima de ~35°, 20 % en el horizonte). */
  indirect(builder) {
    if (!FOL_AMB) return super.indirect(builder);
    const leafK = this.fp.leafK ?? float(1);
    const nv = normalView.dot(positionViewDirection).clamp();
    this.dfg = DFGLUT({ roughness, dotNV: mix(nv, nv.max(this.fp.leafNV ?? float(0)), leafK) }).toConst('dfgFoliage');
    this.totalScatteringDielectric = this.computeMultiscattering(specularF90, specularColor, this.iridescenceF0Dielectric)
      .toVar('totalScatteringFoliage');
    super.indirect(builder);
    const horizon = mix(float(1), smoothstep(-0.05, 0.6, reflectVector.y).mul(0.8).add(0.2), this.fp.leafHorizon ?? float(1));
    const k = horizon.mul(this.fp.leafSpec ?? float(1));
    builder.context.reflectedLight.indirectSpecular.mulAssign(mix(float(1), k, leafK));
  }
}

export class FoliageMaterial extends LevelMaterial {
  static get type() {
    return 'FoliageMaterial';
  }

  constructor(params) {
    super();
    this.foliageParams = params;
    this.isFoliageMaterial = true;
  }

  /** Derivadas para el relieve, antes del recorte por alfa: después salen mal en el canto de cada hoja. */
  setupDiffuseColor(builder) {
    this.derivadas?.();
    super.setupDiffuseColor(builder);
  }

  setupLightingModel() {
    return new FoliageLightingModel(this.foliageParams);
  }
}

/**
 * Gestor de follaje: uniforms globales (viento, tiempo, tramado) y fábrica de materiales.
 * Un único grafo de nodos para todas las especies (mismos programas de shader); las texturas del atlas se
 * comparten entre GLBs de la misma especie.
 */
/** sinAO = [luz ambiente, sol de lejos, desde, hasta (m)]: lo que les queda a las hojas en las calidades sin oclusión en pantalla (ficha del mapa, look.hojasSinAO); sin él, como siempre. */
export function createFoliage(engine, { sinAO = null } = {}) {
  const uTime = comun(0);
  const uTimePrev = comun(0);
  const uFrame = comun(0);
  const uDither = comun(1);
  const uTone = comun(1); // amplitud global de las manchas de tono de la copa (0 = sin manchas; depuración A/B)
  const uLeafNV = comun(0.5); // N·V mínimo del Fresnel del ambiente en las hojas (0 = el de la tarjeta; A/B)
  const uLeafSpec = comun(1); // escala del especular del ambiente en las hojas (depuración A/B)
  const uLeafHorizon = comun(1); // oclusión del horizonte en el reflejo del cielo de las hojas (0 = sin; A/B)
  const uLeafNat = comun(1); // verde natural (ver colorNode; 0 = el de la textura; A/B)
  const uFino = comun(0); // sesgo de mipmap de las hojas con TRAA (lo limpia él): de media distancia se siguen viendo hojas
  const uLeafSun = comun(0.75); // cuánto se apaga el brillo del sol en las hojas mirando hacia él (0 = nada; A/B)
  const uSinAO = sinAO && comun(1), uSinSol = sinAO && comun(1); // oclusión fija de la copa donde no hay AO en pantalla
  const uLeafBack = comun(1); // luz de rebote transmitida por la hoja (0 = sin; A/B)
  const uWindDir = comun(new THREE.Vector2(0.8, 0.6).normalize());
  const uStrength = comun(1);
  const uMainAmp = comun(0.075); // m en la copa de un árbol (peso _wind.x = 1)
  const uBranchAmp = comun(0.035);
  const uFlutterAmp = comun(0.014);
  // cambio al impostor: cámara del jugador (no la de cada pase) y zoom de la mira (1 = 80° de campo en vertical)
  const uCam = comun(new THREE.Vector3(0, 1e6, 0));
  const uZoom = comun(1);
  const ruido = interleavedGradientNoise(screenCoordinate.xy.add(vec2(uFrame.mul(5.588238), uFrame.mul(5.588238))));
  /** Parte (0-1) que ya le toca al impostor en este píxel. `rango` = uniform vec2: distancias (m) de principio y fin. */
  const lejania = (rango) => smoothstep(rango.x, rango.y, length(positionWorld.xz.sub(uCam.xz)).mul(uZoom));
  /** Lo mismo para un material opaco: máscara de los píxeles que siguen siendo de la planta de verdad. */
  const mascaraLejos = (rango) => ruido.lessThan(lejania(rango).oneMinus());

  // Viento: posición instanciada (espacio del InstancedMesh = mundo) + desplazamiento. El mismo desplazamiento
  // evaluado con el tiempo del fotograma anterior va a positionPrevious: el TRAA recibe la velocidad real de cada
  // hoja (sin eso reproyecta las hojas como si estuvieran quietas y las emborrona).
  const windDisp = (p, t, w, veg) => {
    const along = dot(p.xz, uWindDir);
    // ráfagas que viajan en la dirección del viento (~40 m de longitud de onda) + componente lenta
    const gust = sin(t.mul(0.55).sub(along.mul(0.16))).mul(0.5).add(0.5)
      .mul(sin(t.mul(0.21).add(p.x.mul(0.031)).add(p.z.mul(0.027))).mul(0.3).add(0.7));
    const strength = uStrength.mul(gust.mul(0.85).add(0.35));
    const main = sin(t.mul(1.1).sub(along.mul(0.35))).mul(0.35)
      .add(sin(t.mul(2.37).sub(along.mul(0.5))).mul(0.12)).add(0.5);
    const dir3 = vec3(uWindDir.x, 0, uWindDir.y);
    const ph = veg.x.mul(6.2832);
    const br = sin(t.mul(2.7).add(ph)).mul(0.6).add(sin(t.mul(4.3).add(ph.mul(1.7))).mul(0.4));
    const fl = sin(t.mul(10.5).add(ph.mul(7.0)).add(dot(positionGeometry, vec3(7.1, 5.3, 6.7))));
    return dir3.mul(main.mul(w.x).mul(uMainAmp))
      .add(vec3(uWindDir.x.mul(0.6), 0.45, uWindDir.y.mul(0.6)).mul(br.mul(w.y).mul(uBranchAmp)))
      .add(normalLocal.mul(fl.mul(w.z).mul(uFlutterAmp)))
      .mul(strength);
  };
  const windPosition = Fn((builder) => {
    const w = attribute('_wind', 'vec3');
    const veg = attribute('_veg', 'vec2');
    const p = positionLocal;
    // assign y no addAssign: props.js reordena las instancias y la matriz anterior de este hueco puede ser la de otra planta
    if (builder.needsPreviousData?.()) positionPrevious.assign(p.add(windDisp(p, uTimePrev, w, veg)));
    return p.add(windDisp(p, uTime, w, veg));
  })();

  /** Lo mismo para una maceta suelta que cae o rueda: lo de antes sale de su matriz de antes (three ya la ha aplicado a positionPrevious). */
  const vientoMovil = Fn((builder) => {
    const w = attribute('_wind', 'vec3'), veg = attribute('_veg', 'vec2'), p = positionLocal;
    if (builder.needsPreviousData?.()) positionPrevious.assign(positionPrevious.add(windDisp(positionPrevious, uTimePrev, w, veg)));
    return p.add(windDisp(p, uTime, w, veg));
  })();

  const texCache = new Map(); // especie -> { map, normalMap, ormMap }
  const matCache = new Map();

  function sharedTextures(species, src) {
    const own = { map: src.map, normalMap: src.normalMap, ormMap: src.roughnessMap || src.metalnessMap || src.aoMap };
    const prev = texCache.get(species);
    if (!prev) {
      texCache.set(species, own);
      return own;
    }
    // misma especie en otro GLB: reutiliza las texturas ya cargadas y libera las duplicadas
    for (const k of ['map', 'normalMap', 'ormMap']) if (own[k] && own[k] !== prev[k]) own[k].dispose();
    return prev;
  }

  /**
   * Material de un prop de vegetación. `solid` (opcional) = material glTF de la parte opaca del mismo prop
   * (corteza, fruta, maceta, tierra): props.js la funde en la MISMA malla (mergeParts) y se distingue por
   * _veg.y >= 2 (AO + 2). Así cada LOD de cada prop es un único draw call en cada pase (vista + 4 cascadas).
   * El grafo es idéntico con o sin parte opaca (texturas de relleno) -> un solo programa para toda la vegetación.
   * `rango` (uniform vec2): distancias del cambio al impostor, si la planta lo tiene.
   * `posicion`: nodo de posición propio (los trozos de una maceta rota, sueltos/Trozos.js, o vientoMovil) en vez del viento; no se comparte.
   */
  function foliageMaterial(src, species, envDiffuse, solid = null, rango = null, posicion = null) {
    const key = species + '|' + src.uuid + '|' + (solid ? solid.uuid : '-');
    if (!posicion && matCache.has(key)) return matCache.get(key);
    // los modelos de costa traen los ajustes de su hoja en el propio material (extras.follaje) y comparten un atlas (`atlas`)
    const sp = src.userData?.follaje ? { ...SPECIES.default, ...src.userData.follaje } : SPECIES[species] || SPECIES.default;
    const tx = sharedTextures(sp.atlas || species, src);
    const sx = {
      map: solid?.map || tx.map,
      normalMap: solid?.normalMap || tx.normalMap,
      ormMap: solid?.roughnessMap || solid?.metalnessMap || solid?.aoMap || tx.ormMap,
    };
    const veg = attribute('_veg', 'vec2');
    const sf = veg.y.greaterThanEqual(1.5).select(float(1), float(0)); // 1 = parte opaca
    const leafK = float(1).sub(sf);
    const m = new FoliageMaterial({
      wrap: sp.wrap, transK: sp.transK, transTint: vec3(...sp.trans), leafK,
      leafNV: uLeafNV, leafSpec: uLeafSpec, leafHorizon: uLeafHorizon, leafSun: uLeafSun,
    });
    m.name = src.name + (solid ? '+' + solid.name : '');
    m.envDiffuseNode = envDiffuse;
    // de cerca las hojas se dan sombra unas a otras; donde acaban las sombras de verdad (en Baja, pronto), la copa entera se quedaba al sol, pálida
    if (sinAO) m.foliageParams.solHoja = mix(float(1), uSinSol, smoothstep(float(sinAO[2] ?? 18), float(sinAO[3] ?? 40), length(positionView)).mul(leafK));
    // luz de rebote que atraviesa la hoja (LightGrid): el mismo reparto que el sol transmitido de direct()
    m.leafBack = vec3(...sp.trans).mul(sp.transK * 0.6).mul(leafK).mul(uLeafBack);
    if (sinAO) m.leafBack = m.leafBack.mul(uSinAO);
    m.side = THREE.DoubleSide;
    m.alphaTest = 0.5; // pase de sombras (y referencia del umbral)

    const vUv = uv();
    const tex = texture(tx.map, vUv).bias(uFino);
    const stex = texture(sx.map, vUv);
    // compensación de mip: el alfa medio de los mips bajos cae y las copas lejanas se vaciarían
    const size = tx.map.image ? vec2(tx.map.image.width || 1024, tx.map.image.height || 1024) : vec2(1024, 1024);
    const st = vUv.mul(size);
    const dx = dFdx(st);
    const dy = dFdy(st);
    const mip = max(float(0), log2(max(dot(dx, dx), dot(dy, dy))).mul(0.5));
    const m1 = clamp(mip.add(uFino), 0, 6.5), cob = sp.cob ?? [0, 0];
    const alpha = mix(tex.a.mul(m1.mul(m1.mul(cob[1]).add(cob[0])).add(1)), float(1), sf);
    // variación por racimo (fase) sobre el tinte por instancia (instanceColor, multiplica después)
    const vary0 = mix(vec3(0.66, 0.71, 0.59), vec3(0.86, 0.85, 0.79), veg.x).mul(sp.albedo ?? 1);
    // manchas de la copa (~1 m): c > 0 más cálida y clara (brotes al sol), c < 0 más fría y oscura. Por vértice
    // (las tarjetas son pequeñas: el ruido interpolado no se nota) y con la posición del mundo, distinta por árbol
    const c = vertexStage(mx_noise_float(positionWorld.mul(1.15))).mul(uTone).mul(sp.tone ?? 1).mul(leafK);
    const vary = vary0.mul(vec3(c.mul(0.18).add(1), c.mul(0.09).add(1), c.mul(-0.16).add(1))).mul(c.mul(0.4).add(1));
    const solidCol = solid?.color ? vec3(solid.color.r, solid.color.g, solid.color.b) : vec3(1, 1, 1);
    // Verde natural. Una hoja real refleja también rojo y azul (rojo ≈ 0,55-0,7 del verde, azul ≈ 0,2-0,4, medido en fotos de
    // calle); varias texturas del atlas traían 0,3 y 0,1, y tras el contraste de la imagen quedaba un verde de plástico (S 0,95 frente
    // a 0,7). Solo sube lo que falta: flores, frutos y hojas que ya son naturales no cambian.
    const verde = smoothstep(0.0, 0.03, tex.g.sub(max(tex.r, tex.b))).mul(uLeafNat).mul(0.85);
    const hoja = vec3(
      tex.r.add(max(float(0), tex.g.mul(0.6).sub(tex.r)).mul(verde)),
      tex.g.mul(verde.mul(-0.1).add(1)),
      tex.b.add(max(float(0), tex.g.mul(0.3).sub(tex.b)).mul(verde)),
    );
    m.colorNode = vec4(mix(hoja.mul(vary), stex.rgb.mul(solidCol), sf), alpha);
    // umbral: 0,5 (sin TRAA) o tramado temporal dentro de la franja de 1 px del borde (con TRAA)
    // (con impostor: los píxeles que ya son suyos se quitan; los que quedan reparten el ruido otra vez entre 0 y 1)
    const queda = rango ? lejania(rango).oneMinus() : float(1);
    const thr = mix(float(0.5), rango ? ruido.div(max(queda, 1e-3)) : ruido, uDither);
    const umbral = float(0.5).add(thr.sub(0.5).mul(fwidth(diffuseColor.a).max(1e-4)));
    m.alphaTestNode = rango ? ruido.lessThan(queda).select(umbral, float(9)) : umbral;
    // normal: perturbación del mapa de normales sobre la normal doblada SIN invertir en la cara trasera
    // (TBN por derivadas; las dos texturas se muestrean siempre: nada de muestreos en flujo no uniforme)
    const nA = tx.normalMap || sx.normalMap || tx.map, nB = sx.normalMap || tx.normalMap || tx.map;
    const nTex = mix(normalTexel(texture(nA, vUv).bias(uFino), nA), normalTexel(texture(nB, vUv), nB), sf).mul(2).sub(1);
    const hasN = tx.normalMap || sx.normalMap ? 1 : 0;
    const nScale = mix(float(sp.normalScale * (tx.normalMap ? 1 : 0)), float((solid?.normalScale?.x ?? 1) * (solid?.normalMap ? 1 : 0)), sf).mul(hasN);
    m.derivadas = () => { dPx.assign(dFdx(positionView)); dPy.assign(dFdy(positionView)); dUx.assign(dFdx(vUv)); dUy.assign(dFdy(vUv)); };
    m.normalNode = Fn(() => {
      const N = normalViewGeometry;
      const q0 = dPx, q1 = dPy, st0 = dUx, st1 = dUy;
      const q1perp = q1.cross(N);
      const q0perp = N.cross(q0);
      const T = q1perp.mul(st0.x).add(q0perp.mul(st1.x));
      const B = q1perp.mul(st0.y).add(q0perp.mul(st1.y));
      const det = max(T.dot(T), B.dot(B)).max(1e-12);
      const s = det.inverseSqrt();
      // glTF: v hacia abajo en la imagen -> se invierte Y (como hace GLTFLoader con tangentes derivadas)
      const nz = nScale.greaterThan(0).select(nTex.z, float(1));
      const n = T.mul(nTex.x.mul(nScale).mul(s)).add(B.mul(nTex.y.mul(nScale).mul(s)).negate()).add(N.mul(nz)).normalize();
      return visibleHemisphere(n);
    })();
    // rugosidad: la del material (IBL especular y destino 'metalrough' del SSR) >= 0,64 = ni hojas ni corteza
    // trazan SSR; el brillo del sol (GGX directo) usa la rugosidad real (hoja cerosa del naranjo)
    const orm = texture(tx.ormMap || sx.ormMap || tx.map, vUv);
    const sorm = texture(sx.ormMap || tx.ormMap || tx.map, vUv);
    const rLeaf = tx.ormMap ? orm.g.mul(sp.rough).add(0.12) : float(0.7);
    const rSolid = sx.ormMap && solid ? sorm.g.mul(solid.roughness ?? 1) : float(solid?.roughness ?? 0.85);
    const r = mix(rLeaf, rSolid, sf);
    m.foliageParams.gloss = r.clamp(0.4, 1);
    m.roughnessNode = r.max(0.64).min(1);
    const aoLeaf = tx.ormMap ? orm.r : float(1);
    // de lo roto se ve lo que antes tapaban el tiesto y la planta, que en la textura viene casi negro
    const aoSolid = solid?.aoMap ? (posicion && posicion !== vientoMovil ? sorm.r.max(0.85) : sorm.r) : float(1);
    m.aoNode = mix(aoLeaf, aoSolid, sf).mul(veg.y.sub(sf.mul(2)));
    if (sinAO) m.aoNode = m.aoNode.mul(mix(uSinAO, float(1), sf));
    m.metalnessNode = float(0);
    m.positionNode = posicion ?? windPosition;
    m.userData.foliage = species;
    // sin sondas de reflexión (src/render/ReflectionProbes.js): hoja rugosa (≥ 0,64) con mucho sobredibujado; el
    // especular de la sonda apenas se ve y cuesta 4 muestras cúbicas por fragmento. Cielo de siempre.
    m.userData.envProbes = false;
    if (!posicion) matCache.set(key, m);
    return m;
  }

  /**
   * Funde la parte de follaje y las partes opacas de un LOD en una sola geometría (transformaciones locales
   * aplicadas). Atributos: position, normal, uv, _wind, _veg; la parte opaca lleva _veg.y = AO + 2.
   * Devuelve null si algún atributo imprescindible falta.
   */
  function mergeParts(parts) {
    const names = { position: 3, normal: 3, uv: 2, _wind: 3, _veg: 2 };
    let nv = 0;
    let ni = 0;
    for (const { mesh } of parts) {
      const g = mesh.geometry;
      if (!g.attributes.position || !g.attributes.normal || !g.attributes.uv) return null;
      nv += g.attributes.position.count;
      ni += g.index ? g.index.count : g.attributes.position.count;
    }
    const out = {};
    for (const k in names) out[k] = new Float32Array(nv * names[k]);
    const index = nv > 65535 ? new Uint32Array(ni) : new Uint16Array(ni);
    const v = new THREE.Vector3();
    const nm = new THREE.Matrix3();
    let ov = 0;
    let oi = 0;
    for (const { mesh, local, solid } of parts) {
      const g = mesh.geometry;
      prepareGeometry(g, { foliage: !solid });
      nm.getNormalMatrix(local);
      const n = g.attributes.position.count;
      const A = g.attributes;
      for (let i = 0; i < n; i++) {
        v.fromBufferAttribute(A.position, i).applyMatrix4(local);
        out.position.set([v.x, v.y, v.z], (ov + i) * 3);
        v.fromBufferAttribute(A.normal, i).applyMatrix3(nm).normalize();
        out.normal.set([v.x, v.y, v.z], (ov + i) * 3);
        out.uv.set([A.uv.getX(i), A.uv.getY(i)], (ov + i) * 2);
        out._wind.set([A._wind.getX(i), A._wind.getY(i), A._wind.getZ(i)], (ov + i) * 3);
        out._veg.set([A._veg.getX(i), Math.min(1, A._veg.getY(i)) + (solid ? 2 : 0)], (ov + i) * 2);
      }
      if (g.index) for (let i = 0; i < g.index.count; i++) index[oi + i] = g.index.getX(i) + ov;
      else for (let i = 0; i < n; i++) index[oi + i] = i + ov;
      ov += n;
      oi += g.index ? g.index.count : n;
    }
    const geo = new THREE.BufferGeometry();
    for (const k in names) geo.setAttribute(k, new THREE.BufferAttribute(out[k], names[k]));
    geo.setIndex(new THREE.BufferAttribute(index, 1));
    geo.computeBoundingSphere();
    geo.computeBoundingBox();
    return geo;
  }

  /** Corteza / maceta de un prop de vegetación: mismo viento (las ramas siguen a las hojas). */
  function applyWind(mat) {
    mat.positionNode = windPosition;
    return mat;
  }

  /** Garantiza los atributos de viento (ceros si el GLB no los trae) y quita las tangentes del follaje. */
  function prepareGeometry(geo, { foliage = false } = {}) {
    const n = geo.attributes.position.count;
    if (!geo.attributes._wind) geo.setAttribute('_wind', new THREE.BufferAttribute(new Float32Array(n * 3), 3));
    if (!geo.attributes._veg) {
      const a = new Float32Array(n * 2);
      for (let i = 0; i < n; i++) a[i * 2 + 1] = 1;
      geo.setAttribute('_veg', new THREE.BufferAttribute(a, 2));
    }
    if (foliage && geo.attributes.tangent) geo.deleteAttribute('tangent');
    return geo;
  }

  /** Tinte por instancia (determinista por posición): brillo ±12 % y desplazamiento amarillo/azulado. */
  function instanceTint(x, z, out = new THREE.Color()) {
    const h = (a, b) => {
      const s = Math.sin(a * 127.1 + b * 311.7) * 43758.5453;
      return s - Math.floor(s);
    };
    const b = 0.88 + 0.24 * h(x, z);
    const y = (h(z + 3.1, x - 1.7) - 0.5) * 0.14;
    return out.setRGB(b * (1 + y), b, b * (1 - y * 1.6));
  }

  let frame = 0;
  function update(dt) {
    uTimePrev.value = uTime.value;
    uTime.value += Math.min(dt, 0.1);
    frame = (frame + 1) % 64;
    uDither.value = engine?.pipeline?.preset?.traa ? 1 : 0;
    uFino.value = uDither.value * FINO;
    if (sinAO) { const p = engine?.pipeline?.preset, falta = !!p && !p.ao && !p.ssgi; uSinAO.value = falta ? sinAO[0] : 1; uSinSol.value = falta ? sinAO[1] : 1; }
    uFrame.value = uDither.value ? frame : 0; // sin TRAA nadie promedia el tramado: quieto, o parpadea
  }

  return {
    uniforms: { uTime, uTimePrev, uFrame, uDither, uTone, uLeafNV, uLeafSpec, uLeafHorizon, uLeafNat, uLeafBack, uFino, uLeafSun, uWindDir, uStrength, uMainAmp, uBranchAmp, uFlutterAmp, uCam, uZoom },
    foliageMaterial, vientoMovil, mascaraLejos, mergeParts, applyWind, prepareGeometry, instanceTint, update,
  };
}
