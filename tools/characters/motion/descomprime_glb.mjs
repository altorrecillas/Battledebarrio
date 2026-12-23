// GLB con EXT_meshopt_compression → GLB plano (stdin → stdout). Lo llama leer.py; usa el decodificador que trae three.js.
import { MeshoptDecoder } from '../../../node_modules/three/examples/jsm/libs/meshopt_decoder.module.js';
const tr = [];
for await (const c of process.stdin) tr.push(c);
const b = Buffer.concat(tr);
await MeshoptDecoder.ready;
const n = b.readUInt32LE(12);
const j = JSON.parse(b.subarray(20, 20 + n).toString());
const bin = new Uint8Array(b.buffer, b.byteOffset + 20 + n + 8, b.readUInt32LE(20 + n));
const out = [];
let off = 0;
for (const v of j.bufferViews) {
  const e = v.extensions?.EXT_meshopt_compression;
  let d;
  if (e) {
    d = new Uint8Array(e.count * e.byteStride);
    MeshoptDecoder.decodeGltfBuffer(d, e.count, e.byteStride, bin.subarray(e.byteOffset || 0, (e.byteOffset || 0) + e.byteLength), e.mode, e.filter);
    delete v.extensions;
  } else d = bin.slice(v.byteOffset || 0, (v.byteOffset || 0) + v.byteLength);
  v.buffer = 0; v.byteOffset = off; v.byteLength = d.length;
  out.push(d);
  off += d.length;
  const p = (4 - (off % 4)) % 4;
  if (p) { out.push(new Uint8Array(p)); off += p; }
}
j.buffers = [{ byteLength: off }];
j.extensionsUsed = []; delete j.extensionsRequired;
let js = Buffer.from(JSON.stringify(j));
if (js.length % 4) js = Buffer.concat([js, Buffer.alloc(4 - (js.length % 4), 32)]);
const h = Buffer.alloc(20);
h.write('glTF', 0); h.writeUInt32LE(2, 4); h.writeUInt32LE(28 + js.length + off, 8); h.writeUInt32LE(js.length, 12); h.write('JSON', 16);
const h2 = Buffer.alloc(8);
h2.writeUInt32LE(off, 0); h2.write('BIN\0', 4);
process.stdout.write(Buffer.concat([h, js, h2, ...out.map((x) => Buffer.from(x.buffer, x.byteOffset, x.length))]));
