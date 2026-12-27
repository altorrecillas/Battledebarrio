// Navegación de los bots: malla de recast-navigation (WASM) de world.navMeshSources, podada a la zona conectada con las salidas, y
// consultas (caminos, puntos aleatorios, punto más cercano, raycast sobre la malla).
//
// La malla se publica ya calculada con el mapa (`nav` en el JSON; tools/world/hornea_nav.mjs). Al cargarla se comprueba que
// corresponde a la geometría que hay; si no, o si el mapa no la trae, se calcula en un worker (construye.js), sin parar el juego.
// preparaNav() se llama en cuanto el mapa está cargado: cuando se despliega, la malla lleva rato lista.
import * as THREE from 'three/webgpu';
import { NavMeshQuery } from '@recast-navigation/core';
import { construye, difiere, firma, importa, initRecast } from './construye.js';
import { descarga } from '../../core/descarga.js';

export { initRecast };

const _v = new THREE.Vector3();
const _sphere = new THREE.Sphere();
const listas = new WeakMap(); // mundo → Promise<{ navMesh, stats }>

/** Mallas de origen válidas: descarta cielos, cúpulas y mallas gigantes o invisibles. */
function fuentes(world) {
  const out = [];
  for (const m of world?.navMeshSources || []) {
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

function junta(meshes) {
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

/** Geometría de entrada de un mundo (World.js o las pruebas), con sus límites y sus salidas. */
export function entradaNav(world, seeds = null) {
  const meshes = fuentes(world);
  if (!meshes.length) throw new Error('world.navMeshSources vacío');
  const b = world.bounds;
  const vale = b && !b.isEmpty?.() && Number.isFinite(b.min.x) && b.getSize(_v).length() <= 6000;
  if (!seeds) {
    seeds = [];
    for (const k of ['A', 'B', 'FFA']) for (const s of world.spawnPoints?.[k] || []) seeds.push(s.position);
  }
  return {
    ...junta(meshes),
    mallas: meshes.length,
    bounds: vale ? [...b.min.toArray(), ...b.max.toArray()] : null,
    seeds: seeds.map((p) => [p.x, p.y, p.z]),
  };
}

/** Calcula la malla en un worker; si el navegador no puede, aquí mismo. */
async function calcula(e) {
  if (typeof Worker !== 'undefined') {
    let w = null;
    try {
      w = new Worker(new URL('./nav.worker.js', import.meta.url), { type: 'module' });
      const bytes = await new Promise((res, rej) => {
        w.onmessage = ({ data }) => (data.error ? rej(new Error(data.error)) : res(data.bytes));
        w.onerror = (ev) => rej(new Error(ev.message || 'worker'));
        w.postMessage({ positions: e.positions, indices: e.indices, bounds: e.bounds, seeds: e.seeds });
      });
      return await importa(bytes);
    } catch (err) {
      console.warn('[nav] sin worker, se calcula en el hilo principal:', err.message);
    } finally {
      w?.terminate();
    }
  }
  return (await construye(e)).navMesh;
}

async function descomprime(url) {
  const flujo = (await descarga(url, 'blob')).stream().pipeThrough(new DecompressionStream('deflate'));
  return new Uint8Array(await new Response(flujo).arrayBuffer());
}

/** Deja lista la malla del mundo (una sola vez por mundo). No hace falta esperarla: build() lo hace. */
export function preparaNav(world, seeds = null) {
  let p = listas.get(world);
  if (p) return p;
  p = (async () => {
    const t0 = performance.now();
    const e = entradaNav(world, seeds);
    const pub = world.nav; // { url, firma } del JSON del mapa
    let navMesh = null, origen = 'calculada';
    if (pub?.url) {
      const mal = difiere(pub.firma, firma(e.positions, e.indices, e));
      if (mal) console.info(`[nav] la malla publicada no corresponde a este mapa (${mal}): se recalcula`);
      else {
        try { navMesh = await importa(await descomprime(pub.url)); origen = 'publicada'; } catch (err) { console.warn('[nav] malla publicada ilegible, se recalcula:', err.message); }
      }
    }
    navMesh ??= await calcula(e);
    if (listas.get(world) !== p) { navMesh.destroy(); throw new Error('el mapa ya no está'); }
    const stats = { meshes: e.mallas, tris: e.indices.length / 3, ms: Math.round(performance.now() - t0), origen };
    console.info(`[nav] malla ${origen}: ${stats.meshes} mallas, ${Math.round(stats.tris / 1000)}k tris, ${stats.ms} ms`);
    return { navMesh, stats };
  })();
  listas.set(world, p);
  p.catch(() => { if (listas.get(world) === p) listas.delete(world); }); // que se pueda reintentar
  return p;
}

/** Suelta la malla de un mundo que se va (cambio de mapa). */
export function sueltaNav(world) {
  const p = listas.get(world);
  listas.delete(world);
  p?.then(({ navMesh }) => navMesh.destroy()).catch(() => {});
}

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

  async build({ seeds = null } = {}) {
    const t0 = performance.now();
    const { navMesh, stats } = await preparaNav(this.world, seeds);
    this.navMesh = navMesh;
    this.query = new NavMeshQuery(navMesh, { maxNodes: 8192 }); // con los 2.048 de serie, en un mapa de 200 × 300 m los caminos largos salían a medias
    this.ready = true;
    this.buildMs = performance.now() - t0; // lo que ha habido que esperar
    this.stats = stats;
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

  /** La malla es del mundo (sirve para la partida siguiente): la suelta sueltaNav(). */
  dispose() {
    try { this.query?.destroy?.(); } catch (e) { /* */ }
    this.query = null;
    this.navMesh = null;
    this.ready = false;
  }
}
