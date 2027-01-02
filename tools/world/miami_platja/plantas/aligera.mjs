// node tools/world/miami_platja/plantas/aligera.mjs <receta.json o -> <carpeta de salida> <pieza.glb>…
// Suelda vértices iguales, ordena triángulos y vértices para que compriman, simplifica las mallas que diga la receta ({"malla": {error: metros, [min: parte]}}) y comprime con meshopt.
// Vale para piezas con o sin comprimir. No toca nodos, materiales, texturas ni extras. Error de posición ≤ 0,5 mm; lo que ya venga comprimido con filtros puede no bajar: compara antes de cambiarlo.
import fs from 'node:fs'; import path from 'node:path';
const R = new URL('../../../../node_modules/meshoptimizer/', import.meta.url).href;
const { MeshoptEncoder } = await import(R + 'meshopt_encoder.js'), { MeshoptDecoder } = await import(R + 'meshopt_decoder.mjs'), { MeshoptSimplifier } = await import(R + 'meshopt_simplifier.js');
await Promise.all([MeshoptEncoder.ready, MeshoptDecoder.ready, MeshoptSimplifier.ready]);
MeshoptSimplifier.useExperimentalFeatures = true;
const [fr, salida, ...piezas] = process.argv.slice(2), receta = fr === '-' ? {} : JSON.parse(fs.readFileSync(fr, 'utf8'));
const COMP = { SCALAR: 1, VEC2: 2, VEC3: 3, VEC4: 4 }, BYTES = { 5120: 1, 5121: 1, 5122: 2, 5123: 2, 5125: 4, 5126: 4 };
const TIPO = { 5120: Int8Array, 5121: Uint8Array, 5122: Int16Array, 5123: Uint16Array, 5125: Uint32Array, 5126: Float32Array }, NOR = { 5120: 127, 5121: 255, 5122: 32767, 5123: 65535 };
for (const f of piezas) {
  const b = fs.readFileSync(f), n = b.readUInt32LE(12), j = JSON.parse(b.subarray(20, 20 + n)), bin = b.subarray(28 + n), cache = new Map();
  const vista = (i) => { if (cache.has(i)) return cache.get(i); const v = j.bufferViews[i], e = v.extensions?.EXT_meshopt_compression; let r;
    if (e) { r = new Uint8Array(e.count * e.byteStride); MeshoptDecoder.decodeGltfBuffer(r, e.count, e.byteStride, bin.subarray(e.byteOffset || 0, (e.byteOffset || 0) + e.byteLength), e.mode, e.filter); } else r = new Uint8Array(bin.subarray(v.byteOffset || 0, (v.byteOffset || 0) + v.byteLength)); cache.set(i, r); return r; };
  const crudo = (i) => { const a = j.accessors[i], v = j.bufferViews[a.bufferView], e = BYTES[a.componentType] * COMP[a.type], p = v.byteStride || v.extensions?.EXT_meshopt_compression?.byteStride || e, s = vista(a.bufferView), o = new Uint8Array(a.count * e); for (let k = 0; k < a.count; k++) o.set(s.subarray((a.byteOffset || 0) + k * p, (a.byteOffset || 0) + k * p + e), k * e); return { o, e }; };
  const vistas = [], trozos = [], acc = []; let off = 0, sin = 0; const info = [];
  const pon = (datos, ext, target) => { const largo = ext.count * ext.byteStride;
    vistas.push({ buffer: 1, byteOffset: sin, byteLength: largo, target, ...(target === 34962 ? { byteStride: ext.byteStride } : {}), extensions: { EXT_meshopt_compression: { buffer: 0, byteOffset: off, byteLength: datos.length, ...ext } } });
    const re = (4 - datos.length % 4) % 4; trozos.push(datos, Buffer.alloc(re)); off += datos.length + re; sin += largo + (4 - largo % 4) % 4; return vistas.length - 1; };
  for (const im of j.images || []) if (im.bufferView !== undefined) { const v = j.bufferViews[im.bufferView]; im._d = Buffer.from(bin.subarray(v.byteOffset || 0, (v.byteOffset || 0) + v.byteLength)); }
  const hechos = new Map();
  for (const m of j.meshes) for (const p of m.primitives) {
    const clave = JSON.stringify([p.attributes, p.indices]); if (hechos.has(clave)) { Object.assign(p, hechos.get(clave)); continue; }
    const ks = Object.keys(p.attributes), A = ks.map((k) => ({ k, a: j.accessors[p.attributes[k]], ...crudo(p.attributes[k]) })), nv = A[0].a.count;
    let I; if (p.indices !== undefined) { const q = crudo(p.indices), T = TIPO[j.accessors[p.indices].componentType]; I = Uint32Array.from(new T(q.o.buffer)); } else I = Uint32Array.from({ length: nv }, (_, i) => i);
    // soldar lo idéntico
    const H = new Map(), re = new Uint32Array(nv); let u = 0; const nac = [];
    for (let i = 0; i < nv; i++) { const s = A.map((x) => Buffer.from(x.o.buffer, i * x.e, x.e).toString('latin1')).join('|'); let q = H.get(s); if (q === undefined) { q = u++; H.set(s, q); nac.push(i); } re[i] = q; }
    I = I.map((i) => re[i]); { const B = []; for (let i = 0; i < I.length; i += 3) if (I[i] !== I[i + 1] && I[i + 1] !== I[i + 2] && I[i] !== I[i + 2]) B.push(I[i], I[i + 1], I[i + 2]); I = Uint32Array.from(B); }
    for (const x of A) { const o = new Uint8Array(u * x.e); nac.forEach((v, i) => o.set(x.o.subarray(v * x.e, v * x.e + x.e), i * x.e)); x.o = o; }
    const t0 = I.length / 3, r = receta[m.name];
    if (r) { const P = A.find((x) => x.k === 'POSITION'), pos = new Float32Array(P.o.buffer), at = A.filter((x) => ['NORMAL', 'TEXCOORD_0', 'COLOR_0'].includes(x.k)), w = at.flatMap((x) => Array(x.k === 'NORMAL' ? 3 : COMP[x.a.type]).fill(x.k === 'NORMAL' ? (r.n ?? .5) : x.k === 'COLOR_0' ? (r.c ?? .3) : (r.uv ?? .5)));
      const D = new Float32Array(u * w.length); let c0 = 0; for (const x of at) { const T = TIPO[x.a.componentType], q = new T(x.o.buffer), c = COMP[x.a.type], es = x.a.normalized ? 1 / NOR[x.a.componentType] : 1; for (let i = 0; i < u; i++) for (let c1 = 0; c1 < c; c1++) D[i * w.length + c0 + c1] = q[i * c + c1] * es; c0 += c; }
      const [S, err] = MeshoptSimplifier.simplifyWithAttributes(I, pos, 3, D, w.length, w, null, Math.floor(t0 * (r.min ?? .1)) * 3, r.error, ['ErrorAbsolute', ...(r.orilla === false ? [] : ['LockBorder'])]); I = S; info.push(`${m.name} ${t0}→${I.length / 3} (error ${(err * 1000).toFixed(1)} mm)`); }
    const [mapa, unicos] = MeshoptEncoder.reorderMesh(I, true, true);   // I queda ya renumerado
    const N = {}; 
    for (const x of A) { const s = (x.e + 3) & ~3; let d = new Uint8Array(unicos * s); for (let i = 0; i < u; i++) if (mapa[i] !== 0xffffffff) d.set(x.o.subarray(i * x.e, i * x.e + x.e), mapa[i] * s);
      const ext = { count: unicos, byteStride: s, mode: 'ATTRIBUTES' }, a = { componentType: x.a.componentType, type: x.a.type, count: unicos, ...(x.a.normalized ? { normalized: true } : {}) };
      if (x.k === 'POSITION') { const q = new Float32Array(d.buffer), lo = [1e9, 1e9, 1e9], hi = [-1e9, -1e9, -1e9]; for (let i = 0; i < q.length; i++) { lo[i % 3] = Math.min(lo[i % 3], q[i]); hi[i % 3] = Math.max(hi[i % 3], q[i]); } a.min = lo; a.max = hi; }
      if (a.componentType === 5126) { d = MeshoptEncoder.encodeFilterExp(new Float32Array(d.buffer), unicos, s, receta.bits?.[x.k] ?? (x.k === 'NORMAL' ? 9 : x.k === 'POSITION' ? 15 : 15), 'SharedComponent'); ext.filter = 'EXPONENTIAL'; }
      a.bufferView = pon(Buffer.from(MeshoptEncoder.encodeGltfBuffer(d, unicos, s, 'ATTRIBUTES')), ext, 34962); N[x.k] = acc.push(a) - 1; }
    const an = unicos > 65535 ? 4 : 2, ix = { componentType: an === 4 ? 5125 : 5123, type: 'SCALAR', count: I.length };
    ix.bufferView = pon(Buffer.from(MeshoptEncoder.encodeGltfBuffer(new Uint8Array(an === 4 ? I.slice().buffer : Uint16Array.from(I).buffer), I.length, an, 'TRIANGLES')), { count: I.length, byteStride: an, mode: 'TRIANGLES' }, 34963);
    const q = { attributes: N, indices: acc.push(ix) - 1 }; Object.assign(p, q); hechos.set(clave, q);
  }
  for (const im of j.images || []) if (im._d) { const re = (4 - im._d.length % 4) % 4; vistas.push({ buffer: 0, byteOffset: off, byteLength: im._d.length }); im.bufferView = vistas.length - 1; trozos.push(im._d, Buffer.alloc(re)); off += im._d.length + re; delete im._d; }
  j.accessors = acc; j.bufferViews = vistas; j.buffers = [{ byteLength: off }, { byteLength: sin, extensions: { EXT_meshopt_compression: { fallback: true } } }];
  for (const k of ['extensionsUsed', 'extensionsRequired']) j[k] = [...new Set([...(j[k] || []), 'EXT_meshopt_compression'])];
  let Jb = Buffer.from(JSON.stringify(j)); Jb = Buffer.concat([Jb, Buffer.alloc((4 - Jb.length % 4) % 4, 32)]);
  const h = Buffer.alloc(20), g = Buffer.alloc(8); h.write('glTF', 0); h.writeUInt32LE(2, 4); h.writeUInt32LE(28 + Jb.length + off, 8); h.writeUInt32LE(Jb.length, 12); h.writeUInt32LE(0x4E4F534A, 16); g.writeUInt32LE(off, 0); g.writeUInt32LE(0x004E4942, 4);
  const d = path.join(salida, path.basename(f)), t = Buffer.concat([h, Jb, g, ...trozos]); fs.writeFileSync(d + '.tmp~', t); fs.renameSync(d + '.tmp~', d);
  console.log(path.basename(f).padEnd(30), (b.length / 1e3).toFixed(0).padStart(5), '→', (t.length / 1e3).toFixed(0).padStart(5), 'kB', info.join(' · '));
}
