// ¿Hay demasiada planta entre dos puntos para verse? Las hojas no paran las balas ni están en la colisión: sin esto, un compañero detrás
// de una mata cerrada seguía marcado. De cada especie se guarda cuánta hoja hay alrededor del tronco (en anillos y alturas, sacado de su
// modelo) y el rayo suma lo que atraviesa. Se prepara una vez por partida, con la pantalla de carga delante.
//   const f = new Follaje(world); f.tapa(ojo, punto)
import * as THREE from 'three/webgpu';

const ANILLOS = 6, PISOS = 8;
const BAJA = 1.1; // m: por debajo no tapan a nadie
const PASO = 0.3; // m entre muestras dentro de una planta
const TOPE = 3.5; // espesor con el que de un soldado ya no asoma ni la cuarta parte (comparado con capturas, con él y sin él)
const _a = new THREE.Vector3(), _b = new THREE.Vector3(), _c = new THREE.Vector3();
const _hecha = new WeakMap(); // geometría → especie

/** Reparto de la hoja de una especie a partir de las mallas de su modelo fino. */
function especie(mallas) {
  const clave = mallas[0].geometry;
  if (_hecha.has(clave)) return _hecha.get(clave);
  const tris = []; // radio, altura y superficie de cada triángulo
  let R = 0, y0 = Infinity, y1 = -Infinity;
  for (const o of mallas) {
    const g = o.geometry, p = g.attributes.position, ix = g.index, m = o.userData.local, n = ix ? ix.count : p.count;
    const lee = (v, i) => v.fromBufferAttribute(p, ix ? ix.getX(i) : i).applyMatrix4(m);
    for (let i = 0; i + 2 < n; i += 3) {
      lee(_a, i); lee(_b, i + 1); lee(_c, i + 2);
      const x = (_a.x + _b.x + _c.x) / 3, y = (_a.y + _b.y + _c.y) / 3, r = Math.hypot(x, (_a.z + _b.z + _c.z) / 3);
      tris.push(r, y, _b.sub(_a).cross(_c.sub(_a)).length() / 2);
      R = Math.max(R, r); y0 = Math.min(y0, y); y1 = Math.max(y1, y);
    }
  }
  const alto = y1 - y0, e = { R: R + 1e-3, y0, alto: alto + 1e-3, d: new Float32Array(ANILLOS * PISOS) };
  for (let i = 0; i < tris.length; i += 3) e.d[Math.floor((tris[i] / e.R) * ANILLOS) * PISOS + Math.floor(((tris[i + 1] - y0) / e.alto) * PISOS)] += tris[i + 2];
  for (let k = 0; k < ANILLOS; k++) {
    const vol = (Math.PI * (2 * k + 1) * (e.R / ANILLOS) ** 2 * e.alto) / PISOS;
    // de canto y de cara, una hoja tapa de media la mitad de lo que mide, y la mitad de su tarjeta es hueco
    for (let j = 0; j < PISOS; j++) e.d[k * PISOS + j] *= 0.27 / vol;
  }
  _hecha.set(clave, e);
  return e;
}

export class Follaje {
  constructor(world) {
    this.plantas = []; // { e: especie, x, y, z, s: escala, L, k: cuál es entre las de su modelo (props.js) }
    const zona = world?.bounds && new THREE.Box3().copy(world.bounds).expandByScalar(1); // las de fuera no se interponen entre dos que juegan
    for (const L of world?.root?.getObjectByName('kit-props')?.userData.plantas || []) {
      if (!L.sets[0]?.some((o) => o.userData.isFoliage) && !/^prickly_pear/.test(L.items[0].id)) continue; // la chumbera es toda pala, sin hojas
      const e = especie(L.sets[0]);
      for (let k = 0; k < L.matrices.length; k++) {
        const q = L.matrices[k].elements, s = Math.hypot(q[0], q[1], q[2]);
        if (e.alto * s < BAJA) continue;
        const R = e.R * s;
        if (zona && (q[12] < zona.min.x - R || q[12] > zona.max.x + R || q[14] < zona.min.z - R || q[14] > zona.max.z + R)) continue;
        this.plantas.push({ e, x: q[12], y: q[13], z: q[14], s, L, k });
      }
    }
  }

  /** Espesor de planta entre dos puntos (0 = despejado); deja de contar al llegar a `tope`. */
  espesor(a, b, tope = Infinity) {
    const dx = b.x - a.x, dy = b.y - a.y, dz = b.z - a.z, h2 = dx * dx + dz * dz + 1e-6, largo = Math.sqrt(h2 + dy * dy);
    let suma = 0;
    for (const { e, x, y, z, s, L, k: i0 } of this.plantas) {
      if (L.fuera?.[i0]) continue; // la han roto
      const px = x - a.x, pz = z - a.z, R = e.R * s, t = (px * dx + pz * dz) / h2;
      const q2 = R * R - (px - t * dx) ** 2 - (pz - t * dz) ** 2;
      if (q2 <= 0) continue;
      const medio = Math.sqrt(q2 / h2), t0 = Math.max(0, t - medio), t1 = Math.min(1, t + medio);
      if (t1 <= t0) continue;
      const n = Math.ceil(((t1 - t0) * largo) / PASO), paso = (t1 - t0) / n;
      for (let i = 0; i < n; i++) {
        const u = t0 + (i + 0.5) * paso, j = Math.floor((((a.y + dy * u - y) / s - e.y0) / e.alto) * PISOS);
        if (j < 0 || j >= PISOS) continue;
        const k = Math.min(ANILLOS - 1, Math.floor((Math.hypot(px - dx * u, pz - dz * u) / R) * ANILLOS));
        suma += (e.d[k * PISOS + j] * paso * largo) / s;
      }
      if (suma >= tope) break;
    }
    return suma;
  }

  tapa(a, b) { return this.espesor(a, b, TOPE) >= TOPE; }
}
