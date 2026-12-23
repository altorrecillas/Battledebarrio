// Transición por inercialización: al saltar de fotograma se guarda la diferencia (giro y velocidad de giro de cada hueso)
// entre lo que se veía y el destino, y esa diferencia se apaga con un muelle críticamente amortiguado. Solo se evalúa un
// clip a la vez: no hay fundidos que hagan flotar los pies ni que aplanen el movimiento.
import { qMul, qMulInv, qLog, qExp } from './mate.js';

const LN2x4 = 4 * Math.LN2;
const _q = new Float64Array(4), _v = new Float64Array(3);

export class Inercia {
  constructor(n, vidaMedia = 0.13) {
    this.n = n;
    this.x = new Float64Array(n * 3);
    this.v = new Float64Array(n * 3);
    this.px = new Float64Array(3); // pelvis
    this.pv = new Float64Array(3);
    this.vida = vidaMedia;
    this.viva = false;
  }

  borra() { this.x.fill(0); this.v.fill(0); this.px.fill(0); this.pv.fill(0); this.viva = false; }

  /**
   * a/va: pose y velocidad angular que se estaban viendo (ya con su desfase) · b/vb: las del destino.
   * pa, pva, pb, pvb: lo mismo para la posición de la pelvis.
   */
  salta(a, va, b, vb, pa, pva, pb, pvb) {
    for (let i = 0; i < this.n; i++) {
      qMulInv(_q, 0, a, i * 4, b, i * 4);
      qLog(_v, 0, _q, 0);
      const k = i * 3;
      // tope de 2,6 rad: por encima el camino corto cambia de lado y se vería un giro completo
      const l = Math.hypot(_v[0], _v[1], _v[2]), t = l > 2.6 ? 2.6 / l : 1;
      this.x[k] = _v[0] * t; this.x[k + 1] = _v[1] * t; this.x[k + 2] = _v[2] * t;
      for (let j = 0; j < 3; j++) this.v[k + j] = Math.max(-14, Math.min(14, va[k + j] - vb[k + j]));
    }
    for (let j = 0; j < 3; j++) { this.px[j] = pa[j] - pb[j]; this.pv[j] = Math.max(-3, Math.min(3, pva[j] - pvb[j])); }
    this.viva = true;
  }

  /** Avanza dt y suma el desfase a la pose q [n·4] y a la pelvis p [3]. */
  aplica(dt, q, p, vida = this.vida) {
    if (!this.viva) return;
    const y = LN2x4 / (vida + 1e-5) / 2, e = Math.exp(-y * dt);
    const X = this.x, V = this.v;
    let tot = 0;
    for (let i = 0; i < this.n * 3; i++) {
      const j1 = V[i] + X[i] * y;
      X[i] = e * (X[i] + j1 * dt);
      V[i] = e * (V[i] - j1 * y * dt);
      tot += Math.abs(X[i]) + Math.abs(V[i]) * 0.05;
    }
    for (let i = 0; i < 3; i++) {
      const j1 = this.pv[i] + this.px[i] * y;
      this.px[i] = e * (this.px[i] + j1 * dt);
      this.pv[i] = e * (this.pv[i] - j1 * y * dt);
      p[i] += this.px[i];
      tot += Math.abs(this.px[i]);
    }
    for (let i = 0; i < this.n; i++) {
      const k = i * 3;
      if (Math.abs(X[k]) + Math.abs(X[k + 1]) + Math.abs(X[k + 2]) < 1e-5) continue;
      qExp(_q, 0, X, k);
      qMul(q, i * 4, _q, 0, q, i * 4);
    }
    if (tot < 1e-3) this.borra();
  }
}
