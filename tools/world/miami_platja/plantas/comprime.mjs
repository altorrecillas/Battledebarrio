// Comprime la geometría de piezas .glb con meshopt, sin tocar materiales, nodos ni texturas.
//   node tools/world/miami_platja/plantas/comprime.mjs <carpeta de salida> <pieza.glb>…
// Posición y UV en coma flotante pasan por el filtro exponencial (15 bits por componente: menos de 0,1 mm en un metro); el resto va exacto.
import fs from 'node:fs';
import path from 'node:path';
import { MeshoptEncoder } from 'meshoptimizer/encoder';
import { MeshoptDecoder } from 'meshoptimizer/decoder';

await Promise.all([MeshoptEncoder.ready, MeshoptDecoder.ready]);
const [salida, ...piezas] = process.argv.slice(2);
if (!piezas.length) { console.error('uso: node comprime.mjs <carpeta de salida> <pieza.glb>…'); process.exit(2); }
const COMP = { SCALAR: 1, VEC2: 2, VEC3: 3, VEC4: 4 }, BYTES = { 5120: 1, 5121: 1, 5122: 2, 5123: 2, 5125: 4, 5126: 4 };
for (const f of piezas) {
  const b = fs.readFileSync(f), n = b.readUInt32LE(12), j = JSON.parse(b.subarray(20, 20 + n)), bin = b.subarray(28 + n);
  if (j.extensionsUsed?.includes('EXT_meshopt_compression')) { fs.copyFileSync(f, path.join(salida, path.basename(f))); continue; }
  const indices = new Set(j.meshes.flatMap((m) => m.primitives.map((p) => p.indices)));
  const vistas = [], trozos = []; let off = 0, sin = 0;
  const pon = (datos, ext, target) => {
    const largo = ext.count * ext.byteStride;
    vistas.push({ buffer: 1, byteOffset: sin, byteLength: largo, target, ...(target === 34962 ? { byteStride: ext.byteStride } : {}), extensions: { EXT_meshopt_compression: { buffer: 0, byteOffset: off, byteLength: datos.length, ...ext } } });
    trozos.push(datos, Buffer.alloc((4 - datos.length % 4) % 4)); off += datos.length + (4 - datos.length % 4) % 4; sin += largo + (4 - largo % 4) % 4;
    return vistas.length - 1;
  };
  j.accessors.forEach((a, i) => {
    const v = j.bufferViews[a.bufferView], e = BYTES[a.componentType] * COMP[a.type], paso = v.byteStride || e, de = (v.byteOffset || 0) + (a.byteOffset || 0), s = (e + 3) & ~3;
    delete a.byteOffset;
    if (indices.has(i)) {
      const I = new Uint32Array(a.count); for (let k = 0; k < a.count; k++) I[k] = e === 4 ? bin.readUInt32LE(de + k * 4) : e === 2 ? bin.readUInt16LE(de + k * 2) : bin[de + k];
      const an = e === 4 ? 4 : 2; a.componentType = an === 4 ? 5125 : 5123;
      a.bufferView = pon(Buffer.from(MeshoptEncoder.encodeGltfBuffer(new Uint8Array(an === 4 ? I.buffer : Uint16Array.from(I).buffer), a.count, an, 'TRIANGLES')), { count: a.count, byteStride: an, mode: 'TRIANGLES' }, 34963);
      return;
    }
    let u = new Uint8Array(a.count * s); for (let k = 0; k < a.count; k++) u.set(bin.subarray(de + k * paso, de + k * paso + e), k * s);
    const flota = a.componentType === 5126, ext = { count: a.count, byteStride: s, mode: 'ATTRIBUTES' };
    if (flota) { u = MeshoptEncoder.encodeFilterExp(new Float32Array(u.buffer), a.count, s, 15); ext.filter = 'EXPONENTIAL'; }
    a.bufferView = pon(Buffer.from(MeshoptEncoder.encodeGltfBuffer(u, a.count, s, 'ATTRIBUTES')), ext, 34962);
  });
  j.bufferViews = vistas; j.buffers = [{ byteLength: off }, { byteLength: sin, extensions: { EXT_meshopt_compression: { fallback: true } } }];
  for (const k of ['extensionsUsed', 'extensionsRequired']) j[k] = [...new Set([...(j[k] || []), 'EXT_meshopt_compression'])];
  let J = Buffer.from(JSON.stringify(j)); J = Buffer.concat([J, Buffer.alloc((4 - J.length % 4) % 4, 32)]);
  const h = Buffer.alloc(20), g = Buffer.alloc(8); h.write('glTF', 0); h.writeUInt32LE(2, 4); h.writeUInt32LE(28 + J.length + off, 8); h.writeUInt32LE(J.length, 12); h.writeUInt32LE(0x4E4F534A, 16); g.writeUInt32LE(off, 0); g.writeUInt32LE(0x004E4942, 4);
  const destino = path.join(salida, path.basename(f)); fs.writeFileSync(destino + '.tmp~', Buffer.concat([h, J, g, ...trozos])); fs.renameSync(destino + '.tmp~', destino);
  console.log(path.basename(f), (b.length / 1024).toFixed(0), '→', (fs.statSync(destino).size / 1024).toFixed(0), 'KB');
}
