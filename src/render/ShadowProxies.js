// Siluetas de sombra: todo lo que está quieto y es opaco (casas, muros, coches, cajas, farolas), fundido en unas pocas mallas que solo
// se dibujan en los mapas de sombra del sol.
//
// En un mapa de sombra no hay materiales: da igual de qué sea una pared. Dibujar el mapa con sus 60 materiales troceados eran unos 400
// envíos por fotograma, casi tantos como los de la imagen; así son menos de veinte y la profundidad que se escribe es la misma, triángulo
// a triángulo. Lo que se mueve (soldados, árboles y matas con viento, banderines) o lleva recorte (mallas, hojas) sigue yendo por su
// cuenta, encima.
//
//  - Un solo búfer de posiciones y uno de índices por juego de mallas. Los triángulos van ordenados por celdas, y las celdas por zonas:
//    una celda, una zona o el mapa entero son siempre un tramo seguido de índices. Las capas cercanas dibujan celdas; las lejanas, zonas.
//  - Las piezas del kit entran dos veces: finas (LOD0) para las capas cercanas y simplificadas (LOD1) para las lejanas. Las que pasan de
//    PESADA triángulos (coches, motos) no se copian: su modelo fino se funde una sola vez y cada una es un dibujo.
//  - Los materiales de dos caras llevan sus triángulos repetidos del revés: así todo va en el mismo dibujo.
//  - Lo que puede moverse (sillas, bombonas…) está dentro como lo demás, sin un dibujo más. Al dejar su sitio, sus vértices se juntan en un
//    punto y deja de dar sombra ahí (`quita`); al quedarse quieto en otro, se escriben donde está (`pon`).
import * as THREE from 'three/webgpu';

export const CAPA_CERCA = 1, CAPA_MEDIA = 2, CAPA_LEJOS = 3; // capas (THREE.Layers) que ven las cámaras de sombra, además de la 0
const CELDA = 32; // m
const ZONA = 3; // celdas de lado de una zona
const PESADA = 20000; // triángulos

const _box = new THREE.Box3(), _id = new THREE.Matrix4(), _id2 = new THREE.Matrix4(), _p = new THREE.Vector3();
const _crudos = new WeakMap(); // posiciones de una malla que puede moverse → las mismas, sin comprimir

function crudos(pos) {
  let v = _crudos.get(pos);
  if (!v) {
    _crudos.set(pos, (v = new Float64Array(pos.count * 3)));
    for (let k = 0; k < pos.count; k++) _p.fromBufferAttribute(pos, k).toArray(v, k * 3);
  }
  return v;
}

/** Un trozo del búfer, a la gráfica en el próximo dibujo. */
function sube(position, desde, n) { position.addUpdateRange(desde, n); position.needsUpdate = true; }

/** ¿Escribe solo su forma en el mapa de sombra, y siempre la misma? */
export function esSilueta(m, { quieto = null } = {}) {
  if (!m || Array.isArray(m)) return false;
  const mueve = m.castShadowPositionNode || (m.positionNode && m.positionNode !== quieto);
  return !mueve && !m.transparent && !(m.alphaTest > 0) && !m.alphaHash && !m.alphaTestNode && !m.maskNode && !m.maskShadowNode && !m.castShadowNode
    && !m.depthNode && !m.displacementMap && m.wireframe !== true;
}

/** Lados que hay que dibujar en la sombra: los mismos que elige three (el de atrás, salvo que el material diga otra cosa). */
const lados = (m) => {
  const s = m.shadowSide ?? { [THREE.FrontSide]: THREE.BackSide, [THREE.BackSide]: THREE.FrontSide, [THREE.DoubleSide]: THREE.DoubleSide }[m.side];
  return { atras: s !== THREE.FrontSide, delante: s !== THREE.BackSide };
};

/** Ya dibujada una vez, la gráfica tiene su copia: los números de este lado (decenas de MB) no hacen falta, salvo los de lo que puede moverse, que van delante. */
function suelta(_r, o) {
  const { attributes: { position }, index } = o.geometry;
  if (position.array.length > position.sueltos) position.array = position.array.slice(0, position.sueltos);
  if (index.array.length) index.array = new Uint32Array(0);
  delete o.onAfterShadow;
}

/** Junta mallas quietas en un solo búfer. */
class Tanda {
  constructor() { this.partes = []; this.nv = 0; this.ni = 0; }

  /** matriz: null si la malla ya está en coordenadas del mundo. entera: todos sus triángulos van a la misma celda (la de su sitio). suelto: orden del objeto que puede moverse. */
  anade(geometry, material, matriz, entera = false, suelto = -1, local = null) {
    const pos = geometry.attributes.position, idx = geometry.index, n = idx ? idx.count : pos.count, l = lados(material);
    if (!n || !(l.atras || l.delante)) return;
    if (entera && !geometry.boundingBox) geometry.computeBoundingBox();
    this.partes.push({ pos, ix: idx?.array, n, matriz, box: entera ? geometry.boundingBox : null, suelto, local, ...l });
    this.nv += pos.count;
    this.ni += n * (l.atras && l.delante ? 2 : 1);
  }

  funde() {
    if (!this.ni) return null;
    const P = new Float32Array(this.nv * 3), I = new Uint32Array(this.ni);
    const celdas = new Map(), info = [];
    let uk = NaN, uq = 0; // la última celda pedida: los triángulos vecinos suelen caer en la misma
    const numero = (x, z) => {
      const cx = Math.floor(x / CELDA), cz = Math.floor(z / CELDA), k = cx * 65536 + cz;
      if (k === uk) return uq;
      let q = celdas.get(k);
      if (q === undefined) { celdas.set(k, (q = info.length)); info.push({ cx, cz, zx: Math.floor(cx / ZONA), zz: Math.floor(cz / ZONA), n: 0, box: new THREE.Box3() }); }
      uk = k; uq = q;
      return q;
    };
    let v0 = 0, sueltos = 0;
    const mueven = [];
    this.partes.sort((a, b) => (b.suelto >= 0) - (a.suelto >= 0)); // lo que puede moverse, al principio del búfer
    for (const p of this.partes) {
      if (p.suelto >= 0) { sueltos = (v0 + p.pos.count) * 3; mueven.push(p); }
      const { pos, ix, n, matriz, atras, delante } = p, nv = pos.count, veces = atras && delante ? 2 : 1;
      p.v0 = v0;
      if (!matriz && pos.array instanceof Float32Array && !pos.isInterleavedBufferAttribute && pos.itemSize === 3) P.set(pos.array.subarray(0, nv * 3), v0 * 3);
      else {
        const e = (matriz || _id).elements, plano = pos.array instanceof Float32Array && !pos.isInterleavedBufferAttribute && pos.itemSize === 3 && pos.array;
        for (let i = 0, o = v0 * 3; i < nv; i++, o += 3) {
          const x = plano ? plano[i * 3] : pos.getX(i), y = plano ? plano[i * 3 + 1] : pos.getY(i), z = plano ? plano[i * 3 + 2] : pos.getZ(i);
          P[o] = e[0] * x + e[4] * y + e[8] * z + e[12];
          P[o + 1] = e[1] * x + e[5] * y + e[9] * z + e[13];
          P[o + 2] = e[2] * x + e[6] * y + e[10] * z + e[14];
        }
      }
      if (p.box) {
        const c = info[(p.q = numero(matriz.elements[12], matriz.elements[14]))];
        c.box.union(_box.copy(p.box).applyMatrix4(matriz));
        c.n += (n / 3) * veces;
      } else {
        const Q = (p.Q = new Uint16Array(n / 3));
        for (let k = 0, t = 0; k < n; k += 3, t++) {
          const a = (v0 + (ix ? ix[k] : k)) * 3, b = (v0 + (ix ? ix[k + 1] : k + 1)) * 3, c = (v0 + (ix ? ix[k + 2] : k + 2)) * 3;
          const q = (Q[t] = numero((P[a] + P[b] + P[c]) / 3, (P[a + 2] + P[b + 2] + P[c + 2]) / 3)), w = info[q], { min, max } = w.box;
          w.n += veces;
          min.x = Math.min(min.x, P[a], P[b], P[c]); max.x = Math.max(max.x, P[a], P[b], P[c]);
          min.y = Math.min(min.y, P[a + 1], P[b + 1], P[c + 1]); max.y = Math.max(max.y, P[a + 1], P[b + 1], P[c + 1]);
          min.z = Math.min(min.z, P[a + 2], P[b + 2], P[c + 2]); max.z = Math.max(max.z, P[a + 2], P[b + 2], P[c + 2]);
        }
      }
      v0 += nv;
    }
    // celdas ordenadas por zonas, y los triángulos detrás de su celda
    const orden = [...info].sort((a, b) => a.zx - b.zx || a.zz - b.zz || a.cx - b.cx || a.cz - b.cz);
    let o = 0;
    for (const c of orden) { c.ini = c.va = o; o += c.n; }
    for (const { ix, n, matriz, atras, delante, v0, q, Q } of this.partes) {
      const espejo = !!matriz && matriz.determinant() < 0; // reflejada: el giro de los triángulos cambia
      for (let k = 0, t = 0; k < n; k += 3, t++) {
        const w = info[Q ? Q[t] : q], a = v0 + (ix ? ix[k] : k), b = v0 + (ix ? ix[k + 1] : k + 1), c = v0 + (ix ? ix[k + 2] : k + 2);
        // se dibuja la cara de atrás; para la de delante, el triángulo del revés
        if (atras) { const d = w.va++ * 3; I[d] = a; I[d + 1] = espejo ? c : b; I[d + 2] = espejo ? b : c; }
        if (delante) { const d = w.va++ * 3; I[d] = a; I[d + 1] = espejo ? b : c; I[d + 2] = espejo ? c : b; }
      }
    }
    this.partes = [];
    const zonas = [];
    let z = null;
    for (const c of orden) {
      if (z && z.zx === c.zx && z.zz === c.zz) { z.n += c.n; z.box.union(c.box); } else zonas.push((z = { zx: c.zx, zz: c.zz, ini: c.ini, n: c.n, box: c.box.clone() }));
    }
    const todo = [{ ini: 0, n: this.ni / 3, box: zonas.reduce((a, c) => a.union(c.box), new THREE.Box3()) }];
    const position = new THREE.BufferAttribute(P, 3);
    position.sueltos = sueltos;
    for (const p of mueven) { const c = info[p.q]; p.position = position; p.tramos = [c, zonas.find((w) => w.zx === c.zx && w.zz === c.zz), todo[0]]; }
    return { position, index: new THREE.BufferAttribute(I, 1), celdas: orden, zonas, todo, mueven };
  }
}

export class ShadowProxies {
  constructor() {
    this.group = new THREE.Group();
    this.group.name = 'siluetas de sombra';
    this.group.visible = false; // solo lo enciende el pase de sombra (SunShadows.js)
    this.group.userData.noPrewarm = true;
    this.group.matrixAutoUpdate = false;
    this.material = new THREE.MeshBasicNodeMaterial();
    this.material.name = 'silueta';
    this.nivel = new Tanda();
    this.fino = new Tanda();
    this.simple = new Tanda();
    this.pesadas = []; // [{ tanda, matrices }]
    this.mueven = new Map(); // orden del objeto que puede moverse → sus partes
    this.quietos = []; // [{ o, vivos }]: grupos cuyos hijos ya están en las siluetas, y los que siguen dibujándose uno a uno
  }

  /** Una pieza del kit, repetida en `matrices`: sus mallas opacas [{ geometry, material, local }] finas y simplificadas. `sueltos`: cuál es cada una entre los objetos que pueden moverse. */
  anadePieza(finas, simples, matrices, sueltos = null) {
    const _m = new THREE.Matrix4();
    const copia = (tanda, partes) => { matrices.forEach((m, i) => { for (const p of partes) tanda.anade(p.geometry, p.material, _m.multiplyMatrices(m, p.local).clone(), true, sueltos ? sueltos[i] : -1, p.local); }); };
    copia(this.simple, simples);
    const n = finas.reduce((a, { geometry: g }) => a + (g.index ? g.index.count : g.attributes.position.count) / 3, 0);
    if (n < PESADA) { copia(this.fino, finas); return; }
    const tanda = new Tanda();
    for (const p of finas) tanda.anade(p.geometry, p.material, p.local);
    this.pesadas.push({ tanda, matrices });
  }

  /** `o` se salta en las sombras del sol, salvo los objetos de `vivos`. */
  aparta(o, vivos) { this.quietos.push({ o, vivos, hijos: null }); }

  construye() {
    const t0 = performance.now();
    let bytes = 0, dibujos = 0;
    const mallas = (f, tramos, capa, nombre) => {
      for (const tramo of tramos) {
        const { ini, n, box } = tramo;
        const g = new THREE.BufferGeometry();
        g.setAttribute('position', f.position);
        g.setIndex(f.index);
        g.setDrawRange(ini * 3, n * 3);
        g.boundingBox = box;
        g.boundingSphere = box.getBoundingSphere(new THREE.Sphere());
        tramo.esfera = g.boundingSphere;
        const m = new THREE.Mesh(g, this.material);
        m.name = `silueta:${nombre}`;
        m.castShadow = true;
        m.matrixAutoUpdate = false;
        m.layers.set(capa);
        m.onAfterShadow = suelta;
        this.group.add(m);
        dibujos++;
      }
    };
    const [N, F, S] = [this.nivel, this.fino, this.simple].map((t) => t.funde());
    for (const f of [N, F, S]) if (f) bytes += f.position.array.byteLength + f.index.array.byteLength;
    if (N) { mallas(N, N.celdas, CAPA_CERCA, 'nivel'); mallas(N, N.zonas, CAPA_MEDIA, 'nivel'); mallas(N, N.todo, CAPA_LEJOS, 'nivel'); }
    if (F) mallas(F, F.celdas, CAPA_CERCA, 'piezas');
    if (S) { mallas(S, S.zonas, CAPA_MEDIA, 'piezas'); mallas(S, S.todo, CAPA_LEJOS, 'piezas'); }
    for (const { tanda, matrices } of this.pesadas) { // un solo dibujo por coche, aunque su modelo ocupe varias celdas
      const f = tanda.funde();
      if (!f) continue;
      bytes += f.position.array.byteLength + f.index.array.byteLength;
      const de = this.group.children.length;
      for (const m of matrices) {
        mallas(f, f.todo, CAPA_CERCA, 'coche');
        const o = this.group.children.at(-1);
        o.matrix.copy(m);
        if (this.group.children.length - 1 > de) { o.geometry.dispose(); o.geometry = this.group.children[de].geometry; }
      }
    }
    for (const f of [F, S]) for (const p of f?.mueven || []) { p.crudos = crudos(p.pos); (this.mueven.get(p.suelto) ?? this.mueven.set(p.suelto, []).get(p.suelto)).push(p); }
    this.nivel = this.fino = this.simple = this.pesadas = null;
    const tri = (f) => Math.round((f?.index.count || 0) / 3000);
    this.group.updateMatrixWorld(true);
    this.group.updateMatrixWorld = () => {}; // quietas: no hace falta recorrerlas en cada fotograma
    console.info(`[world] siluetas de sombra: nivel ${tri(N)}k, piezas ${tri(F)}k y ${tri(S)}k triángulos, ${dibujos} mallas, ${(bytes / 1048576).toFixed(1)} MB, ${(performance.now() - t0).toFixed(0)} ms`);
    return this;
  }

  /** El objeto suelto i ya no está ahí: sus triángulos se quedan en nada. */
  quita(i) {
    for (const { position, v0, pos } of this.mueven.get(i) || []) {
      const a = position.array, o = v0 * 3, n = pos.count * 3;
      for (let k = 3; k < n; k += 3) { a[o + k] = a[o]; a[o + k + 1] = a[o + 1]; a[o + k + 2] = a[o + 2]; }
      sube(position, o, n);
    }
  }

  /** El objeto suelto i está quieto en `matriz`. */
  pon(i, matriz) {
    for (const { position, v0, crudos: v, local, tramos } of this.mueven.get(i) || []) {
      const a = position.array, o = v0 * 3, n = v.length, m = _id2.multiplyMatrices(matriz, local).elements;
      let x0 = Infinity, y0 = Infinity, z0 = Infinity, x1 = -Infinity, y1 = -Infinity, z1 = -Infinity;
      for (let k = 0; k < n; k += 3) {
        const vx = v[k], vy = v[k + 1], vz = v[k + 2];
        const x = m[0] * vx + m[4] * vy + m[8] * vz + m[12], y = m[1] * vx + m[5] * vy + m[9] * vz + m[13], z = m[2] * vx + m[6] * vy + m[10] * vz + m[14];
        a[o + k] = x; a[o + k + 1] = y; a[o + k + 2] = z;
        if (x < x0) x0 = x; if (x > x1) x1 = x;
        if (y < y0) y0 = y; if (y > y1) y1 = y;
        if (z < z0) z0 = z; if (z > z1) z1 = z;
      }
      _box.min.set(x0, y0, z0); _box.max.set(x1, y1, z1);
      for (const t of tramos) if (!t.box.containsBox(_box)) { t.box.union(_box); if (t.esfera) t.box.getBoundingSphere(t.esfera); } // puede haber cambiado de celda: la suya crece
      sube(position, o, n);
    }
  }

  /** Corre `dibuja` con las siluetas en vez de lo que representan. */
  con(dibuja) {
    for (const q of this.quietos) { q.hijos = q.o.children; q.o.children = q.vivos; }
    this.group.visible = true;
    try { return dibuja(); } finally {
      this.group.visible = false;
      for (const q of this.quietos) q.o.children = q.hijos;
    }
  }

  dispose() {
    this.group.removeFromParent();
    for (const m of this.group.children) m.geometry.dispose();
    this.material.dispose();
    this.quietos.length = 0;
  }
}
