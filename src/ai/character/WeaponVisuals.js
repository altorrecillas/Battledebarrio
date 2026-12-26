// Armas en 3ª persona para los bots: se reutiliza el modelo del arma (GLB del agente de armas o el
// provisional procedural de WeaponModels) sin brazos, fusionado por material (1-2 draw calls) y con tres niveles de detalle:
// los que trae el GLB de 3ª persona (tools/blender/weapons/make_tp.py) o, si no los trae, simplificados aquí mismo.
import * as THREE from 'three/webgpu';
import { mergeGeometries, mergeVertices } from 'three/addons/utils/BufferGeometryUtils.js';
import { loadWeaponModel, loadManifest } from '../../weapons/WeaponModels.js';
import { getWeaponDef } from '../../weapons/WeaponDefs.js';
import { ownMaterial } from './ambient.js';

const _cache = new Map();
const SKIP = /^(Arms|Arm_R|Arm_L|Reticle|Lens)/;

/** Simplificación por rejilla (vertex clustering). Rápida, suficiente a distancia. */
export function clusterSimplify(geometry, cell, coarseNormals = false) {
  const src = geometry.index ? geometry : mergeVertices(geometry);
  const pos = src.attributes.position;
  const nrm = src.attributes.normal;
  const uv = src.attributes.uv;
  const idx = src.index.array;
  const map = new Map();
  const remap = new Int32Array(pos.count);
  const acc = [];
  for (let i = 0; i < pos.count; i++) {
    const x = pos.getX(i), y = pos.getY(i), z = pos.getZ(i);
    // la normal separa celdas (evita fundir caras opuestas de piezas finas); en LODs lejanos solo el
    // eje dominante con su signo (6 grupos) para reducir mucho más
    let nk = '';
    if (nrm) {
      const ax = nrm.getX(i), ay = nrm.getY(i), az = nrm.getZ(i);
      if (coarseNormals) {
        const m = Math.max(Math.abs(ax), Math.abs(ay), Math.abs(az));
        nk = m === Math.abs(ax) ? (ax > 0 ? 'x' : 'X') : m === Math.abs(ay) ? (ay > 0 ? 'y' : 'Y') : (az > 0 ? 'z' : 'Z');
      } else {
        nk = `${Math.round(ax * 1.5)},${Math.round(ay * 1.5)},${Math.round(az * 1.5)}`;
      }
    }
    const key = `${Math.floor(x / cell)},${Math.floor(y / cell)},${Math.floor(z / cell)},${nk}`;
    let id = map.get(key);
    if (id === undefined) {
      id = acc.length;
      map.set(key, id);
      acc.push({ x: 0, y: 0, z: 0, nx: 0, ny: 0, nz: 0, u: uv ? uv.getX(i) : 0, v: uv ? uv.getY(i) : 0, n: 0 });
    }
    const a = acc[id];
    a.x += x; a.y += y; a.z += z; a.n++;
    if (nrm) { a.nx += nrm.getX(i); a.ny += nrm.getY(i); a.nz += nrm.getZ(i); }
    remap[i] = id;
  }
  const P = new Float32Array(acc.length * 3);
  const N = new Float32Array(acc.length * 3);
  const U = new Float32Array(acc.length * 2);
  acc.forEach((a, i) => {
    P[i * 3] = a.x / a.n; P[i * 3 + 1] = a.y / a.n; P[i * 3 + 2] = a.z / a.n;
    const l = Math.hypot(a.nx, a.ny, a.nz) || 1;
    N[i * 3] = a.nx / l; N[i * 3 + 1] = a.ny / l; N[i * 3 + 2] = a.nz / l;
    U[i * 2] = a.u; U[i * 2 + 1] = a.v;
  });
  const out = [];
  const seen = new Set();
  for (let t = 0; t < idx.length; t += 3) {
    const a = remap[idx[t]], b = remap[idx[t + 1]], c = remap[idx[t + 2]];
    if (a === b || b === c || a === c) continue;
    const k = a < b ? (a < c ? `${a},${b},${c}` : `${c},${a},${b}`) : (b < c ? `${b},${c},${a}` : `${c},${a},${b}`);
    if (seen.has(k)) continue;
    seen.add(k);
    out.push(a, b, c);
  }
  const g = new THREE.BufferGeometry();
  g.setAttribute('position', new THREE.BufferAttribute(P, 3));
  g.setAttribute('normal', new THREE.BufferAttribute(N, 3));
  if (uv) g.setAttribute('uv', new THREE.BufferAttribute(U, 2));
  g.setIndex(out);
  g.computeBoundingSphere();
  return g;
}

// Presupuesto de triángulos por LOD (3ª persona): cerca / media / lejos
const LOD_BUDGET = [6000, 1800, 500];
const BASE = import.meta.env.BASE_URL || '/';

/** Simplifica hasta quedar por debajo de un presupuesto de triángulos (celda creciente). */
function simplifyToBudget(geo, budget, cell0) {
  let cell = cell0;
  let coarse = false;
  let g = clusterSimplify(geo, cell, coarse);
  for (let i = 0; i < 12 && g.index.count / 3 > budget; i++) {
    if (!coarse && i >= 2) coarse = true; // primero celdas finas con normales finas, luego normales gruesas
    else cell *= 1.35;
    g = clusterSimplify(geo, cell, coarse);
  }
  return g;
}

/**
 * Recoge las mallas visibles de un objeto fusionadas por material, en el espacio de `space`. `solo(nombre)`: qué mallas entran.
 * En geometry.userData.piezas queda dónde está cada malla con nombre dentro del índice: { Mag: [inicio, cuántos], … }; así
 * Cargador3p puede separar el cargador, la corredera o el cerrojo.
 */
function mergeByMaterial(root, space, solo = null) {
  space.updateMatrixWorld(true);
  const inv = new THREE.Matrix4().copy(space.matrixWorld).invert();
  const byMat = new Map();
  root.traverse((o) => {
    if (!o.isMesh || SKIP.test(o.name) || (solo && !solo(o.name))) return;
    for (let q = o; q; q = q.parent) if (q.visible === false || SKIP.test(q.name)) return;
    const mat = Array.isArray(o.material) ? o.material[0] : o.material;
    if (!mat || mat.transparent) return;
    const g = o.geometry.clone();
    for (const k of Object.keys(g.attributes)) if (!['position', 'normal', 'uv'].includes(k)) g.deleteAttribute(k);
    if (!g.attributes.normal) g.computeVertexNormals();
    if (!g.attributes.uv) g.setAttribute('uv', new THREE.BufferAttribute(new Float32Array(g.attributes.position.count * 2), 2));
    g.applyMatrix4(new THREE.Matrix4().multiplyMatrices(inv, o.matrixWorld));
    const ng = g.index ? g : mergeVertices(g);
    if (!ng.index) ng.setIndex([...Array(ng.attributes.position.count).keys()]);
    if (!byMat.has(mat.uuid)) byMat.set(mat.uuid, { material: mat, geos: [] });
    ng.userData = { nombre: o.name.replace(/_L\d$/, '') };
    byMat.get(mat.uuid).geos.push(ng);
  });
  const out = [];
  for (const { material, geos } of byMat.values()) {
    const merged = mergeGeometries(geos, false);
    if (!merged) continue;
    merged.userData = { piezas: {} };
    let i = 0;
    for (const g of geos) { merged.userData.piezas[g.userData.nombre] = [i, g.index.count]; i += g.index.count; }
    out.push({ geometry: merged, material });
  }
  return out;
}

/** Modelo de 3ª persona dedicado (weapons/tp/<id>_tp.glb) si existe. */
async function loadTPModel(engine, id) {
  let manifest = {};
  try {
    manifest = (await loadManifest()) || {};
  } catch (e) { if (e.corte) throw e; /* sin manifiesto */ }
  // manifiesto: manifest[id].tp = { file: 'tp/<id>_tp.glb', ... } (o el mapa global manifest.tp[id])
  const entry = manifest[id]?.tp ?? manifest.tp?.[id];
  let file = typeof entry === 'string' ? entry : entry?.file;
  if (file && !file.includes('/')) file = `tp/${file}`;
  const url = `${BASE}assets/weapons/${file || `tp/${id}_tp.glb`}`;
  if (!entry && !(await engine.assets.exists(url))) return null;
  try {
    const gltf = await engine.assets.gltf(url);
    const scene = gltf.scene;
    scene.updateMatrixWorld(true);
    const find = (n) => scene.getObjectByName(n);
    const pt = (n) => {
      const o = find(n);
      return o ? o.getWorldPosition(new THREE.Vector3()) : null;
    };
    const fpPts = manifest[id]?.points || {};
    const arr = (a) => (Array.isArray(a) ? new THREE.Vector3(a[0], a[1], a[2]) : null);
    // niveles hechos en Blender: TP, Mag… (cerca), TP_L1, Mag_L1… (desde 8 m) y TP_L2 (desde 25 m)
    const nivel = (k) => mergeByMaterial(scene, new THREE.Group(), (n) => (/_L(\d)$/.exec(n)?.[1] ?? '0') === String(k));
    const niveles = [nivel(0), nivel(1), nivel(2)];
    return {
      parts: niveles[0],
      niveles: niveles.every((n) => n.length) ? niveles : null,
      muzzle: pt('Muzzle') || arr(fpPts.Muzzle) || arr(fpPts.muzzle),
      leftHand: pt('LeftHand') || arr(fpPts.LeftHand) || arr(fpPts.leftHand),
      source: 'tp',
    };
  } catch (e) {
    if (e.corte) throw e;
    console.warn(`[ai] no se pudo cargar el arma 3P ${url}`, e);
    return null;
  }
}

/** Plantilla compartida de un arma: partes fusionadas por material + LODs + puntos de referencia. */
export function weaponTemplate(engine, id) {
  if (_cache.has(id)) return _cache.get(id);
  const p = (async () => {
    const def = getWeaponDef(id);
    let parts;
    let muzzle = null;
    let leftHand = null;
    let source, niveles = null;
    const tp = await loadTPModel(engine, id);
    if (tp && tp.parts.length) {
      ({ parts, muzzle, leftHand, source, niveles } = tp);
    } else {
      // provisional: el modelo de 1ª persona (GLB o procedural) sin brazos, simplificado por presupuesto
      const wm = await loadWeaponModel(engine, def);
      if (wm.arms) wm.arms.removeFromParent();
      for (const n of ['Arms', 'Arm_R', 'Arm_L']) wm.nodes[n]?.removeFromParent();
      parts = mergeByMaterial(wm.holder, wm.holder);
      muzzle = wm.points?.muzzle;
      leftHand = wm.points?.leftHand;
      source = wm.source;
    }
    // LODs: el presupuesto se reparte entre materiales según su peso
    const total = parts.reduce((a, q) => a + q.geometry.index.count / 3, 0) || 1;
    const lods = niveles || [[], [], []];
    if (niveles) for (const { geometry } of niveles.flat()) geometry.computeBoundingSphere();
    else for (const { geometry, material } of parts) {
      geometry.computeBoundingSphere();
      const n = geometry.index.count / 3;
      const share = n / total;
      for (let l = 0; l < 3; l++) {
        const budget = Math.max(60, LOD_BUDGET[l] * share);
        const g = n <= budget ? geometry : simplifyToBudget(geometry, budget, [0.0035, 0.009, 0.02][l]);
        lods[l].push({ geometry: g, material });
      }
    }
    const tpl = {
      id,
      def,
      lods,
      tris: total,
      muzzle: (muzzle || new THREE.Vector3(0, 0.05, -0.6)).clone(),
      leftHand: (leftHand || new THREE.Vector3(0, 0, -0.3)).clone(),
      source,
      lodTris: lods.map((l) => l.reduce((a, q) => a + q.geometry.index.count / 3, 0)),
    };
    console.info(`[ai] arma 3P ${id} (${source}): ${Math.round(total)} tris → LOD ${tpl.lodTris.map(Math.round).join(' / ')}`);
    return tpl;
  })();
  _cache.set(id, p);
  p.catch(() => _cache.delete(id)); // que se pueda reintentar
  return p;
}

/** Instancia de arma para un bot (comparte geometría con el resto). */
export class WeaponVisual {
  constructor(tpl, { scene = null } = {}) {
    this.tpl = tpl;
    this.root = new THREE.Group();
    this.root.name = `tp_${tpl.id}`;
    this.root.matrixAutoUpdate = false;
    // materiales propios (con scene): el IBL del arma sigue la luz ambiente del soldado (ambient.js)
    const own = new Map();
    const matOf = (m) => {
      if (!scene) return m;
      if (!own.has(m)) own.set(m, ownMaterial(m, scene));
      return own.get(m);
    };
    this.levels = tpl.lods.map((parts) => {
      const g = new THREE.Group();
      for (const p of parts) {
        const m = new THREE.Mesh(p.geometry, matOf(p.material));
        m.castShadow = m.userData.sombraCerca = true; // setShadow la quita de lejos
        m.receiveShadow = true;
        m.frustumCulled = true;
        g.add(m);
      }
      g.visible = false;
      this.root.add(g);
      return g;
    });
    this.mats = [...own.values()];
    this.lod = -1;
    this.setLod(0);
  }

  setLod(i) {
    if (i === this.lod) return;
    this.lod = i;
    this.levels.forEach((g, k) => { g.visible = k === i; });
  }

  setShadow(on) {
    for (const g of this.levels) for (const m of g.children) m.castShadow = on;
  }

  dispose() {
    this.root.removeFromParent();
    for (const m of this.mats) m.dispose();
    this.mats = [];
  }
}
