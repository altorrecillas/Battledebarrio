// Dibuja en un PNG, sin gráfica, el soldado tal como lo ha medido atraviesa.mjs: colores lisos y, en rojo y por encima de todo, lo que está metido.
import fs from 'node:fs'; import zlib from 'node:zlib';

export class Lienzo {
  constructor(w, h) { this.w = w; this.h = h; this.c = new Uint8Array(w * h * 3); this.z = new Float32Array(w * h).fill(1e9); for (let i = 0; i < w * h; i++) { const g = 168 - (40 * Math.floor(i / w)) / h; this.c[i * 3] = g; this.c[i * 3 + 1] = g + 4; this.c[i * 3 + 2] = g + 10; } }
  tri(a, b, c, col, l, V) {
    if (a[2] < 0.05 || b[2] < 0.05 || c[2] < 0.05) return;
    const x0 = Math.max(V.x, Math.floor(Math.min(a[0], b[0], c[0]))), x1 = Math.min(V.x + V.w - 1, Math.ceil(Math.max(a[0], b[0], c[0]))), y0 = Math.max(V.y, Math.floor(Math.min(a[1], b[1], c[1]))), y1 = Math.min(V.y + V.h - 1, Math.ceil(Math.max(a[1], b[1], c[1]))), ar = (b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0]);
    if (Math.abs(ar) < 1e-9) return;
    for (let y = y0; y <= y1; y++) for (let x = x0; x <= x1; x++) {
      const p = x + 0.5, q = y + 0.5, u = ((b[0] - p) * (c[1] - q) - (b[1] - q) * (c[0] - p)) / ar, v = ((c[0] - p) * (a[1] - q) - (c[1] - q) * (a[0] - p)) / ar, w = 1 - u - v; if (u < 0 || v < 0 || w < 0) continue;
      const z = u * a[2] + v * b[2] + w * c[2], i = y * this.w + x; if (z >= this.z[i]) continue; this.z[i] = z;
      const s = u * l[0] + v * l[1] + w * l[2]; for (let k = 0; k < 3; k++) this.c[i * 3 + k] = Math.min(255, col[k] * s);
    }
  }
  guarda(f) {
    const { w, h } = this, cr = Buffer.alloc((w * 3 + 1) * h), T = zlib.crc32; for (let y = 0; y < h; y++) Buffer.from(this.c.buffer, y * w * 3, w * 3).copy(cr, y * (w * 3 + 1) + 1);
    const t = (n, d) => { const b = Buffer.alloc(d.length + 12); b.writeUInt32BE(d.length); b.write(n, 4, 'latin1'); d.copy(b, 8); b.writeUInt32BE(T(b.subarray(4, d.length + 8)), d.length + 8); return b; }, ih = Buffer.alloc(13); ih.writeUInt32BE(w); ih.writeUInt32BE(h, 4); ih[8] = 8; ih[9] = 2;
    fs.writeFileSync(f, Buffer.concat([Buffer.from([137, 80, 78, 71, 13, 10, 26, 10]), t('IHDR', ih), t('IDAT', zlib.deflateSync(cr)), t('IEND', Buffer.alloc(0))]));
  }
}

const COLOR = (n) => (n === 'Outfit' ? [128, 134, 112] : /^(Head|Hands)/.test(n) ? [196, 152, 124] : n === 'Boots' ? [92, 72, 56] : /^Hair/.test(n) ? [60, 46, 38] : /Plate|Cummer|Straps/.test(n) ? [92, 104, 82] : [138, 122, 92]);
/**
 * V: { x, y, w, h } en el lienzo · cam: { az ° (0 de frente, 90 por su izquierda), el °, d m, y m sobre los pies, fov, sin: /piezas que no se pintan/ } · mira [x,y,z]
 * med: Medidor recién usado, con sus `puntos` metidos.
 */
export function dibuja(L, V, med, cam = {}) {
  const { av, A, N, suelo } = med, { THREE } = N, G = Math.PI / 180, R = av.root.matrixWorld, yaw = av.motor.x.yaw || 0, az = (cam.az ?? 25) * G - yaw, el = (cam.el ?? 8) * G, d = cam.d ?? 4.2, B = av.inst.skeleton.boneMatrices;
  const c0 = new THREE.Vector3().setFromMatrixPosition(av.b.pelvis.matrixWorld), o = cam.mira ? new THREE.Vector3(...cam.mira) : new THREE.Vector3(c0.x, R.elements[13] + (cam.y ?? 0.95), c0.z);
  const ojo = new THREE.Vector3(o.x - Math.sin(az) * Math.cos(el) * d, o.y + Math.sin(el) * d, o.z - Math.cos(az) * Math.cos(el) * d), E = new THREE.Matrix4().lookAt(ojo, o, new THREE.Vector3(0, 1, 0)).setPosition(ojo).invert().elements, f = V.h / 2 / Math.tan(((cam.fov ?? 28) * G) / 2);
  const pr = (x, y, z) => { const a = E[0] * x + E[4] * y + E[8] * z + E[12], b = E[1] * x + E[5] * y + E[9] * z + E[13], c = -(E[2] * x + E[6] * y + E[10] * z + E[14]); return [V.x + V.w / 2 + (a * f) / c, V.y + V.h / 2 - (b * f) / c, c]; };
  const luz = new THREE.Vector3(-0.5, 0.75, -0.45).applyAxisAngle(new THREE.Vector3(0, 1, 0), yaw).normalize();
  const malla = (X, T, col) => { // con sombra suave: normales de los vértices, juntando los repetidos
    const id = new Map(), v = new Int32Array(X.length / 3), nn = [], S = []; for (const i of T) if (!S[i]) { S[i] = pr(X[i * 3], X[i * 3 + 1], X[i * 3 + 2]); const k = `${Math.round(X[i * 3] * 4e3)},${Math.round(X[i * 3 + 1] * 4e3)},${Math.round(X[i * 3 + 2] * 4e3)}`; if (!id.has(k)) { id.set(k, nn.length); nn.push([0, 0, 0]); } v[i] = id.get(k); }
    for (let t = 0; t < T.length; t += 3) { const [a, b, c] = [T[t] * 3, T[t + 1] * 3, T[t + 2] * 3], p = [X[b] - X[a], X[b + 1] - X[a + 1], X[b + 2] - X[a + 2]], q = [X[c] - X[a], X[c + 1] - X[a + 1], X[c + 2] - X[a + 2]], n = [p[1] * q[2] - p[2] * q[1], p[2] * q[0] - p[0] * q[2], p[0] * q[1] - p[1] * q[0]]; for (let k = 0; k < 3; k++) { const m = nn[v[T[t + k]]]; m[0] += n[0]; m[1] += n[1]; m[2] += n[2]; } }
    const l = nn.map((n) => { const m = Math.hypot(...n) || 1; return 0.42 + 0.16 * (n[1] / m) + 0.62 * Math.max(0, (n[0] * luz.x + n[1] * luz.y + n[2] * luz.z) / m); });
    for (let t = 0; t < T.length; t += 3) L.tri(S[T[t]], S[T[t + 1]], S[T[t + 2]], col, [l[v[T[t]]], l[v[T[t + 1]]], l[v[T[t + 2]]]], V);
  };
  for (let i = -7; i < 7; i++) for (let j = -7; j < 7; j++) { // suelo a cuadros de 30 cm (a peldaño por cuadro en la escalera)
    const h = 0.3, x = Math.round(c0.x / h) * h + i * h, z = -1 + (Math.round((c0.z + 1) / h) + j) * h, e = 1e-4, y = (a, b) => suelo.alto(a, b), q = [[x, z + e], [x + h, z + e], [x + h, z + h - e], [x, z + h - e]].map(([a, b]) => pr(a, y(a, b), b)), c = (i + j) & 1 ? [150, 146, 136] : [132, 128, 118];
    L.tri(q[0], q[1], q[2], c, [1, 1, 1], V); L.tri(q[0], q[2], q[3], c, [1, 1, 1], V);
    const y0 = y(x, z + h + e), y1 = y(x, z + h - e); if (Math.abs(y1 - y0) > 0.02) { const r = [[x, y0], [x + h, y0], [x + h, y1], [x, y1]].map(([a, b]) => pr(a, b, z + h)); L.tri(r[0], r[1], r[2], c, [0.7, 0.7, 0.7], V); L.tri(r[0], r[2], r[3], c, [0.7, 0.7, 0.7], V); }
  }
  for (const m of A.mallas) {
    if (cam.sin?.test(m.nombre)) continue; const X = new Float32Array(m.n * 3);
    for (let i = 0; i < m.n; i++) for (let j = 0; j < 4; j++) { const w = m.W[i * 4 + j]; if (!w) continue; const q = m.J[i * 4 + j] * 16; for (let r = 0; r < 3; r++) X[i * 3 + r] += w * (B[q + r] * m.P[i * 3] + B[q + 4 + r] * m.P[i * 3 + 1] + B[q + 8 + r] * m.P[i * 3 + 2] + B[q + 12 + r]); }
    malla(X, m.T, COLOR(m.nombre));
  }
  const sueltas = av.cargador?.puesto && av.cargador.root.visible ? Object.fromEntries(av.cargador.root.children.map((c) => [c.name, c])) : {};
  for (const { geometry: g } of av.weapon.tpl.lods[0]) {
    const P = g.attributes.position, n = P.count, I = g.index.array, tr = Object.entries(g.userData.piezas || {}).filter(([k]) => sueltas[k]), en = (i) => tr.find(([, [a, c]]) => i >= a && i < a + c)?.[0] || '', T = {}; for (let i = 0; i < I.length; i += 3) (T[en(i)] ||= []).push(I[i], I[i + 1], I[i + 2]);
    for (const [k, l] of Object.entries(T)) { if (k && !sueltas[k].visible) continue; const e = (k ? sueltas[k] : av.weapon.root).matrixWorld.elements, X = new Float32Array(n * 3); for (let i = 0; i < n; i++) { const x = P.getX(i), y = P.getY(i), z = P.getZ(i); for (let r = 0; r < 3; r++) X[i * 3 + r] = e[r] * x + e[4 + r] * y + e[8 + r] * z + e[12 + r]; } malla(X, l, k ? [96, 84, 62] : [66, 68, 74]); }
  }
  // lo metido, visto a través: de rojo claro (rozando) a rojo vivo (30 mm o más)
  for (const [x, y, z, mm] of (med.puntos || []).toSorted((a, b) => a[3] - b[3])) { if (mm < 3) continue; const [a, b] = pr(x, y, z), k = Math.min(1, mm / 30); for (let j = -1; j <= 1; j++) for (let i = -1; i <= 1; i++) { const u = Math.round(a) + i, v = Math.round(b) + j; if (u < V.x || v < V.y || u >= V.x + V.w || v >= V.y + V.h) continue; const q = (v * L.w + u) * 3; L.c[q] = 255; L.c[q + 1] = 170 * (1 - k); L.c[q + 2] = 60 * (1 - k); } }
}
