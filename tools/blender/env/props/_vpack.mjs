// Geometry packer for the vehicle GLBs of the kit (EXT_meshopt_compression, the same extension the map GLB uses;
// the game loader already carries the decoder, see src/core/Assets.js).
//
//   node tools/blender/env/props/_vpack.mjs <in.glb> <out.glb> [--pos 16] [--nrm 12] [--uv 16] [--quiet]
//
// * every mesh primitive is re-ordered for the codec (vertex cache + vertex fetch) and its buffers are encoded:
//   indices as TRIANGLES, attributes as ATTRIBUTES with the EXPONENTIAL filter. The decoded attributes are still
//   float32, so nothing changes for the engine (no KHR_mesh_quantization, no node transform, same materials).
// * the COL mesh is encoded without filter (bit exact).
// * images and every other buffer view are copied untouched (still embedded WebP).
// * the result is decoded again with the reference decoder and compared with the source before it is written.
import fs from 'node:fs';
import { MeshoptEncoder, MeshoptDecoder } from 'meshoptimizer';

const args = process.argv.slice(2);
const opt = { pos: 16, nrm: 12, uv: 16, quiet: false };
const files = [];
for (let i = 0; i < args.length; i++) {
  const a = args[i];
  if (a === '--quiet') opt.quiet = true;
  else if (a.startsWith('--')) opt[a.slice(2)] = Number(args[++i]);
  else files.push(a);
}
if (files.length !== 2) {
  console.error('usage: _vpack.mjs <in.glb> <out.glb> [--pos 16] [--nrm 12] [--uv 16]');
  process.exit(2);
}
const EXT = 'EXT_meshopt_compression';
const COMP = { 5120: 1, 5121: 1, 5122: 2, 5123: 2, 5125: 4, 5126: 4 };
const NUM = { SCALAR: 1, VEC2: 2, VEC3: 3, VEC4: 4, MAT4: 16 };
const pad4 = (n) => (n + 3) & ~3;

await MeshoptEncoder.ready;
await MeshoptDecoder.ready;

// ------------------------------------------------------------------ read
const glb = fs.readFileSync(files[0]);
if (glb.readUInt32LE(0) !== 0x46546c67) throw new Error('not a GLB');
const jlen = glb.readUInt32LE(12);
const json = JSON.parse(glb.subarray(20, 20 + jlen).toString('utf8'));
const boff = 20 + jlen;
const blen = glb.readUInt32LE(boff);
const bin = glb.subarray(boff + 8, boff + 8 + blen);
if ((json.extensionsUsed || []).includes(EXT)) {
  console.log('already packed: ' + files[0]);
  if (files[0] !== files[1]) fs.copyFileSync(files[0], files[1]);
  process.exit(0);
}
if ((json.buffers || []).length !== 1) throw new Error('expected one buffer');

const acc = json.accessors;
const views = json.bufferViews;
const viewUsers = new Map();           // bufferView -> accessor indices
acc.forEach((a, i) => {
  if (a.sparse) throw new Error('sparse accessor');
  if (a.bufferView === undefined) return;
  if (!viewUsers.has(a.bufferView)) viewUsers.set(a.bufferView, []);
  viewUsers.get(a.bufferView).push(i);
});
const accUsers = new Map();            // accessor -> number of primitives using it
const prims = [];
const meshNode = new Map();
(json.nodes || []).forEach((n) => { if (n.mesh !== undefined) meshNode.set(n.mesh, n.name || ''); });
json.meshes.forEach((m, mi) => m.primitives.forEach((p) => {
  if (p.mode !== undefined && p.mode !== 4) throw new Error('only triangle lists');
  if (p.indices === undefined) throw new Error('non-indexed primitive');
  if (p.targets) throw new Error('morph targets');
  const list = [p.indices, ...Object.values(p.attributes)];
  list.forEach((a) => accUsers.set(a, (accUsers.get(a) || 0) + 1));
  prims.push({ p, exact: /^COL$/.test(meshNode.get(mi) || '') || /(^|_)COL$/.test(m.name || '') });
}));

function raw(ai) {                     // tightly packed copy of an accessor
  const a = acc[ai];
  const v = views[a.bufferView];
  const size = COMP[a.componentType] * NUM[a.type];
  const stride = v.byteStride || size;
  const base = (v.byteOffset || 0) + (a.byteOffset || 0);
  const out = new Uint8Array(a.count * size);
  for (let i = 0; i < a.count; i++) out.set(bin.subarray(base + i * stride, base + i * stride + size), i * size);
  return { data: out, size };
}

// ------------------------------------------------------------------ encode
const newViews = [];                   // {json, bytes?} in the new order
const chunks = [];                     // bytes of buffer 0
let off0 = 0, offF = 0;
function put0(bytes) {
  const o = off0;
  chunks.push(bytes);
  const p = pad4(bytes.length) - bytes.length;
  if (p) chunks.push(new Uint8Array(p));
  off0 += pad4(bytes.length);
  return o;
}
function packedView(rawBytes, count, stride, mode, filter, target) {
  const src = filter ? filter(rawBytes) : rawBytes;
  const enc = MeshoptEncoder.encodeGltfBuffer(src, count, stride, mode);
  const dec = new Uint8Array(count * stride);
  MeshoptDecoder.decodeGltfBuffer(dec, count, stride, enc, mode, filter ? 'EXPONENTIAL' : 'NONE');
  const ext = { buffer: 0, byteOffset: put0(enc), byteLength: enc.length, byteStride: stride, count, mode };
  if (filter) ext.filter = 'EXPONENTIAL';
  const v = { buffer: 1, byteOffset: offF, byteLength: count * stride, extensions: { [EXT]: ext } };
  if (mode === 'ATTRIBUTES') v.byteStride = stride;
  if (target !== undefined) v.target = target;
  offF += pad4(count * stride);
  newViews.push(v);
  return { index: newViews.length - 1, dec, packed: enc.length };
}
const expFilter = (bits, stride, mode) => (bytes) => MeshoptEncoder.encodeFilterExp(
  new Float32Array(bytes.buffer, bytes.byteOffset, bytes.length / 4), bytes.length / stride, stride, bits, mode);

const stats = { rawGeo: 0, packedGeo: 0, verts0: 0, verts1: 0, err: {} };
const done = new Set();
const consumed = new Set();            // old buffer views replaced by packed ones
for (const { p, exact } of prims) {
  const ids = [p.indices, ...Object.values(p.attributes)];
  if (ids.some((a) => done.has(a))) {
    if (!ids.every((a) => done.has(a))) throw new Error('accessors shared between different primitives');
    continue;
  }
  if (ids.some((a) => accUsers.get(a) !== 1)) throw new Error('accessor used by several primitives');
  ids.forEach((a) => { done.add(a); consumed.add(acc[a].bufferView); });
  // indices -> uint32
  const ia = acc[p.indices];
  const ir = raw(p.indices);
  const idx = new Uint32Array(ia.count);
  const dv = new DataView(ir.data.buffer);
  for (let i = 0; i < ia.count; i++) idx[i] = ir.size === 4 ? dv.getUint32(i * 4, true) : ir.size === 2 ? dv.getUint16(i * 2, true) : ir.data[i];
  const nv = acc[p.attributes.POSITION].count;
  let remap = null, unique = nv;
  if (!exact) [remap, unique] = MeshoptEncoder.reorderMesh(idx, true, true);
  stats.verts0 += nv; stats.verts1 += unique;
  // attributes
  for (const [sem, ai] of Object.entries(p.attributes)) {
    const a = acc[ai];
    if (a.count !== nv) throw new Error('attribute count mismatch ' + sem);
    const r = raw(ai);
    if (r.size % 4) throw new Error('attribute size not a multiple of 4: ' + sem);
    let data = r.data;
    if (remap) {
      data = new Uint8Array(unique * r.size);
      for (let i = 0; i < nv; i++) if (remap[i] !== 0xffffffff) data.set(r.data.subarray(i * r.size, (i + 1) * r.size), remap[i] * r.size);
    }
    let filter = null;
    if (!exact && a.componentType === 5126) {
      if (sem === 'POSITION') filter = expFilter(opt.pos, r.size, 'SharedComponent');
      else if (sem === 'NORMAL') filter = expFilter(opt.nrm, r.size, 'SharedVector');
      else if (sem.startsWith('TEXCOORD')) filter = expFilter(opt.uv, r.size, 'SharedComponent');
    }
    const out = packedView(data, unique, r.size, 'ATTRIBUTES', filter, 34962);
    stats.rawGeo += nv * r.size; stats.packedGeo += out.packed;
    if (a.componentType === 5126) {
      const f0 = new Float32Array(data.buffer, data.byteOffset, data.length / 4);
      const f1 = new Float32Array(out.dec.buffer, out.dec.byteOffset, out.dec.length / 4);
      let e = 0;
      for (let i = 0; i < f0.length; i++) { const d = Math.abs(f0[i] - f1[i]); if (d > e) e = d; }
      stats.err[sem] = Math.max(stats.err[sem] || 0, e);
      if (sem === 'POSITION') {
        const mn = [Infinity, Infinity, Infinity], mx = [-Infinity, -Infinity, -Infinity];
        for (let i = 0; i < f1.length; i += 3) for (let k = 0; k < 3; k++) { const v = f1[i + k]; if (v < mn[k]) mn[k] = v; if (v > mx[k]) mx[k] = v; }
        a.min = mn; a.max = mx;
      }
    } else if (Buffer.compare(Buffer.from(data), Buffer.from(out.dec)) !== 0) throw new Error('lossless round trip failed: ' + sem);
    a.bufferView = out.index; a.count = unique; delete a.byteOffset;
  }
  // indices
  const isz = unique > 65535 ? 4 : 2;
  const ib = new Uint8Array(idx.length * isz);
  const idv = new DataView(ib.buffer);
  for (let i = 0; i < idx.length; i++) isz === 4 ? idv.setUint32(i * 4, idx[i], true) : idv.setUint16(i * 2, idx[i], true);
  const out = packedView(ib, idx.length, isz, 'TRIANGLES', null, 34963);
  // the index codec may rotate the three indices of a triangle (same winding): compare up to rotation
  const ddv = new DataView(out.dec.buffer, out.dec.byteOffset, out.dec.length);
  const rd = (i) => (isz === 4 ? ddv.getUint32(i * 4, true) : ddv.getUint16(i * 2, true));
  for (let t = 0; t < idx.length; t += 3) {
    const a0 = idx[t], a1 = idx[t + 1], a2 = idx[t + 2], b0 = rd(t), b1 = rd(t + 1), b2 = rd(t + 2);
    if (!((a0 === b0 && a1 === b1 && a2 === b2) || (a0 === b1 && a1 === b2 && a2 === b0) || (a0 === b2 && a1 === b0 && a2 === b1))) {
      throw new Error('index round trip failed');
    }
  }
  stats.rawGeo += ir.data.length; stats.packedGeo += out.packed;
  ia.bufferView = out.index; ia.componentType = isz === 4 ? 5125 : 5123; delete ia.byteOffset;
}

// ------------------------------------------------------------------ everything else (images...) is copied as it is
const mapView = new Map();
views.forEach((v, i) => {
  if (consumed.has(i)) {
    if ((viewUsers.get(i) || []).some((a) => !done.has(a))) throw new Error('buffer view shared with a non-mesh accessor');
    return;
  }
  const bytes = bin.subarray(v.byteOffset || 0, (v.byteOffset || 0) + v.byteLength);
  const nvw = { ...v, buffer: 0, byteOffset: put0(bytes) };
  newViews.push(nvw);
  mapView.set(i, newViews.length - 1);
});
acc.forEach((a, i) => { if (!done.has(i) && a.bufferView !== undefined) a.bufferView = mapView.get(a.bufferView); });
(json.images || []).forEach((im) => { if (im.bufferView !== undefined) im.bufferView = mapView.get(im.bufferView); });
json.bufferViews = newViews;
json.buffers = [{ byteLength: off0 }, { byteLength: offF, extensions: { [EXT]: { fallback: true } } }];
json.extensionsUsed = [...new Set([...(json.extensionsUsed || []), EXT])];
json.extensionsRequired = [...new Set([...(json.extensionsRequired || []), EXT])];

// ------------------------------------------------------------------ write
let jb = Buffer.from(JSON.stringify(json), 'utf8');
if (jb.length % 4) jb = Buffer.concat([jb, Buffer.alloc(4 - (jb.length % 4), 0x20)]);
const body = Buffer.concat(chunks.map((c) => Buffer.from(c.buffer, c.byteOffset, c.length)));
const head = Buffer.alloc(12);
head.writeUInt32LE(0x46546c67, 0); head.writeUInt32LE(2, 4); head.writeUInt32LE(12 + 8 + jb.length + 8 + body.length, 8);
const jh = Buffer.alloc(8); jh.writeUInt32LE(jb.length, 0); jh.writeUInt32LE(0x4e4f534a, 4);
const bh = Buffer.alloc(8); bh.writeUInt32LE(body.length, 0); bh.writeUInt32LE(0x004e4942, 4);
const tmp = files[1] + '.tmp';
fs.writeFileSync(tmp, Buffer.concat([head, jh, jb, bh, body]));
fs.renameSync(tmp, files[1]);
const size1 = fs.statSync(files[1]).size;
if (!opt.quiet) {
  console.log(JSON.stringify({
    file: files[1], before: glb.length, after: size1, geometry_before: stats.rawGeo, geometry_after: stats.packedGeo,
    verts: [stats.verts0, stats.verts1],
    max_error: Object.fromEntries(Object.entries(stats.err).map(([k, v]) => [k, Number(v.toExponential(2))])),
  }));
}
