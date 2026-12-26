// Consultas al BVH de colisión sin objetos intermedios. Dan lo mismo, bit a bit, que las de three-mesh-bvh (mismas operaciones y en el
// mismo orden), pero descartan antes los triángulos que no llegan a tocar: la malla sólida de un barrio pasa de 800.000 triángulos y una
// cápsula de persona entra en la caja de decenas de ellos para acabar tocando uno o dos. Además, cada personaje guarda copiados los
// triángulos que tiene a medio metro: mientras no salga de ahí no se vuelve a recorrer el árbol (un personaje hace de 2 a 20 consultas
// por fotograma, casi en el mismo sitio, y saltar por 35 MB de malla cuesta más que las cuentas).
//   const c = new Consultas(bvh)      → c.vale = false si el BVH no es el esperado (entonces se usa la biblioteca)
//   c.empuja(seg, radio, andando, suma, suelo, llano, quien)  → saca la cápsula de la malla (ver CollisionWorld.resolveCapsule); contactos
//   c.primero(rayo, lejos)            → choque más cercano: { distance, point, normal, faceIndex }, un objeto que se reutiliza
//   c.tapado(rayo, lejos)             → ¿hay algo antes de `lejos`? (acaba en el primero que encuentra)
import { Vector3 } from 'three/webgpu';
import { ExtendedTriangle } from 'three-mesh-bvh';

const HOJA = 0xffff;
const HOLGURA = 1e-6; // por el redondeo: lo que quede en la duda lo decide el cálculo exacto
const _pila = new Int32Array(256);
const _tri = new ExtendedTriangle();
const _punto = new Vector3(), _capsula = new Vector3(), _dir = new Vector3();
const _hit = { distance: 0, point: new Vector3(), normal: new Vector3(), faceIndex: 0 };

// ---- distancia de un triángulo a un segmento: ExtendedTriangle.closestPointToSegment con números sueltos. El estado va en un
// Float64Array porque cada decimal que se guarda en una variable de módulo o en un Vector3 reserva memoria.
const SX = 0, SY = 1, SZ = 2, EX = 3, EY = 4, EZ = 5; // extremos del segmento
const TX = 6, TY = 7, TZ = 8, CX = 9, CY = 10, CZ = 11, D2 = 12; // lo más cerca hasta ahora: punto del triángulo, del segmento y distancia²
const G = new Float64Array(13);

function apunta(tx, ty, tz, cx, cy, cz, q) { G[TX] = tx; G[TY] = ty; G[TZ] = tz; G[CX] = cx; G[CY] = cy; G[CZ] = cz; G[D2] = q; }

/** Un lado del triángulo contra el segmento. */
function lado(px, py, pz, qx, qy, qz) {
  const s0 = G[SX], s1 = G[SY], s2 = G[SZ], e0 = G[EX], e1 = G[EY], e2 = G[EZ];
  const v02x = px - s0, v02y = py - s1, v02z = pz - s2;
  const ax = qx - px, ay = qy - py, az = qz - pz;
  const bx = e0 - s0, by = e1 - s1, bz = e2 - s2;
  const d0232 = v02x * bx + v02y * by + v02z * bz, d3210 = bx * ax + by * ay + bz * az, d3232 = bx * bx + by * by + bz * bz;
  const d0210 = v02x * ax + v02y * ay + v02z * az, d1010 = ax * ax + ay * ay + az * az;
  const den = d1010 * d3232 - d3210 * d3210;
  const d = den !== 0 ? (d0232 * d3210 - d0210 * d3232) / den : 0;
  const e = (d0232 + d * d3210) / d3232;
  let tx, ty, tz, cx, cy, cz, k;
  if (d >= 0 && d <= 1) {
    if (e >= 0 && e <= 1) {
      tx = ax * d + px; ty = ay * d + py; tz = az * d + pz;
      cx = bx * e + s0; cy = by * e + s1; cz = bz * e + s2;
    } else {
      k = e < 0 ? 0 : 1;
      cx = bx * k + s0; cy = by * k + s1; cz = bz * k + s2;
      k = d1010 === 0 ? 0 : Math.max(0, Math.min(1, (ax * (cx - px) + ay * (cy - py) + az * (cz - pz)) / d1010));
      tx = ax * k + px; ty = ay * k + py; tz = az * k + pz;
    }
  } else if (e >= 0 && e <= 1) {
    k = d < 0 ? 0 : 1;
    tx = ax * k + px; ty = ay * k + py; tz = az * k + pz;
    k = d3232 === 0 ? 0 : Math.max(0, Math.min(1, (bx * (tx - s0) + by * (ty - s1) + bz * (tz - s2)) / d3232));
    cx = bx * k + s0; cy = by * k + s1; cz = bz * k + s2;
  } else {
    const lx = d < 0 ? px : qx, ly = d < 0 ? py : qy, lz = d < 0 ? pz : qz;
    const x = e < 0 ? s0 : e0, y = e < 0 ? s1 : e1, z = e < 0 ? s2 : e2;
    k = d1010 === 0 ? 0 : Math.max(0, Math.min(1, (ax * (x - px) + ay * (y - py) + az * (z - pz)) / d1010));
    const mx = ax * k + px, my = ay * k + py, mz = az * k + pz;
    k = d3232 === 0 ? 0 : Math.max(0, Math.min(1, (bx * (lx - s0) + by * (ly - s1) + bz * (lz - s2)) / d3232));
    const nx = bx * k + s0, ny = by * k + s1, nz = bz * k + s2;
    if ((mx - x) * (mx - x) + (my - y) * (my - y) + (mz - z) * (mz - z) <= (nx - lx) * (nx - lx) + (ny - ly) * (ny - ly) + (nz - lz) * (nz - lz)) {
      tx = mx; ty = my; tz = mz; cx = x; cy = y; cz = z;
    } else {
      tx = lx; ty = ly; tz = lz; cx = nx; cy = ny; cz = nz;
    }
  }
  const x = tx - cx, y = ty - cy, z = tz - cz, q = x * x + y * y + z * z;
  if (q < G[D2]) apunta(tx, ty, tz, cx, cy, cz, q);
}

/** Un extremo del segmento contra el triángulo entero (Triangle.closestPointToPoint). */
function extremo(x, y, z, ax, ay, az, bx, by, bz, cx, cy, cz) {
  const abx = bx - ax, aby = by - ay, abz = bz - az, acx = cx - ax, acy = cy - ay, acz = cz - az;
  let tx, ty, tz;
  const apx = x - ax, apy = y - ay, apz = z - az;
  const d1 = abx * apx + aby * apy + abz * apz, d2 = acx * apx + acy * apy + acz * apz;
  fuera: {
    if (d1 <= 0 && d2 <= 0) { tx = ax; ty = ay; tz = az; break fuera; }
    const bpx = x - bx, bpy = y - by, bpz = z - bz;
    const d3 = abx * bpx + aby * bpy + abz * bpz, d4 = acx * bpx + acy * bpy + acz * bpz;
    if (d3 >= 0 && d4 <= d3) { tx = bx; ty = by; tz = bz; break fuera; }
    const vc = d1 * d4 - d3 * d2;
    if (vc <= 0 && d1 >= 0 && d3 <= 0 && d1 - d3 > 0) { const v = d1 / (d1 - d3); tx = ax + abx * v; ty = ay + aby * v; tz = az + abz * v; break fuera; }
    const cpx = x - cx, cpy = y - cy, cpz = z - cz;
    const d5 = abx * cpx + aby * cpy + abz * cpz, d6 = acx * cpx + acy * cpy + acz * cpz;
    if (d6 >= 0 && d5 <= d6) { tx = cx; ty = cy; tz = cz; break fuera; }
    const vb = d5 * d2 - d1 * d6;
    if (vb <= 0 && d2 >= 0 && d6 <= 0) { const w = d2 / (d2 - d6); tx = ax + acx * w; ty = ay + acy * w; tz = az + acz * w; break fuera; }
    const va = d3 * d6 - d5 * d4;
    if (va <= 0 && d4 - d3 >= 0 && d5 - d6 >= 0) {
      const w = (d4 - d3) / ((d4 - d3) + (d5 - d6));
      tx = bx + (cx - bx) * w; ty = by + (cy - by) * w; tz = bz + (cz - bz) * w; break fuera;
    }
    const den = 1 / (va + vb + vc), v = vb * den, w = vc * den;
    tx = ax + abx * v + acx * w; ty = ay + aby * v + acy * w; tz = az + abz * v + acz * w;
  }
  const qx = x - tx, qy = y - ty, qz = z - tz, q = qx * qx + qy * qy + qz * qz;
  if (q < G[D2]) apunta(tx, ty, tz, x, y, z, q);
}

/** Hojas del BVH que rodean a un personaje, copiadas seguidas en memoria: [caja (6), cuántos triángulos, 9 números por triángulo]… */
class Zona {
  constructor() { this.x0 = this.y0 = this.z0 = Infinity; this.x1 = this.y1 = this.z1 = -Infinity; this.n = 0; this.vez = 0; this.d = new Float32Array(2048); }
  cabe(n) { if (n > this.d.length) { const d = new Float32Array(n * 1.5 | 0); d.set(this.d); this.d = d; } }
}
const MARGEN = 0.6, ALTO = 0.5; // m: lo que se recoge de más, para que la zona valga varios fotogramas (corriendo, unos 6)

export class Consultas {
  constructor(bvh) {
    const g = bvh.geometry, r = bvh._roots, p = g.attributes.position;
    this.vale = !!r && r.length === 1 && !bvh.indirect && !!g.index && !p.isInterleavedBufferAttribute && !p.normalized && p.itemSize === 3;
    if (!this.vale) return;
    this.f = new Float32Array(r[0]); // nodos: caja (6), hijo derecho o primer triángulo, eje o número de triángulos
    this.u = new Uint32Array(r[0]);
    this.p = p.array;
    this.i = g.index.array;
    this.zonas = new WeakMap(); // de quién → Zona
    this.suelta = new Zona();
    this.vez = 0; // cambia cuando se apaga o se enciende algún triángulo: las zonas recogidas antes ya no valen
    this.deSuelto = null; // por triángulo: 1 + el objeto suelto al que pertenece, 0 si es del mapa (lo pone CollisionWorld)
    this.recogidas = 0;
  }

  /** Zona de `quien` (cualquier objeto que dure lo que el personaje); sin él, una común que se rehace cuando hace falta. */
  zona(quien) {
    if (!quien) return this.suelta;
    let z = this.zonas.get(quien);
    if (!z) this.zonas.set(quien, (z = new Zona()));
    return z;
  }

  /** Hojas que tocan una caja, para quien quiera recorrerlas (el muñeco articulado): { n, d } con [caja 6, nº, 9 números por triángulo]… Se reutiliza. */
  cercanos(min, max) {
    const z = (this._suelta ??= new Zona());
    this._recoge(z, min.x, min.y, min.z, max.x, max.y, max.z);
    return z;
  }

  /** Como `cercanos`, sin los triángulos de los objetos que pueden moverse: de esos se encarga Sueltos. */
  fijos(min, max) {
    const z = (this._fija ??= new Zona());
    this._recoge(z, min.x, min.y, min.z, max.x, max.y, max.z, this.deSuelto);
    return z;
  }

  _recoge(z, x0, y0, z0, x1, y1, z1, sin = null) {
    const { f, u, p, i: ix } = this;
    z.vez = this.vez;
    z.x0 = x0; z.y0 = y0; z.z0 = z0; z.x1 = x1; z.y1 = y1; z.z1 = z1;
    this.recogidas++;
    let k = 0, n = 1;
    _pila[0] = 0;
    while (n) {
      const q = _pila[--n];
      if (q && (f[q + 3] < x0 || f[q] > x1 || f[q + 4] < y0 || f[q + 1] > y1 || f[q + 5] < z0 || f[q + 2] > z1)) continue;
      const w = u[q + 7];
      if (w >>> 16 !== HOJA) {
        _pila[n++] = q + u[q + 6] * 8; // el de la derecha, para después: los triángulos quedan en el orden de la malla
        _pila[n++] = q + 8;
        continue;
      }
      const cuantos = w & 0xffff;
      z.cabe(k + 7 + cuantos * 9);
      const d = z.d;
      if (q) { d[k] = f[q]; d[k + 1] = f[q + 1]; d[k + 2] = f[q + 2]; d[k + 3] = f[q + 3]; d[k + 4] = f[q + 4]; d[k + 5] = f[q + 5]; }
      else { d[k] = d[k + 1] = d[k + 2] = -Infinity; d[k + 3] = d[k + 4] = d[k + 5] = Infinity; }
      d[k + 6] = cuantos;
      const cab = k + 6;
      k += 7;
      if (sin) {
        for (let q3 = u[q + 6], fin = q3 + cuantos; q3 < fin; q3++) {
          if (sin[q3]) { d[cab]--; continue; }
          for (let t = q3 * 3; t < q3 * 3 + 3; t++, k += 3) { const v = ix[t] * 3; d[k] = p[v]; d[k + 1] = p[v + 1]; d[k + 2] = p[v + 2]; }
        }
        if (!d[cab]) k = cab - 6;
        continue;
      }
      for (let t = u[q + 6] * 3, fin = t + cuantos * 3; t < fin; t++, k += 3) { const v = ix[t] * 3; d[k] = p[v]; d[k + 1] = p[v + 1]; d[k + 2] = p[v + 2]; }
    }
    z.n = k;
  }

  /**
   * Saca la cápsula `seg` de los triángulos que pisa, de uno en uno: cada empujón mueve el segmento y el siguiente triángulo se mira ya
   * desde ahí. `andando`: el suelo transitable (normal por encima de `llano`) empuja solo hacia arriba y se apunta en `suelo`.
   */
  empuja(seg, radio, andando, suma, suelo, llano, quien = null) {
    const s = seg.start, e = seg.end;
    let s0 = (G[SX] = s.x), s1 = (G[SY] = s.y), s2 = (G[SZ] = s.z), e0 = (G[EX] = e.x), e1 = (G[EY] = e.y), e2 = (G[EZ] = e.z);
    // caja de la cápsula al empezar: decide qué hojas se miran y no cambia aunque la cápsula se mueva
    const x0 = Math.min(s0, e0) - radio, y0 = Math.min(s1, e1) - radio, z0 = Math.min(s2, e2) - radio;
    const x1 = Math.max(s0, e0) + radio, y1 = Math.max(s1, e1) + radio, z1 = Math.max(s2, e2) + radio;
    const Z = this.zona(quien);
    if (Z.vez !== this.vez || !(x0 >= Z.x0 && y0 >= Z.y0 && z0 >= Z.z0 && x1 <= Z.x1 && y1 <= Z.y1 && z1 <= Z.z1)) this._recoge(Z, x0 - MARGEN, y0 - ALTO, z0 - MARGEN, x1 + MARGEN, y1 + ALTO, z1 + MARGEN);
    const p = Z.d, total = Z.n;
    const r2 = radio * radio + HOLGURA, m = radio + HOLGURA;
    // y la de donde está ahora, que descarta triángulos
    let bx0 = x0 - HOLGURA, by0 = y0 - HOLGURA, bz0 = z0 - HOLGURA, bx1 = x1 + HOLGURA, by1 = y1 + HOLGURA, bz1 = z1 + HOLGURA;
    let contactos = 0;
    for (let q = 0; q < total;) {
      const primero = q + 7, sigue = primero + p[q + 6] * 9;
      const fuera = p[q + 3] < x0 || p[q] > x1 || p[q + 4] < y0 || p[q + 1] > y1 || p[q + 5] < z0 || p[q + 2] > z1;
      q = sigue;
      if (fuera) continue;
      for (let t = primero; t < sigue; t += 9) {
        const ax = p[t], bx = p[t + 3], cx = p[t + 6];
        if ((ax < bx0 && bx < bx0 && cx < bx0) || (ax > bx1 && bx > bx1 && cx > bx1)) continue;
        const az = p[t + 2], bz = p[t + 5], cz = p[t + 8];
        if ((az < bz0 && bz < bz0 && cz < bz0) || (az > bz1 && bz > bz1 && cz > bz1)) continue;
        const ay = p[t + 1], by = p[t + 4], cy = p[t + 7];
        if ((ay < by0 && by < by0 && cy < by0) || (ay > by1 && by > by1 && cy > by1)) continue;
        // los dos extremos, al mismo lado del plano y más lejos que el radio
        const ux = cx - bx, uy = cy - by, uz = cz - bz, vx = ax - bx, vy = ay - by, vz = az - bz;
        let nx = uy * vz - uz * vy, ny = uz * vx - ux * vz, nz = ux * vy - uy * vx;
        const nn = nx * nx + ny * ny + nz * nz;
        const g0 = nx * (s0 - ax) + ny * (s1 - ay) + nz * (s2 - az), g1 = nx * (e0 - ax) + ny * (e1 - ay) + nz * (e2 - az);
        if (g0 > 0 === g1 > 0 && nn > 1e-12 && Math.min(g0 * g0, g1 * g1) > r2 * nn) continue;

        // cálculo exacto
        if (nn > 0) { const k = 1 / Math.sqrt(nn); nx *= k; ny *= k; nz *= k; } else nx = ny = nz = 0;
        const cte = -(ax * nx + ay * ny + az * nz);
        let dist;
        if ((nx * s0 + ny * s1 + nz * s2 + cte) * (nx * e0 + ny * e1 + nz * e2 + cte) < 0) { // atraviesa el plano: raro, con la biblioteca
          _tri.a.set(ax, ay, az); _tri.b.set(bx, by, bz); _tri.c.set(cx, cy, cz);
          _tri.needsUpdate = true;
          dist = _tri.closestPointToSegment(seg, _punto, _capsula);
          apunta(_punto.x, _punto.y, _punto.z, _capsula.x, _capsula.y, _capsula.z, 0);
        } else {
          G[D2] = Infinity;
          lado(ax, ay, az, bx, by, bz);
          lado(bx, by, bz, cx, cy, cz);
          lado(cx, cy, cz, ax, ay, az);
          extremo(s0, s1, s2, ax, ay, az, bx, by, bz, cx, cy, cz);
          extremo(e0, e1, e2, ax, ay, az, bx, by, bz, cx, cy, cz);
          dist = Math.sqrt(G[D2]);
        }
        if (!(dist < radio)) continue;
        const hondo = radio - dist;
        _dir.set(G[CX] - G[TX], G[CY] - G[TY], G[CZ] - G[TZ]);
        if (_dir.lengthSq() < 1e-12) _dir.set(nx, ny, nz);
        else _dir.normalize();
        if (andando && _dir.y > llano) {
          const sube = hondo / _dir.y;
          s.y += sube;
          e.y += sube;
          suelo.add(_dir);
        } else {
          s.addScaledVector(_dir, hondo);
          e.addScaledVector(_dir, hondo);
        }
        suma.add(_dir);
        contactos++;
        s0 = G[SX] = s.x; s1 = G[SY] = s.y; s2 = G[SZ] = s.z; e0 = G[EX] = e.x; e1 = G[EY] = e.y; e2 = G[EZ] = e.z;
        bx0 = Math.min(s0, e0) - m; by0 = Math.min(s1, e1) - m; bz0 = Math.min(s2, e2) - m;
        bx1 = Math.max(s0, e0) + m; by1 = Math.max(s1, e1) + m; bz1 = Math.max(s2, e2) + m;
      }
    }
    return contactos;
  }

  /**
   * Rayo (dirección de longitud 1) contra la malla, por las dos caras. `primero`: el choque más cercano hasta `lejos`, en _hit (se
   * reutiliza en cada llamada), o null. `tapado`: true en cuanto aparece un choque a menos de `lejos`. `sin`: los triángulos marcados
   * ahí no cuentan (ver deSuelto).
   */
  primero(rayo, lejos, sin = null) { return this._rayo(rayo.origin, rayo.direction, lejos, false, sin) ? _hit : null; }
  tapado(rayo, lejos, sin = null) { return this._rayo(rayo.origin, rayo.direction, lejos, true, sin); }

  _rayo(o, d, lejos, basta, sin = null) {
    const { f, u, p, i: ix } = this;
    const ox = o.x, oy = o.y, oz = o.z, dx = d.x, dy = d.y, dz = d.z;
    const ix0 = 1 / dx, iy0 = 1 / dy, iz0 = 1 / dz;
    // ejes permutados y sesgo del rayo (Woop, Benthin y Wald 2013, como Ray.intersectTriangle)
    const adx = Math.abs(dx), ady = Math.abs(dy), adz = Math.abs(dz);
    let kx, ky, kz;
    if (adx >= ady && adx >= adz) { kz = 0; if (dx >= 0) { kx = 1; ky = 2; } else { kx = 2; ky = 1; } }
    else if (ady >= adz) { kz = 1; if (dy >= 0) { kx = 2; ky = 0; } else { kx = 0; ky = 2; } }
    else { kz = 2; if (dz >= 0) { kx = 0; ky = 1; } else { kx = 1; ky = 0; } }
    const dkz = kz === 0 ? dx : kz === 1 ? dy : dz;
    if (dkz === 0) return false;
    const sx = (kx === 0 ? dx : kx === 1 ? dy : dz) / dkz, sy = (ky === 0 ? dx : ky === 1 ? dy : dz) / dkz, sz = 1 / dkz;
    const okx = kx === 0 ? ox : kx === 1 ? oy : oz, oky = ky === 0 ? ox : ky === 1 ? oy : oz, okz = kz === 0 ? ox : kz === 1 ? oy : oz;
    let mejor = Infinity, tri = -1, mt = 0, n = 1;
    _pila[0] = 0;
    while (n) {
      const q = _pila[--n];
      // caja del nodo (los NaN salen de 0 × infinito, con el rayo justo en el borde de la caja)
      let t0, t1, a, b;
      if (ix0 >= 0) { t0 = (f[q] - ox) * ix0; t1 = (f[q + 3] - ox) * ix0; } else { t0 = (f[q + 3] - ox) * ix0; t1 = (f[q] - ox) * ix0; }
      if (iy0 >= 0) { a = (f[q + 1] - oy) * iy0; b = (f[q + 4] - oy) * iy0; } else { a = (f[q + 4] - oy) * iy0; b = (f[q + 1] - oy) * iy0; }
      if (t0 > b || a > t1) continue;
      if (a > t0 || t0 !== t0) t0 = a;
      if (b < t1 || t1 !== t1) t1 = b;
      if (iz0 >= 0) { a = (f[q + 2] - oz) * iz0; b = (f[q + 5] - oz) * iz0; } else { a = (f[q + 5] - oz) * iz0; b = (f[q + 2] - oz) * iz0; }
      if (t0 > b || a > t1) continue;
      if (a > t0 || t0 !== t0) t0 = a;
      if (b < t1 || t1 !== t1) t1 = b;
      if (!(t0 <= lejos && t1 >= 0) || t0 > mejor + 1e-6) continue;
      const w = u[q + 7];
      if (w >>> 16 !== HOJA) {
        const der = q + u[q + 6] * 8, eje = w & 3;
        if ((eje === 0 ? dx : eje === 1 ? dy : dz) >= 0) { _pila[n++] = der; _pila[n++] = q + 8; } else { _pila[n++] = q + 8; _pila[n++] = der; }
        continue;
      }
      for (let t = u[q + 6] * 3, fin = t + (w & 0xffff) * 3; t < fin; t += 3) {
        const A = ix[t] * 3, B = ix[t + 1] * 3, C = ix[t + 2] * 3;
        const akz = p[A + kz] - okz, bkz = p[B + kz] - okz, ckz = p[C + kz] - okz;
        const ax = p[A + kx] - okx - sx * akz, ay = p[A + ky] - oky - sy * akz;
        const bx = p[B + kx] - okx - sx * bkz, by = p[B + ky] - oky - sy * bkz;
        const cx = p[C + kx] - okx - sx * ckz, cy = p[C + ky] - oky - sy * ckz;
        const U = cx * by - cy * bx, V = ax * cy - ay * cx, Q = bx * ay - by * ax;
        if ((U < 0 || V < 0 || Q < 0) && (U > 0 || V > 0 || Q > 0)) continue;
        const det = U + V + Q;
        if (det === 0) continue;
        const te = sz * (U * akz + V * bkz + Q * ckz);
        if (det > 0 ? te < 0 : te > 0) continue;
        const k = te / det, x = ox - (ox + dx * k), y = oy - (oy + dy * k), z = oz - (oz + dz * k);
        const dist = Math.sqrt(x * x + y * y + z * z);
        if (sin !== null && dist <= lejos && sin[t / 3]) continue;
        if (basta) { if (dist < lejos) return true; continue; }
        if (dist <= lejos && dist < mejor) { mejor = dist; tri = t; mt = k; }
      }
    }
    if (tri < 0) return false;
    _hit.distance = mejor;
    _hit.point.set(ox + dx * mt, oy + dy * mt, oz + dz * mt);
    _hit.faceIndex = tri / 3;
    const A = ix[tri] * 3, B = ix[tri + 1] * 3, C = ix[tri + 2] * 3;
    _hit.normal.set(p[C] - p[B], p[C + 1] - p[B + 1], p[C + 2] - p[B + 2]).cross(_punto.set(p[A] - p[B], p[A + 1] - p[B + 1], p[A + 2] - p[B + 2]));
    const l = _hit.normal.lengthSq();
    if (l > 0) _hit.normal.multiplyScalar(1 / Math.sqrt(l)); else _hit.normal.set(0, 0, 0);
    return true;
  }
}
