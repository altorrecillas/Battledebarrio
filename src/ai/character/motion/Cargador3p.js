// Cargador suelto para las recargas en tercera persona: separa del modelo del arma (ya fusionado) los triángulos que caen en
// la caja del cargador. Comparte los atributos con el arma: solo se crean dos listas de índices por nivel de detalle.
import * as THREE from 'three/webgpu';
import { ARMAS } from './armas3p.js';

const _cache = new WeakMap();

function parte(geometry, caja) {
  let r = _cache.get(geometry);
  if (r) return r;
  const pos = geometry.attributes.position, idx = geometry.index?.array;
  r = { resto: null, cargador: null };
  if (idx) {
    const a = [], b = [];
    for (let i = 0; i < idx.length; i += 3) {
      let x = 0, y = 0, z = 0;
      for (let j = 0; j < 3; j++) { x += pos.getX(idx[i + j]) / 3; y += pos.getY(idx[i + j]) / 3; z += pos.getZ(idx[i + j]) / 3; }
      (x > caja[0] && x < caja[3] && y > caja[1] && y < caja[4] && z > caja[2] && z < caja[5] ? b : a).push(idx[i], idx[i + 1], idx[i + 2]);
    }
    if (b.length >= 9 && a.length) {
      const de = (l) => { const g = new THREE.BufferGeometry(); for (const [k, v] of Object.entries(geometry.attributes)) g.setAttribute(k, v); g.setIndex(l); g.boundingSphere = geometry.boundingSphere; return g; };
      r = { resto: de(a), cargador: de(b) };
    }
  }
  _cache.set(geometry, r);
  return r;
}

export class Cargador3p {
  constructor(weapon) {
    this.w = weapon;
    this.caja = ARMAS[weapon.tpl.id]?.cargador?.caja || null;
    this.root = null; // malla suelta (se crea la primera vez que hace falta)
    this.estado = 0; this.lod = -1;
  }

  /** estado: 0 puesto, 1 en la mano, 2 guardado · m: matriz de mundo del cargador (espacio del arma) */
  pon(estado, m) {
    if (!this.caja) return;
    const w = this.w;
    if (estado === 0) { if (this.estado) this._quita(); return; }
    if (!this.root) {
      this.root = new THREE.Group(); this.root.matrixAutoUpdate = false; this.root.name = 'cargador';
      w.root.parent?.add(this.root);
    }
    if (this.estado === 0 || this.lod !== w.lod) {
      this._quita();
      this.lod = w.lod; this.pares = [];
      for (const me of w.levels[Math.min(w.lod, w.levels.length - 1)].children) {
        const g = me.geometry, p = parte(g, this.caja);
        if (!p.cargador) continue;
        const s = new THREE.Mesh(p.cargador, me.material);
        s.castShadow = me.castShadow; s.receiveShadow = true; s.frustumCulled = false; s.matrixAutoUpdate = false;
        me.geometry = p.resto;
        this.root.add(s); this.pares.push([me, g]);
      }
    }
    this.estado = estado;
    this.root.visible = estado === 1 && w.root.visible;
    if (estado === 1) { this.root.matrix.copy(m); this.root.updateMatrixWorld(true); }
  }

  _quita() {
    for (const [me, g] of this.pares || []) me.geometry = g;
    this.pares = null;
    if (this.root) { this.root.clear(); this.root.visible = false; }
    this.estado = 0; this.lod = -1;
  }

  dispose() { this._quita(); this.root?.removeFromParent(); this.root = null; }
}
