// Piezas del arma que se mueven en tercera persona: el cargador en las recargas, la corredera de la escopeta y el cerrojo del
// rifle. El arma va fundida en una sola malla; mientras algo se mueve se dibuja partida en «resto» y piezas sueltas, que comparten
// los atributos con ella (solo se crean listas de índices, una vez por nivel de detalle). Qué triángulos son de cada pieza lo
// dice geometry.userData.piezas (WeaponVisuals.js); si el modelo no lo trae, el cargador sale por su caja (armas3p.js).
import * as THREE from 'three/webgpu';
import { ARMAS } from './armas3p.js';
import { clamp, suave } from './mate.js';

const MOVILES = ['Mag', 'Pump', 'Bolt'];
const _cache = new WeakMap();

function trozo(geometry, l) {
  const g = new THREE.BufferGeometry();
  for (const [k, v] of Object.entries(geometry.attributes)) g.setAttribute(k, v);
  g.setIndex(l); g.boundingSphere = geometry.boundingSphere;
  return g;
}

/** { resto, piezas: { Mag, Pump, Bolt } } de una geometría fundida; piezas vacío si no hay nada que separar. */
function parte(geometry, caja) {
  let r = _cache.get(geometry);
  if (r) return r;
  r = { resto: null, piezas: {} };
  const idx = geometry.index?.array, P = geometry.userData.piezas;
  if (idx && P && MOVILES.some((n) => P[n])) {
    const a = [];
    for (const [n, [i, c]] of Object.entries(P)) {
      const l = Array.from(idx.subarray(i, i + c));
      if (MOVILES.includes(n)) r.piezas[n] = trozo(geometry, l); else for (const x of l) a.push(x);
    }
    r.resto = trozo(geometry, a);
  } else if (idx && caja) {
    const pos = geometry.attributes.position, a = [], b = [];
    for (let i = 0; i < idx.length; i += 3) {
      let x = 0, y = 0, z = 0;
      for (let j = 0; j < 3; j++) { x += pos.getX(idx[i + j]) / 3; y += pos.getY(idx[i + j]) / 3; z += pos.getZ(idx[i + j]) / 3; }
      (x > caja[0] && x < caja[3] && y > caja[1] && y < caja[4] && z > caja[2] && z < caja[5] ? b : a).push(idx[i], idx[i + 1], idx[i + 2]);
    }
    if (b.length >= 9 && a.length) { r.resto = trozo(geometry, a); r.piezas.Mag = trozo(geometry, b); }
  }
  _cache.set(geometry, r);
  return r;
}

export class Cargador3p {
  constructor(weapon) {
    this.w = weapon;
    this.def = ARMAS[weapon.tpl.id] || {};
    this.caja = this.def.cargador?.caja || null;
    this.root = null; // piezas sueltas, en los ejes del arma (se crea la primera vez que hace falta)
    this.estado = 0; this.lod = -1; this.puesto = false;
    this.giro = 0; this.atras = 0;     // cerrojo o corredera: radianes levantado y metros hacia atrás
  }

  /**
   * Corredera y cerrojo siguen a la mano que los mueve: las fases son las de CapaArma.js («corredera», _ciclo y _palanca).
   * acc: acción en curso { tipo, t, dur, palanca } o null
   */
  ciclo(acc) {
    this.giro = this.atras = 0;
    if (!acc || !(acc.t >= 0)) return;
    const u = clamp(acc.t / acc.dur, 0, 1);
    if (acc.tipo === 'corredera') this.atras = (this.def.corredera || 0) * Math.sin(Math.PI * clamp(u / 0.8, 0, 1));
    else if (acc.tipo === 'palanca') {
      this.giro = GIRO * (suave(0.18, 0.28, u) - suave(0.64, 0.74, u));
      this.atras = ATRAS * (suave(0.28, 0.42, u) - suave(0.5, 0.64, u));
    } else if (acc.palanca && this.def.palanca) { // recarga con el cerrojo abierto
      const [a, b] = acc.palanca, r = (i, f) => clamp((u - i) / (f - i), 0, 1);
      this.giro = GIRO * (r(a, a + 0.05) - r(b - 0.05, b));
      this.atras = ATRAS * (r(a + 0.05, a + 0.1) - r(b - 0.12, b - 0.05));
    }
  }

  /**
   * estado del cargador: 0 puesto, 1 en la mano, 2 guardado · m: su matriz de mundo cuando va en la mano (espacio del arma).
   * pon(0) a secas lo deja todo en su sitio.
   */
  pon(estado, m = null) {
    if (!m) this.giro = this.atras = 0;
    if (estado === 0 && !this.atras && !this.giro) { if (this.puesto) this._quita(); this.estado = 0; return; }
    const w = this.w;
    if (!this.root) {
      this.root = new THREE.Group(); this.root.matrixAutoUpdate = false; this.root.name = 'cargador';
      w.root.parent?.add(this.root);
    }
    if (!this.puesto || this.lod !== w.lod) this._parte();
    this.estado = estado;
    this.root.visible = w.root.visible && this.root.children.length > 0;
    if (!this.root.visible) return;
    this.root.matrix.copy(w.root.matrix);
    for (const s of this.root.children) {
      if (s.name === 'Mag') {
        s.visible = estado !== 2;
        if (estado === 1 && m) s.matrix.copy(w.root.matrix).invert().multiply(m); else s.matrix.identity();
      } else if (s.name === 'Pump') s.matrix.makeTranslation(0, 0, this.atras);
      else if (s.name === 'Bolt') { // gira alrededor del eje del cañón
        const y = w.tpl.muzzle.y;
        s.matrix.makeRotationZ(this.giro).setPosition(Math.sin(this.giro) * y, y - Math.cos(this.giro) * y, this.atras);
      }
    }
    this.root.updateMatrixWorld(true);
  }

  _parte() {
    this._quita();
    const w = this.w;
    this.lod = w.lod; this.pares = []; this.puesto = true;
    for (const me of w.levels[Math.min(w.lod, w.levels.length - 1)].children) {
      const g = me.geometry, p = parte(g, this.caja);
      if (!p.resto) continue;
      for (const [n, q] of Object.entries(p.piezas)) {
        const s = new THREE.Mesh(q, me.material);
        s.name = n; s.castShadow = me.castShadow; s.receiveShadow = true; s.frustumCulled = false; s.matrixAutoUpdate = false;
        this.root.add(s);
      }
      me.geometry = p.resto;
      this.pares.push([me, g]);
    }
  }

  _quita() {
    for (const [me, g] of this.pares || []) me.geometry = g;
    this.pares = null; this.puesto = false;
    if (this.root) { this.root.clear(); this.root.visible = false; }
    this.estado = 0; this.lod = -1;
  }

  dispose() { this.giro = this.atras = 0; this._quita(); this.root?.removeFromParent(); this.root = null; }
}
const GIRO = 65 * Math.PI / 180, ATRAS = 0.095; // lo que se levanta y lo que recorre la palanca del rifle
