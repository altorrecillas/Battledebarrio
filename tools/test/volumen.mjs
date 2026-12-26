// Volúmenes para medir cuánto se mete una cosa en otra: de una malla (aunque tenga agujeros o vaya a trozos) a una rejilla con la distancia a su
// superficie exterior, en mm: + dentro, − fuera. Lo usa atraviesa.mjs.

/** Suma en `acc` seis votos por celda (los dos sentidos de los tres ejes): 6 = dentro de la malla cerrada, 0 = fuera. */
function vota(acc, n, o, h, P, T) {
  for (let e = 0; e < 3; e++) {
    const u = (e + 1) % 3, v = (e + 2) % 3, pa = [1, n[0], n[0] * n[1]], nu = n[u], nv = n[v], ne = n[e], cruza = new Int16Array(nu * nv * (ne + 1));
    for (let t = 0; t < T.length; t += 3) {
      const a = T[t] * 3, b = T[t + 1] * 3, c = T[t + 2] * 3;
      // en celdas, con una fracción rara para no caer nunca justo en un canto
      const au = (P[a + u] - o[u]) / h - 0.5013, av = (P[a + v] - o[v]) / h - 0.4987, bu = (P[b + u] - o[u]) / h - 0.5013, bv = (P[b + v] - o[v]) / h - 0.4987, cu = (P[c + u] - o[u]) / h - 0.5013, cv = (P[c + v] - o[v]) / h - 0.4987;
      const ar = (bu - au) * (cv - av) - (bv - av) * (cu - au);
      if (Math.abs(ar) < 1e-12) continue;
      const i0 = Math.max(0, Math.ceil(Math.min(au, bu, cu))), i1 = Math.min(nu - 1, Math.floor(Math.max(au, bu, cu))), j0 = Math.max(0, Math.ceil(Math.min(av, bv, cv))), j1 = Math.min(nv - 1, Math.floor(Math.max(av, bv, cv)));
      const s = ar > 0 ? 1 : -1, ae = (P[a + e] - o[e]) / h - 0.5, be = (P[b + e] - o[e]) / h - 0.5, ce = (P[c + e] - o[e]) / h - 0.5;
      for (let j = j0; j <= j1; j++) for (let i = i0; i <= i1; i++) {
        const w0 = ((bu - i) * (cv - j) - (bv - j) * (cu - i)) / ar, w1 = ((cu - i) * (av - j) - (cv - j) * (au - i)) / ar, w2 = 1 - w0 - w1;
        if (w0 < 0 || w1 < 0 || w2 < 0) continue;
        cruza[(j * nu + i) * (ne + 1) + Math.max(0, Math.min(ne, Math.ceil(w0 * ae + w1 * be + w2 * ce)))] += s;
      }
    }
    for (let j = 0; j < nv; j++) for (let i = 0; i < nu; i++) {
      const q = (j * nu + i) * (ne + 1), g = i * pa[u] + j * pa[v]; let tot = 0, l = 0;
      for (let k = 0; k <= ne; k++) tot += cruza[q + k];
      for (let k = 0; k < ne; k++) { l += cruza[q + k]; acc[g + k * pa[e]] += tot - 2 * l; }
    }
  }
}

/** Distancia (en celdas) de cada celda a la más cercana de las que cumplen `de`; exacta, un eje detrás de otro. */
function distancia(M, n, de) {
  const [nx, ny, nz] = n, D = new Float32Array(M.length), m = Math.max(nx, ny, nz), f = new Float64Array(m), z = new Float64Array(m + 1), v = new Int32Array(m), INF = 1e9;
  for (let i = 0; i < M.length; i++) D[i] = M[i] === de ? 0 : INF;
  const eje = (base, paso, k) => {
    let q = 0, hay = false; for (let i = 0; i < k; i++) { f[i] = D[base + i * paso]; if (f[i] < INF) hay = true; } if (!hay) return;
    v[0] = 0; z[0] = -INF; z[1] = INF;
    for (let i = 1; i < k; i++) { let s; for (;;) { const p = v[q]; s = (f[i] + i * i - f[p] - p * p) / (2 * i - 2 * p); if (s > z[q] || q === 0) break; q--; } if (s <= z[q]) { v[q] = i; z[q + 1] = INF; } else { q++; v[q] = i; z[q] = s; z[q + 1] = INF; } }
    q = 0; for (let i = 0; i < k; i++) { while (z[q + 1] < i) q++; const p = v[q]; D[base + i * paso] = (i - p) * (i - p) + f[p]; }
  };
  for (let y = 0; y < nz; y++) for (let x = 0; x < ny; x++) eje((y * ny + x) * nx, 1, nx);
  for (let y = 0; y < nz; y++) for (let x = 0; x < nx; x++) eje(y * ny * nx + x, nx, ny);
  for (let y = 0; y < ny; y++) for (let x = 0; x < nx; x++) eje(y * nx + x, nx * ny, nz);
  for (let i = 0; i < D.length; i++) D[i] = Math.sqrt(D[i]);
  return D;
}

/**
 * mallas: [{ P: posiciones, T: índices }] en metros. Cada una se rellena por separado y se unen; las rendijas de menos de 2·cierra se tapan (el aire
 * entre la placa del chaleco y la camisa no es «fuera»). margen: cuánto se mide por fuera, m.
 */
export function volumen(mallas, { h = 0.004, cierra = 0.008, margen = 0.02 } = {}) {
  const a = [1e9, 1e9, 1e9], b = [-1e9, -1e9, -1e9];
  for (const { P, T } of mallas) for (const i of T) for (let k = 0; k < 3; k++) { const x = P[i * 3 + k]; if (x < a[k]) a[k] = x; if (x > b[k]) b[k] = x; }
  const m = margen + cierra + 2 * h, o = a.map((x) => x - m), n = a.map((x, k) => Math.ceil((b[k] + m - o[k]) / h) + 1), N = n[0] * n[1] * n[2];
  const lleno = new Uint8Array(N);
  for (const { P, T } of mallas) { // cada malla en su propio trozo de rejilla
    const p = [1e9, 1e9, 1e9], q = [-1e9, -1e9, -1e9]; for (const i of T) for (let k = 0; k < 3; k++) { const x = P[i * 3 + k]; if (x < p[k]) p[k] = x; if (x > q[k]) q[k] = x; }
    const c0 = p.map((x, k) => Math.max(0, Math.floor((x - o[k]) / h) - 1)), m = q.map((x, k) => Math.min(n[k], Math.ceil((x - o[k]) / h) + 2) - c0[k]), acc = new Int8Array(m[0] * m[1] * m[2]);
    vota(acc, m, o.map((x, k) => x + c0[k] * h), h, P, T);
    for (let z = 0, i = 0; z < m[2]; z++) for (let y = 0; y < m[1]; y++) for (let x = 0, g = ((z + c0[2]) * n[1] + y + c0[1]) * n[0] + c0[0]; x < m[0]; x++, i++) if (acc[i] > 3 || acc[i] < -3) lleno[g + x] = 1;
  }
  const fuera = distancia(lleno, n, 1), r = cierra / h; // de cada celda a lo lleno
  for (let i = 0; i < N; i++) lleno[i] = fuera[i] <= r ? 1 : 0;
  const den = distancia(lleno, n, 0), D = new Float32Array(new SharedArrayBuffer(N * 4));
  for (let i = 0; i < N; i++) { const d = den[i] + 0.1 - r; D[i] = (lleno[i] && d > 0 ? d : -Math.max(0.3, fuera[i] - 0.4)) * h * 1000; }
  return { D, n, o, h };
}

/** mm bajo la superficie en (x, y, z), entre las ocho celdas vecinas; −1e3 si queda fuera de la rejilla. */
export function profundo(V, x, y, z) {
  const { D, n, o, h } = V, X = (x - o[0]) / h - 0.5, Y = (y - o[1]) / h - 0.5, Z = (z - o[2]) / h - 0.5, i = Math.floor(X), j = Math.floor(Y), k = Math.floor(Z);
  if (i < 0 || j < 0 || k < 0 || i >= n[0] - 1 || j >= n[1] - 1 || k >= n[2] - 1) return -1e3;
  const u = X - i, v = Y - j, w = Z - k, a = n[0], b = a * n[1], q = i + j * a + k * b;
  const e = (D[q] * (1 - u) + D[q + 1] * u) * (1 - v) + (D[q + a] * (1 - u) + D[q + a + 1] * u) * v, f = (D[q + b] * (1 - u) + D[q + b + 1] * u) * (1 - v) + (D[q + a + b] * (1 - u) + D[q + a + b + 1] * u) * v;
  return e * (1 - w) + f * w;
}

/** Puntos repartidos por la superficie de una malla, a unos `paso` metros: [x, y, z, triángulo…]. */
export function siembraPuntos(P, T, paso, filtro = null) {
  const out = [], visto = new Set(), c = paso;
  const pon = (x, y, z, t) => { const k = `${Math.round(x / c)},${Math.round(y / c)},${Math.round(z / c)}`; if (!visto.has(k)) { visto.add(k); out.push(x, y, z, t); } };
  for (let t = 0; t < T.length; t += 3) {
    if (filtro && !filtro(t / 3)) continue;
    const A = T[t] * 3, B = T[t + 1] * 3, C = T[t + 2] * 3, L = Math.max(Math.hypot(P[A] - P[B], P[A + 1] - P[B + 1], P[A + 2] - P[B + 2]), Math.hypot(P[A] - P[C], P[A + 1] - P[C + 1], P[A + 2] - P[C + 2]), Math.hypot(P[C] - P[B], P[C + 1] - P[B + 1], P[C + 2] - P[B + 2])), n = Math.max(1, Math.ceil(L / paso));
    for (let i = 0; i <= n; i++) for (let j = 0; j <= n - i; j++) { const u = i / n, v = j / n, w = 1 - u - v; pon(P[A] * w + P[B] * u + P[C] * v, P[A + 1] * w + P[B + 1] * u + P[C + 1] * v, P[A + 2] * w + P[B + 2] * u + P[C + 2] * v, t / 3); }
  }
  return out;
}
