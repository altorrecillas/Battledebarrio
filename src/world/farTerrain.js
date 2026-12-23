// Ladera y sierra que rodean un mapa (mallas con la propiedad `backdrop`): ortofoto convertida en albedo, relieve del MDT y monte de cerca.
// Lo usa MaterialLibrary con los materiales que declaran kind: 'terrain' (tools/world/matlib_alb_sierra.py). Las imágenes las hace
// tools/world/albanchez/texturas/sierra.py, y ahí está qué lleva cada canal.
//
// - Un solo material para los dos ids (cerca y lejos): mira la posición en el mundo, así que da igual cuál lleve cada triángulo. Las dos
//   imágenes se funden en los últimos 100 m de la de cerca. La UV0 no se usa.
// - La normal es la del TERRENO en el mundo, no la de la malla: bancales, barrancos y crestas se leen igual con triángulos de 5 m que de 200.
// - Hasta 900 m, el color a gran escala se viste con dos texturas repetidas en planta: pasto seco con china y matorral. Dónde hay mata lo
//   dice la propia ortofoto (más oscuro y verde que lo de alrededor), y la mata recorta su contorno en vez de mezclarse como una mancha.
// - En las paredes, la textura de suelo se proyecta de lado (si no, se estira hacia abajo).
// - El sol directo se apaga donde el propio terreno se hace sombra: la cascada de sombras solo llega a unos 140 m y el horizonte no proyecta.
import * as THREE from 'three/webgpu';
import {
  If, texture, vec2, vec3, vec4, float, attribute, positionWorld, positionView, cameraViewMatrix, property, smoothstep, mix, clamp, min, dot, length,
  normalize, select, dFdx, dFdy,
} from 'three/tsl';
import { normalTexel } from '../core/TextureCompressor.js';
import { LevelMaterial } from './materials.js';

const LUMA = vec3(0.2126, 0.7152, 0.0722);
// esquina noroeste de cada imagen en el mundo (x, z); el lado es el `tile` de materials.json
const ORIGEN = { alb_sierra_cerca: [-1200.46, -1199.05], alb_sierra_lejos: [-8700.46, -4750.05] };
const MONTE = { suelo: 'alb_monte_suelo', mata: 'alb_monte_mata' };
const PARED = 0.62; // por debajo de esta componente vertical de la normal (más de 52°) manda la proyección lateral

export async function terrainMaterial(lib, mat) {
  const base = mat.replace(/_(cerca|lejos)$/, '');
  lib._terrain ??= new Map();
  if (!lib._terrain.has(base)) lib._terrain.set(base, crea(lib, base));
  return lib._terrain.get(base);
}

async function crea(lib, base) {
  const conMonte = lib.defs[MONTE.suelo] && lib.defs[MONTE.mata];
  const carga = async (id) => {
    const t = await Promise.all([lib.tex(id, 'albedo', true), lib.tex(id, 'normal', false), lib.tex(id, 'orm', false)]);
    for (const q of t) q.wrapS = q.wrapT = THREE.ClampToEdgeWrapping;
    // a ras de suelo la anisotropía es casi todo el coste: el color la necesita; la normal y las máscaras, no
    t[1].anisotropy = Math.min(t[1].anisotropy, 2);
    t[2].anisotropy = 1;
    return t;
  };
  const ids = [`${base}_cerca`, `${base}_lejos`];
  const [[albC, norC, ormC], [albL, norL, ormL], sue, mta] = await Promise.all([
    carga(ids[0]), carga(ids[1]), conMonte ? lib.tex(MONTE.suelo, 'albedo', true) : null, conMonte ? lib.tex(MONTE.mata, 'albedo', true) : null,
  ]);
  for (const q of [sue, mta]) if (q) q.anisotropy = Math.min(q.anisotropy, 4);
  const marco = (id) => { const d = lib.defs[id]; const o = d.origen || ORIGEN[id] || [0, 0]; return positionWorld.xz.sub(vec2(o[0], o[1])).div(d.tile); };

  const m = new LevelMaterial();
  m.name = base;
  // color, normal del mundo y máscaras: se calculan una vez y las usan el albedo, la normal y la luz
  const P_COL = property('vec3', 'tCol');
  const P_NOR = property('vec3', 'tNor');
  const P_MAS = property('vec3', 'tMas');

  const pinta = () => {
    const stC = marco(ids[0]).toVar();
    const stL = marco(ids[1]).toVar();
    const dist = length(positionView).toVar();
    const b = min(min(stC.x, stC.x.oneMinus()), min(stC.y, stC.y.oneMinus()));
    const wC = smoothstep(0.002, 0.044, b).toVar();
    const gxC = dFdx(stC).toVar(); const gyC = dFdy(stC).toVar();
    const gxL = dFdx(stL).toVar(); const gyL = dFdy(stL).toVar();
    const px = positionWorld.xz.toVar();
    const alto = positionWorld.y.toVar();
    const gxP = vec3(dFdx(px), dFdx(alto)).toVar(); const gyP = vec3(dFdy(px), dFdy(alto)).toVar();

    const col = vec3(0).toVar(); const low = vec3(0).toVar(); const nor = vec3(0).toVar(); const mas = vec3(0).toVar();
    // lo lejano solo se lee donde hace falta, y al revés
    If(wC.lessThan(0.999), () => {
      col.assign(texture(albL, stL).grad(gxL, gyL).rgb);
      low.assign(col);
      nor.assign(normalTexel(texture(norL, stL).grad(gxL, gyL), norL).mul(2).sub(1));
      mas.assign(texture(ormL, stL).grad(gxL, gyL).rgb);
    });
    If(wC.greaterThan(0.001), () => {
      col.assign(mix(col, texture(albC, stC).grad(gxC, gyC).rgb, wC));
      // el mismo sitio visto con 10 m por píxel: el suelo sin sus matas
      const k = float(10 / (lib.defs[ids[0]].tile));
      low.assign(mix(low, texture(albC, stC).grad(vec2(k, 0), vec2(0, k)).rgb, wC));
      nor.assign(mix(nor, normalTexel(texture(norC, stC).grad(gxC, gyC), norC).mul(2).sub(1), wC));
      mas.assign(mix(mas, texture(ormC, stC).grad(gxC, gyC).rgb, wC));
    });
    // R este (+x), G norte (−z), B arriba
    const N = normalize(vec3(nor.x, nor.z.max(0.05), nor.y.negate())).toVar();

    if (conMonte) {
      const cerca = smoothstep(420.0, 950.0, dist).oneMinus().mul(wC).toVar();
      If(cerca.greaterThan(0.003), () => {
        const luz = dot(col, LUMA).toVar();
        const osc = float(1).sub(luz.div(dot(low, LUMA).mul(1.12).max(0.01))).toVar();
        const ver = col.g.mul(2).sub(col.r).sub(col.b).div(col.r.add(col.g).add(col.b).max(0.01));
        const mata = clamp(smoothstep(0.14, 0.48, osc).mul(0.75).add(smoothstep(-0.03, 0.06, ver).mul(smoothstep(0.0, 0.35, osc)).mul(0.6))
          .add(smoothstep(0.02, 0.09, ver).mul(0.55)), 0, 1).toVar();
        const t = lib.defs[MONTE.suelo].tile;
        const pared = N.y.lessThan(PARED);
        const lado = N.x.abs().greaterThan(N.z.abs());
        const deLado = (q, y) => vec2(select(lado, q.y, q.x), y.mul(-0.55));
        const uvS = select(pared, deLado(px, alto), px).div(t);
        const s = texture(sue, uvS).grad(select(pared, deLado(gxP.xy, gxP.z), gxP.xy).div(t), select(pared, deLado(gyP.xy, gyP.z), gyP.xy).div(t)).rgb.toVar();
        const tm = lib.defs[MONTE.mata].tile;
        const v = texture(mta, px.div(tm)).grad(gxP.xy.div(tm), gyP.xy.div(tm)).rgb.toVar();
        const a = lib.defs[MONTE.suelo].avg; const c = lib.defs[MONTE.mata].avg;
        // la mata se reconoce por el tono (menos roja que el suelo que asoma entre ella) y recorta ella misma su contorno
        const hoja = smoothstep(1.12, 1.34, v.r.div(v.g.max(0.004))).oneMinus();
        const M = smoothstep(0.38, 0.62, mata.add(hoja.sub(0.5).mul(0.7)));
        // de lejos las macollas se empastan: con todo su contraste, a 40 m el pasto parece cuero cuarteado
        const grano = mix(vec3(1), s.div(vec3(a[0], a[1], a[2])), mix(1.0, 0.6, smoothstep(12.0, 50.0, dist)));
        const suelo = mix(col, low.mul(1.05), mata).mul(grano);
        const verde = mix(v.mul(1.7), col.mul(v.div(vec3(c[0], c[1], c[2]))), 0.55);
        col.assign(mix(col, mix(suelo, verde, M), cerca));
      });
      // más allá de la imagen de cerca, la misma mata muy ampliada (rodales de 3 a 10 m): da grano a un color de 3,3 m por píxel
      const g = wC.oneMinus().mul(smoothstep(4500.0, 2500.0, dist)).toVar();
      If(g.greaterThan(0.01), () => {
        const c = lib.defs[MONTE.mata].avg;
        const t = lib.defs[MONTE.mata].tile * 7.3;
        col.mulAssign(mix(vec3(1), texture(mta, px.div(t)).grad(gxP.xy.div(t), gyP.xy.div(t)).rgb.div(vec3(c[0], c[1], c[2])), g.mul(0.5)));
      });
    }
    P_COL.assign(col);
    P_NOR.assign(N);
    P_MAS.assign(mas);
  };

  m.preSetup = pinta;
  m.colorNode = vec4(P_COL.mul(attribute('color', 'vec4').rgb), 1);
  m.normalNode = cameraViewMatrix.transformDirection(P_NOR);
  m.roughnessNode = float(0.95);
  m.metalnessNode = float(0);
  m.aoNode = P_MAS.r;
  m.sunShadow = () => P_MAS.b;
  m.envDiffuseNode = lib.u.envDiffuseUnbaked;
  m.envSpecularNode = float(0.35);
  // Tierra mate y lejana: ni sondas de reflexión (ReflectionProbes.js) ni rejilla de luz (LightGrid.js). Con ellas pasaba de las 16
  // texturas por sombreador que admite WebGPU y no se dibujaba.
  m.userData.envProbes = false;
  m.userData.baked = true;
  return m;
}
