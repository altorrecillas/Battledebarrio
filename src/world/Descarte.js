// Qué hay que dibujar del mapa en cada fotograma: ni lo que cae fuera del encuadre ni lo que tapan las casas.
//
// three descarta por la esfera que rodea a cada malla, y aquí las mallas son «todo lo de este material en 30 m» o «todas las sillas del
// mapa»: esferas enormes que casi siempre asoman. En la Calle del Sol pasaban 196 mallas del nivel de 209. Tres cribas más:
//
//  1. Encuadre justo. Las casas, por su caja; las piezas del kit, instancia a instancia: si no asoma ninguna, la malla no se dibuja.
//  2. Celdas (opcional: <mapa>_vistas.bin, de tools/world/hornea_vistas.mjs). La planta por la que se anda está partida en celdas de 2 m,
//     por pisos, y para cada una está hecha la lista de lo que se llega a ver desde ella o desde sus vecinas. Donde no hay celda (un
//     tejado, la cámara libre) solo vale la primera criba.
//  3. Distancia (opcional: `hasta`, en metros, en los extras de la malla). Las tripas de una casa que desde lejos solo asoman por una puerta no se
//     dibujan más allá. Con el visor se cuentan los aumentos: lo que se acerca, se ve.
//
// Lo que sobra no se oculta: se pasa a la capa CAPA_TAPADO, que ven todas las cámaras menos la del jugador. Así las sombras y las
// sondas de reflejos siguen contando con ello.
import * as THREE from 'three/webgpu';
import { descarga } from '../core/descarga.js';

export const CAPA_TAPADO = 4;
const CERCA = 0.85, LEJOS = 2.85; // m sobre el suelo de la celda entre los que vale lo horneado (agachado… saltando)

const SIN_VISOR = 1 / Math.tan((40 * Math.PI) / 180); // proyección con el campo de visión de serie, 80°

const _pv = new THREE.Matrix4(), _fr = new THREE.Frustum();
const P = new Float64Array(24); // los seis planos del encuadre

/** Resumen de dónde está cada pieza: si se mueve una, lo horneado deja de valer. */
export function firmaPiezas(props) {
  let h = 2166136261;
  for (const p of props) for (const c of `${p.kind} ${p.id} ${(p.pos || []).map((v) => Math.round(v * 50))} ${Math.round((p.yaw || 0) * 100)} ${p.scale || 1};`) h = Math.imul(h ^ c.charCodeAt(0), 16777619);
  return `${props.length}:${h >>> 0}`;
}

export class Descarte {
  constructor(engine) {
    this.engine = engine;
    this.unidades = []; // mallas quietas del nivel, en el orden en que las lista el horneador
    this.cajas = null; // Float32Array: mínimos y máximos
    this.hasta = null; // Float32Array: a cuántos metros de su caja se deja de dibujar cada una; null si en el mapa no hay ninguna
    this.siempre = null; // las que las celdas no quitan nunca: suelos, paños lisos y luz horneada. Si falta uno tras una rendija queda un agujero claro
    this.grupos = []; // piezas del kit (props.js: tandas)
    this.celdas = null;
    this.celda = -1;
    this.activo = true;
    this.vistos = { unidades: 0, piezas: 0 }; // en el último fotograma, para el panel
  }

  /** Mallas del nivel ya colocadas (coordenadas del mundo). */
  ponNivel(mallas) {
    this.unidades = mallas;
    this.siempre = Uint8Array.from(mallas, (m) => (!m.userData.hasta && (m.userData.ground || m.userData.mode === 'lm' || /^flat/.test(m.name)) ? 1 : 0));
    this.hasta = mallas.some((m) => m.userData.hasta > 0) ? Float32Array.from(mallas, (m) => m.userData.hasta || Infinity) : null;
    this.cajas = new Float32Array(mallas.length * 6);
    const b = new THREE.Box3();
    mallas.forEach((m, i) => {
      if (!m.geometry.boundingBox) m.geometry.computeBoundingBox();
      b.copy(m.geometry.boundingBox).applyMatrix4(m.matrixWorld);
      this.cajas.set([b.min.x, b.min.y, b.min.z, b.max.x, b.max.y, b.max.z], i * 6);
    });
  }

  /** tandas: [{ sets, estado, esferas: Float32Array(n*4), prop: Int32Array(n) }] (loadKitProps); prop −1: no está donde se horneó, vale solo el encuadre */
  ponPiezas(tandas) {
    this.grupos = tandas.map((t) => Object.assign(t, { n: t.prop.length, cand: null, visto: new Uint8Array(t.sets.length) })); // props.js pone cand = null si mueve una
  }

  /** Lo horneado, si corresponde a este mapa. */
  async cargaCeldas(url, props) {
    const buf = await new Response((await descarga(url, 'blob')).stream().pipeThrough(new DecompressionStream('deflate'))).arrayBuffer();
    const n = new Uint32Array(buf, 0, 1)[0], cab = JSON.parse(new TextDecoder().decode(new Uint8Array(buf, 4, n)));
    const mal = cab.unidades.length !== this.unidades.length || firmaPiezas(props) !== cab.piezas || cab.unidades.some(([nombre, tri, ...caja], i) => this.unidades[i].name !== nombre
      || this.unidades[i].geometry.index.count / 3 !== tri || caja.some((v, k) => Math.abs(v - this.cajas[i * 6 + k]) > 0.02));
    if (mal) throw new Error('lo que se ve desde cada celda está hecho para otra versión del mapa: pasa tools/world/hornea_vistas.mjs');
    let o = 4 + n;
    const sitio = new Int16Array(buf, o, cab.celdas * 2); o += cab.celdas * 4;
    const alto = new Int16Array(buf, o, cab.celdas * 2); o += cab.celdas * 4;
    const cual = new Uint16Array(buf, o, cab.celdas); o += cab.celdas * 2;
    const bits = new Uint8Array(buf, o, cab.juegos * cab.bytes);
    const de = new Map();
    for (let k = 0; k < cab.celdas; k++) {
      const q = sitio[k * 2] * 65536 + sitio[k * 2 + 1];
      if (!de.has(q)) de.set(q, []);
      de.get(q).push(k);
    }
    this.celdas = { ...cab, de, alto, cual, bits };
    this.celda = -1;
    return this;
  }

  /** La celda del piso en el que está la cámara, o -1. A ras de ese suelo (la cámara de muerte) no vale ninguna: tampoco la del piso de abajo, que ve otra cosa. */
  _busca(p) {
    const C = this.celdas;
    let mejor = -1;
    for (const k of C.de.get(Math.floor((p.x - C.x0) / C.paso) * 65536 + Math.floor((p.z - C.z0) / C.paso)) || []) {
      if (p.y > C.alto[k * 2] / 100 && p.y < C.alto[k * 2 + 1] / 100 + LEJOS && (mejor < 0 || C.alto[k * 2] > C.alto[mejor * 2])) mejor = k;
    }
    return mejor >= 0 && p.y > C.alto[mejor * 2] / 100 + CERCA ? mejor : -1;
  }

  /** Antes de cada dibujo de la escena (scene.onBeforeRender): three aún no ha hecho su lista. */
  antesDe(camara) {
    if (camara !== this.engine.camera || !this.activo || this.engine._prewarming) { camara.layers.enable(CAPA_TAPADO); return; }
    camara.layers.disable(CAPA_TAPADO);
    _fr.setFromProjectionMatrix(_pv.multiplyMatrices(camara.projectionMatrix, camara.matrixWorldInverse), camara.coordinateSystem, camara.reversedDepth);
    _fr.planes.forEach((p, i) => { P[i * 4] = p.normal.x; P[i * 4 + 1] = p.normal.y; P[i * 4 + 2] = p.normal.z; P[i * 4 + 3] = p.constant; });
    let S = null, base = 0;
    if (this.celdas) {
      const e = camara.matrixWorld.elements, k = this._busca({ x: e[12], y: e[13], z: e[14] });
      if (k !== this.celda) { this.celda = k; for (const g of this.grupos) g.cand = null; }
      if (k >= 0) { S = this.celdas.bits; base = this.celdas.cual[k] * this.celdas.bytes; }
    } else if (this.celda !== -1) { this.celda = -1; for (const g of this.grupos) g.cand = null; }

    const { unidades: U, cajas: B, siempre: F, hasta: H } = this, m = camara.matrixWorld.elements;
    const cerca = H === null ? 0 : (SIN_VISOR / camara.projectionMatrix.elements[5]) ** 2; // al cuadrado, cuánto acorta las distancias el visor
    let nu = 0, np = 0;
    for (let i = 0; i < U.length; i++) {
      let ve = S === null || F[i] === 1 || ((S[base + (i >> 3)] >> (i & 7)) & 1) === 1;
      if (H !== null && ve && H[i] < Infinity) {
        const o = i * 6, x = Math.max(B[o] - m[12], 0, m[12] - B[o + 3]), y = Math.max(B[o + 1] - m[13], 0, m[13] - B[o + 4]), z = Math.max(B[o + 2] - m[14], 0, m[14] - B[o + 5]);
        ve = (x * x + y * y + z * z) * cerca <= H[i] * H[i];
      }
      for (let q = 0, o = i * 6; ve && q < 24; q += 4) {
        const a = P[q], b = P[q + 1], c = P[q + 2];
        ve = a * B[a > 0 ? o + 3 : o] + b * B[b > 0 ? o + 4 : o + 1] + c * B[c > 0 ? o + 5 : o + 2] + P[q + 3] >= 0;
      }
      U[i].layers.mask = ve ? 1 : 1 << CAPA_TAPADO;
      if (ve) nu++;
    }
    for (const g of this.grupos) {
      const { sets, estado, esferas: E, prop, visto } = g;
      let c = g.cand;
      if (c === null) { // las que se ven desde esta celda
        c = [];
        for (let i = 0; i < g.n; i++) { const b = U.length + prop[i]; if (S === null || prop[i] < 0 || (S[base + (b >> 3)] >> (b & 7)) & 1) c.push(i); }
        g.cand = c;
      }
      visto.fill(0);
      let faltan = visto.length;
      for (let j = 0; j < c.length && faltan > 0; j++) {
        const i = c[j], s = estado === null ? 0 : estado[i];
        if (s < 0) { visto.fill(1); break; } // aún sin repartir
        if (s >= visto.length || visto[s] === 1) continue;
        const x = E[i * 4], y = E[i * 4 + 1], z = E[i * 4 + 2], r = -E[i * 4 + 3];
        let ve = true;
        for (let q = 0; ve && q < 24; q += 4) ve = P[q] * x + P[q + 1] * y + P[q + 2] * z + P[q + 3] >= r;
        if (ve) { visto[s] = 1; faltan--; }
      }
      for (let s = 0; s < sets.length; s++) {
        const m = visto[s] === 1 ? 1 : 1 << CAPA_TAPADO, set = sets[s];
        for (let k = 0; k < set.length; k++) set[k].layers.mask = m;
        np += visto[s];
      }
    }
    this.vistos.unidades = nu;
    this.vistos.piezas = np;
  }
}
