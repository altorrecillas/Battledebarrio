// Rejilla de luz indirecta horneada (tools/world/blender/lightgrid.py): alumbra lo que no lleva luz horneada.
//
// Paredes y suelos traen su luz indirecta en el lightmap. Lo demás (coches, árboles, soldados, el arma) recibía la del cielo, igual en
// todo el mapa: un coche en un callejón en sombra tenía la panza tan azul como en la plaza, y ninguno recogía el rebote cálido del
// suelo al sol. Aquí cada objeto lee en su sitio la luz que le llega desde cada dirección, horneada con la misma escena y las mismas
// unidades que el lightmap, y pasa por la misma curva: la sombra de un coche y la de la pared de al lado casan.
//
// Por canal, E(n) = H·(1 − ny²) + V·ny² + A·n: H es la media de las cuatro direcciones horizontales, V la de arriba y abajo. La textura se lee en el sombreador de VÉRTICES (la luz indirecta
// cambia despacio y así no gasta ninguna de las 16 texturas por píxel) y la normal se aplica por píxel.
import * as THREE from 'three/webgpu';
import { vec2, vec3, float, texture, texture3D, vertexStage, dot, log, pow, max, clamp, smoothstep, mix, length, cameraPosition } from 'three/tsl';
import { comun } from './comun.js';
import { descarga } from '../core/descarga.js';

const LUMA = vec3(0.2126, 0.7152, 0.0722);

/** Mapas de noche (src/world/luces.js): contraluz y mínimo de luz de las mallas con esqueleto. Apagado, los sombreadores no cambian. */
export const figura = {
  activa: false, contraluz: comun(0), minimo: comun(0),
  // Con poca luz el ojo casi no ve el color, y a 40 m los dos trajes se quedaban en el tono de la pared de detrás: la luz que reciben va teñida por bando.
  // Solo esta, la horneada: un fogonazo o una explosión enseñan el traje tal como es. De cerca se ve la ropa de verdad; el tinte entra de 8 a 30 m.
  traje: { A: comun(new THREE.Color(1, 1, 1)), B: comun(new THREE.Color(1, 1, 1)) },
};

export class LightGrid {
  /** @param entry `bake.grid` del JSON del mapa · @param curve uniformes de la luz horneada (MaterialLibrary.u) */
  static async load(entry, url, curve) {
    return new LightGrid(entry, await descarga(url), curve);
  }

  constructor(e, buf, curve) {
    this.e = e;
    this.curve = curve;
    const { nx, ny, nz, logMin, logStops } = e;
    const n = nx * ny * nz;
    if (buf.byteLength !== n * 15 + nx * nz * 2) throw new Error('rejilla de luz: tamaño de fichero inesperado');
    const src = new Uint8Array(buf, 0, n * 15);
    const half = THREE.DataUtils.toHalfFloat;
    const e0 = Float32Array.from({ length: 256 }, (_, c) => 2 ** ((c / 255) * logStops + logMin));
    const data = new Uint16Array(n * 4 * 4); // un bloque por canal RGB, (H, Ax, Ay, Az) en cada punto, y otro con V en los tres
    for (let c = 0; c < 3; c++) {
      for (let i = 0; i < n; i++) {
        const H = e0[src[i * 15 + c]], V = e0[src[i * 15 + 3 + c]];
        const o = (c * n + i) * 4;
        data[o] = half(H);
        data[(3 * n + i) * 4 + c] = half(V);
        for (let k = 0; k < 3; k++) data[o + 1 + k] = half(((src[i * 15 + 6 + k * 3 + c] / 255) * 2 - 1) * (k === 1 ? V : H));
      }
    }
    const t = new THREE.Data3DTexture(data, nx, nz, ny * 4);
    t.format = THREE.RGBAFormat;
    t.type = THREE.HalfFloatType;
    t.minFilter = t.magFilter = THREE.LinearFilter;
    t.needsUpdate = true;
    t.name = 'light-grid';
    this.tex = t;
    // cota del suelo de cada columna (mapas en cuesta): las capas se cuentan desde ella
    const base = new Int16Array(buf.slice(n * 15));
    this.baseTex = null;
    if (base.some((v) => v !== 0)) {
      const b = new THREE.DataTexture(Uint16Array.from(base, (v) => half(v / 100)), nx, nz, THREE.RedFormat, THREE.HalfFloatType);
      b.minFilter = b.magFilter = THREE.LinearFilter;
      b.needsUpdate = true;
      b.name = 'light-grid-base';
      this.baseTex = b;
    }
    this.gain = comun(1); // depuración: ganancia de la rejilla
  }

  /** Irradiancia (con la curva de la luz horneada) en P para la normal N. `sky`: la del cielo, para lo que queda fuera del mapa.
   *  `leaf` (vec3, hojas): fracción de la luz que llega por la otra cara y atraviesa la hoja. `V` (hacia la cámara) y `traje` (su bando): solo soldados, con `figura`. */
  irradiance(P, N, sky, leaf = null, V = null, traje = null) {
    const { x0, z0, cell, nx, ny, nz, hC, hD, hR } = this.e;
    const g = P.xz.sub(vec2(x0, z0)).div(cell);
    const uv = g.clamp(vec2(0), vec2(nx - 1, nz - 1)).add(0.5).div(vec2(nx, nz));
    const h = this.baseTex ? P.y.sub(texture(this.baseTex, uv, 0).r) : P.y;
    const layer = clamp(log(max(h.add(hD), 1e-3).div(hC)).div(Math.log(hR)), 0, ny - 1);
    const [r, g3, b, v] = [0, 1, 2, 3].map((c) => vertexStage(texture3D(this.tex, vec3(uv, layer.add(c * ny + 0.5).div(ny * 4)), 0)));
    const base = mix(vec3(r.x, g3.x, b.x), v.rgb, N.y.mul(N.y));
    const dir = vec3(dot(r.yzw, N), dot(g3.yzw, N), dot(b.yzw, N));
    let raw = max(base.add(dir), base.mul(0.12));
    if (leaf) raw = raw.add(max(base.sub(dir), base.mul(0.12)).mul(leaf));
    const { giGain, giRef, giGamma, giFloor } = this.curve;
    const l = max(dot(raw, LUMA), 1e-4);
    const curva = giGain.mul(pow(l.div(giRef), giGamma.sub(1)));
    let E = raw.mul(curva).add(giFloor).mul(this.gain);
    if (V) {
      // la luz que hay alrededor (media de los cuatro lados) asoma por el canto de la figura, con su color
      const lado = vec3(r.x, g3.x, b.x);
      const canto = pow(float(1).sub(dot(N, V).clamp(0, 1)), 2.5);
      const tono = mix(lado.div(max(dot(lado, LUMA), 1e-4)), vec3(1), 0.35);
      const contra = tono.mul(max(dot(lado, LUMA).mul(curva), figura.minimo)).mul(canto).mul(figura.contraluz);
      const tinte = figura.traje[traje] && mix(vec3(1), figura.traje[traje], smoothstep(8, 30, length(cameraPosition.sub(P))).mul(0.75).add(0.25));
      if (tinte) E = E.mul(tinte);
      E = E.add(tono.mul(max(figura.minimo.sub(dot(E, LUMA)), 0)).mul(tinte ? tinte.div(max(dot(tinte, LUMA), 1e-3)) : 1)).add(contra);
    }
    const c = vec2(nx - 1, nz - 1).mul(0.5);
    const out = length(max(g.sub(c).abs().sub(c), 0)).mul(cell); // m fuera de la rejilla
    return mix(E, sky, smoothstep(float(0), float(10), out));
  }

  dispose() {
    this.tex.dispose();
    this.baseTex?.dispose();
  }
}
