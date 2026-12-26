// Mide, en la postura que tenga el soldado, qué se mete en qué y cuántos milímetros. El cuerpo se parte en torso, cabeza, brazos y piernas (con lo
// que cada uno lleva encima) y de cada parte se hace un volumen en la postura de reposo (volumen.mjs). Para saber si un punto del arma está dentro
// se busca la piel más cercana en la postura actual y se deshace su movimiento: el punto cae en la rejilla de reposo, donde la distancia ya está hecha.
import { volumen, profundo, siembraPuntos } from './volumen.mjs';

const GRUPO = [[/^(hand|index|middle|ring|pinky|thumb)_.*([lr])$/, 'mano_'], [/^(upperarm|lowerarm|corr_shoulder|corr_elbow).*_([lr])$/, 'brazo_'], [/^(foot|ball)_([lr])$/, 'pie_'], [/^(thigh|calf|corr_hip|corr_knee).*_([lr])$/, 'pierna_']];
/** Parte del cuerpo a la que pertenece un hueso. */
function parteDe(h) {
  for (const [r, n] of GRUPO) { const m = r.exec(h); if (m) return n + m[2]; }
  if (h === 'jig_funda') return 'pierna_r';
  return /^(pelvis|root|spine_|clavicle_|neck_|jig_)/.test(h) ? 'torso' : 'cabeza';
}
const SIN_CUERPO = /^(Hair_|G_Antenna|G_ZipTies|G_PTT|G_Tourniquet)/; // lo que cede o cuelga: un pelo o un cable no paran un arma
export const PARTES = ['torso', 'cabeza', 'brazo_l', 'brazo_r', 'pierna_l', 'pierna_r'];

/** Todo lo que no cambia de una postura a otra. av: SoldierAvatar recién montado · piezas: SoldierAssets.pieces · nombres: { cuerpo: [], equipo: [] } */
export function anatomia(av, piezas, nombres) {
  const huesos = av.inst.skeleton.bones.map((b) => b.name), P = huesos.map(parteDe), mallas = [];
  for (const [me, lista] of [[av.inst.body, nombres.cuerpo], [av.inst.gear, nombres.equipo]]) {
    const g = av.inst.geos[0][me === av.inst.body ? 'body' : 'gear'], A = g.attributes, I = g.index, B = me.bindMatrix.elements; let v0 = 0, i0 = 0;
    for (const nombre of lista) {
      const src = piezas.get(nombre)?.geometry; if (!src) continue;
      const nv = src.attributes.position.count, ni = src.index.count, m = { nombre, n: nv, P: new Float32Array(nv * 3), J: new Uint16Array(nv * 4), W: new Float32Array(nv * 4), T: new Uint32Array(ni), de: new Array(nv) };
      for (let i = 0; i < nv; i++) {
        const x = A.position.getX(v0 + i), y = A.position.getY(v0 + i), z = A.position.getZ(v0 + i); let s = 0; const k = {};
        for (let r = 0; r < 3; r++) m.P[i * 3 + r] = B[r] * x + B[4 + r] * y + B[8 + r] * z + B[12 + r];
        for (let j = 0; j < 4; j++) s += A.skinWeight.getComponent(v0 + i, j);
        for (let j = 0; j < 4; j++) { const h = A.skinIndex.getComponent(v0 + i, j), w = A.skinWeight.getComponent(v0 + i, j) / (s || 1); m.J[i * 4 + j] = h; m.W[i * 4 + j] = w; k[P[h]] = (k[P[h]] || 0) + w; }
        m.de[i] = Object.keys(k).reduce((a, b) => (k[b] > k[a] ? b : a));
      }
      for (let i = 0; i < ni; i++) m.T[i] = I.getX(i0 + i) - v0;
      v0 += nv; i0 += ni; mallas.push(m);
    }
  }
  const mayoria = (l) => { const k = {}; for (const x of l) k[x] = (k[x] || 0) + 1; return Object.keys(k).reduce((a, b) => (k[b] > k[a] ? b : a)); };
  const trozos = Object.fromEntries([...PARTES, 'mano_l', 'mano_r', 'pie_l', 'pie_r'].map((p) => [p, []]));
  for (const m of mallas) {
    if (m.nombre === 'Outfit' || m.nombre === 'Boots' || /^(Hands|Head)_/.test(m.nombre)) { // de una pieza: se corta por donde cambia de parte
      const l = {}; for (let t = 0; t < m.T.length; t += 3) { const q = mayoria([m.de[m.T[t]], m.de[m.T[t + 1]], m.de[m.T[t + 2]]]); (l[q] ||= []).push(m.T[t], m.T[t + 1], m.T[t + 2]); }
      for (const [q, T] of Object.entries(l)) trozos[q].push({ ...m, T: Uint32Array.from(T) });
    } else { const l = {}; for (const T of islas(m)) (l[mayoria([...new Set(T)].map((i) => m.de[i]))] ||= []).push(...T); for (const [q, T] of Object.entries(l)) trozos[q].push({ ...m, T: Uint32Array.from(T) }); } // el equipo es rígido: cada trozo suelto va entero (las dos rodilleras son una malla)
  }
  for (const p of PARTES) trozos[p] = trozos[p].filter((m) => !SIN_CUERPO.test(m.nombre));
  const A = { huesos, partes: {}, sondas: {}, mallas, trozos };
  for (const p of PARTES) { const l = trozos[p]; A.partes[p] = { V: volumen(l), piel: puntos(l, 0.022) }; const { V, piel } = A.partes[p]; A.partes[p].piel = elige(piel, (i) => Math.abs(profundo(V, piel.R[i * 3], piel.R[i * 3 + 1], piel.R[i * 3 + 2])) < 7); racimos(A.partes[p].piel); }
  // lo que se prueba contra lo demás
  const codo = (l) => { const h = av.motor.M.R.P, u = l ? 19 : 16; return [h[u * 3], h[u * 3 + 3]]; }; // x del hombro y del codo en reposo
  for (const [l, s] of ['l', 'r'].entries()) {
    const b = puntos(trozos['brazo_' + s].filter((m) => m.nombre === 'Outfit'), 0.012), [x0, x1] = codo(l);
    A.sondas['brazo_' + s] = elige(b, (i) => (b.R[i * 3] - x0) / (x1 - x0) > 0.55); // del medio del brazo a la muñeca: la axila siempre roza
    A.sondas['mano_' + s] = puntos(trozos['mano_' + s], 0.006);
    const bota = puntos(trozos['pie_' + s].concat(trozos['pierna_' + s].filter((m) => m.nombre === 'Boots')), 0.008); A.sondas['pie_' + s] = elige(bota, (i) => bota.R[i * 3 + 1] < 0.13);
    A.sondas['pierna_' + s] = puntos(trozos['pierna_' + s].filter((m) => m.nombre === 'Outfit' || m.nombre === 'G_KneePads'), 0.014);
  }
  for (const p of Object.values(A.sondas)) p.grupos = agrupa(p.n, (i) => [p.R[i * 3], p.R[i * 3 + 1], p.R[i * 3 + 2]]);
  return A;
}

/** Trozos sueltos de una malla, como listas de triángulos. */
function islas(m) {
  const id = new Map(), v = new Int32Array(m.n), pa = []; const raiz = (i) => { while (pa[i] !== i) i = pa[i] = pa[pa[i]]; return i; };
  for (let i = 0; i < m.n; i++) { const k = `${Math.round(m.P[i * 3] * 5e3)},${Math.round(m.P[i * 3 + 1] * 5e3)},${Math.round(m.P[i * 3 + 2] * 5e3)}`; if (!id.has(k)) { id.set(k, pa.length); pa.push(pa.length); } v[i] = id.get(k); }
  for (let t = 0; t < m.T.length; t += 3) { const a = raiz(v[m.T[t]]); pa[raiz(v[m.T[t + 1]])] = a; pa[raiz(v[m.T[t + 2]])] = raiz(a); }
  const l = new Map(); for (let t = 0; t < m.T.length; t += 3) { const r = raiz(v[m.T[t]]); if (!l.has(r)) l.set(r, []); l.get(r).push(m.T[t], m.T[t + 1], m.T[t + 2]); }
  return [...l.values()];
}

/** Puntos repartidos por unas mallas con sus huesos y pesos: { n, R: en reposo, X: en la postura, J, W, de: nombre de la pieza } */
function puntos(mallas, paso) {
  const R = [], J = [], W = [], de = [];
  for (const m of mallas) { const s = siembraVertices(m, paso); for (const i of s) { for (let k = 0; k < 3; k++) R.push(m.P[i * 3 + k]); for (let k = 0; k < 4; k++) { J.push(m.J[i * 4 + k]); W.push(m.W[i * 4 + k]); } de.push(m.nombre); } }
  return { n: de.length, R: Float32Array.from(R), J: Uint16Array.from(J), W: Float32Array.from(W), de, X: new Float32Array(R.length), M: new Float32Array(de.length * 12) };
}
function siembraVertices(m, paso) { const v = new Set(), o = [], usados = new Set(m.T); for (const i of usados) { const k = `${Math.round(m.P[i * 3] / paso)},${Math.round(m.P[i * 3 + 1] / paso)},${Math.round(m.P[i * 3 + 2] / paso)}`; if (!v.has(k)) { v.add(k); o.push(i); } } return o; }
function elige(p, f) {
  const l = []; for (let i = 0; i < p.n; i++) if (f(i)) l.push(i);
  const c = (a, k) => { const o = new a.constructor(l.length * k); l.forEach((i, q) => { for (let j = 0; j < k; j++) o[q * k + j] = a[i * k + j]; }); return o; };
  return { n: l.length, R: c(p.R, 3), J: c(p.J, 4), W: c(p.W, 4), de: l.map((i) => p.de[i]), X: new Float32Array(l.length * 3), M: new Float32Array(l.length * 12) };
}

/** Reparte los puntos en grupos de `r` metros: si el primero de un grupo está lejos de entrar, los demás no se miran. xyz(i) → posición. */
function agrupa(n, xyz, r = 0.02) {
  const g = new Map(); for (let i = 0; i < n; i++) { const k = xyz(i).map((x) => Math.floor(x / r)).join(); if (!g.has(k)) g.set(k, []); g.get(k).push(i); }
  return { r: r * 1732 * 1.15 + 3, l: [...g.values()].map((x) => Int32Array.from(x)) };
}

/** Ordena la piel en racimos vecinos (corta por el eje más largo hasta quedar en 12 puntos), para buscar la más cercana sin mirarla toda. */
function racimos(p) {
  const o = Array.from({ length: p.n }, (_, i) => i), fin = [];
  const corta = (l) => { if (l.length <= 12) { fin.push(l); return; } let e = 0, m = -1; for (let k = 0; k < 3; k++) { let a = 1e9, b = -1e9; for (const i of l) { const x = p.R[i * 3 + k]; if (x < a) a = x; if (x > b) b = x; } if (b - a > m) { m = b - a; e = k; } } l.sort((a, b) => p.R[a * 3 + e] - p.R[b * 3 + e]); const h = l.length >> 1; corta(l.slice(0, h)); corta(l.slice(h)); };
  corta(o); const orden = fin.flat(), c = (a, k) => { const q = new a.constructor(a.length); orden.forEach((i, j) => { for (let t = 0; t < k; t++) q[j * k + t] = a[i * k + t]; }); return q; };
  p.R = c(p.R, 3); p.J = c(p.J, 4); p.W = c(p.W, 4); p.de = orden.map((i) => p.de[i]);
  p.rac = { n: fin.length, i0: Int32Array.from(fin.reduce((a, l) => (a.push(a.at(-1) + l.length), a), [0])), C: new Float64Array(fin.length * 4) };
}

/** Lleva los puntos a la postura actual (B: matrices de los huesos). Con `mat`, guarda también la matriz de cada uno. Devuelve su caja. */
function posa(p, B, mat, C) {
  const { n, R, J, W, X, M } = p, m = _m; C[0] = C[1] = C[2] = 1e9; C[3] = C[4] = C[5] = -1e9;
  for (let i = 0; i < n; i++) {
    m.fill(0);
    for (let j = 0; j < 4; j++) { const w = W[i * 4 + j]; if (w === 0) continue; const o = J[i * 4 + j] * 16; for (let c = 0; c < 4; c++) for (let r = 0; r < 3; r++) m[c * 3 + r] += w * B[o + c * 4 + r]; }
    const x = R[i * 3], y = R[i * 3 + 1], z = R[i * 3 + 2];
    for (let r = 0; r < 3; r++) { const v = m[r] * x + m[3 + r] * y + m[6 + r] * z + m[9 + r]; X[i * 3 + r] = v; if (v < C[r]) C[r] = v; if (v > C[3 + r]) C[3 + r] = v; }
    if (mat) M.set(m, i * 12);
  }
  if (p.rac) for (let g = 0; g < p.rac.n; g++) { // centro y radio de cada racimo
    const { i0, C: Q } = p.rac, a = i0[g], b = i0[g + 1], k = b - a; let x = 0, y = 0, z = 0, r = 0; for (let i = a; i < b; i++) { x += X[i * 3]; y += X[i * 3 + 1]; z += X[i * 3 + 2]; } x /= k; y /= k; z /= k;
    for (let i = a; i < b; i++) r = Math.max(r, Math.hypot(X[i * 3] - x, X[i * 3 + 1] - y, X[i * 3 + 2] - z)); Q[g * 4] = x; Q[g * 4 + 1] = y; Q[g * 4 + 2] = z; Q[g * 4 + 3] = r;
  }
  return C;
}
const _m = new Float64Array(12), _c = new Float64Array(6);

/** Arma: puntos de su superficie por piezas (el cargador y la corredera se mueven aparte) y su volumen, en los ejes del arma. */
export function forja(av) {
  const mallas = av.weapon.tpl.lods[0].map(({ geometry: g }) => ({ g, P: Float32Array.from({ length: g.attributes.position.count * 3 }, (_, i) => g.attributes.position.getComponent(Math.floor(i / 3), i % 3)), T: Uint32Array.from(g.index.array), piezas: g.userData.piezas || {} }));
  const piezas = {};
  for (const m of mallas) {
    const movil = Object.entries(m.piezas).filter(([n]) => /^(Mag|Pump|Bolt)$/.test(n)), en = (t) => movil.find(([, [i, c]]) => t * 3 >= i && t * 3 < i + c)?.[0] || 'arma';
    for (const n of ['arma', ...movil.map(([k]) => k)]) (piezas[n] ||= []).push(...siembraPuntos(m.P, m.T, 0.008, (t) => en(t) === n));
  }
  const V = volumen(mallas, { h: 0.0025, cierra: 0.0025, margen: 0.03 });
  return { V, piezas: Object.fromEntries(Object.entries(piezas).map(([n, l]) => [n, { n: l.length / 4, R: Float32Array.from(l), X: new Float32Array(l.length / 4 * 3), grupos: agrupa(l.length / 4, (i) => [l[i * 4], l[i * 4 + 1], l[i * 4 + 2]], 0.025) }])), zmax: Math.max(...mallas.flatMap((m) => { let z = -9; for (let i = 2; i < m.P.length; i += 3) z = Math.max(z, m.P[i]); return z; })) };
}

export class Medidor {
  constructor(N, av, anat, arma, suelo) {
    Object.assign(this, { N, av, A: anat, F: arma, suelo, puntos: null });
    this.cajas = Object.fromEntries(PARTES.map((p) => [p, new Float64Array(6)])); this._i = new N.THREE.Matrix4(); this._v = new N.THREE.Vector3(); this._v2 = new N.THREE.Vector3();
  }

  /** Deshace en el punto el movimiento m (tres ejes, que pueden llevar escala, y el sitio) y dice cuánto queda bajo la superficie, mm. */
  _reposo(V, m, o, x, y, z) {
    const a = m[o], b = m[o + 1], c = m[o + 2], e = m[o + 3], f = m[o + 4], g = m[o + 5], h = m[o + 6], l = m[o + 7], u = m[o + 8], px = x - m[o + 9], py = y - m[o + 10], pz = z - m[o + 11];
    const A = f * u - g * l, B = g * h - e * u, D = e * l - f * h, det = a * A + b * B + c * D;
    return profundo(V, (px * A + py * B + pz * D) / det, (px * (c * l - b * u) + py * (a * u - c * h) + pz * (b * h - a * l)) / det, (px * (b * g - c * f) + py * (c * e - a * g) + pz * (a * f - b * e)) / det) * this.av.motor.escala;
  }

  /** Lo más hondo que llega algún punto de X dentro de la parte. Apunta en r: { mm, i: punto, piel: pieza y hueso donde entra, n: puntos dentro } */
  _dentro(parte, sonda, vale = null) {
    const { V, piel } = this.A.partes[parte], C = this.cajas[parte], S = piel.X, X = sonda.X, r = { mm: 0, i: -1, en: '', n: 0 }, { l, r: R } = sonda.grupos, { n: Rn, i0, C: Q } = piel.rac; let ult = 0;
    const mira = (i, ma) => {
      const x = X[i * 3], y = X[i * 3 + 1], z = X[i * 3 + 2];
      if (x < C[0] - ma || y < C[1] - ma || z < C[2] - ma || x > C[3] + ma || y > C[4] + ma || z > C[5] + ma) return -1e3;
      let k = ult, d = (S[k * 3] - x) ** 2 + (S[k * 3 + 1] - y) ** 2 + (S[k * 3 + 2] - z) ** 2, rd = Math.sqrt(d); // empieza por la del punto anterior
      for (let g = 0; g < Rn; g++) {
        const u = Q[g * 4] - x, v = Q[g * 4 + 1] - y, w = Q[g * 4 + 2] - z, t = rd + Q[g * 4 + 3]; if (u * u + v * v + w * w >= t * t) continue;
        for (let j = i0[g], f = i0[g + 1]; j < f; j++) { const a = S[j * 3] - x, b = S[j * 3 + 1] - y, c = S[j * 3 + 2] - z, e = a * a + b * b + c * c; if (e < d) { d = e; k = j; rd = Math.sqrt(d); } }
      }
      ult = k;
      const p = this._reposo(V, piel.M, k * 12, x, y, z);
      if (p <= 0 || (vale && !vale(i))) return p;
      r.n++; this.puntos?.push([x, y, z, p]);
      if (p > r.mm) { r.mm = p; r.i = i; r.en = piel.de[k]; r.k = k; }
      return p;
    };
    for (const g of l) if (mira(g[0], R / 1000) > -R) for (let j = 1; j < g.length; j++) mira(g[j], 0);
    if (r.i >= 0) { const w = piel.W, j = piel.J; let q = 0; for (let t = 1; t < 4; t++) if (w[r.k * 4 + t] > w[r.k * 4 + q]) q = t; r.en += ` ${this.A.huesos[j[r.k * 4 + q]]}`; }
    return r;
  }

  /** Lo mismo que _dentro pero a lo bruto: rellena de verdad la parte en la postura actual (casi un segundo). Para contrastar. */
  directo(parte, sondas) {
    const B = this.av.inst.skeleton.boneMatrices, V = volumen(this.A.trozos[parte].map((m) => {
      const P = new Float32Array(m.P.length); for (const i of new Set(m.T)) for (let j = 0; j < 4; j++) { const w = m.W[i * 4 + j], h = m.J[i * 4 + j] * 16; if (w) for (let r = 0; r < 3; r++) P[i * 3 + r] += w * (B[h + r] * m.P[i * 3] + B[h + 4 + r] * m.P[i * 3 + 1] + B[h + 8 + r] * m.P[i * 3 + 2] + B[h + 12 + r]); }
      return { P, T: m.T };
    }));
    return sondas.map(({ n, X }) => { let mm = 0; for (let i = 0; i < n; i++) mm = Math.max(mm, profundo(V, X[i * 3], X[i * 3 + 1], X[i * 3 + 2])); return mm; });
  }

  /** Una imagen. Devuelve { medida: { mm, donde } } con todo lo que haya. */
  mide() {
    const { av, A, F, _v: v, _v2: v2 } = this, M = {}, pon = (n, mm, donde = '') => { if (!M[n] || mm > M[n].mm) M[n] = { mm, donde }; };
    av.root.updateWorldMatrix(true, false); av.model.updateMatrixWorld(true); av.inst.skeleton.update(); const B = av.inst.skeleton.boneMatrices;
    for (const p of PARTES) posa(A.partes[p].piel, B, true, this.cajas[p]);
    for (const p of Object.values(A.sondas)) posa(p, B, false, _c);
    // ---- arma dentro del cuerpo
    const W = av.weapon.root.matrixWorld, carg = av.cargador, sueltas = carg?.puesto && carg.root.visible ? Object.fromEntries(carg.root.children.map((c) => [c.name, c])) : {};
    for (const [n, p] of Object.entries(F.piezas)) {
      const s = sueltas[n]; if (s && (!s.visible || (n === 'Mag' && carg.estado === 1))) continue; // el cargador en la mano va a su bolsa: no cuenta
      const e = (s ? s.matrixWorld : W).elements, { R, X } = p; for (let i = 0; i < p.n; i++) for (let k = 0; k < 3; k++) X[i * 3 + k] = e[k] * R[i * 4] + e[4 + k] * R[i * 4 + 1] + e[8 + k] * R[i * 4 + 2] + e[12 + k];
      const trozo = (i) => (n !== 'arma' ? { Mag: 'cargador', Pump: 'corredera', Bolt: 'cerrojo' }[n] : R[i * 4 + 2] > Math.max(0.1, F.zmax - 0.12) ? 'culata' : R[i * 4 + 2] > 0.03 ? 'caña' : R[i * 4 + 2] > -0.12 ? 'cuerpo' : 'cañón');
      for (const q of PARTES) {
        // la culata se apoya en el hombro: eso se mide aparte
        const ho = (i) => n === 'arma' && R[i * 4 + 2] > F.zmax - 0.1 && !av.isPistol, dest = 'arma_' + q.replace(/_[lr]$/, '');
        const r = this._dentro(q, p, (i) => !ho(i)); if (r.mm > 0) pon(dest, r.mm, `${trozo(r.i)} en ${r.en}`);
        if (!av.isPistol) { const c = this._dentro(q, p, ho); if (c.mm > 0) pon(q === 'cabeza' ? 'arma_cabeza' : /pierna/.test(q) ? dest : 'culata', c.mm, `culata en ${c.en}`); }
      }
    }
    // ---- brazos y manos dentro del cuerpo
    for (const s of ['l', 'r']) for (const [que, n] of [['brazo_', 'brazo'], ['mano_', 'mano']]) {
      const p = A.sondas[que + s], l = s === 'l' ? 'izq.' : 'der.';
      for (const q of ['torso', 'cabeza', 'pierna_l', 'pierna_r', que === 'mano_' || s === 'l' ? 'brazo_' + (s === 'l' ? 'r' : 'l') : null]) {
        if (!q) continue;
        const r = this._dentro(q, p); if (r.mm > 0) pon(q === 'torso' ? n + '_torso' : 'brazo_otros', r.mm, `${n} ${l} en ${r.en}`);
      }
    }
    // ---- manos y arma
    const C = av.motor.capa, ag = C.ag, inv = this._i.copy(W).invert().elements, ocupa = C.acc || C.gesto;
    for (const [l, s] of ['l', 'r'].entries()) {
      const lado = l ? 'der.' : 'izq.', enSitio = !ocupa && C.resto[l].t >= 0.4 && carg?.estado === 0;
      pon('no_llega', Math.max(0, C.fallo[l]) * 1000, `mano ${lado} a donde va${C.acc ? ' (' + C.acc.tipo + ')' : ''}`);
      if (!enSitio) continue;
      const m = C.manos[l].palma, g = l ? ag.dcha.p : ag.izda.p;
      v.set(m[0], m[1], m[2]).applyMatrix4(av.b[l ? 'hand_r' : 'hand_l'].matrixWorld); v2.set(g[0], g[1], g[2]).applyMatrix4(W); pon('agarre', v.distanceTo(v2) * 1000, `mano ${lado}`);
      const p = A.sondas['mano_' + s]; let hondo = 0, cerca = -1e3, q = 0;
      for (let i = 0; i < p.n; i++) { const x = p.X[i * 3], y = p.X[i * 3 + 1], z = p.X[i * 3 + 2], d = profundo(F.V, inv[0] * x + inv[4] * y + inv[8] * z + inv[12], inv[1] * x + inv[5] * y + inv[9] * z + inv[13], inv[2] * x + inv[6] * y + inv[10] * z + inv[14]); if (d > hondo) { hondo = d; q = i; } if (d > cerca) cerca = d; if (d > 0) this.puntos?.push([x, y, z, d]); }
      pon('dedos_arma', hondo, `mano ${lado}, ${this.A.huesos[mayor(p, q)]}`); pon('suelta', Math.min(200, Math.max(0, -cerca)), `mano ${lado}`);
    }
    // ---- botas y rodillas en el suelo
    for (const [l, s] of ['l', 'r'].entries()) for (const [que, n] of [['pie_', 'bota'], ['pierna_', 'rodilla']]) {
      const p = A.sondas[que + s]; let hondo = 0, q = -1; for (let i = 0; i < p.n; i++) { const d = this.suelo.dentro(p.X[i * 3], p.X[i * 3 + 1], p.X[i * 3 + 2]) * 1000; if (d > hondo) { hondo = d; q = i; } if (d > 0) this.puntos?.push([p.X[i * 3], p.X[i * 3 + 1], p.X[i * 3 + 2], d]); }
      pon(n, hondo, q < 0 ? '' : `${l ? 'der.' : 'izq.'}, ${this.A.huesos[mayor(p, q)]}`);
    }
    return M;
  }
}
function mayor(p, i) { let q = 0; for (let t = 1; t < 4; t++) if (p.W[i * 4 + t] > p.W[i * 4 + q]) q = t; return p.J[i * 4 + q]; }
