// Agua de las fuentes: el vaso (lámina opaca que refleja la plaza y enseña el fondo refractado) y los chorros.
//
// El mapa la trae en una sola malla, material `water`; splitWater() separa lo horizontal (vaso) de lo demás (chorros). Datos por vértice:
//   COLOR_0.r  1 = lámina o chorro liso · 0,5 = disco donde rompe un chorro (UV0.x: 0 en el centro, 1 en el borde; UV0.y: fase)
//              · 0,25 = chorro que se deshace al caer (1 − UV0.y: 0 arriba, 1 abajo; UV0.x: fase)
//   COLOR_0.a  profundidad del vaso en metros (1 = sin dato, 0,3 m)
import * as THREE from 'three/webgpu';
import {
  attribute, uv, vec2, vec3, vec4, float, positionWorld, positionLocal, positionView, normalLocal, cameraPosition, normalViewGeometry, time, sin, cos,
  dot, max, min, mix, abs, exp, pow, clamp, smoothstep, step, normalize, length, dFdx, dFdy, refract, transformNormalToView, texture,
} from 'three/tsl';

const G = 9.81;
// Trenes de onda: longitudes de 0,9 m a 6 cm en direcciones repartidas por el ángulo áureo, así no se forma una trama que se repita.
const OLAS = Array.from({ length: 8 }, (_, i) => {
  const L = 0.9 * (0.06 / 0.9) ** (i / 7), k = (2 * Math.PI) / L, a = 0.7 + i * 2.39996;
  return { k, w: Math.sqrt(G * k + 7.3e-5 * k ** 3) * 0.75, x: Math.cos(a), z: Math.sin(a), s: 0.017 * (1 - 0.35 * (i / 7)), f: i * 1.931 };
});

/** Pendiente (x, z) de la lámina en p; `borra` (metros por píxel) quita las olas que no caben en un píxel. */
function pendiente(p, n, borra) {
  let g = vec2(0);
  for (const o of OLAS.slice(0, n)) {
    const c = cos(p.x.mul(o.x * o.k).add(p.y.mul(o.z * o.k)).sub(time.mul(o.w)).add(o.f)).mul(o.s);
    g = g.add(vec2(o.x, o.z).mul(c.mul(smoothstep(0.5, 0.16, borra.mul(o.k / 6.2832)))));
  }
  return g;
}

/** Cáusticas: red de líneas finas de luz en el fondo (crestas de dos ruidos que se cruzan y se mueven a distinto paso). Media ≈ 1. */
function causticas(p, ruido) {
  const cresta = (q) => float(1).sub(abs(ruido(q).mul(2).sub(1))).clamp();
  const w = vec2(sin(p.y.mul(5.1).add(time.mul(0.9))), cos(p.x.mul(4.3).sub(time.mul(0.7)))).mul(0.07);
  const a = cresta(p.add(w).mul(3.1).add(vec2(time.mul(0.11), time.mul(-0.07))));
  const b = cresta(p.sub(w.yx).mul(4.3).add(vec2(time.mul(-0.09), time.mul(0.12))).add(31.7));
  const red = pow(a, 9).add(pow(b, 9).mul(0.7)).add(pow(min(a, b), 3).mul(0.5));
  return red.mul(1.5).add(0.62);
}

/** Vaso: opaco para que lo recojan los reflejos en pantalla (SSR); el fondo se calcula, no se transparenta. */
export async function poolMaterial(m, lib, ruido) {
  const bajo = lib.quality === 'low';
  const n = bajo ? 5 : OLAS.length;
  const c0 = attribute('color', 'vec4');
  const p = positionWorld.xz;
  const px = dFdx(p).toVar(), py = dFdy(p).toVar();
  const pie = max(length(px), length(py)); // m por píxel
  const p2 = p.add(vec2(ruido(p.mul(0.8)), ruido(p.mul(0.8).add(19.7))).mul(0.22)); // las ondas no van rectas
  let g = pendiente(p2, n, pie);
  // donde rompe el chorro: anillos que se abren y espuma
  const disco = step(abs(c0.r.sub(0.5)), 0.1);
  const d = uv().x.toVar();
  const q = vec2(dFdx(d), dFdy(d));
  const det = px.x.mul(py.y).sub(px.y.mul(py.x));
  const dir = normalize(vec2(q.x.mul(py.y).sub(q.y.mul(px.y)), q.y.mul(px.x).sub(q.x.mul(py.x))).mul(det.sign()).add(1e-5));
  const t = time.add(uv().y.mul(9));
  const cae = pow(float(1).sub(d).max(0), 1.4).mul(disco);
  g = g.add(dir.mul(cos(d.mul(26).sub(t.mul(17))).add(cos(d.mul(41).sub(t.mul(23))).mul(0.6)).mul(cae).mul(0.22)));
  const N = normalize(vec3(g.x.negate(), 1, g.y.negate())).toVar();
  m.normalNode = transformNormalToView(N);

  const V = normalize(cameraPosition.sub(positionWorld));
  const fres = float(0.02).add(pow(float(1).sub(dot(N, V).clamp()), 5).mul(0.98));
  // fondo: por dónde sigue el rayo dentro del agua (n = 1,33) y cuánta agua atraviesa a la ida y a la vuelta
  const hondo = c0.a.greaterThan(0.99).select(float(0.3), c0.a);
  const R = refract(V.negate(), N, float(1 / 1.33));
  const baja = max(R.y.negate(), 0.35);
  const f = p.add(R.xz.div(baja).mul(hondo)).toVar();
  const tex = texture(await lib.tex('stone_smooth', 'albedo', true), f.div(lib.defs.stone_smooth?.tile || 1.5)).grad(px.div(1.5), py.div(1.5)).rgb;
  const verdin = smoothstep(0.32, 0.72, ruido(f.mul(1.7)).mul(0.65).add(ruido(f.mul(6.3)).mul(0.35)));
  let fondo = tex.mul(mix(vec3(0.5, 0.49, 0.41), vec3(0.23, 0.24, 0.155), verdin));
  fondo = fondo.mul(exp(vec3(0.8, 0.24, 0.32).mul(hondo.mul(baja.reciprocal().add(1.25)).negate())));
  if (!bajo) fondo = fondo.mul(mix(float(1), causticas(f, ruido), hondo.mul(1.6).clamp(0.08, 0.55).mul(smoothstep(0.05, 0.012, pie))));
  fondo = fondo.add(vec3(0.007, 0.017, 0.015));
  const espuma = smoothstep(0.5, 0.85, ruido(p.mul(46).add(t.mul(3.1))).mul(0.6).add(cae.mul(0.75))).mul(disco).mul(0.75);
  m.colorNode = vec4(mix(fondo.mul(float(1).sub(fres)), vec3(0.62, 0.66, 0.66), espuma), 1);
  m.roughnessNode = mix(float(0.035), float(0.5), espuma);
  // Low no tiene SSR ni sondas: el cielo entero (con el resplandor del sol) quemaría el vaso, y de lado lo que se refleja son fachadas
  if (bajo) m.envSpecularNode = mix(float(0.5), float(0.16), smoothstep(0.35, 0.05, V.y));
  m.metalnessNode = float(0);
}

/** Chorro: hilo de agua transparente, con brillos que bajan; el que cae de alto se estrecha, tiembla y se rompe en gotas. */
export function jetMaterial(m, ruido) {
  const c0 = attribute('color', 'vec4');
  const rompe = step(abs(c0.r.sub(0.25)), 0.1).mul(uv().y.oneMinus()).toVar();
  const fase = uv().x.mul(7.3);
  const y = positionWorld.y;
  // v = √(2·g·caída): cuanto más abajo, más deprisa pasan las vetas
  const s = y.mul(mix(float(34), float(15), rompe)).add(time.mul(52)).add(fase.mul(11));
  const yl = positionLocal.y, sl = yl.mul(21).add(time.mul(38)).add(fase.mul(5));
  const temblor = step(abs(c0.r.sub(0.25)), 0.1).mul(uv().y.oneMinus());
  m.positionNode = positionLocal.add(normalLocal.mul(sin(sl).mul(0.45).mul(0.005).mul(temblor)))
    .add(vec3(sin(sl.mul(0.31)), 0, cos(sl.mul(0.27))).mul(temblor.mul(temblor).mul(0.011)));
  const N = normalize(normalViewGeometry.add(vec3(sin(s.mul(1.7)), sin(s), 0).mul(0.28)));
  m.normalNode = N;
  const borde = float(1).sub(dot(N, positionView.negate().normalize()).clamp());
  const gotas = smoothstep(rompe.mul(0.62), rompe.mul(0.62).add(0.12), ruido(vec2(y.mul(24).add(time.mul(60)), fase.mul(3.1))).add(0.12));
  m.colorNode = vec4(vec3(0.78, 0.82, 0.83).mul(mix(float(0.35), float(1), borde)), mix(float(0.22), float(0.85), pow(borde, 1.3)).mul(gotas));
  m.transparent = true;
  m.depthWrite = false;
  m.roughnessNode = float(0.06);
  m.metalnessNode = float(0);
}

/** Separa los chorros del vaso. Devuelve la malla de chorros (comparte los vértices) o null, y deja en `mesh` solo lo horizontal. */
export function splitWater(mesh, material) {
  const g = mesh.geometry, P = g.attributes.position, n = (g.index ? g.index.count : P.count) / 3;
  const at = g.index ? (i) => g.index.getX(i) : (i) => i;
  const a = new THREE.Vector3(), b = new THREE.Vector3(), c = new THREE.Vector3(), plano = [], resto = [];
  for (let i = 0; i < n; i++) {
    const t = [at(i * 3), at(i * 3 + 1), at(i * 3 + 2)];
    a.fromBufferAttribute(P, t[0]); b.fromBufferAttribute(P, t[1]).sub(a); c.fromBufferAttribute(P, t[2]).sub(a);
    (Math.abs(b.cross(c).normalize().y) > 0.85 ? plano : resto).push(...t);
  }
  if (!resto.length) return null;
  const corta = (idx) => {
    const q = new THREE.BufferGeometry();
    for (const [k, v] of Object.entries(g.attributes)) q.setAttribute(k, v);
    q.setIndex(idx);
    q.computeBoundingSphere();
    return q;
  };
  const chorros = new THREE.Mesh(corta(resto), material);
  chorros.name = `${mesh.name}:chorros`;
  chorros.userData = { ...mesh.userData, mat: 'water_jet', kin: 'water_jet' };
  chorros.matrixAutoUpdate = false;
  chorros.matrix.copy(mesh.matrix);
  mesh.geometry = corta(plano);
  return chorros;
}
