// Sonda de luz ambiente para objetos dinámicos (soldados y arma en 1ª persona) a partir del lightmap horneado.
//
// Los objetos dinámicos se iluminan con el sol en tiempo real y el IBL del cielo, que es igual en todo el mapa:
// dentro del bar o de la casa del francotirador se veían más claros que las paredes horneadas. Aquí, un rayo hacia
// abajo (BVH propio con los triángulos de suelo horneados y su uv1) encuentra el suelo bajo el objeto y se lee su
// irradiancia indirecta en una copia reducida del lightmap, con la misma curva que el shader del mapa.
// El cociente frente a la de una calle abierta escala el IBL de ese objeto (1 = exterior abierto).
import * as THREE from 'three/webgpu';
import { MeshBVH } from 'three-mesh-bvh';
import { descarga } from '../core/descarga.js';

const SIZE = 1024; // copia del lightmap en CPU (4096² → 1024², ~22 cm por texel)
const LUMA = [0.2126, 0.7152, 0.0722];
const RING = 0.45; // radio de los 4 rayos extra (suaviza puertas y bordes de sombra horneada)
const OFFS = [[0, 0], [RING, 0], [-RING, 0], [0, RING], [0, -RING]];
const _ray = new THREE.Ray();
const _down = new THREE.Vector3(0, -1, 0);

function srgbToLinear(c) {
  return c <= 0.04045 ? c / 12.92 : ((c + 0.055) / 1.055) ** 2.4;
}

/** Píxeles del lightmap reducidos a SIZE² (RGBA8). Usa la imagen ya cargada de la textura. */
async function lightmapPixels(tex, url) {
  let img = tex?.image;
  if (!img || !(img.width > 0)) {
    const blob = await descarga(url, 'blob');
    img = await createImageBitmap(blob, { colorSpaceConversion: 'none', premultiplyAlpha: 'none' });
  }
  const cv = typeof OffscreenCanvas !== 'undefined' ? new OffscreenCanvas(SIZE, SIZE) : Object.assign(document.createElement('canvas'), { width: SIZE, height: SIZE });
  const g = cv.getContext('2d', { willReadFrequently: true });
  g.imageSmoothingEnabled = true;
  g.imageSmoothingQuality = 'medium';
  g.drawImage(img, 0, 0, SIZE, SIZE);
  return g.getImageData(0, 0, SIZE, SIZE).data;
}

export class AmbientProbe {
  /**
   * meshes: mallas del nivel (userData.mode 'lm', userData.lightmap); lightmaps: texturas; bake: datos del JSON;
   * curve(l): luma efectiva de la luz horneada tal como la pinta el shader del mapa (giGain, giGamma, giFloor).
   */
  static async build({ meshes, lightmaps, bake, curve, url }) {
    const t0 = performance.now();
    if (!lightmaps?.length) return null;
    const pos = [];
    const uvs = [];
    const lmIdx = [];
    const street = []; // 1 = suelo de calle (no azoteas ni alféizares): el que sirve de referencia
    const a = new THREE.Vector3(), b = new THREE.Vector3(), c = new THREE.Vector3();
    const e1 = new THREE.Vector3(), e2 = new THREE.Vector3(), n = new THREE.Vector3();
    const ua = new THREE.Vector2(), ub = new THREE.Vector2(), uc = new THREE.Vector2();
    for (const mesh of meshes) {
      const ud = mesh.userData || {};
      if (ud.mode !== 'lm' || ud.lightmap === undefined || !lightmaps[ud.lightmap]) continue;
      const g = mesh.geometry;
      const P = g.getAttribute('position');
      const U = g.getAttribute('uv1');
      if (!P || !U) continue;
      const I = g.index;
      const m = mesh.matrixWorld;
      const count = I ? I.count : P.count;
      for (let t = 0; t + 2 < count; t += 3) {
        const ia = I ? I.getX(t) : t, ib = I ? I.getX(t + 1) : t + 1, ic = I ? I.getX(t + 2) : t + 2;
        a.fromBufferAttribute(P, ia).applyMatrix4(m);
        b.fromBufferAttribute(P, ib).applyMatrix4(m);
        c.fromBufferAttribute(P, ic).applyMatrix4(m);
        n.crossVectors(e1.subVectors(b, a), e2.subVectors(c, a));
        const len = n.length();
        if (len < 1e-8 || n.y / len < 0.5) continue; // solo suelos (y escalones/rampas) mirando hacia arriba
        ua.fromBufferAttribute(U, ia); ub.fromBufferAttribute(U, ib); uc.fromBufferAttribute(U, ic);
        pos.push(a.x, a.y, a.z, b.x, b.y, b.z, c.x, c.y, c.z);
        uvs.push(ua.x, ua.y, ub.x, ub.y, uc.x, uc.y);
        lmIdx.push(ud.lightmap);
        street.push(ud.ground ? 1 : 0);
      }
    }
    if (!pos.length) return null;
    const geo = new THREE.BufferGeometry();
    geo.setAttribute('position', new THREE.BufferAttribute(new Float32Array(pos), 3));
    geo.setAttribute('uv1', new THREE.BufferAttribute(new Float32Array(uvs), 2));
    const bvh = new MeshBVH(geo, { maxLeafSize: 8, strategy: 0 });
    const pixels = [];
    for (let i = 0; i < lightmaps.length; i++) {
      pixels.push(lmIdx.includes(i) ? await lightmapPixels(lightmaps[i], url?.(i)) : null);
    }
    const probe = new AmbientProbe({ bvh, pixels, lmIdx: Uint8Array.from(lmIdx), street: Uint8Array.from(street), bake, curve });
    probe.buildMs = Math.round(performance.now() - t0);
    probe.tris = lmIdx.length;
    probe.calibrate();
    return probe;
  }

  constructor({ bvh, pixels, lmIdx, street, bake, curve }) {
    this.bvh = bvh;
    this.pixels = pixels;
    this.lmIdx = lmIdx;
    this.street = street;
    this.curve = curve || ((l) => l);
    this.ref = 1;
    this.min = 0.3; // legibilidad: un soldado en el rincón más oscuro sigue viéndose (físicamente sería ~0.1)
    // código (0..255) → irradiancia lineal del canal
    const lut = new Float32Array(256);
    const log2 = bake?.lmEncoding === 'log2';
    const lo = bake?.lmLogMin ?? -12, st = bake?.lmLogStops ?? 15, sc = bake?.lmScale ?? 1;
    for (let i = 0; i < 256; i++) lut[i] = log2 ? 2 ** ((i / 255) * st + lo) : srgbToLinear(i / 255) * sc;
    this.lut = lut;
  }

  /** Triángulo original de un impacto (el BVH reordena el índice de la geometría). */
  _tri(hit) {
    return (this.bvh.geometry.index.getX(hit.faceIndex * 3) / 3) | 0;
  }

  /** Luma efectiva (curva del mapa) del lightmap en uv, media de 2×2 texels. */
  _lumaAt(px, u, v) {
    const x = Math.min(SIZE - 2, Math.max(0, Math.floor(u * SIZE - 0.5)));
    const y = Math.min(SIZE - 2, Math.max(0, Math.floor(v * SIZE - 0.5)));
    const L = this.lut;
    let l = 0;
    for (let dy = 0; dy < 2; dy++) {
      for (let dx = 0; dx < 2; dx++) {
        const i = ((y + dy) * SIZE + x + dx) * 4;
        l += L[px[i]] * LUMA[0] + L[px[i + 1]] * LUMA[1] + L[px[i + 2]] * LUMA[2];
      }
    }
    return this.curve(l / 4);
  }

  /** Luma efectiva del suelo horneado bajo (x, y, z) o null si no hay ninguno a menos de maxDown. */
  floorLuma(x, y, z, maxDown = 4.5) {
    _ray.origin.set(x, y, z);
    _ray.direction.copy(_down);
    const hit = this.bvh.raycastFirst(_ray, THREE.DoubleSide, 0, maxDown);
    if (!hit || !hit.uv1) return null;
    const px = this.pixels[this.lmIdx[this._tri(hit)]];
    return px ? this._lumaAt(px, hit.uv1.x, hit.uv1.y) : null;
  }

  /** Cociente bruto (media de 5 rayos hacia el suelo / referencia de calle abierta): ~0.08-0.15 en interiores. */
  ratio(p, up = 0.3) {
    let sum = 0, n = 0;
    for (const [dx, dz] of OFFS) {
      const l = this.floorLuma(p.x + dx, p.y + up, p.z + dz);
      if (l !== null) { sum += l; n++; }
    }
    return n ? sum / n / this.ref : null;
  }

  /**
   * Factor de luz ambiente en p (ojos o pecho) para escalar el IBL de un objeto dinámico: raíz del cociente, entre
   * this.min y 1. Calle abierta 1, calle estrecha ~0.85, interiores 0.3-0.4. null si no hay suelo horneado debajo.
   */
  factor(p, up = 0.3) {
    const k = this.ratio(p, up);
    return k === null ? null : Math.min(1, Math.max(this.min, Math.sqrt(k)));
  }

  /**
   * Referencia "calle abierta": rayos verticales desde el cielo sobre una rejilla del mapa; los que llegan al suelo
   * de la calle ven el cielo. La mediana de su luz es el 1 del factor (calles en sombra y plaza quedan cerca de 1).
   */
  calibrate() {
    const box = this.bvh.geometry.boundingBox || (this.bvh.geometry.computeBoundingBox(), this.bvh.geometry.boundingBox);
    const vals = [];
    for (let x = box.min.x + 1; x < box.max.x; x += 2) {
      for (let z = box.min.z + 1; z < box.max.z; z += 2) {
        _ray.origin.set(x, box.max.y + 5, z);
        _ray.direction.copy(_down);
        const hit = this.bvh.raycastFirst(_ray, THREE.DoubleSide, 0, box.max.y - box.min.y + 10);
        if (!hit || !hit.uv1) continue;
        const tri = this._tri(hit);
        if (!this.street[tri]) continue;
        const px = this.pixels[this.lmIdx[tri]];
        if (px) vals.push(this._lumaAt(px, hit.uv1.x, hit.uv1.y));
      }
    }
    vals.sort((p, q) => p - q);
    this.samples = vals.length;
    if (vals.length > 20) this.ref = vals[Math.floor(vals.length * 0.5)];
    this.refP10 = vals[Math.floor(vals.length * 0.1)];
    this.refP90 = vals[Math.floor(vals.length * 0.9)];
  }

  dispose() {
    this.bvh?.geometry?.dispose();
    this.bvh = null;
    this.pixels = [];
  }
}
