// Construcción de la malla de navegación, sin three: la usan NavSystem (partida), nav.worker.js (cálculo en segundo plano) y
// tools/world/hornea_nav.mjs (cálculo previo, que se publica con el mapa). Los tres obtienen exactamente la misma malla.
import { init as recastInit, NavMeshQuery, floodFillPruneNavMesh, exportNavMesh, importNavMesh } from '@recast-navigation/core';
import { generateTiledNavMesh, generateSoloNavMesh } from '@recast-navigation/generators';

let _init = null;
export const initRecast = () => (_init ??= recastInit().catch((e) => { _init = null; throw e; })); // si no ha llegado, que se pueda repetir

export const AGENTE = { agentRadius: 0.36, agentHeight: 1.75, maxClimb: 0.42, maxSlope: 47 };

/** Añade 4 muros (cajas) alrededor de los límites del mapa a la geometría de entrada, para que la malla no salga de él. */
export function conMuros(positions, indices, b) {
  if (!b) return { positions, indices };
  const y0 = b[1] - 3, y1 = b[4] + 6, T = 1.5;
  const [x0, , z0, x1, , z1] = b;
  const boxes = [[x0 - T, z0 - T, x0, z1 + T], [x1, z0 - T, x1 + T, z1 + T], [x0 - T, z0 - T, x1 + T, z0], [x0 - T, z1, x1 + T, z1 + T]];
  const np = new Float32Array(positions.length + boxes.length * 8 * 3);
  np.set(positions);
  const ni = new Uint32Array(indices.length + boxes.length * 36);
  ni.set(indices);
  let vo = positions.length / 3, io = indices.length;
  const F = [0, 2, 1, 0, 3, 2, 4, 5, 6, 4, 6, 7, 0, 1, 5, 0, 5, 4, 1, 2, 6, 1, 6, 5, 2, 3, 7, 2, 7, 6, 3, 0, 4, 3, 4, 7];
  for (const [a0, c0, a1, c1] of boxes) {
    const v = [[a0, y0, c0], [a1, y0, c0], [a1, y0, c1], [a0, y0, c1], [a0, y1, c0], [a1, y1, c0], [a1, y1, c1], [a0, y1, c1]];
    for (let i = 0; i < 8; i++) np.set(v[i], (vo + i) * 3);
    for (const f of F) ni[io++] = vo + f;
    vo += 8;
  }
  return { positions: np, indices: ni };
}

/** Ajustes de recast según el tamaño del mapa y el desnivel entre las salidas (seeds: [[x, y, z], …]). */
export function configura(positions, seeds, { agentRadius, agentHeight, maxClimb, maxSlope } = AGENTE) {
  let x0 = Infinity, x1 = -Infinity, z0 = Infinity, z1 = -Infinity;
  for (let i = 0; i < positions.length; i += 3) {
    const x = positions[i], z = positions[i + 2];
    if (x < x0) x0 = x; if (x > x1) x1 = x;
    if (z < z0) z0 = z; if (z > z1) z1 = z;
  }
  const cs = (x1 - x0) * (z1 - z0) > 250000 ? 0.25 : 0.2, ch = 0.1;
  const ys = seeds.map((q) => q[1]);
  const relief = ys.length ? Math.max(...ys) - Math.min(...ys) : 0; // desnivel entre las salidas
  return {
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
}

/** Calcula la malla y apaga las islas a las que no se llega desde las salidas. Devuelve { navMesh, cs }. */
export async function construye({ positions, indices, bounds = null, seeds = [], agente = AGENTE }) {
  await initRecast();
  const m = conMuros(positions, indices, bounds);
  const cfg = configura(m.positions, seeds, agente);
  let res = null;
  try {
    res = generateTiledNavMesh(m.positions, m.indices, cfg);
  } catch (e) {
    console.warn('[nav] tiled falló, pruebo solo', e);
  }
  if (!res?.success) {
    const { tileSize, ...solo } = cfg;
    void tileSize;
    res = generateSoloNavMesh(m.positions, m.indices, solo);
  }
  if (!res.success) throw new Error('No se pudo generar el navmesh: ' + (res.error || '?'));
  const { navMesh } = res;
  // Podar islas inalcanzables (tejados, interiores cerrados): se recorre lo conectado con las salidas
  const query = new NavMeshQuery(navMesh);
  const refs = [];
  for (const [x, y, z] of seeds) {
    const r = query.findNearestPoly({ x, y, z }, { halfExtents: { x: 2, y: 4, z: 2 } });
    if (r.success && r.nearestRef) refs.push(r.nearestRef);
  }
  if (refs.length) {
    try { floodFillPruneNavMesh(navMesh, refs); } catch (e) { console.warn('[nav] poda falló', e); }
  }
  query.destroy();
  return { navMesh, cs: cfg.cs };
}

/** La malla en bytes (con la poda dentro) y de vuelta. */
export const exporta = (navMesh) => exportNavMesh(navMesh);
export async function importa(bytes) {
  await initRecast();
  const { navMesh } = importNavMesh(bytes);
  if (!navMesh?.raw) throw new Error('malla de navegación ilegible');
  return navMesh;
}

// ---------------------------------------------------------------- firma
const VERSION = 1; // súbela si cambia algo de lo de arriba: las mallas publicadas dejan de valer y se recalculan
const ONDAS = [[0.71, 1.13, -0.53], [-1.37, 0.83, 1.91], [2.63, -2.17, 1.49], [-0.29, 3.11, 2.37]];

/**
 * Resumen de la geometría de entrada, para saber si una malla publicada le corresponde. No depende del orden de los triángulos (los
 * objetos del kit llegan según se descargan) y admite el redondeo de otro navegador, que un resumen exacto no perdonaría: es la
 * suma, sobre todos los triángulos, de su área por unas ondas de su centro. Mover 10 cm una caja de 1 m² la cambia en unas décimas.
 */
export function firma(positions, indices, { bounds = null, seeds = [], agente = AGENTE } = {}) {
  let area = 0;
  const s = new Float64Array(ONDAS.length * 2);
  for (let i = 0; i < indices.length; i += 3) {
    const a = indices[i] * 3, b = indices[i + 1] * 3, c = indices[i + 2] * 3;
    const ax = positions[a], ay = positions[a + 1], az = positions[a + 2];
    const ux = positions[b] - ax, uy = positions[b + 1] - ay, uz = positions[b + 2] - az;
    const vx = positions[c] - ax, vy = positions[c + 1] - ay, vz = positions[c + 2] - az;
    const nx = uy * vz - uz * vy, ny = uz * vx - ux * vz, nz = ux * vy - uy * vx;
    const A = Math.sqrt(nx * nx + ny * ny + nz * nz) / 2;
    area += A;
    const x = ax + (ux + vx) / 3, y = ay + (uy + vy) / 3, z = az + (uz + vz) / 3;
    for (let k = 0; k < ONDAS.length; k++) {
      const w = ONDAS[k], t = Math.sin(w[0] * x + w[1] * y + w[2] * z);
      s[k * 2] += A * t;
      s[k * 2 + 1] += (ny / 2) * t; // hacia dónde mira: decide si se pisa
    }
  }
  const r = (v) => Math.round(v * 1000) / 1000;
  return {
    v: VERSION,
    tris: indices.length / 3,
    suma: [r(area), ...[...s].map(r)],
    entorno: JSON.stringify([bounds && bounds.map((v) => Math.round(v * 100) / 100), seeds.map((q) => q.map((v) => Math.round(v * 20) / 20)), agente]),
  };
}

/** ¿Es la misma geometría? Devuelve null si lo es, o en qué difiere. */
export function difiere(a, b) {
  if (!a || !b) return 'sin firma';
  if (a.v !== b.v) return `versión ${a.v} y ${b.v}`;
  if (a.tris !== b.tris) return `${a.tris} triángulos y ${b.tris}`;
  if (a.entorno !== b.entorno) return 'límites o salidas';
  const margen = 0.02 + a.suma[0] * 1e-7;
  const k = a.suma.findIndex((v, i) => !(Math.abs(v - b.suma[i]) <= margen));
  return k < 0 ? null : `suma ${k}: ${a.suma[k]} y ${b.suma[k]} (margen ${margen.toFixed(3)})`;
}
