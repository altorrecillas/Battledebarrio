// Navegación de los bots: navmesh de recast-navigation (WASM) generado al cargar desde
// world.navMeshSources, podado a la zona conectada con los puntos de aparición, y consultas
// (caminos, puntos aleatorios, punto más cercano, raycast sobre el navmesh).
import * as THREE from 'three/webgpu';
import { init as recastInit, NavMeshQuery, floodFillPruneNavMesh } from '@recast-navigation/core';
import { generateTiledNavMesh, generateSoloNavMesh } from '@recast-navigation/generators';

let _initPromise = null;
export function initRecast() {
  if (!_initPromise) _initPromise = recastInit();
  return _initPromise;
}

const _v = new THREE.Vector3();
const _box = new THREE.Box3();
const _sphere = new THREE.Sphere();

export class NavSystem {
  constructor({ world, collision }) {
    this.world = world;
    this.collision = collision;
    this.navMesh = null;
    this.query = null;
    this.ready = false;
    this.halfExtents = { x: 1.5, y: 3, z: 1.5 };
    this.buildMs = 0;
    this.stats = null;
  }

  /** Mallas de origen válidas: descarta cielos, cúpulas y mallas gigantes o invisibles. */
  _sources() {
    const out = [];
    const src = this.world?.navMeshSources || [];
    for (const m of src) {
      if (!m || !m.isMesh || !m.geometry?.attributes?.position) continue;
      const n = (m.name || '').toLowerCase();
      if (n.includes('sky') || m.isSkyMesh || m.material?.side === THREE.BackSide) continue;
      if (!m.geometry.boundingSphere) m.geometry.computeBoundingSphere();
      m.updateWorldMatrix(true, false);
      _sphere.copy(m.geometry.boundingSphere).applyMatrix4(m.matrixWorld);
      if (!Number.isFinite(_sphere.radius) || _sphere.radius > 3000) continue;
      out.push(m);
    }
    return out;
  }

  _gather(meshes) {
    let nv = 0;
    let ni = 0;
    for (const m of meshes) {
      const g = m.geometry;
      nv += g.attributes.position.count;
      ni += g.index ? g.index.count : g.attributes.position.count;
    }
    const positions = new Float32Array(nv * 3);
    const indices = new Uint32Array(ni);
    let vo = 0;
    let io = 0;
    for (const m of meshes) {
      const g = m.geometry;
      const pos = g.attributes.position;
      const base = vo;
      for (let i = 0; i < pos.count; i++) {
        _v.fromBufferAttribute(pos, i).applyMatrix4(m.matrixWorld);
        positions[vo * 3] = _v.x;
        positions[vo * 3 + 1] = _v.y;
        positions[vo * 3 + 2] = _v.z;
        vo++;
      }
      if (g.index) {
        const idx = g.index.array;
        for (let i = 0; i < g.index.count; i++) indices[io++] = base + idx[i];
      } else {
        for (let i = 0; i < pos.count; i++) indices[io++] = base + i;
      }
    }
    return { positions, indices };
  }

  /** Añade 4 muros (cajas) alrededor de world.bounds a la geometría de entrada. */
  _addBoundsWalls(positions, indices) {
    const b = this.world?.bounds;
    if (!b || b.isEmpty?.() || !Number.isFinite(b.min.x) || b.getSize(_v).length() > 6000) return { positions, indices };
    const y0 = b.min.y - 3;
    const y1 = b.max.y + 6;
    const T = 1.5;
    const { min, max } = b;
    const boxes = [
      [min.x - T, min.z - T, min.x, max.z + T],
      [max.x, min.z - T, max.x + T, max.z + T],
      [min.x - T, min.z - T, max.x + T, min.z],
      [min.x - T, max.z, max.x + T, max.z + T],
    ];
    const np = new Float32Array(positions.length + boxes.length * 8 * 3);
    np.set(positions);
    const ni = new Uint32Array(indices.length + boxes.length * 36);
    ni.set(indices);
    let vo = positions.length / 3;
    let io = indices.length;
    const F = [0, 2, 1, 0, 3, 2, 4, 5, 6, 4, 6, 7, 0, 1, 5, 0, 5, 4, 1, 2, 6, 1, 6, 5, 2, 3, 7, 2, 7, 6, 3, 0, 4, 3, 4, 7];
    for (const [x0, z0, x1, z1] of boxes) {
      const v = [[x0, y0, z0], [x1, y0, z0], [x1, y0, z1], [x0, y0, z1], [x0, y1, z0], [x1, y1, z0], [x1, y1, z1], [x0, y1, z1]];
      for (let i = 0; i < 8; i++) np.set(v[i], (vo + i) * 3);
      for (const f of F) ni[io++] = vo + f;
      vo += 8;
    }
    return { positions: np, indices: ni };
  }

  async build({ agentRadius = 0.36, agentHeight = 1.75, maxClimb = 0.42, maxSlope = 47, seeds = [] } = {}) {
    await initRecast();
    const t0 = performance.now();
    const meshes = this._sources();
    if (!meshes.length) throw new Error('world.navMeshSources vacío');
    let { positions, indices } = this._gather(meshes);
    // Límites del área jugable: muros virtuales para que el navmesh no salga del mapa
    ({ positions, indices } = this._addBoundsWalls(positions, indices));
    _box.makeEmpty();
    for (let i = 0; i < positions.length; i += 3) _box.expandByPoint(_v.set(positions[i], positions[i + 1], positions[i + 2]));
    const size = _box.getSize(new THREE.Vector3());
    const cs = size.x * size.z > 250000 ? 0.25 : 0.2;
    const ys = seeds.map((q) => q.y);
    const relief = ys.length ? Math.max(...ys) - Math.min(...ys) : 0; // desnivel entre las salidas
    const ch = 0.1;
    const cfg = {
      cs,
      ch,
      walkableSlopeAngle: maxSlope,
      walkableHeight: Math.ceil(agentHeight / ch),
      walkableClimb: Math.floor(maxClimb / ch),
      walkableRadius: Math.ceil(agentRadius / cs),
      maxEdgeLen: Math.round(12 / cs),
      maxSimplificationError: 1.3,
      minRegionArea: 8,
      mergeRegionArea: 20,
      maxVertsPerPoly: 6,
      // con desnivel, afinar la malla de detalle cada pocos decímetros cuesta un minuto; cada 6 m da los mismos polígonos en 3 s
      detailSampleDist: relief > 8 ? 6 : cs * 6,
      detailSampleMaxError: ch,
      tileSize: 64,
      expectedLayersPerTile: 4,
      maxObstacles: 0,
    };
    let res = null;
    try {
      res = generateTiledNavMesh(positions, indices, cfg);
    } catch (e) {
      console.warn('[nav] tiled falló, pruebo solo', e);
    }
    if (!res || !res.success) {
      const { tileSize, ...solo } = cfg;
      void tileSize;
      res = generateSoloNavMesh(positions, indices, solo);
    }
    if (!res.success) throw new Error('No se pudo generar el navmesh: ' + (res.error || '?'));
    this.navMesh = res.navMesh;
    this.query = new NavMeshQuery(this.navMesh);
    this.bounds = _box.clone();
    // Podar islas inalcanzables (tejados, interiores cerrados): flood fill desde los spawns
    const refs = [];
    for (const s of seeds) {
      const r = this.query.findNearestPoly(s, { halfExtents: { x: 2, y: 4, z: 2 } });
      if (r.success && r.nearestRef) refs.push(r.nearestRef);
    }
    if (refs.length) {
      try { floodFillPruneNavMesh(this.navMesh, refs); } catch (e) { console.warn('[nav] poda falló', e); }
    }
    this.ready = true;
    this.buildMs = performance.now() - t0;
    this.stats = { meshes: meshes.length, tris: indices.length / 3, ms: Math.round(this.buildMs), cs };
    console.info(`[nav] navmesh: ${meshes.length} mallas, ${Math.round(indices.length / 3000)}k tris, ${Math.round(this.buildMs)} ms`);
    return this;
  }

  /** Punto del navmesh más cercano (o null). */
  closest(p, out = new THREE.Vector3(), halfExtents = this.halfExtents) {
    if (!this.ready) return null;
    const r = this.query.findClosestPoint(p, { halfExtents });
    if (!r.success || !r.polyRef) return null;
    return out.set(r.point.x, r.point.y, r.point.z);
  }

  /** Camino recto (lista de esquinas) de a a b. Devuelve array de Vector3 o null. */
  path(a, b) {
    if (!this.ready) return null;
    const r = this.query.computePath(a, b, { halfExtents: this.halfExtents });
    if (!r.success || !r.path || r.path.length === 0) return null;
    return r.path.map((p) => new THREE.Vector3(p.x, p.y, p.z));
  }

  randomAround(center, radius, out = new THREE.Vector3()) {
    if (!this.ready) return null;
    const r = this.query.findRandomPointAroundCircle(center, radius, { halfExtents: this.halfExtents });
    if (!r.success || !r.randomPolyRef) return null;
    return out.set(r.randomPoint.x, r.randomPoint.y, r.randomPoint.z);
  }

  randomPoint(out = new THREE.Vector3()) {
    if (!this.ready) return null;
    const r = this.query.findRandomPoint();
    if (!r.success || !r.randomPolyRef) return null;
    return out.set(r.randomPoint.x, r.randomPoint.y, r.randomPoint.z);
  }

  /** ¿Se puede ir en línea recta por el navmesh de a a b? (sin obstáculos) */
  walkableLine(a, b) {
    if (!this.ready) return false;
    const s = this.query.findNearestPoly(a, { halfExtents: this.halfExtents });
    if (!s.success || !s.nearestRef) return false;
    const r = this.query.raycast(s.nearestRef, s.nearestPoint || a, b);
    return r.success && r.t > 0.999;
  }

  dispose() {
    try { this.query?.destroy?.(); } catch (e) { /* */ }
    try { this.navMesh?.destroy?.(); } catch (e) { /* */ }
    this.query = null;
    this.navMesh = null;
    this.ready = false;
  }
}
