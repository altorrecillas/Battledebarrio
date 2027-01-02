// Props del kit de entorno (public/assets/env/props, agente Blender env-kit) instanciados en el mapa.
// Cada GLB: nodo raíz <id> con hijos <id>_LOD0, <id>_LOD1 y COL (colisión). Se instancia el LOD0
// (un InstancedMesh por primitiva/material) y la colisión con el COL (sólido + disparable).
// Vegetación (extras.category = 'vegetation'): hojas con FoliageMaterial y viento en todo el prop (foliage.js).
// Árboles y matas con impostor (impostors.js): más allá de unos 35 m se dibujan con dos triángulos, y los miles de plantas del
// campo `arboles` del mapa, siempre (docs/assets/PROPS.md §4d). `?impostores=0` los quita.
// `?vegtest=1`: coloca los árboles y arbustos del kit en las posiciones de los árboles y jardineras actuales
// del mapa (sacadas de sus colisores) y oculta allí la vegetación procedural, para probar antes de rehornear.
import * as THREE from 'three/webgpu';
import { Fn, positionLocal, positionPrevious, uniform } from 'three/tsl';
import { LevelMaterial } from './materials.js';
import { createFoliage } from './foliage.js';
import { ALCANCE_MODELO, asienta, creaImpostores, fichaImpostores, leeArboles, paginaDe, rangoImpostor } from './impostors.js';
import { createPlates, materialVehiculo } from './vehicles.js';
import { ROMPIBLES, Trozos } from './sueltos/Trozos.js';
import { Moviles } from './sueltos/Moviles.js';
import { shadowPrefix } from '../render/SunShadows.js';
import { esSilueta } from '../render/ShadowProxies.js';
import { CARGA } from '../core/Carga.js';

const BASE = import.meta.env.BASE_URL || '/';
const PROPS = BASE + 'assets/env/props/';
const VEGTEST = /[?&]vegtest=1\b/.test(globalThis.location?.search || '');
const LOD_DIST = 28;
const BLANCO = [1, 1, 1];
const _xz = new THREE.Vector2();
// plantas diminutas (macetas de ~0,5 m: el mapa pone ~600 en los balcones) no se dibujan más allá de esta distancia:
// a 70 m ocupan ~6 px de alto a 1080p y su LOD1 (~300 triángulos de tarjetas) es puro coste de micro-triángulos
const TINY_CULL = 70;
// piezas pequeñas de pared (contador, buzón, mazo de cable): a 55 m ocupan menos de 10 px. El farol y la cortina, algo más lejos
const PARED_CULL = [[/^(meter_box|mailbox_wall|cable_bundle)_/, 55], [/^(wall_lantern_forja|door_curtain)_/, 80], [/^mp_hierba_/, 40]]; // y las matas de un palmo, a miles por la plaza
// `?vegrow=1` (o `?vegrow=x,z,y,eje,regex,yaw;...`, ver vegrowPlacements): filas con TODA la vegetación del kit
// (category 'vegetation' del manifest) para juzgarla de cerca; por defecto en el eje de la avenida (x 35) desde
// z −30 hacia +Z.
const VEGROW = new URLSearchParams(globalThis.location?.search || '').get('vegrow');

// Jardineras del mapa (tools/world/blender/lvl/props.py planter()) -> arbusto del kit por huella (m, X×Z).
const PLANTERS = [
  [1.6, 1.6, 'shrub_planter_16x16'], [2.2, 1.2, 'shrub_planter_22x12'], [2.4, 1.2, 'shrub_planter_24x12'],
  [1.0, 1.0, 'shrub_planter_10x10'], [0.8, 0.8, 'shrub_planter_08x08'], [0.5, 1.5, 'shrub_planter_05x15'],
  [0.45, 0.45, 'shrub_pot_045'],
];
const hash01 = (a, b) => {
  const s = Math.sin(a * 91.7 + b * 47.3) * 43758.5453;
  return s - Math.floor(s);
};

/** ?vegtest=1: vegetación del kit en las posiciones de los árboles (colisor de tronco 0,26 m) y jardineras del
 *  mapa, y recorte de los triángulos de la vegetación procedural (foliage/bark) en esas zonas. */
async function vegtestPlacements(engine, root) {
  let data;
  try {
    // mismo id que World.js (?map=..., por defecto calle_del_sol)
    const q = new URLSearchParams(globalThis.location?.search || '').get('map');
    const id = /^[a-z0-9_]+$/.test(q || '') ? q : 'calle_del_sol';
    data = await engine.assets.json(BASE + `assets/env/maps/${id}.json`);
  } catch (e) {
    console.warn('[vegtest] sin datos del mapa', e.message);
    return [];
  }
  const out = [];
  const zones = [];
  for (const c of data.colliders || []) {
    if (c.kind !== 'obox' || !c.center || !c.size) continue;
    const [sx, sy, sz] = c.size;
    const [x, y, z] = c.center;
    const yaw = c.yaw || 0;
    if (c.surface === 'wood' && Math.abs(sx - 0.26) < 0.02 && Math.abs(sz - 0.26) < 0.02) {
      const h = (sy - 0.3) / 0.4;
      const id = h < 3.85 ? 'orange_tree_03' : h < 4.3 ? 'orange_tree_01' : 'orange_tree_02';
      // alcorque del kit alineado con el del mapa (yaw del colisor) + giro de 90° aleatorio
      out.push({ kind: 'kit', id, pos: [x, y + 0.02, z], yaw: yaw + Math.floor(hash01(x, z) * 4) * Math.PI / 2, vegtest: true });
      zones.push({ x, z, hx: 2.4, hz: 2.4, yaw: 0, y0: y - 0.5, y1: y + 7, round: true });
      continue;
    }
    if (c.surface !== 'concrete') continue;
    for (const [w, d, id] of PLANTERS) {
      const same = Math.abs(sx - w) < 0.03 && Math.abs(sz - d) < 0.03;
      const swap = !same && Math.abs(sx - d) < 0.03 && Math.abs(sz - w) < 0.03;
      if (!same && !swap) continue;
      const flip = hash01(z, x) > 0.5 ? Math.PI : 0;
      out.push({ kind: 'kit', id, pos: [x, y + sy - 0.11, z], yaw: yaw + (swap ? Math.PI / 2 : 0) + flip, vegtest: true });
      zones.push({ x, z, hx: sx / 2 + 0.3, hz: sz / 2 + 0.3, yaw, y0: y - 0.2, y1: y + sy + 1.8 });
      break;
    }
  }
  // recorta la vegetación procedural del nivel dentro de las zonas (solo la copia de render; la colisión ya
  // copió su geometría)
  const level = root.getObjectByName('level');
  let cut = 0;
  const v = new THREE.Vector3();
  const inZone = (p) => zones.some((Z) => {
    if (p.y < Z.y0 || p.y > Z.y1) return false;
    const dx = p.x - Z.x;
    const dz = p.z - Z.z;
    if (Z.round) return dx * dx + dz * dz < Z.hx * Z.hx;
    const c = Math.cos(Z.yaw);
    const s = Math.sin(Z.yaw);
    const lx = dx * c - dz * s;
    const lz = dx * s + dz * c;
    return Math.abs(lx) < Z.hx && Math.abs(lz) < Z.hz;
  });
  level?.traverse((m) => {
    if (!m.isMesh || !(m.userData.mat === 'foliage' || m.userData.mat === 'bark')) return;
    const g = m.geometry;
    const pos = g.attributes.position;
    const idx = g.index ? g.index.array : null;
    const nTri = (idx ? idx.length : pos.count) / 3;
    const keep = [];
    const vi = (k) => (idx ? idx[k] : k);
    for (let t = 0; t < nTri; t++) {
      const a = vi(t * 3);
      const b = vi(t * 3 + 1);
      const cc = vi(t * 3 + 2);
      v.set((pos.getX(a) + pos.getX(b) + pos.getX(cc)) / 3, (pos.getY(a) + pos.getY(b) + pos.getY(cc)) / 3,
        (pos.getZ(a) + pos.getZ(b) + pos.getZ(cc)) / 3).applyMatrix4(m.matrixWorld);
      if (inZone(v)) { cut++; continue; }
      keep.push(a, b, cc);
    }
    const g2 = g.clone();
    g2.setIndex(keep);
    m.geometry = g2;
    m.userData.vegCut = { orig: g, cut: g2 }; // depuración: medidas A/B frente a la vegetación procedural
  });
  globalThis.__BDB_VEGTEST = out; // depuración
  console.info(`[vegtest] ${out.length} plantas del kit (${out.filter((p) => p.id.startsWith('orange')).length} naranjos), ${cut} triángulos procedurales ocultos`);
  return out;
}

/** Convierte un material glTF estándar a LevelMaterial (para controlar el IBL difuso). */
// Los props no se mueven, pero fill() los reordena en el búfer: sin esto, la instancia que cambia de hueco tomaba como posición
// anterior la de otro objeto y el antialias temporal perdía el historial un fotograma.
const quieto = /*@__PURE__*/ Fn((builder) => {
  if (builder.needsPreviousData?.()) positionPrevious.assign(positionLocal);
  return positionLocal;
})();

const FAROL = /^mp_.*_luz$/; // difusores de farolas y bombillas de los mapas de costa: encendidos solo de noche

function toLevelMaterial(src, envDiffuse, farol = 0) {
  const m = new LevelMaterial();
  m.name = src.name;
  m.color.copy(src.color);
  m.map = src.map;
  m.normalMap = src.normalMap;
  if (src.normalScale) m.normalScale.copy(src.normalScale);
  m.roughness = src.roughness;
  m.metalness = src.metalness;
  m.roughnessMap = src.roughnessMap;
  m.metalnessMap = src.metalnessMap;
  m.aoMap = src.aoMap;
  m.emissive.copy(src.emissive);
  if (FAROL.test(src.name)) m.emissive.multiplyScalar(farol);
  m.emissiveMap = src.emissiveMap;
  m.transparent = src.transparent;
  m.opacity = src.opacity;
  m.alphaTest = src.alphaTest;
  m.side = src.side;
  m.depthWrite = src.depthWrite;
  m.envDiffuseNode = envDiffuse;
  if (src.userData?.tinte) m.vertexColors = true; // COLOR_0 = oclusión y tono de la roca; solo si el objeto lo declara (extras.tinte)
  return m;
}

/** three r188: GLTFLoader toma extras.pivot como el pivote numérico que escribe GLTFExporter, pero el kit
 *  usa extras.pivot = "bottom" (texto): el nodo raíz queda con pivot/posición NaN y todas las instancias y
 *  colisiones del prop serían NaN (invisibles y atravesables). Se deshace aquí con el TRS original del JSON. */
function fixTextPivot(gltf) {
  const parser = gltf.parser;
  const nodeDef = (o) => {
    const a = parser?.associations?.get(o);
    return a && a.nodes !== undefined ? parser.json.nodes[a.nodes] : null;
  };
  gltf.scene.traverse((o) => {
    if (!o.pivot || (Number.isFinite(o.pivot.x) && Number.isFinite(o.pivot.y) && Number.isFinite(o.pivot.z))) return;
    o.pivot = null;
    const def = nodeDef(o);
    o.position.fromArray(def?.translation || [0, 0, 0]);
    if (def?.extras?.pivot !== undefined) o.userData.pivotMode = def.extras.pivot;
    const child = o.children[0];
    if (child) child.position.fromArray(nodeDef(child)?.translation || [0, 0, 0]);
  });
}

async function vegrowPlacements(engine) {
  let man;
  try {
    man = (await engine.assets.json(PROPS + 'props_manifest.json')).props || {};
  } catch (e) {
    return [];
  }
  // ?vegrow=x,z[,y[,eje x|z[,filtro regex de ids[,yaw en grados]]]][;otra fila...]
  // (las plantas de pared, `*_wall_*`, crecen hacia +Z local: yaw 0 = fachada que mira a +Z)
  const out = [];
  for (const row of (VEGROW === '1' ? '35,-30' : VEGROW).split(';').filter(Boolean)) {
    const parts = row.split(',');
    const [x0, z0, y0 = 0] = parts.slice(0, 3).map(Number);
    const alongX = parts[3] === 'x';
    const re = parts[4] ? new RegExp(parts[4]) : null;
    const yaw = ((Number(parts[5]) || 0) * Math.PI) / 180;
    const ids = Object.values(man).filter((e) => e.category === 'vegetation' && (!re || re.test(e.id)))
      .sort((a, b) => a.size[1] - b.size[1]);
    let z = alongX ? x0 : z0;
    for (const e of ids) {
      const d = Math.max(e.size[0], e.size[2]);
      z += d / 2;
      // lo que cuelga por debajo del pivote (gitanillas, macetas colgadas) se eleva para verlo entero
      const lift = /^pot_.*_wall/.test(e.id) ? 1.4 : /gitanilla|hanging|colgad/.test(e.id) ? 0.8 : 0;
      const pos = alongX ? [z, y0 + lift, z0] : [x0, y0 + lift, z];
      out.push({ kind: 'kit', id: e.id, pos, yaw, vegrow: true });
      z += d / 2 + 1.2;
    }
  }
  globalThis.__BDB_VEGROW = out.map((p) => ({ id: p.id, pos: p.pos, size: man[p.id].size }));
  console.info('[vegrow]', out.map((p) => `${p.id}@${p.pos.map((v) => v.toFixed(2)).join(',')}`).join(' '));
  return out;
}

/**
 * Las instancias van en el búfer de cerca a lejos; en el mapa de sombra de cada capa se dibujan solo las primeras, hasta la última
 * que cae dentro. Sin esto, las capas cercanas dibujaban los 22 coches del mapa para usar 2.
 */
function nearShadows(set, cerca) {
  const antes = (_r, o, _c, cam) => {
    o.userData.total = o.count;
    const { cascade, fit } = cam.userData;
    if (fit === undefined) return; // sombras de three, sin capas nuestras
    let q = cerca.n[cascade];
    if (!q || q.fit !== fit || q.v !== cerca.v) q = cerca.n[cascade] = { fit, v: cerca.v, n: shadowPrefix(cerca.list, cam) };
    o.count = Math.min(o.count, q.n);
  };
  const despues = (_r, o) => { o.count = o.userData.total; };
  for (const inst of set) { inst.onBeforeShadow = antes; inst.onAfterShadow = despues; }
}

/** Prisma de ocho lados con el volumen de una planta (algo metido hacia dentro: las puntas de las hojas ceden), para lo que choca con el cuerpo. */
function bulto(node) {
  const { min, max } = new THREE.Box3().setFromObject(node);
  const cx = (min.x + max.x) / 2, cz = (min.z + max.z) / 2, rx = (max.x - min.x) * 0.42, rz = (max.z - min.z) * 0.42, y1 = min.y + (max.y - min.y) * 0.88;
  const p = [], ix = [];
  for (let i = 0; i < 8; i++) {
    const a = ((i + 0.5) * Math.PI) / 4, b = (i + 1) % 8;
    for (const y of [min.y, y1]) p.push(cx + Math.cos(a) * rx, y, cz + Math.sin(a) * rz);
    ix.push(i * 2, i * 2 + 1, b * 2 + 1, i * 2, b * 2 + 1, b * 2);
    if (i > 1) ix.push(1, i * 2 + 1, i * 2 - 1, 0, i * 2 - 2, i * 2);
  }
  const g = new THREE.BufferGeometry();
  g.setAttribute('position', new THREE.Float32BufferAttribute(p, 3));
  g.setIndex(ix);
  return new THREE.Mesh(g);
}

/**
 * @param {object[]} list campo `props` del mapa
 * @param {object} [o.arboles] campo `arboles` del mapa (leeArboles en impostors.js)
 * @param {THREE.Vector3} [o.sol] dirección hacia el sol
 * @param {{x0,x1,z0,z1}} [o.zona] zona de juego
 * @param {ShadowProxies} [o.siluetas] donde se funden para la sombra las piezas quietas
 * @param {ObjetosSueltos} [o.sueltos] lo que puede moverse o romperse (Sueltos.js): `orden`, pieza → su número
 */
export async function loadKitProps(engine, root, list, { envDiffuse, arboles = null, sol = null, zona = null, escalaLuz = 1, farol = 0, siluetas = null, sueltos = null, hojasSinAO = null }) {
  const { assets, collision } = engine;
  const enMapa = new Map(list.map((p, i) => [p, i])); // sitio de cada pieza en data.props (lo que se añada aquí no está)
  const foliage = createFoliage(engine, { sinAO: hojasSinAO });
  globalThis.__BDB_FOLIAGE = foliage;
  // ?vegtest=1 solo hace falta mientras el mapa no traiga ya la vegetación del kit (data.props)
  const mapHasVeg = list.some((p) => /^(orange_tree|shrub_|pot_geran|pot_gitan)/.test(p.id || ''));
  if (VEGTEST && !mapHasVeg) list = [...list, ...(await vegtestPlacements(engine, root))];
  else if (VEGTEST) console.info('[vegtest] el mapa ya trae la vegetación del kit: no se añade nada');
  if (VEGROW) list = [...list, ...(await vegrowPlacements(engine))];
  // ---------------- plantas con impostor: las sueltas del kit y las de `arboles`
  const ficha = sol ? await fichaImpostores(engine) : null;
  const plantas = leeArboles(arboles);
  const pagina = ficha && paginaDe(ficha, [...plantas, ...list.filter((p) => p.kind === 'kit' && !p.burned)]);
  const rangos = new Map(); // id -> uniform vec2 del cambio
  if (pagina) {
    for (const [id, p] of Object.entries(ficha.plantas)) if (p.pagina === pagina) rangos.set(id, uniform(new THREE.Vector2(...rangoImpostor(p))));
    if (plantas.length) {
      const suelo = [];
      root.traverse((o) => { if (o.isMesh && (o.userData.backdrop || o.userData.ground)) suelo.push(o); });
      asienta(plantas, suelo);
    }
  }
  // las de `arboles` que pueden verse de cerca llevan también su modelo
  const cerca = plantas.filter((p) => !zona || Math.hypot(Math.max(zona.x0 - p.x, 0, p.x - zona.x1), Math.max(zona.z0 - p.z, 0, p.z - zona.z1)) < ALCANCE_MODELO);
  for (const p of cerca) p.cerca = true;
  if (cerca.length) list = [...list, ...cerca.map((p) => ({ kind: 'kit', id: p.id, pos: [p.x, p.y, p.z], yaw: p.giro, scale: p.escala, nocol: true }))];
  for (const p of list) if (p.kind === 'kit' && !p.burned && !p.nocol && rangos.has(p.id)) plantas.push({ id: p.id, x: p.pos[0], y: p.pos[1], z: p.pos[2], giro: p.yaw || 0, escala: p.scale || 1, cerca: true });
  const byId = new Map();
  for (const p of list) {
    if (p.kind !== 'kit') continue;
    const key = p.id + (p.burned ? '#burned' : '');
    if (!byId.has(key)) byId.set(key, []);
    byId.get(key).push(p);
  }
  const group = new THREE.Group();
  group.name = 'kit-props';
  root.add(group);
  const matCache = new Map();
  const own = new Set(); // mallas de planta fundidas aquí: son de este mapa, no del GLB (que se queda en caché para el siguiente)
  const lods = [];
  const tandas = []; // lo que se dibuja junto de cada pieza, para no dibujarlo si no se ve (Descarte.js)
  const autos = []; // vehículos enteros, para las matrículas
  if (VEGTEST || VEGROW) globalThis.__BDB_PROPLODS = lods; // depuración (medidas A/B)
  const navParts = [];
  const orden = sueltos?.orden ?? new Map(); // pieza → su número entre los objetos sueltos
  const moldes = new Map(); // id de lo que se rompe → { material(nodo), fruta }
  const enteros = new Map(); // id de lo que se mueve entero → [{ geometry, local, material(), tinte }]
  const donde = []; // número de objeto suelto → { L, k, tanda }
  const tmpM = new THREE.Matrix4();
  const tmpQ = new THREE.Quaternion();
  const tiltQ = new THREE.Quaternion();
  const tmpS = new THREE.Vector3();
  const tmpP = new THREE.Vector3();
  const yAxis = new THREE.Vector3(0, 1, 0);
  let count = 0;

  await Promise.all([...byId.entries()].map(async ([key, items]) => {
    const [id, variant] = key.split('#');
    let gltf;
    try {
      gltf = await assets.gltf(PROPS + id + '.glb');
    } catch (e) {
      console.warn('[world] prop no disponible', id, e.message);
      return;
    }
    const scene = gltf.scene;
    fixTextPivot(gltf);
    scene.updateMatrixWorld(true);
    let lod0 = null;
    let lod1 = null;
    let lod2 = null;
    let col = null;
    scene.traverse((o) => {
      if (!lod0 && /_LOD0$/.test(o.name)) lod0 = o;
      if (!lod1 && /_LOD1$/.test(o.name)) lod1 = o;
      if (!lod2 && /_LOD2$/.test(o.name)) lod2 = o;
      if (!col && o.name === 'COL') col = o;
    });
    lod0 = lod0 || scene;
    const rootNode = scene.getObjectByName(id) || scene.children[0] || scene;
    const ex = rootNode.userData || {};
    const isVeg = ex.category === 'vegetation' || !!ex.wind;
    const rango = variant ? null : rangos.get(id) || null;
    const lodDist = Number.isFinite(ex.lod_dist) ? ex.lod_dist : LOD_DIST;
    const matrices = items.map((p) => {
      tmpQ.setFromAxisAngle(yAxis, p.yaw || 0);
      if (p.up) tmpQ.premultiply(tiltQ.setFromUnitVectors(yAxis, tmpP.fromArray(p.up).normalize())); // apoyado en una cuesta
      tmpP.set(p.pos[0], p.pos[1], p.pos[2]);
      tmpS.setScalar(p.scale || 1);
      return new THREE.Matrix4().compose(tmpP, tmpQ, tmpS);
    });
    if (!variant) items.forEach((p, i) => autos.push({ id, m: matrices[i] }));
    const surface = scene.userData?.surface || scene.children[0]?.userData?.surface || 'metal';
    // vegetación baja (arbustos, macetas): su LOD1 lejano no proyecta sombra (4 cascadas = 4 draws menos)
    const vegSize = isVeg ? new THREE.Box3().setFromObject(lod0).getSize(new THREE.Vector3()) : null;
    const smallVeg = isVeg && vegSize.y < 1.6;
    const tinyVeg = isVeg && vegSize.x < 1 && vegSize.y < 1.1 && vegSize.z < 1; // macetas, matas sueltas
    const suelta = !variant && items.some((p) => orden.has(p));
    const piezas = []; // por nivel de detalle, las mallas quietas y opacas: van fundidas a las sombras
    const makeSet = (node, level) => {
      const set = [];
      const meshes = [];
      node.traverse((o) => { if (o.isMesh) meshes.push(o); });
      // vegetación: follaje + partes opacas (corteza, fruta, maceta) fundidos en UNA malla con UN material
      // (foliage.mergeParts): un draw call por LOD y por pase en vez de dos
      if (isVeg && variant !== 'burned') {
        const fol = meshes.filter((m) => m.material.userData?.foliage);
        const sol = meshes.filter((m) => !m.material.userData?.foliage);
        const solidMat = sol[0]?.material || null;
        const mergeable = fol.length === 1 && sol.every((m) => m.material === solidMat)
          && !(solidMat && (solidMat.transparent || /glass/i.test(solidMat.name)));
        const geo = mergeable && foliage.mergeParts([
          { mesh: fol[0], local: fol[0].matrixWorld, solid: false },
          ...sol.map((m) => ({ mesh: m, local: m.matrixWorld, solid: true })),
        ]);
        if (geo) {
          own.add(geo);
          const species = fol[0].material.userData.foliage;
          if (suelta) {
            const material = (nodo) => foliage.foliageMaterial(fol[0].material, species, envDiffuse, solidMat, null, nodo);
            moldes.set(id, { material });
            if (level === 0 && sueltos.entero(id)) enteros.set(id, [{ geometry: geo, local: new THREE.Matrix4(), material: () => material(foliage.vientoMovil), tinte: true }]);
          }
          const inst = new THREE.InstancedMesh(geo, foliage.foliageMaterial(fol[0].material, species, envDiffuse, solidMat, rango), items.length);
          inst.name = `${id}:${node.name || 'LOD'}`;
          items.forEach((p, i) => {
            inst.setMatrixAt(i, matrices[i]);
            inst.setColorAt(i, foliage.instanceTint(p.pos[0], p.pos[2]));
          });
          inst.instanceColor.needsUpdate = true;
          inst.instanceMatrix.needsUpdate = true;
          inst.userData.isFoliage = true;
          inst.castShadow = !(smallVeg && level === 1);
          inst.receiveShadow = true;
          inst.userData.surface = 'foliage';
          inst.userData.local = new THREE.Matrix4();
          inst.computeBoundingSphere();
          group.add(inst);
          return [inst];
        }
      }
      for (const mesh of meshes) {
        const srcMat = mesh.material;
        const species = srcMat.userData?.foliage;
        const isGlass = !species && (/glass/i.test(srcMat.name) || srcMat.transparent);
        const isPaint = /paint/i.test(srcMat.name);
        if (variant === 'burned' && isGlass) continue;
        const mkey = srcMat.uuid + (variant || '');
        if (!matCache.has(mkey)) {
          let lm;
          if (species) {
            lm = foliage.foliageMaterial(srcMat, species, envDiffuse, null, rango);
          } else {
            lm = (!variant && materialVehiculo(srcMat, envDiffuse)) || toLevelMaterial(srcMat, envDiffuse, 40 * farol);
            lm.positionNode = quieto;
            if (isVeg) foliage.applyWind(lm);
            if (rango) lm.maskNode = foliage.mascaraLejos(rango);
          }
          if (variant === 'burned') {
            lm.color.setRGB(0.045, 0.038, 0.034);
            lm.roughness = 0.92;
            lm.metalness = 0.3;
          }
          matCache.set(mkey, lm);
        }
        if (suelta && level === 0 && sueltos.entero(id)) {
          enteros.set(id, [...(enteros.get(id) || []), { geometry: mesh.geometry, local: mesh.matrixWorld.clone(), tinte: !!species, material: () => {
            if (species) return foliage.foliageMaterial(srcMat, species, envDiffuse, null, null, foliage.vientoMovil);
            const m = toLevelMaterial(srcMat, envDiffuse); // sin `quieto`: estas sí se mueven, y su velocidad cuenta para el antialias temporal
            if (isVeg) m.positionNode = foliage.vientoMovil;
            return m;
          } }]);
        }
        if (suelta && !species && ROMPIBLES.has(id)) moldes.set(id, { material: (nodo) => { const m = toLevelMaterial(srcMat, envDiffuse); m.positionNode = nodo; m.aoMapIntensity = 0.5; /* la sombra horneada es de cuando estaba montada */ return m; }, fruta: matCache.get(mkey) });
        if (isVeg) foliage.prepareGeometry(mesh.geometry, { foliage: !!species });
        const inst = new THREE.InstancedMesh(mesh.geometry, matCache.get(mkey), items.length);
        inst.name = `${id}:${mesh.name}`;
        const local = mesh.matrixWorld.clone();
        items.forEach((p, i) => {
          tmpM.multiplyMatrices(matrices[i], local);
          inst.setMatrixAt(i, tmpM);
          if (isPaint && variant !== 'burned') inst.setColorAt(i, new THREE.Color().fromArray(p.color || BLANCO));
          if (species) inst.setColorAt(i, foliage.instanceTint(p.pos[0], p.pos[2]));
        });
        if (inst.instanceColor) inst.instanceColor.needsUpdate = true;
        inst.instanceMatrix.needsUpdate = true;
        inst.userData.isPaint = isPaint && variant !== 'burned';
        inst.userData.isFoliage = !!species;
        inst.castShadow = !isGlass && !FAROL.test(srcMat.name || '');
        inst.receiveShadow = true;
        inst.userData.surface = isGlass ? 'glass' : surface;
        inst.userData.local = local;
        inst.computeBoundingSphere();
        group.add(inst);
        set.push(inst);
        if (siluetas && inst.castShadow && !isVeg && esSilueta(inst.material, { quieto })) {
          inst.userData.silueta = true;
          (piezas[level] ??= []).push({ geometry: mesh.geometry, material: inst.material, local });
        }
      }
      return set;
    };
    const set0 = makeSet(lod0, 0);
    const esfera = new THREE.Box3().setFromObject(lod0).getBoundingSphere(new THREE.Sphere());
    const tanda = { sets: [set0], estado: null, esferas: new Float32Array(items.length * 4), prop: Int32Array.from(items, (p) => enMapa.get(p) ?? -1) };
    matrices.forEach((m, i) => {
      tmpP.copy(esfera.center).applyMatrix4(m).toArray(tanda.esferas, i * 4);
      tanda.esferas[i * 4 + 3] = esfera.radius * m.getMaxScaleOnAxis() + 0.5; // y lo que mueva el viento
    });
    tandas.push(tanda);
    if (lod1) {
      const sets = [set0, makeSet(lod1, 1)];
      const dist = [lodDist];
      if (lod2 && ex.lod2_dist > lodDist) { sets.push(makeSet(lod2, 2)); dist.push(ex.lod2_dist); }
      dist.push(PARED_CULL.find(([r]) => r.test(id))?.[1] ?? (tinyVeg ? TINY_CULL : Infinity));
      // con impostor: la planta de verdad deja de dibujarse en cuanto está entera al otro lado del cambio, y hasta entonces no baja de
      // detalle: el impostor está hecho del modelo fino y pasar por el simplificado eran dos cambios de copa seguidos. (A través de la
      // mira el cambio cae más lejos, y en ese trecho sí se ve el simplificado.)
      const r = rango && Math.hypot(esfera.center.x, esfera.center.z) + esfera.radius;
      const fin = rango ? { rango, r: matrices.map((m) => r * m.getMaxScaleOnAxis() + 0.5) } : null;
      const L = { items, donde: items.map((p) => p.pos), fuera: suelta ? new Uint8Array(items.length) : null, sucia: false, matrices, sets, dist, dist2: dist.map((d) => d * d), lodDist, fin,
        state: new Int8Array(items.length).fill(-1), at: new THREE.Vector2(Infinity, Infinity),
        esferas: matrices.map((m) => ({ p: esfera.center.clone().applyMatrix4(m).toArray(), r: esfera.radius * m.getMaxScaleOnAxis() + 0.35 })) };
      for (const s of sets) nearShadows(s, (s.cerca = { v: 0, list: [], n: [] }));
      lods.push(L);
      tanda.sets = sets;
      tanda.estado = L.state;
      if (suelta) items.forEach((p, k) => { const i = orden.get(p); if (i !== undefined) donde[i] = { L, k, tanda, esfera, prop: tanda.prop[k], m: matrices[k].clone() }; });
    }
    if (piezas[0]) siluetas.anadePieza(piezas[0], piezas[1] || piezas[0], matrices, suelta ? items.map((p) => orden.get(p) ?? -1) : null);
    // colisión (p.nocol: sin colisión, p. ej. sillas de terraza; p.noshoot: frena el paso pero no las balas, p. ej. malla)
    // las piezas de costa (mp_*) sin nodo COL no chocan: matas, pinocha, hojarasca (su LOD0 entero serían 850.000 triángulos)
    const colSrc = col || (id.startsWith('mp_') ? null : lod0);
    // Sin COL (macetas, matas, tendederos), a las balas les basta el modelo simplificado y al cuerpo, si es una planta, un bulto de ocho lados: con
    // el modelo fino, las hojas de los geranios eran el 86 % de los triángulos sólidos de Albanchez y el 97 % de los de la Calle del Sol.
    const formas = !colSrc || col ? [[colSrc, true, true]] : isVeg ? [[lod1 || lod0, false, true], [bulto(lod0), true, false]] : [[lod1 || lod0, true, true]];
    for (const shootable of colSrc ? [true, false] : []) {
      const idx = [];
      items.forEach((p, i) => { if (!p.nocol && !p.noshoot === shootable) idx.push(i); });
      if (!idx.length) continue;
      for (const [forma, solid, tiros] of formas) forma.traverse((o) => {
        if (!o.isMesh) return;
        const ci = new THREE.InstancedMesh(o.geometry, undefined, idx.length);
        idx.forEach((i, k) => ci.setMatrixAt(k, tmpM.multiplyMatrices(matrices[i], o.matrixWorld)));
        ci.updateMatrixWorld(true);
        ci.userData.id = id;
        ci.userData.planta = !tiros; // el prisma de una mata frena, pero nadie se encarama a él (Player._tryMantle)
        collision.addMesh(ci, { surface, solid, shootable: tiros && shootable, sueltos: suelta && idx.map((i) => orden.get(items[i]) ?? -1) });
      });
      colSrc.traverse((o) => {
        if (!o.isMesh) return;
        const local = o.matrixWorld;
        // copia en coordenadas de mundo para el navmesh (los bots deben rodear coches, cabina, cajas…)
        const base = o.geometry.index ? o.geometry.toNonIndexed() : o.geometry;
        for (const i of idx) {
          const g = new THREE.BufferGeometry();
          g.setAttribute('position', base.attributes.position.clone());
          g.applyMatrix4(tmpM.multiplyMatrices(matrices[i], local));
          navParts.push(g);
        }
      });
    }
    count += items.length;
  }));

  group.userData.plantas = lods; // dónde está cada planta y cada pieza y su modelo: con ellos se sabe qué tapa la vista (ui/hud/Follaje.js, World.js)

  let navMesh = null;
  if (navParts.length) {
    const n = navParts.reduce((a, g) => a + g.attributes.position.array.length, 0);
    const arr = new Float32Array(n);
    let o = 0;
    for (const g of navParts) {
      arr.set(g.attributes.position.array, o);
      o += g.attributes.position.array.length;
      g.dispose();
    }
    const geo = new THREE.BufferGeometry();
    geo.setAttribute('position', new THREE.BufferAttribute(arr, 3));
    navMesh = new THREE.Mesh(geo, new THREE.MeshBasicNodeMaterial());
    navMesh.name = 'nav:kit-props';
    navMesh.updateMatrixWorld(true);
  }

  let placas = null;
  if (autos.length) {
    try {
      placas = createPlates(autos, await assets.json(PROPS + 'plates.json'), envDiffuse, quieto);
      if (placas) group.add(placas.inst);
    } catch (e) {
      console.warn('[world] sin matrículas propias', e.message); // quedan las horneadas
    }
  }

  // LOD por distancia a la cámara (LOD0 < 28 m), reevaluado ~4 veces por segundo. Las instancias activas
  // de cada LOD se compactan al principio del buffer y se ajusta inst.count: el LOD inactivo no cuesta
  // ni vértices ni draw calls.
  const camPos = new THREE.Vector3();
  const col = new THREE.Color();
  const impostores = pagina ? await creaImpostores(engine, group, { lista: plantas, ficha, pagina, foliage, envDiffuse, sol, zona, escalaLuz }) : null;
  if (impostores) globalThis.__BDB_IMPOSTORES = Object.assign(impostores, { rangos, lods }); // depuración
  // lo roto: sus modelos vienen con el mapa y esperan vacíos, con los sombreadores ya hechos
  let trozos = null;
  if (moldes.size) {
    const fichas = await assets.json(PROPS + 'rotos/rotos.json').catch((e) => console.warn('[world] sin piezas rotas:', e.message)); // sin ellas, caen enteras
    if (fichas) {
      trozos = new Trozos({ grupo: group, fichas, gltf: (id) => assets.gltf(`${PROPS}rotos/${id}.glb`), material: (id, nodo) => moldes.get(id).material(nodo), materialFruta: (id) => moldes.get(id).fruta, funde: foliage.mergeParts });
      await trozos.carga([...moldes.keys()]);
    }
  }
  const moviles = orden.size ? new Moviles(group, enteros, sueltos.tope) : null; // lo que cae y rueda entero
  if (siluetas) siluetas.aparta(group, group.children.filter((o) => !o.isMesh || (o.castShadow && !o.userData.silueta)));
  const { uCam, uZoom } = foliage.uniforms;
  // ---------------- objetos sueltos, por su número (Sueltos.js). Se nota en el siguiente update
  let sucias = false;
  const toca = (d) => { d.L.sucia = sucias = true; };
  /** No se dibuja aquí ni da sombra: está roto o lo lleva la física. */
  function esconde(i) { const d = donde[i]; d.L.fuera[d.k] = 1; siluetas?.quita(i); toca(d); }
  /** Está quieto en `m`; sin ella, donde lo puso el mapa. */
  function coloca(i, m = null) {
    const d = donde[i], { L, k, tanda, esfera } = d, M = L.matrices[k].copy(m || d.m), e = L.esferas[k], p = esfera.center.clone().applyMatrix4(M).toArray();
    L.donde[k] = m ? [M.elements[12], M.elements[13], M.elements[14]] : L.items[k].pos;
    for (let a = 0; a < 3; a++) e.p[a] = tanda.esferas[k * 4 + a] = p[a];
    tanda.prop[k] = m ? -1 : d.prop; // lo horneado de qué se ve desde dónde vale solo para su sitio
    tanda.cand = null;
    L.fuera[k] = 0;
    siluetas?.pon(i, M);
    toca(d);
  }
  /** Su matriz mientras está quieto, y el tinte de su planta. */
  const matriz = (i) => donde[i].L.matrices[donde[i].k];
  const tinte = (i, c) => { const p = donde[i].L.items[donde[i].k].pos; return foliage.instanceTint(p[0], p[2], c); };
  const antes = { p: new THREE.Vector3(Infinity, 0, 0), zoom: 0 }; // cámara con la que se repartieron las plantas la última vez
  const TAN40 = Math.tan((40 * Math.PI) / 180);
  let acc = 1;
  const fill = (L, set, idx) => {
    set.cerca.list = idx.map((i) => L.esferas[i]);
    set.cerca.v++;
    for (const inst of set) {
      idx.forEach((i, k) => {
        inst.setMatrixAt(k, tmpM.multiplyMatrices(L.matrices[i], inst.userData.local));
        if (inst.userData.isPaint && inst.instanceColor) {
          inst.setColorAt(k, col.fromArray(L.items[i].color || BLANCO));
        }
        if (inst.userData.isFoliage && inst.instanceColor) {
          const p = L.items[i].pos;
          inst.setColorAt(k, foliage.instanceTint(p[0], p[2], col));
        }
      });
      inst.count = idx.length;
      inst.visible = idx.length > 0;
      if (!idx.length) continue;
      // solo se sube lo que se dibuja: el búfer tiene hueco para todas las plantas del mapa
      for (const at of [inst.instanceMatrix, inst.instanceColor]) {
        if (!at) continue;
        at.clearUpdateRanges();
        at.addUpdateRange(0, idx.length * at.itemSize);
        at.needsUpdate = true;
      }
      // esfera envolvente solo de las instancias activas (+ margen del viento): cada LOD se recorta por
      // separado en la vista y en cada cascada de sombra (las cercanas no entran en las cascadas lejanas)
      inst.computeBoundingSphere();
      inst.boundingSphere.radius += 0.35;
    }
  };
  function update(dt, camera) {
    foliage.update(dt);
    if (camera) trozos?.update(dt, camera);
    moviles?.update();
    acc += dt;
    if (!camera) return;
    camera.getWorldPosition(camPos);
    if (impostores) {
      uCam.value.copy(camPos);
      uZoom.value = Math.min(1.25, Math.max(0.22, Math.tan((camera.fov * Math.PI) / 360) / TAN40)); // a través de la mira se ven de cerca
      // apuntar o reaparecer cambia de golpe lo que está cerca: no se espera al siguiente repaso
      if (camPos.distanceToSquared(antes.p) > 4 || Math.abs(uZoom.value / antes.zoom - 1) > 0.03) acc = 1;
    }
    const todas = acc >= 0.25;
    if (!todas && !sucias) return;
    sucias = false;
    if (todas) {
      acc = 0;
      antes.p.copy(camPos);
      antes.zoom = uZoom.value;
    }
    const encoge = CARGA.piezas ** -2; // con menos carga, las piezas pequeñas cambian y se dejan de dibujar antes
    for (const L of lods) {
      if (!todas && !L.sucia) continue; // entre repaso y repaso, solo donde se ha movido algo
      const acaba = L.fin ? L.fin.rango.value.y / uZoom.value : 0;
      let dirty = L.sucia;
      L.sucia = false;
      for (let i = 0; i < L.items.length; i++) {
        const p = L.donde[i];
        let d2 = (p[0] - camPos.x) ** 2 + (p[2] - camPos.z) ** 2;
        let want = 0; // sets.length = no se dibuja
        if (L.fin) { // distancia a su lado más próximo
          const d = Math.max(0, Math.sqrt(d2) - L.fin.r[i]);
          d2 = d >= acaba ? Infinity : d * d;
        } else d2 *= encoge;
        while (want < L.sets.length && d2 >= L.dist2[want]) want++;
        if (L.fuera !== null && L.fuera[i]) want = L.sets.length;
        if (L.state[i] !== want) { L.state[i] = want; dirty = true; }
      }
      // de cerca a lejos, para que cada capa de sombra dibuje solo las primeras (nearShadows)
      if (!dirty && L.at.distanceToSquared(_xz.set(camPos.x, camPos.z)) < 25) continue;
      L.at.set(camPos.x, camPos.z);
      const idx = L.sets.map(() => []);
      for (let i = 0; i < L.items.length; i++) idx[L.state[i]]?.push(i);
      const lejos = (i) => (L.donde[i][0] - camPos.x) ** 2 + (L.donde[i][2] - camPos.z) ** 2;
      L.sets.forEach((s, k) => fill(L, s, idx[k].sort((a, b) => lejos(a) - lejos(b))));
    }
  }
  function dispose() {
    for (const g of own) g.dispose();
    trozos?.dispose();
    moviles?.dispose();
    placas?.dispose();
    impostores?.dispose();
    for (const m of matCache.values()) m.dispose();
    for (const o of group.children) { if (o.isInstancedMesh) o.dispose(); if (o.userData.isFoliage) o.material.dispose(); }
    navMesh?.geometry.dispose();
    navMesh?.material.dispose();
  }
  return { group, count, update, navMesh, foliage, tandas, trozos, moviles, esconde, coloca, matriz, tinte, dispose };
}
