// Sitio exacto de las matrículas de cada vehículo del kit, medido sobre su LOD0 → public/assets/env/props/plates.json.
// Con él, src/world/vehicles.js pone una matrícula distinta en cada coche. Repetir tras reconstruir un vehículo:
//   node tools/blender/env/props/_plates.mjs
import fs from 'node:fs';
import { MeshoptDecoder } from '../../../../node_modules/three/examples/jsm/libs/meshopt_decoder.module.js';

const DIR = new URL('../../../../public/assets/env/props/', import.meta.url).pathname;
// altura (y) y desplazamiento lateral de cada placa: los de cars.py (plate_f_z, plate_r_z, plate_r_x)
const src = fs.readFileSync(new URL('./cars.py', import.meta.url), 'utf8');
const man = JSON.parse(fs.readFileSync(DIR + 'props_manifest.json')).props;
const ids = Object.keys(man).filter((i) => /^(car|van)_/.test(i) && !/wreck/.test(i));
await MeshoptDecoder.ready;

function load(id) {
  const f = fs.readFileSync(DIR + id + '.glb');
  const n = f.readUInt32LE(12);
  const j = JSON.parse(f.subarray(20, 20 + n));
  const bin = f.subarray(28 + n);
  const cache = new Map();
  const view = (i) => {
    if (cache.has(i)) return cache.get(i);
    const v = j.bufferViews[i];
    const e = v.extensions?.EXT_meshopt_compression;
    let out;
    if (e) {
      out = new Uint8Array(e.count * e.byteStride);
      MeshoptDecoder.decodeGltfBuffer(out, e.count, e.byteStride, bin.subarray(e.byteOffset || 0, (e.byteOffset || 0) + e.byteLength), e.mode, e.filter);
    } else out = Uint8Array.from(bin.subarray(v.byteOffset || 0, (v.byteOffset || 0) + v.byteLength));
    cache.set(i, out);
    return out;
  };
  const TYPES = { 5121: Uint8Array, 5123: Uint16Array, 5125: Uint32Array, 5126: Float32Array };
  const acc = (i, k) => {
    const a = j.accessors[i];
    const v = j.bufferViews[a.bufferView];
    const T = TYPES[a.componentType];
    const b = view(a.bufferView);
    const st = (v.byteStride || v.extensions?.EXT_meshopt_compression?.byteStride || T.BYTES_PER_ELEMENT * k) / T.BYTES_PER_ELEMENT;
    const all = new T(b.buffer, (a.byteOffset || 0), Math.floor((b.byteLength - (a.byteOffset || 0)) / T.BYTES_PER_ELEMENT));
    const o = new Float64Array(a.count * k);
    for (let q = 0; q < a.count; q++) for (let c = 0; c < k; c++) o[q * k + c] = all[q * st + c];
    return o;
  };
  const node = j.nodes.find((x) => x.name === id + '_LOD0');
  const root = j.nodes.find((x) => x.name === id);
  if (node.rotation || node.scale || root?.rotation || root?.scale) throw new Error(id + ': nodo girado o escalado');
  const t = [0, 1, 2].map((c) => (node.translation?.[c] || 0) + (root?.translation?.[c] || 0));
  const tris = [];
  for (const p of j.meshes[node.mesh].primitives) {
    if (j.accessors[p.attributes.POSITION].componentType !== 5126) throw new Error(id + ': posiciones cuantizadas');
    const pos = acc(p.attributes.POSITION, 3);
    const idx = acc(p.indices, 1);
    for (let k = 0; k < idx.length; k += 3) tris.push([0, 1, 2].map((c) => { const q = idx[k + c] * 3; return [pos[q] + t[0], pos[q + 1] + t[1], pos[q + 2] + t[2]]; }));
  }
  return tris;
}

/** Primer punto de la malla que ve un rayo paralelo a Z desde fuera (s = +1: desde delante). */
function hit(tris, x, y, s) {
  let best = -Infinity;
  for (const [a, b, c] of tris) {
    const d = (b[1] - c[1]) * (a[0] - c[0]) + (c[0] - b[0]) * (a[1] - c[1]);
    if (Math.abs(d) < 1e-12) continue;
    const u = ((b[1] - c[1]) * (x - c[0]) + (c[0] - b[0]) * (y - c[1])) / d;
    const v = ((c[1] - a[1]) * (x - c[0]) + (a[0] - c[0]) * (y - c[1])) / d;
    if (u < 0 || v < 0 || u + v > 1) continue;
    const z = (u * a[2] + v * b[2] + (1 - u - v) * c[2]) * s;
    if (z > best) best = z;
  }
  return best * s;
}

// centro de cada placa en metros [x, y]: cars.py (plate_f_z, plate_r_z, plate_r_x)
const SITIO = {
  car_hatch: [[0, 0.545], [0, 0.765]], car_sedan: [[0, 0.452], [0, 0.808]],
  van_: [[0, 0.47], [0, 0.49]], car_offroad: [[0, 0.585], [-0.40, 0.585]],
};
const out = {};
let mal = 0;
for (const id of ids) {
  const sitio = SITIO[Object.keys(SITIO).find((k) => id.startsWith(k))];
  if (!sitio) { console.log(id, 'sin sitio de placa'); mal++; continue; }
  const tris = load(id);
  out[id] = [1, -1].map((s, n) => {
    const [x, y] = sitio[n];
    const P = [];
    for (const dx of [-0.2, -0.1, 0, 0.1, 0.2]) for (const dy of [-0.04, 0, 0.04]) P.push([dx, dy, hit(tris, x + dx, y + dy, s)]);
    // plano z = z0 + a·dx + b·dy; los puntos son simétricos, así que cada pendiente sale por separado
    const m = (f) => P.reduce((q, p) => q + f(p), 0);
    const z = m((p) => p[2]) / P.length;
    const a = m((p) => p[0] * p[2]) / m((p) => p[0] ** 2);
    const b = m((p) => p[1] * p[2]) / m((p) => p[1] ** 2);
    const err = Math.max(...P.map((p) => Math.abs(p[2] - z - a * p[0] - b * p[1])));
    const ok = err < 0.0015;
    if (!ok) mal++;
    console.log(ok ? 'ok ' : 'MAL', id, s > 0 ? 'delante' : 'detrás', `z ${z.toFixed(4)} giro ${a.toFixed(3)} caída ${b.toFixed(3)} error ${(err * 1000).toFixed(2)} mm`);
    const N = [-a * s, -b * s, s];
    const l = Math.hypot(...N);
    return { p: [x, y, z].map((v) => +v.toFixed(4)), n: N.map((v) => +(v / l).toFixed(4)) };
  });
}
if (mal) { console.error(`${mal} placas sin sitio claro: no se escribe nada`); process.exit(1); }
fs.writeFileSync(DIR + 'plates.json', JSON.stringify({ size: [0.52, 0.112], plates: out }));
console.log('escrito plates.json');
