// Expresión de la cara de los soldados con huesos (mandíbula, labios, comisuras, cejas, aletas de la nariz, pómulos y párpados).
//
//   const cara = new CaraExpresion(bones);          // bones: nombre → THREE.Bone (los de SoldierAssets.instantiate)
//   cara.setExpresion('grito', 1);                  // se mezclan; cada una entra y sale con su propia rapidez
//   cara.update(dt, { correr: 0..1, cerrar: 0..1 }) // después de la animación del cuerpo; cerrar: parpadeo
//
// Cuesta unas 13 transformaciones de hueso por soldado: conviene llamarlo solo en LOD 0 (menos de ~12 m).
// Los ejes van en el espacio del modelo en reposo: x izquierda del soldado, y arriba, z hacia delante (metros y radianes).
import * as THREE from 'three/webgpu';

// hueso: [dx, dy, dz (mm)] y opcional giro [rx, ry, rz (grados)]. Con «_» delante se aplica a los dos lados en espejo (x hacia fuera).
export const EXPRESIONES = {
  // ojo director cerrado a medias, el otro abierto; pómulo derecho sube contra la culata
  apuntar: {
    vel: 9, parpado: [0.12, 0.34], parpadoInf: [0.30, 0.55],
    _ceja: [-1.2, -2.0, 0.6], pomulo_r: [0.4, 2.6, 0.4], boca_r: [0.6, 0.9, 0], pomulo_l: [0, 0.9, 0], labio_sup: [0, -0.3, 0.2],
  },
  apretar: {
    vel: 7, parpado: [0.16, 0.16], parpadoInf: [0.25, 0.25],
    mandibula: [0, 0.6, 0, -1.2, 0, 0], _ceja: [-1.8, -2.4, 0.8], _boca: [1.2, -0.8, -0.8], labio_inf: [0, 0.9, -0.6], labio_sup: [0, -0.7, -0.5], _nariz: [0.5, 0.5, 0],
  },
  dolor: {
    vel: 14, parpado: [0.62, 0.70], parpadoInf: [0.75, 0.8],
    mandibula: [0, 0, 0, 7, 0, 0], _ceja: [-2.6, -2.2, 1.0], _pomulo: [0.8, 3.4, 0.6], _boca: [3.6, 1.4, -1.2], labio_sup: [0, 2.2, 0], labio_inf: [0, -1.4, 0], _nariz: [1.1, 1.8, 0],
  },
  grito: {
    vel: 12, parpado: [0.10, 0.12], parpadoInf: [0.45, 0.45],
    mandibula: [0, -1.5, 0.8, 21, 0, 0], _ceja: [-2.4, -3.0, 1.2], _pomulo: [0.6, 2.6, 0.5], _boca: [1.4, 0.6, -0.8], labio_sup: [0, 2.8, 0.2], labio_inf: [0, -1.8, 0.4], _nariz: [1.4, 1.6, 0],
  },
  // corriendo se respira por la nariz y entre los dientes: labios apenas separados (3-4 mm); update() le suma el vaivén de la respiración
  respira: {
    vel: 4, parpado: [0.10, 0.10], parpadoInf: [0.22, 0.22],
    mandibula: [0, -0.2, 0, 2.1, 0, 0], _ceja: [-1.0, -0.8, 0.3], labio_sup: [0, 0.5, 0], labio_inf: [0, -0.3, 0.1], _nariz: [1.0, 0.5, 0], _boca: [0.9, 0.1, -0.3], _pomulo: [0.2, 0.8, 0.2],
  },
  miedo: {
    vel: 10, parpado: [-0.10, -0.10], parpadoInf: [0, 0],
    mandibula: [0, 0, 0, 5, 0, 0], _ceja: [-1.0, 3.8, 0.2], _boca: [2.2, -1.0, -0.8], labio_inf: [0, -1.2, 0],
  },
  muerto: {
    vel: 5, parpado: [0.55, 0.62], parpadoInf: [0, 0],
    mandibula: [0, -0.5, 0, 8.5, 0, 0], _boca: [-0.3, -0.7, 0], labio_inf: [0, -0.6, 0],
  },
};
const HUESOS = ['mandibula', 'labio_inf', 'labio_sup', 'boca_l', 'boca_r', 'nariz_l', 'nariz_r', 'ceja_l', 'ceja_r', 'pomulo_l', 'pomulo_r'];
const PARPADO_ARRIBA = 0.62, PARPADO_ABAJO = -0.20;            // rad de cierre completo
const REPOSO_ARRIBA = 0.15, REPOSO_ABAJO = 0.10;                // la malla mira con los ojos muy abiertos: en calma el párpado cae un poco
const RAD = Math.PI / 180;
const _q = new THREE.Quaternion(), _v = new THREE.Vector3(), _e = new THREE.Euler();

// tablas planas: por expresión y hueso, 6 números en metros y radianes
const TABLA = {};
for (const [nombre, d] of Object.entries(EXPRESIONES)) {
  const t = new Float32Array(HUESOS.length * 6);
  HUESOS.forEach((h, i) => {
    const lado = h.endsWith('_l') ? 1 : h.endsWith('_r') ? -1 : 0;
    const v = d[h] || (lado ? d['_' + h.slice(0, -2)] : null);
    if (!v) return;
    const s = lado && !d[h] ? lado : 1;
    const e = d[h] && lado ? lado : s;
    t[i * 6] = (v[0] * (lado ? e : 1)) / 1000;
    t[i * 6 + 1] = v[1] / 1000;
    t[i * 6 + 2] = v[2] / 1000;
    t[i * 6 + 3] = (v[3] || 0) * RAD;
    t[i * 6 + 4] = (v[4] || 0) * RAD;
    t[i * 6 + 5] = (v[5] || 0) * RAD;
  });
  TABLA[nombre] = t;
}

export class CaraExpresion {
  constructor(bones, { semilla = Math.random() } = {}) {
    this.b = HUESOS.map((h) => bones[h] || null);
    this.ok = !!this.b[0];
    this.reposo = this.b.map((o) => (o ? { p: o.position.clone(), q: o.quaternion.clone(), m: null } : null));
    this.par = ['eyelid_up_r', 'eyelid_up_l', 'eyelid_lo_r', 'eyelid_lo_l'].map((n) => (bones[n] ? { o: bones[n], q: bones[n].quaternion.clone() } : null));
    this.peso = {};
    this.meta = {};
    for (const k of Object.keys(EXPRESIONES)) this.peso[k] = this.meta[k] = 0;
    this.t = semilla * 100;
    this.ritmo = 0.27;                                          // respiraciones por segundo en calma
    this._s = new Float32Array(HUESOS.length * 6);
    this._activa = true;
    // giro de cada padre en reposo respecto al modelo: las tablas están en ejes del modelo
    this._ejes = this.b.map((o) => {
      if (!o) return null;
      const q = new THREE.Quaternion();
      for (let p = o.parent; p && p.isBone; p = p.parent) q.premultiply(p.quaternion);
      return q;
    });
    this._ejesPar = this.par.map((x) => {
      if (!x) return null;
      const q = new THREE.Quaternion();
      for (let p = x.o.parent; p && p.isBone; p = p.parent) q.premultiply(p.quaternion);
      return q;
    });
  }

  /** Pone (o quita con peso 0) una expresión. Entra y sale con suavidad. */
  setExpresion(nombre, peso = 1) {
    if (nombre === 'neutro') { for (const k in this.meta) this.meta[k] = 0; return; }
    if (nombre in this.meta) this.meta[nombre] = Math.min(1, Math.max(0, peso));
  }

  update(dt, { correr = 0, cerrar = 0 } = {}) {
    if (!this.ok) return;
    this.t += dt;
    const s = this._s.fill(0);
    let arribaR = 0, arribaL = 0, abajoR = 0, abajoL = 0, total = 0;
    const correrMeta = Math.max(this.meta.respira, correr);
    for (const k in TABLA) {
      const m = k === 'respira' ? correrMeta : this.meta[k];
      const d = EXPRESIONES[k];
      this.peso[k] += (m - this.peso[k]) * (1 - Math.exp(-d.vel * dt));
      const w = this.peso[k];
      if (w < 1e-3) continue;
      total += w;
      const t = TABLA[k];
      for (let i = 0; i < s.length; i++) s[i] += t[i] * w;
      arribaR += d.parpado[0] * w; arribaL += d.parpado[1] * w;
      abajoR += d.parpadoInf[0] * w; abajoL += d.parpadoInf[1] * w;
    }
    // respiración: más honda y rápida al correr (boca abierta), casi nada en calma
    this.ritmo += ((0.27 + 0.75 * correrMeta) - this.ritmo) * (1 - Math.exp(-0.8 * dt));
    this.fase = ((this.fase || 0) + this.ritmo * dt) % 1;
    const inh = 0.5 - 0.5 * Math.cos(this.fase * 2 * Math.PI);
    s[3] += (0.4 + 1.5 * this.peso.respira) * RAD * (inh - 0.3) * (1 - this.peso.muerto);
    s[5 * 6] += 0.0004 * inh; s[6 * 6] -= 0.0004 * inh;
    // con varias expresiones a la vez no se pasa de la más fuerte
    const k = total > 1 ? 1 / total : 1;
    for (let i = 0; i < this.b.length; i++) {
      const o = this.b[i];
      if (!o) continue;
      const r = this.reposo[i], j = i * 6, E = this._ejes[i];
      _v.set(s[j] * k, s[j + 1] * k, s[j + 2] * k);
      _q.copy(E).invert();
      o.position.copy(_v.applyQuaternion(_q)).add(r.p);
      if (s[j + 3] || s[j + 4] || s[j + 5]) {
        // giro en ejes del modelo llevado al espacio del padre
        const g = _g.setFromEuler(_e.set(s[j + 3] * k, s[j + 4] * k, s[j + 5] * k));
        o.quaternion.copy(_q).multiply(g).multiply(E).multiply(r.q);
      } else o.quaternion.copy(r.q);
    }
    // párpados: el parpadeo manda sobre el entrecerrado
    const A0 = REPOSO_ARRIBA, B0 = REPOSO_ABAJO;
    const cierre = [Math.max(A0 + arribaR * k * (1 - A0), cerrar), Math.max(A0 + arribaL * k * (1 - A0), cerrar), Math.max(B0 + abajoR * k * 0.8, cerrar), Math.max(B0 + abajoL * k * 0.8, cerrar)];
    for (let i = 0; i < 4; i++) {
      const x = this.par[i];
      if (!x) continue;
      const E = this._ejesPar[i];
      _q.copy(E).invert();
      const g = _g.setFromAxisAngle(EJE_X, cierre[i] * (i < 2 ? PARPADO_ARRIBA : PARPADO_ABAJO));
      x.o.quaternion.copy(_q).multiply(g).multiply(E).multiply(x.q);
    }
  }
}
const _g = new THREE.Quaternion();
const EJE_X = new THREE.Vector3(1, 0, 0);
