// Impostores: los árboles y matas del kit vistos de lejos, dos triángulos por planta.
//
// tools/blender/env/impostores.py hornea cada planta desde 12 acimuts y 3 alturas de cámara: color sin luz, normal de la copa,
// oclusión y fondo. Aquí cada planta es un rectángulo que mira a la cámara y se ilumina con el modelo de las hojas de verdad
// (foliage.js), así que a la distancia del cambio las dos versiones salen iguales. docs/assets/PROPS.md §4d.
//
//  · Vista: la más cercana a la dirección en que se mira. Con el fondo guardado se recoloca cada píxel donde caería desde la cámara
//    real, y en la franja entre dos vistas se reparten los píxeles entre ambas (tramado que integra el TRAA): no salta al girar.
//  · Luz: normal, oclusión y manchas de tono en su sitio del mundo. Para la sombra que la copa se hace a sí misma, la vista horneada
//    más próxima al sol hace de mapa de sombra; la de lo demás sale de las cascadas, leída por delante de la copa.
//  · Sombra: en las cascadas el rectángulo mira al sol y enseña la vista de ese lado. Las plantas que quedan lejos de la zona de
//    juego no entran en las cascadas (la última perdería definición): su sombra es la silueta tendida sobre la ladera.
//  · Cambio con la planta de verdad: las dos se funden con el mismo tramado, complementario, según la distancia de cada píxel
//    (`lejania` en foliage.js), con el zoom de la mira descontado.
//  · Velocidad para el TRAA: la de un punto quieto del mundo (más el balanceo). El giro del rectángulo no es movimiento.
//
// Solo TSL. Texturas: color (BC7), normal y oclusión + fondo (BC5): tres por sombreador.
import * as THREE from 'three/webgpu';
import {
  Fn, If, float, int, vec2, vec3, vec4, attribute, uniformArray, varyingProperty, property, texture, positionPrevious,
  positionView, cameraPosition, cameraViewMatrix, screenCoordinate, interleavedGradientNoise, dFdx, dFdy, max, min, mix, clamp, floor, fract, round,
  smoothstep, step, select, dot, cross, sqrt, exp, log2, sin, cos, atan, asin, length, normalize, mx_noise_float,
} from 'three/tsl';
import { comun } from '../render/comun.js';
import { FoliageMaterial, FoliageLightingModel, SPECIES } from './foliage.js';
import { fxOnlyColor } from '../fx/fxMRT.js';

const BASE = import.meta.env.BASE_URL || '/';
const DIR = BASE + 'assets/env/impostors/';
const TAU = Math.PI * 2;
const K = 10; // vec4 por planta en la tabla
const NE = 3; // alturas de cámara horneadas, a intervalos iguales
const EDICION = '?v=2'; // ficha y atlas van juntos: al cambiar el formato, que el navegador no mezcle los de antes con los nuevos
/** m alrededor de la zona de juego en los que una planta de `arboles` proyecta sombra en las cascadas */
const ALCANCE_SOMBRA = 70;
/** m alrededor de la zona de juego en los que una planta de `arboles` tiene además su modelo de verdad al acercarse */
export const ALCANCE_MODELO = 45;

let _ficha = null;
/** Ficha de los atlas (impostores.json) o null si no están publicados. `?impostores=0` los apaga. */
export async function fichaImpostores(engine) {
  if (/[?&]impostores=0\b/.test(globalThis.location?.search || '')) return null;
  _ficha ??= engine.assets.json(DIR + 'impostores.json' + EDICION).catch((e) => { console.warn('[impostores] sin atlas', e.message); if (e.corte) _ficha = null; return null; });
  return _ficha;
}

/**
 * Distancia (m, a 80° de campo) a la que una planta empieza a cambiarse por su impostor y a la que ya solo queda él: donde el modelo
 * fino daría paso al simplificado (`lod`, el lod_dist del kit). Así el simplificado casi no se usa y solo hay un cambio, fundido.
 */
export function rangoImpostor(p) {
  return [p.lod * 0.8, p.lod];
}

/**
 * `arboles` del mapa → [{ id, x, y, z, giro, escala }]. Por planta, una lista llana de cinco en cinco (x, y, z, giro, escala) o una
 * lista de listas.
 */
export function leeArboles(arboles) {
  const out = [];
  for (const [id, l] of Object.entries(arboles || {})) {
    const a = Array.isArray(l[0]) ? l.flat() : l;
    for (let i = 0; i + 4 < a.length; i += 5) out.push({ id, x: a[i], y: a[i + 1], z: a[i + 2], giro: a[i + 3], escala: a[i + 4] });
  }
  return out;
}

/** Página del atlas con más plantas de la lista (un mapa usa una sola: un material y tres texturas); null si no hay ninguna. */
export function paginaDe(ficha, lista) {
  const cuenta = {};
  for (const p of lista) { const g = ficha.plantas[p.id]?.pagina; if (g) cuenta[g] = (cuenta[g] || 0) + 1; }
  return Object.keys(cuenta).sort((a, b) => cuenta[b] - cuenta[a])[0] ?? null;
}

/**
 * Cota e inclinación del suelo bajo cada planta (`mallas`: terreno del mapa). La sierra del fondo está muy simplificada: allí se
 * admite más diferencia con la cota medida. Las que no tienen suelo cerca quedan como estaban.
 */
export function asienta(lista, mallas) {
  const C = 12, celdas = new Map();
  for (const p of lista) {
    p.gx = p.gz = 0;
    p.dy = Infinity;
    const k = `${Math.floor(p.x / C)},${Math.floor(p.z / C)}`;
    (celdas.get(k) ?? celdas.set(k, []).get(k)).push(p);
  }
  const a = new THREE.Vector3(), b = new THREE.Vector3(), c = new THREE.Vector3();
  let X0 = Infinity, X1 = -Infinity, Z0 = Infinity, Z1 = -Infinity;
  for (const p of lista) { X0 = Math.min(X0, p.x); X1 = Math.max(X1, p.x); Z0 = Math.min(Z0, p.z); Z1 = Math.max(Z1, p.z); }
  for (const m of mallas) {
    const margen = m.userData.backdrop ? 30 : 4;
    const pos = m.geometry.attributes.position, ix = m.geometry.index;
    const n = ix ? ix.count : pos.count;
    for (let i = 0; i < n; i += 3) {
      a.fromBufferAttribute(pos, ix ? ix.getX(i) : i).applyMatrix4(m.matrixWorld);
      b.fromBufferAttribute(pos, ix ? ix.getX(i + 1) : i + 1).applyMatrix4(m.matrixWorld);
      c.fromBufferAttribute(pos, ix ? ix.getX(i + 2) : i + 2).applyMatrix4(m.matrixWorld);
      const x0 = Math.max(X0, Math.min(a.x, b.x, c.x)), x1 = Math.min(X1, Math.max(a.x, b.x, c.x));
      const z0 = Math.max(Z0, Math.min(a.z, b.z, c.z)), z1 = Math.min(Z1, Math.max(a.z, b.z, c.z));
      if (x0 > x1 || z0 > z1) continue;
      const det = (b.z - c.z) * (a.x - c.x) + (c.x - b.x) * (a.z - c.z);
      if (Math.abs(det) < 1e-9) continue;
      const gx = ((a.y - c.y) * (b.z - c.z) - (b.y - c.y) * (a.z - c.z)) / det, gz = ((b.y - c.y) * (a.x - c.x) - (a.y - c.y) * (b.x - c.x)) / det;
      for (let u = Math.floor(x0 / C); u <= Math.floor(x1 / C); u++) for (let v = Math.floor(z0 / C); v <= Math.floor(z1 / C); v++) {
        for (const p of celdas.get(`${u},${v}`) || []) {
          const l0 = ((b.z - c.z) * (p.x - c.x) + (c.x - b.x) * (p.z - c.z)) / det, l1 = ((c.z - a.z) * (p.x - c.x) + (a.x - c.x) * (p.z - c.z)) / det;
          if (l0 < -1e-4 || l1 < -1e-4 || l0 + l1 > 1.0001) continue;
          const d = c.y + gx * (p.x - c.x) + gz * (p.z - c.z) - p.y;
          if (Math.abs(d) < Math.min(margen, Math.abs(p.dy))) { p.dy = d; p.gx = gx; p.gz = gz; }
        }
      }
    }
  }
  for (const p of lista) {
    // en cuesta se hunde un poco: el pie del modelo es plano y asomaría por el lado de abajo
    if (p.dy < Infinity) p.y += p.dy - Math.min(0.35, Math.hypot(p.gx, p.gz) * 0.25 * p.escala);
    delete p.dy;
  }
}

/** Luz de las hojas (foliage.js) con la sombra que la copa se hace a sí misma. */
class LuzImpostor extends FoliageLightingModel {
  direct(data, builder) {
    if (data.lightNode?.light?.isDirectionalLight) data = { ...data, lightColor: data.lightColor.mul(this.fp.propia) };
    super.direct(data, builder);
  }
}

class ImpostorMaterial extends FoliageMaterial {
  static get type() { return 'ImpostorMaterial'; }
  setupLightingModel() { return new LuzImpostor(this.foliageParams); }
}

/** Gira `v` alrededor de Y: de los ejes de la planta a los del mundo (cs = coseno y seno del giro); con `inv`, al revés. */
const gira = (v, cs, inv = false) => (inv
  ? vec3(v.x.mul(cs.x).sub(v.z.mul(cs.y)), v.y, v.x.mul(cs.y).add(v.z.mul(cs.x)))
  : vec3(v.x.mul(cs.x).add(v.z.mul(cs.y)), v.y, v.z.mul(cs.x).sub(v.x.mul(cs.y))));

/** derecha y arriba de una cámara que mira la planta desde la dirección D */
const ejes = (D) => {
  const r = vec3(D.z, 0, D.x.negate()).div(max(length(D.xz), 1e-4));
  return { r, u: cross(D, r) };
};

/**
 * @param {object} o
 * @param {object[]} o.lista plantas ({ id, x, y, z, giro, escala, cerca }); `cerca`: tiene su modelo de verdad para cuando se está al lado
 * @param {object} o.foliage createFoliage()
 * @param {THREE.Vector3} o.sol dirección hacia el sol
 * @param {{x0,x1,z0,z1}} [o.zona] zona de juego
 */
export async function creaImpostores(engine, grupo, { lista, ficha, pagina, foliage, envDiffuse, sol, zona = null, escalaLuz = 1 }) {
  lista = lista.filter((p) => ficha.plantas[p.id]?.pagina === pagina);
  if (!lista.length) return null;
  const t0 = performance.now();

  const pag = ficha.paginas[pagina], [W, H] = pag.tam;
  const carga = (f, srgb) => engine.assets.texture(DIR + f + EDICION, { srgb, flipY: false, wrap: THREE.ClampToEdgeWrapping, anisotropy: 1, normal: !srgb });
  const [tCol, tNor, tAux] = await Promise.all([carga(pag.color, true), carga(pag.normal, false), carga(pag.aux, false)]);
  for (const t of [tCol, tNor, tAux]) { t.minFilter = THREE.LinearMipmapLinearFilter; t.generateMipmaps = !t.isCompressedTexture; }

  // en Baja los mipmaps grandes no se suben (preset.texMax): el que se lee nunca es más fino que este
  const salta = Math.max(0, Math.round(Math.log2(W / (tCol.image?.width || W))));

  // ---------------- tabla de plantas
  const ids = [...new Set(lista.map((p) => p.id))].sort();
  const tabla = [];
  for (const id of ids) {
    const p = ficha.plantas[id], sp = p.sp ? { ...SPECIES.default, ...p.sp } : SPECIES[p.especie] || SPECIES.default, v = p.vistas;
    const [d0, d1] = rangoImpostor(p);
    const m = 0.5 / p.ppm;
    // cobertura por mipmap ≈ 1 + a·m + b·m² (por mínimos cuadrados con los cinco primeros)
    let s2 = 0, s3 = 0, s4 = 0, y1 = 0, y2 = 0;
    p.cob.slice(1, 5).forEach((c, i) => { const x = i + 1; s2 += x * x; s3 += x ** 3; s4 += x ** 4; y1 += (c - 1) * x; y2 += (c - 1) * x * x; });
    const det = s2 * s4 - s3 * s3;
    tabla.push(
      ...v.map((b) => new THREE.Vector4(b.x / W, b.y / H, b.h / H, b.col)), // 0–2: bloque del atlas de cada altura
      new THREE.Vector4(p.w / W, p.w * m, p.fondo, Math.min(1, Math.max(0.4, p.rug * (sp.rough ?? 1) + 0.12))),
      new THREE.Vector4(...v.map((b) => b.cv), Math.min(...v.map((b) => b.cv - b.h * m))), // centro vertical (m) de las vistas; borde de abajo…
      new THREE.Vector4(...v.map((b) => b.h * m), Math.max(...v.map((b) => b.cv + b.h * m))), // medio alto; …y de arriba del rectángulo
      new THREE.Vector4(...p.centro, p.especie ? p.pie : -p.pie), // w: radio del pie; negativo, planta sin hojas
      new THREE.Vector4(p.especie ? sp.wrap : 0, p.especie ? sp.transK : 0, sp.trans[1], sp.trans[2]),
      new THREE.Vector4(d0, d1, Math.max(p.tam[0], p.tam[2]) / 2, p.tam[1]),
      new THREE.Vector4(p.especie ? sp.tone ?? 1 : 0.3, (y1 * s4 - y2 * s3) / det, (y2 * s2 - y1 * s3) / det, /scrub|esparto/.test(p.especie) ? 1 : 0),
    );
  }
  const T = uniformArray(tabla, 'vec4');
  const F = foliage.uniforms;
  const u = {
    sol: comun(sol.clone().normalize()),
    sigma: comun(12), // cuánto se cierra la sombra por metro de copa que haya por delante…
    margen: comun(0.1), // …a partir de aquí (m: ruido del fondo guardado)
    trasluz: comun(0.3), // sol que dejan pasar las hojas de la propia copa, y cuánto se apaga por metro (como SunShadows.js)
    apaga: comun(1.6),
    propiaMin: comun(0),
    grano: comun(3), // sombra de unas hojas en otras (por m): la que está más honda que sus vecinas, vista desde el sol
    frente: comun(0.2), // con el sol a la espalda, lo que en la copa de verdad se llevan las sombras de hoja a hoja
    detalle: comun(0.55), // escala de las derivadas: < 1, mipmap más fino (lo limpia el TRAA)
    nitidez: comun(1.3), // 1 = cobertura tal cual (blanda); más = copa más recortada
    centro: comun(0.54), // cobertura que cuenta como medio tapado
    fundido: comun(0.09), // media anchura de la franja en que se mezclan dos vistas (0,5 = siempre)
    paralaje: comun(1),
    suave: comun(8), // cuánto se difumina el fondo con que se recoloca cada píxel: con poco, las hojas se arremolinan
    tono: comun(1),
    sombraK: comun(0.62), // fuerza de las sombras tendidas
    ver: comun(0), // depuración: 1 = impostores desde 0 m, 2 = tinte
  };

  // ---------------- nodos comunes
  const esq = attribute('position', 'vec3').xy; // esquina, −1..1
  const aPos = attribute('aPos', 'vec4'); // x, y, z, giro
  const aDat = attribute('aDat', 'vec4'); // ±escala (negativa: sin modelo de cerca), planta, brillo, tono
  const fila = (i, k) => T.element(int(i).mul(K).add(k));

  /** rectángulo de la planta de cara a D (mundo). Devuelve sus piezas; `P` = esquina en el mundo. */
  const cara = (D, esp, esc, cs) => {
    const { r, u: up } = ejes(D);
    const st = vec2(esq.x.mul(fila(esp, 3).y), mix(fila(esp, 4).w, fila(esp, 5).w, esq.y.mul(0.5).add(0.5))).toVar();
    const C = aPos.xyz.add(gira(fila(esp, 6).xyz, cs).mul(esc)).toVar();
    return { st, C, r, up };
  };
  const giro = vec2(cos(aPos.w), sin(aPos.w));
  const escala = aDat.x.abs();

  /** balanceo: el tronco no se mueve y la copa se va hasta 8 cm con las rachas de foliage.js */
  const balanceo = (P, t) => {
    const lado = dot(aPos.xz, F.uWindDir);
    const racha = sin(t.mul(0.55).sub(lado.mul(0.16))).mul(0.5).add(0.5).mul(0.85).add(0.35);
    const h = clamp(P.y.sub(aPos.y).div(5), 0, 1.5);
    const m = sin(t.mul(1.1).sub(lado.mul(0.35))).mul(0.35).add(sin(t.mul(2.37).sub(lado.mul(0.5))).mul(0.12)).add(0.5);
    return vec3(F.uWindDir.x, 0, F.uWindDir.y).mul(m.mul(racha).mul(h).mul(F.uMainAmp).mul(F.uStrength));
  };

  // ---------------- vértices, pase de cámara
  const vST = varyingProperty('vec4', 'vImpST'); // s, t (m), planta, escala
  const vD = varyingProperty('vec4', 'vImpD'); // hacia la cámara (mundo), con modelo de cerca (1/0)
  const vP = varyingProperty('vec4', 'vImpP'); // sitio en el mundo, en el plano central de la planta, por k; y k (abajo)
  const vG = varyingProperty('vec4', 'vImpG'); // coseno y seno del giro, brillo, tono
  const posCamara = Fn((builder) => {
    const esp = round(aDat.y).toVar();
    const t6 = fila(esp, 6), t8 = fila(esp, 8);
    const c0 = aPos.xyz.add(gira(t6.xyz, giro).mul(escala));
    const hacia = cameraPosition.sub(c0).toVar();
    const D = normalize(hacia).toVar();
    const q = cara(D, esp, escala, giro);
    const P = q.C.add(q.r.mul(q.st.x).add(q.up.mul(q.st.y)).mul(escala)).toVar();
    // fuera: las que están tan cerca que solo se ve su modelo, y las que no llegan a un par de píxeles
    const cerca = length(aPos.xz.sub(F.uCam.xz)).mul(F.uZoom);
    const deCerca = step(0, aDat.x);
    const oculta = deCerca.greaterThan(0.5).and(cerca.add(fila(esp, 3).z.mul(escala)).lessThan(t8.x)).and(u.ver.lessThan(0.5));
    const px = t8.w.mul(escala).mul(640).div(max(length(hacia).mul(F.uZoom), 0.1));
    const sale = oculta.or(px.lessThan(1.3));
    vD.assign(vec4(D, deCerca));
    vG.assign(vec4(giro, aDat.z, aDat.w));
    const fuera = vec3(0, -1e5, 0);
    const ahora = balanceo(P, F.uTime).toVar(), Q = P.add(ahora).toVar();
    // lo que la planta apoya por delante del tronco quedaría bajo el suelo: el borde de abajo se adelanta por su mismo rayo de
    // vista. Para que la imagen no se deforme, lo que se interpola va multiplicado por k y en el píxel se divide
    const adelanta = t6.w.abs().mul(escala).mul(esq.y.mul(-0.5).add(0.5));
    const k = max(float(0.2), float(1).sub(adelanta.div(max(length(cameraPosition.sub(Q)), 0.1)))).toVar();
    const R = mix(cameraPosition, Q, k).toVar();
    vST.assign(vec4(q.st.mul(k), esp, escala));
    vP.assign(vec4(Q.mul(k), k));
    // el mismo sitio del mundo un fotograma antes (solo se mueve el balanceo): que la tarjeta gire no cuenta como movimiento
    if (builder.needsPreviousData?.()) positionPrevious.assign(select(sale, fuera, R.add(balanceo(P, F.uTimePrev).sub(ahora))));
    return select(sale, fuera, R);
  })();

  // ---------------- píxel
  const pCol = property('vec3', 'impCol'), pAlfa = property('float', 'impAlfa'), pUmb = property('float', 'impUmbral');
  const pNor = property('vec3', 'impNor'), pAO = property('float', 'impAO'), pHoja = property('float', 'impHoja'), pPropia = property('float', 'impPropia');
  const pP = property('vec3', 'impP'), pSom = property('vec3', 'impSombra'), pLuz = property('vec4', 'impLuz'), pBrillo = property('float', 'impBrillo');

  const NA = ficha.acimuts, E0 = (ficha.alturas[0] * Math.PI) / 180, DE = (ficha.alturas[1] * Math.PI) / 180 - E0;
  /** altura de cámara de la dirección D, en vistas: 0 … NE − 1 */
  const enAltura = (D) => clamp(asin(clamp(D.y, -1, 1)).sub(E0).div(DE), 0, NE - 1);
  /** vista (ia, ie) → base de su cámara en los ejes de la planta */
  const baseVista = (ia, ie) => {
    const az = ia.mul(TAU / NA), el = ie.mul(DE).add(E0);
    const ca = cos(az), sa = sin(az), ce = cos(el), se = sin(el);
    return { r: vec3(ca, 0, sa.negate()), u: vec3(se.negate().mul(sa), ce, se.negate().mul(ca)), D: vec3(sa.mul(ce), se, ca.mul(ce)) };
  };
  /** (a, b) en m dentro de la vista → coordenadas del atlas */
  const enAtlas = (ab, ia, ie, esp) => {
    const e = int(ie), b = T.element(int(esp).mul(K).add(e)).toVar(), t3 = fila(esp, 3);
    const hh = fila(esp, 5).element(e).toVar(), cv = fila(esp, 4).element(e);
    const f = floor(ia.add(0.5).div(b.w)), c = ia.sub(f.mul(b.w));
    const k = vec2(t3.x.div(t3.y.mul(2)), b.z.div(hh.mul(2))).toVar();
    const y = ab.y.sub(cv).toVar();
    return { uv: vec2(b.x.add(c.add(0.5).mul(t3.x)).add(ab.x.mul(k.x)), b.y.add(f.add(0.5).mul(b.z)).sub(y.mul(k.y))), k, dentro: step(ab.x.abs(), t3.y).mul(step(y.abs(), hh)) };
  };

  const pinta = () => {
    const esp = round(vST.z).toVar(), st = vST.xy.div(vP.w).toVar(), sitio = vP.xyz.div(vP.w).toVar(), esc = vST.w, cs = vG.xy;
    const [t3, t6, t7, t8, t9] = [3, 6, 7, 8, 9].map((k) => fila(esp, k).toVar());
    const D = gira(normalize(vD.xyz), cs, true).toVar(); // hacia la cámara, en los ejes de la planta
    const { r, u: up } = ejes(D);
    const R = r.toVar(), U = up.toVar();
    const gx = vec2(dFdx(st.x), dFdx(st.y)).toVar(), gy = vec2(dFdy(st.x), dFdy(st.y)).toVar();

    // --- qué vista: la de al lado entra solo en la franja central entre las dos
    const n0 = interleavedGradientNoise(screenCoordinate.xy.add(vec2(F.uFrame.mul(5.588238)))).toVar();
    const n = fract(n0.mul(17.31)).toVar();
    const reparte = (x) => { // x: parte de la vista siguiente. Devuelve 0 o 1 y deja en `n` el azar que sobra, otra vez uniforme
      const w = mix(step(0.5, x), smoothstep(float(0.5).sub(u.fundido), float(0.5).add(u.fundido), x), F.uDither).toVar();
      const si = n.lessThan(w).toVar();
      n.assign(select(si, n.div(max(w, 1e-4)), n.sub(w).div(max(w.oneMinus(), 1e-4))));
      return select(si, float(1), float(0));
    };
    const fa = atan(D.x, D.z).div(TAU).add(1).mul(NA).toVar();
    const fe = enAltura(D).toVar();
    const ia = floor(fa).add(reparte(fract(fa))).mod(NA).toVar();
    const ie = min(floor(fe).add(reparte(fract(fe))), NE - 1).toVar();
    const V = baseVista(ia, ie);
    const Rj = V.r.toVar(), Uj = V.u.toVar(), Dj = V.D.toVar();

    // --- dónde cae este píxel en esa vista: primero como si todo estuviera en el plano central y luego con su fondo
    const ab0 = vec2(st.x.mul(dot(R, Rj)).add(st.y.mul(dot(U, Rj))), st.x.mul(dot(R, Uj)).add(st.y.mul(dot(U, Uj)))).toVar();
    const q0 = enAtlas(ab0, ia, ie, esp);
    const kk = q0.k.toVar();
    const dUx = vec2(gx.x.mul(kk.x), gx.y.mul(kk.y).negate()).toVar(), dUy = vec2(gy.x.mul(kk.x), gy.y.mul(kk.y).negate()).toVar();
    const pie = max(length(dUx.mul(vec2(W, H))), length(dUy.mul(vec2(W, H)))).toVar(); // texeles por píxel
    const tope = min(float(1), float(20).div(max(pie, 1e-3))); // más allá del quinto mipmap se mezclarían vistas vecinas
    const fino = tope.mul(mix(float(1), u.detalle, F.uDither)).toVar();
    dUx.mulAssign(fino); dUy.mulAssign(fino);
    const difum = max(float(1), min(u.suave, float(24).div(max(pie, 1e-3)))).toVar();
    const fondo0 = texture(tAux, q0.uv).grad(dUx.mul(difum), dUy.mul(difum)).y.mul(2).sub(1).mul(t3.z);
    const ab = ab0.add(vec2(dot(D, Rj), dot(D, Uj)).mul(fondo0).mul(u.paralaje)).toVar();
    const q1 = enAtlas(ab, ia, ie, esp);
    const uv = q1.uv.toVar();
    const c = texture(tCol, uv).grad(dUx, dUy).toVar();
    const nt = texture(tNor, uv).grad(dUx, dUy).xy.mul(2).sub(1).toVar();
    const ax = texture(tAux, uv).grad(dUx, dUy).toVar();
    const d = ax.y.mul(2).sub(1).mul(t3.z).toVar();

    // --- alfa: con TRAA, la cobertura del texel contra el azar; sin él, umbral con la cobertura de cada mipmap compensada
    const mip = clamp(log2(max(pie, 1)), salta, 4.3);
    const cob = mip.mul(mip.mul(t9.z).add(t9.y)).add(1);
    // (el azar ya conserva la cobertura media: solo se compensa lo que quita afilar; las matas, ralas, se afilan menos)
    const a = c.a.mul(mix(cob, sqrt(cob), F.uDither)).mul(q1.dentro);
    pAlfa.assign(mix(a, a.sub(u.centro).mul(u.nitidez).add(0.5), F.uDither));
    pUmb.assign(mix(float(0.5), n.mul(0.98).add(0.01), F.uDither));

    // --- posición en el mundo y fundido con la planta de verdad (mismo tramado que foliage.js, al revés)
    const local = R.mul(st.x).add(U.mul(st.y)).add(D.mul(d)).toVar(); // desde el centro, sin escalar
    pP.assign(sitio.add(vD.xyz.mul(d.mul(esc))));
    const lejos = smoothstep(t8.x, t8.y, length(pP.xz.sub(F.uCam.xz)).mul(F.uZoom));
    const ve = max(lejos, max(vD.w.oneMinus(), step(0.5, u.ver)));
    pUmb.assign(select(n0.greaterThanEqual(ve.oneMinus()), pUmb, float(9)));

    // --- superficie
    // corteza u hoja, por el tono (las matas, todo hoja; la fruta, muy saturada, lleva la luz de la hoja como en la planta de verdad)
    const cr = max(c.r, 1e-3), fruta = smoothstep(0.75, 0.9, c.b.div(cr).oneMinus());
    const hoja = max(max(smoothstep(1.0, 1.07, c.g.div(cr)), fruta), t9.w).mul(step(0, t6.w)).toVar();
    pHoja.assign(hoja);
    const nz = sqrt(max(float(1).sub(dot(nt, nt)), 0));
    pNor.assign(gira(normalize(Rj.mul(nt.x).add(Uj.mul(nt.y)).add(Dj.mul(nz))), cs));
    pAO.assign(ax.x);
    const lejosTono = smoothstep(260, 120, length(positionView));
    const mancha = float(0).toVar();
    If(lejosTono.greaterThan(0), () => { mancha.assign(mx_noise_float(pP.mul(1.15)).mul(lejosTono)); });
    const m = mancha.mul(F.uTone).mul(t9.x).mul(hoja).mul(u.tono);
    const tinte = vec3(vG.w.add(1), 1, vG.w.mul(-1.6).add(1)).mul(vG.z);
    pCol.assign(c.rgb.mul(tinte).mul(vec3(m.mul(0.18).add(1), m.mul(0.09).add(1), m.mul(-0.16).add(1))).mul(m.mul(0.4).add(1)));
    pLuz.assign(t7);
    pBrillo.assign(t3.w);

    // --- autosombra: la vista horneada más próxima al sol hace de mapa de sombra de la planta (fondo y huecos)
    const L = gira(u.sol, cs, true).toVar();
    const sa = round(atan(L.x, L.z).div(TAU).add(1).mul(NA)).mod(NA).toVar(), se = round(enAltura(L)).toVar();
    const S = baseVista(sa, se);
    const qs = enAtlas(vec2(dot(local, S.r), dot(local, S.u)), sa, se, esp);
    const us = qs.uv.toVar();
    const grueso = texture(tAux, us).grad(dUx, dUy).y.mul(2).sub(1).mul(t3.z).sub(dot(local, S.D)); // m de copa por delante
    const tapa = texture(tCol, us).grad(dUx, dUy).a.mul(qs.dentro);
    const m0 = max(grueso.sub(u.margen), 0).mul(esc).toVar();
    const pasa = max(exp(m0.mul(u.sigma).negate()), exp(m0.mul(u.apaga).negate()).mul(u.trasluz).mul(hoja));
    const DL = dot(D, L).toVar();
    const espalda = smoothstep(-0.8, 0.7, DL).mul(u.frente).mul(hoja).oneMinus();
    // el mapa de sombra no llega al detalle de la hoja: lo pone el relieve de la propia vista, el fondo del píxel contra el de alrededor
    const grano = clamp(fondo0.sub(d).mul(DL).mul(esc).mul(u.grano), -0.35, 0.7).mul(hoja).oneMinus();
    pPropia.assign(mix(u.propiaMin, float(1), mix(float(1), pasa, tapa)).mul(espalda).mul(grano));
    // la sombra de los demás se mira por delante del rectángulo que proyecta la suya; y mientras la planta de verdad siga
    // proyectando, por delante de toda la copa
    const sola = smoothstep(0, 5, length(pP.xz.sub(F.uCam.xz)).mul(F.uZoom).sub(t8.y).sub(t3.z.mul(1.5)).sub(3)).max(vD.w.oneMinus());
    const delante = mix(t3.z, float(0.6), sola);
    pSom.assign(pP.add(u.sol.mul(max(delante.sub(dot(local, L)), 0).mul(esc))));
  };

  const mat = new ImpostorMaterial({
    wrap: pLuz.x.mul(pHoja), transK: pLuz.y, transTint: vec3(1.08, pLuz.z, pLuz.w), leafK: pHoja,
    leafNV: F.uLeafNV, leafSpec: F.uLeafSpec, leafHorizon: F.uLeafHorizon, leafSun: F.uLeafSun, gloss: pBrillo, propia: pPropia,
  });
  mat.name = 'impostores';
  mat.preSetup = pinta;
  mat.envDiffuseNode = envDiffuse;
  mat.leafBack = vec3(1.08, pLuz.z, pLuz.w).mul(pLuz.y).mul(0.6).mul(pHoja).mul(F.uLeafBack);
  mat.positionNode = posCamara;
  mat.colorNode = vec4(pCol, pAlfa);
  mat.alphaTestNode = pUmb;
  mat.normalNode = Fn(() => { // al lado visible, como las hojas de verdad
    const N = cameraViewMatrix.transformDirection(pNor);
    const V = positionView.negate().normalize();
    return N.add(V.mul(max(float(0), float(0.1).sub(N.dot(V))))).normalize();
  })();
  mat.aoNode = pAO;
  mat.roughnessNode = max(pBrillo, 0.64);
  mat.metalnessNode = float(0);
  mat.receivedShadowPositionNode = pSom;
  mat.shadowSide = THREE.DoubleSide;
  mat.userData.foliage = 'impostor';
  mat.userData.envProbes = false;

  // ---------------- la vista que ve el sol: para las cascadas y para las sombras tendidas (constante por planta)
  const vSol = varyingProperty('vec2', 'vImpSol');
  /** esquina de cara al sol y su sitio en el atlas (la vista más parecida, sin mezclas) */
  const caraSol = (esp) => {
    const q = cara(u.sol, esp, escala, giro);
    const D = gira(u.sol, giro, true).toVar();
    const { r, u: up } = ejes(D);
    const ia = round(atan(D.x, D.z).div(TAU).add(1).mul(NA)).mod(NA).toVar(), ie = round(enAltura(D)).toVar();
    const V = baseVista(ia, ie);
    const ab = vec2(q.st.x.mul(dot(r, V.r)).add(q.st.y.mul(dot(up, V.r))), q.st.x.mul(dot(r, V.u)).add(q.st.y.mul(dot(up, V.u))));
    const { uv } = enAtlas(ab, ia, ie, esp);
    vSol.assign(uv);
    return q.C.add(q.r.mul(q.st.x).add(q.up.mul(q.st.y)).mul(escala));
  };
  mat.castShadowPositionNode = Fn(() => {
    const esp = round(aDat.y).toVar();
    const P = caraSol(esp).toVar();
    const cerca = length(aPos.xz.sub(F.uCam.xz)).mul(F.uZoom);
    const sale = aDat.x.greaterThan(0).and(cerca.lessThan(fila(esp, 8).x)).and(u.ver.lessThan(0.5));
    return select(sale, vec3(0, -1e5, 0), P.add(balanceo(P, F.uTime)));
  })();
  mat.maskShadowNode = texture(tCol, vSol).a.greaterThan(0.42);

  // ---------------- mallas: sectores alrededor de la zona de juego
  const quad = new Float32Array([-1, -1, 0, 1, -1, 0, 1, 1, 0, -1, 1, 0]);
  const pos = new THREE.BufferAttribute(quad, 3), idx = new THREE.BufferAttribute(new Uint16Array([0, 1, 2, 0, 2, 3]), 1);
  const orden = new Map(ids.map((id, i) => [id, i]));
  const tinta = new THREE.Color();
  const geometria = (l, pendiente = false) => {
    const g = new THREE.InstancedBufferGeometry();
    g.setAttribute('position', pos);
    g.setIndex(idx);
    const A = new Float32Array(l.length * 4), D = new Float32Array(l.length * 4), S = pendiente ? new Float32Array(l.length * 2) : null;
    const caja = new THREE.Box3(), v = new THREE.Vector3();
    l.forEach((p, i) => {
      foliage.instanceTint(p.x, p.z, tinta);
      A.set([p.x, p.y, p.z, p.giro], i * 4);
      D.set([p.cerca ? p.escala : -p.escala, orden.get(p.id), tinta.g, tinta.r / tinta.g - 1], i * 4);
      S?.set([p.gx || 0, p.gz || 0], i * 2);
      const f = ficha.plantas[p.id], r = Math.max(f.fondo, f.w * 0.5 / f.ppm) * p.escala * 1.1;
      caja.expandByPoint(v.set(p.x - r, p.y - 0.4, p.z - r)).expandByPoint(v.set(p.x + r, p.y + (f.tam[1] + 0.4) * p.escala, p.z + r));
    });
    g.setAttribute('aPos', new THREE.InstancedBufferAttribute(A, 4));
    g.setAttribute('aDat', new THREE.InstancedBufferAttribute(D, 4));
    if (S) g.setAttribute('aPend', new THREE.InstancedBufferAttribute(S, 2));
    g.instanceCount = l.length;
    g.boundingBox = caja;
    g.boundingSphere = caja.getBoundingSphere(new THREE.Sphere());
    return g;
  };
  const Z = zona || { x0: Math.min(...lista.map((p) => p.x)), x1: Math.max(...lista.map((p) => p.x)), z0: Math.min(...lista.map((p) => p.z)), z1: Math.max(...lista.map((p) => p.z)) };
  const cx = (Z.x0 + Z.x1) / 2, cz = (Z.z0 + Z.z1) / 2;
  const fuera = (p) => Math.hypot(Math.max(Z.x0 - p.x, 0, p.x - Z.x1), Math.max(Z.z0 - p.z, 0, p.z - Z.z1));
  const grupoImp = new THREE.Group();
  grupoImp.name = 'impostores';
  const mallas = [], lejanas = lista.filter((p) => fuera(p) > ALCANCE_SOMBRA), cercanas = lista.filter((p) => fuera(p) <= ALCANCE_SOMBRA);
  const sectores = (l, n, nombre, sombra) => {
    const s = Array.from({ length: n }, () => []);
    for (const p of l) s[Math.min(n - 1, Math.floor(((Math.atan2(p.x - cx, p.z - cz) + Math.PI) / TAU) * n))].push(p);
    s.forEach((q, i) => {
      if (!q.length) return;
      // de dentro a fuera: jugando se miran desde la zona, así que lo cercano tapa antes a lo lejano
      q.sort((a, b) => Math.hypot(a.x - cx, a.z - cz) - Math.hypot(b.x - cx, b.z - cz));
      const m = new THREE.Mesh(geometria(q), mat);
      m.name = `impostores:${nombre}${i}`;
      m.castShadow = sombra;
      m.receiveShadow = true;
      m.userData.surface = 'foliage';
      m.userData.noCollide = true;
      m.matrixAutoUpdate = false;
      grupoImp.add(m);
      mallas.push(m);
    });
  };
  sectores(cercanas, cercanas.length > 400 ? 4 : 1, 'cerca', true);
  sectores(lejanas, lejanas.length > 2000 ? 8 : 2, 'lejos', false);

  // ---------------- sombras tendidas de las lejanas: un solo dibujo
  let matS = null;
  if (lejanas.length) {
    const aPend = attribute('aPend', 'vec2');
    const vK = varyingProperty('float', 'vImpSomK');
    matS = new THREE.MeshBasicNodeMaterial();
    matS.name = 'impostores.sombras';
    matS.transparent = true;
    matS.depthWrite = false;
    matS.side = THREE.DoubleSide;
    matS.positionNode = Fn(() => {
      const esp = round(aDat.y).toVar();
      const Q = caraSol(esp).toVar();
      const nS = vec3(aPend.x.negate(), 1, aPend.y.negate());
      const cae = dot(nS, u.sol).toVar(); // ladera que mira al sol: la sombra se acorta; de espaldas no hay
      const G = Q.sub(u.sol.mul(dot(nS, Q.sub(aPos.xyz)).div(max(cae, 0.12)))).toVar();
      const hacia = cameraPosition.sub(G).toVar(), dist = length(hacia).toVar();
      const px = fila(esp, 8).w.mul(escala).mul(640).div(max(dist.mul(F.uZoom), 0.1));
      vK.assign(smoothstep(1.2, 5, px).mul(smoothstep(0.1, 0.35, cae)));
      return select(vK.lessThan(0.01), vec3(0, -1e5, 0), G.add(hacia.div(dist).mul(dist.mul(0.006).add(0.12))));
    })();
    matS.colorNode = vec3(0.012, 0.016, 0.024).mul(escalaLuz);
    matS.opacityNode = smoothstep(0.02, 0.8, texture(tCol, vSol).bias(0.8).a).mul(vK).mul(u.sombraK);
    fxOnlyColor(matS);
    const m = new THREE.Mesh(geometria(lejanas, true), matS);
    m.name = 'impostores:sombras';
    m.renderOrder = -5; // antes que los demás transparentes
    m.userData.noCollide = true;
    m.matrixAutoUpdate = false;
    grupoImp.add(m);
    mallas.push(m);
  }
  grupo.add(grupoImp);
  const info = { pagina, plantas: lista.length, conModelo: lista.filter((p) => p.cerca).length, cercanas: cercanas.length, lejanas: lejanas.length, mallas: mallas.length, ms: Math.round(performance.now() - t0) };
  console.info(`[impostores] ${JSON.stringify(info)}`);
  return {
    grupo: grupoImp, uniforms: u, info, material: mat,
    dispose() {
      grupoImp.removeFromParent();
      for (const m of mallas) m.geometry.dispose();
      mat.dispose();
      matS?.dispose();
      for (const t of [tCol, tNor, tAux]) t.dispose(); // se quedan en la caché de recursos, fuera de la gráfica
    },
  };
}
