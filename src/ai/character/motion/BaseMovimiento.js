// Base de movimiento (.bdm, formato en docs/assets/MOVIMIENTO.md): lee el archivo, deja las poses en cuaterniones de 16
// bits listos para muestrear, reconstruye la trayectoria de la raíz y calcula las características de búsqueda.
// No depende de three.js: sirve igual en el navegador y en Node (pruebas).
import { qMul, qInvMul, qRot, qNorm } from './mate.js';
import { descarga } from '../../../core/descarga.js';

export const ET = {
  agachado: 1 << 4, quieto: 1 << 5, arranque: 1 << 6, frenada: 1 << 7, giro: 1 << 8, lateral: 1 << 9, atras: 1 << 10,
  carrera: 1 << 11, cojo_l: 1 << 12, cojo_r: 1 << 13, solo_seguir: 1 << 14, aire: 1 << 15,
};
// etiquetas que se deducen al cargar (no están en el archivo)
export const EST = {
  arma: 1 << 16,       // captura hecha sujetando un fusil (estilo Swat)
  bajo: 1 << 17,       // piernas muy flexionadas (Crouched, BentKnees)
  rodilla_l: 1 << 18, rodilla_r: 1 << 19, // rodilla en tierra
  cuclillas: 1 << 20,  // agachado sin rodilla en tierra: solo de paso
  reposo: 1 << 21,     // parado de verdad: los dos pies plantados antes y después
  dos_lados: 1 << 22,  // vale también reflejado (las posturas de tiro y de rodilla no: el fusil va siempre al hombro derecho)
};
export const HORIZONTES = [0.2, 0.4, 0.7, 1.0]; // s: los mismos que s.trayectoria de Bot.js
export const DIM = 31; // 8 posiciones + 8 direcciones de trayectoria, 6 de pies, 6 de velocidad de pies, 3 de cadera
// peso de cada grupo en la búsqueda
const PESOS = { tpos: 1.0, tdir: 1.25, pie: 0.8, vpie: 0.85, cadera: 0.9 };
const ESPEJO_NOMBRE = (n) => (n.endsWith('_l') ? n.slice(0, -2) + '_r' : n.endsWith('_r') ? n.slice(0, -2) + '_l' : n);

async function descomprime(bytes) {
  if (typeof DecompressionStream !== 'undefined') {
    const s = new Response(bytes).body.pipeThrough(new DecompressionStream('gzip'));
    return new Uint8Array(await new Response(s).arrayBuffer());
  }
  const { gunzipSync } = await import('three/addons/libs/fflate.module.js');
  return gunzipSync(bytes);
}

export class BaseMovimiento {
  /** Bytes de un .bdm → base lista (null si no lo es: un servidor puede contestar una página HTML con 200). */
  static async lee(buffer) {
    const u8 = new Uint8Array(buffer);
    if (u8.length < 16 || String.fromCharCode(u8[0], u8[1], u8[2], u8[3]) !== 'BDM1') return null;
    const dv = new DataView(buffer);
    const nj = dv.getUint32(4, true), nz = dv.getUint32(8, true), nc = dv.getUint32(12, true);
    const cab = JSON.parse(new TextDecoder().decode(u8.subarray(16, 16 + nj)));
    if (cab.v !== 1) throw new Error(`base de movimiento v${cab.v}: este juego lee la v1`);
    const cuerpo = await descomprime(u8.slice(16 + nj, 16 + nj + nz));
    if (cuerpo.length !== nc) throw new Error('base de movimiento truncada');
    return new BaseMovimiento(cab, cuerpo);
  }

  constructor(cab, cuerpo) {
    this.cab = cab;
    this.hz = cab.hz;
    const N = (this.n = cab.n);
    const B = (this.b = cab.huesos.length);
    this.huesos = cab.huesos;
    this.padres = cab.padres;
    let o = 0;
    /** Deshace: bytes bajos y altos separados, canales seguidos, diferencias entre fotogramas. */
    const canales = (nc) => {
      const m = N * nc;
      const out = new Int16Array(m); // [fotograma][canal]
      const lo = o, hi = o + m;
      let p = 0;
      for (let c = 0; c < nc; c++) {
        let v = 0;
        for (let f = 0, k = c; f < N; f++, k += nc, p++) {
          v = (v + (cuerpo[lo + p] | (cuerpo[hi + p] << 8))) & 0xffff;
          out[k] = v;
        }
      }
      o += m * 2;
      return out;
    };
    const q3 = canales(B * 3);
    const pe = canales(3), ra = canales(3), ma = canales(1);
    this.marcas = Uint32Array.from(new Uint16Array(ma.buffer));
    // cuaterniones completos: rotación media · (x,y,z,√(1-…))
    const Q = (this.q = new Int16Array(N * B * 4));
    const t = new Float64Array(4), md = new Float64Array(cab.medias.flat());
    const e = 1 / cab.escalas.cuat;
    for (let f = 0, i = 0, k = 0; f < N; f++) {
      for (let b = 0; b < B; b++, i += 3, k += 4) {
        const x = q3[i] * e, y = q3[i + 1] * e, z = q3[i + 2] * e;
        t[0] = x; t[1] = y; t[2] = z; t[3] = Math.sqrt(Math.max(0, 1 - x * x - y * y - z * z));
        qMul(t, 0, md, b * 4, t, 0);
        Q[k] = t[0] * 32767; Q[k + 1] = t[1] * 32767; Q[k + 2] = t[2] * 32767; Q[k + 3] = t[3] * 32767;
      }
    }
    const ep = 1 / cab.escalas.pelvis, er = 1 / cab.escalas.raiz;
    this.pelvis = new Float32Array(N * 3);
    this.vel = new Float32Array(N * 3); // vx (izquierda), vz (adelante) en m/s, giro en rad/s (+ = izquierda)
    for (let i = 0; i < N * 3; i++) { this.pelvis[i] = pe[i] * ep; this.vel[i] = ra[i] * er; }
    // clips: fin de cada uno y raíz integrada (solo dentro del clip)
    this.clips = cab.clips;
    this.clipDe = new Uint16Array(N);
    this.rx = new Float32Array(N); this.rz = new Float32Array(N); this.ry = new Float32Array(N);
    const h = 1 / this.hz;
    this.clips.forEach((c, ci) => {
      let x = 0, z = 0, y = 0;
      for (let f = c.i; f < c.i + c.t; f++) {
        this.clipDe[f] = ci;
        this.rx[f] = x; this.rz[f] = z; this.ry[f] = y;
        const s = Math.sin(y), k = Math.cos(y);
        const vx = this.vel[f * 3], vz = this.vel[f * 3 + 1];
        x += (k * vx + s * vz) * h; z += (-s * vx + k * vz) * h;
        y += this.vel[f * 3 + 2] * h;
      }
    });
    this._reposo();
    this._caracteristicas();
    this._estilos();
    this._arbol();
    this.creditos = cab.creditos;
  }

  /** Reposo de la base y constantes del espejo izquierda/derecha. */
  _reposo() {
    const R = this.cab.reposo, B = this.b;
    this.indice = Object.fromEntries(this.huesos.map((n, i) => [n, i]));
    const G = {}, raiz = Float64Array.from(this.cab.raiz.q);
    const PAD = (n) => { const p = this.padres[this.indice[n]]; return p < 0 ? null : this.huesos[p]; };
    const g = (n) => {
      if (G[n]) return G[n];
      const q = new Float64Array(4), p = PAD(n);
      qMul(q, 0, p ? g(p) : raiz, 0, Float64Array.from(R[n].q), 0);
      return (G[n] = q);
    };
    this.huesos.forEach(g);
    this.repG = G;
    this.repRaiz = raiz;
    // L'(b') = A · m(L(b)) · C   con m(q) = reflejo en X = (x, -y, -z, w)
    this.espejoDe = new Int32Array(B);
    this.eA = new Float64Array(B * 4); this.eC = new Float64Array(B * 4);
    const m = (q) => Float64Array.of(q[0], -q[1], -q[2], q[3]);
    this.huesos.forEach((n, b) => {
      const s = ESPEJO_NOMBRE(n);          // hueso del que se copia
      this.espejoDe[b] = this.indice[s] ?? b;
      const p = PAD(n), ps = PAD(s);
      qInvMul(this.eA, b * 4, p ? G[p] : raiz, 0, m(ps ? G[ps] : raiz), 0);
      qInvMul(this.eC, b * 4, m(G[s]), 0, G[n], 0);
    });
  }

  /**
   * Adapta la base a un esqueleto con otro reposo (el soldado puede cambiar sin rehacer la base): constantes por hueso.
   * rep: { nombre: { q } } en local, raiz: { q }.
   */
  adaptador(rep, raizQ) {
    const G = {}, B = this.b;
    const pre = new Float64Array(B * 4), pos = new Float64Array(B * 4);
    const raiz = Float64Array.from(raizQ);
    const g = (n) => {
      if (G[n]) return G[n];
      const q = new Float64Array(4), p = this.padres[this.indice[n]];
      qMul(q, 0, p < 0 ? raiz : g(this.huesos[p]), 0, Float64Array.from(rep[n].q), 0);
      return (G[n] = q);
    };
    let dif = 0;
    this.huesos.forEach((n, b) => {
      const p = this.padres[b];
      qInvMul(pre, b * 4, p < 0 ? raiz : g(this.huesos[p]), 0, p < 0 ? this.repRaiz : this.repG[this.huesos[p]], 0);
      qInvMul(pos, b * 4, this.repG[n], 0, g(n), 0);
      dif = Math.max(dif, 1 - Math.abs(pre[b * 4 + 3]), 1 - Math.abs(pos[b * 4 + 3]));
    });
    return dif > 1e-6 ? { pre, pos } : null;
  }

  /** Pose local en el fotograma (real) f del clip, con espejo. outQ [B·4], outP [3] pelvis respecto a la raíz. */
  muestra(f, espejo, outQ, outP, adap = null) {
    const i0 = Math.floor(f);
    const c = this.clips[this.clipDe[i0]];
    let i1 = i0 + 1;
    if (i1 >= c.i + c.t) i1 = c.b ? c.i : i0;
    const t = f - i0, r = 1 - t, B = this.b, Q = this.q;
    for (let b = 0; b < B; b++) {
      const s = (espejo ? this.espejoDe[b] : b) * 4;
      const a = i0 * B * 4 + s, d = i1 * B * 4 + s, o = b * 4;
      const w = Q[a] * Q[d] + Q[a + 1] * Q[d + 1] + Q[a + 2] * Q[d + 2] + Q[a + 3] * Q[d + 3] < 0 ? -t : t;
      let x = Q[a] * r + Q[d] * w, y = Q[a + 1] * r + Q[d + 1] * w, z = Q[a + 2] * r + Q[d + 2] * w, q = Q[a + 3] * r + Q[d + 3] * w;
      const l = 1 / Math.sqrt(x * x + y * y + z * z + q * q);
      x *= l; y *= l; z *= l; q *= l;
      if (espejo) {
        outQ[o] = x; outQ[o + 1] = -y; outQ[o + 2] = -z; outQ[o + 3] = q;
        qMul(outQ, o, this.eA, o, outQ, o);
        qMul(outQ, o, outQ, o, this.eC, o);
      } else { outQ[o] = x; outQ[o + 1] = y; outQ[o + 2] = z; outQ[o + 3] = q; }
      if (adap) { qMul(outQ, o, adap.pre, o, outQ, o); qMul(outQ, o, outQ, o, adap.pos, o); }
    }
    const P = this.pelvis;
    outP[0] = (P[i0 * 3] * r + P[i1 * 3] * t) * (espejo ? -1 : 1);
    outP[1] = P[i0 * 3 + 1] * r + P[i1 * 3 + 1] * t;
    outP[2] = P[i0 * 3 + 2] * r + P[i1 * 3 + 2] * t;
  }

  /** Velocidad de la raíz (vx izquierda, vz adelante, giro) en el fotograma f. */
  velocidad(f, espejo, out) {
    const i = Math.floor(f) * 3, V = this.vel, s = espejo ? -1 : 1;
    out[0] = V[i] * s; out[1] = V[i + 1]; out[2] = V[i + 2] * s;
  }

  /** Contactos (bits: 1 talón izq., 2 bola izq., 4 talón der., 8 bola der.) con el espejo aplicado. */
  contactos(f, espejo) {
    const m = this.marcas[Math.round(f) < this.n ? Math.round(f) : Math.floor(f)] & 15;
    return espejo ? ((m & 3) << 2) | (m >> 2) : m;
  }

  // ------------------------------------------------------------------ características de búsqueda
  _caracteristicas() {
    const N = this.n, B = this.b, D = DIM, Q = this.q, hz = this.hz;
    const X = (this.x = new Float32Array(N * D));
    const I = this.indice, R = this.cab.reposo;
    // cinemática directa de las piernas en el espacio de la raíz (bola de cada pie)
    const pie = new Float32Array(N * 6);
    const rod = (this.rodilla = new Float32Array(N * 2));
    const g = new Float64Array(4), l = new Float64Array(4), p = new Float64Array(3), v = new Float64Array(3);
    const cad = ['l', 'r'].map((s) => ['thigh_', 'calf_', 'foot_', 'ball_'].map((n) => ({ i: I[n + s], t: Float64Array.from(R[n + s].t) })));
    for (let f = 0; f < N; f++) {
      for (let s = 0; s < 2; s++) {
        const o = f * B * 4;
        const lee = (b) => { const k = o + b * 4; l[0] = Q[k]; l[1] = Q[k + 1]; l[2] = Q[k + 2]; l[3] = Q[k + 3]; qNorm(l, 0); };
        lee(I.pelvis);
        qMul(g, 0, this.repRaiz, 0, l, 0);
        p[0] = this.pelvis[f * 3]; p[1] = this.pelvis[f * 3 + 1]; p[2] = this.pelvis[f * 3 + 2];
        const C = cad[s];
        for (let j = 0; j < 4; j++) {
          qRot(v, 0, g, 0, C[j].t, 0);
          p[0] += v[0]; p[1] += v[1]; p[2] += v[2];
          if (j === 1) rod[f * 2 + s] = p[1];
          if (j < 3) { lee(C[j].i); qMul(g, 0, g, 0, l, 0); }
        }
        pie[f * 6 + s * 3] = p[0]; pie[f * 6 + s * 3 + 1] = p[1]; pie[f * 6 + s * 3 + 2] = p[2];
      }
    }
    this.pie = pie;
    const hs = HORIZONTES.map((h) => Math.round(h * hz));
    for (const c of this.clips) {
      const a = c.i, z = c.i + c.t - 1;
      for (let f = a; f <= z; f++) {
        const k = f * D, s = Math.sin(this.ry[f]), co = Math.cos(this.ry[f]);
        for (let h = 0; h < 4; h++) {
          let g2 = f + hs[h], ex = 0;
          if (g2 > z) { ex = (g2 - z) / hz; g2 = z; }
          let dx = this.rx[g2] - this.rx[f], dz = this.rz[g2] - this.rz[f];
          const dy = this.ry[g2] - this.ry[f] + this.vel[g2 * 3 + 2] * ex * 0.5;
          if (ex > 0) { // más allá del final: sigue como iba
            const s2 = Math.sin(this.ry[g2]), c2 = Math.cos(this.ry[g2]);
            dx += (c2 * this.vel[g2 * 3] + s2 * this.vel[g2 * 3 + 1]) * ex; dz += (-s2 * this.vel[g2 * 3] + c2 * this.vel[g2 * 3 + 1]) * ex;
          }
          X[k + h * 2] = co * dx - s * dz; X[k + h * 2 + 1] = s * dx + co * dz;
          X[k + 8 + h * 2] = Math.sin(dy); X[k + 9 + h * 2] = Math.cos(dy);
        }
        const f1 = Math.min(f + 1, z), f0 = Math.max(f1 - 1, a), w = this.vel[f * 3 + 2], vx = this.vel[f * 3], vz = this.vel[f * 3 + 1];
        for (let s2 = 0; s2 < 2; s2++) {
          const q = s2 * 3, px = pie[f * 6 + q], pz = pie[f * 6 + q + 2];
          X[k + 16 + q] = px; X[k + 17 + q] = pie[f * 6 + q + 1]; X[k + 18 + q] = pz;
          // velocidad de mundo expresada en la raíz: relativa + avance + giro
          X[k + 22 + q] = (pie[f1 * 6 + q] - pie[f0 * 6 + q]) * hz + vx + w * pz;
          X[k + 23 + q] = (pie[f1 * 6 + q + 1] - pie[f0 * 6 + q + 1]) * hz;
          X[k + 24 + q] = (pie[f1 * 6 + q + 2] - pie[f0 * 6 + q + 2]) * hz + vz - w * px;
        }
        const P = this.pelvis;
        X[k + 28] = (P[f1 * 3] - P[f0 * 3]) * hz + vx; X[k + 29] = (P[f1 * 3 + 1] - P[f0 * 3 + 1]) * hz; X[k + 30] = (P[f1 * 3 + 2] - P[f0 * 3 + 2]) * hz + vz;
      }
    }
    // normalización simétrica (el espejo se busca cambiando la consulta): media 0 en X, misma escala por grupo
    const med = (this.media = new Float32Array(D)), esc = (this.escala = new Float32Array(D));
    const m = new Float64Array(D), q2 = new Float64Array(D);
    for (let f = 0, k = 0; f < N; f++) for (let d = 0; d < D; d++, k++) { m[d] += X[k]; q2[d] += X[k] * X[k]; }
    for (let d = 0; d < D; d++) { m[d] /= N; q2[d] = q2[d] / N - m[d] * m[d]; }
    for (const [i, j] of [[17, 20], [18, 21], [23, 26], [24, 27]]) { const a = (m[i] + m[j]) / 2; m[i] = m[j] = a; }
    for (const d of [0, 2, 4, 6, 8, 10, 12, 14, 22, 25, 28]) m[d] = 0;
    { const a = (m[16] - m[19]) / 2; m[16] = a; m[19] = -a; }
    const grupo = (ds, peso) => {
      let s = 0;
      for (const d of ds) s += Math.sqrt(q2[d]);
      s = s / ds.length || 1;
      for (const d of ds) esc[d] = peso / s;
    };
    const r = (a, b) => Array.from({ length: b - a }, (_, i) => a + i);
    // cada horizonte con su propia escala: el futuro cercano no queda aplastado por el lejano
    for (let h = 0; h < 4; h++) { grupo([h * 2, h * 2 + 1], PESOS.tpos); }
    grupo(r(8, 16), PESOS.tdir); grupo(r(16, 22), PESOS.pie); grupo(r(22, 28), PESOS.vpie); grupo(r(28, 31), PESOS.cadera);
    for (let d = 0; d < D; d++) med[d] = m[d];
    for (let f = 0, k = 0; f < N; f++) for (let d = 0; d < D; d++, k++) X[k] = (X[k] - med[d]) * esc[d];
  }

  _estilos() {
    const M = this.marcas;
    for (const c of this.clips) {
      let e = 0;
      if (c.a ?? /^Swat/i.test(c.n)) e |= EST.arma;
      if (!c.l) e |= EST.dos_lados;
      if (/^(Crouched|BentKnees)/i.test(c.n)) e |= EST.bajo;
      for (let f = c.i; f < c.i + c.t; f++) {
        M[f] |= e;
        if (this.pelvis[f * 3 + 1] < 0.7) {
          const l = this.rodilla[f * 2], r = this.rodilla[f * 2 + 1];
          if (l < 0.17 && l < r) M[f] |= EST.rodilla_l;
          else if (r < 0.17) M[f] |= EST.rodilla_r;
          else M[f] |= EST.cuclillas;
        }
      }
    }
    // reposo: 0,3 s a cada lado sin levantar ningún pie
    for (const c of this.clips) {
      let n = 0;
      const fin = c.i + c.t;
      for (let f = c.i; f <= fin; f++) {
        const q = f < fin && (M[f] & ET.quieto) && (M[f] & 3) && (M[f] & 12);
        if (q) { n++; continue; }
        for (let k = f - n + 9; k < f - 9; k++) M[k] |= EST.reposo;
        n = 0;
      }
    }
  }

  /**
   * Árbol de cajas sobre las características (no sobre el tiempo): fotogramas parecidos acaban juntos y la búsqueda descarta
   * ramas enteras. Hojas de ≤ 12; entran uno de cada dos fotogramas (a 30 Hz el vecino es casi idéntico).
   */
  _arbol() {
    const X = this.x, D = DIM, M = this.marcas;
    const id = [];
    for (let f = 0; f < this.n; f += 2) if (!(M[f] & ET.solo_seguir)) id.push(f);
    const I = (this.aId = Int32Array.from(id));
    const nodos = [];
    const lo = [], hi = [];
    const haz = (a, b) => {
      const n = nodos.length;
      const L = new Float32Array(D).fill(1e9), H = new Float32Array(D).fill(-1e9);
      let u = 0;
      for (let i = a; i < b; i++) {
        const k = I[i] * D;
        u |= M[I[i]];
        for (let d = 0; d < D; d++) { const v = X[k + d]; if (v < L[d]) L[d] = v; if (v > H[d]) H[d] = v; }
      }
      nodos.push({ a, b, u, izq: -1, der: -1 });
      lo.push(L); hi.push(H);
      if (b - a > 12) {
        let e = 0, w = -1;
        for (let d = 0; d < D; d++) if (H[d] - L[d] > w) { w = H[d] - L[d]; e = d; }
        const m = (a + b) >> 1;
        // selección rápida: la mediana en su sitio
        let l = a, r = b - 1;
        while (l < r) {
          const p = X[I[(l + r) >> 1] * D + e];
          let i = l, j = r;
          while (i <= j) {
            while (X[I[i] * D + e] < p) i++;
            while (X[I[j] * D + e] > p) j--;
            if (i <= j) { const t = I[i]; I[i] = I[j]; I[j] = t; i++; j--; }
          }
          if (m <= j) r = j; else if (m >= i) l = i; else break;
        }
        nodos[n].izq = haz(a, m);
        nodos[n].der = haz(m, b);
      }
      return n;
    };
    haz(0, I.length);
    const n = nodos.length;
    this.aN = new Int32Array(n * 5); // inicio, fin, unión de etiquetas, izquierda, derecha
    this.aLo = new Float32Array(n * D); this.aHi = new Float32Array(n * D);
    nodos.forEach((q, i) => { this.aN.set([q.a, q.b, q.u, q.izq, q.der], i * 5); this.aLo.set(lo[i], i * D); this.aHi.set(hi[i], i * D); });
    // copia contigua de las características en el orden del árbol: menos fallos de caché en las hojas
    this.aX = new Float32Array(I.length * D);
    for (let i = 0; i < I.length; i++) this.aX.set(X.subarray(I[i] * D, I[i] * D + D), i * D);
  }
}

const _bases = new Map();
/** Carga compartida por URL. Devuelve null si el archivo no existe (el juego sigue con los clips antiguos). */
export function cargaBase(url) {
  if (!_bases.has(url)) {
    _bases.set(url, (async () => {
      try {
        return await BaseMovimiento.lee(await descarga(url));
      } catch (e) {
        console.warn('[movimiento] no se pudo leer la base', url, e);
        if (e.corte) _bases.delete(url); // la próxima vez se vuelve a pedir
        return null;
      }
    })());
  }
  return _bases.get(url);
}
