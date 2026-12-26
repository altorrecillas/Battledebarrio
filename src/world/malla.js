// Mallas de nivel recodificadas (tools/world/recodifica.mjs): cómo vuelven a su forma al cargarlas.
//
// El .glb viaja con lo justo y aquí se deshace en la CPU, una sola vez por malla, así que el resto del juego (física, navegación,
// sonda de luz, troceado y sombreadores) ve los mismos atributos que en un mapa sin recodificar:
//   · POSITION, 16 bits por eje con el paso y el origen en el nodo. En mallas de más de 16 m, `_FINO` lleva los bits que faltan
//     (`fino` de cada eje) para que todas compartan la misma rejilla de 0,24 mm y no se abran juntas entre ellas. → float
//   · NORMAL, octaédrica (la deshace el filtro de meshopt). Se queda en 4 bytes (o en 8, las de superficies que reflejan)
//   · TEXCOORD_1 (lightmap), 16 bits de 0 a 1: se queda así
//   · `_UV0`, enteros de 32 bits partidos en dos, por `uv0.paso` más `uv0.origen` (extras de la malla). → float
//   · `_COL`, sRGB de 8 bits y alfa lineal; COLOR_0 tal cual en lo que brilla. → 16 bits lineales, como siempre
//   · `_LUZ`, luz por vértice: luminancia en log2 (64 pasos por diafragma) y dos cocientes de color. → float
import * as THREE from 'three/webgpu';

const LUMA = [0.2126, 0.7152, 0.0722];
export const LUZ = { min: -14, pasos: 64, tono: 32 }; // log2 más bajo, códigos por diafragma, códigos por diafragma del color

let _srgb = null;
const srgb16 = () => (_srgb ??= Uint16Array.from({ length: 256 }, (_, i) => {
  const c = i / 255;
  return Math.round((c <= 0.04045 ? c / 12.92 : ((c + 0.055) / 1.055) ** 2.4) * 65535);
}));

/** Matriz de enteros del atributo y dónde empieza cada vértice (los de meshopt vienen intercalados con relleno). */
const crudo = (a) => (a.isInterleavedBufferAttribute ? { q: a.data.array, paso: a.data.stride, off: a.offset } : { q: a.array, paso: a.itemSize, off: 0 });

/** Deja `mesh` como la que salió de Blender. Si no viene recodificada, no hace nada. */
export function restaura(mesh) {
  const cod = mesh.userData?.recod;
  if (!cod) return false;
  delete mesh.userData.recod;
  const g = mesh.geometry, at = g.attributes, n = at.position.count;
  {
    const { q, paso, off } = crudo(at.position);
    const f = at._fino && crudo(at._fino);
    const [ox, oy, oz] = mesh.position.toArray(), s = mesh.scale.x;
    const b = cod.fino || 0, u = 1 << b, m = u - 1;
    const p = new Float32Array(n * 3);
    for (let i = 0; i < n; i++) {
      const k = i * paso + off, w = f ? f.q[i * f.paso + f.off] : 0;
      p[i * 3] = (q[k] + (w & m) / u) * s + ox;
      p[i * 3 + 1] = (q[k + 1] + ((w >> b) & m) / u) * s + oy;
      p[i * 3 + 2] = (q[k + 2] + ((w >> (2 * b)) & m) / u) * s + oz;
    }
    g.setAttribute('position', new THREE.BufferAttribute(p, 3));
    g.deleteAttribute('_fino');
    mesh.position.set(0, 0, 0);
    mesh.scale.set(1, 1, 1);
    mesh.updateMatrix();
  }
  if (at.normal?.isInterleavedBufferAttribute) { // 4 componentes seguidos: la cuarta no se lee
    g.setAttribute('normal', new THREE.BufferAttribute(at.normal.data.array, at.normal.data.stride, true));
  }
  if (at._uv0) {
    const { q, paso, off } = crudo(at._uv0), { paso: s, origen: [ou, ov] } = cod.uv0;
    const p = new Float32Array(n * 2);
    for (let i = 0; i < n; i++) {
      const k = i * paso + off;
      p[i * 2] = (q[k] + q[k + 2] * 65536) * s + ou;
      p[i * 2 + 1] = (q[k + 1] + q[k + 3] * 65536) * s + ov;
    }
    g.setAttribute('uv', new THREE.BufferAttribute(p, 2));
    g.deleteAttribute('_uv0');
  }
  if (at._col) {
    const { q, paso, off } = crudo(at._col), L = srgb16();
    const p = new Uint16Array(n * 4);
    for (let i = 0; i < n; i++) {
      const k = i * paso + off;
      p[i * 4] = L[q[k]]; p[i * 4 + 1] = L[q[k + 1]]; p[i * 4 + 2] = L[q[k + 2]]; p[i * 4 + 3] = q[k + 3] * 257;
    }
    g.setAttribute('color', new THREE.BufferAttribute(p, 4, true));
    g.deleteAttribute('_col');
  }
  if (at._luz) {
    const { q, paso, off } = crudo(at._luz);
    const p = new Float32Array(n * 3);
    for (let i = 0; i < n; i++) {
      const k = i * paso + off;
      const y = q[k] + q[k + 1] * 256;
      if (!y) continue; // negro
      // r = R/G y b = B/G en log2; la luminancia fija G
      const r = 2 ** ((q[k + 2] - 128) / LUZ.tono), b = 2 ** ((q[k + 3] - 128) / LUZ.tono);
      const G = 2 ** (y / LUZ.pasos + LUZ.min) / (LUMA[0] * r + LUMA[1] + LUMA[2] * b);
      p[i * 3] = r * G; p[i * 3 + 1] = G; p[i * 3 + 2] = b * G;
    }
    g.setAttribute('_light', new THREE.BufferAttribute(p, 3));
    g.deleteAttribute('_luz');
  }
  g.boundingBox = g.boundingSphere = null;
  g.computeBoundingSphere();
  return true;
}
