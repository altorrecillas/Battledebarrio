// Uniforme y botas de los soldados (NodeMaterial: WebGPU y WebGL2).
//
// Hace dos cosas:
//  1. nodosTela(): color, normal, rugosidad… de la tela para el material del cuerpo (clase 0 de pielMaterial.js):
//       const m = conectaPiel(new MaterialSoldado(), { cabeza, bodyN, bodyORM }, nodosTela({ uniforme, bodyN, bodyORM }, info));
//     Lee tres texturas y ninguna es extra: color del bando, y la mitad izquierda de body_normal / body_orm:
//       v > 1/4     pliegues de pie + costuras (atlas del uniforme, 4096 x 3072)
//       v < 1/4     a la izquierda, la DIFERENCIA de pendientes hacia la pose flexionada (a 1/3 de resolución); a la derecha, los tejidos
//                   (ripstop, sarga, punto, cuero, goma) que se repiten de cerca. En el ORM: oclusión flexionada, y cavidad/tono del hilo.
//                   En la esquina, otros dos juegos de arrugas a menos resolución, también como diferencia: «honda» (en cuclillas, codo recogido) y
//                   «atras» (la pierna que empuja y el brazo que vuelve en la carrera).
//  2. instalaFlexion(): los pliegues cambian con la postura. Cada vértice trae en `_delta` cuánto se mueve la tela (simulada) al flexionar y en
//     `_flex` qué articulaciones mandan en él; el grado de flexión sale de los ángulos del esqueleto en el momento de dibujar, así que no hay que
//     actualizar nada desde fuera. Se suma antes del esqueleto (también en sombras y en el vector de movimiento).
//
// Atributos (tools/characters/blender/hs_uniforme.py):
//   _delta vec4: xyz = desplazamiento en reposo (m), w = tejido (parte entera) + densidad del atlas · 0,5 (fracción). 0 = sin tejido.
//   _flex  vec4: peso de cada articulación. Positivo = brazos (hombro_i, codo_i, hombro_d, codo_d); negativo = piernas (cadera_i, rodilla_i, cadera_d, rodilla_d).
// Las mallas que se fundan con el uniforme (cabeza, manos) los necesitan a cero.
import * as THREE from 'three/webgpu';
import {
  attribute, positionLocal, positionPrevious, positionWorld, normalWorldGeometry, normalViewGeometry, positionView, positionViewDirection, cameraProjectionMatrix, screenSize, frontFacing, select, texture,
  uv, vec2, vec3, vec4, float, mix, uniform, varying, floor, fract, max, dot, smoothstep, If, Fn,
} from 'three/tsl';
import { aclara } from './equipoMaterial.js';
import { normalTexel } from '../../core/TextureCompressor.js';

export const ATRIBUTOS_TELA = ['_delta', '_flex'];
export const TEJIDO = { NADA: 0, RIPSTOP: 1, SARGA: 2, PUNTO: 3, CUERO: 4, GOMA: 5 };

// Ángulos (rad) de referencia de las posturas simuladas: [de pie, flexionado]; se sustituyen con los de uniforme.json.
const ANGULOS = [[0.32, 1.07], [0.51, 1.24], [0.31, 0.87], [0.50, 1.94], [0.26, 1.05], [0.22, 1.65], [0.32, 0.91], [0.10, 1.62]];
// Ángulos (rad) de la postura muy doblada, de donde sale el segundo juego de arrugas (mismo orden; también en uniforme.json).
const HONDO = [1.08, 2.2, 1.08, 2.2, 1.75, 2.34, 1.66, 2.25];
const TOPE = 1.15;                                                     // la tela puede pasarse un poco de la postura simulada

// ------------------------------------------------------------------ grado de flexión a partir del esqueleto
const HUESOS = ['pelvis', 'spine_01', 'spine_03', 'upperarm_l', 'lowerarm_l', 'hand_l', 'upperarm_r', 'lowerarm_r', 'hand_r',
  'thigh_l', 'calf_l', 'foot_l', 'thigh_r', 'calf_r', 'foot_r'];
const _p = new Float64Array(HUESOS.length * 3);
const _porEsqueleto = new WeakMap();

function angulo(a, b, c, d) {                                          // entre los vectores a→b y c→d (índices en _p)
  const x1 = _p[b * 3] - _p[a * 3], y1 = _p[b * 3 + 1] - _p[a * 3 + 1], z1 = _p[b * 3 + 2] - _p[a * 3 + 2];
  const x2 = _p[d * 3] - _p[c * 3], y2 = _p[d * 3 + 1] - _p[c * 3 + 1], z2 = _p[d * 3 + 2] - _p[c * 3 + 2];
  const n = Math.sqrt((x1 * x1 + y1 * y1 + z1 * z1) * (x2 * x2 + y2 * y2 + z2 * z2));
  return n > 1e-9 ? Math.acos(Math.max(-1, Math.min(1, (x1 * x2 + y1 * y2 + z1 * z2) / n))) : 0;
}

const _f = new Float64Array(3);
/** Hacia dónde mira el tronco: (der→izq) x (abajo→arriba). */
function frente(der, izq, abajo, arriba) {
  const ax = _p[izq * 3] - _p[der * 3], ay = _p[izq * 3 + 1] - _p[der * 3 + 1], az = _p[izq * 3 + 2] - _p[der * 3 + 2];
  const bx = _p[arriba * 3] - _p[abajo * 3], by = _p[arriba * 3 + 1] - _p[abajo * 3 + 1], bz = _p[arriba * 3 + 2] - _p[abajo * 3 + 2];
  const x = ay * bz - az * by, y = az * bx - ax * bz, z = ax * by - ay * bx, n = 1 / Math.max(Math.sqrt(x * x + y * y + z * z), 1e-9);
  _f[0] = x * n; _f[1] = y * n; _f[2] = z * n;
}
/** 0..1: cuánto apunta hacia delante el hueso a→b (escalón suave entre g0 y g1). */
function delante(a, b, g0, g1) {
  const x = _p[b * 3] - _p[a * 3], y = _p[b * 3 + 1] - _p[a * 3 + 1], z = _p[b * 3 + 2] - _p[a * 3 + 2];
  const c = (x * _f[0] + y * _f[1] + z * _f[2]) / Math.max(Math.sqrt(x * x + y * y + z * z), 1e-9);
  const t = Math.max(0, Math.min(1, (c - g0) / (g1 - g0)));
  return t * t * (3 - 2 * t);
}

/** Flexión 0..1,15 de las 8 articulaciones: { brazos: Vector4, piernas: Vector4 }. Se calcula una vez por fotograma y esqueleto. */
export function flexionDe(skeleton, frameId = -1) {
  let e = _porEsqueleto.get(skeleton);
  if (!e) {
    const por = new Map(skeleton.bones.map((b) => [b.name, b]));
    const huesos = HUESOS.map((n) => por.get(n) || null);
    e = { huesos, ok: huesos.every(Boolean), brazos: new THREE.Vector4(), piernas: new THREE.Vector4(), brazos2: new THREE.Vector4(), piernas2: new THREE.Vector4(), atras: new THREE.Vector4(), frame: null };
    _porEsqueleto.set(skeleton, e);
  }
  if (!e.ok || (frameId >= 0 && e.frame === frameId)) return e;
  e.frame = frameId;
  for (let i = 0; i < HUESOS.length; i++) {
    const m = e.huesos[i].matrixWorld.elements;
    _p[i * 3] = m[12]; _p[i * 3 + 1] = m[13]; _p[i * 3 + 2] = m[14];
  }
  // hombro y cadera solo cuentan hacia delante, que es hacia donde se simuló la tela: ni la pierna que se queda atrás en la zancada ni el brazo
  // echado atrás llevan pliegues de estar sentado o de apuntar (misma cuenta que flexion() de hs_prenda.py)
  const k = (i, a) => Math.max(0, Math.min(TOPE, (a - ANGULOS[i][0]) / (ANGULOS[i][1] - ANGULOS[i][0])));
  // hombro: del eje del tronco (hacia abajo) al brazo; codo: del brazo al antebrazo; cadera y rodilla, igual con la pierna
  // segundo juego: de la postura flexionada a la muy doblada. Donde las dos casi coinciden (algún hombro) no entra
  const k2 = (i, a) => { const d = HONDO[i] - ANGULOS[i][1]; return d > 0.12 ? Math.max(0, Math.min(1, (a - ANGULOS[i][1]) / d)) : 0; };
  let a = angulo(2, 0, 3, 4), b = angulo(3, 4, 4, 5), c = angulo(2, 0, 6, 7), d = angulo(6, 7, 7, 8);
  frente(6, 3, 0, 2);
  let p = delante(3, 4, 0, 0.4), q = delante(6, 7, 0, 0.4);
  e.brazos.set(k(0, a) * p, k(1, b), k(2, c) * q, k(3, d));
  e.brazos2.set(k2(0, a) * p, k2(1, b), k2(2, c) * q, k2(3, d));
  e.atras.x = delante(3, 4, -0.08, -0.50); e.atras.y = delante(6, 7, -0.08, -0.50);
  a = angulo(1, 0, 9, 10); b = angulo(9, 10, 10, 11); c = angulo(1, 0, 12, 13); d = angulo(12, 13, 13, 14);
  frente(12, 9, 0, 1);
  p = delante(9, 10, -0.05, 0.4); q = delante(12, 13, -0.05, 0.4);
  e.piernas.set(k(4, a) * p, k(5, b), k(6, c) * q, k(7, d));
  e.piernas2.set(k2(4, a) * p, k2(5, b), k2(6, c) * q, k2(7, d));
  e.atras.z = delante(9, 10, -0.08, -0.40); e.atras.w = delante(12, 13, -0.08, -0.40);
  return e;
}

const _cero = new THREE.Vector4();
const mando = (n) => uniform(new THREE.Vector4()).onObjectUpdate(({ object, frameId }) => (object?.skeleton ? flexionDe(object.skeleton, frameId)[n] : _cero));
const uBrazos = mando('brazos'), uPiernas = mando('piernas'), uBrazos2 = mando('brazos2'), uPiernas2 = mando('piernas2'), uAtras = mando('atras');

/** Grado de flexión en este vértice (0 de pie, 1 postura simulada). */
const kFlexion = () => {
  const f = attribute('_flex', 'vec4');
  return dot(max(f, vec4(0)), uBrazos).add(dot(max(f.negate(), vec4(0)), uPiernas));
};

/** Cuánto entran los otros dos juegos de arrugas: x = muy doblado, y = echado atrás (solo hombros y caderas). */
const kArrugas = () => {
  const f = attribute('_flex', 'vec4'), b = max(f, vec4(0)), p = max(f.negate(), vec4(0));
  return vec2(dot(b, uBrazos2).add(dot(p, uPiernas2)), dot(vec4(b.x, b.z, p.x, p.z), uAtras));
};

let _puesto = false;
/** Hace que todo material de nodos sume el desplazamiento de la tela en las mallas con `_delta` y `_flex`. Llamar una vez, antes de compilar materiales. */
export function instalaFlexion() {
  if (_puesto) return;
  _puesto = true;
  const P = THREE.NodeMaterial.prototype;
  const original = P.setupPosition;
  P.setupPosition = function setupPositionConTela(builder) {
    if (builder.object?.isSkinnedMesh && builder.hasGeometryAttribute('_delta') && builder.hasGeometryAttribute('_flex')) {
      const d = attribute('_delta', 'vec4').xyz.mul(kFlexion()).toVar('deltaTela');
      positionLocal.addAssign(d);
      if (builder.needsPreviousData()) positionPrevious.addAssign(d);
    }
    return original.call(this, builder);
  };
}

/**
 * Deja una geometría lista para fundirla con el uniforme: ceros en los atributos de la tela que le falten y tangentes por vértice. Sin tangentes,
 * three saca el marco del mapa de normales de las derivadas, que es fijo en cada triángulo, y en los pliegues hondos se ven las facetas de la malla.
 */
export function completaTela(geo) {
  const n = geo.attributes.position.count;
  for (const a of ATRIBUTOS_TELA) if (!geo.attributes[a]) geo.setAttribute(a, new THREE.BufferAttribute(new Float32Array(n * 4), 4));
  if (!geo.attributes.tangent) geo.computeTangents();
  return geo;
}

/**
 * Junta _delta, _flex y tangent en un solo búfer de vértices: WebGPU garantiza 8 y sueltos se usarían los 8. Llamar al final, con la geometría ya fundida.
 */
export function entrelazaTela(geo) {
  const nombres = [...ATRIBUTOS_TELA, 'tangent'], n = geo.attributes.position.count;
  const b = new THREE.InterleavedBuffer(new Float32Array(n * 12), 12);
  nombres.forEach((nom, k) => {
    const a = geo.attributes[nom];
    for (let i = 0; i < n; i++) for (let c = 0; c < 4; c++) b.array[i * 12 + k * 4 + c] = a.getComponent(i, c);
    geo.setAttribute(nom, new THREE.InterleavedBufferAttribute(b, 4, k * 4));
  });
  return geo;
}

/**
 * Punto desde el que un píxel del soldado pregunta por la sombra: el de la superficie, sacado `aire` metros por la normal suave. Quita los dientes
 * que deja la malla en el borde de su propia sombra (ingle, axila). Es un retoque pequeño y opcional; las facetas las quitan las tangentes de completaTela().
 *   material.receivedShadowPositionNode = posicionSombra();
 */
export const posicionSombra = (aire = 0.012) => positionWorld.add(normalWorldGeometry.mul(aire));

/**
 * La tela se dobla mucho en corvas, ingles y codos, y algún triángulo queda del revés: a una sola cara se vería un agujero. Aquí se pinta por
 * las dos: en un triángulo vuelto manda la normal suave de la prenda, y solo en los interiores de verdad (puño, cuello, bajo) se invierte.
 * Cabezas, pelo y manos (clase 1 en adelante) siguen a una cara. Llamar después de conectaPiel().
 */
export function telaDosCaras(m) {
  const vuelto = frontFacing.not().and(dot(normalViewGeometry, positionViewDirection).greaterThan(0));
  m.side = THREE.DoubleSide;
  m.shadowSide = THREE.BackSide;                                       // la sombra, como hasta ahora
  m.normalNode = m.normalNode.mul(select(vuelto, float(-1), float(1)));
  m.maskNode = frontFacing.or(uv().x.lessThan(1));
  return m;
}

// ------------------------------------------------------------------ material
/**
 * @param {{uniforme: THREE.Texture, bodyN: THREE.Texture, bodyORM: THREE.Texture, suelto?: boolean}} tex  suelto: normal y ORM son solo la mitad del uniforme
 * @param {object} info  uniforme.json (tex_uniforme.py); luz: cuánto se aclara el color (1 = como está pintado)
 * @returns nodos { color, normal, rugosidad, ao, especular, brillo, brilloRug, metal } para conectaPiel()
 */
export function nodosTela(tex, info) {
  info.angulos?.forEach((a, i) => { ANGULOS[i] = a; });
  info.arrugas?.angulos?.forEach((a, i) => { HONDO[i] = a; });
  const U = uv();
  // todo lo que va por vértice, en una sola variable entre etapas (WebGPU admite 16 y el sombreador del soldado ya usa casi todas):
  // x = tejido y densidad, y = flexión, zw = los otros dos juegos de arrugas
  const vt = varying(vec4(attribute('_delta', 'vec4').w, kFlexion(), kArrugas()), 'vTela');
  const d = vt.x, k = vt.y.toVar('flexTela');
  const id = floor(d.add(1e-3)).toVar('tejido');
  const dens = max(fract(d.add(1e-3)).sub(1e-3).mul(2), 0.05);
  const medio = tex.suelto ? 1 : 0.5;
  const aAtlas = (p) => vec2(p.x.mul(medio), p.y);
  // --- atlas del uniforme (arriba) y zona flexionada (abajo a la izquierda)
  const uvU = aAtlas(vec2(U.x, U.y.mul(0.75)));
  const uvF = aAtlas(vec2(U.x.mul(4096 / 3 / 4096), U.y.mul(0.25).add(0.75)));
  const col = texture(tex.uniforme, U);
  const pendiente = (t) => { const n = normalTexel(t, tex.bodyN).mul(2).sub(1); return n.xy.div(max(n.z, 0.25)); };
  const orm = texture(tex.bodyORM, uvU);
  const dF = normalTexel(texture(tex.bodyN, uvF), tex.bodyN).xy.mul(2).sub(1).mul(info.rango);
  const esCuero = id.sub(TEJIDO.CUERO).abs().lessThan(0.5).select(float(1), float(0));
  const esGoma = id.sub(TEJIDO.GOMA).abs().lessThan(0.5).select(float(1), float(0));
  const fibra = esCuero.add(esGoma).oneMinus();
  // los otros dos juegos de arrugas: solo se leen donde la postura los pide (xy = pendiente, z = oclusión relativa)
  const mas = Fn(() => {
    const r = vec3(0, 0, 1).toVar();
    const G = info.arrugas;
    if (!G) return r;
    const e = vec2((G.ancho / 4096) * medio, G.alto / 4096), dx = U.dFdx().mul(e).toVar(), dy = U.dFdy().mul(e).toVar();
    for (const [n, w] of [['honda', vt.z], ['atras', vt.w]]) {
      If(w.greaterThan(0.02), () => {
        const a = aAtlas(vec2(U.x.mul(G.ancho).add(G[n][0]).div(4096), U.y.oneMinus().mul(G.alto).add(G[n][1]).div(4096).oneMinus()));
        const t = normalTexel(texture(tex.bodyN, a).grad(dx, dy), tex.bodyN).xy.mul(2).sub(1).mul(info.rango);
        r.assign(vec3(r.xy.add(t.mul(w)), r.z.mul(mix(float(1), texture(tex.bodyORM, a).grad(dx, dy).r.mul(2), w))));
      });
    }
    return r;
  })().toVar('masArrugas');
  // la arruga simulada, algo más marcada: a la distancia de juego la tela tiene que leerse como tela
  const pliegues = pendiente(texture(tex.bodyN, uvU)).add(dF.mul(k)).add(mas.xy).mul(fibra.mul(0.55).add(1));
  const oF = texture(tex.bodyORM, uvF).r.mul(2);
  const ao = orm.r.mul(mix(float(1), oF, k.clamp())).mul(mas.z).toVar('aoTela');

  // --- tejido de cerca: metros sobre el patrón → tesela repetida, con el gradiente de verdad (sin costuras entre repeticiones)
  const px = vec2(U.x.mul(4096), U.y.oneMinus().mul(3072));
  const met = px.div(dens.mul(info.esc));
  const T = Object.values(info.tejidos);
  const porId = (f) => T.reduce((r, t) => id.sub(t.id).abs().lessThan(0.5).select(float(f(t)), r), float(f(T[0])));
  const metros = porId((t) => t.metros), util = porId((t) => t.lado - 2 * t.margen).toVar('ladoTejido');
  const neutra = porId((t) => 1 - (t.media ?? 0.45));                            // que la trama no cambie el tono medio de la tela al acercarse
  const org = vec2(porId((t) => t.x + t.margen), porId((t) => t.y + t.margen));
  const q = met.div(metros).toVar('repTejido');
  const gx = q.dFdx().mul(util).toVar(), gy = q.dFdy().mul(util).toVar();       // téxeles de tejido por píxel de pantalla
  const huella = max(dot(gx, gx), dot(gy, gy)).sqrt();
  // lo mismo visto de frente, por distancia: la derivada de la UV salta de un triángulo a otro y encendía y apagaba la trama a parches
  const deFrente = positionView.z.negate().mul(2).div(cameraProjectionMatrix.element(1).y.mul(screenSize.y)).mul(util).div(metros);
  // la trama se ve hasta un metro: los mipmaps van promediando los hilos y dejan la cuadrícula del ripstop (cada 5,5 mm). Más allá, el margen de la
  // tesela ya no protege de su vecina y se apaga (y también donde la tela se ve muy de canto)
  const cerca = smoothstep(42, 19, deFrente).mul(smoothstep(160, 80, huella)).mul(smoothstep(0.5, 0.9, id)).toVar('cercaTela');
  // xy = pendiente, z = cavidad entre hilos, w = tono del hilo; de lejos no se lee
  const tejido = Fn(() => {
    const r = vec4(0, 0, 1, 1).toVar();
    If(cerca.greaterThan(0.004), () => {
      const p = org.add(fract(q).mul(util));
      const e = vec2(medio / 4096, -1 / 4096);
      const a = aAtlas(vec2(p.x.div(4096), p.y.div(4096).oneMinus()));
      const dx = gx.mul(e), dy = gy.mul(e);
      const o = texture(tex.bodyORM, a).grad(dx, dy);
      r.assign(vec4(pendiente(texture(tex.bodyN, a).grad(dx, dy)).mul(cerca), mix(float(1), o.r.add(neutra), cerca), mix(float(1), o.b.mul(2), cerca)));
    });
    return r;
  })().toVar('detalleTejido');
  const cav = tejido.z, tono = tejido.w;
  const n = vec3(pliegues.add(tejido.xy), 1).normalize();

  const metal = smoothstep(0.35, 0.65, orm.b);
  const color = aclara(col.rgb, info?.luz ?? 1).mul(tono).mul(cav.mul(0.34).add(0.70))
    .mul(mix(float(1), mix(float(0.66), float(1.07), smoothstep(0.3, 0.95, ao)), fibra)); // en el fondo de los pliegues, más oscura; en las crestas, gastada
  return {
    color,
    normal: n.mul(0.5).add(0.5),
    rugosidad: orm.g.add(cav.oneMinus().mul(0.05)),
    ao: ao.mul(cav.mul(0.25).add(0.75)).min(1),
    // tela 2 % de F0 (la fibra dispersa), cuero y goma 4 %; en los huecos se apaga también el reflejo
    especular: mix(float(0.45), float(0.9), esCuero.add(esGoma)).mul(smoothstep(0.05, 0.6, ao)).add(metal.mul(0.5)),
    brillo: color.mul(0.5).add(0.018).mul(fibra).mul(metal.oneMinus()).mul(ao),
    brilloRug: float(0.62),
    metal,
  };
}
