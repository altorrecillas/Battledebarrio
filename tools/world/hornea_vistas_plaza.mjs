// Calcula qué se ve desde cada sitio del mapa y lo deja junto a él, para que el juego no mande dibujar lo que tapan las casas.
//
//   node tools/world/hornea_vistas.mjs <id> [--mapas public/assets/env/maps] [--salida carpeta] [--hilos 3] [--comprueba]
//
// Monta en Node, sin gráfica, las mismas mallas que World.js (con su troceado) y las piezas del kit, con el código del propio juego, y
// escribe <id>_vistas.bin y el campo `vistas` de <id>.json. Tarda (4 min la Calle del Sol y una media hora Albanchez, con 3 hilos): va al final de
// cada compilación del mapa, después de hornea_nav.mjs, y cada vez que se mueva una pieza. Si no corresponde al mapa, el juego lo dice
// en la consola y dibuja todo lo que cae en el encuadre: sale igual, más despacio.
//   --comprueba  no escribe: dice si lo publicado corresponde y cuánto se le escapa (código 1 si no vale)
//
// Cómo: desde las salidas se rellena todo el suelo al que se puede llegar andando o saltando, en columnas de 1 m, y se agrupa en celdas de
// 2 m por pisos. Desde 64 puntos de cada celda (a la altura de los ojos: agachado, de pie y saltando) salen rayos en todas direcciones y
// hacia cada malla y cada pieza; lo que se alcanza alguna vez se ve. Solo tapan las casas y el terreno, y solo por la cara que se dibuja.
// A cada celda se le suma lo de sus vecinas.
import fs from 'node:fs';
import os from 'node:os';
import path from 'node:path';
import zlib from 'node:zlib';
import { fileURLToPath } from 'node:url';
import { Worker, isMainThread, parentPort, workerData } from 'node:worker_threads';

const ESFERA = 32000, UNIDAD = 400, PIEZA = 160, OJOS = 64; // rayos por celda: en todas direcciones, y como mucho a cada malla y a cada pieza
const PASO = 2, FINO = 1; // m: lado de celda y de columna
const NO_TAPA = /glass|vidrio|bunting|foliage|netting|scrim|water|decals|mp_lona/;

const RAIZ = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..', '..');
const args = isMainThread ? process.argv.slice(2) : workerData.args;
const op = (k, d) => { const i = args.indexOf('--' + k); return i < 0 ? d : args[i + 1]; };
const id = args.find((a, i) => !a.startsWith('--') && !['--mapas', '--salida', '--hilos'].includes(args[i - 1]));
if (!/^[a-z0-9_]+$/.test(id || '')) { console.error('uso: node tools/world/hornea_vistas.mjs <id> [--mapas carpeta] [--salida carpeta] [--hilos 3] [--comprueba]'); process.exit(2); }
const MAPAS = path.resolve(op('mapas', path.join(RAIZ, 'public/assets/env/maps'))), SALIDA = path.resolve(op('salida', MAPAS)), HILOS = +op('hilos', 3);

// ------------------------------------------------------------------ árbol de cajas para millones de rayos
class Arbol {
  /** P: 9 números por triángulo */
  constructor(P) {
    const n = P.length / 9, K = 16, C = new Float32Array(n * 3), B = new Float32Array(n * 6), I = Uint32Array.from({ length: n }, (_, i) => i);
    for (let i = 0; i < n; i++) for (let a = 0; a < 3; a++) {
      const x = P[i * 9 + a], y = P[i * 9 + 3 + a], z = P[i * 9 + 6 + a], lo = Math.min(x, y, z), hi = Math.max(x, y, z);
      B[i * 6 + a] = lo; B[i * 6 + 3 + a] = hi; C[i * 3 + a] = (lo + hi) / 2;
    }
    const N = new Float32Array(n * 16), NI = new Int32Array(N.buffer), pila = [[0, 0, n]], cb = new Float64Array(K * 6), cn = new Uint32Array(K), der = new Float64Array(K);
    const VACIA = [1e30, 1e30, 1e30, -1e30, -1e30, -1e30];
    const mete = (b, o, i) => { for (let a = 0; a < 3; a++) { if (B[i * 6 + a] < b[o + a]) b[o + a] = B[i * 6 + a]; if (B[i * 6 + 3 + a] > b[o + 3 + a]) b[o + 3 + a] = B[i * 6 + 3 + a]; } };
    const area = (b) => { const x = b[3] - b[0], y = b[4] - b[1], z = b[5] - b[2]; return x < 0 ? 0 : x * y + y * z + z * x; };
    let nn = 1;
    while (pila.length) {
      const [k, i0, i1] = pila.pop(), o = k * 8, b = [...VACIA], c = [...VACIA], m = i1 - i0;
      for (let i = i0; i < i1; i++) { const t = I[i]; mete(b, 0, t); for (let a = 0; a < 3; a++) { const v = C[t * 3 + a]; if (v < c[a]) c[a] = v; if (v > c[3 + a]) c[3 + a] = v; } }
      for (let a = 0; a < 6; a++) N[o + a] = b[a] + (a < 3 ? -1e-4 : 1e-4);
      let mejor = Infinity, eje = -1, corte = 0;
      if (m > 3) for (let a = 0; a < 3; a++) {
        const d = c[3 + a] - c[a];
        if (d < 1e-6) continue;
        const s = (K * 0.9999) / d;
        cn.fill(0);
        for (let q = 0; q < K; q++) cb.set(VACIA, q * 6);
        for (let i = i0; i < i1; i++) { const t = I[i], q = ((C[t * 3 + a] - c[a]) * s) | 0; cn[q]++; mete(cb, q * 6, t); }
        let u = [...VACIA], s1 = 0;
        const une = (q) => { for (let e = 0; e < 3; e++) { u[e] = Math.min(u[e], cb[q * 6 + e]); u[3 + e] = Math.max(u[3 + e], cb[q * 6 + 3 + e]); } s1 += cn[q]; };
        for (let q = K - 1; q > 0; q--) { une(q); der[q] = area(u) * s1; }
        u = [...VACIA]; s1 = 0;
        for (let q = 0; q < K - 1; q++) { une(q); const v = area(u) * s1 + der[q + 1]; if (s1 && s1 < m && v < mejor) { mejor = v; eje = a; corte = c[a] + (q + 1) / s; } }
      }
      let mid = -1;
      if (eje >= 0 && (mejor < area(b) * m * 0.98 || m > 12)) {
        let i = i0, j = i1 - 1;
        while (i <= j) if (C[I[i] * 3 + eje] < corte) i++; else { const t = I[i]; I[i] = I[j]; I[j--] = t; }
        mid = i;
      }
      if ((mid <= i0 || mid >= i1)) mid = m > 12 ? (i0 + i1) >> 1 : -1;
      if (mid < 0) { NI[o + 6] = i0; NI[o + 7] = m; } else { NI[o + 6] = nn; NI[o + 7] = 0; pila.push([nn, i0, mid], [nn + 1, mid, i1]); nn += 2; }
    }
    const T = new Float32Array(n * 9); // en el orden de las hojas: esquina y dos lados
    for (let i = 0; i < n; i++) for (let a = 0; a < 3; a++) { const p = I[i] * 9, o = i * 9; T[o + a] = P[p + a]; T[o + 3 + a] = P[p + 3 + a] - P[p + a]; T[o + 6 + a] = P[p + 6 + a] - P[p + a]; }
    Object.assign(this, { N, NI, T, I, t: 0, pila: new Int32Array(128), ult: 0 });
  }

  _tri(i, ox, oy, oz, dx, dy, dz, tmax, dos) {
    const T = this.T, o = i * 9, ax = T[o + 3], ay = T[o + 4], az = T[o + 5], bx = T[o + 6], by = T[o + 7], bz = T[o + 8];
    const px = dy * bz - dz * by, py = dz * bx - dx * bz, pz = dx * by - dy * bx, det = ax * px + ay * py + az * pz;
    if (dos ? det > -1e-12 && det < 1e-12 : det < 1e-12) return -1;
    const inv = 1 / det, sx = ox - T[o], sy = oy - T[o + 1], sz = oz - T[o + 2], u = (sx * px + sy * py + sz * pz) * inv;
    if (u < 0 || u > 1) return -1;
    const qx = sy * az - sz * ay, qy = sz * ax - sx * az, qz = sx * ay - sy * ax, v = (dx * qx + dy * qy + dz * qz) * inv;
    if (v < 0 || u + v > 1) return -1;
    const t = (bx * qx + by * qy + bz * qz) * inv;
    return t > 1e-5 && t < tmax ? t : -1;
  }

  /** Primer choque: número de triángulo (y this.t, la distancia) o −1. dos: por las dos caras. algo: vale cualquiera, no solo el primero. */
  tira(ox, oy, oz, dx, dy, dz, tmax = 1e9, dos = false, algo = false) {
    const { N, NI, pila } = this, ix = 1 / (dx || 1e-12), iy = 1 / (dy || 1e-12), iz = 1 / (dz || 1e-12);
    let mejor = -1, t = tmax, s = 0, k = 0;
    if (algo) { const q = this._tri(this.ult, ox, oy, oz, dx, dy, dz, t, dos); if (q >= 0) { this.t = q; return this.I[this.ult]; } }
    const entra = (o) => {
      let a = (N[o] - ox) * ix, b = (N[o + 3] - ox) * ix, lo = Math.min(a, b), hi = Math.max(a, b);
      a = (N[o + 1] - oy) * iy; b = (N[o + 4] - oy) * iy; lo = Math.max(lo, Math.min(a, b)); hi = Math.min(hi, Math.max(a, b));
      a = (N[o + 2] - oz) * iz; b = (N[o + 5] - oz) * iz; lo = Math.max(lo, Math.min(a, b)); hi = Math.min(hi, Math.max(a, b));
      return hi >= lo && hi > 0 && lo < t ? Math.max(lo, 0) : -1;
    };
    for (;;) {
      const o = k * 8, m = NI[o + 7], h = NI[o + 6];
      if (m) {
        for (let i = h; i < h + m; i++) {
          const q = this._tri(i, ox, oy, oz, dx, dy, dz, t, dos);
          if (q < 0) continue;
          t = q; mejor = i;
          if (algo) { this.ult = i; this.t = t; return this.I[i]; }
        }
      } else {
        const a = entra(h * 8), b = entra(h * 8 + 8);
        if (a >= 0 && b >= 0) { pila[s++] = a <= b ? h + 1 : h; k = a <= b ? h : h + 1; continue; }
        if (a >= 0) { k = h; continue; }
        if (b >= 0) { k = h + 1; continue; }
      }
      if (!s) break;
      k = pila[--s];
    }
    if (mejor < 0) return -1;
    this.t = t;
    return this.I[mejor];
  }
}

const azar = (s) => () => { s = (s + 0x6d2b79f5) | 0; let t = Math.imul(s ^ (s >>> 15), 1 | s); t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t; return ((t ^ (t >>> 14)) >>> 0) / 4294967296; };

// ------------------------------------------------------------------ el mapa, montado como en el juego
globalThis.location ??= new URL('http://localhost/');
globalThis.self ??= globalThis;
globalThis.createImageBitmap ??= async () => ({ width: 4, height: 4, close() {} });
const lienzo = () => ({ width: 0, height: 0, style: {}, getContext: () => new Proxy({}, { get: (o, k) => (k in o ? o[k] : () => ({ width: 0, data: new Uint8ClampedArray(4), addColorStop() {} })), set: (o, k, v) => { o[k] = v; return true; } }) });
globalThis.document ??= { createElement: lienzo, createElementNS: lienzo };

async function monta() {
  const { createServer } = await import('vite');
  const vite = await createServer({ root: RAIZ, logLevel: 'error', cacheDir: fs.mkdtempSync(path.join(os.tmpdir(), 'bdb-vis-')), server: { middlewareMode: true, ws: false, hmr: false, watch: null }, optimizeDeps: { noDiscovery: true }, appType: 'custom' });
  const THREE = await vite.ssrLoadModule('three/webgpu');
  const { uniform } = await vite.ssrLoadModule('three/tsl');
  const { GLTFLoader } = await vite.ssrLoadModule('three/addons/loaders/GLTFLoader.js');
  const { MeshoptDecoder } = await vite.ssrLoadModule('three/addons/libs/meshopt_decoder.module.js');
  const { clasifica } = await vite.ssrLoadModule('/src/world/World.js');
  const { loadKitProps } = await vite.ssrLoadModule('/src/world/props.js');
  const { splitMesh } = await vite.ssrLoadModule('/src/world/cells.js');
  const { splitWater } = await vite.ssrLoadModule('/src/world/water.js');
  const { Descarte, firmaPiezas } = await vite.ssrLoadModule('/src/world/Descarte.js');
  const lee = (url) => { const f = url.replace(/^.*?assets\//, ''), m = /^env\/maps\/([\w.-]+)$/.exec(f); return fs.readFileSync(m ? path.join(MAPAS, m[1]) : path.join(RAIZ, 'public/assets', f)); };
  const cargador = new GLTFLoader().setMeshoptDecoder(MeshoptDecoder);
  cargador.register((p) => { p.loadTexture = p.loadTextureImage = async () => new THREE.Texture(); return { name: 'SIN_TEXTURAS' }; });
  const gltf = (url) => { const b = lee(url); return cargador.parseAsync(b.buffer.slice(b.byteOffset, b.byteOffset + b.byteLength), ''); };
  const engine = { assets: { gltf, json: async (url) => JSON.parse(lee(url)), texture: async () => new THREE.Texture() }, collision: { addMesh() {}, addGeometry() {} }, camera: new THREE.PerspectiveCamera() };
  const data = await engine.assets.json(`assets/env/maps/${id}.json`), defs = await engine.assets.json('assets/env/textures/materials.json');
  const root = new THREE.Group(), nivel = (await gltf(`assets/env/maps/${id}.glb`)).scene, mallas = [];
  nivel.traverse((o) => { if (o.isMesh) mallas.push(o); });
  for (const o of mallas) { clasifica(o, defs); o.matrixAutoUpdate = false; o.updateMatrix(); if (o.userData.kin === 'water') splitWater(o, null); }
  root.add(nivel);
  nivel.updateMatrixWorld(true);
  const kit = await loadKitProps(engine, root, data.props || [], { envDiffuse: uniform(1) });

  // unidades de dibujo del nivel, en el orden de World.js, y los triángulos que tapan
  const unidades = mallas.flatMap((m) => (m.userData.mode === 'lm' || m.userData.backdrop ? null : splitMesh(m)) || [m]);
  const U = unidades.map((q) => {
    const ix = q.geometry.index.array, p = q.geometry.attributes.position, n = ix.length / 3, tri = new Float32Array(n * 9), area = new Float32Array(n);
    let suma = 0;
    for (let k = 0; k < n; k++) {
      const v = [0, 1, 2].flatMap((c) => [p.getX(ix[k * 3 + c]), p.getY(ix[k * 3 + c]), p.getZ(ix[k * 3 + c])]);
      tri.set(v, k * 9);
      const ax = v[3] - v[0], ay = v[4] - v[1], az = v[5] - v[2], bx = v[6] - v[0], by = v[7] - v[1], bz = v[8] - v[2];
      area[k] = suma += Math.hypot(ay * bz - az * by, az * bx - ax * bz, ax * by - ay * bx) / 2;
    }
    return { tri, area, n, tapa: !NO_TAPA.test(`${q.userData.kin} ${q.userData.mat}`) };
  });
  const junta = (tapa) => { // un árbol con lo que tapa y otro con lo que se ve al través (cristales, mallas, calcomanías)
    const nt = U.reduce((a, u) => a + (u.tapa === tapa ? u.n : 0), 0), P = new Float32Array(nt * 9), de = new Uint16Array(nt);
    let t = 0;
    U.forEach((u, i) => { if (u.tapa !== tapa) return; P.set(u.tri, t * 9); de.fill(i, t, t + u.n); t += u.n; });
    return { P, de, arbol: nt ? new Arbol(P) : null };
  };
  const { P, de, arbol } = junta(true), claro = junta(false);

  // puntos de cada pieza, repartidos por sus vértices
  const M = new THREE.Matrix4(), v = new THREE.Vector3(), piezas = (data.props || []).map(() => null);
  for (const { sets: [finas], prop } of kit.tandas) prop.forEach((i, k) => {
    if (i < 0) return;
    const pts = [];
    for (const L of finas) { L.getMatrixAt(k, M); const pos = L.geometry.attributes.position, n = Math.max(8, Math.round(120 / finas.length)); for (let c = 0; c < n; c++) pts.push(...v.fromBufferAttribute(pos, Math.floor(((c + 0.5) * pos.count) / n)).applyMatrix4(M).toArray()); }
    piezas[i] = Float32Array.from(pts);
  });
  const D = new Descarte(engine);
  D.ponNivel(unidades);
  return { vite, data, U, arbol, P, de, claro, piezas, resumen: { unidades: unidades.map((m, i) => [m.name, m.geometry.index.count / 3, ...[...D.cajas.subarray(i * 6, i * 6 + 6)].map((x) => +x.toFixed(2))]), piezas: firmaPiezas(data.props || []) } };
}

// ------------------------------------------------------------------ suelo por el que se anda
function columnas({ data, arbol, P }) {
  const z = data.play, nx = Math.round((z.x1 - z.x0) / FINO), nz = Math.round((z.z1 - z.z0) / FINO), memo = new Map();
  const llano = (i) => { const k = i * 9, ax = P[k + 3] - P[k], ay = P[k + 4] - P[k + 1], az = P[k + 5] - P[k + 2], bx = P[k + 6] - P[k], by = P[k + 7] - P[k + 1], bz = P[k + 8] - P[k + 2], n = az * bx - ax * bz; return Math.abs(n) >= 0.5 * Math.hypot(ay * bz - az * by, n, ax * by - ay * bx); };
  const pisos = (ix, iz) => {
    if (ix < 0 || iz < 0 || ix >= nx || iz >= nz) return [];
    const k = ix * 65536 + iz;
    let l = memo.get(k);
    if (l) return l;
    memo.set(k, (l = []));
    const x = z.x0 + (ix + 0.5) * FINO, w = z.z0 + (iz + 0.5) * FINO;
    for (let y = 200, i = 0; i < 20; i++) {
      const h = arbol.tira(x, y, w, 0, -1, 0);
      if (h < 0) break;
      const p = y - arbol.t;
      y = p - 0.02;
      if (!llano(h) || arbol.tira(x, p + 0.05, w, 0, 1, 0, 1.1, true) >= 0) continue;
      if (!l.length || l.at(-1).y - p > 0.5) l.push({ ix, iz, x, z: w, y: p, bajo: l.length > 0, vale: false });
    }
    return l;
  };
  const cola = [], mete = (c) => { if (!c.vale) { c.vale = true; cola.push(c); } };
  for (const { p } of Object.values(data.spawns || {}).flat()) {
    const c = pisos(Math.floor((p[0] - z.x0) / FINO), Math.floor((p[2] - z.z0) / FINO)).sort((u, v) => Math.abs(u.y - p[1]) - Math.abs(v.y - p[1]))[0];
    if (c && Math.abs(c.y - p[1]) < 1.5) mete(c);
  }
  while (cola.length) {
    const c = cola.pop();
    for (const [a, b] of [[1, 0], [-1, 0], [0, 1], [0, -1]]) for (const q of pisos(c.ix + a, c.iz + b)) {
      if (q.vale || q.y - c.y > 1.5 || c.y - q.y > 8) continue; // hasta donde se trepa, y desde donde se salta
      const y = Math.max(c.y, q.y);
      // subir en el sitio, pasar de lado y bajar, sin atravesar nada (debajo del suelo puede haber otro)
      const pasa = (h) => arbol.tira(c.x, c.y + 0.3, c.z, 0, 1, 0, y + h - c.y - 0.3, true) < 0 && arbol.tira(c.x, y + h, c.z, a, 0, b, FINO, true) < 0
        && arbol.tira(q.x, y + h, q.z, 0, -1, 0, y + h - q.y - 0.3, true) < 0;
      if (pasa(1) || pasa(0.7)) mete(q);
    }
  }
  return [...memo.values()].flat().filter((c) => c.vale);
}
/**
 * El terreno lleva a veces otro por debajo, para que no se vean agujeros, y por cualquier rendija se cuela el relleno. Un suelo con otro
 * encima (una casa, un soportal) solo cuenta si llega hasta él la malla de navegación (hornea_nav.mjs), cuando el mapa la trae.
 */
async function conNavegacion({ vite, data }, C) {
  const f = data.nav && path.join(MAPAS, data.nav.file);
  if (!f || !fs.existsSync(f)) return C;
  const { importa } = await vite.ssrLoadModule('/src/ai/nav/construye.js'), { NavMeshQuery } = await import('@recast-navigation/core');
  const q = new NavMeshQuery(await importa(new Uint8Array(zlib.inflateSync(fs.readFileSync(f)))));
  return C.filter((c) => !c.bajo || q.findNearestPoly({ x: c.x, y: c.y, z: c.z }, { halfExtents: { x: 0.8, y: 0.8, z: 0.8 } }).nearestRef);
}
function celdas({ data }, C) {
  const G = new Map(), L = [];
  for (const c of C) { const k = Math.floor((c.x - data.play.x0) / PASO) * 65536 + Math.floor((c.z - data.play.z0) / PASO); if (!G.has(k)) G.set(k, []); G.get(k).push(c); }
  for (const [k, l] of G) {
    l.sort((a, b) => a.y - b.y);
    let q = null;
    for (const c of l) { if (!q || c.y - q.y1 > 1.6) L.push((q = { ix: Math.floor(k / 65536), iz: k % 65536, y0: c.y, y1: c.y, col: [] })); q.y1 = c.y; q.col.push(c); }
  }
  return L;
}
/** Un sitio de los ojos: cerca de una columna, sin atravesar nada. */
function ojo(A, c, rnd, i, margen) {
  const a = rnd() * 6.2832, D = margen * Math.sqrt(rnd()), dx = Math.cos(a), dz = Math.sin(a), y = c.y + 0.95;
  const e = A.tira(c.x, y, c.z, dx, 0, dz, D + 0.12, true) < 0 ? D : Math.max(0, A.t - 0.12), x = c.x + dx * e, z = c.z + dz * e;
  const alto = Math.max(0, A.tira(x, y, z, 0, 1, 0, 2.2, true) < 0 ? 1.95 : A.t - 0.12);
  return [x, y + (i % 3 === 0 ? Math.min(alto, 0.68) : rnd() * Math.min(alto, 1.9)), z];
}

const M = await monta(), L = celdas(M, await conNavegacion(M, columnas(M))), nu = M.U.length, np = M.piezas.length, nb = Math.ceil((nu + np) / 8), { arbol: A } = M;
/** ¿Se llega de O a (x, y, z) sin tropezar? */
const llega = (o, x, y, z, falta) => { const dx = x - o[0], dy = y - o[1], dz = z - o[2], D = Math.hypot(dx, dy, dz); return A.tira(o[0], o[1], o[2], dx / D, dy / D, dz / D, D - falta, false, true) < 0; };

/** Todo lo que toca un rayo hasta el primer sitio que tapa. */
function rayo(o, dx, dy, dz, toca) {
  const h = A.tira(o[0], o[1], o[2], dx, dy, dz), D = h < 0 ? 1e9 : A.t, { arbol: B, de } = M.claro;
  if (h >= 0) toca(M.de[h]);
  if (!B) return;
  for (let t = 0, i = 0; i < 24; i++) {
    const q = B.tira(o[0] + dx * t, o[1] + dy * t, o[2] + dz * t, dx, dy, dz, D - t, true);
    if (q < 0) break;
    toca(de[q]);
    t += B.t + 1e-3;
  }
}

const ALTERNA = args.includes('--alterna'), PARES = new Set(L.filter((c) => !((c.ix + c.iz) & 1)).flatMap((c) => [-1, 0, 1].map((d) => `${c.ix},${c.iz},${Math.round(c.y0) + d}`)));
const LEJOS = Float32Array.from(M.data.props || [], (p) => (/^mp_hierba_/.test(p.id) ? 40 + 6 : Infinity)); // PARED_CULL de props.js, y seis metros de holgura
function mira(k) {
  const c = L[k], rnd = azar(k * 7919 + 13), S = new Uint8Array(nb), O = Array.from({ length: OJOS }, (_, i) => ojo(A, c.col[i % c.col.length], rnd, i, 0.95));
  const pon = (i) => { S[i >> 3] |= 1 << (i & 7); }, puesto = (i) => (S[i >> 3] >> (i & 7)) & 1;
  for (let i = 0; i < ESFERA; i++) {
    const y = 2 * ((i + rnd()) / ESFERA) - 1, a = i * 2.399963 + rnd(), r = Math.sqrt(1 - y * y), o = O[i % OJOS];
    rayo(o, r * Math.cos(a), y, r * Math.sin(a), pon);
  }
  for (let u = 0; u < nu; u++) {
    const { area, tri, n } = M.U[u];
    for (let i = 0; i < UNIDAD && !puesto(u); i++) { // un punto al azar de la malla, repartidos por superficie
      const q = rnd() * area[n - 1];
      let a = 0, b = n - 1;
      while (a < b) { const m = (a + b) >> 1; if (area[m] < q) a = m + 1; else b = m; }
      const s = Math.sqrt(rnd()), w = rnd(), w0 = 1 - s, w1 = s * (1 - w), w2 = s * w, t = a * 9;
      if (llega(O[i % OJOS], tri[t] * w0 + tri[t + 3] * w1 + tri[t + 6] * w2, tri[t + 1] * w0 + tri[t + 4] * w1 + tri[t + 7] * w2, tri[t + 2] * w0 + tri[t + 5] * w1 + tri[t + 8] * w2, 0.02)) pon(u);
    }
  }
  const { x0, z0 } = M.data.play, cx = x0 + (c.ix + 0.5) * PASO, cz = z0 + (c.iz + 0.5) * PASO, solo = ALTERNA && ((c.ix + c.iz) & 1) && [[1, 0], [-1, 0], [0, 1], [0, -1]].filter(([a, b]) => PARES.has(`${c.ix + a},${c.iz + b},${Math.round(c.y0)}`)).length > 2;
  for (let p = 0; p < np; p++) {
    const t = M.piezas[p];
    if (!t) { pon(nu + p); continue; } // quemadas y demás: siempre
    if (solo) continue; // la mitad de las celdas toma las piezas de las cuatro que la rodean
    if (LEJOS[p] < Infinity && Math.hypot(t[0] - cx, t[2] - cz) > LEJOS[p]) continue; // el juego no la dibuja a esa distancia
    for (let i = 0; i < PIEZA; i++) { const j = ((i * 7) % (t.length / 3)) * 3; if (llega(O[(i * 5 + p) % OJOS], t[j], t[j + 1], t[j + 2], 0.12)) { pon(nu + p); break; } }
  }
  return S;
}

if (!isMainThread) {
  for (let k = workerData.hilo; k < L.length; k += HILOS) parentPort.postMessage([k, mira(k)]);
  await M.vite.close();
  process.exit(0);
}

const vecinas = (() => { const G = new Map(); L.forEach((c, k) => { const q = c.ix * 65536 + c.iz; if (!G.has(q)) G.set(q, []); G.get(q).push(k); }); return (c) => { const r = []; for (let a = -1; a < 2; a++) for (let b = -1; b < 2; b++) for (const q of G.get((c.ix + a) * 65536 + c.iz + b) || []) if (L[q].y0 - c.y1 < 2 && c.y0 - L[q].y1 < 2) r.push(q); return r; }; })();
/** Rayos como los de una pantalla desde sitios al azar: cuántos dan en algo que esa celda da por tapado. */
function comprueba(ve) {
  const rnd = azar(4242), N = 200, R = 100000;
  let n = 0, mal = 0, peor = 0;
  for (let v = 0; v < N; v++) {
    const k = Math.floor(rnd() * L.length), o = ojo(A, L[k].col[Math.floor(rnd() * L[k].col.length)], rnd, 0, 0.6);
    let f = 0;
    for (let i = 0; i < R; i++) {
      const y = 2 * ((i + rnd()) / R) - 1, a = i * 2.399963, r = Math.sqrt(1 - y * y);
      let falta = false;
      rayo(o, r * Math.cos(a), y, r * Math.sin(a), (u) => { if (!ve(k, u)) falta = true; });
      n++;
      if (falta) f++;
    }
    mal += f; peor = Math.max(peor, f);
  }
  return `se escapan ${((mal / n) * 1e6).toFixed(1)} rayos por millón (en el peor de ${N} sitios, ${peor} de ${R}; cada uno son unos 85 puntos de una pantalla de 1080)`;
}

const DESTINO = path.join(SALIDA, `${id}_vistas.bin`);
let codigo = 0;
if (args.includes('--comprueba')) {
  try {
    const z = zlib.inflateSync(fs.readFileSync(path.join(MAPAS, M.data.vistas?.file || `${id}_vistas.bin`))), n = z.readUInt32LE(0), cab = JSON.parse(z.subarray(4, 4 + n)), o = 4 + n;
    if (JSON.stringify([cab.unidades, cab.piezas]) !== JSON.stringify([M.resumen.unidades, M.resumen.piezas]) || cab.celdas !== L.length) throw new Error('están hechas para otra versión del mapa');
    const bits = o + cab.celdas * 10;
    console.log(`${id}: las celdas corresponden al mapa; ${comprueba((k, u) => (z[bits + z.readUInt16LE(o + cab.celdas * 8 + k * 2) * nb + (u >> 3)] >> (u & 7)) & 1)}`);
  } catch (e) { console.log(`${id}: las celdas no valen (${e.message})`); codigo = 1; }
} else {
  const t0 = performance.now(), S = new Array(L.length);
  let hechas = 0;
  console.log(`${id}: ${L.length} celdas, ${nu} mallas, ${np} piezas`);
  await Promise.all(Array.from({ length: HILOS }, (_, hilo) => new Promise((ok, mal) => {
    const w = new Worker(fileURLToPath(import.meta.url), { workerData: { hilo, args } });
    w.on('message', ([k, s]) => { S[k] = s; if (++hechas % 1000 === 0) console.log(`  ${hechas} (${((performance.now() - t0) / 1000).toFixed(0)} s)`); });
    w.on('error', mal);
    w.on('exit', ok);
  })));
  const sitio = new Int16Array(L.length * 2), alto = new Int16Array(L.length * 2), cual = new Uint16Array(L.length), juegos = new Map(), lista = [];
  L.forEach((c, k) => {
    const s = Buffer.alloc(nb);
    for (const q of vecinas(c)) for (let i = 0; i < nb; i++) s[i] |= S[q][i];
    const h = s.toString('latin1');
    if (!juegos.has(h)) { juegos.set(h, lista.length); lista.push(s); }
    sitio.set([c.ix, c.iz], k * 2);
    alto.set([Math.floor(c.y0 * 100), Math.ceil(c.y1 * 100)], k * 2);
    cual[k] = juegos.get(h);
  });
  let cab = JSON.stringify({ version: 1, x0: M.data.play.x0, z0: M.data.play.z0, paso: PASO, celdas: L.length, juegos: lista.length, bytes: nb, ...M.resumen });
  cab += ' '.repeat((4 - (Buffer.byteLength(cab) % 4)) % 4);
  const n = Buffer.alloc(4);
  n.writeUInt32LE(Buffer.byteLength(cab));
  const todo = Buffer.concat([n, Buffer.from(cab), ...[sitio, alto, cual].map((a) => Buffer.from(a.buffer)), ...lista]), z = zlib.deflateSync(todo, { level: 9 });
  const escribe = (f, d) => { fs.writeFileSync(f + '.tmp~', d); fs.renameSync(f + '.tmp~', f); };
  fs.mkdirSync(SALIDA, { recursive: true });
  escribe(DESTINO, z);
  const { vistas: _, ...resto } = M.data; // en el JSON del mapa solo se toca `vistas`, al final
  escribe(path.join(SALIDA, `${id}.json`), JSON.stringify({ ...resto, vistas: { file: `${id}_vistas.bin` } }));
  const ven = L.map((c, k) => { let q = 0; for (let u = 0; u < nu; u++) q += (lista[cual[k]][u >> 3] >> (u & 7)) & 1; return q; }).sort((a, b) => a - b);
  console.log(`  ${((performance.now() - t0) / 1000).toFixed(0)} s; ${lista.length} listas distintas, ${(todo.length / 1024).toFixed(0)} KB, ${(z.length / 1024).toFixed(0)} comprimidos; desde una celda normal se ven ${ven[ven.length >> 1]} mallas de ${nu}`);
  console.log(`  ${comprueba((k, u) => (lista[cual[k]][u >> 3] >> (u & 7)) & 1)}`);
}
await M.vite.close();
process.exit(codigo);
