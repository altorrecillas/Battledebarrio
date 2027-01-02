// Materiales del nivel (TSL). Los nombres de material del GLB son "<mat>.<modo>":
//   modo 'lm' → luz indirecta horneada en un lightmap (uv1)
//   modo 'vc' → luz indirecta horneada por vértice (atributo _light)
//   modo 'nb' → sin horneado (IBL difuso en tiempo real)
// UV0 está en metros: la textura se repite cada `tile` metros (materials.json).
// COLOR_0 = tinte lineal del albedo (pintura de fachada...); su alfa es un parámetro por material.
//
// Definición de superficie (docs/assets/WORLD.md → «Definición»):
//   · texturas 2K de foto (4K de origen) con normal JPEG 4:4:4 y ORM (B = altura si hay parallax);
//   · textura de DETALLE por familia (make_detail.py), repetida cada 0,3-0,5 m y mezclada hasta ~12 m:
//     micro-normal + cresta/cavidad (albedo y rugosidad);
//   · PARALLAX OCCLUSION MAPPING (adoquín, losas, piedra, ladrillo, terraza) con autosombra del sol,
//     solo en modo 'lm' y hasta `pomFar` metros; muestreo con gradientes explícitos (sin costuras de mip).
//   · DESGASTE (modo 'lm', muros y suelos): mapa <map>_wear.webp en el UV1 del lightmap (R suciedad,
//     G chorretones, B humedad en muros / mojado en suelos; tools/world/blender/wearmask.py) roto con un ruido
//     de 2 mm/px (detail/grunge.jpg) por umbral → bordes nítidos; charcos con agua plana (rugosidad 0,06,
//     opaca: la recoge el SSR) que llenan primero las juntas (altura del ORM); chicles en aceras.
// Materiales de los mapas de costa (mp_*, tools/world/matlib_mp_*.py): 14 texturas por sombreador sin contar las sondas de reflexión
// (color, normal, ORM, detalle, desgaste, lightmap, cuatro sombras, contacto, SSR, cielo y DFG). Campos propios de sus fichas:
//   celdas [columnas, hiladas] (aparejo 0.5) → cada losa lee una pieza cualquiera de la textura; capa { color, rough } → pintura que se
//   gasta (COLOR_0.a = la que queda, ORM.b = orden); umbral → marcas viales (alfa = orden de desgaste); arena: false → sin arena;
//   ormB 'luz' + translucido (+ doble) → tela; alfa 'emision' → rótulos. En los demás suelos COLOR_0.a = 1 limpio … 0 tapado de arena.
// Calidad: low = nada; medium = detalle + desgaste; high = + POM 16 pasos + autosombra; ultra = 24 pasos.
// Medidas A/B: ?wmat=-detail,-pom,-pomshadow,-wear,-window (lo de detrás de los cristales)
import * as THREE from 'three/webgpu';
import {
  texture, uv, attribute, vec2, vec3, vec4, float, normalMap, positionWorld, smoothstep, mix, clamp,
  max, min, fract, sin, dot, step, Fn, normalWorld, abs, pow, cameraPosition, length, time,
  dFdx, dFdy, cross, normalize, log2, exp2, transformNormalToView, select, frontFacing,
  property, If, Loop, Break, TBNViewMatrix, positionView, positionViewDirection, normalViewGeometry, inverseSqrt,
  normalWorldGeometry, floor, fwidth, positionLocal, positionPrevious, deltaTime, mod, normalView, diffuseContribution, BRDF_Lambert,
} from 'three/tsl';
import { comun } from '../render/comun.js';
import { poolMaterial, jetMaterial } from './water.js';

import { probeSpecularOcclusion } from '../render/ReflectionProbes.js';
import { normalTexel } from '../core/TextureCompressor.js';
import { terrainMaterial } from './farTerrain.js';

const BASE = import.meta.env.BASE_URL || '/';
export const TEX_URL = BASE + 'assets/env/textures/';

/** Entorno con la parte difusa escalable (con luz horneada el IBL solo aporta especular) y la especular
 *  ocluida por la visibilidad de cielo horneada (una calle estrecha en sombra no refleja el cielo entero). */
export class BakedEnvNode extends THREE.EnvironmentNode {
  constructor(envNode, diffuseScale, specularScale) {
    super(envNode);
    this.diffuseScale = diffuseScale;
    this.specularScale = specularScale;
  }

  setup(builder) {
    const ctx = builder.context;
    const realIrr = ctx.irradiance;
    const realRad = ctx.radiance;
    const tmpIrr = vec3(0).toVar('envIrradianceTmp');
    const tmpRad = vec3(0).toVar('envRadianceTmp');
    ctx.irradiance = tmpIrr;
    ctx.radiance = tmpRad;
    super.setup(builder);
    ctx.irradiance = realIrr;
    ctx.radiance = realRad;
    realIrr.addAssign(tmpIrr.mul(this.diffuseScale));
    // [integrador] con sonda de reflexión local (src/render/ReflectionProbes.js) el entorno ya es el del sitio:
    // la oclusión especular, pensada para el cielo, se relaja donde manda la sonda (si no, oscurece dos veces)
    realRad.addAssign(this.specularScale ? tmpRad.mul(probeSpecularOcclusion(this.specularScale)) : tmpRad);
  }
}

const LUMA = vec3(0.2126, 0.7152, 0.0722);
const SEARCH = globalThis.location?.search || '';
const DEBUG_BACKFACES = /[?&]backfaces=1/.test(SEARCH);
const WMAT = new Set((new URLSearchParams(SEARCH).get('wmat') || '').split(',').filter(Boolean));

// Rasgos de definición por calidad (presupuesto en Alta: ≤ 1,5 ms en total)
const FEATURES = {
  low: { detail: false, pom: false, pomShadow: false, wear: false, antitile: false },
  medium: { detail: true, pom: false, pomShadow: false, wear: true, antitile: true },
  high: { antitile: true, detail: true, pom: true, pomShadow: true, wear: true, pomSteps: 16, pomMinSteps: 5, pomFar: 16, shadowSteps: 6 },
  ultra: { antitile: true, detail: true, pom: true, pomShadow: true, wear: true, pomSteps: 24, pomMinSteps: 6, pomFar: 22, shadowSteps: 8 },
};

// Respuesta al desgaste por material: suciedad, chorretones, humedad (muros) o mojado (suelos), sal (eflorescencia)
const WEAR_K = {
  plaster: { dirt: 0.75, streak: 0.5, damp: 0.85, salt: 0.5 },
  plaster_old: { dirt: 0.85, streak: 0.6, damp: 1.0, salt: 0.6 },
  stone: { dirt: 0.7, streak: 0.45, damp: 0.7, salt: 0.3 },
  stone_smooth: { dirt: 0.6, streak: 0.45, damp: 0.6, salt: 0.25 },
  brick: { dirt: 0.7, streak: 0.5, damp: 0.8, salt: 0.55 },
  concrete: { dirt: 0.75, streak: 0.55, damp: 0.75, salt: 0.35 },
  cobble: { dirt: 0.8, wet: 1.0, gum: 0.04 },
  paving: { dirt: 0.75, wet: 1.0, gum: 0.14 },
  sidewalk: { dirt: 0.75, wet: 1.0, gum: 0.24 },
  asphalt: { dirt: 0.6, wet: 1.0, gum: 0.0 },
  curb: { dirt: 0.75, wet: 1.0, gum: 0.06 },
  gravel: { dirt: 0.5, wet: 0.7 },
  dirt: { dirt: 0.4, wet: 0.8 },
  concrete_floor: { dirt: 0.7, wet: 1.0 },
  tile_floor: { dirt: 0.6, wet: 1.0 },
  tile_checker: { dirt: 0.6, wet: 1.0 },
  terrace: { dirt: 0.6, wet: 0.8 },
};
const GRUNGE_TILE = 2.0;   // metros por repetición del ruido de rotura (1024 px → 2 mm/px)

/** Cobertura por umbral: env (máscara suave, baja resolución) contra n (ruido uniforme [0,1]); w = anchura
 *  relativa del borde. env 0 → 0, env 1 → 1, y en medio el ruido decide (borde nítido e irregular). */
const cover = (env, n, w) => smoothstep(n.mul(1 - w), n.mul(1 - w).add(w), env);
/** Hash 2D barato (chicles): [0,1) */
const hash21 = (c) => {
  // hash12 de Dave Hoskins (sin seno: estable en float de GPU con entradas de cientos de unidades)
  const p3 = fract(vec3(c.x, c.y, c.x).mul(0.1031));
  const q = p3.add(dot(p3, p3.yzx.add(33.33)));
  return fract(q.x.add(q.y).mul(q.z));
};

// Variables compartidas entre el color, la normal (que three construye en otro sub-build) y la luz:
// un PropertyNode se declara una vez por sombreador y aquí solo se asigna (en preSetup).
const P_UV = property('vec2', 'wUV');          // UV0 (metros) tras el parallax
const P_GX = property('vec2', 'wGX');          // gradientes de la UV de textura sin desplazar
const P_GY = property('vec2', 'wGY');
const P_DEPTH = property('float', 'wDepth');   // profundidad del impacto POM [0..1]
const P_DET = property('vec3', 'wDetail');     // muestra de la textura de detalle
const P_DFADE = property('float', 'wDetFade'); // peso del detalle (distancia · intensidad)
const P_ORM = property('vec3', 'wORM');
const P_WEAR = property('vec3', 'wWear');      // mapa de desgaste (uv1)
const P_GRG = property('vec3', 'wGrunge');     // ruido de rotura (uv0 / GRUNGE_TILE)
const P_WF = property('vec4', 'wWearF');       // suciedad, chorretón, humedad|mojado, charco (tras la rotura)
const P_WX = property('vec2', 'wWearX');       // sal (muros) o película de agua (suelos con look.mojado), chicle (suelos)
const P_ALB = property('vec4', 'wAlbedo');       // color ya leído (solo con `sano`)
const P_SANO = property('float', 'wSano');       // 1 = desconchón que en esta zona del muro no está
const P_AO = property('vec4', 'wAntiOff');     // sin repetición: desplazamientos de las dos zonas vecinas (en repeticiones)
const P_AW = property('float', 'wAntiMix');    // y mezcla entre ellas
const P_AD = property('vec2', 'wAntiDom');     // el de la zona que manda en este píxel: con él se recorre el relieve
// Materiales de los mapas de costa (mp_*, tools/world/matlib_mp_*.py)
const P_CEL = property('vec4', 'wCelda');      // por pieza del pavimento: tono, brillo, inclinación (0-1) y peso (0 de lejos)
const P_MIC = property('vec4', 'wMicro');      // detalle de muy cerca y su peso
const P_ARE = property('float', 'wArena');     // arena acumulada (0-1), tras la mezcla por altura
const P_MOJ = property('vec3', 'wMoja');       // arena mojada (ficha `moja`): oscurecida, alisada, con película de agua
const P_MAR = property('vec3', 'wMarea');      // roca a la orilla del mar (ficha `marea`): manchada y oscura, con verdín, con película de agua
// Marco tangente GEOMÉTRICO (vista) para el POM: TBNViewMatrix usa la normal final (normal map), que a su
// vez depende de la UV desplazada → dependencia circular y orden de emisión roto.
const P_T = property('vec3', 'wTan');
const P_B = property('vec3', 'wBit');
const P_N = property('vec3', 'wNrm');

/** Asigna P_T/P_B/P_N: marco cotangente por derivadas (Schüler), con la normal geométrica. */
function assignGeoFrame() {
  const uv0 = uv();
  const q0 = dFdx(positionView);
  const q1 = dFdy(positionView);
  const s0 = dFdx(uv0);
  const s1 = dFdy(uv0);
  const N = normalViewGeometry;
  const q1p = cross(q1, N);
  const q0p = cross(N, q0);
  const T = q1p.mul(s0.x).add(q0p.mul(s1.x));
  const B = q1p.mul(s0.y).add(q0p.mul(s1.y));
  const k = inverseSqrt(max(max(dot(T, T), dot(B, B)), 1e-20));
  P_T.assign(T.mul(k));
  P_B.assign(B.mul(k));
  P_N.assign(N);
}
const toTangent = (v) => vec3(dot(v, P_T), dot(v, P_B), dot(v, P_N));

/** Modelo de luz: la autosombra del relieve (POM) solo atenúa el sol directo. */
class LevelLightingModel extends THREE.PhysicalLightingModel {
  constructor(sunShadow) {
    super();
    this.sunShadow = sunShadow;
  }

  direct(data, builder) {
    if (this.sunShadow && data.lightNode?.light?.isDirectionalLight) {
      data = { ...data, lightColor: data.lightColor.mul(this.sunShadow(data.lightDirection)) };
    }
    super.direct(data, builder);
  }
}

/** Tela a contraluz: el sol que da por detrás la atraviesa (difusa) y la tiñe. */
class LonaLightingModel extends THREE.PhysicalLightingModel {
  constructor(pasa) {
    super();
    this.pasa = pasa;
  }

  direct(data, builder) {
    super.direct(data, builder);
    const detras = normalView.dot(data.lightDirection).negate().clamp();
    data.reflectedLight.directDiffuse.addAssign(data.lightColor.mul(detras).mul(this.pasa).mul(BRDF_Lambert({ diffuseColor: diffuseContribution })));
  }
}

export class LevelMaterial extends THREE.MeshStandardNodeMaterial {
  static get type() {
    return 'LevelMaterial';
  }

  constructor(params) {
    super(params);
    this.envDiffuseNode = float(1);
    this.envSpecularNode = null;
    this.preSetup = null;     // (builder) => asigna las PropertyNode compartidas
    this.sunShadow = null;    // (lightDirView) => factor de autosombra
    this.lona = null;         // parte de la luz que atraviesa la tela (mp_lona)
  }

  setupDiffuseColor(builder) {
    if (this.preSetup) this.preSetup(builder);
    super.setupDiffuseColor(builder);
  }

  setupLightingModel(builder) {
    if (this.lona) return new LonaLightingModel(this.lona);
    return this.sunShadow ? new LevelLightingModel(this.sunShadow) : super.setupLightingModel(builder);
  }

  setupEnvironment(builder) {
    let envNode = null;
    if (this.envNode) envNode = this.envNode;
    else if (builder.environmentNode) envNode = builder.environmentNode;
    return envNode ? new BakedEnvNode(envNode, this.envDiffuseNode, this.envSpecularNode) : null;
  }
}

/**
 * Lo que se ve detrás de un cristal de ventana (sin texturas ni geometría): visillo con pliegues a 7 cm o una habitación
 * oscura con el suelo que recibe algo de luz. El vidrio, además, nunca queda a plomo: cada hoja se inclina unas décimas de
 * grado y ondula un poco, así el reflejo se quiebra de una hoja a otra.
 *   · UV0 va de 0 a 1 en cada hoja; el tamaño real sale de las derivadas.
 *   · id (COLOR_0.a): 0,42–0,53 y 0,57–0,68 visillo corrido; 0,68–0,79 abierto por el centro (hojas de más de 70 cm); el
 *     resto, sin visillo. Los valores fijos que usan las piezas sueltas (0,05 0,2 0,35 0,4 0,55 0,8 0,9) quedan fuera.
 * Devuelve { color, cortina (0-1), normal (vista) }.
 */
function windowNode(id, glassTint) {
  const q = uv();
  const px = dFdx(positionWorld), py = dFdy(positionWorld);
  const tx = dFdx(q), ty = dFdy(q);
  const d0 = tx.x.mul(ty.y).sub(tx.y.mul(ty.x));
  const det = select(abs(d0).lessThan(1e-14), float(1e-14), d0);
  const Tu = px.mul(ty.y).sub(py.mul(tx.y)).div(det).toVar();                       // dP/du y dP/dv: ancho y alto de la hoja
  const Tv = py.mul(tx.x).sub(px.mul(ty.x)).div(det).toVar();
  const w = clamp(length(Tu), 0.05, 20.0), h = clamp(length(Tv), 0.05, 20.0);
  const N = normalWorldGeometry;
  const D = positionWorld.sub(cameraPosition);
  const dn = max(dot(D, N).negate(), 0.02);
  // desplazamiento en metros sobre el cristal por metro de fondo
  const sx = clamp(dot(D, Tu).div(w).div(dn), -4.0, 4.0), sy = clamp(dot(D, Tv).div(h).div(dn), -4.0, 4.0);
  // constante en toda la hoja (su centro): semilla estable
  const c = positionWorld.sub(Tu.mul(q.x.sub(0.5))).sub(Tv.mul(q.y.sub(0.5)));
  const s1 = sin(dot(c, vec3(12.7, 9.1, 7.3))), s2 = sin(dot(c, vec3(-5.9, 11.3, 14.1)));

  // --- visillo
  const x = q.x.mul(w).add(sx.mul(0.07)), y = q.y.mul(h).add(sy.mul(0.07));          // m desde la esquina de abajo
  const ph = x.mul(78.0).add(sin(x.mul(21.0).add(s1.mul(9.0))).mul(1.7)).add(sin(y.mul(2.1).add(s2.mul(5.0))).mul(0.35));
  const aa = float(1).sub(smoothstep(1.2, 3.2, fwidth(ph)));
  const fold = sin(ph).mul(0.5).add(sin(ph.mul(2.3).add(1.0)).mul(0.18)).mul(aa).add(0.5);
  const lace = step(0.42, id).mul(step(id, 0.53)).add(step(0.57, id).mul(step(id, 0.79)));
  const open = step(0.68, id).mul(step(0.7, w)).mul(float(0.16).add(s2.mul(0.05)));  // media abertura (fracción del ancho)
  const edge = abs(x.div(w).sub(0.5)).sub(open.mul(float(1.25).sub(y.div(h).mul(0.45))));
  const drawn = smoothstep(0.0, 0.012, edge).max(step(open, 0.001));
  const cortina = lace.mul(drawn).toVar();
  const cloth = mix(vec3(0.44, 0.42, 0.37), vec3(0.47, 0.47, 0.455), s1.mul(0.5).add(0.5))
    .mul(fold.mul(0.5).add(0.5))
    .mul(mix(float(0.55), float(1), smoothstep(0.0, 0.22, h.sub(y))))                // sombra del dintel
    .mul(mix(float(0.8), float(1), smoothstep(0.0, 0.05, abs(y.sub(0.09)))));        // dobladillo

  // --- habitación: suelo a 90 cm bajo el cristal, alumbrado cerca de la ventana
  const zf = q.y.mul(h).add(0.9).div(max(sy.negate(), 0.02));
  const room = glassTint.mul(exp2(zf.mul(-1.1)).mul(2.6).add(mix(float(0.6), float(1.15), q.y.oneMinus())));

  const ondas = sin(q.x.mul(w).mul(7.0).add(s2.mul(6.0))).mul(sin(q.y.mul(h).mul(4.0).add(s1.mul(6.0))));
  const n = normalize(N.add(Tu.div(w).mul(s1.mul(0.011).add(ondas.mul(0.0028)))).add(Tv.div(h).mul(s2.mul(0.009).add(ondas.mul(0.0022)))));
  return { color: mix(room, mix(room, cloth, fold.mul(0.2).add(0.78)), cortina), cortina, normal: transformNormalToView(n) };
}

/**
 * Parallax occlusion mapping en UV0 (metros). La altura está en ORM.b (1 = superficie, 0 = fondo de la
 * junta). Escribe P_UV / P_DEPTH; P_GX / P_GY deben estar asignadas antes (derivadas en flujo uniforme).
 * kd (0-1, opcional): parte del relieve que queda a la vista (la arena lo tapa).
 */
function pomNode(ormTex, tile, depthM, F, off = null, kd = null) {
  return Fn(() => {
    const uv0 = uv();
    const vts = toTangent(positionViewDirection).toVar('pomV');            // vista en espacio tangente
    const dist = positionView.z.negate();
    const fade = float(1).sub(smoothstep(F.pomFar * 0.55, F.pomFar, dist));   // 1 cerca → 0 en pomFar
    const outUV = uv0.toVar('pomOut');
    const outD = float(0).toVar('pomOutD');
    If(fade.greaterThan(0.001).and(vts.z.greaterThan(0.04)), () => {
      const h = (p) => texture(ormTex, off ? p.div(tile).add(off) : p.div(tile)).grad(P_GX, P_GY).b;
      const steps = mix(float(F.pomSteps), float(F.pomMinSteps), vts.z).mul(fade.mul(0.5).add(0.5)).max(F.pomMinSteps).floor();
      const layer = float(1).div(steps).toVar('pomLayer');
      // recorrido lateral por capa (metros); |vts.z| acotado para que a ras no se dispare
      const dUV = vts.xy.div(vts.z.max(0.22)).mul(kd ? fade.mul(depthM).mul(kd) : fade.mul(depthM)).mul(layer).toVar('pomStep');
      const cur = uv0.toVar('pomCur');
      const curD = float(0).toVar('pomCurD');
      const texD = float(1).sub(h(cur)).toVar('pomTexD');
      Loop(F.pomSteps, () => {
        If(curD.greaterThanEqual(texD), () => {
          Break();
        });
        cur.subAssign(dUV);
        curD.addAssign(layer);
        texD.assign(float(1).sub(h(cur)));
      });
      // interpolación lineal entre la última capa por encima y la primera por debajo
      const prev = cur.add(dUV);
      const after = texD.sub(curD);
      const before = float(1).sub(h(prev)).sub(curD.sub(layer));
      const w = clamp(after.div(min(after.sub(before), -1e-5)), 0.0, 1.0);
      outUV.assign(mix(cur, prev, w));
      outD.assign(max(mix(curD, curD.sub(layer), w), 0.0));
    });
    P_DEPTH.assign(outD);
    return outUV;
  })();
}

/** Autosombra del relieve hacia la luz (espacio tangente), suave: 1 = iluminado. pinta = [fuerza, dureza] (ficha `pomSombra`): la arena clara al sol no da sombras negras en cada huella. */
function pomShadowNode(ormTex, tile, depthM, F, off = null, kd = null, pinta = null) {
  return (lightDirView) => Fn(() => {
    const lts = toTangent(lightDirView);
    const sh = float(1).toVar('pomSh');
    If(P_DEPTH.greaterThan(0.01).and(lts.z.greaterThan(0.03)), () => {
      const n = F.shadowSteps;
      const dUV = lts.xy.div(lts.z.max(0.12)).mul(kd ? P_DEPTH.mul(depthM / n).mul(kd) : P_DEPTH.mul(depthM / n)).toVar('pomShStep');
      const p = P_UV.toVar('pomShP');
      const rayD = P_DEPTH.toVar('pomShD');
      const occ = float(0).toVar('pomShOcc');
      Loop(n, ({ i }) => {
        p.addAssign(dUV);
        rayD.subAssign(P_DEPTH.div(n));
        const texD = float(1).sub(texture(ormTex, off ? p.div(tile).add(off) : p.div(tile)).grad(P_GX, P_GY).b);
        occ.assign(max(occ, rayD.sub(texD).mul(float(1).sub(float(i).div(n)))));
      });
      sh.assign(pinta ? float(1).sub(clamp(occ.mul(pinta[1]), 0.0, 1.0).mul(pinta[0])) : float(1).sub(clamp(occ.mul(7.0), 0.0, 1.0)));
    });
    return sh;
  })();
}

/**
 * Muestreo sin repetición (`antitile` en matlib.py). Un ruido suave divide la superficie en zonas de forma irregular, algo
 * mayores que la textura, y cada una lee un trozo distinto; en la frontera se funden las dos. true: desplazamiento libre
 * (cal, tierra, piedra irregular). [nu, nv]: la textura contiene nu × nv celdas iguales y solo se salta de celda en celda,
 * así las juntas de un pavimento o de un ladrillo siguen casando. st: UV en repeticiones.
 */
function assignAntiTile(st, cells) {
  const k = macroNoise(st.mul(0.62).add(vec2(3.7, 11.3))).mul(9.0).toVar('antiK');
  const i = floor(k);
  const off = (c) => {
    const o = vec2(hash21(vec2(c, 7.13)), hash21(vec2(c, 91.7)));
    return Array.isArray(cells) ? floor(o.mul(vec2(cells[0], cells[1]))).div(vec2(cells[0], cells[1])) : o;
  };
  P_AO.assign(vec4(off(i), off(i.add(1.0))));
  P_AW.assign(smoothstep(0.36, 0.64, fract(k)));
  P_AD.assign(mix(P_AO.xy, P_AO.zw, step(0.5, P_AW)));
}

/**
 * Muestreo por piezas (`celdas` en la ficha: [columnas, hiladas] que trae la textura; `aparejo`: 0.5 si las hiladas impares van
 * corridas media pieza). Cada losa o ladrillo del mundo lee una pieza cualquiera de la textura, así que no hay dibujo que se repita
 * ni zonas fundidas: el corte cae en la junta. Una sola muestra por mapa. st: UV en repeticiones; pide P_GX y P_GY asignadas.
 */
function assignCeldas(st, [nu, nf], aparejo) {
  const y = st.y.mul(nf);
  const fila = floor(y);
  const x = aparejo ? st.x.mul(nu).sub(mod(fila, 2.0).mul(aparejo)) : st.x.mul(nu);
  const id = vec2(floor(x), fila).toVar('celId');
  const pares = aparejo ? 2 : 1; // con aparejo se salta de dos en dos hiladas, para no perder el paso
  P_AD.assign(vec2(floor(hash21(id.add(3.1)).mul(nu)).div(nu), floor(hash21(id.add(vec2(8.7, 2.3))).mul(nf / pares)).mul(pares / nf)));
  const px = abs(P_GX).add(abs(P_GY)).mul(vec2(nu, nf));          // piezas por píxel
  P_CEL.assign(vec4(hash21(id.add(5.3)), hash21(id.add(vec2(1.9, 6.1))), hash21(id.add(vec2(7.7, 4.4))), smoothstep(0.12, 0.5, max(px.x, px.y)).oneMinus()));
}

/** Ruido de valor 2D barato (sin textura) para variación a gran escala. */
// Sin seno: con fract(sin(x)·43758) cada celda calculaba un valor distinto para la misma esquina en WebGPU (el seno es menos
// preciso y se amplifica) y el ruido salía cortado en cuadros; en WebGL2 no se veía.
const hash2 = Fn(([p]) => hash21(p));
const vnoise = Fn(([p]) => {
  const i = p.floor();
  const f = fract(p);
  const u = f.mul(f).mul(f.mul(-2).add(3));
  const a = hash2(i);
  const b = hash2(i.add(vec2(1, 0)));
  const c = hash2(i.add(vec2(0, 1)));
  const d = hash2(i.add(vec2(1, 1)));
  return mix(mix(a, b, u.x), mix(c, d, u.x), u.y);
});
export const macroNoise = Fn(([p]) => vnoise(p).mul(0.6).add(vnoise(p.mul(2.7).add(17.3)).mul(0.4)));

// Contraste del albedo (lerp hacia el color medio de la textura): algunos yesos de Poly Haven tienen manchas
// demasiado marcadas que a distancia parecen camuflaje.
const CONTRAST = { plaster_old: 0.42, plaster: 0.8, stone: 0.85 };

// Materiales "de suelo / muro" que reciben suciedad en la base y variación de color
const WALLS = new Set(['plaster', 'plaster_old', 'stone', 'stone_smooth', 'brick', 'concrete']);
const GROUND = new Set(['cobble', 'paving', 'sidewalk', 'asphalt', 'curb', 'gravel', 'dirt', 'concrete_floor', 'tile_floor', 'tile_checker', 'terrace']);

/** Ruido para romper los bordes del desgaste y de la arena (P_GRG) por cálculo, sin gastar la textura grunge. q: metros; muro: con vetas
 *  verticales para los chorretones; fino: grano que ya se ha leído (detalle), o null. Cada octava va girada para que no asome la rejilla. */
function assignRuido(q, muro, fino) {
  const gira = (c, s) => vec2(q.x.mul(c).sub(q.y.mul(s)), q.x.mul(s).add(q.y.mul(c)));
  const n5 = vnoise(gira(4.23, 3.19)).toVar();
  const n17 = vnoise(gira(6.1, 16.8).add(n5.mul(1.3))).toVar();
  const n45 = vnoise(gira(-38.0, 27.0).add(n17.mul(1.1)));
  const f = fino ? fino.mul(0.5).add(vnoise(gira(104.0, 71.0)).mul(0.5)) : vnoise(gira(104.0, 71.0));
  const r = smoothstep(0.24, 0.76, n5.mul(0.36).add(n17.mul(0.28)).add(n45.mul(0.2)).add(f.mul(0.16)));
  const b = smoothstep(0.2, 0.8, vnoise(gira(1.9, -1.1).add(9.1)).mul(0.65).add(n45.mul(0.35)));
  const v = muro ? smoothstep(0.2, 0.8, vnoise(q.mul(vec2(15.0, 0.6))).mul(0.6).add(vnoise(q.mul(vec2(67.0, 2.3))).mul(0.4))) : n17;
  P_GRG.assign(vec3(r, v, b));
}

export class MaterialLibrary {
  constructor(engine, defs, { bake = null, quality = null, features = null } = {}) {
    this.engine = engine;
    this.defs = defs; // materials.json
    this.bake = bake; // { lightmaps: [...], scale, vcScale } o null
    this.conAgua = false;   // look.mojado > 0: los suelos mp_* calculan sus charcos
    this.azulCielo = false; // en los suelos mp_*, el azul del mapa de desgaste dice además si están a cielo abierto (mapas con look.mojado, en cualquier calidad)
    this.flatGround = true; // calle a cota 0: sin mapa de desgaste, la base de los muros (y < 1,25 m) se ensucia sola
    this.cache = new Map();
    this.textures = [];
    const q = quality || engine.settings?.quality || 'high';
    const F = { ...(FEATURES[q] || FEATURES.high) };
    if (WMAT.has('-detail')) F.detail = false;
    if (WMAT.has('-pom')) F.pom = false;
    if (WMAT.has('-pomshadow') || !F.pom) F.pomShadow = false;
    if (WMAT.has('-wear')) F.wear = false;
    if (WMAT.has('-antitile')) F.antitile = false;
    if (features) Object.assign(F, features);
    this.features = F;
    this.quality = q;
    // depuración / medidas A/B (tools/world/test/views.mjs --ab): acceso a la biblioteca activa
    if (import.meta.env.DEV && !features) globalThis.__BDB_MATLIB = this;
    this.u = {
      lmScale: comun(1.0),
      lmLogMin: comun(-12.0),
      lmLogStops: comun(15.0),
      vcScale: comun(1.0),
      // Curva artística de la luz indirecta horneada: E' = E·gain·(lum(E)/ref)^(gamma-1) + floor
      // (gamma < 1 levanta más las sombras profundas que las zonas abiertas; floor: interiores nunca negros)
      giGain: comun(1.0),
      giRef: comun(1.4),
      giGamma: comun(1.0),
      giFloor: comun(new THREE.Color(0, 0, 0)),
      // oclusión especular desde la irradiancia horneada: so = clamp(lum(E)/soRef, soMin, 1)
      soRef: comun(1.0),
      soMin: comun(0.12),
      envDiffuseBaked: comun(bake ? 0.0 : 1.0),
      envDiffuseUnbaked: comun(1.0),
      envDiffuseProps: comun(1.0),
      grime: comun(1.0),
      glassTint: comun(new THREE.Color(0.018, 0.022, 0.026)),
      interiorGain: comun(1.0),
      noche: comun(1.0),   // 1 = encendidas las luces que solo lucen de noche (look.noche en maps.js)
      mojado: comun(0.0),  // agua en los suelos mp_* (look.mojado): 0 seco, 0,5 recién regado, 1 tras la lluvia
      sol: comun(new THREE.Vector3(0, 1, 0)), // hacia el sol (World.js): lo usa la tela a contraluz
      // relieve en sombra: la luz horneada es irradiancia para la normal GEOMÉTRICA; se reparte según la
      // normal final respecto a una dirección dominante (cielo arriba y fuera del muro)
      lmNormalK: comun(0.9),
    };
  }

  async tex(mat, map, srgb) {
    const file = this.defs[mat]?.files?.[map] || `${map}.webp`;
    const url = `${TEX_URL}${mat}/${file}`;
    // oclusión, rugosidad y altura no guardan relación entre sí: un bloque BC7 pierde (33 dB) y el relieve saldría escalonado
    const raw = map === 'orm' && this.defs[mat]?.ormB === 'height' && this.quality !== 'low';
    const t = await this.engine.assets.texture(url, { srgb, flipY: false, normal: map === 'normal', raw });
    t.wrapS = t.wrapT = THREE.RepeatWrapping;
    t.generateMipmaps = !t.isCompressedTexture;
    t.minFilter = THREE.LinearMipmapLinearFilter;
    t.magFilter = THREE.LinearFilter;
    this.textures.push(t);
    return t;
  }

  async detailTex(family) {
    const t = await this.engine.assets.texture(`${TEX_URL}detail/${family}.jpg`, { srgb: false, flipY: false, raw: true });
    t.wrapS = t.wrapT = THREE.RepeatWrapping;
    t.generateMipmaps = !t.isCompressedTexture;
    t.minFilter = THREE.LinearMipmapLinearFilter;
    t.magFilter = THREE.LinearFilter;
    if (!this.textures.includes(t)) this.textures.push(t);
    return t;
  }

  /** mapa de desgaste del mapa (bake.wear) y ruido de rotura; una sola carga para todos los materiales */
  wearTextures() {
    if (!this._wearP) {
      const w = this.bake.wear;
      const maps = BASE + 'assets/env/maps/';
      this._wearP = Promise.all([
        this.engine.assets.texture(maps + w.file, { srgb: false, flipY: false, wrap: THREE.ClampToEdgeWrapping, raw: true }),
        this.engine.assets.texture(`${TEX_URL}detail/grunge.jpg`, { srgb: false, flipY: false }),
      ]).then(([wt, gt]) => {
        wt.channel = 1;
        wt.anisotropy = 1;
        gt.wrapS = gt.wrapT = THREE.RepeatWrapping;
        for (const t of [wt, gt]) {
          t.generateMipmaps = !t.isCompressedTexture;
          t.minFilter = THREE.LinearMipmapLinearFilter;
          t.magFilter = THREE.LinearFilter;
          this.textures.push(t);
        }
        return [wt, gt];
      });
    }
    return this._wearP;
  }

  /** name = "<mat>.<mode>" */
  async get(name, lightMap = null) {
    const key = name + (lightMap ? ':' + lightMap.uuid : '');
    if (this.cache.has(key)) return this.cache.get(key);
    const p = this._create(name, lightMap);
    this.cache.set(key, p);
    return p;
  }

  async _create(name, lightMap) {
    const [mat, mode = 'nb'] = name.split('.');
    const def = this.defs[mat] || { tile: 1, maps: [], tint: true, rough: 1, normal: 1, avg: [0.5, 0.5, 0.5] };
    // un material nuevo (`like` en matlib.py) hereda el comportamiento de otro: desgaste, contraste, variación y casos
    // especiales; sus texturas y su definición son las suyas
    const kin = def.like || mat;
    const costa = mat.startsWith('mp_') && !!def.files; // materiales de los mapas de costa: todo lo que sigue con `costa` es solo suyo
    if (def.kind === 'terrain') return terrainMaterial(this, mat, def);
    const m = new LevelMaterial();
    m.name = name;
    m.userData.lightMap = lightMap;
    const u = this.u;
    const tint = attribute('color', 'vec4');
    const maps = def.maps || [];
    const tile = def.tile || 1;
    const F = this.features;
    const hasDetail = F.detail && def.detail && maps.includes('albedo') && mode !== 'nb';
    const pomDepth = F.pom && def.pom && def.ormB === 'height' && (mode === 'lm' || (def.pomVc && mode === 'vc')) && maps.includes('orm') ? def.pom : 0; // pomVc: roca sin mapa de luz
    const ormTex = maps.includes('orm') ? await this.tex(mat, 'orm', false) : null;
    const detTex = hasDetail ? await this.detailTex(def.detail) : null;
    const WK = def.wear || WEAR_K[kin];
    const hasWear = !!(F.wear && WK && mode === 'lm' && lightMap && this.bake?.wear && maps.includes('albedo'));
    const [wearTex, grgTex] = hasWear ? await this.wearTextures() : [null, null];
    const isWall = WALLS.has(kin);
    const suelo = costa && GROUND.has(kin);
    // arena: COLOR_0.a = 1 limpio … 0 tapado (la capa de pintura del bordillo usa ese canal para otra cosa)
    const arena = (suelo || def.arena) && !def.capa && def.arena !== false && kin !== 'dirt' && !!ormTex; // en roca, solo si la ficha trae `arena`: 'id' de quien la llena
    // `moja` (mp_arena): COLOR_0.a = 1 seca y pisada … 0,5 húmeda, compacta y sin huellas … 0 empapada, lisa y brillante
    const moja = suelo && def.moja && !!ormTex ? def.moja : null;
    // `marea` (roca de costa): por debajo de `alto` metros sobre el mar (y = 0) la roca se mancha, cría verdín y brilla. El borde lo ponen un ruido y el
    // relieve de la propia textura, no los triángulos
    const marea = costa && !suelo && def.marea && !!ormTex ? def.marea : null;
    const kd = arena ? smoothstep(0.1, 0.75, tint.a) : moja ? smoothstep(0.45, 0.85, tint.a) : null;
    const celdas = costa && F.antitile && def.celdas;
    // UV de muestreo: con parallax, la UV desplazada (P_UV) y gradientes explícitos de la UV sin desplazar
    // (si no, en los bordes del relieve el salto de UV elige un mip equivocado: líneas finas)
    let st = uv().div(tile);
    let sample = (t) => texture(t, st);
    const anti = !celdas && F.antitile && def.antitile && maps.includes('albedo') ? def.antitile : null;
    const pre = [];
    if (costa) {
      const st0 = st;
      pre.push(() => { P_GX.assign(dFdx(st0)); P_GY.assign(dFdy(st0)); });
      if (celdas) pre.push(() => assignCeldas(st0, celdas, def.aparejo || 0));
      else if (anti) pre.push(() => assignAntiTile(st0, anti));
      const off = celdas || anti ? P_AD : null;
      if (pomDepth) {
        pre.push(() => { assignGeoFrame(); P_UV.assign(pomNode(ormTex, tile, pomDepth, F, off, kd)); });
        m.sunShadow = F.pomShadow ? pomShadowNode(ormTex, tile, pomDepth, F, off, kd, def.pomSombra ?? null) : null;
      } else pre.push(() => P_UV.assign(uv()));
      st = P_UV.div(tile);
      const st1 = st;
      sample = (t) => texture(t, celdas ? st1.add(P_AD) : st1).grad(P_GX, P_GY);
      if (anti) {
        const two = (t) => [P_AO.xy, P_AO.zw].map((o) => texture(t, st1.add(o)).grad(P_GX, P_GY));
        sample = (t) => mix(...two(t), P_AW);
        if (ormTex) {
          pre.push(() => {
            const [a, b] = two(ormTex);
            if (def.ormB === 'height') P_AW.assign(smoothstep(0.3, 0.7, P_AW.add(b.b.sub(a.b).mul(P_AW.mul(P_AW.oneMinus()).mul(4.0)))));
            P_ORM.assign(mix(a.rgb, b.rgb, P_AW));
          });
        }
      } else if (ormTex) pre.push(() => P_ORM.assign(sample(ormTex).rgb));
      if (hasDetail) {
        const dTile = def.detailTile || 0.4, mTile = dTile * 0.31;
        pre.push(() => {
          const g = (k) => [P_GX.mul(tile / k), P_GY.mul(tile / k)];
          const dist = length(positionView);
          P_DET.assign(texture(detTex, P_UV.div(dTile)).grad(...g(dTile)).rgb);
          P_DFADE.assign(float(1).sub(smoothstep(3.0, 12.0, dist)).mul(def.detailStrength ?? 1));
          // a menos de 2 m, otra octava de lo mismo: con la cara pegada al muro sigue habiendo grano
          P_MIC.assign(Fn(() => {
            const v = vec4(0.5, 0.5, 0.5, 0.0).toVar();
            If(dist.lessThan(2.0), () => {
              v.assign(vec4(texture(detTex, P_UV.div(mTile).add(0.37)).grad(...g(mTile)).rgb, float(1).sub(smoothstep(0.8, 2.0, dist)).mul(0.7 * (def.detailStrength ?? 1))));
            });
            return v;
          })());
        });
      }
      if (hasWear || arena) pre.push(() => assignRuido(P_UV, isWall, hasDetail ? smoothstep(0.41, 0.59, P_DET.b) : null));
      if (hasWear) pre.push(() => { P_WEAR.assign(texture(wearTex, uv(1)).rgb); this._wearFactors(mat, WK, isWall, def.ormB === 'height', true); });
      if (arena) {
        // mezcla por altura: la arena llena primero juntas y huecos, y al final lo tapa todo
        pre.push(() => {
          const alto = def.ormB === 'height' ? P_ORM.b : float(0.6);
          P_ARE.assign(smoothstep(0.0, 0.16, tint.a.oneMinus().mul(1.32).sub(alto.mul(0.62)).sub(P_GRG.r.mul(0.38))));
          if (hasWear) P_WF.assign(vec4(P_WF.x.mul(P_ARE.mul(0.75).oneMinus()), P_WF.yzw)); // la suciedad queda debajo
          if (hasDetail) P_DFADE.assign(P_DFADE.mul(P_ARE.mul(0.6).oneMinus()));
        });
      }
      if (moja) {
        // el agua sube antes por los hoyos: el borde de lo mojado sigue el relieve y un ruido ancho
        pre.push(() => {
          const q = P_UV, n = vnoise(q.mul(1.7)).mul(0.6).add(vnoise(q.mul(vec2(6.1, 7.3))).mul(0.4)).sub(0.5);
          const h = tint.a.oneMinus().toVar('mojaH');
          const k = h.mul(h.oneMinus()).mul(4.0);
          const hh = h.add(n.mul(0.30).sub(P_ORM.b.sub(0.55).mul(0.28)).mul(k)).toVar('mojaK');
          P_MOJ.assign(vec3(smoothstep(0.10, 0.62, hh), smoothstep(0.12, 0.55, h), smoothstep(0.60, 0.98, hh)));
          if (hasDetail) P_DFADE.assign(P_DFADE.mul(P_MOJ.y.mul(0.55).oneMinus()));
        });
      }
      if (marea) {
        pre.push(() => {
          const p = positionWorld, q = vec2(p.x.mul(0.9).add(p.z.mul(1.1)), p.y.mul(1.2).add(p.x.mul(0.35)).sub(p.z.mul(0.2)));
          const n = vnoise(q.mul(0.9)).mul(0.5).add(vnoise(q.mul(3.7)).mul(0.32)).add(vnoise(q.mul(11.3)).mul(0.18)).sub(0.5);
          const h = n.mul(marea.ruido ?? 0.8).add(marea.alto ?? 0.6).sub(p.y).add(float(0.5).sub(P_ORM.b).mul(0.22)).toVar('mareaH');
          const v = smoothstep(0.42, 0.66, vnoise(q.mul(2.3).add(vec2(7.7, 3.1))).mul(0.6).add(vnoise(q.mul(9.1)).mul(0.4)));
          P_MAR.assign(vec3(smoothstep(-0.06, 0.20, h), v.mul(smoothstep(0.08, 0.34, h)).mul(smoothstep(-0.9, -0.1, p.y)), smoothstep(0.10, 0.42, h)));
          if (arena) P_ARE.assign(P_ARE.mul(P_MAR.x.oneMinus())); // donde bate la ola no queda arena en los huecos
        });
      }
      m.preSetup = () => { for (const f of pre) f(); };
    } else if (pomDepth || hasDetail || hasWear || anti) {
      const dTile = def.detailTile || 0.4;
      const dK = def.detailStrength ?? 1;
      if (hasWear && !pomDepth) {
        pre.push(() => {
          P_WEAR.assign(texture(wearTex, uv(1)).rgb);
          P_GRG.assign(texture(grgTex, uv().div(GRUNGE_TILE)).rgb);
        });
      }
      if (pomDepth) {
        pre.push(() => {
          const st0 = uv().div(tile);
          P_GX.assign(dFdx(st0));
          P_GY.assign(dFdy(st0));
          assignGeoFrame();
          if (anti) assignAntiTile(st0, anti);
          P_UV.assign(pomNode(ormTex, tile, pomDepth, F, anti ? P_AD : null));
        });
        st = P_UV.div(tile);
        sample = (t) => texture(t, st).grad(P_GX, P_GY);
        m.sunShadow = F.pomShadow ? pomShadowNode(ormTex, tile, pomDepth, F, anti ? P_AD : null) : null;
        if (hasWear) {
          // la suciedad sigue al relieve desplazado (se queda en las juntas al mirar de canto)
          const gk = tile / GRUNGE_TILE;
          pre.push(() => {
            P_WEAR.assign(texture(wearTex, uv(1)).rgb);
            P_GRG.assign(texture(grgTex, P_UV.div(GRUNGE_TILE)).grad(P_GX.mul(gk), P_GY.mul(gk)).rgb);
          });
        }
      }
      if (anti) {
        const st1 = st;
        if (!pomDepth) pre.push(() => { P_GX.assign(dFdx(st1)); P_GY.assign(dFdy(st1)); assignAntiTile(st1, anti); });
        const two = (t) => [P_AO.xy, P_AO.zw].map((o) => texture(t, st1.add(o)).grad(P_GX, P_GY));
        sample = (t) => mix(...two(t), P_AW);
        if (ormTex && def.ormB === 'height') { // la frontera sigue el relieve: manda la zona que sobresale
          pre.push(() => {
            const [a, b] = two(ormTex);
            P_AW.assign(smoothstep(0.3, 0.7, P_AW.add(b.b.sub(a.b).mul(P_AW.mul(P_AW.oneMinus()).mul(4.0)))));
            P_ORM.assign(mix(a.rgb, b.rgb, P_AW));
          });
        }
      }
      if (hasDetail) {
        pre.push(() => {
          const sd = pomDepth ? texture(detTex, P_UV.div(dTile)).grad(P_GX.mul(tile / dTile), P_GY.mul(tile / dTile)) : texture(detTex, uv().div(dTile));
          P_DET.assign(sd.rgb);
          // el detalle se va entre 3 y 12 m (a esa distancia el mip ya lo promedia a neutro)
          P_DFADE.assign(float(1).sub(smoothstep(3.0, 12.0, length(positionView))).mul(dK));
        });
      }
      if (ormTex && !(anti && def.ormB === 'height')) pre.push(() => P_ORM.assign(sample(ormTex).rgb));
      if (hasWear) pre.push(() => this._wearFactors(mat, WK, isWall, ormTex && def.ormB === 'height'));
      m.preSetup = () => {
        for (const f of pre) f();
      };
    }
    let cav = hasDetail ? P_DET.b.sub(0.5).mul(2.0).mul(P_DFADE) : null;   // + cresta, − cavidad
    if (cav && costa) cav = cav.add(P_MIC.b.sub(0.5).mul(2.0).mul(P_MIC.w));

    const capaK = () => smoothstep(0.0, 0.1, P_ORM.b.sub(float(1).sub(tint.a.mul(1.1))));

    // ---------- albedo / normal / ORM
    if (maps.includes('albedo')) {
      const albTex = await this.tex(mat, 'albedo', true);
      let albedo = sample(albTex);
      // `sano` (matlib.py): parte del muro donde el enlucido está entero. La textura trae sus desconchones en sitios fijos y se
      // reconocían a cada repetición; con zonas de unos 4 m quedan reunidos en unas pocas, como en una pared de verdad
      if (def.sano && def.avg && pre.length) {
        const media = def.avg[0] * 0.2126 + def.avg[1] * 0.7152 + def.avg[2] * 0.0722;
        const leido = albedo;
        pre.push(() => {
          P_ALB.assign(leido);
          const zona = smoothstep(def.sano - 0.03, def.sano + 0.03, macroNoise(uv().mul(0.23).add(vec2(5.3, 1.9)))).oneMinus();
          P_SANO.assign(smoothstep(media * 0.7, media * 0.92, dot(P_ALB.rgb, LUMA)).oneMinus().mul(zona));
        });
        albedo = vec4(mix(P_ALB.rgb, vec3(def.avg[0], def.avg[1], def.avg[2]), P_SANO), P_ALB.a);
      }
      let col = albedo.rgb;
      const k = def.contrast ?? CONTRAST[kin];
      if (k !== undefined && def.avg) col = mix(vec3(def.avg[0], def.avg[1], def.avg[2]), col, k);
      if (def.tint !== false) col = col.mul(tint.rgb);
      if (celdas) col = col.mul(P_CEL.x.sub(0.5).mul(0.11).mul(P_CEL.w).add(1.0));
      if (costa && def.capa) {
        // pintura sobre el material (bordillo amarillo): COLOR_0.a = cuánta queda; ORM.b = lo que tarda en perderla cada punto
        const media = def.avg[0] * 0.2126 + def.avg[1] * 0.7152 + def.avg[2] * 0.0722;
        const luz = dot(albedo.rgb, LUMA).div(media).mul(0.5).add(0.5);
        col = mix(col, vec3(...def.capa.color).mul(luz), capaK());
      }
      if (arena) {
        const t = this.defs[typeof def.arena === 'string' ? def.arena : 'mp_tierra']?.avg || [0.43, 0.35, 0.24];
        col = mix(col, vec3(t[0], t[1], t[2]).mul(P_GRG.b.mul(0.16).add(0.92)), P_ARE);
      }
      if (moja) col = col.mul(mix(vec3(1), vec3(...moja.color), P_MOJ.x)).mul(mix(float(1), float(0.86), P_MOJ.z));
      if (marea) {
        const luz = dot(col, LUMA).div(dot(vec3(...def.avg), LUMA)).clamp(0.5, 1.5);
        col = col.mul(mix(vec3(1), vec3(...marea.color), P_MAR.x));
        col = mix(col, vec3(...marea.verdin).mul(luz), P_MAR.y.mul(0.7));
      }
      col = this._variation(kin, col, hasWear);
      if (cav) col = col.mul(cav.mul(0.22).add(1.0));
      if (hasWear) {
        const f = P_WF;
        // suciedad parda (en muros más oscura: hollín + barro de salpicadura sobre enlucido claro)
        col = col.mul(mix(vec3(1), isWall ? vec3(0.48, 0.43, 0.37) : vec3(0.6, 0.53, 0.45), f.x));
        if (isWall) {
          col = col.mul(mix(vec3(1), vec3(0.56, 0.56, 0.53), f.y));                  // chorretones (gris)
          col = col.mul(mix(float(1), float(0.62), f.z));                            // humedad
          col = mix(col, vec3(0.8, 0.79, 0.75), P_WX.x.mul(0.5));                    // sal en el borde
        } else {
          col = col.mul(mix(float(1), float(0.55), f.z));                            // mojado (poroso)
          if (costa && this.conAgua) col = col.mul(mix(float(1), float(0.8), P_WX.x)); // película que se seca
          col = col.mul(mix(float(1), float(0.82), f.w));                            // bajo el agua
          col = mix(col, vec3(0.055, 0.05, 0.048), P_WX.y.mul(0.85));               // chicles
        }
      }
      let alpha = def.alpha ? albedo.a : float(1);
      if (kin === 'foliage') {
        // tarjetas de follaje: se desvanecen de canto (evita las "varas" oscuras) y se compensa la pérdida
        // de cobertura del alfa en los mips lejanos
        const fn = normalize(cross(dFdx(positionWorld), dFdy(positionWorld)));
        const vd = normalize(cameraPosition.sub(positionWorld));
        const facing = abs(dot(fn, vd));
        const su = st.mul(1024);
        const lod = max(log2(max(length(dFdx(su)), length(dFdy(su)))), 0.0);
        alpha = alpha.mul(lod.mul(0.3).add(1)).mul(smoothstep(0.16, 0.4, facing));
      }
      m.colorNode = vec4(col, alpha);
    } else {
      m.colorNode = this._flatColor(mat, def, tint);
    }
    if (maps.includes('normal')) {
      // Mapas OpenGL (+Y arriba en la imagen) con flipY=false y marco tangente por derivadas de la UV del
      // glTF (v hacia abajo): hay que invertir Y (lo mismo que hace GLTFLoader con normalScale.y).
      const s = def.normal ?? 1;
      const nTex = await this.tex(mat, 'normal', false);
      const nT = normalTexel(sample(nTex), nTex).mul(2.0).sub(1.0).toVar();
      let nxy = nT.xy.mul(vec2(s, -s));
      if (def.sano && pre.length) nxy = nxy.mul(P_SANO.oneMinus());
      if (hasDetail) nxy = nxy.add(P_DET.xy.mul(2.0).sub(1.0).mul(vec2(1.0, -1.0)).mul(P_DFADE));
      if (arena) nxy = nxy.mul(P_ARE.mul(0.72).oneMinus());
      if (moja) nxy = nxy.mul(P_MOJ.y.mul(moja.liso ?? 0.8).oneMinus()).mul(mix(float(1), float(0.45), P_MOJ.z));
      if (costa && hasDetail) nxy = nxy.add(P_MIC.xy.mul(2.0).sub(1.0).mul(vec2(1.0, -1.0)).mul(P_MIC.w));
      if (celdas) nxy = nxy.add(P_CEL.yz.sub(0.5).mul(0.02).mul(P_CEL.w)); // ninguna pieza está del todo a nivel
      if (hasWear && !isWall) nxy = nxy.mul(P_WF.w.oneMinus());                     // el agua del charco es plana
      m.normalNode = TBNViewMatrix.mul(vec3(nxy, nT.z)).normalize();
    }
    if (maps.includes('orm')) {
      const orm = costa || pomDepth || hasDetail || hasWear || anti ? P_ORM : sample(ormTex);
      let r = orm.g.mul(def.rough ?? 1);
      if (celdas) r = r.add(P_CEL.y.sub(0.5).mul(0.07).mul(P_CEL.w));
      if (costa && def.capa) r = mix(r, float(def.capa.rough ?? 0.6), capaK());
      if (arena) r = mix(r, float(0.95), P_ARE);
      if (moja) r = mix(mix(r, float(0.72), P_MOJ.x), float(moja.rough ?? 0.26), P_MOJ.z);
      if (marea) r = mix(mix(r, float(0.66), P_MAR.x), float(marea.rough ?? 0.3), P_MAR.z);
      if (GROUND.has(kin)) r = r.mul(mix(float(0.86), float(1.08), macroNoise(positionWorld.xz.mul(0.09).add(53.0))));
      if (cav) r = r.sub(cav.mul(0.18));
      if (hasWear) {
        r = r.add(P_WF.x.mul(0.1));                                                  // polvo
        if (isWall) r = r.sub(P_WF.z.mul(0.25));
        else {
          if (costa && this.conAgua) r = mix(r, min(r, float(0.34)), P_WX.x.mul(0.85));
          r = mix(r, min(r, float(0.3)), P_WF.z);                                    // película de agua
          r = mix(r, float(0.06), P_WF.w);                                           // charco: SSR nítido
          r = mix(r, float(0.42), P_WX.y);
        }
      }
      m.roughnessNode = clamp(r, 0.04, 1);
      m.metalnessNode = def.ormB === 'height' || def.ormB === 'luz' ? float(0) : orm.b;
      m.aoNode = mix(float(1), orm.r, arena ? P_ARE.oneMinus().mul(0.8) : 0.8);
    } else {
      this._flatPBR(m, mat, def, tint);
    }

    // ---------- luz horneada
    if ((mode === 'lm' && lightMap) || (mode === 'vc' && this.bake)) {
      // lightmap log2 (4,2 % por código en todo el rango; los interiores oscuros ya no caen en el pie lineal del sRGB)
      const lmTex = mode === 'lm' ? texture(lightMap, uv(1)).rgb : null;
      const eLm = lmTex && (this.bake?.lmEncoding === 'log2' ? exp2(lmTex.mul(u.lmLogStops).add(u.lmLogMin)) : lmTex.mul(u.lmScale));
      const eRaw = mode === 'lm' ? eLm : attribute('_light', 'vec3').mul(u.vcScale);
      const l = max(dot(eRaw, LUMA), 1e-4);
      let eGI = eRaw.mul(u.giGain.mul(pow(l.div(u.giRef), u.giGamma.sub(1)))).add(u.giFloor);
      if (maps.includes('normal')) {
        // «lightmap con normal»: sin mapas direccionales, la dirección dominante de la luz indirecta se
        // aproxima por cielo arriba + fuera de la superficie; el relieve de la textura se lee en la sombra
        const nG = normalWorldGeometry;
        const dDom = normalize(nG.add(vec3(0.0, 0.9, 0.0)));
        const f = float(1).add(dot(normalWorld, dDom).sub(dot(nG, dDom)).mul(u.lmNormalK));
        eGI = eGI.mul(clamp(f, 0.35, 1.8));
      }
      m.lightMapNode = eGI;
      m.envDiffuseNode = u.envDiffuseBaked;
      m.userData.baked = true; // no lee la rejilla de luz (LightGrid.js)
      m.envSpecularNode = clamp(l.div(u.soRef), u.soMin, 1.0);
    } else {
      m.envDiffuseNode = u.envDiffuseUnbaked;
    }

    // ---------- casos especiales
    if (kin === 'glass' || kin === 'shopglass') {
      m.colorNode = vec4(u.glassTint, 1);
      m.metalnessNode = float(0);
      // cristales sucios / limpios según el id de ventana (alfa)
      m.roughnessNode = mix(float(0.03), float(0.12), tint.a);
      m.envDiffuseNode = float(0.15);
      if (kin === 'glass' && this.quality !== 'low' && !WMAT.has('-window')) {
        const v = windowNode(tint.a, u.glassTint);
        m.colorNode = vec4(v.color, 1);
        m.normalNode = v.normal;
        m.envDiffuseNode = mix(float(0.15), float(0.6), v.cortina);
      }
      if (kin === 'shopglass') {
        // escaparate (lvl/building.py shopfront): de frente se ve la tienda (material 'interior'), a ángulo
        // rasante domina el reflejo (Fresnel de Schlick sobre la opacidad). Transparente: sin SSR.
        const ndv = clamp(dot(normalWorld, normalize(cameraPosition.sub(positionWorld))).abs(), 0.0, 1.0);
        const fres = pow(float(1).sub(ndv), 5.0);
        m.transparent = true;
        m.opacityNode = mix(tint.a.mul(0.16).add(0.04), float(0.9), fres);
      }
    } else if (kin === 'steel') {
      // acero inoxidable / cromo / latón (lvl/props.py: cafetera, grifos, barriles, barra): metálico puro con
      // COLOR_0.rgb = F0 y COLOR_0.a = rugosidad; el cepillado (vetas finas de ~1 mm a lo largo de U, cada una con
      // su intensidad, que varía suave a lo largo) solo mientras la veta ocupa más de ~1,5 px: no hay bloques ni
      // centelleo, y de lejos queda el acero liso
      const q = uv();
      const lv = q.y.mul(900.0);
      const l0 = floor(lv);
      const sg = q.x.mul(3.0);
      const along = mix(hash21(vec2(l0, floor(sg))), hash21(vec2(l0, floor(sg).add(1.0))), smoothstep(0.0, 1.0, fract(sg)));
      const brush = along.sub(0.5).mul(float(1).sub(smoothstep(0.35, 0.8, fwidth(lv))));
      m.colorNode = vec4(tint.rgb.mul(brush.mul(0.05).add(1.0)), 1);
      m.metalnessNode = float(1);
      m.roughnessNode = clamp(tint.a.add(brush.mul(0.05)), 0.03, 1.0);
    } else if (kin === 'glazed') {
      // azulejo esmaltado de bar (lvl/structures.py: zócalo y frente de la barra del bar): piezas de 15 × 15 cm
      // (UV0 en metros), junta de 2,5 mm de cemento algo sucio, esmalte brillante con cada pieza un poco inclinada y
      // ondulada (el reflejo se quiebra de pieza en pieza) y el canto redondeado. COLOR_0.a ≥ 0,75: pieza lisa del
      // color COLOR_0.rgb; menor: blanco roto con el dibujo en COLOR_0.rgb (cenefa / azulejo de dibujo)
      const q = uv();
      const S = 0.15;
      const g = vec2(q.x, q.y.oneMinus()).div(S);
      const cell = floor(g);
      const f = fract(g);
      const h1 = hash21(cell.add(3.1));
      const h2 = hash21(cell.add(8.7));
      const h3 = hash21(cell.add(5.3));
      const ex = min(f.x, f.x.oneMinus());
      const ey = min(f.y, f.y.oneMinus());
      const e = min(ex, ey);
      const aa = max(fwidth(g.x), fwidth(g.y)).add(1e-4);
      const HJ = 0.00125 / S;                                             // media junta (fracción de pieza)
      const BEV = 0.005 / S;                                              // canto redondeado del esmalte
      const joint = float(1).sub(smoothstep(float(HJ).sub(aa.mul(0.5)), float(HJ).add(aa.mul(0.5)), e));
      // dibujo: arcos de un cuarto de círculo en las esquinas (forman círculos entre cuatro piezas) y rombo central
      const pc = f.sub(0.5);
      const rc = length(abs(pc).sub(0.5));
      const ringM = float(1).sub(smoothstep(float(0.045).sub(aa), float(0.045).add(aa), abs(rc.sub(0.3))));
      const dia = float(1).sub(smoothstep(float(0.16).sub(aa), float(0.16).add(aa), abs(pc.x).add(abs(pc.y))));
      const dot0 = float(1).sub(smoothstep(float(0.06).sub(aa), float(0.06).add(aa), length(pc)));
      const motif = clamp(max(ringM, dia.sub(dot0)), 0.0, 1.0);
      const patterned = step(tint.a, 0.75);
      const base = mix(tint.rgb, vec3(0.86, 0.84, 0.78), patterned);
      let c = mix(base, tint.rgb, motif.mul(patterned)).mul(h3.sub(0.5).mul(0.05).add(1.0));
      // junta: cemento gris pardo, más sucio abajo (fregona y zapatos)
      const low = float(1).sub(smoothstep(0.05, 0.5, positionWorld.y));
      const groutC = vec3(0.36, 0.34, 0.3).mul(macroNoise(positionWorld.xz.add(positionWorld.y).mul(3.0)).mul(0.3).add(0.75))
        .mul(mix(float(1), float(0.6), low));
      c = mix(c.mul(mix(float(1), float(0.88), low.mul(0.6))), groutC, joint);
      m.colorNode = vec4(c, 1);
      m.metalnessNode = float(0);
      m.roughnessNode = mix(float(0.05).add(h1.mul(0.04)).add(low.mul(0.12)), float(0.9), joint);
      // relieve: inclinación y ondulación de cada pieza y canto redondeado; de lejos se apaga (sin centelleo)
      const fadeN = float(1).sub(smoothstep(0.08, 0.35, aa));
      const sx = step(0.5, f.x).mul(2.0).sub(1.0);
      const sy = step(0.5, f.y).mul(2.0).sub(1.0);
      const bx = float(1).sub(smoothstep(float(HJ), float(HJ + BEV), ex));
      const by = float(1).sub(smoothstep(float(HJ), float(HJ + BEV), ey));
      const wav = sin(f.x.mul(3.1).add(h3.mul(6.0))).mul(sin(f.y.mul(2.7).add(h1.mul(6.0))));
      const nx = h1.sub(0.5).mul(0.03).add(sx.mul(bx).mul(0.5)).add(wav.mul(0.01)).mul(fadeN).mul(joint.oneMinus());
      const ny = h2.sub(0.5).mul(0.03).add(sy.mul(by).mul(0.5)).add(wav.mul(0.008)).mul(fadeN).mul(joint.oneMinus());
      m.normalNode = TBNViewMatrix.mul(vec3(nx, ny.negate(), 1.0)).normalize();
    } else if (kin === 'varnish') {
      // madera barnizada (mesas, sillas y taburetes del bar, lvl/props.py bar_table_set): veta a lo largo de V (UV0 en
      // metros), fibra y poros, barniz brillante gastado a manchas y cercos de vasos y tazas en las caras de arriba.
      // COLOR_0.rgb = tono de la madera
      const q = uv();
      const p = vec2(q.x, q.y.oneMinus());
      const warp = vnoise(p.mul(vec2(5.0, 0.8))).mul(0.8).add(vnoise(p.mul(vec2(22.0, 3.0)).add(7.0)).mul(0.2));
      const ring = fract(p.x.mul(17.0).add(warp.mul(4.0)));
      const late = smoothstep(0.6, 0.9, ring).mul(float(1).sub(smoothstep(0.9, 1.0, ring)));
      const fib = vnoise(p.mul(vec2(240.0, 3.0)));
      const lod = smoothstep(0.004, 0.02, fwidth(p.x));                 // de lejos, veta media
      const figure = vnoise(p.mul(vec2(2.0, 0.7)).add(3.0));          // mancha suave de la tabla (sin bandas)
      let c = tint.rgb.mul(mix(mix(float(1.04), float(0.8), late), float(0.97), lod)).mul(fib.mul(0.12).add(0.94))
        .mul(figure.mul(0.18).add(0.91));
      // cercos: uno de cada dos o tres huecos de 22 cm del tablero tiene un aro de vaso o taza (3-4,2 cm), a trozos
      const up = smoothstep(0.85, 0.95, normalWorld.y);
      const wp = positionWorld.xz.div(0.22);
      const ci = floor(wp);
      const cf = fract(wp).sub(0.5);
      const ctr = vec2(hash21(ci.add(4.2)), hash21(ci.add(9.1))).sub(0.5).mul(0.35);
      const rr = length(cf.sub(ctr)).mul(0.22);
      const rad = hash21(ci.add(2.6)).mul(0.012).add(0.03);
      const aR = max(fwidth(rr), 1e-4);
      const band = float(1).sub(smoothstep(float(0.0011), float(0.0011).add(aR.mul(1.5)), abs(rr.sub(rad))));
      const arc = smoothstep(0.3, 0.45, vnoise(cf.mul(9.0).add(ci.mul(3.7))));
      const hc = hash21(ci.add(41.0));
      const ringM = band.mul(arc).mul(step(0.6, hc)).mul(up).mul(float(1).sub(lod));
      const dark = step(0.85, hc);                                        // café / vino: más oscuro; agua: velo claro
      c = mix(c, mix(c.mul(0.6).add(vec3(0.1, 0.095, 0.085)), c.mul(0.55), dark), ringM.mul(0.75));
      m.colorNode = vec4(c, 1);
      m.metalnessNode = float(0);
      const worn = macroNoise(positionWorld.xz.mul(4.0).add(positionWorld.y.mul(3.0)));
      m.roughnessNode = clamp(float(0.16).add(worn.mul(0.24)).add(fib.mul(0.05)).add(ringM.mul(0.35)), 0.08, 0.8);
    } else if (kin === 'enamel') {
      // metal pintado (patas de mesas, sillas y taburetes del bar): esmalte satinado de COLOR_0.rgb con roces que
      // dejan ver el acero (desconchones pequeños y rayas a lo largo del tubo) y polvo mate. COLOR_0.a = desgaste
      const q = uv();
      const p = vec2(q.x, q.y.oneMinus());
      const n1 = vnoise(p.mul(vec2(260.0, 60.0)));
      const n2 = vnoise(p.mul(vec2(9.0, 3.0)).add(5.0));
      const scr = vnoise(p.mul(vec2(600.0, 9.0)).add(13.0));
      // desconchones pequeños (1-3 mm), más donde roza (n2 alto), y rayas finas a lo largo del tubo
      const chip = smoothstep(0.8, 0.83, n1.mul(0.75).add(n2.mul(0.25)).add(tint.a.sub(0.5).mul(0.12)));
      const scratch = smoothstep(0.84, 0.88, scr).mul(smoothstep(0.55, 0.7, n2));
      const far = smoothstep(0.004, 0.02, fwidth(p.y));                 // de lejos: el promedio, sin puntitos
      const bare = clamp(max(chip, scratch.mul(0.8)), 0.0, 1.0).mul(clamp(tint.a.mul(1.2), 0.0, 1.0)).mul(mix(float(1), float(0.25), far));
      m.colorNode = vec4(mix(tint.rgb.mul(n2.mul(0.12).add(0.94)), vec3(0.56, 0.56, 0.58), bare), 1);
      m.metalnessNode = bare;
      m.roughnessNode = mix(float(0.34).add(n2.mul(0.14)), float(0.42), bare);
    } else if (kin === 'netting') {
      // malla de andamio (lvl/structures.py scaffold_netting): punto de rachel con huecos (alfa de la textura, una
      // repetición cada 0,25 m) o dobladillo opaco con ojales cada 0,5 m (COLOR_0.a >= 0,5; UV0 = metros a lo
      // largo / a través). Suciedad, chorretones bajo las bridas y decoloración del sol por procedimiento en mundo.
      // Huecos por alfa con ruido (alphaHash: el TRAA lo promedia; a distancia queda la cobertura media del mip)
      const q = uv();
      const isHem = step(0.5, tint.a);
      const knit = texture(await this.tex('netting', 'albedo', true), q.div(tile));
      const ec = vec2(fract(q.x.div(0.5)).sub(0.5).mul(0.5), q.y.oneMinus().sub(0.02));
      const er = length(ec);
      const aa = max(fwidth(er), 1e-4);
      const hole = float(1).sub(smoothstep(float(0.005).sub(aa), float(0.005).add(aa), er));
      const ring = float(1).sub(hole).mul(float(1).sub(smoothstep(float(0.0095).sub(aa), float(0.0095).add(aa), er)));
      const p = positionWorld;
      const along = p.x.add(p.z);
      const n1 = macroNoise(vec2(along, p.y).mul(0.8));
      const drip = macroNoise(vec2(along.mul(9.0), p.y.mul(0.3)).add(11.0));
      const low = float(1).sub(smoothstep(3.0, 8.5, p.y));
      const dirt = clamp(n1.sub(0.42).mul(1.3).add(drip.sub(0.55).mul(1.2)).add(low.mul(0.55)), 0.0, 1.0);
      let c = tint.rgb.mul(mix(knit.rgb.mul(1.45), vec3(0.9), isHem));
      const bleach = smoothstep(6.0, 11.5, p.y).mul(0.3).add(n1.mul(0.12));
      c = mix(c, vec3(dot(c, LUMA)).mul(vec3(0.92, 1.06, 0.95)).add(0.015), bleach);
      c = c.mul(mix(vec3(1), vec3(0.58, 0.5, 0.41), dirt.mul(0.85)));
      c = mix(c, vec3(0.5, 0.5, 0.52), ring.mul(isHem));
      // de lejos y de canto la malla tapa más (el punto tiene grosor y se superpone): la cobertura media sube
      const vd = normalize(cameraPosition.sub(p));
      const kA = float(1).add(smoothstep(6.0, 25.0, length(positionView)).mul(0.3))
        .add(float(1).sub(abs(dot(normalWorld, vd))).mul(0.35));
      m.colorNode = vec4(c, mix(min(knit.a.mul(kA), 1.0), hole.oneMinus(), isHem));
      m.roughnessNode = mix(float(0.7), float(0.4), ring.mul(isHem));
      m.metalnessNode = ring.mul(isHem);
      m.side = THREE.DoubleSide;
      if (this.quality === 'low') m.alphaTest = 0.5;
      else m.alphaHash = true;
      // sombra del sol parcial: la malla del 60 % deja pasar luz; máscara aleatoria por celdas de 4 cm que el
      // filtrado de la sombra promedia
      m.maskShadowNode = hash21(floor(vec2(along, p.y).mul(25.0))).lessThan(0.62);
    } else if (kin === 'estancias') {
      // atlas de los interiores (tools/world/atlas_interiores.py): impreso, telas y género; COLOR_0.a = rugosidad
      m.roughnessNode = clamp(tint.a, 0.05, 1.0);
      m.metalnessNode = float(0);
      m.side = THREE.DoubleSide;
    } else if (kin === 'ads') {
      // carteles de la marquesina (lvl/props.py bus_shelter): impresos tras un cristal (brillo nítido) y
      // retroiluminados (COLOR_0.a = intensidad de la luz de dentro; 0 = franja de la parada sin luz)
      const al = texture(await this.tex('ads', 'albedo', true), uv()).rgb;
      m.colorNode = vec4(al.mul(0.85), 1);
      m.emissiveNode = al.mul(tint.a.mul(2.2)).mul(vec3(1.0, 0.97, 0.92)).mul(u.interiorGain);
      m.roughnessNode = float(0.07);
      m.metalnessNode = float(0);
    } else if (kin === 'interior') {
      // interior de tienda (lvl/building.py interior_box): caja real tras el escaparate con el surtido pintado
      // por procedimiento. UV0 en metros de cada cara; COLOR_0.a = (cara·2 + encendida + 0,5)/16.
      const k = floor(tint.a.mul(16.0));
      const face = floor(k.mul(0.5));
      const lit = k.sub(face.mul(2.0));
      const q = uv();
      // tipo de género de la tienda sumado a UV0.u como 100 · tipo (lvl/building.py SHOP_KIND): 0 surtido, 1 cajas,
      // 2 tarros y botellas, 3 textil, 4 libros, 5 cajas de fruta, 6 vacío, 7 zapatería
      const kindI = floor(q.x.div(100.0));
      const qu = q.x.sub(kindI.mul(100.0));
      const qv = q.y.oneMinus();                                          // v del generador (el glTF invierte v)
      const seed = fract(dot(tint.rgb, vec3(0.1291, 0.7823, 0.3771))).mul(97.0);   // semilla moderada
      // estanterías (fondo, laterales y góndola): balda de tablero de 2,8 cm cada 0,42 m, canto claro, sombra en la
      // pared bajo cada balda y el género APOYADO en el tablero (contacto oscuro abajo, cantos sombreados)
      const BAY = 0.42;
      const BOARD = 0.028;
      const row = floor(qv.div(BAY));
      const bd = fract(qv.div(BAY)).mul(BAY);                             // metros sobre el pie de la balda
      const y = bd.sub(BOARD);                                            // altura sobre el tablero
      const rowH = hash21(vec2(row, seed.add(19.1)));
      const above = step(0.0, y);
      const pal = (h1, h2, h3) => mix(vec3(0.38, 0.33, 0.27), vec3(h1, h2, h3).mul(0.5).add(0.15), 0.45).mul(h3.mul(0.5).add(0.6));
      const edges = (f, w) => mix(float(0.78), float(1.0), smoothstep(0.0, w, f)).mul(mix(float(1.0), float(0.8), smoothstep(float(1).sub(w), 1.0, f)));
      // A: envases de pie de 14 cm (cartón, latas, paquetes) con etiqueta
      const cuA = qu.div(0.14);
      const fA = fract(cuA);
      const cA = vec2(floor(cuA), row).add(seed);
      const a1 = hash21(cA);
      const a2 = hash21(cA.add(7.7));
      const a3 = hash21(cA.add(3.3));
      const hA = a2.mul(0.16).add(0.14);
      const inA = step(0.06, fA).mul(step(fA, 0.94)).mul(step(0.18, a1)).mul(above).mul(step(y, hA));
      const vA = clamp(y.div(hA), 0.0, 1.0);
      const pA = pal(a1, a2, a3);
      const colA = mix(pA, pA.mul(0.35).add(vec3(0.5, 0.49, 0.45)), step(abs(vA.sub(0.5)), 0.16).mul(step(0.45, a3)).mul(0.7))
        .mul(mix(float(0.62), float(1.05), smoothstep(0.0, 0.3, vA))).mul(edges(fA, 0.14));
      // B: cajas apiladas de 33 × 10,5 cm (de una a tres), tapa marcada y etiqueta en la testa
      const cuB = qu.div(0.33);
      const fB = fract(cuB);
      const sB = floor(cuB);
      const b1 = hash21(vec2(sB, row).add(seed).add(5.1));
      const b2 = hash21(vec2(sB, row).add(seed).add(9.4));
      const jB = floor(y.div(0.105));
      const vB = fract(y.div(0.105));
      const inB = step(0.02, fB).mul(step(fB, 0.98)).mul(step(0.1, b1)).mul(above).mul(step(jB, floor(b2.mul(2.999)).add(0.5)));
      const bh = hash21(vec2(sB.add(jB.mul(13.0)), row).add(seed).add(2.2));
      const pB = mix(vec3(0.5, 0.4, 0.28), pal(bh, hash21(vec2(bh, 1.3)), hash21(vec2(bh, 2.7))), step(0.45, bh));
      const colB = mix(pB.mul(mix(float(1.0), float(1.12), step(0.76, vB))).mul(mix(float(1.0), float(0.5), step(abs(vB.sub(0.76)), 0.03))),
        vec3(0.82, 0.8, 0.74), step(0.7, fB).mul(step(fB, 0.9)).mul(step(abs(vB.sub(0.4)), 0.17)).mul(0.85))
        .mul(mix(float(0.55), float(1.0), smoothstep(0.0, 0.1, vB))).mul(edges(fB, 0.05));
      // C: tarros y botellas de 7,5 cm: cuerpo redondo (luz de lado), hombro, tapa y etiqueta
      const cuC = qu.div(0.075);
      const fC = fract(cuC);
      const cC = vec2(floor(cuC), row).add(seed.add(3.0));
      const c1 = hash21(cC);
      const c2 = hash21(cC.add(4.4));
      const c3 = hash21(cC.add(8.8));
      const hC = c2.mul(0.12).add(0.11);
      const wC = float(0.38).sub(smoothstep(hC.sub(0.06), hC.sub(0.025), y).mul(c3.mul(0.24)));
      const inC = step(abs(fC.sub(0.5)), wC).mul(step(0.15, c1)).mul(above).mul(step(y, hC));
      const pC = pal(c1, c2, c3);
      const labC = step(abs(y.div(hC).sub(0.42)), 0.17).mul(step(0.35, c3));
      const colC = mix(mix(pC, vec3(0.8, 0.77, 0.68).mul(c2.mul(0.3).add(0.75)), labC.mul(0.8)), vec3(0.72, 0.66, 0.5).mul(c3.add(0.35)), step(hC.sub(0.02), y))
        .mul(mix(float(0.6), float(1.12), smoothstep(0.1, 0.45, fC)).mul(mix(float(1.0), float(0.65), smoothstep(0.55, 0.9, fC))));
      // D: textil doblado en pilas de 30 cm (capas de 3 cm)
      const cuD = qu.div(0.3);
      const fD = fract(cuD);
      const sD = floor(cuD);
      const d1 = hash21(vec2(sD, row).add(seed).add(11.0));
      const hD = hash21(vec2(sD, row).add(seed).add(12.5)).mul(0.15).add(0.09);
      const inD = step(0.04, fD).mul(step(fD, 0.96)).mul(step(0.12, d1)).mul(above).mul(step(y, hD));
      const dh = hash21(vec2(sD.add(floor(y.div(0.03)).mul(7.0)), row).add(seed));
      const colD = pal(dh, hash21(vec2(dh, 5.0)), d1).mul(1.15).mul(mix(float(0.66), float(1.0), smoothstep(0.0, 0.35, fract(y.div(0.03))))).mul(edges(fD, 0.06));
      // E: libros de lomo (3,4 cm), alturas y colores variados, banda del título
      const cuE = qu.div(0.034);
      const fE = fract(cuE);
      const cE = vec2(floor(cuE), row).add(seed.add(21.0));
      const e1 = hash21(cE);
      const e2 = hash21(cE.add(1.7));
      const hE = e2.mul(0.1).add(0.17);
      const inE = step(0.06, fE).mul(step(fE, 0.97)).mul(step(0.05, e1)).mul(above).mul(step(y, hE));
      const colE = pal(e1, e2, hash21(cE.add(6.1))).mul(mix(float(0.7), float(1.05), smoothstep(0.0, 0.4, fE)))
        .add(vec3(0.3, 0.25, 0.12).mul(step(abs(y.div(hE).sub(0.78)), 0.05)));
      // F: cajas de fruta de listones (42 × 12 cm) con la fruta asomando por encima del borde
      const cuF = qu.div(0.42);
      const fF = fract(cuF);
      const f1 = hash21(vec2(floor(cuF), row).add(seed).add(31.0));
      const inCrate = step(0.02, fF).mul(step(fF, 0.98)).mul(above).mul(step(y, 0.12));
      const crateC = mix(vec3(0.2, 0.14, 0.08), vec3(0.48, 0.35, 0.21), step(fract(y.div(0.04)), 0.78)).mul(edges(fF, 0.04));
      const fi = floor(qu.div(0.07));
      const fruitV = vec2(fract(qu.div(0.07)).sub(0.5).mul(0.07), y.sub(0.105).sub(hash21(vec2(fi, row)).mul(0.025)));
      const fruitD = length(fruitV);
      const inFruit = step(fruitD, 0.033).mul(step(0.02, fF)).mul(step(fF, 0.98)).mul(step(0.1, y));
      const fruitC = mix(mix(vec3(0.85, 0.42, 0.06), vec3(0.62, 0.08, 0.05), step(0.5, f1)), vec3(0.35, 0.55, 0.12), step(0.8, f1))
        .mul(float(1.15).sub(fruitD.div(0.033).mul(0.55))).mul(mix(float(0.8), float(1.1), step(0.0, fruitV.y)));
      const inF = max(inCrate, inFruit);
      const colF = mix(crateC, fruitC, inFruit);
      // G: zapatos de perfil (30 cm) apoyados en la balda, de uno y otro lado: suela, talón alto, punta baja y boca
      const cuG = qu.div(0.3);
      const sG = floor(cuG);
      const g1 = hash21(vec2(sG, row).add(seed).add(41.0));
      const uS = mix(fract(cuG), fract(cuG).oneMinus(), step(0.5, hash21(vec2(sG, row).add(seed).add(43.0))));
      const shH = mix(float(0.115), float(0.045), smoothstep(0.3, 0.85, uS)).mul(float(1).sub(smoothstep(0.8, 0.9, uS).mul(0.55)));
      const inG = step(0.1, uS).mul(step(uS, 0.9)).mul(above).mul(step(y, shH)).mul(step(0.1, g1));
      const shoeC = mix(mix(mix(vec3(0.03, 0.03, 0.03), vec3(0.22, 0.11, 0.05), step(0.3, g1)), vec3(0.52, 0.33, 0.16), step(0.55, g1)),
        mix(vec3(0.78, 0.77, 0.74), vec3(0.32, 0.04, 0.06), step(0.9, g1)), step(0.75, g1));
      const colG = mix(shoeC.mul(mix(float(0.7), float(1.15), smoothstep(0.0, 0.1, y))), vec3(0.07, 0.06, 0.05), step(y, 0.013))
        .mul(mix(float(1.0), float(0.35), step(shH.sub(0.012), y).mul(step(uS, 0.42))));
      // tipo de cada balda según la tienda
      const rowsMid = step(1.5, row).mul(step(row, 4.5));
      let T = floor(rowH.mul(4.0));
      T = select(kindI.equal(1.0), select(rowH.lessThan(0.3), float(0), float(1)), T);
      T = select(kindI.equal(2.0), select(rowH.lessThan(0.3), float(0), float(2)), T);
      T = select(kindI.equal(3.0), float(3), T);
      T = select(kindI.equal(4.0), float(4), T);
      T = select(kindI.equal(5.0), select(row.lessThan(2.5), float(5), float(0)), T);
      T = select(kindI.equal(6.0), float(9), T);
      T = select(kindI.equal(7.0), select(rowsMid.greaterThan(0.5), float(6), float(1)), T);
      const isT = (n) => step(abs(T.sub(n)), 0.5);
      const inP = inA.mul(isT(0)).add(inB.mul(isT(1))).add(inC.mul(isT(2))).add(inD.mul(isT(3))).add(inE.mul(isT(4)))
        .add(inF.mul(isT(5))).add(inG.mul(isT(6)));
      const colP = colA.mul(isT(0)).add(colB.mul(isT(1))).add(colC.mul(isT(2))).add(colD.mul(isT(3))).add(colE.mul(isT(4)))
        .add(colF.mul(isT(5))).add(colG.mul(isT(6)));
      // pared del fondo (pintura clara del tono de la tienda), sombra bajo la balda de encima y contacto sobre el tablero
      const wallC = tint.rgb.mul(0.42).add(0.07).mul(float(1).sub(smoothstep(BAY - 0.13, BAY, bd).mul(0.55)))
        .mul(mix(float(0.72), float(1.0), smoothstep(0.0, 0.05, y)));
      // tablero: canto claro, más luz arriba, sombra en la arista de abajo; tira de precios en el canto
      const boardC = mix(vec3(0.62, 0.58, 0.5), tint.rgb, 0.25).mul(mix(float(0.5), float(1.15), smoothstep(0.0, BOARD, bd)))
        .add(vec3(0.18, 0.18, 0.16).mul(step(abs(bd.sub(0.012)), 0.006)).mul(step(fract(qu.div(0.14)), 0.4)));
      const shelves = mix(mix(wallC, colP, clamp(inP, 0.0, 1.0)), boardC, step(bd, BOARD))
        .mul(step(qv, 2.3)).add(tint.rgb.mul(0.5).mul(step(2.3, qv)));
      // suelo: baldosa de 0,33 m en damero; techo: blanco con plafón
      const chk = fract(floor(qu.div(0.33)).add(floor(qv.div(0.33))).mul(0.5)).mul(2.0);
      const floorC = mix(vec3(0.46, 0.44, 0.4), vec3(0.3, 0.28, 0.26), chk);
      // caras: 0-2 paredes con estanterías, 3 suelo, 4 techo, 5 góndola exenta (estanterías), 6 mueble liso
      const isWall = step(face, 2.5).add(step(4.5, face).mul(step(face, 5.5)));
      const isFloor = step(2.5, face).mul(step(face, 3.5));
      const isCeil = step(3.5, face).mul(step(face, 4.5));
      const isFurn = step(5.5, face);
      // mostrador / costados: laminado del tono de la tienda con zócalo oscuro y juntas cada 0,6 m
      const furn = tint.rgb.mul(mix(float(0.45), float(1.0), step(0.09, qv)))
        .mul(mix(float(1.0), float(0.6), step(fract(qu.div(0.6)), 0.012)));
      const alb = shelves.mul(isWall).add(floorC.mul(isFloor)).add(vec3(0.55, 0.54, 0.5).mul(isCeil)).add(furn.mul(isFurn));
      // plafones: tubos de 0,8 × 0,24 m cada 1,6 m a lo ancho, a media profundidad del local
      const lamp = step(abs(fract(qu.div(1.6)).sub(0.5)), 0.25).mul(step(abs(qv.sub(1.3)), 0.12)).mul(isCeil).mul(lit);
      m.colorNode = vec4(alb.mul(0.6), 1);
      // encendida: la luz del local ilumina el género (emisivo ≈ albedo · luz) y el plafón brilla; apagada: penumbra
      const glow = mix(float(0.04), float(0.5), lit).mul(mix(float(1), float(0.75), isFloor));
      m.emissiveNode = alb.mul(glow).mul(vec3(1.0, 0.93, 0.82)).add(vec3(1.0, 0.95, 0.85).mul(lamp).mul(4.0)).mul(u.interiorGain);
      m.roughnessNode = float(0.85);
    } else if (kin === 'emit') {
      // luces prácticas (lvl/props.py): emisivo = COLOR_0.rgb · COLOR_0.a · 40 (escala de la escena)
      m.colorNode = vec4(tint.rgb.mul(0.2), 1);
      m.emissiveNode = tint.rgb.mul(tint.a.mul(40.0)).mul(u.interiorGain);
      m.roughnessNode = float(0.4);
      m.metalnessNode = float(0);
    } else if (kin === 'water') {
      await poolMaterial(m, this, macroNoise); // vaso y chorros de las fuentes: water.js
    } else if (kin === 'water_jet') {
      jetMaterial(m, macroNoise);
    } else if (kin === 'foliage') {
      m.side = THREE.DoubleSide;
      m.alphaTest = 0.5;
      m.roughnessNode = float(0.62);
    } else if (kin === 'fabric') {
      m.side = THREE.DoubleSide;
    } else if (kin === 'bunting') {
      // banderines del patio (lvl/props.py bunting): balanceo con el viento en el vértice. UV0: u = metros a lo
      // largo de la cuerda (fase), v = peso (el exportador glTF invierte v: peso = 1 − uv.y). El mismo
      // desplazamiento con el tiempo del fotograma anterior va a positionPrevious (velocidad para el TRAA).
      m.side = THREE.DoubleSide;
      const wdir = vec3(0.8, 0.0, 0.6);
      const disp = (t) => {
        const u0 = uv();
        const wgt = u0.y.oneMinus();
        const ph = u0.x;
        const gust = sin(t.mul(0.55).add(positionLocal.x.mul(0.07))).mul(0.35).add(0.75);
        const sway = sin(t.mul(1.25).add(ph.mul(0.8))).mul(0.65).add(sin(t.mul(2.7).add(ph.mul(2.1))).mul(0.25));
        const flut = sin(t.mul(8.3).add(ph.mul(13.0))).mul(0.35).mul(smoothstep(0.5, 1.4, wgt));
        return wdir.mul(sway.add(flut).mul(wgt).mul(gust).mul(0.06)).add(vec3(0.0, sway.mul(wgt).mul(0.012), 0.0));
      };
      m.positionNode = Fn((builder) => {
        if (builder.needsPreviousData?.()) positionPrevious.addAssign(disp(time.sub(deltaTime)));
        return positionLocal.add(disp(time));
      })();
    }
    if (def.alfa === 'emision') {
      // rótulos de los mapas de costa: el alfa del albedo es la máscara de lo que se enciende y COLOR_0.a su intensidad
      // (el color, al cuadrado: con tanta ganancia las letras rojas o azules se iban a blanco y no se leía el rótulo)
      m.emissiveNode = m.colorNode.rgb.mul(m.colorNode.rgb).mul(sample(await this.tex(mat, 'albedo', true)).a).mul(tint.a.mul(14.0)).mul(u.interiorGain);
    }
    const lona = mat === 'mp_lona' || kin === 'mp_lona';
    if (lona) {
      // lona, toldos y sombrillas: la luz de atrás la atraviesa. ORM.b (ormB: 'luz') = cuánta deja pasar cada punto; COLOR_0.a = la que le
      // llega por detrás de las lámparas de dentro (0 en lo que no tiene luz detrás)
      const pasa = def.ormB === 'luz' ? P_ORM.b : float(1);
      m.lona = pasa.mul(def.translucido ?? 0.35);
      m.emissiveNode = m.colorNode.rgb.mul(pasa).mul(tint.a).mul(vec3(1.0, 0.75, 0.46)).mul(9.0).mul(u.interiorGain);
      // la tela se hace sombra a sí misma: por la cara en sombra se mira si llega el sol al otro lado
      if (def.doble ?? kin === 'fabric') m.side = THREE.DoubleSide;
      const cara = m.side === THREE.DoubleSide ? normalWorldGeometry.mul(select(frontFacing, float(1), float(-1))) : normalWorldGeometry;
      m.receivedShadowPositionNode = positionWorld.add(u.sol.mul(step(dot(cara, u.sol), 0.0).mul(0.09)));
    } else if (mat === 'mp_vidrio') {
      // vidrio de color que se transparenta: COLOR_0.rgb = color, COLOR_0.a = opacidad de frente; de canto manda el reflejo
      const nv = clamp(dot(normalWorld, normalize(cameraPosition.sub(positionWorld))).abs(), 0.0, 1.0);
      m.colorNode = vec4(tint.rgb, 1);
      m.opacityNode = mix(tint.a, float(0.95), pow(nv.oneMinus(), 5.0));
      m.transparent = true;
      m.depthWrite = false;
      m.side = THREE.DoubleSide;
      m.forceSinglePass = true;
      m.roughnessNode = float(0.05);
      m.metalnessNode = float(0);
      m.envDiffuseNode = float(0.15);
    }
    if (kin === 'signs' || (kin === 'fabric' && !lona) || kin === 'louver' || kin === 'scrim') m.side = THREE.DoubleSide;
    if (kin === 'decals') {
      // calcas: mezcla alfa sobre el suelo/muro, sin escribir profundidad y con desplazamiento de polígono
      const a = (costa ? sample(await this.tex(mat, 'albedo', true)) : texture(await this.tex(mat, 'albedo', true), st)).a;
      // `umbral` (marcas viales): el alfa de la textura es el orden en que se gasta la pintura y COLOR_0.a la parte que queda
      m.colorNode = vec4(m.colorNode.rgb, def.umbral ? smoothstep(0.0, 0.12, a.sub(float(1).sub(tint.a.mul(1.12)))) : a.mul(tint.a));
      m.transparent = true;
      m.depthWrite = false;
      m.polygonOffset = true;
      m.polygonOffsetFactor = -2;
      m.polygonOffsetUnits = -4;
    }
    if (DEBUG_BACKFACES && m.side !== THREE.DoubleSide) {
      // depuración (?backfaces=1): las caras vistas por detrás (normales invertidas) salen en magenta
      m.side = THREE.DoubleSide;
      m.colorNode = select(frontFacing, m.colorNode, vec4(1, 0, 1, 1));
      m.emissiveNode = select(frontFacing, vec3(0), vec3(2, 0, 2));
    }
    return m;
  }

  /** Rasgos de desgaste tras la rotura → P_WF (suciedad, chorretón, humedad | mojado, charco), P_WX (sal, chicle). */
  _wearFactors(mat, WK, isWall, heightInB, costa = false) {
    let w = P_WEAR;
    const agua = costa && !isWall && this.conAgua, cielo = costa && !isWall && this.azulCielo;
    let pelicula = float(0);
    if (agua) {
      // agua del mapa (look.mojado): película que se va secando a rodales de varios metros, con el borde difuso. Solo a cielo abierto: el azul
      // del mapa de desgaste vale 0 bajo techo y de 0,16 a 1 fuera (los charcos y regueros van encima; lvl_costa/level.py)
      const p = positionWorld.xz;
      const rodal = macroNoise(p.mul(0.31).add(19.0)).mul(0.82).add(vnoise(p.mul(2.3).add(4.7)).mul(0.18));
      pelicula = smoothstep(0.3, 0.72, rodal).mul(smoothstep(0.02, 0.14, w.b)).mul(min(this.u.mojado.mul(1.7), 1.0));
    }
    if (cielo) w = vec3(w.r, w.g, clamp(w.b.sub(0.16).div(0.84), 0.0, 1.0));
    const g = P_GRG;
    const dirt = cover(w.r, g.r, cielo ? 0.6 : 0.18).mul(w.r.mul(0.45).add(0.55)).mul(g.b.mul(0.4).add(0.8)).mul(WK.dirt ?? 0);
    if (isWall) {
      const streak = cover(w.g, g.g, 0.3).mul(w.g.mul(0.5).add(0.5)).mul(WK.streak ?? 0);
      const dE = w.b.add(g.r.oneMinus().sub(0.5).mul(0.35));
      const damp = smoothstep(0.32, 0.5, dE).mul(WK.damp ?? 0);
      const salt = max(smoothstep(0.1, 0.24, dE).sub(smoothstep(0.3, 0.46, dE)), 0.0).mul(smoothstep(0.35, 0.75, g.b))
        .mul(WK.salt ?? 0);
      P_WF.assign(vec4(dirt, streak, damp, 0.0));
      P_WX.assign(vec2(salt, 0.0));
      return;
    }
    const kW = WK.wet ?? 0;
    const wet = cielo ? smoothstep(0.1, 0.5, w.b.add(g.r.sub(0.5).mul(0.16))).mul(kW) : cover(clamp(w.b.mul(1.35), 0.0, 1.0), g.r.oneMinus(), 0.25).mul(kW);
    // el agua llena primero lo bajo: juntas del adoquín / losas (altura del ORM) y, sin altura, el centro
    const level = clamp(w.b.sub(0.55).div(0.45), 0.0, 1.0);
    const h = heightInB ? P_ORM.b : float(0.5);
    const puddle = smoothstep(-0.02, 0.04, level.mul(1.1).sub(h).add(g.r.sub(0.5).mul(0.12))).mul(step(0.56, w.b)).mul(kW);
    let gum = float(0);
    if (WK.gum) {
      // chicles: uno como mucho por celda de 0,55 m, 6-14 mm, más donde hay más suciedad; fuera de 9 m serían
      // subpíxel (centelleo) y se apagan
      const pw = positionWorld.xz;
      const c = floor(pw.div(0.55));
      const ctr = c.add(vec2(hash21(c.add(17.3)), hash21(c.add(41.7))).mul(0.6).add(0.2)).mul(0.55);
      const r = hash21(c.add(5.1)).mul(0.008).add(0.006);
      const d = length(pw.sub(ctr));
      const aa = max(fwidth(d), 1e-4);
      const dens = float(WK.gum).mul(w.r.mul(1.2).add(0.6));
      gum = float(1).sub(smoothstep(r.sub(aa), r.add(aa), d)).mul(step(hash21(c), dens))
        .mul(float(1).sub(smoothstep(5.0, 9.0, length(positionView)))).mul(hash21(c.add(9.9)).mul(0.4).add(0.6));
    }
    P_WF.assign(vec4(dirt, 0.0, wet, puddle));
    P_WX.assign(vec2(agua ? pelicula.mul(kW).mul(wet.oneMinus()) : 0.0, gum));
  }

  _variation(mat, col, hasWear = false) {
    const p = positionWorld;
    if (WALLS.has(mat)) {
      // variación de color a gran escala + (sin mapa de desgaste) suciedad/humedad en la base del muro
      const n = macroNoise(vec2(p.x.add(p.z), p.y).mul(0.21));
      const n2 = macroNoise(vec2(p.x.sub(p.z).mul(0.9), p.y.mul(1.7)).mul(0.6));
      const v = mix(float(0.86), float(1.08), n).mul(mix(float(0.94), float(1.04), n2));
      if (hasWear || !this.flatGround) return col.mul(v);
      const base = smoothstep(0.0, 1.25, p.y).mul(0.32).add(0.68);
      const grime = mix(float(1), base, this.u.grime);
      return col.mul(v).mul(grime);
    }
    if (GROUND.has(mat)) {
      // tres escalas (≈ 22 m, 7 m y 2 m) para romper la repetición; más contraste en el asfalto
      const n0 = macroNoise(p.xz.mul(0.045).add(7.0));
      const n = macroNoise(p.xz.mul(0.13));
      const n2 = macroNoise(p.xz.mul(0.47).add(31.0));
      const a = mat === 'asphalt' ? 0.7 : 0.78;
      return col.mul(mix(float(a), float(1.12), n0)).mul(mix(float(0.86), float(1.08), n)).mul(mix(float(0.93), float(1.05), n2));
    }
    return col;
  }

  _flatColor(mat, def, tint) {
    const avg = def.avg || [0.5, 0.5, 0.5];
    if (mat === 'flat') return vec4(tint.rgb, 1);
    const base = vec3(avg[0], avg[1], avg[2]);
    if (def.tint !== false) return vec4(base.mul(tint.rgb).mul(1.6), 1);
    return vec4(base, 1);
  }

  _flatPBR(m, mat, def, tint) {
    if (mat === 'flat') {
      m.roughnessNode = tint.a;
      m.metalnessNode = float(0);
    } else {
      m.roughnessNode = float(def.avgRough ?? 0.8);
      m.metalnessNode = float(def.avgMetal ?? 0);
    }
  }

  dispose() {
    for (const p of this.cache.values()) p.then((m) => m.dispose(), () => {}); // alguno puede no haber llegado (corte de red)
    this.cache.clear();
  }
}
