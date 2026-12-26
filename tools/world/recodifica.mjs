// Recodifica la malla de un mapa para que pese un tercio, sin que se note.
//
//   node tools/world/recodifica.mjs <entrada.glb> <salida.glb> [--defs materials.json]… [--normales 8] [--mide] [--prueba]
//
// Entra el .glb de tools/world/blender/build_map.py y sale otro que el juego lee igual (src/world/malla.js lo deshace al cargar):
//   posiciones   rejilla común a todo el mapa de 2^-12 m (0,24 mm): 16 bits por eje y, en mallas de más de 16 m, unos bits más. Con 1 mm los
//                letreros, que sobresalen medio milímetro de su pared, se hundían en ella
//   normales     octaédricas de 8 bits (error máximo 0,9°); de 12 en lo que refleja nítido (cristal, acero, azulejo…)
//   UV0          enteros de 2^-12 m (0,24 mm); de 2^-15 en atlas y hojas de ventana · UV1 (lightmap) 16 bits
//   color        sRGB de 8 bits con alfa lineal; el de los materiales que brillan y el de `interior` se quedan en 16
//   luz          luminancia en log2 a 64 pasos por diafragma (1 %) y dos cocientes de color de 8 bits
// y encima funde vértices repetidos, ordena los triángulos y comprime con meshopt (el codificador es el de node_modules/meshoptimizer,
// que ya instala three; el descodificador va dentro de three). La malla cambia de vértices y de décimas de milímetro: después hay que
// pasar tools/world/hornea_nav.mjs, o el juego recalcularía la navegación al cargar.
//
//   --defs    fichas de materiales; se puede repetir y las últimas mandan (public/… siempre se lee)
//   --mide    dice cuánto ocupa cada cosa
//   --prueba  vuelve a leer la salida como lo hace el juego y compara vértice a vértice con la entrada
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import { MeshoptEncoder } from 'meshoptimizer/encoder';
import { MeshoptDecoder } from 'meshoptimizer/decoder';

const RAIZ = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..', '..');
const LUZ = { min: -14, pasos: 64, tono: 32 }; // los mismos que en src/world/malla.js
const REJILLA = 2 ** -12;
// COLOR_0 en 16 bits: donde multiplica una emisión fuerte, y en `interior`, que saca de él la semilla del género de la tienda
const EXACTOS = new Set(['emit', 'mp_luz', 'mp_rotulos', 'interior']);
// El alfa de los cristales elige qué se ve detrás (`windowNode`, materials.js): al pasar a 8 bits no puede saltar de un tramo a otro
const VISILLOS = [0.42, 0.53, 0.57, 0.68, 0.79], CRISTALES = new Set(['glass', 'shopglass']);
const tramo = (x) => VISILLOS.filter((v) => x >= v).length;
const alfaVentana = (x) => {
  const q = Math.round(Math.min(1, x) * 255), t = tramo(x);
  return [q, q + 1, q - 1].find((k) => tramo(k / 255) === t) ?? q;
};
const NITIDOS = new Set(['glass', 'shopglass', 'steel', 'glazed', 'varnish', 'water', 'water_jet', 'enamel', 'mp_azulejo', 'mp_terrazo']);

const args = process.argv.slice(2);
const sueltos = [], defsExtra = [];
let bitsN = 8, mide = false, prueba = false;
for (let i = 0; i < args.length; i++) {
  if (args[i] === '--defs') defsExtra.push(args[++i]);
  else if (args[i] === '--normales') bitsN = Number(args[++i]);
  else if (args[i] === '--mide') mide = true;
  else if (args[i] === '--prueba') prueba = true;
  else sueltos.push(args[i]);
}
const [entrada, salida] = sueltos;
if (!entrada || !salida) { console.error('uso: node tools/world/recodifica.mjs <entrada.glb> <salida.glb> [--defs materials.json] [--normales 8] [--mide] [--prueba]'); process.exit(2); }
await Promise.all([MeshoptEncoder.ready, MeshoptDecoder.ready]);
const defs = {};
for (const f of [path.join(RAIZ, 'public/assets/env/textures/materials.json'), ...defsExtra]) Object.assign(defs, JSON.parse(fs.readFileSync(f, 'utf8')));

// ---------------------------------------------------------------- lectura
const TIPOS = { 5120: Int8Array, 5121: Uint8Array, 5122: Int16Array, 5123: Uint16Array, 5125: Uint32Array, 5126: Float32Array };
const NORMA = { 5120: 127, 5121: 255, 5122: 32767, 5123: 65535 };
const COMP = { SCALAR: 1, VEC2: 2, VEC3: 3, VEC4: 4 };

function abre(fichero) {
  const b = fs.readFileSync(fichero);
  if (b.readUInt32LE(0) !== 0x46546c67) throw new Error(`${fichero}: no es un .glb`);
  const lj = b.readUInt32LE(12);
  const json = JSON.parse(b.subarray(20, 20 + lj));
  const bin = b.subarray(20 + lj + 8);
  const vistas = new Map();
  const vista = (i) => {
    if (vistas.has(i)) return vistas.get(i);
    const v = json.bufferViews[i], e = v.extensions?.EXT_meshopt_compression;
    let r;
    if (e) {
      r = new Uint8Array(e.count * e.byteStride);
      MeshoptDecoder.decodeGltfBuffer(r, e.count, e.byteStride, bin.subarray(e.byteOffset || 0, (e.byteOffset || 0) + e.byteLength), e.mode, e.filter);
    } else r = new Uint8Array(bin.subarray(v.byteOffset || 0, (v.byteOffset || 0) + v.byteLength));
    vistas.set(i, r);
    return r;
  };
  /** Valores del accesor, seguidos y ya normalizados. */
  const lee = (i) => {
    const a = json.accessors[i], T = TIPOS[a.componentType], n = COMP[a.type], v = json.bufferViews[a.bufferView];
    const paso = (v.byteStride || v.extensions?.EXT_meshopt_compression?.byteStride || n * T.BYTES_PER_ELEMENT) / T.BYTES_PER_ELEMENT;
    const src = vista(a.bufferView);
    const q = new T(src.buffer, src.byteOffset + (a.byteOffset || 0), (a.count - 1) * paso + n);
    if (a.type === 'SCALAR' && !a.normalized) return Uint32Array.from(q);
    const k = a.normalized ? NORMA[a.componentType] : 1, r = new Float32Array(a.count * n);
    for (let j = 0; j < a.count; j++) for (let c = 0; c < n; c++) r[j * n + c] = a.normalized ? Math.max(q[j * paso + c] / k, -1) : q[j * paso + c];
    return r;
  };
  return { json, lee, bytes: b.length };
}

const { json: J, lee, bytes: antes } = abre(entrada);

// ---------------------------------------------------------------- codificación
const trozos = []; // bytes ya comprimidos
let largo = 0;
const vistasSal = [], accesores = [];
const pesos = {};
const mete = (u8) => { const o = largo; trozos.push(u8); largo += u8.length; const f = (4 - (largo % 4)) % 4; if (f) { trozos.push(new Uint8Array(f)); largo += f; } return o; };
let expandido = 0;
function vistaComprimida(crudo, n, paso, modo, filtro, que) {
  const enc = MeshoptEncoder.encodeGltfBuffer(crudo, n, paso, modo);
  const off = mete(enc);
  (pesos[que] ??= [0, 0])[0] += enc.length; pesos[que][1] += n;
  vistasSal.push({
    buffer: 1, byteOffset: expandido, byteLength: n * paso, ...(modo === 'ATTRIBUTES' ? { byteStride: paso, target: 34962 } : { target: 34963 }),
    extensions: { EXT_meshopt_compression: { buffer: 0, byteOffset: off, byteLength: enc.length, byteStride: paso, count: n, mode: modo, ...(filtro ? { filter: filtro } : {}) } },
  });
  expandido += (n * paso + 3) & ~3;
  return vistasSal.length - 1;
}

/** Atributos de todas las mallas del mapa, juntos por clase: una sola vista para cada una. */
const cestas = {};
function guarda(clase, paso, filtro, u8, acc) {
  const c = (cestas[clase] ??= { paso, filtro, trozos: [], n: 0 });
  accesores.push({ ...acc, _clase: clase, byteOffset: c.n * paso });
  c.trozos.push(u8);
  c.n += u8.length / paso;
  return accesores.length - 1;
}

const bytesDe = (a) => new Uint8Array(a.buffer, a.byteOffset, a.byteLength);
const aSrgb = (c) => { const x = Math.min(1, Math.max(0, c)); return Math.round((x <= 0.0031308 ? x * 12.92 : 1.055 * x ** (1 / 2.4) - 0.055) * 255); };

function oct(n, bits) { // como el filtro octaédrico de meshopt, en [-1, 1]
  const paso = bits > 8 ? 8 : 4, m = n.length / 3, v = new Float32Array(m * 4);
  for (let i = 0; i < m; i++) {
    const l = Math.hypot(n[i * 3], n[i * 3 + 1], n[i * 3 + 2]) || 1;
    v[i * 4] = n[i * 3] / l; v[i * 4 + 1] = n[i * 3 + 1] / l; v[i * 4 + 2] = l === 1 && !n[i * 3] && !n[i * 3 + 1] && !n[i * 3 + 2] ? 1 : n[i * 3 + 2] / l; v[i * 4 + 3] = 1;
  }
  return { paso, u8: MeshoptEncoder.encodeFilterOct(v, m, paso, bits) };
}

const mallas = [], comprobar = [];
let v0 = 0, v1 = 0, t0 = 0, t1 = 0;
for (const nodo of J.nodes) {
  if (nodo.mesh === undefined) throw new Error(`nodo sin malla: ${nodo.name}`);
  if (nodo.matrix || nodo.translation || nodo.rotation || nodo.scale || nodo.children) throw new Error(`${nodo.name}: las mallas del nivel van en coordenadas del mapa, sin transformación`);
  const malla = J.meshes[nodo.mesh];
  if (malla.primitives.length !== 1) throw new Error(`${nodo.name}: se esperaba una sola primitiva`);
  const prim = malla.primitives[0], A = prim.attributes;
  const extras = { ...malla.extras, ...nodo.extras };
  const nombreMat = J.materials[prim.material].name;
  const mat = nombreMat.split('.')[0], kin = defs[mat]?.like || mat;
  const P = lee(A.POSITION), N = lee(A.NORMAL), U = A.TEXCOORD_0 !== undefined ? lee(A.TEXCOORD_0) : null, U1 = A.TEXCOORD_1 !== undefined ? lee(A.TEXCOORD_1) : null;
  const C = A.COLOR_0 !== undefined ? lee(A.COLOR_0) : null, L = A._LIGHT !== undefined ? lee(A._LIGHT) : null;
  const conocidos = new Set(['POSITION', 'NORMAL', 'TEXCOORD_0', 'TEXCOORD_1', 'COLOR_0', '_LIGHT']);
  for (const k of Object.keys(A)) if (!conocidos.has(k)) throw new Error(`${nodo.name}: atributo sin prever ${k}`);
  const n = P.length / 3;
  let I = prim.indices !== undefined ? lee(prim.indices) : Uint32Array.from({ length: n }, (_, i) => i);
  v0 += n; t0 += I.length / 3;

  // --- posiciones en la rejilla del mapa
  const lo = [Infinity, Infinity, Infinity], hi = [-Infinity, -Infinity, -Infinity];
  for (let i = 0; i < P.length; i++) { const c = i % 3; if (P[i] < lo[c]) lo[c] = P[i]; if (P[i] > hi[c]) hi[c] = P[i]; }
  let e = REJILLA;
  const base = () => lo.map((v) => Math.floor(v / e));
  let o = base();
  let max = Math.max(...hi.map((v, c) => Math.round(v / e) - o[c]));
  while (max > 65535 * 32) { e *= 2; o = base(); max = Math.max(...hi.map((v, c) => Math.round(v / e) - o[c])); }
  const fino = Math.max(0, Math.ceil(Math.log2((max + 1) / 65536)));
  const pos = new Uint16Array(n * 4), fin = fino ? new Uint16Array(n * 2) : null;
  for (let i = 0; i < n; i++) {
    let w = 0;
    for (let c = 0; c < 3; c++) {
      const v = Math.round(P[i * 3 + c] / e) - o[c];
      pos[i * 4 + c] = v >> fino;
      w |= (v & ((1 << fino) - 1)) << (fino * c);
    }
    if (fin) fin[i * 2] = w;
  }
  const s = e * 2 ** fino;

  // --- resto de atributos: [clase, bytes por vértice, filtro, datos, accesor, nombre]
  const cols = [['pos', 8, null, bytesDe(pos), { componentType: 5123, type: 'VEC3' }, 'POSITION']];
  if (fin) cols.push(['fino', 4, null, bytesDe(fin), { componentType: 5123, type: 'SCALAR' }, '_FINO']);
  const bn = NITIDOS.has(kin) || NITIDOS.has(mat) ? Math.max(12, bitsN) : bitsN;
  const no = oct(N, bn);
  cols.push([bn > 8 ? 'normal16' : 'normal', no.paso, 'OCTAHEDRAL', no.u8, { componentType: bn > 8 ? 5122 : 5120, normalized: true, type: 'VEC3' }, 'NORMAL']);
  const recod = { fino };
  if (U) {
    const l = [Infinity, Infinity], h = [-Infinity, -Infinity];
    for (let i = 0; i < U.length; i++) { const c = i & 1; if (U[i] < l[c]) l[c] = U[i]; if (U[i] > h[c]) h[c] = U[i]; }
    let p = Math.max(h[0] - l[0], h[1] - l[1]) <= 8 ? 2 ** -15 : 2 ** -12;
    const or = l.map((v) => Math.floor(v / p));
    const q = new Uint16Array(n * 4);
    for (let i = 0; i < n; i++) for (let c = 0; c < 2; c++) { const v = Math.round(U[i * 2 + c] / p) - or[c]; q[i * 4 + c] = v & 65535; q[i * 4 + c + 2] = Math.floor(v / 65536); }
    recod.uv0 = { paso: p, origen: or.map((v) => v * p) };
    cols.push(['uv0', 8, null, bytesDe(q), { componentType: 5123, type: 'VEC4' }, '_UV0']);
  }
  if (U1) {
    const q = new Uint16Array(n * 2);
    for (let i = 0; i < U1.length; i++) q[i] = Math.round(Math.min(1, Math.max(0, U1[i])) * 65535);
    cols.push(['uv1', 4, null, bytesDe(q), { componentType: 5123, normalized: true, type: 'VEC2' }, 'TEXCOORD_1']);
  }
  if (C) {
    if (C.length !== n * 4) throw new Error(`${nodo.name}: COLOR_0 sin alfa`);
    if (EXACTOS.has(kin) || EXACTOS.has(mat)) {
      cols.push(['color16', 8, null, bytesDe(Uint16Array.from(C, (x) => Math.round(Math.min(1, x) * 65535))), { componentType: 5123, normalized: true, type: 'VEC4' }, 'COLOR_0']);
    } else {
      const alfa = CRISTALES.has(kin) || CRISTALES.has(mat) ? alfaVentana : (x) => Math.round(Math.min(1, x) * 255);
      cols.push(['color', 4, null, Uint8Array.from(C, (x, i) => (i % 4 === 3 ? alfa(x) : aSrgb(x))), { componentType: 5121, type: 'VEC4' }, '_COL']);
    }
  }
  if (L) {
    const q = new Uint8Array(n * 4);
    const tono = (a, g) => Math.min(255, Math.max(0, Math.round(Math.log2(a / g) * LUZ.tono) + 128));
    for (let i = 0; i < n; i++) {
      const [r, g, b] = [L[i * 3], L[i * 3 + 1], L[i * 3 + 2]].map((x) => Math.max(x, 0));
      const y = 0.2126 * r + 0.7152 * g + 0.0722 * b;
      const cy = y > 0 ? Math.min(65535, Math.max(0, Math.round((Math.log2(y) - LUZ.min) * LUZ.pasos))) : 0;
      if (!cy) { q[i * 4 + 2] = q[i * 4 + 3] = 128; continue; }
      const m = y * 1e-3; // un canal casi nulo no dispara el cociente
      q[i * 4] = cy & 255; q[i * 4 + 1] = cy >> 8;
      q[i * 4 + 2] = tono(Math.max(r, m), Math.max(g, m)); q[i * 4 + 3] = tono(Math.max(b, m), Math.max(g, m));
    }
    cols.push(['luz', 4, null, q, { componentType: 5121, type: 'VEC4' }, '_LUZ']);
  }

  // --- vértices iguales tras el redondeo, triángulos que se han quedado en nada y orden de dibujo
  const paso = cols.reduce((a, c) => a + c[1], 0), fila = new Uint8Array(n * paso);
  { let off = 0; for (const [, p, , d] of cols) { for (let i = 0; i < n; i++) for (let k = 0; k < p; k++) fila[i * paso + off + k] = d[i * p + k]; off += p; } }
  const fila32 = new Uint32Array(fila.buffer), w32 = paso / 4;
  const cab = new Int32Array(1 << Math.ceil(Math.log2(n * 2 + 2))).fill(-1), sig = new Int32Array(n), rep = new Uint32Array(n);
  for (let i = 0; i < n; i++) {
    let h = 2166136261;
    for (let k = 0; k < w32; k++) { h = Math.imul(h ^ fila32[i * w32 + k], 16777619); h ^= h >>> 15; }
    h &= cab.length - 1;
    let j = cab[h];
    busca: for (; j >= 0; j = sig[j]) { for (let k = 0; k < w32; k++) if (fila32[i * w32 + k] !== fila32[j * w32 + k]) continue busca; break; }
    if (j < 0) { sig[i] = cab[h]; cab[h] = i; rep[i] = i; } else rep[i] = j;
  }
  const clavePos = (i) => `${pos[i * 4]},${pos[i * 4 + 1]},${pos[i * 4 + 2]},${fin ? fin[i * 2] : 0}`;
  const vivos = [];
  for (let k = 0; k < I.length; k += 3) {
    const [a, b, c] = [rep[I[k]], rep[I[k + 1]], rep[I[k + 2]]];
    if (a === b || b === c || a === c) continue;
    const [ka, kb, kc] = [clavePos(a), clavePos(b), clavePos(c)];
    if (ka === kb || kb === kc || ka === kc) continue;
    vivos.push(a, b, c);
  }
  I = Uint32Array.from(vivos);
  const [mapa, unicos] = MeshoptEncoder.reorderMesh(I, true, true); // cambia I en el sitio; mapa: viejo → nuevo
  v1 += unicos; t1 += I.length / 3;
  const attr = {};
  let mn = null, mx = null;
  for (const [clase, p, filtro, d, acc, nombre] of cols) {
    const r = new Uint8Array(unicos * p);
    for (let i = 0; i < n; i++) { const j = mapa[i]; if (j !== 0xffffffff) for (let k = 0; k < p; k++) r[j * p + k] = d[i * p + k]; }
    const extra = {};
    if (nombre === 'POSITION') {
      const q = new Uint16Array(r.buffer);
      mn = [65535, 65535, 65535]; mx = [0, 0, 0];
      for (let i = 0; i < unicos; i++) for (let c = 0; c < 3; c++) { mn[c] = Math.min(mn[c], q[i * 4 + c]); mx[c] = Math.max(mx[c], q[i * 4 + c]); }
      Object.assign(extra, { min: mn, max: mx });
    }
    attr[nombre] = guarda(clase, p, filtro, r, { ...acc, count: unicos, ...extra });
  }
  const corto = unicos < 65535, ind = corto ? Uint16Array.from(I) : I;
  const vi = vistaComprimida(bytesDe(ind), ind.length, corto ? 2 : 4, 'TRIANGLES', null, 'índices');
  accesores.push({ bufferView: vi, componentType: corto ? 5123 : 5125, count: ind.length, type: 'SCALAR' });
  mallas.push({ name: nodo.name, scale: [s, s, s], translation: o.map((v) => v * e), mesh: { primitives: [{ attributes: attr, indices: accesores.length - 1, material: prim.material }], extras: { ...extras, recod } } });
  if (prueba) comprobar.push({ P, N, U, U1, C, L, mapa, e, nombre: nodo.name });
}
for (const [clase, c] of Object.entries(cestas)) {
  const u8 = new Uint8Array(c.n * c.paso);
  let k = 0;
  for (const t of c.trozos) { u8.set(t, k); k += t.length; }
  c.vista = vistaComprimida(u8, c.n, c.paso, 'ATTRIBUTES', c.filtro, clase);
}
for (const a of accesores) if (a._clase) { a.bufferView = cestas[a._clase].vista; delete a._clase; if (!a.byteOffset) delete a.byteOffset; }

const sal = {
  asset: { version: '2.0', generator: 'recodifica.mjs' },
  extensionsUsed: ['EXT_meshopt_compression', 'KHR_mesh_quantization'],
  extensionsRequired: ['EXT_meshopt_compression', 'KHR_mesh_quantization'],
  scene: 0,
  scenes: [{ nodes: mallas.map((_, i) => i) }],
  nodes: mallas.map(({ mesh, ...m }, i) => ({ ...m, mesh: i })),
  meshes: mallas.map((m) => m.mesh),
  materials: J.materials.map((m) => ({ name: m.name, ...(m.doubleSided ? { doubleSided: true } : {}) })),
  accessors: accesores,
  bufferViews: vistasSal,
  buffers: [{ byteLength: largo }, { byteLength: expandido, extensions: { EXT_meshopt_compression: { fallback: true } } }],
};
let txt = Buffer.from(JSON.stringify(sal));
txt = Buffer.concat([txt, Buffer.alloc((4 - (txt.length % 4)) % 4, 32)]);
const cab = Buffer.alloc(20), cabB = Buffer.alloc(8);
cab.writeUInt32LE(0x46546c67, 0); cab.writeUInt32LE(2, 4); cab.writeUInt32LE(28 + txt.length + largo, 8); cab.writeUInt32LE(txt.length, 12); cab.writeUInt32LE(0x4e4f534a, 16);
cabB.writeUInt32LE(largo, 0); cabB.writeUInt32LE(0x004e4942, 4);
fs.mkdirSync(path.dirname(path.resolve(salida)), { recursive: true });
fs.writeFileSync(salida + '.tmp~', Buffer.concat([cab, txt, cabB, ...trozos]));
fs.renameSync(salida + '.tmp~', salida);
const total = fs.statSync(salida).size;
const MB = (x) => (x / 1e6).toFixed(2);
console.log(`${path.basename(entrada)}: ${MB(antes)} → ${MB(total)} MB (${((total / antes) * 100).toFixed(0)} %) · ${v0} → ${v1} vértices · ${t0} → ${t1} triángulos · ${(total / t1).toFixed(1)} bytes por triángulo`);
if (mide) for (const [k, [b, n]] of Object.entries(pesos).sort((a, b) => b[1][0] - a[1][0])) console.log(`  ${k.padEnd(9)} ${MB(b).padStart(6)} MB  ${((b * 8) / n).toFixed(1)} bits por ${k === 'índices' ? 'índice' : 'vértice'}`);
if (mide) console.log(`  JSON      ${MB(txt.length).padStart(6)} MB`);

// ---------------------------------------------------------------- comprobación
if (prueba) {
  globalThis.self ??= globalThis;
  globalThis.location ??= new URL('http://localhost/');
  const { GLTFLoader } = await import('three/addons/loaders/GLTFLoader.js');
  const { restaura } = await import('../../src/world/malla.js');
  const b = fs.readFileSync(salida);
  const g = await new GLTFLoader().setMeshoptDecoder(MeshoptDecoder).parseAsync(b.buffer.slice(b.byteOffset, b.byteOffset + b.byteLength), '');
  const nuevas = [];
  g.scene.traverse((o) => { if (o.isMesh) nuevas.push(o); });
  const peor = { pos: 0, normal: 0, uv0: 0, uv1: 0, color: 0, alfa: 0, luz: 0 }, media = { normal: [0, 0], luz: [0, 0] };
  nuevas.forEach((o, m) => {
    if (!restaura(o)) throw new Error('sin recodificar: ' + o.name);
    const c = comprobar[m], a = o.geometry.attributes, G = (at, i, k) => at.getComponent(i, k);
    for (let i = 0; i < c.mapa.length; i++) {
      const j = c.mapa[i];
      if (j === 0xffffffff) continue;
      for (let k = 0; k < 3; k++) peor.pos = Math.max(peor.pos, Math.abs(G(a.position, j, k) - c.P[i * 3 + k]) / c.e * REJILLA);
      const l = Math.hypot(...c.N.subarray(i * 3, i * 3 + 3)) || 1, q = [0, 1, 2].map((k) => G(a.normal, j, k)), lq = Math.hypot(...q);
      const an = (Math.acos(Math.min(1, (q[0] * c.N[i * 3] + q[1] * c.N[i * 3 + 1] + q[2] * c.N[i * 3 + 2]) / l / lq)) * 180) / Math.PI;
      peor.normal = Math.max(peor.normal, an); media.normal[0] += an; media.normal[1]++;
      if (c.U) for (let k = 0; k < 2; k++) peor.uv0 = Math.max(peor.uv0, Math.abs(G(a.uv, j, k) - c.U[i * 2 + k]));
      if (c.U1) for (let k = 0; k < 2; k++) peor.uv1 = Math.max(peor.uv1, Math.abs(G(a.uv1, j, k) - c.U1[i * 2 + k]));
      if (c.C) { for (let k = 0; k < 3; k++) peor.color = Math.max(peor.color, Math.abs(Math.cbrt(G(a.color, j, k)) - Math.cbrt(c.C[i * 4 + k]))); peor.alfa = Math.max(peor.alfa, Math.abs(G(a.color, j, 3) - c.C[i * 4 + 3])); }
      if (c.L) { const y = (f) => 0.2126 * f(0) + 0.7152 * f(1) + 0.0722 * f(2), y1 = y((k) => G(a._light, j, k)), y2 = y((k) => c.L[i * 3 + k]); if (y2 > 1e-3) { const d = Math.abs(y1 / y2 - 1); peor.luz = Math.max(peor.luz, d); media.luz[0] += d; media.luz[1]++; } }
    }
  });
  console.log(`  peor error: posición ${(peor.pos * 1000).toFixed(2)} mm (sin contar el horizonte), normal ${peor.normal.toFixed(2)}° (media ${(media.normal[0] / media.normal[1]).toFixed(2)}°), UV0 ${(peor.uv0 * 1000).toFixed(2)} mm, UV1 ${(peor.uv1 * 4096).toFixed(3)} texeles de 4096, color ${(peor.color * 100).toFixed(2)} % (claridad), alfa ${peor.alfa.toFixed(4)}, luz ${(peor.luz * 100).toFixed(2)} % (media ${((media.luz[0] / Math.max(1, media.luz[1])) * 100).toFixed(2)} %)`);
}
