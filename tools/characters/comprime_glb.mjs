// Comprime soldado.glb con meshopt SIN pérdida: node tools/characters/comprime_glb.mjs <entrada.glb> <salida.glb>
// Cada bufferView se codifica tal cual, sin filtros ni reordenar nada, y se vuelve a descodificar para comprobar que sale igual byte a byte.
// La malla que lee el juego es la misma; solo pesa menos al descargar (src/core/Assets.js ya lleva el descodificador).
import fs from 'node:fs';
import { MeshoptEncoder, MeshoptDecoder } from 'meshoptimizer';
const [ent, sal] = process.argv.slice(2); await Promise.all([MeshoptEncoder.ready, MeshoptDecoder.ready]);
const b = fs.readFileSync(ent), lj = b.readUInt32LE(12), J = JSON.parse(b.subarray(20, 20 + lj)), bin = b.subarray(28 + lj), EXT = 'EXT_meshopt_compression';
if (J.extensionsUsed?.includes(EXT)) throw new Error('ya está comprimido');
const TAM = { 5120: 1, 5121: 1, 5122: 2, 5123: 2, 5125: 4, 5126: 4 }, NUM = { SCALAR: 1, VEC2: 2, VEC3: 3, VEC4: 4, MAT4: 16 };
const indices = new Set(J.meshes.flatMap((m) => m.primitives.map((p) => J.accessors[p.indices].bufferView))), usos = new Map();
for (const a of J.accessors) usos.set(a.bufferView, [...(usos.get(a.bufferView) || []), a]);
const trozos = []; let largo = 0, virtual = 0, n = 0;
const mete = (u) => { const o = largo; trozos.push(u); largo += u.length; const f = (4 - (largo % 4)) % 4; if (f) { trozos.push(new Uint8Array(f)); largo += f; } return o; };
J.bufferViews.forEach((v, i) => {
  const crudo = new Uint8Array(bin.subarray(v.byteOffset || 0, (v.byteOffset || 0) + v.byteLength)), as = usos.get(i), a = as?.[0], tri = indices.has(i);
  const paso = a && (v.byteStride || TAM[a.componentType] * NUM[a.type]), cuenta = a && Math.floor(v.byteLength / paso);
  const vale = a && cuenta * paso === v.byteLength && (tri ? cuenta % 3 === 0 && (paso === 2 || paso === 4) : paso % 4 === 0 && paso <= 256);
  if (vale) {
    const modo = tri ? 'TRIANGLES' : 'ATTRIBUTES', enc = MeshoptEncoder.encodeGltfBuffer(crudo, cuenta, paso, modo), vuelta = new Uint8Array(crudo.length);
    MeshoptDecoder.decodeGltfBuffer(vuelta, cuenta, paso, enc, modo);
    // el codificador de triángulos puede girar los tres índices de una cara (0,1,2 → 1,2,0): es la misma cara
    const I = (u) => (paso === 2 ? new Uint16Array(u.buffer) : new Uint32Array(u.buffer)), gira = (q, k) => { const t = [q[k], q[k + 1], q[k + 2]], m = t.indexOf(Math.min(...t)); return t.slice(m).concat(t.slice(0, m)).join(); };
    const igual = tri ? (() => { const x = I(crudo), y = I(vuelta); for (let k = 0; k < x.length; k += 3) if (gira(x, k) !== gira(y, k)) return false; return true; })() : Buffer.compare(crudo, vuelta) === 0;
    if (igual && enc.length < crudo.length) {
      const o = mete(enc); n++; v.extensions = { [EXT]: { buffer: 0, byteOffset: o, byteLength: enc.length, byteStride: paso, count: cuenta, mode: modo } };
      v.buffer = 1; v.byteOffset = virtual; virtual += (v.byteLength + 3) & ~3; return;
    }
    if (!igual) console.log('sin comprimir (no vuelve igual):', i);
  }
  v.byteOffset = mete(crudo); v.buffer = 0;
});
J.buffers = [{ byteLength: largo }, { byteLength: virtual, extensions: { [EXT]: { fallback: true } } }];
for (const k of ['extensionsUsed', 'extensionsRequired']) J[k] = [...new Set([...(J[k] || []), EXT])];
let js = Buffer.from(JSON.stringify(J)); js = Buffer.concat([js, Buffer.alloc((4 - (js.length % 4)) % 4, 32)]);
const cab = Buffer.alloc(20), cb = Buffer.alloc(8); cab.writeUInt32LE(0x46546c67, 0); cab.writeUInt32LE(2, 4); cab.writeUInt32LE(28 + js.length + largo, 8); cab.writeUInt32LE(js.length, 12); cab.writeUInt32LE(0x4e4f534a, 16); cb.writeUInt32LE(largo, 0); cb.writeUInt32LE(0x004e4942, 4);
fs.writeFileSync(sal, Buffer.concat([cab, js, cb, ...trozos])); console.log(`${n} de ${J.bufferViews.length} bloques, ${(b.length / 1e6).toFixed(2)} → ${((28 + js.length + largo) / 1e6).toFixed(2)} MB`);
