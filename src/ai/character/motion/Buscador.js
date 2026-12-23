// Búsqueda del mejor fotograma (motion matching). La consulta se compara con toda la base —y con su espejo, cambiando
// de lado la consulta en vez de guardar dos bases— descartando ramas
// enteras de un árbol de cajas envolventes.
import { DIM, EST } from './BaseMovimiento.js';

const _esp = new Float32Array(DIM);
const D = DIM;

/** Consulta vista en el espejo: cambia el signo de X y los pies de sitio. */
export function reflejaConsulta(q, out) {
  for (let h = 0; h < 4; h++) { out[h * 2] = -q[h * 2]; out[h * 2 + 1] = q[h * 2 + 1]; out[8 + h * 2] = -q[8 + h * 2]; out[9 + h * 2] = q[9 + h * 2]; }
  for (let b = 16; b < 28; b += 6) {
    out[b] = -q[b + 3]; out[b + 1] = q[b + 4]; out[b + 2] = q[b + 5];
    out[b + 3] = -q[b]; out[b + 4] = q[b + 1]; out[b + 5] = q[b + 2];
  }
  out[28] = -q[28]; out[29] = q[29]; out[30] = q[30];
}

export const res = { f: -1, espejo: false, coste: 1e9, evaluados: 0 };

function distCaja(q, lo, hi, k, tope) {
  let s = 0;
  for (let d = 0; d < D; d++) {
    const v = q[d];
    const e = v < lo[k + d] ? lo[k + d] - v : v > hi[k + d] ? v - hi[k + d] : 0;
    s += e * e;
    if (s >= tope) return s;
  }
  return s;
}

/** Coste de un fotograma concreto. */
export function costeDe(base, q, f, tope = 1e9) {
  const X = base.x, k = f * D;
  let s = 0;
  for (let d = 0; d < D; d++) { const e = q[d] - X[k + d]; s += e * e; if (s >= tope) return s; }
  return s;
}

const _pila = new Int32Array(128), _pd = new Float64Array(128);

/**
 * Busca el fotograma con menor coste.
 * q: consulta normalizada · pide/veta: máscaras de etiquetas · tope: coste que hay que mejorar (el de seguir donde está)
 * pideE: máscara para el lado reflejado, si es otra (rodilla o cojera de un lado concreto)
 * evita: fotograma actual y su espejo (no se salta a menos de `zona` fotogramas de él) · soloLado: 1 = sin espejo, 2 = solo espejo.
 */
export function busca(base, q, { pide = 0, pideE = pide, veta = 0, tope = 1e9, evitaF = -1, evitaE = false, zona = 8, soloLado = 0 } = {}) {
  const X = base.aX, M = base.marcas, I = base.aId, N = base.aN, LO = base.aLo, HI = base.aHi;
  let mejor = tope, mf = -1, me = false, ev = 0;
  for (let e = 0; e < 2; e++) {
    if (soloLado && e !== soloLado - 1) continue;
    let c = q;
    const pd = e ? pideE | EST.dos_lados : pide; // el reflejo, solo de las tomas que lo admiten
    if (e) { reflejaConsulta(q, _esp); c = _esp; }
    const ef = evitaF >= 0 && evitaE === !!e ? evitaF : -1e6;
    let n = 0;
    _pila[n] = 0; _pd[n++] = 0;
    while (n) {
      n--;
      if (_pd[n] >= mejor) continue;
      const j = _pila[n] * 5;
      if ((N[j + 2] & pd) !== pd) continue;
      const iz = N[j + 3];
      if (iz >= 0) {
        const de = N[j + 4];
        const a = distCaja(c, LO, HI, iz * D, mejor), b = distCaja(c, LO, HI, de * D, mejor);
        // el más cercano, arriba de la pila
        if (a < b) {
          if (b < mejor) { _pila[n] = de; _pd[n++] = b; }
          if (a < mejor) { _pila[n] = iz; _pd[n++] = a; }
        } else {
          if (a < mejor) { _pila[n] = iz; _pd[n++] = a; }
          if (b < mejor) { _pila[n] = de; _pd[n++] = b; }
        }
        continue;
      }
      for (let i = N[j], i1 = N[j + 1]; i < i1; i++) {
        const f = I[i], m = M[f];
        if ((m & pd) !== pd || (m & veta) || (f > ef - zona && f < ef + zona)) continue;
        ev++;
        let s = 0, k = i * D, d = 0;
        for (; d < 16; d++) { const t = c[d] - X[k + d]; s += t * t; }
        if (s >= mejor) continue;
        for (; d < D; d++) { const t = c[d] - X[k + d]; s += t * t; }
        if (s < mejor) { mejor = s; mf = f; me = !!e; }
      }
    }
  }
  res.f = mf; res.espejo = me; res.coste = mejor; res.evaluados = ev;
  return res;
}
