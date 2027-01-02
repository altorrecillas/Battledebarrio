// Objetos sueltos del escenario (sillas, mesas, cajas, bombonas, macetas…): sólidos rígidos con cálculo propio contra la malla de colisión.
//
//   const sueltos = new Sueltos(collision, { tope: 40 });
//   const n = sueltos.registra([{ id, pos, yaw, scale, up }…])   al cargar el mapa; cada objeto se nombra luego por su orden en la lista
//   sueltos.calienta()                                           detrás de la pantalla de carga: reserva la memoria
//   sueltos.tiro(i, punto, dir, impulso)      N·s; punto en el mundo
//   sueltos.onda(centro, { radio, fuerza })   explosión: empuja lo que tenga a la vista
//   sueltos.gente(k, pies, velocidad, radio, alto)   persona k (0…): aparta lo que toca; despierta lo que esté en su camino
//   sueltos.pasa(pies, velocidad, radio, alto)       lo mismo sin número de persona, y frena a quien empuja (lo llama CollisionWorld.moveCharacter)
//   sueltos.update(dt) → true mientras algo se mueva             pasos fijos de 1/60 s; sin nada despierto no hace nada
//   sueltos.matriz(i, destino, desde)         matriz de mundo del modelo, interpolada entre los dos últimos pasos
//   sueltos.rayo(origen, dir, lejos)          balas contra lo que ya no está en su sitio: { i, distance, point, normal } o null
//   sueltos.cual(punto)                       objeto en su sitio al que ha dado una bala que ha chocado con la malla fija
//   sueltos.choca(pies, radio, alto)          saca a una persona de lo pesado que ya no está en su sitio
//   sueltos.vuelve()                          fin de ronda: todo a su sitio
//   sueltos.alDespertar(i, primera) · alDormir(i) · golpes (n, i, x, y, z, fuerza)   avisos
//
// Con CollisionWorld: `collision.sueltos = sueltos` y `registra` antes de loadKitProps (que apunta de quién es cada triángulo) y de finalize. Al dejar su
// sitio, los triángulos del objeto se apagan en la malla (alza) y al volver se encienden (posa); balas, visión y personajes ya cuentan con lo movido.
// La explosión: sueltos.onda(centro, { tapado: (a, b) => collision.tapaMapa(a, b) }). El tiro: collision.raycast devuelve en `suelto` a quién ha dado.
//
// Nada se crea al jugar: los datos de todos los objetos están en vectores planos y «despertar» es apuntarse en una lista.
// Cada paso: se buscan los contactos una vez (con los que aún no se tocan pero podrían, para que nada atraviese una pared), y se resuelven con
// cuatro subpasos de muelles amortiguados y arranque con lo del paso anterior (Catto, «Solver2D», 2024): es lo que deja quieta una pila.
// Los grupos que se tocan se duermen juntos. Sin asignaciones: los decimales van en vectores tipados y las funciones solo reciben enteros
// (un decimal guardado en una variable de módulo o pasado a otra función puede reservar memoria).
import { FORMAS } from './formasSueltas.js';

const G = 9.81, PASO = 1 / 60, SUBPASOS = 4, H = PASO / SUBPASOS;
const CAJA = 0, TRONCO = 1, BOLA = 2;
const MAXP = 5, NF = 12; // piezas por objeto; números por pieza de la forma: tipo, centro (3), mitades (3), r abajo, r arriba, -, -, -
const NW = 16; // pieza en el mundo: centro (3), mitades (3), r abajo, r arriba, tipo, caja (6), -
const NT = 17, MAXT = 512; // triángulo: a (3) b (3) c (3) n (3) d, d00 d01 d11 1/den
const NC = 72, MAXC = 1200; // contacto
const NK = 7, MAXK = 480; // candidato a contacto: punto (3), normal (3), separación
const VMAX = 20, WMAX = 22;
const PESA = 90; // kg: hasta aquí, una persona que empuja lo despierta
const HOLGA = 0.004; // m: lo que se deja hundido para que el apoyo no parpadee
const CELDA = 2.5, NG = 1024;
const T_DORMIR = 0.35; // s quieto antes de dormirse
const MAXQ = 64;
export const EN_SU_SITIO = 0, DESPIERTO = 1, MOVIDO = 2, QUITADO = 3;

// muelles de los contactos (frecuencia, amortiguación → sesgo, masa, fuga)
const muelle = (hz, z) => { const w = 2 * Math.PI * hz, a1 = 2 * z + H * w, a2 = H * w * a1, a3 = 1 / (1 + a2); return [w / a1, a2 * a3, a3]; };
const [KB, KM, KI] = muelle(30, 10), [KBS, KMS, KIS] = muelle(60, 10); // entre objetos y contra el mundo
const EMPUJE = 2.2; // m/s: a lo más, lo que se saca una penetración

// ---- mesa de trabajo (compartida: los pasos no se cruzan)
const X = new Float64Array(24); // 0 margen · 1-3 centro de masas del objeto en curso · 4-6 velocidad de aproximación… (ver usos)
const K = new Float64Array(MAXK * NK); // candidatos
const N = new Int32Array(8); // 0 candidatos · 3 triángulos en LISTA · 4 cara que se toca (1 la de la normal, −1 la de detrás)
const L = new Float64Array(9); // triángulo en los ejes de la caja
const PA = new Float64Array(16 * 3), PB = new Float64Array(16 * 3); // polígonos al recortar
const CP = new Float64Array(6);
const LISTA = new Int16Array(MAXT), USADO = new Uint8Array(MAXK), GRUPO = new Int16Array(MAXK), VEC = new Int16Array(256);
const RQ = new Float64Array(9);
const HM = new Int32Array(4096), HN = new Int32Array(MAXT * 3), HX = new Float64Array(MAXT * 3 * 3);
const de = { x: 0, y: 0, z: 0 }, hacia = { x: 0, y: 0, z: 0 };
const caja = { min: { x: 0, y: 0, z: 0 }, max: { x: 0, y: 0, z: 0 } };

function ejes(Q, q, R, r) { // columnas de la matriz: eje X, eje Y, eje Z
  const x = Q[q], y = Q[q + 1], z = Q[q + 2], w = Q[q + 3];
  R[r] = 1 - 2 * (y * y + z * z); R[r + 1] = 2 * (x * y + w * z); R[r + 2] = 2 * (x * z - w * y);
  R[r + 3] = 2 * (x * y - w * z); R[r + 4] = 1 - 2 * (x * x + z * z); R[r + 5] = 2 * (y * z + w * x);
  R[r + 6] = 2 * (x * z + w * y); R[r + 7] = 2 * (y * z - w * x); R[r + 8] = 1 - 2 * (x * x + y * y);
}

/** ¿Cae X[7..9] dentro del triángulo (proyectado en su plano)? */
function dentro(T, o) {
  const vx = X[7] - T[o], vy = X[8] - T[o + 1], vz = X[9] - T[o + 2];
  const e1x = T[o + 3] - T[o], e1y = T[o + 4] - T[o + 1], e1z = T[o + 5] - T[o + 2], e2x = T[o + 6] - T[o], e2y = T[o + 7] - T[o + 1], e2z = T[o + 8] - T[o + 2];
  const a = vx * e1x + vy * e1y + vz * e1z, b = vx * e2x + vy * e2y + vz * e2z;
  const u = (T[o + 15] * a - T[o + 14] * b) * T[o + 16], v = (T[o + 13] * b - T[o + 14] * a) * T[o + 16];
  return u >= -1e-4 && v >= -1e-4 && u + v <= 1.0001;
}

/** Cara del triángulo por la que se le toca: 1 la de su normal, −1 la otra. Manda el centro de la pieza, salvo que la recta que lo une con el
 *  centro de masas atraviese el triángulo: entonces la pieza se ha pasado de lado y la buena es la del centro de masas. */
function lado(T, o, PW, w) {
  const nx = T[o + 9], ny = T[o + 10], nz = T[o + 11], d = T[o + 12];
  const dc = nx * PW[w] + ny * PW[w + 1] + nz * PW[w + 2] - d, dq = nx * X[1] + ny * X[2] + nz * X[3] - d;
  if (dc >= 0 === dq >= 0) return dc >= 0 ? 1 : -1;
  const u = dq / (dq - dc);
  X[7] = X[1] + (PW[w] - X[1]) * u; X[8] = X[2] + (PW[w + 1] - X[2]) * u; X[9] = X[3] + (PW[w + 2] - X[3]) * u;
  return dentro(T, o) === dc >= 0 ? -1 : 1;
}

/** Contactos con una cara vista por detrás (los últimos de K, desde `k`): si entre ella y el centro de masas hay otra superficie, es una pata que se ha
 *  colado en un macizo y toca la tapa por dentro. No vale: hundiría la pieza en el suelo; la saca el costado por el que entró. */
function sinDetras(T, k) {
  const n = N[3], qx = X[1], qy = X[2], qz = X[3];
  let m = k;
  for (let c = k; c < N[0]; c++) {
    const a = c * NK, h0 = K[a + 6], dx = (K[a] - K[a + 3] * h0 - qx) * 0.96, dy = (K[a + 1] - K[a + 4] * h0 - qy) * 0.96, dz = (K[a + 2] - K[a + 5] * h0 - qz) * 0.96; // hasta casi su cara
    let tapa = false;
    for (let l = 0; l < n && !tapa; l++) {
      const o = LISTA[l] * NT, nx = T[o + 9], ny = T[o + 10], nz = T[o + 11], h = nx * qx + ny * qy + nz * qz - T[o + 12], v = nx * dx + ny * dy + nz * dz;
      if (h > 0 === h + v > 0) continue;
      const u = -h / v;
      X[7] = qx + dx * u; X[8] = qy + dy * u; X[9] = qz + dz * u;
      tapa = dentro(T, o);
    }
    if (tapa) continue;
    if (m !== c) { const b = m * NK; for (let e = 0; e < NK; e++) K[b + e] = K[a + e]; }
    m++;
  }
  N[0] = m;
}

/** Recorta el polígono de `n` puntos de A con el semiplano X[10]·x + X[11]·y + X[12]·z ≥ X[13] y lo deja en B. Devuelve cuántos quedan. */
function recorta(A, n, B) {
  const px = X[10], py = X[11], pz = X[12], c = X[13];
  let m = 0;
  for (let i = 0; i < n; i++) {
    const a = i * 3, b = (i + 1 === n ? 0 : i + 1) * 3;
    const da = px * A[a] + py * A[a + 1] + pz * A[a + 2] - c, db = px * A[b] + py * A[b + 1] + pz * A[b + 2] - c;
    if (da >= 0) { B[m * 3] = A[a]; B[m * 3 + 1] = A[a + 1]; B[m * 3 + 2] = A[a + 2]; m++; }
    if (da >= 0 !== db >= 0) { const t = da / (da - db); B[m * 3] = A[a] + (A[b] - A[a]) * t; B[m * 3 + 1] = A[a + 1] + (A[b + 1] - A[a + 1]) * t; B[m * 3 + 2] = A[a + 2] + (A[b + 2] - A[a + 2]) * t; m++; }
  }
  return m;
}

/** Caja contra triángulo: eje de separación y recorte de caras. act: aristas vivas del triángulo (bits 0-2 por la cara de la normal, 3-5 por la otra). */
function cajaTri(T, o, act, PW, w, R, r) {
  const mg = X[0], s = (N[4] = lado(T, o, PW, w));
  const nx = T[o + 9] * s, ny = T[o + 10] * s, nz = T[o + 11] * s;
  const cx = PW[w], cy = PW[w + 1], cz = PW[w + 2], h0 = PW[w + 3], h1 = PW[w + 4], h2 = PW[w + 5];
  const dc = nx * cx + ny * cy + nz * cz - T[o + 12] * s;
  const xx = R[r], xy = R[r + 1], xz = R[r + 2], yx = R[r + 3], yy = R[r + 4], yz = R[r + 5], zx = R[r + 6], zy = R[r + 7], zz = R[r + 8];
  const n0 = nx * xx + ny * xy + nz * xz, n1 = nx * yx + ny * yy + nz * yz, n2 = nx * zx + ny * zy + nz * zz;
  const a0 = n0 < 0 ? -n0 : n0, a1 = n1 < 0 ? -n1 : n1, a2 = n2 < 0 ? -n2 : n2;
  const sepN = dc - (h0 * a0 + h1 * a1 + h2 * a2);
  if (sepN > mg) return;
  for (let k = 0; k < 9; k += 3) { const x = T[o + k] - cx, y = T[o + k + 1] - cy, z = T[o + k + 2] - cz; L[k] = x * xx + y * xy + z * xz; L[k + 1] = x * yx + y * yy + z * yz; L[k + 2] = x * zx + y * zy + z * zz; }
  // caras de la caja
  let sepF = -1e9, eF = 0, sF = 1;
  for (let i = 0; i < 3; i++) {
    const a = L[i], b = L[i + 3], c = L[i + 6], h = PW[w + 3 + i];
    const mn = a < b ? (a < c ? a : c) : b < c ? b : c, mx = a > b ? (a > c ? a : c) : b > c ? b : c;
    const p = mn - h, q = -h - mx, ni = i === 0 ? n0 : i === 1 ? n1 : n2; // el triángulo, hacia + o hacia −
    if (p > mg || q > mg) return;
    if (p > sepF && ni < 0.1) { sepF = p; eF = i; sF = -1; } // sin empujar nunca hacia el revés del triángulo (un palé hundido en la cuesta acababa debajo)
    if (q > sepF && ni > -0.1) { sepF = q; eF = i; sF = 1; }
  }
  // aristas
  let sepE = -1e9, eT = 0, eC = 0, d0 = 0, d1 = 0, d2 = 0;
  for (let j = 0; j < 3; j++) {
    const p = j * 3, q = j === 2 ? 0 : p + 3, f = j === 0 ? 6 : p - 3; // arista p→q y el vértice de enfrente
    const ex = L[q] - L[p], ey = L[q + 1] - L[p + 1], ez = L[q + 2] - L[p + 2], ee = ex * ex + ey * ey + ez * ez;
    for (let i = 0; i < 3; i++) {
      let lx, ly, lz;
      if (i === 0) { lx = 0; ly = ez; lz = -ey; } else if (i === 1) { lx = -ez; ly = 0; lz = ex; } else { lx = ey; ly = -ex; lz = 0; }
      const l2 = lx * lx + ly * ly + lz * lz;
      if (l2 < 1e-4 * ee) continue;
      const k = 1 / Math.sqrt(l2); lx *= k; ly *= k; lz *= k;
      const a = lx * L[p] + ly * L[p + 1] + lz * L[p + 2], b = lx * L[f] + ly * L[f + 1] + lz * L[f + 2];
      const rb = h0 * (lx < 0 ? -lx : lx) + h1 * (ly < 0 ? -ly : ly) + h2 * (lz < 0 ? -lz : lz);
      const mn = a < b ? a : b, mx = a > b ? a : b;
      const u = mn - rb, v = -rb - mx;
      if (u > mg || v > mg) return;
      const cn = lx * n0 + ly * n1 + lz * n2;
      if (u > sepE && cn < 0.1) { sepE = u; eT = j; eC = i; d0 = -lx; d1 = -ly; d2 = -lz; }
      if (v > sepE && cn > -0.1) { sepE = v; eT = j; eC = i; d0 = lx; d1 = ly; d2 = lz; }
    }
  }
  let modo = 0, sep = sepN; // 0 cara del triángulo · 1 cara de la caja · 2 arista con arista
  if (sepF > sep + 0.003) { modo = 1; sep = sepF; }
  if (sepE > sep + 0.003) modo = 2;
  if (modo) {
    if (modo === 1) { d0 = eF === 0 ? sF : 0; d1 = eF === 1 ? sF : 0; d2 = eF === 2 ? sF : 0; }
    const cs = d0 * n0 + d1 * n1 + d2 * n2;
    if (cs > 0.985) modo = 0;
    else { // solo valen las aristas que sobresalen; en las de en medio de un suelo, la buena es la normal de la cara
      const viva = s > 0 ? act & 7 : act >> 3;
      let bien;
      if (modo === 2) bien = viva >> eT & 1;
      else {
        const p0 = d0 * L[0] + d1 * L[1] + d2 * L[2], p1 = d0 * L[3] + d1 * L[4] + d2 * L[5], p2 = d0 * L[6] + d1 * L[7] + d2 * L[8];
        const m = Math.max(p0, p1, p2) - 0.003, v0 = p0 >= m, v1 = p1 >= m, v2 = p2 >= m;
        if (v0 && v1 && v2) bien = 1;
        else if (v0 && v1) bien = viva & 1; else if (v1 && v2) bien = viva & 2; else if (v2 && v0) bien = viva & 4;
        else bien = v0 ? viva & 5 : v1 ? viva & 3 : viva & 6;
      }
      if (!bien) modo = 0;
    }
  }
  let q = N[0];
  if (modo === 0) {
    // cara de la caja que mira al triángulo, recortada por sus tres lados
    const e = a0 > a1 ? (a0 > a2 ? 0 : 2) : a1 > a2 ? 1 : 2, u = e === 2 ? 0 : e + 1, v = e === 0 ? 2 : e - 1;
    const en = e === 0 ? n0 : e === 1 ? n1 : n2, c = (en > 0 ? -1 : 1) * PW[w + 3 + e], hu = PW[w + 3 + u], hv = PW[w + 3 + v];
    PA[e] = PA[3 + e] = PA[6 + e] = PA[9 + e] = c;
    PA[u] = -hu; PA[v] = -hv; PA[3 + u] = hu; PA[3 + v] = -hv; PA[6 + u] = hu; PA[6 + v] = hv; PA[9 + u] = -hu; PA[9 + v] = hv;
    let n = 4, A = PA, B = PB;
    for (let j = 0; j < 3 && n; j++) {
      const p = j * 3, t = j === 2 ? 0 : p + 3, ex = L[t] - L[p], ey = L[t + 1] - L[p + 1], ez = L[t + 2] - L[p + 2];
      const mx = (n1 * ez - n2 * ey) * s, my = (n2 * ex - n0 * ez) * s, mz = (n0 * ey - n1 * ex) * s;
      X[10] = mx; X[11] = my; X[12] = mz; X[13] = mx * L[p] + my * L[p + 1] + mz * L[p + 2] - 1e-7;
      n = recorta(A, n, B);
      const t2 = A; A = B; B = t2;
    }
    for (let k = 0; k < n && q < MAXK; k++) {
      const x = A[k * 3], y = A[k * 3 + 1], z = A[k * 3 + 2], d = n0 * x + n1 * y + n2 * z + dc;
      if (d > mg) continue;
      const g = q++ * NK;
      K[g] = cx + xx * x + yx * y + zx * z; K[g + 1] = cy + xy * x + yy * y + zy * z; K[g + 2] = cz + xz * x + yz * y + zz * z; K[g + 3] = nx; K[g + 4] = ny; K[g + 5] = nz; K[g + 6] = d;
    }
  } else if (modo === 1) {
    // el triángulo, recortado por los cuatro lados de la cara de la caja
    let n = 3, A = PA, B = PB;
    for (let k = 0; k < 9; k++) PA[k] = L[k];
    for (let i = 0; i < 3 && n; i++) {
      if (i === eF) continue;
      for (let g = -1; g < 2 && n; g += 2) { X[10] = X[11] = X[12] = 0; X[10 + i] = g; X[13] = -PW[w + 3 + i]; n = recorta(A, n, B); const t2 = A; A = B; B = t2; }
    }
    const h = PW[w + 3 + eF], wx = R[r + eF * 3] * sF, wy = R[r + eF * 3 + 1] * sF, wz = R[r + eF * 3 + 2] * sF;
    for (let k = 0; k < n && q < MAXK; k++) {
      const x = A[k * 3], y = A[k * 3 + 1], z = A[k * 3 + 2], d = -h - sF * A[k * 3 + eF];
      if (d > mg) continue;
      const g = q++ * NK;
      K[g] = cx + xx * x + yx * y + zx * z; K[g + 1] = cy + xy * x + yy * y + zy * z; K[g + 2] = cz + xz * x + yz * y + zz * z; K[g + 3] = wx; K[g + 4] = wy; K[g + 5] = wz; K[g + 6] = d;
    }
  } else if (q < MAXK) {
    // punto de la arista del triángulo más cercano a la de la caja
    const p = eT * 3, t = eT === 2 ? 0 : p + 3;
    const ex = L[t] - L[p], ey = L[t + 1] - L[p + 1], ez = L[t + 2] - L[p + 2];
    const bx = eC === 0 ? 0 : d0 > 0 ? -h0 : h0, by = eC === 1 ? 0 : d1 > 0 ? -h1 : h1, bz = eC === 2 ? 0 : d2 > 0 ? -h2 : h2; // arista de la caja: pasa por aquí, según eC
    const wx = L[p] - bx, wy = L[p + 1] - by, wz = L[p + 2] - bz, b = eC === 0 ? ex : eC === 1 ? ey : ez, d = eC === 0 ? wx : eC === 1 ? wy : wz;
    const a = ex * ex + ey * ey + ez * ez, e = ex * wx + ey * wy + ez * wz, den = a - b * b;
    let u = den > 1e-9 ? (b * d - e) / den : 0; u = u < 0 ? 0 : u > 1 ? 1 : u;
    const x = L[p] + ex * u, y = L[p + 1] + ey * u, z = L[p + 2] + ez * u, g = q++ * NK;
    K[g] = cx + xx * x + yx * y + zx * z; K[g + 1] = cy + xy * x + yy * y + zy * z; K[g + 2] = cz + xz * x + yz * y + zz * z;
    K[g + 3] = xx * d0 + yx * d1 + zx * d2; K[g + 4] = xy * d0 + yy * d1 + zy * d2; K[g + 5] = xz * d0 + yz * d1 + zz * d2; K[g + 6] = sepE;
  }
  N[0] = q;
}

/** Cilindro o cono truncado contra triángulo: puntos del canto que miran al plano, y las aristas vivas contra el costado y contra las tapas. */
function troncoTri(T, o, act, PW, w, R, r) {
  const mg = X[0], s = (N[4] = lado(T, o, PW, w));
  const nx = T[o + 9] * s, ny = T[o + 10] * s, nz = T[o + 11] * s;
  const cx = PW[w], cy = PW[w + 1], cz = PW[w + 2], h = PW[w + 4], r0 = PW[w + 6], r1 = PW[w + 7];
  const ax = R[r + 3], ay = R[r + 4], az = R[r + 5]; // eje
  const an = ax * nx + ay * ny + az * nz, dc = nx * cx + ny * cy + nz * cz - T[o + 12] * s;
  const per = Math.sqrt(Math.max(0, 1 - an * an));
  const s0 = dc - an * h - r0 * per, s1 = dc + an * h - r1 * per; // canto más bajo de cada tapa
  if ((s0 < s1 ? s0 : s1) > mg) return;
  let ux, uy, uz; // hacia el plano, en perpendicular al eje
  if (per > 0.03) { const k = -1 / per; ux = (nx - ax * an) * k; uy = (ny - ay * an) * k; uz = (nz - az * an) * k; } else { ux = R[r]; uy = R[r + 1]; uz = R[r + 2]; }
  const vx = ay * uz - az * uy, vy = az * ux - ax * uz, vz = ax * uy - ay * ux;
  let q = N[0];
  for (let t = 0; t < 2; t++) {
    const sg = t ? h : -h, ra = t ? r1 : r0;
    if ((t ? s1 : s0) > mg) continue;
    const n = (t ? an < -0.2 : an > 0.2) ? 4 : 1; // la tapa de abajo apoya en cuatro puntos; la otra, solo en el más bajo
    for (let k = 0; k < n && q < MAXK; k++) {
      const a = k === 0 ? ra : k === 1 ? -ra : 0, b = k === 2 ? ra : k === 3 ? -ra : 0;
      const x = cx + ax * sg + ux * a + vx * b, y = cy + ay * sg + uy * a + vy * b, z = cz + az * sg + uz * a + vz * b;
      const d = nx * x + ny * y + nz * z - T[o + 12] * s;
      if (d > mg) continue;
      X[7] = x; X[8] = y; X[9] = z;
      if (!dentro(T, o)) continue;
      if (d < -0.12) { X[7] = cx; X[8] = cy; X[9] = cz; if (!dentro(T, o)) continue; } // muy hondo: solo si el cuerpo está encima de verdad
      const g = q++ * NK;
      K[g] = x; K[g + 1] = y; K[g + 2] = z; K[g + 3] = nx; K[g + 4] = ny; K[g + 5] = nz; K[g + 6] = d;
    }
  }
  const viva = s > 0 ? act & 7 : act >> 3;
  if (viva) for (let j = 0; j < 3 && q < MAXK - 3; j++) {
    if (!(viva >> j & 1)) continue;
    const p = o + j * 3, f = o + (j === 2 ? 0 : j * 3 + 3);
    const ex = T[f] - T[p], ey = T[f + 1] - T[p + 1], ez = T[f + 2] - T[p + 2], wx = T[p] - cx, wy = T[p + 1] - cy, wz = T[p + 2] - cz;
    const ee = ex * ex + ey * ey + ez * ez, ea = ex * ax + ey * ay + ez * az, ew = ex * wx + ey * wy + ez * wz, aw = ax * wx + ay * wy + az * wz;
    // costado: el tramo de arista que queda a la altura del tronco, por donde más se mete, y por los dos cabos si va a lo largo del eje
    let u0 = 0, u1 = 1;
    if (ea > 1e-6 || ea < -1e-6) { const p0 = (-h - aw) / ea, p1 = (h - aw) / ea, lo = p0 < p1 ? p0 : p1, hi = p0 < p1 ? p1 : p0; if (lo > u0) u0 = lo; if (hi < u1) u1 = hi; } else if (aw < -h || aw > h) u1 = -1;
    if (u1 > u0) {
      const den = ee - ea * ea, m0 = ea > 0 ? aw : aw + ea, m1 = ea > 0 ? aw + ea : aw;
      let u = den > 1e-6 * ee ? (ea * aw - ew) / den : u0; u = u < u0 ? u0 : u > u1 ? u1 : u;
      const axial = h - m0 < m1 + h ? h - m0 : m1 + h, dos = ea * ea > 0.75 * ee; // lo que habría que correrlo a lo largo del eje para sacarlo
      for (let k = 0; k < (dos ? 2 : 1) && q < MAXK; k++) {
        const v = dos ? (k ? u1 : u0) : u, m = aw + ea * v;
        const x = wx + ex * v - ax * m, y = wy + ey * v - ay * m, z = wz + ez * v - az * m, d2 = x * x + y * y + z * z, ra = r0 + (r1 - r0) * (m + h) / (2 * h);
        if (d2 > (ra + mg * 2) * (ra + mg * 2) || d2 < 1e-8) continue;
        const d = Math.sqrt(d2), i = -1 / d, le = Math.sqrt(4 * h * h + (r0 - r1) * (r0 - r1)), co = 2 * h / le, si = (r0 - r1) / le, dd = (d - ra) * co; // la pared del cono, inclinada
        if (dd > mg || (x * nx + y * ny + z * nz) * i < -0.05 || ra - d > axial + 0.01) continue;
        const g = q++ * NK, kn = i * co;
        K[g] = T[p] + ex * v; K[g + 1] = T[p + 1] + ey * v; K[g + 2] = T[p + 2] + ez * v; K[g + 3] = x * kn - ax * si; K[g + 4] = y * kn - ay * si; K[g + 5] = z * kn - az * si; K[g + 6] = dd;
      }
    }
    // tapa que mira al triángulo: el tramo de arista que cae dentro del disco (apoyado en el borde de un peldaño)
    if (an > 0.6 || an < -0.6) {
      const t = an > 0 ? -1 : 1, ra = t < 0 ? r0 : r1, px = wx - ax * aw, py = wy - ay * aw, pz = wz - az * aw, qx = ex - ax * ea, qy = ey - ay * ea, qz = ez - az * ea;
      const A = qx * qx + qy * qy + qz * qz, B = px * qx + py * qy + pz * qz, C = px * px + py * py + pz * pz - ra * ra * 0.96, D = B * B - A * C;
      if (D > 0 && A > 1e-8) {
        const rq = Math.sqrt(D); u0 = (-B - rq) / A; u1 = (-B + rq) / A; u0 = u0 < 0 ? 0 : u0; u1 = u1 > 1 ? 1 : u1;
        if (u1 > u0) for (let k = 0; k < 2; k++) { const v = k ? u1 : u0, d = t * (aw + ea * v) - h; if (d < mg && d > -0.05) { const g = q++ * NK; K[g] = T[p] + ex * v; K[g + 1] = T[p + 1] + ey * v; K[g + 2] = T[p + 2] + ez * v; K[g + 3] = -t * ax; K[g + 4] = -t * ay; K[g + 5] = -t * az; K[g + 6] = d; } }
      }
    }
  }
  N[0] = q;
}

function bolaTri(T, o, act, PW, w) {
  const mg = X[0], s = (N[4] = lado(T, o, PW, w)), ra = PW[w + 6], cx = PW[w], cy = PW[w + 1], cz = PW[w + 2];
  let nx = T[o + 9] * s, ny = T[o + 10] * s, nz = T[o + 11] * s;
  let d = nx * cx + ny * cy + nz * cz - T[o + 12] * s;
  if (d > ra + mg || N[0] >= MAXK) return;
  X[7] = cx; X[8] = cy; X[9] = cz;
  let x = cx - nx * d, y = cy - ny * d, z = cz - nz * d;
  if (!dentro(T, o)) {
    const viva = s > 0 ? act & 7 : act >> 3;
    let m = 1e9, cual = 0;
    for (let j = 0; j < 3; j++) {
      const p = o + j * 3, f = o + (j === 2 ? 0 : j * 3 + 3), ex = T[f] - T[p], ey = T[f + 1] - T[p + 1], ez = T[f + 2] - T[p + 2];
      let u = ((cx - T[p]) * ex + (cy - T[p + 1]) * ey + (cz - T[p + 2]) * ez) / (ex * ex + ey * ey + ez * ez); u = u < 0 ? 0 : u > 1 ? 1 : u;
      const a = T[p] + ex * u, b = T[p + 1] + ey * u, c = T[p + 2] + ez * u, q = (cx - a) * (cx - a) + (cy - b) * (cy - b) + (cz - c) * (cz - c);
      if (q < m) { m = q; x = a; y = b; z = c; cual = j; }
    }
    if (!(viva >> cual & 1) || m > (ra + mg) * (ra + mg) || m < 1e-10) return;
    d = Math.sqrt(m); nx = (cx - x) / d; ny = (cy - y) / d; nz = (cz - z) / d;
  }
  const g = N[0]++ * NK;
  K[g] = x; K[g + 1] = y; K[g + 2] = z; K[g + 3] = nx; K[g + 4] = ny; K[g + 5] = nz; K[g + 6] = d - ra;
}

/** Caras de dos cajas: la de referencia (eje e, lado X[14]) contra la que más la mira de la otra. mult: 1 si la de referencia es B (la normal va de B a A). */
function carasCaja(PW, w, R, r, e, v, Q, q, mult) {
  const mg = X[0], sg = X[14], X0 = r + e * 3, nx = R[X0] * sg, ny = R[X0 + 1] * sg, nz = R[X0 + 2] * sg;
  const cx = PW[w], cy = PW[w + 1], cz = PW[w + 2];
  // cara de la otra caja más opuesta a la normal
  let f = 0, m = 0, sf = 1;
  for (let i = 0; i < 3; i++) { const c = Q[q + i * 3] * nx + Q[q + i * 3 + 1] * ny + Q[q + i * 3 + 2] * nz, a = c < 0 ? -c : c; if (a > m) { m = a; f = i; sf = c > 0 ? -1 : 1; } }
  const a = f === 2 ? 0 : f + 1, b = f === 0 ? 2 : f - 1, hf = PW[v + 3 + f] * sf, ha = PW[v + 3 + a], hb = PW[v + 3 + b];
  for (let k = 0; k < 4; k++) {
    const ka = k === 0 || k === 3 ? -ha : ha, kb = k < 2 ? -hb : hb;
    const x = PW[v] - cx + Q[q + f * 3] * hf + Q[q + a * 3] * ka + Q[q + b * 3] * kb, y = PW[v + 1] - cy + Q[q + f * 3 + 1] * hf + Q[q + a * 3 + 1] * ka + Q[q + b * 3 + 1] * kb, z = PW[v + 2] - cz + Q[q + f * 3 + 2] * hf + Q[q + a * 3 + 2] * ka + Q[q + b * 3 + 2] * kb;
    for (let i = 0; i < 3; i++) PA[k * 3 + i] = x * R[r + i * 3] + y * R[r + i * 3 + 1] + z * R[r + i * 3 + 2];
  }
  let n = 4, A = PA, B = PB;
  for (let i = 0; i < 3 && n; i++) {
    if (i === e) continue;
    for (let g = -1; g < 2 && n; g += 2) { X[10] = X[11] = X[12] = 0; X[10 + i] = g; X[13] = -PW[w + 3 + i]; n = recorta(A, n, B); const t2 = A; A = B; B = t2; }
  }
  let c = N[0];
  for (let k = 0; k < n && c < MAXK; k++) {
    const x = A[k * 3], y = A[k * 3 + 1], z = A[k * 3 + 2], d = sg * A[k * 3 + e] - PW[w + 3 + e];
    if (d > mg) continue;
    const g = c++ * NK;
    K[g] = cx + R[r] * x + R[r + 3] * y + R[r + 6] * z; K[g + 1] = cy + R[r + 1] * x + R[r + 4] * y + R[r + 7] * z; K[g + 2] = cz + R[r + 2] * x + R[r + 5] * y + R[r + 8] * z;
    K[g + 3] = nx * mult; K[g + 4] = ny * mult; K[g + 5] = nz * mult; K[g + 6] = d;
  }
  N[0] = c;
}

/** Caja A contra caja B (la normal va de B a A). Los troncos entran como una caja algo encogida. */
function cajaCaja(PW, w, R, r, v, Q, q) {
  const mg = X[0], tx = PW[v] - PW[w], ty = PW[v + 1] - PW[w + 1], tz = PW[v + 2] - PW[w + 2];
  const a0 = PW[w + 3], a1 = PW[w + 4], a2 = PW[w + 5], b0 = PW[v + 3], b1 = PW[v + 4], b2 = PW[v + 5];
  for (let i = 0; i < 3; i++) for (let j = 0; j < 3; j++) RQ[i * 3 + j] = R[r + i * 3] * Q[q + j * 3] + R[r + i * 3 + 1] * Q[q + j * 3 + 1] + R[r + i * 3 + 2] * Q[q + j * 3 + 2];
  let mejor = -1e9, modo = 0, sg = 1;
  for (let i = 0; i < 3; i++) {
    const t = tx * R[r + i * 3] + ty * R[r + i * 3 + 1] + tz * R[r + i * 3 + 2];
    const d = Math.abs(t) - PW[w + 3 + i] - b0 * Math.abs(RQ[i * 3]) - b1 * Math.abs(RQ[i * 3 + 1]) - b2 * Math.abs(RQ[i * 3 + 2]);
    if (d > mg) return;
    if (d > mejor) { mejor = d; modo = i; sg = t < 0 ? -1 : 1; }
  }
  for (let i = 0; i < 3; i++) {
    const t = tx * Q[q + i * 3] + ty * Q[q + i * 3 + 1] + tz * Q[q + i * 3 + 2];
    const d = Math.abs(t) - PW[v + 3 + i] - a0 * Math.abs(RQ[i]) - a1 * Math.abs(RQ[i + 3]) - a2 * Math.abs(RQ[i + 6]);
    if (d > mg) return;
    if (d > mejor + 0.002) { mejor = d; modo = 3 + i; sg = t > 0 ? -1 : 1; }
  }
  let dx = 0, dy = 0, dz = 0, ei = 0, ej = 0;
  for (let i = 0; i < 3; i++) for (let j = 0; j < 3; j++) {
    const A = r + i * 3, B = q + j * 3;
    let lx = R[A + 1] * Q[B + 2] - R[A + 2] * Q[B + 1], ly = R[A + 2] * Q[B] - R[A] * Q[B + 2], lz = R[A] * Q[B + 1] - R[A + 1] * Q[B];
    const l2 = lx * lx + ly * ly + lz * lz;
    if (l2 < 1e-3) continue;
    const k = 1 / Math.sqrt(l2); lx *= k; ly *= k; lz *= k;
    const t = tx * lx + ty * ly + tz * lz;
    const ra = a0 * Math.abs(lx * R[r] + ly * R[r + 1] + lz * R[r + 2]) + a1 * Math.abs(lx * R[r + 3] + ly * R[r + 4] + lz * R[r + 5]) + a2 * Math.abs(lx * R[r + 6] + ly * R[r + 7] + lz * R[r + 8]);
    const rb = b0 * Math.abs(lx * Q[q] + ly * Q[q + 1] + lz * Q[q + 2]) + b1 * Math.abs(lx * Q[q + 3] + ly * Q[q + 4] + lz * Q[q + 5]) + b2 * Math.abs(lx * Q[q + 6] + ly * Q[q + 7] + lz * Q[q + 8]);
    const d = Math.abs(t) - ra - rb;
    if (d > mg) return;
    if (d > mejor + 0.004) { mejor = d; modo = 6; const g = t > 0 ? -1 : 1; dx = lx * g; dy = ly * g; dz = lz * g; ei = i; ej = j; } // de B hacia A
  }
  if (modo < 3) { X[14] = sg; carasCaja(PW, w, R, r, modo, v, Q, q, -1); return; }
  if (modo < 6) { X[14] = sg; carasCaja(PW, v, Q, q, modo - 3, w, R, r, 1); return; }
  if (N[0] >= MAXK) return;
  // arista con arista: puntos más cercanos de las dos rectas
  let px = PW[w], py = PW[w + 1], pz = PW[w + 2], qx = PW[v], qy = PW[v + 1], qz = PW[v + 2];
  for (let i = 0; i < 3; i++) {
    if (i !== ei) { const h = PW[w + 3 + i] * (R[r + i * 3] * dx + R[r + i * 3 + 1] * dy + R[r + i * 3 + 2] * dz > 0 ? -1 : 1); px += R[r + i * 3] * h; py += R[r + i * 3 + 1] * h; pz += R[r + i * 3 + 2] * h; }
    if (i !== ej) { const h = PW[v + 3 + i] * (Q[q + i * 3] * dx + Q[q + i * 3 + 1] * dy + Q[q + i * 3 + 2] * dz > 0 ? 1 : -1); qx += Q[q + i * 3] * h; qy += Q[q + i * 3 + 1] * h; qz += Q[q + i * 3 + 2] * h; }
  }
  const A = r + ei * 3, B = q + ej * 3, b = RQ[ei * 3 + ej], wx = px - qx, wy = py - qy, wz = pz - qz;
  const d = R[A] * wx + R[A + 1] * wy + R[A + 2] * wz, e = Q[B] * wx + Q[B + 1] * wy + Q[B + 2] * wz, t = (e - b * d) / (1 - b * b), s = b * t - d;
  const g = N[0]++ * NK;
  K[g] = (qx + Q[B] * t + px + R[A] * s) / 2; K[g + 1] = (qy + Q[B + 1] * t + py + R[A + 1] * s) / 2; K[g + 2] = (qz + Q[B + 2] * t + pz + R[A + 2] * s) / 2;
  K[g + 3] = dx; K[g + 4] = dy; K[g + 5] = dz; K[g + 6] = mejor;
}

/** Esfera X[15..17] de radio X[18] contra una pieza (caja, o tronco como caja): normal de la esfera a la pieza si mult = 1, y al revés si −1. */
function bolaCaja(PW, v, Q, q, mult) {
  if (N[0] >= MAXK) return;
  const mg = X[0], ra = X[18], x = X[15] - PW[v], y = X[16] - PW[v + 1], z = X[17] - PW[v + 2];
  const lx = x * Q[q] + y * Q[q + 1] + z * Q[q + 2], ly = x * Q[q + 3] + y * Q[q + 4] + z * Q[q + 5], lz = x * Q[q + 6] + y * Q[q + 7] + z * Q[q + 8];
  const h0 = PW[v + 3], h1 = PW[v + 4], h2 = PW[v + 5];
  const cx = lx < -h0 ? -h0 : lx > h0 ? h0 : lx, cy = ly < -h1 ? -h1 : ly > h1 ? h1 : ly, cz = lz < -h2 ? -h2 : lz > h2 ? h2 : lz;
  let nx = lx - cx, ny = ly - cy, nz = lz - cz, d = Math.sqrt(nx * nx + ny * ny + nz * nz), px = cx, py = cy, pz = cz;
  if (d > ra + mg) return;
  if (d > 1e-6) { nx /= d; ny /= d; nz /= d; } else { // el centro está dentro: por la cara más cercana
    const e0 = h0 - Math.abs(lx), e1 = h1 - Math.abs(ly), e2 = h2 - Math.abs(lz);
    nx = ny = nz = 0;
    if (e0 < e1 && e0 < e2) { nx = lx < 0 ? -1 : 1; px = nx * h0; d = -e0; } else if (e1 < e2) { ny = ly < 0 ? -1 : 1; py = ny * h1; d = -e1; } else { nz = lz < 0 ? -1 : 1; pz = nz * h2; d = -e2; }
  }
  const g = N[0]++ * NK;
  K[g] = PW[v] + Q[q] * px + Q[q + 3] * py + Q[q + 6] * pz; K[g + 1] = PW[v + 1] + Q[q + 1] * px + Q[q + 4] * py + Q[q + 7] * pz; K[g + 2] = PW[v + 2] + Q[q + 2] * px + Q[q + 5] * py + Q[q + 8] * pz;
  const m = -mult;
  K[g + 3] = (Q[q] * nx + Q[q + 3] * ny + Q[q + 6] * nz) * m; K[g + 4] = (Q[q + 1] * nx + Q[q + 4] * ny + Q[q + 7] * nz) * m; K[g + 5] = (Q[q + 2] * nx + Q[q + 5] * ny + Q[q + 8] * nz) * m; K[g + 6] = d - ra;
}

// ------------------------------------------------------------------------------------------------------------------------------ objetos
const PORMA = new Map();
/** Forma lista para usar: piezas respecto al centro de masas (NF números cada una), masa e inercia. */
function forma(id) {
  if (PORMA.has(id)) return PORMA.get(id);
  const f = FORMAS[id];
  if (!f) { PORMA.set(id, null); return null; }
  const p = f.piezas.map((q) => (q[0] === 'caja' ? { t: CAJA, c: [(q[1] + q[4]) / 2, (q[2] + q[5]) / 2, (q[3] + q[6]) / 2], h: [(q[4] - q[1]) / 2, (q[5] - q[2]) / 2, (q[6] - q[3]) / 2], r: [0, 0] }
    : q[0] === 'tronco' ? { t: TRONCO, c: [q[5] || 0, (q[1] + q[2]) / 2, q[6] || 0], h: [0.44 * (q[3] + q[4]), (q[2] - q[1]) / 2, 0.44 * (q[3] + q[4])], r: [q[3], q[4]] }
      : { t: BOLA, c: [q[1], q[2], q[3]], h: [0, 0, 0], r: [q[4], q[4]] }));
  const a = p[0], mac = a.t === TRONCO ? [a.r[0] + a.r[1], 2 * a.h[1], a.r[0] + a.r[1]] : [2 * a.h[0], 2 * a.h[1], 2 * a.h[2]]; // lados del macizo
  const cdm = f.cdm || a.c, k2 = f.giro ? f.giro.map((g) => g * g) : [(mac[1] ** 2 + mac[2] ** 2) / 12, (mac[0] ** 2 + mac[2] ** 2) / 12, (mac[0] ** 2 + mac[1] ** 2) / 12];
  const d = new Float64Array(p.length * NF);
  const lo = [1e9, 1e9, 1e9], hi = [-1e9, -1e9, -1e9];
  p.forEach((q, i) => {
    d.set([q.t, q.c[0] - cdm[0], q.c[1] - cdm[1], q.c[2] - cdm[2], ...q.h, ...q.r], i * NF);
    const rr = Math.max(...q.r);
    for (let e = 0; e < 3; e++) { const m = q.t === CAJA ? q.h[e] : q.t === BOLA ? rr : e === 1 ? q.h[1] : rr; lo[e] = Math.min(lo[e], q.c[e] - m); hi[e] = Math.max(hi[e], q.c[e] + m); }
  });
  const radio = Math.max(...[0, 1, 2, 3, 4, 5, 6, 7].map((k) => Math.hypot((k & 1 ? hi : lo)[0] - cdm[0], (k & 2 ? hi : lo)[1] - cdm[1], (k & 4 ? hi : lo)[2] - cdm[2])));
  const o = { ...f, d, n: p.length, cdm, k2, radio, lados: hi.map((x, e) => x - lo[e]), medio: hi.map((x, e) => (x + lo[e]) / 2 - cdm[e]) };
  PORMA.set(id, o);
  return o;
}

export class Sueltos {
  constructor(collision, { tope = 40, caben = tope } = {}) {
    this.col = collision;
    this.tope = tope; // memoria para tantos despiertos a la vez
    this.caben = caben; // y cuántos se dejan ahora (según la calidad)
    this.n = 0; this.nd = 0; this.nc = 0;
    this.resto = 0; this.alfa = 1;
    this.alDespertar = this.alDormir = this.alGolpear = null;
    this.reloj = 0; // s, lo adelanta el juego (también con todo dormido)
    this.gr = null;
    this.golpes = new Float64Array(16 * 5); this.ng = 0; // objeto, x, y, z, velocidad del choque
    this.cola = new Float64Array(MAXQ * 8); this.nq = 0; // empujones de una explosión que aún no han llegado: objeto, punto (3), impulso (3), distancia
    this.stats = { zonas: 0, contactos: 0, recortadas: 0 };
    // personas que empujan: pies (3), velocidad (3), radio, alto, pasos que le quedan · y lo que se les devuelve (N·s, x y z)
    this.gp = new Float64Array(16 * 9); this.reac = new Float64Array(16 * 3);
    this.quien = new Array(15).fill(null); this.turno = 0;
    this._hit = { i: 0, distance: 0, point: { x: 0, y: 0, z: 0 }, normal: { x: 0, y: 0, z: 0 } };
  }

  /** Objetos del mapa que pueden moverse. Los que no tengan forma se quedan quietos (devuelve cuántos la tienen). */
  registra(lista) {
    this.lugares = lista;
    const n = (this.n = lista.length), F = (k) => new Float64Array(n * k);
    this.ids = lista.map((p) => p.id); this.orden = new Map(lista.map((p, i) => [p, i])); this.piel = new Array(n).fill('wood'); // de qué es cada uno: lo dice props.js
    this.fo = lista.map((p) => forma(p.id));
    this.E = new Uint8Array(n); this.sl = new Int16Array(n).fill(-1);
    this.P = F(3); this.Q = F(4); this.V = F(3); this.W = F(3); this.R = F(9); this.PV = F(3); this.QV = F(4); this.P0 = F(3); this.Q0 = F(4);
    this.im = F(1); this.ii = F(3); this.IW = F(6); this.esc = F(1); this.mu = F(1); this.bo = F(1); this.ru = F(1); this.cj = F(6); this.t0 = F(1); this.ed = F(1); this.rad = F(1); this.ar = F(1);
    this.fino = new Uint8Array(n); // deja pasar balas y miradas, en su sitio y movido (las sillas de lamas sin colisión)
    this.clavado = new Uint8Array(n); // no se mueve nunca entero (cuelga, o lo que lo sujeta no está en la malla sólida): solo se rompe
    this.hincado = new Uint8Array(n); // clavado en la arena: en su sitio, solo lo arrancan las balas y las explosiones
    this.terco = F(1); this.visto = F(1); // cuánto lleva alguien empujándolo sin poder, y la última vez
    this.nuevo = new Uint8Array(n); this.toca = new Uint8Array(n); this.ini = new Int32Array(n); this.fin = new Int32Array(n); this.ini0 = new Int32Array(n); this.fin0 = new Int32Array(n);
    this.gs = new Int16Array(n).fill(-1); this.gc = new Int16Array(n).fill(-1); this.gh = new Int16Array(NG).fill(-1); // rejilla de los dormidos
    this.radMax = 0.5; this.mov = new Int16Array(n); this.nm = 0; // los que ya no están en su sitio
    let hay = 0;
    const T = this.tope;
    this.pw = new Float64Array((T + 1) * MAXP * NW); this.mg = new Float64Array(T);
    this.uf = new Int16Array(T); this.tm = new Float64Array(T);
    lista.forEach((p, i) => {
      const f = this.fo[i];
      if (!f) { this.E[i] = QUITADO; return; }
      hay++;
      const e = (this.esc[i] = p.scale || 1), Q = this.Q, q = i * 4, m = f.masa * e * e * e;
      // giro: primero sobre sí mismo y luego apoyado en la cuesta (como props.js)
      const s = Math.sin((p.yaw || 0) / 2), c = Math.cos((p.yaw || 0) / 2);
      Q[q + 1] = s; Q[q + 3] = c;
      if (p.up) { const l = Math.hypot(...p.up), ux = p.up[0] / l, uy = p.up[1] / l, uz = p.up[2] / l, k = Math.sqrt(2 * (1 + uy)), x = uz / k, z = -ux / k, w = k / 2; Q[q] = x * c - z * s; Q[q + 1] = w * s; Q[q + 2] = z * c + x * s; Q[q + 3] = w * c; }
      ejes(Q, q, this.R, i * 9);
      for (let a = 0; a < 3; a++) this.P[i * 3 + a] = p.pos[a] + e * (this.R[i * 9 + a] * f.cdm[0] + this.R[i * 9 + 3 + a] * f.cdm[1] + this.R[i * 9 + 6 + a] * f.cdm[2]);
      this.im[i] = 1 / m;
      for (let a = 0; a < 3; a++) this.ii[i * 3 + a] = 1 / (m * e * e * f.k2[a]);
      this.hincado[i] = f.hincado || 0; this.mu[i] = f.roce; this.bo[i] = f.bote; this.ru[i] = f.rueda || 0; this.rad[i] = f.radio * e;
      this.ar[i] = ((f.lados[0] * f.lados[1] + f.lados[2] * f.lados[1] + f.lados[0] * f.lados[2]) / 3) * e * e * f.chapa;
      if (f.radio * e < 1.2) this.radMax = Math.max(this.radMax, f.radio * e); else this.grandes = (this.grandes || 0) + 1;
      this._pone(i, T); // piezas en el mundo → su caja
      this._apunta(i);
    });
    this.P0.set(this.P); this.Q0.set(this.Q); this.PV.set(this.P); this.QV.set(this.Q);
    return hay;
  }

  /** Reserva la memoria de los que se mueven. Con `ensayo` (detrás de la pantalla de carga), además hace volar unos cuantos objetos de este mapa en
   *  una copia que se tira: el navegador compila el cálculo ahí y no en la primera granada. */
  calienta() {
    if (!this.zT) {
      const T = this.tope;
      this.C = new Float64Array(MAXC * NC); this.C0 = new Float64Array(MAXC * NC); this.CI = new Int32Array(MAXC * 4); this.CI0 = new Int32Array(MAXC * 4);
      this.zT = []; this.zB = []; this.zA = []; this.zn = new Int16Array(T); this.zr = new Float64Array(T * 6);
      for (let s = 0; s < T; s++) { this.zT.push(new Float64Array(MAXT * NT)); this.zB.push(new Float32Array(MAXT * 6)); this.zA.push(new Uint8Array(MAXT)); }
      this.lista = new Int16Array(T); this.libres = new Int16Array(T); for (let s = 0; s < T; s++) this.libres[s] = T - 1 - s;
    }
  }

  // ---------------------------------------------------------------------------------------------- piezas, cajas y rejilla
  /** Piezas del objeto i en el mundo, en el hueco s de `pw`, y su caja en `cj`. */
  _pone(i, s) {
    const f = this.fo[i], d = f.d, W = this.pw, R = this.R, r = i * 9, e = this.esc[i], cj = this.cj, b = i * 6;
    const x = this.P[i * 3], y = this.P[i * 3 + 1], z = this.P[i * 3 + 2];
    cj[b] = cj[b + 1] = cj[b + 2] = 1e9; cj[b + 3] = cj[b + 4] = cj[b + 5] = -1e9;
    for (let k = 0; k < f.n; k++) {
      const o = k * NF, w = (s * MAXP + k) * NW, a = d[o + 1] * e, c = d[o + 2] * e, g = d[o + 3] * e, t = d[o];
      W[w] = x + R[r] * a + R[r + 3] * c + R[r + 6] * g; W[w + 1] = y + R[r + 1] * a + R[r + 4] * c + R[r + 7] * g; W[w + 2] = z + R[r + 2] * a + R[r + 5] * c + R[r + 8] * g;
      const h0 = (W[w + 3] = d[o + 4] * e), h1 = (W[w + 4] = d[o + 5] * e), h2 = (W[w + 5] = d[o + 6] * e), ra = Math.max((W[w + 6] = d[o + 7] * e), (W[w + 7] = d[o + 8] * e));
      W[w + 8] = t;
      for (let q = 0; q < 3; q++) {
        const u = Math.abs(R[r + 3 + q]);
        const m = t === CAJA ? h0 * Math.abs(R[r + q]) + h1 * u + h2 * Math.abs(R[r + 6 + q]) : t === BOLA ? ra : h1 * u + ra * Math.sqrt(Math.max(0, 1 - u * u));
        const lo = (W[w + 9 + q] = W[w + q] - m), hi = (W[w + 12 + q] = W[w + q] + m);
        if (lo < cj[b + q]) cj[b + q] = lo; if (hi > cj[b + 3 + q]) cj[b + 3 + q] = hi;
      }
    }
  }

  _apunta(i) { const h = (Math.imul(Math.floor(this.P[i * 3] / CELDA), 73856093) ^ Math.imul(Math.floor(this.P[i * 3 + 2] / CELDA), 19349663)) & (NG - 1); this.gc[i] = h; this.gs[i] = this.gh[h]; this.gh[h] = i; }
  _borra(i) { const h = this.gc[i]; if (h < 0) return; let j = this.gh[h]; if (j === i) this.gh[h] = this.gs[i]; else { while (this.gs[j] !== i) j = this.gs[j]; this.gs[j] = this.gs[i]; } this.gc[i] = -1; }

  /** Dormidos cuya caja toca X[19..24) → no: la caja que se busca va en BX. Los deja en VEC y devuelve cuántos. */
  _vecinos() {
    const m = this.radMax, x0 = Math.floor((BX[0] - m) / CELDA) | 0, x1 = Math.floor((BX[3] + m) / CELDA) | 0, z0 = Math.floor((BX[2] - m) / CELDA) | 0, z1 = Math.floor((BX[5] + m) / CELDA) | 0, cj = this.cj;
    let n = 0;
    for (let x = x0; x <= x1; x++) for (let z = z0; z <= z1; z++) {
      const h = (Math.imul(x, 73856093) ^ Math.imul(z, 19349663)) & (NG - 1);
      for (let j = this.gh[h]; j >= 0; j = this.gs[j]) {
        const b = j * 6;
        if (cj[b] > BX[3] || cj[b + 3] < BX[0] || cj[b + 1] > BX[4] || cj[b + 4] < BX[1] || cj[b + 2] > BX[5] || cj[b + 5] < BX[2] || n >= 256) continue;
        let ya = 0; for (let k = 0; k < n; k++) if (VEC[k] === j) { ya = 1; break; } // dos celdas pueden caer en el mismo cajón
        if (!ya) VEC[n++] = j;
      }
    }
    return n;
  }

  // ---------------------------------------------------------------------------------------------- despertar y dormir
  despierta(i) {
    if (this.E[i] === DESPIERTO) return true;
    if (this.E[i] === QUITADO || this.clavado[i]) return false;
    if (!this.zT) this.calienta();
    if (this.nd >= this.caben && !this._hazHueco()) return false;
    const primera = this.E[i] === EN_SU_SITIO, s = this.libres[this.tope - 1 - this.nd];
    this._borra(i);
    if (primera) { this.mov[this.nm++] = i; if (this.col.alza) this.col.alza(i); } // la malla del mapa deja de contar con él
    this.E[i] = DESPIERTO; this.sl[i] = s; this.lista[this.nd++] = i; this.zn[s] = -1;
    this.nuevo[i] = 1; this.t0[i] = 0; this.ed[i] = 0; this.toca[i] = 0; this.ini[i] = this.fin[i] = 0; this.ini0[i] = this.fin0[i] = 0;
    for (let k = 0; k < 3; k++) { this.V[i * 3 + k] = this.W[i * 3 + k] = 0; this.PV[i * 3 + k] = this.P[i * 3 + k]; }
    for (let k = 0; k < 4; k++) this.QV[i * 4 + k] = this.Q[i * 4 + k];
    this._pone(i, s);
    if (this.alDespertar) this.alDespertar(i, primera);
    this._encima(i);
    return true;
  }

  /** ¿Aguanta clavado? */
  _firme(i) { return this.hincado[i] === 1 && this.E[i] === EN_SU_SITIO; }

  /** Lo que descansa sobre el objeto i se despierta con él. */
  _encima(i) {
    const b = i * 6, cj = this.cj;
    BX[0] = cj[b]; BX[1] = cj[b + 1]; BX[2] = cj[b + 2]; BX[3] = cj[b + 3]; BX[4] = cj[b + 4] + 0.04; BX[5] = cj[b + 5];
    const n = this._vecinos();
    if (!n) return;
    for (let k = 0; k < n; k++) {
      const j = VEC[k];
      if (this.E[j] === MOVIDO ? cj[j * 6 + 1] < cj[b + 1] + 0.05 : cj[j * 6 + 1] < cj[b + 4] - 0.1) continue; // no está encima, está al lado
      if (this.nd < this.caben && !this.clavado[j] && !this._firme(j)) { this.despierta(j); this._encima(i); return; } // la lista se rehace: VEC es común
    }
  }

  /** Sin huecos: se duerme donde esté el que mejor apoyado y más quieto lleve más tiempo. */
  _hazHueco() {
    let m = -1e9, q = -1;
    for (let k = 0; k < this.nd; k++) {
      const i = this.lista[k], a = i * 3;
      if (!this.toca[i]) continue;
      const v = Math.abs(this.V[a]) + Math.abs(this.V[a + 1]) + Math.abs(this.V[a + 2]) + 0.3 * (Math.abs(this.W[a]) + Math.abs(this.W[a + 1]) + Math.abs(this.W[a + 2]));
      if (v > 1.2) continue;
      const p = this.ed[i] - 6 * v;
      if (p > m) { m = p; q = i; }
    }
    if (q < 0) return false;
    this._duerme(q);
    return true;
  }

  _duerme(i) {
    const s = this.sl[i], a = i * 3;
    let k = 0; while (this.lista[k] !== i) k++;
    this.nd--;
    for (; k < this.nd; k++) this.lista[k] = this.lista[k + 1];
    this.libres[this.tope - 1 - this.nd] = s;
    this.sl[i] = -1; this.E[i] = MOVIDO;
    this.V[a] = this.V[a + 1] = this.V[a + 2] = this.W[a] = this.W[a + 1] = this.W[a + 2] = 0;
    for (let c = 0; c < 3; c++) this.PV[a + c] = this.P[a + c];
    for (let c = 0; c < 4; c++) this.QV[i * 4 + c] = this.Q[i * 4 + c];
    this._pone(i, this.tope);
    this._apunta(i);
    if (this.alDormir) this.alDormir(i);
  }

  /** El objeto deja de existir (se ha roto); lo que tuviera encima cae. */
  quita(i) {
    if (this.E[i] === QUITADO) return;
    if (this.E[i] === DESPIERTO) this._duerme(i);
    else if (this.E[i] === EN_SU_SITIO && this.col.alza) this.col.alza(i);
    this._borra(i);
    this.E[i] = QUITADO;
    this._encima(i);
  }

  /** Fin de ronda: todo como al principio. */
  vuelve() {
    for (let i = 0; i < this.n; i++) {
      if (this.E[i] === EN_SU_SITIO || !this.fo[i]) continue;
      if (this.E[i] === DESPIERTO) this._duerme(i);
      this._borra(i);
      for (let k = 0; k < 3; k++) this.P[i * 3 + k] = this.PV[i * 3 + k] = this.P0[i * 3 + k];
      for (let k = 0; k < 4; k++) this.Q[i * 4 + k] = this.QV[i * 4 + k] = this.Q0[i * 4 + k];
      ejes(this.Q, i * 4, this.R, i * 9);
      this._pone(i, this.tope);
      this._apunta(i);
      this.E[i] = EN_SU_SITIO;
      if (this.col.posa) this.col.posa(i);
    }
    this.nc = 0; this.resto = 0; this.ng = 0; this.nm = 0; this.nq = 0; this.quien.fill(null); this.gp.fill(0); this.terco.fill(0);
  }

  /** El objeto i está dormido ahí: [x, y, z (centro de masas), giro (4)]. Para poner lo que cuente otro. */
  pon(i, s) {
    if (!this.despierta(i)) return false;
    for (let k = 0; k < 3; k++) this.P[i * 3 + k] = s[k];
    for (let k = 0; k < 4; k++) this.Q[i * 4 + k] = s[3 + k];
    ejes(this.Q, i * 4, this.R, i * 9);
    this._duerme(i);
    return true;
  }

  // ---------------------------------------------------------------------------------------------- lo que los mueve
  /** Impulso (N·s) en un punto del mundo. */
  empuja(i, x, y, z, jx, jy, jz) {
    if (!this.despierta(i)) return false;
    const a = i * 3, { V, W, P } = this, m = this.im[i];
    this._inercia(i);
    const rx = x - P[a], ry = y - P[a + 1], rz = z - P[a + 2], tx = ry * jz - rz * jy, ty = rz * jx - rx * jz, tz = rx * jy - ry * jx, I = this.IW, q = i * 6;
    V[a] += jx * m; V[a + 1] += jy * m; V[a + 2] += jz * m;
    W[a] += I[q] * tx + I[q + 1] * ty + I[q + 2] * tz; W[a + 1] += I[q + 1] * tx + I[q + 3] * ty + I[q + 4] * tz; W[a + 2] += I[q + 2] * tx + I[q + 4] * ty + I[q + 5] * tz;
    this._topa(i); this.t0[i] = 0;
    return true;
  }

  tiro(i, p, d, j) { return this.empuja(i, p.x, p.y, p.z, d.x * j, d.y * j, d.z * j); }

  /** Explosión: a cada objeto, fuerza (N·s por m² a 1 m) × la chapa que ofrece. No les llega a todos a la vez: la onda tarda lo suyo y, de paso, el
   *  trabajo de despertarlos (buscar lo que los rodea) se reparte entre varios pasos. Devuelve a cuántos puede mover.
   *  tapado(de, a) → true si hay una pared en medio. `salvo(i)`: a esos no (se van a romper). */
  onda(c, { radio = 7, fuerza = 115, tapado = null, salvo = null } = {}) {
    const { P, cj, im, cola } = this;
    if (!this.zT) this.calienta();
    BX[0] = c.x - radio; BX[1] = c.y - radio; BX[2] = c.z - radio; BX[3] = c.x + radio; BX[4] = c.y + radio; BX[5] = c.z + radio;
    let n = this._vecinos(), m = 0;
    for (let k = 0; k < this.nd && n < 256; k++) VEC[n++] = this.lista[k];
    de.x = c.x; de.y = c.y + 0.25; de.z = c.z; this.tapado = tapado; // si algo lo tapa se mira al llegar, por lo mismo
    for (let k = 0; k < n; k++) {
      const i = VEC[k], o = i * 3, x = P[o] - c.x, y = P[o + 1] - c.y, z = P[o + 2] - c.z, d = Math.sqrt(x * x + y * y + z * z);
      if (d > radio || this.clavado[i] || (salvo && salvo(i))) continue;
      const j = Math.min((fuerza * this.ar[i]) / Math.max(d, 0.6) ** 1.1, 11 / im[i]);
      if (j * im[i] < 0.25 && this.E[i] !== DESPIERTO) continue; // ni se entera
      if (this.nq === MAXQ) break;
      // el empuje entra por el lado que mira a la explosión, algo por debajo del centro: levanta y voltea
      const l = Math.max(d, 1e-3), b = i * 6, px = Math.min(Math.max(c.x, cj[b]), cj[b + 3]), py = Math.min(Math.max(c.y, cj[b + 1]), cj[b + 4]), pz = Math.min(Math.max(c.z, cj[b + 2]), cj[b + 5]);
      let q = this.nq++; // por orden de llegada: si no caben todos, los de más cerca
      for (; q > 0 && cola[(q - 1) * 8 + 7] > d; q--) for (let e = 0; e < 8; e++) cola[q * 8 + e] = cola[(q - 1) * 8 + e];
      q *= 8;
      cola[q] = i; cola[q + 1] = (px - P[o]) * 0.35; cola[q + 2] = (py - P[o + 1]) * 0.35; cola[q + 3] = (pz - P[o + 2]) * 0.35; cola[q + 4] = (x / l) * j; cola[q + 5] = (y / l) * j; cola[q + 6] = (z / l) * j; cola[q + 7] = d;
      m++;
    }
    this._reparte();
    return m;
  }

  /** Los empujones que tocan en este paso: la onda corre a 90 m/s y no empuja a más de tres de golpe. */
  _reparte() {
    const { cola, P } = this;
    let q = 0, n = 0;
    for (; q < this.nq; q++) {
      const o = q * 8, i = cola[o], a = i * 3;
      if (cola[o + 7] > 1.5 || n >= 3) break;
      n++;
      hacia.x = P[a]; hacia.y = P[a + 1]; hacia.z = P[a + 2];
      if (this.tapado && this.tapado(de, hacia)) continue;
      this.empuja(i, P[a] + cola[o + 1], P[a + 1] + cola[o + 2], P[a + 2] + cola[o + 3], cola[o + 4], cola[o + 5], cola[o + 6]);
    }
    this.nq -= q;
    for (let k = 0; k < this.nq * 8; k++) cola[k] = cola[k + q * 8];
    for (let k = 0; k < this.nq; k++) cola[k * 8 + 7] -= 1.5;
  }

  /** Alguien (su vector de posición, que es siempre el mismo) va a moverse: aparta lo ligero, y lo que eso le cuesta se le quita de la velocidad. */
  pasa(pies, v, radio = 0.34, alto = 1.78) {
    const G9 = this.gp, { quien, reac } = this;
    let k = quien.indexOf(pies);
    if (k < 0) { if (v.x * v.x + v.z * v.z < 0.09) return; k = 0; while (k < 15 && quien[k] && G9[k * 9 + 8] > 0) k++; if (k === 15) { if (this.nd) return; k = this.turno = (this.turno + 1) % 15; } quien[k] = pies; reac[k * 3] = reac[k * 3 + 2] = 0; }
    else if (reac[k * 3] || reac[k * 3 + 2]) { // frena, pero ni lo para en seco ni lo echa hacia atrás
      const l = Math.sqrt(v.x * v.x + v.z * v.z), f = l > 0.1 ? Math.max(0.35, Math.min(1, 1 + (reac[k * 3] * v.x + reac[k * 3 + 2] * v.z) / (85 * l * l))) : 1;
      v.x *= f; v.z *= f; reac[k * 3] = reac[k * 3 + 2] = 0;
    }
    this.gente(k, pies, v, radio, alto);
  }

  /** Persona k: aparta lo que toca. Hay que decirlo en cada fotograma; si deja de decirse, deja de empujar. */
  gente(k, p, v, radio = 0.34, alto = 1.78) {
    const g = k * 9, G9 = this.gp;
    G9[g] = p.x; G9[g + 1] = p.y; G9[g + 2] = p.z; G9[g + 3] = v.x; G9[g + 4] = v.y; G9[g + 5] = v.z; G9[g + 6] = radio; G9[g + 7] = alto; G9[g + 8] = 3;
    if (!this.n || v.x * v.x + v.z * v.z < 0.09) return;
    const ax = v.x * 0.03, az = v.z * 0.03;
    BX[0] = p.x - radio + Math.min(0, ax); BX[1] = p.y + 0.2; BX[2] = p.z - radio + Math.min(0, az); BX[3] = p.x + radio + Math.max(0, ax); BX[4] = p.y + alto; BX[5] = p.z + radio + Math.max(0, az);
    const n = this._vecinos();
    for (let q = 0; q < n; q++) GENTE[q] = VEC[q];
    for (let q = 0; q < n; q++) {
      const i = GENTE[q];
      if (this.E[i] === DESPIERTO || this.im[i] < 1 / PESA || this.clavado[i] || this._firme(i)) continue;
      this._pone(i, this.tope);
      // lo que va a tocar en este fotograma: hay que quitarlo de la malla antes de que lo pare en seco
      const l = Math.sqrt(v.x * v.x + v.z * v.z);
      X[0] = 0.04 + l * 0.034; N[0] = 0;
      this._cuerpoContra(i, this.tope, g);
      for (let q = 0; q < N[0]; q++) { const o = q * NK, u = K[o + 3] * v.x + K[o + 5] * v.z; if (K[o + 6] < 0.02 || (u > 0 && K[o + 6] < 0.04 + u * 0.034)) { this.despierta(i); break; } }
    }
  }

  /** Una persona (tres esferas a lo alto) contra las piezas del objeto i, puestas en el hueco s: candidatos con la normal tumbada. */
  _cuerpoContra(i, s, g) {
    const G9 = this.gp, W = this.pw, f = this.fo[i], ra = G9[g + 6];
    for (let c = 0; c < 3; c++) {
      X[15] = G9[g]; X[16] = G9[g + 1] + (c === 0 ? ra : c === 1 ? G9[g + 7] * 0.48 : G9[g + 7] * 0.78); X[17] = G9[g + 2]; X[18] = ra * 0.94;
      for (let k = 0; k < f.n; k++) {
        const w = (s * MAXP + k) * NW;
        if (W[w + 8] === BOLA) continue;
        const n0 = N[0];
        bolaCaja(W, w, this.R, i * 9, 1);
        for (let q = n0; q < N[0]; q++) {
          const o = q * NK; let nx = K[o + 3], nz = K[o + 5], l = Math.sqrt(nx * nx + nz * nz);
          if (l < 0.15) {
            if (K[o + 6] > -X[18]) { N[0] = n0; break; }
            nx = this.P[i * 3] - X[15]; nz = this.P[i * 3 + 2] - X[17]; l = Math.sqrt(nx * nx + nz * nz); // metida dentro: fuera por el lado
            if (l < 1e-3) { nx = l = 1; nz = 0; }
          }
          K[o + 3] = nx / l; K[o + 4] = 0; K[o + 5] = nz / l;
        }
      }
    }
  }

  // ---------------------------------------------------------------------------------------------- mundo cercano
  /** Copia los triángulos que rodean al objeto, con sitio para unas décimas de segundo de viaje, y apunta qué aristas sobresalen. */
  _recoge(i, s) {
    const cj = this.cj, b = i * 6, a = i * 3, V = this.V, zr = this.zr, q = s * 6;
    let g = 0.25;
    for (let intento = 0; intento < 2; intento++, g = 0.06) {
      for (let k = 0; k < 3; k++) {
        const v = V[a + k] * (intento ? 0.05 : 0.22);
        zr[q + k] = cj[b + k] - g + Math.min(0, v); zr[q + 3 + k] = cj[b + 3 + k] + g + Math.max(0, v);
      }
      if (V[a + 1] < 0 || !this.toca[i]) zr[q + 1] -= intento ? 0.05 : 0.25; // lo que cae
      caja.min.x = zr[q]; caja.min.y = zr[q + 1]; caja.min.z = zr[q + 2]; caja.max.x = zr[q + 3]; caja.max.y = zr[q + 4]; caja.max.z = zr[q + 5];
      if (this._trae(s, q)) break;
      this.stats.recortadas++;
    }
    this.stats.zonas++;
    this._aristas(s);
  }

  _trae(s, q) {
    const T = this.zT[s], B = this.zB[s], zr = this.zr;
    const x0 = zr[q], y0 = zr[q + 1], z0 = zr[q + 2], x1 = zr[q + 3], y1 = zr[q + 4], z1 = zr[q + 5];
    const Z = this.col.fijos ? this.col.fijos(caja) : this.col.cercanos(caja);
    let n = 0;
    if (!Z) { this.zn[s] = 0; return true; }
    const d = Z.d;
    for (let u = 0; u < Z.n;) {
      const fin = u + 7 + d[u + 6] * 9;
      for (u += 7; u < fin; u += 9) {
        const ax = d[u], ay = d[u + 1], az = d[u + 2], bx = d[u + 3], by = d[u + 4], bz = d[u + 5], cx = d[u + 6], cy = d[u + 7], cz = d[u + 8];
        const mx0 = ax < bx ? (ax < cx ? ax : cx) : bx < cx ? bx : cx, mx1 = ax > bx ? (ax > cx ? ax : cx) : bx > cx ? bx : cx; if (mx1 < x0 || mx0 > x1) continue;
        const mz0 = az < bz ? (az < cz ? az : cz) : bz < cz ? bz : cz, mz1 = az > bz ? (az > cz ? az : cz) : bz > cz ? bz : cz; if (mz1 < z0 || mz0 > z1) continue;
        const my0 = ay < by ? (ay < cy ? ay : cy) : by < cy ? by : cy, my1 = ay > by ? (ay > cy ? ay : cy) : by > cy ? by : cy; if (my1 < y0 || my0 > y1) continue;
        const e1x = bx - ax, e1y = by - ay, e1z = bz - az, e2x = cx - ax, e2y = cy - ay, e2z = cz - az;
        let nx = e1y * e2z - e1z * e2y, ny = e1z * e2x - e1x * e2z, nz = e1x * e2y - e1y * e2x;
        const l = Math.sqrt(nx * nx + ny * ny + nz * nz);
        if (l < 1e-7) continue;
        // ¿corta su plano la zona? (los triángulos grandes en diagonal tienen cajas enormes)
        nx /= l; ny /= l; nz /= l;
        const pd = nx * ax + ny * ay + nz * az, mx = (x0 + x1) / 2, my = (y0 + y1) / 2, mz = (z0 + z1) / 2;
        if (Math.abs(nx * mx + ny * my + nz * mz - pd) > Math.abs(nx) * (x1 - mx) + Math.abs(ny) * (y1 - my) + Math.abs(nz) * (z1 - mz)) continue;
        if (n >= MAXT) { this.zn[s] = n; return false; }
        const o = n * NT, k = n * 6;
        T[o] = ax; T[o + 1] = ay; T[o + 2] = az; T[o + 3] = bx; T[o + 4] = by; T[o + 5] = bz; T[o + 6] = cx; T[o + 7] = cy; T[o + 8] = cz; T[o + 9] = nx; T[o + 10] = ny; T[o + 11] = nz; T[o + 12] = pd;
        const d00 = e1x * e1x + e1y * e1y + e1z * e1z, d01 = e1x * e2x + e1y * e2y + e1z * e2z, d11 = e2x * e2x + e2y * e2y + e2z * e2z;
        T[o + 13] = d00; T[o + 14] = d01; T[o + 15] = d11; T[o + 16] = 1 / (d00 * d11 - d01 * d01);
        B[k] = mx0; B[k + 1] = my0; B[k + 2] = mz0; B[k + 3] = mx1; B[k + 4] = my1; B[k + 5] = mz1;
        n++;
      }
    }
    this.zn[s] = n;
    return true;
  }

  /** Aristas vivas: las que sobresalen por cada cara. Las que unen dos triángulos en llano o en hueco no pueden dar la normal de un choque. */
  _aristas(s) {
    const T = this.zT[s], A = this.zA[s], n = this.zn[s];
    HM.fill(-1);
    for (let t = 0; t < n; t++) {
      A[t] = 63;
      const o = t * NT;
      for (let j = 0; j < 3; j++) {
        const p = o + j * 3, q = o + (j === 2 ? 0 : j * 3 + 3), f = o + (j === 0 ? 6 : j * 3 - 3), e = t * 3 + j, m = e * 3;
        const x = (HX[m] = T[p] + T[q]), y = (HX[m + 1] = T[p + 1] + T[q + 1]), z = (HX[m + 2] = T[p + 2] + T[q + 2]); // el doble del punto medio
        const h = (Math.imul(Math.round(x * 250), 73856093) ^ Math.imul(Math.round(y * 250), 19349663) ^ Math.imul(Math.round(z * 250), 83492791)) & 4095;
        for (let g = HM[h]; g >= 0; g = HN[g]) {
          const w = g * 3;
          if (Math.abs(HX[w] - x) > 2e-3 || Math.abs(HX[w + 1] - y) > 2e-3 || Math.abs(HX[w + 2] - z) > 2e-3) continue;
          const t2 = (g / 3) | 0, j2 = g - t2 * 3, o2 = t2 * NT, p2 = o2 + j2 * 3, f2 = o2 + (j2 === 0 ? 6 : j2 * 3 - 3);
          const mismo = Math.abs(T[p2] - T[p]) + Math.abs(T[p2 + 1] - T[p + 1]) + Math.abs(T[p2 + 2] - T[p + 2]), otro = Math.abs(T[p2] - T[q]) + Math.abs(T[p2 + 1] - T[q + 1]) + Math.abs(T[p2 + 2] - T[q + 2]);
          if (mismo > 3e-3 && otro > 3e-3) continue;
          // altura del vértice de enfrente del uno sobre el plano del otro, partida por lo que se aleja de la arista
          const ex = T[q] - T[p], ey = T[q + 1] - T[p + 1], ez = T[q + 2] - T[p + 2], ee = ex * ex + ey * ey + ez * ez || 1;
          // una hoja con sus dos caras (o un canto afiladísimo): el otro está doblado encima, y la arista sobresale
          const fx = T[f] - T[p], fy = T[f + 1] - T[p + 1], fz = T[f + 2] - T[p + 2], gx = T[f2] - T[p], gy = T[f2 + 1] - T[p + 1], gz = T[f2 + 2] - T[p + 2], fe = fx * ex + fy * ey + fz * ez, ge = gx * ex + gy * ey + gz * ez;
          const fg = fx * gx + fy * gy + fz * gz - (fe * ge) / ee; // producto de lo que cada uno se aparta de la arista
          if (fg > 0 && fg * fg > 0.88 * (fx * fx + fy * fy + fz * fz - (fe * fe) / ee) * (gx * gx + gy * gy + gz * gz - (ge * ge) / ee)) continue;
          for (let v = 0; v < 2; v++) {
            const oa = v ? o2 : o, fb = v ? f : f2, x2 = T[fb] - T[p], y2 = T[fb + 1] - T[p + 1], z2 = T[fb + 2] - T[p + 2], k = (x2 * ex + y2 * ey + z2 * ez) / ee;
            const hx = x2 - ex * k, hy = y2 - ey * k, hz = z2 - ez * k, l = Math.sqrt(hx * hx + hy * hy + hz * hz) || 1;
            const sen = (T[oa + 9] * T[fb] + T[oa + 10] * T[fb + 1] + T[oa + 11] * T[fb + 2] - T[oa + 12]) / l, bit = v ? j2 : j, tt = v ? t2 : t;
            if (sen > -0.12) A[tt] &= ~(1 << bit);
            if (sen < 0.12) A[tt] &= ~(8 << bit);
          }
        }
        HN[e] = HM[h]; HM[h] = e;
      }
    }
  }

  // ---------------------------------------------------------------------------------------------- contactos
  _mundo(i, s) {
    const T = this.zT[s], B = this.zB[s], A = this.zA[s], n = this.zn[s], W = this.pw, R = this.R, r = i * 9, f = this.fo[i], g = this.mg[s], cj = this.cj, b = i * 6;
    const x0 = cj[b] - g, y0 = cj[b + 1] - g, z0 = cj[b + 2] - g, x1 = cj[b + 3] + g, y1 = cj[b + 4] + g, z1 = cj[b + 5] + g;
    let nl = 0;
    for (let t = 0, q = 0; t < n; t++, q += 6) if (B[q + 1] <= y1 && B[q + 4] >= y0 && B[q] <= x1 && B[q + 3] >= x0 && B[q + 2] <= z1 && B[q + 5] >= z0) LISTA[nl++] = t;
    N[3] = nl; X[0] = g; X[1] = this.P[i * 3]; X[2] = this.P[i * 3 + 1]; X[3] = this.P[i * 3 + 2];
    N[0] = 0;
    for (let k = 0; k < f.n; k++) {
      const w = (s * MAXP + k) * NW, t = W[w + 8];
      const a0 = W[w + 9] - g, a1 = W[w + 10] - g, a2 = W[w + 11] - g, b0 = W[w + 12] + g, b1 = W[w + 13] + g, b2 = W[w + 14] + g;
      for (let l = 0; l < nl; l++) {
        const u = LISTA[l], q = u * 6;
        if (B[q + 1] > b1 || B[q + 4] < a1 || B[q] > b0 || B[q + 3] < a0 || B[q + 2] > b2 || B[q + 5] < a2) continue;
        const n0 = N[0]; N[4] = 1;
        if (t === CAJA) cajaTri(T, u * NT, A[u], W, w, R, r);
        else if (t === TRONCO) troncoTri(T, u * NT, A[u], W, w, R, r);
        else bolaTri(T, u * NT, A[u], W, w);
        if (N[4] < 0 && N[0] > n0) sinDetras(T, n0);
      }
      if (N[0]) { this._elige(i, -1); N[0] = 0; } // por piezas: mezcladas, de un paso a otro cambian los elegidos y la silla tiembla
    }
  }

  /** Dos objetos: pieza contra pieza. sa y sb, sus huecos en `pw`. */
  _par(i, j, sa, sb) {
    const W = this.pw, R = this.R, fa = this.fo[i], fb = this.fo[j], g = X[0];
    N[0] = 0;
    for (let k = 0; k < fa.n; k++) {
      const w = (sa * MAXP + k) * NW;
      for (let l = 0; l < fb.n; l++) {
        const v = (sb * MAXP + l) * NW;
        if (W[w + 9] > W[v + 12] + g || W[w + 12] < W[v + 9] - g || W[w + 10] > W[v + 13] + g || W[w + 13] < W[v + 10] - g || W[w + 11] > W[v + 14] + g || W[w + 14] < W[v + 11] - g) continue;
        const ba = W[w + 8] === BOLA, bb = W[v + 8] === BOLA;
        if (ba && bb) continue; // hojas con hojas: se mezclan
        if (ba) { X[15] = W[w]; X[16] = W[w + 1]; X[17] = W[w + 2]; X[18] = W[w + 6]; bolaCaja(W, v, R, j * 9, -1); }
        else if (bb) { X[15] = W[v]; X[16] = W[v + 1]; X[17] = W[v + 2]; X[18] = W[v + 6]; bolaCaja(W, w, R, i * 9, 1); }
        else cajaCaja(W, w, R, i * 9, v, R, j * 9);
      }
      if (N[0]) { this._elige(i, j); N[0] = 0; }
    }
  }

  /** De los candidatos, por cada dirección, los cuatro que mejor sujetan: el más hondo y los que más abarcan. */
  _elige(a, b) {
    const n = N[0];
    for (let i = 0; i < n; i++) USADO[i] = 0;
    for (let quedan = n, v = 0; quedan > 0 && v < 8; v++) {
      let p = -1, m = 1e9;
      for (let i = 0; i < n; i++) if (!USADO[i] && K[i * NK + 6] < m) { m = K[i * NK + 6]; p = i; }
      const o = p * NK, nx = K[o + 3], ny = K[o + 4], nz = K[o + 5], px = K[o], py = K[o + 1], pz = K[o + 2];
      let ng = 0;
      for (let i = 0; i < n; i++) { if (USADO[i]) continue; const k = i * NK; if (K[k + 3] * nx + K[k + 4] * ny + K[k + 5] * nz > 0.96) { USADO[i] = 1; GRUPO[ng++] = i; } }
      quedan -= ng;
      this._crea(p, a, b);
      if (ng < 2) continue;
      let q = -1, l = 0.02;
      for (let k = 0; k < ng; k++) { const c = GRUPO[k] * NK, d = Math.sqrt((K[c] - px) * (K[c] - px) + (K[c + 1] - py) * (K[c + 1] - py) + (K[c + 2] - pz) * (K[c + 2] - pz)) - 3 * (K[c + 6] - m); if (d > l) { l = d; q = GRUPO[k]; } }
      if (q < 0) continue;
      this._crea(q, a, b);
      const c2 = q * NK, ex = K[c2] - px, ey = K[c2 + 1] - py, ez = K[c2 + 2] - pz, le = Math.sqrt(ex * ex + ey * ey + ez * ez);
      const sx = (ny * ez - nz * ey) / le, sy = (nz * ex - nx * ez) / le, sz = (nx * ey - ny * ex) / le; // de lado
      let r = -1, t = -1, mr = 0.02, mt = 0.02;
      for (let k = 0; k < ng; k++) {
        const c = GRUPO[k] * NK, d = (K[c] - px) * sx + (K[c + 1] - py) * sy + (K[c + 2] - pz) * sz, z = 3 * (K[c + 6] - m);
        if (d - z > mr) { mr = d - z; r = GRUPO[k]; }
        if (-d - z > mt) { mt = -d - z; t = GRUPO[k]; }
      }
      if (r >= 0) this._crea(r, a, b);
      if (t >= 0) this._crea(t, a, b);
      // en suelo irregular puede haber más apoyos de verdad: si se deja uno fuera, al paso siguiente se hunde, entra en lugar de otro y la pieza tiembla
      for (let k = 0, mas = 0; k < ng && mas < 4; k++) {
        const u = GRUPO[k], c = u * NK;
        if (K[c + 6] > -0.001 || u === p || u === q || u === r || u === t) continue;
        let lejos = 1;
        for (let w = this.nc - 1; w >= 0 && lejos && this.CI[w * 4] === a && this.CI[w * 4 + 1] === b; w--) { const g = w * NC, x = this.C[g + 9] + this.P[a * 3] - K[c], y = this.C[g + 10] + this.P[a * 3 + 1] - K[c + 1], z = this.C[g + 11] + this.P[a * 3 + 2] - K[c + 2]; if (x * x + y * y + z * z < 0.0036) lejos = 0; }
        if (lejos) { this._crea(u, a, b); mas++; }
      }
    }
  }

  /** Contacto nuevo con el candidato q entre el objeto a y b (otro objeto, −1 el mundo, −2−k la persona k). Hereda el empuje del más parecido del paso anterior. */
  _crea(q, a, b) {
    const n = this.nc;
    if (n >= MAXC) return;
    this.nc++;
    const { C, CI, C0, CI0, P, R, IW, V, W } = this, g = n * NC, k = q * NK, a3 = a * 3, ra = a * 9, ia = a * 6;
    const nx = K[k + 3], ny = K[k + 4], nz = K[k + 5], sep = K[k + 6];
    const dyn = b >= 0 && this.E[b] === DESPIERTO ? 1 : 0;
    CI[n * 4] = a; CI[n * 4 + 1] = b; CI[n * 4 + 2] = dyn; CI[n * 4 + 3] = 0;
    C[g] = nx; C[g + 1] = ny; C[g + 2] = nz;
    // dos tangentes
    let t1x, t1y, t1z;
    if (ny > 0.8 || ny < -0.8) { const l = 1 / Math.sqrt(ny * ny + nx * nx); t1x = ny * l; t1y = -nx * l; t1z = 0; } else { const l = 1 / Math.sqrt(nx * nx + nz * nz); t1x = nz * l; t1y = 0; t1z = -nx * l; }
    const t2x = ny * t1z - nz * t1y, t2y = nz * t1x - nx * t1z, t2z = nx * t1y - ny * t1x;
    C[g + 3] = t1x; C[g + 4] = t1y; C[g + 5] = t1z; C[g + 6] = t2x; C[g + 7] = t2y; C[g + 8] = t2z;
    const rx = K[k] - P[a3], ry = K[k + 1] - P[a3 + 1], rz = K[k + 2] - P[a3 + 2];
    C[g + 9] = rx; C[g + 10] = ry; C[g + 11] = rz;
    const l0 = rx * R[ra] + ry * R[ra + 1] + rz * R[ra + 2], l1 = rx * R[ra + 3] + ry * R[ra + 4] + rz * R[ra + 5], l2 = rx * R[ra + 6] + ry * R[ra + 7] + rz * R[ra + 8];
    C[g + 15] = l0; C[g + 16] = l1; C[g + 17] = l2;
    // la separación se sigue con los puntos de apoyo girados: s = C[21] + n · (pa − pb)
    let adj = sep - (nx * K[k] + ny * K[k + 1] + nz * K[k + 2]);
    let vx = V[a3] + W[a3 + 1] * rz - W[a3 + 2] * ry, vy = V[a3 + 1] + W[a3 + 2] * rx - W[a3] * rz, vz = V[a3 + 2] + W[a3] * ry - W[a3 + 1] * rx;
    for (let e = 0; e < 3; e++) {
      const d = g + e * 3, ux = C[d], uy = C[d + 1], uz = C[d + 2], cx = ry * uz - rz * uy, cy = rz * ux - rx * uz, cz = rx * uy - ry * ux, z = g + 33 + e * 3;
      C[z] = IW[ia] * cx + IW[ia + 1] * cy + IW[ia + 2] * cz; C[z + 1] = IW[ia + 1] * cx + IW[ia + 3] * cy + IW[ia + 4] * cz; C[z + 2] = IW[ia + 2] * cx + IW[ia + 4] * cy + IW[ia + 5] * cz;
      C[g + 22 + e] = this.im[a] + cx * C[z] + cy * C[z + 1] + cz * C[z + 2];
    }
    C[g + 52] = C[g + 53] = C[g + 54] = 0; C[g + 51] = 1e9;
    if (dyn) {
      const b3 = b * 3, rb = b * 9, ib = b * 6, sx = K[k] - P[b3], sy = K[k + 1] - P[b3 + 1], sz = K[k + 2] - P[b3 + 2];
      C[g + 12] = sx; C[g + 13] = sy; C[g + 14] = sz;
      C[g + 18] = sx * R[rb] + sy * R[rb + 1] + sz * R[rb + 2]; C[g + 19] = sx * R[rb + 3] + sy * R[rb + 4] + sz * R[rb + 5]; C[g + 20] = sx * R[rb + 6] + sy * R[rb + 7] + sz * R[rb + 8];
      adj = sep;
      vx -= V[b3] + W[b3 + 1] * sz - W[b3 + 2] * sy; vy -= V[b3 + 1] + W[b3 + 2] * sx - W[b3] * sz; vz -= V[b3 + 2] + W[b3] * sy - W[b3 + 1] * sx;
      for (let e = 0; e < 3; e++) {
        const d = g + e * 3, ux = C[d], uy = C[d + 1], uz = C[d + 2], cx = sy * uz - sz * uy, cy = sz * ux - sx * uz, cz = sx * uy - sy * ux, z = g + 42 + e * 3;
        C[z] = IW[ib] * cx + IW[ib + 1] * cy + IW[ib + 2] * cz; C[z + 1] = IW[ib + 1] * cx + IW[ib + 3] * cy + IW[ib + 4] * cz; C[z + 2] = IW[ib + 2] * cx + IW[ib + 4] * cy + IW[ib + 5] * cz;
        C[g + 22 + e] += this.im[b] + cx * C[z] + cy * C[z + 1] + cz * C[z + 2];
      }
    } else if (b < -1) {
      const p = (-2 - b) * 9, G9 = this.gp;
      C[g + 52] = G9[p + 3]; C[g + 54] = G9[p + 5];
      vx -= G9[p + 3]; vz -= G9[p + 5];
      C[g + 51] = Math.max(250, 9 / this.im[a]) * H; // N·s por subpaso: lo que empuja una persona (a lo pesado, con todo el cuerpo: se mueve, pero despacio)
    }
    for (let e = 22; e < 25; e++) C[g + e] = 1 / C[g + e];
    C[g + 29] = vx * nx + vy * ny + vz * nz;
    C[g + 28] = 0;
    C[g + 30] = b >= 0 ? Math.sqrt(this.mu[a] * this.mu[b]) : b === -1 ? this.mu[a] : 0.15;
    C[g + 31] = b >= 0 ? (this.bo[a] + this.bo[b]) / 2 : b === -1 ? this.bo[a] : 0;
    C[g + 25] = C[g + 26] = C[g + 27] = 0;
    // lo del paso anterior
    let perdon = this.nuevo[a] && sep < -HOLGA ? -sep - HOLGA : 0, m = 0.0036, cual = -1, m2 = 0.04, vecino = -1;
    for (let c = this.ini0[a], f = this.fin0[a]; c < f; c++) {
      const o = c * NC;
      if (CI0[c * 4 + 1] !== b || C0[o] * nx + C0[o + 1] * ny + C0[o + 2] * nz < 0.85) continue;
      const d = (C0[o + 15] - l0) * (C0[o + 15] - l0) + (C0[o + 16] - l1) * (C0[o + 16] - l1) + (C0[o + 17] - l2) * (C0[o + 17] - l2);
      if (d < m && !CI0[c * 4 + 3]) { m = d; cual = c; }
      if (d < m2) { m2 = d; vecino = c; }
    }
    if (cual >= 0) {
      const o = cual * NC;
      CI0[cual * 4 + 3] = 1;
      C[g + 25] = C0[o + 25];
      const fx = C0[o + 3] * C0[o + 26] + C0[o + 6] * C0[o + 27], fy = C0[o + 4] * C0[o + 26] + C0[o + 7] * C0[o + 27], fz = C0[o + 5] * C0[o + 26] + C0[o + 8] * C0[o + 27];
      C[g + 26] = fx * t1x + fy * t1y + fz * t1z; C[g + 27] = fx * t2x + fy * t2y + fz * t2z;
    }
    if (vecino >= 0 && C0[vecino * NC + 32] > 0) { // ya estaba metido en el suelo al despertar (en las cuestas el mapa los pone rectos): no salta, sale según se mueve
      const v = Math.abs(V[a3]) + Math.abs(V[a3 + 1]) + Math.abs(V[a3 + 2]);
      perdon = Math.max(perdon, Math.min(C0[vecino * NC + 32] - v * PASO * 0.5, -sep - HOLGA));
    }
    if (perdon < 0) perdon = 0;
    C[g + 32] = perdon; C[g + 21] = adj + perdon;
  }

  // ---------------------------------------------------------------------------------------------- un paso
  _inercia(i) {
    const R = this.R, r = i * 9, I = this.IW, q = i * 6, a = this.ii[i * 3], b = this.ii[i * 3 + 1], c = this.ii[i * 3 + 2];
    const x0 = R[r], x1 = R[r + 1], x2 = R[r + 2], y0 = R[r + 3], y1 = R[r + 4], y2 = R[r + 5], z0 = R[r + 6], z1 = R[r + 7], z2 = R[r + 8];
    I[q] = a * x0 * x0 + b * y0 * y0 + c * z0 * z0; I[q + 1] = a * x0 * x1 + b * y0 * y1 + c * z0 * z1; I[q + 2] = a * x0 * x2 + b * y0 * y2 + c * z0 * z2;
    I[q + 3] = a * x1 * x1 + b * y1 * y1 + c * z1 * z1; I[q + 4] = a * x1 * x2 + b * y1 * y2 + c * z1 * z2; I[q + 5] = a * x2 * x2 + b * y2 * y2 + c * z2 * z2;
  }

  _topa(i) {
    const { V, W } = this, a = i * 3, v = V[a] * V[a] + V[a + 1] * V[a + 1] + V[a + 2] * V[a + 2], w = W[a] * W[a] + W[a + 1] * W[a + 1] + W[a + 2] * W[a + 2];
    if (v > VMAX * VMAX) { const k = VMAX / Math.sqrt(v); V[a] *= k; V[a + 1] *= k; V[a + 2] *= k; }
    if (w > WMAX * WMAX) { const k = WMAX / Math.sqrt(w); W[a] *= k; W[a + 1] *= k; W[a + 2] *= k; }
  }

  /** Un sesentavo de segundo. */
  paso() {
    const { lista, V, W, P, Q, R, PV, QV, sl, cj, zr, mg, rad, E } = this;
    this.ng = 0;
    // los contactos del paso anterior pasan a ser los viejos
    let x = this.C; this.C = this.C0; this.C0 = x; x = this.CI; this.CI = this.CI0; this.CI0 = x; x = this.ini; this.ini = this.ini0; this.ini0 = x; x = this.fin; this.fin = this.fin0; this.fin0 = x;
    this.nc = 0;
    for (let k = 0; k < this.nd; k++) {
      const i = lista[k], a = i * 3, s = sl[i], b = i * 6, z = s * 6;
      PV[a] = P[a]; PV[a + 1] = P[a + 1]; PV[a + 2] = P[a + 2]; const q = i * 4; QV[q] = Q[q]; QV[q + 1] = Q[q + 1]; QV[q + 2] = Q[q + 2]; QV[q + 3] = Q[q + 3];
      this._inercia(i);
      this._pone(i, s);
      const v = Math.sqrt(V[a] * V[a] + V[a + 1] * V[a + 1] + V[a + 2] * V[a + 2]), w = Math.sqrt(W[a] * W[a] + W[a + 1] * W[a + 1] + W[a + 2] * W[a + 2]);
      const m = (mg[s] = 0.012 + PASO * Math.min(v + w * rad[i] + 0.16, 14));
      if (this.zn[s] < 0 || cj[b] - m < zr[z] || cj[b + 1] - m < zr[z + 1] || cj[b + 2] - m < zr[z + 2] || cj[b + 3] + m > zr[z + 3] || cj[b + 4] + m > zr[z + 4] || cj[b + 5] + m > zr[z + 5]) this._recoge(i, s);
    }
    for (let k = 0; k < this.nd; k++) { // la lista puede crecer: lo que se golpea despierta
      const i = lista[k], s = sl[i], b = i * 6;
      if (this.zn[s] < 0) { mg[s] = 0.02; this._inercia(i); this._recoge(i, s); }
      this.ini[i] = this.nc;
      for (let j = k + 1; j < this.nd; j++) {
        const o = lista[j], c = o * 6, g = (X[0] = Math.max(mg[s], mg[sl[o]]));
        if (cj[b] - g > cj[c + 3] || cj[b + 3] + g < cj[c] || cj[b + 1] - g > cj[c + 4] || cj[b + 4] + g < cj[c + 1] || cj[b + 2] - g > cj[c + 5] || cj[b + 5] + g < cj[c + 2]) continue;
        this._par(i, o, s, sl[o]);
      }
      this._dormidos(i, s);
      this._personas(i, s);
      this._mundo(i, s);
      this.fin[i] = this.nc;
    }
    for (let k = 0; k < this.nd; k++) this.nuevo[lista[k]] = 0;
    for (let n = 0; n < SUBPASOS; n++) {
      for (let k = 0; k < this.nd; k++) V[lista[k] * 3 + 1] -= G * H;
      this._arranca();
      this._resuelve(1);
      this._integra();
      this._resuelve(0);
    }
    this._rebota();
    this._asienta();
    for (let k = 0; k < 16; k++) if (this.gp[k * 9 + 8] > 0) this.gp[k * 9 + 8]--;
    this.stats.contactos = this.nc;
    void E;
  }

  /** Contra lo que está dormido: si el golpe es de verdad, lo despierta; si no, hace de suelo. */
  _dormidos(i, s) {
    const cj = this.cj, b = i * 6, g = this.mg[s], a = i * 3, V = this.V;
    BX[0] = cj[b] - g; BX[1] = cj[b + 1] - g; BX[2] = cj[b + 2] - g; BX[3] = cj[b + 3] + g; BX[4] = cj[b + 4] + g; BX[5] = cj[b + 5] + g;
    const n = this._vecinos();
    for (let q = 0; q < n; q++) DORM[q] = VEC[q];
    for (let q = 0; q < n; q++) {
      const j = DORM[q];
      if (this.E[j] === DESPIERTO) continue; // lo acaba de despertar un vecino
      this._pone(j, this.tope);
      X[0] = g;
      const n0 = this.nc;
      this._par(i, j, s, this.tope);
      if (this.nc === n0) continue;
      let choca = 0;
      for (let c = n0; c < this.nc; c++) { const o = c * NC, v = this.C[o + 29]; if (v < -0.35 && K !== null && this.C[o + 21] + this._cota(c) < -v * PASO + 0.004 && this.im[j] < this.im[i] * 12) choca = 1; }
      if (choca && !this._firme(j) && this.despierta(j)) { // se rehace el par, ya con los dos libres
        this.nc = n0;
        this._inercia(j);
        this.mg[this.sl[j]] = 0.02;
        X[0] = g;
        this._par(i, j, s, this.sl[j]);
      }
    }
    void V; void a;
  }

  /** n · punto de apoyo en a (en metros; para saber la separación de un contacto recién creado con algo fijo). */
  _cota(c) { const o = c * NC, a = this.CI[c * 4] * 3, C = this.C, P = this.P; return C[o] * (P[a] + C[o + 9]) + C[o + 1] * (P[a + 1] + C[o + 10]) + C[o + 2] * (P[a + 2] + C[o + 11]); }

  _personas(i, s) {
    const G9 = this.gp, cj = this.cj, b = i * 6;
    for (let k = 0; k < 16; k++) {
      const g = k * 9;
      if (G9[g + 8] <= 0) continue;
      const ra = G9[g + 6] + 0.1;
      if (cj[b] > G9[g] + ra || cj[b + 3] < G9[g] - ra || cj[b + 2] > G9[g + 2] + ra || cj[b + 5] < G9[g + 2] - ra || cj[b + 1] > G9[g + 1] + G9[g + 7] || cj[b + 4] < G9[g + 1] + 0.2) continue;
      N[0] = 0; X[0] = 0.02;
      this._cuerpoContra(i, s, g);
      if (N[0]) this._elige(i, -2 - k);
    }
  }

  /** Aplica de entrada lo que cada contacto empujaba en el subpaso anterior. */
  _arranca() {
    const { C, CI, V, W, im } = this;
    for (let c = 0, g = 0; c < this.nc; c++, g += NC) {
      const pn = C[g + 25], p1 = C[g + 26], p2 = C[g + 27];
      if (pn === 0) continue;
      const a = CI[c * 4], a3 = a * 3, ma = im[a], fx = C[g] * pn + C[g + 3] * p1 + C[g + 6] * p2, fy = C[g + 1] * pn + C[g + 4] * p1 + C[g + 7] * p2, fz = C[g + 2] * pn + C[g + 5] * p1 + C[g + 8] * p2;
      V[a3] += fx * ma; V[a3 + 1] += fy * ma; V[a3 + 2] += fz * ma;
      W[a3] += C[g + 33] * pn + C[g + 36] * p1 + C[g + 39] * p2; W[a3 + 1] += C[g + 34] * pn + C[g + 37] * p1 + C[g + 40] * p2; W[a3 + 2] += C[g + 35] * pn + C[g + 38] * p1 + C[g + 41] * p2;
      if (CI[c * 4 + 2]) {
        const b = CI[c * 4 + 1], b3 = b * 3, mb = im[b];
        V[b3] -= fx * mb; V[b3 + 1] -= fy * mb; V[b3 + 2] -= fz * mb;
        W[b3] -= C[g + 42] * pn + C[g + 45] * p1 + C[g + 48] * p2; W[b3 + 1] -= C[g + 43] * pn + C[g + 46] * p1 + C[g + 49] * p2; W[b3 + 2] -= C[g + 44] * pn + C[g + 47] * p1 + C[g + 50] * p2;
      }
    }
  }

  /** Una vuelta a todos los contactos. sesgo: 1, corrige también la penetración; 0, solo la velocidad (quita la que metió la corrección). */
  _resuelve(sesgo) {
    const { C, CI, V, W, P, R, im } = this;
    for (let c = 0, g = 0; c < this.nc; c++, g += NC) {
      const a = CI[c * 4], a3 = a * 3, ra = a * 9, din = CI[c * 4 + 2], b = din ? CI[c * 4 + 1] : 0, b3 = b * 3;
      const nx = C[g], ny = C[g + 1], nz = C[g + 2], rx = C[g + 9], ry = C[g + 10], rz = C[g + 11];
      // separación ahora
      const l0 = C[g + 15], l1 = C[g + 16], l2 = C[g + 17];
      let qx = P[a3] + R[ra] * l0 + R[ra + 3] * l1 + R[ra + 6] * l2, qy = P[a3 + 1] + R[ra + 1] * l0 + R[ra + 4] * l1 + R[ra + 7] * l2, qz = P[a3 + 2] + R[ra + 2] * l0 + R[ra + 5] * l1 + R[ra + 8] * l2;
      let sx = 0, sy = 0, sz = 0;
      if (din) {
        const rb = b * 9, k0 = C[g + 18], k1 = C[g + 19], k2 = C[g + 20];
        qx -= P[b3] + R[rb] * k0 + R[rb + 3] * k1 + R[rb + 6] * k2; qy -= P[b3 + 1] + R[rb + 1] * k0 + R[rb + 4] * k1 + R[rb + 7] * k2; qz -= P[b3 + 2] + R[rb + 2] * k0 + R[rb + 5] * k1 + R[rb + 8] * k2;
        sx = C[g + 12]; sy = C[g + 13]; sz = C[g + 14];
      }
      const s = C[g + 21] + nx * qx + ny * qy + nz * qz;
      let vax = V[a3], vay = V[a3 + 1], vaz = V[a3 + 2], wax = W[a3], way = W[a3 + 1], waz = W[a3 + 2], vbx = 0, vby = 0, vbz = 0, wbx = 0, wby = 0, wbz = 0;
      if (din) { vbx = V[b3]; vby = V[b3 + 1]; vbz = V[b3 + 2]; wbx = W[b3]; wby = W[b3 + 1]; wbz = W[b3 + 2]; } else { vbx = C[g + 52]; vby = C[g + 53]; vbz = C[g + 54]; }
      const ma = im[a], mb = din ? im[b] : 0;
      // rozamiento, dentro del cono
      const pn0 = C[g + 25];
      if (pn0 > 0) {
        const vx = vax + way * rz - waz * ry - vbx - wby * sz + wbz * sy, vy = vay + waz * rx - wax * rz - vby - wbz * sx + wbx * sz, vz = vaz + wax * ry - way * rx - vbz - wbx * sy + wby * sx;
        const o1 = C[g + 26], o2 = C[g + 27], tope = C[g + 30] * pn0;
        let p1 = o1 - C[g + 23] * (vx * C[g + 3] + vy * C[g + 4] + vz * C[g + 5]), p2 = o2 - C[g + 24] * (vx * C[g + 6] + vy * C[g + 7] + vz * C[g + 8]);
        const l = p1 * p1 + p2 * p2;
        if (l > tope * tope) { const k = tope / Math.sqrt(l); p1 *= k; p2 *= k; }
        C[g + 26] = p1; C[g + 27] = p2; p1 -= o1; p2 -= o2;
        const fx = C[g + 3] * p1 + C[g + 6] * p2, fy = C[g + 4] * p1 + C[g + 7] * p2, fz = C[g + 5] * p1 + C[g + 8] * p2;
        vax += fx * ma; vay += fy * ma; vaz += fz * ma; wax += C[g + 36] * p1 + C[g + 39] * p2; way += C[g + 37] * p1 + C[g + 40] * p2; waz += C[g + 38] * p1 + C[g + 41] * p2;
        if (din) { vbx -= fx * mb; vby -= fy * mb; vbz -= fz * mb; wbx -= C[g + 45] * p1 + C[g + 48] * p2; wby -= C[g + 46] * p1 + C[g + 49] * p2; wbz -= C[g + 47] * p1 + C[g + 50] * p2; }
      }
      // normal
      const vn = (vax + way * rz - waz * ry - vbx - wby * sz + wbz * sy) * nx + (vay + waz * rx - wax * rz - vby - wbz * sx + wbx * sz) * ny + (vaz + wax * ry - way * rx - vbz - wbx * sy + wby * sx) * nz;
      let sg = 0, km = 1, ki = 0;
      if (s > 0) sg = s / H; // aún no se tocan: que no se pasen
      else if (sesgo) { sg = (din ? KB : KBS) * (s + HOLGA); if (sg > 0) sg = 0; if (sg < -EMPUJE) sg = -EMPUJE; km = din ? KM : KMS; ki = din ? KI : KIS; }
      let p = pn0 - C[g + 22] * km * (vn + sg) - ki * pn0;
      if (p < 0) p = 0; if (p > C[g + 51]) p = C[g + 51];
      C[g + 25] = p; if (p > C[g + 28]) C[g + 28] = p;
      p -= pn0;
      vax += nx * p * ma; vay += ny * p * ma; vaz += nz * p * ma; wax += C[g + 33] * p; way += C[g + 34] * p; waz += C[g + 35] * p;
      V[a3] = vax; V[a3 + 1] = vay; V[a3 + 2] = vaz; W[a3] = wax; W[a3 + 1] = way; W[a3 + 2] = waz;
      if (din) { V[b3] = vbx - nx * p * mb; V[b3 + 1] = vby - ny * p * mb; V[b3 + 2] = vbz - nz * p * mb; W[b3] = wbx - C[g + 42] * p; W[b3 + 1] = wby - C[g + 43] * p; W[b3 + 2] = wbz - C[g + 44] * p; }
    }
  }

  _integra() {
    const { lista, P, Q, V, W, R, C, CI } = this;
    for (let k = 0; k < this.nd; k++) {
      const i = lista[k], a = i * 3, q = i * 4;
      this._topa(i);
      P[a] += V[a] * H; P[a + 1] += V[a + 1] * H; P[a + 2] += V[a + 2] * H;
      const h = H / 2, wx = W[a] * h, wy = W[a + 1] * h, wz = W[a + 2] * h, x = Q[q], y = Q[q + 1], z = Q[q + 2], w = Q[q + 3];
      const nx = x + wx * w + wy * z - wz * y, ny = y + wy * w + wz * x - wx * z, nz = z + wz * w + wx * y - wy * x, nw = w - wx * x - wy * y - wz * z, l = 1 / Math.sqrt(nx * nx + ny * ny + nz * nz + nw * nw);
      Q[q] = nx * l; Q[q + 1] = ny * l; Q[q + 2] = nz * l; Q[q + 3] = nw * l;
      ejes(Q, q, R, i * 9);
    }
    // las personas siguen andando: la separación con ellas cambia sola
    for (let c = 0, g = 0; c < this.nc; c++, g += NC) if (CI[c * 4 + 1] < -1) C[g + 21] -= (C[g] * C[g + 52] + C[g + 2] * C[g + 54]) * H;
  }

  /** Rebote, al final del paso; y los golpes que se oyen. */
  _rebota() {
    const { C, CI, V, W, im, golpes } = this;
    for (let c = 0, g = 0; c < this.nc; c++, g += NC) {
      const pm = C[g + 28], v0 = C[g + 29], a = CI[c * 4], b = CI[c * 4 + 1], a3 = a * 3;
      if (b < -1) { const r = (-2 - b) * 3; this.reac[r] -= C[g] * C[g + 25] * SUBPASOS; this.reac[r + 2] -= C[g + 2] * C[g + 25] * SUBPASOS; continue; }
      if (pm <= 0) continue;
      this.toca[a] = 2; if (CI[c * 4 + 2]) this.toca[b] = 2;
      if (v0 > -0.8) continue;
      if (this.ng < 16) { let k = 0; for (; k < this.ng; k++) if (golpes[k * 5] === a) break; const o = k * 5; if (k === this.ng) { this.ng++; golpes[o] = a; golpes[o + 4] = 0; } if (-v0 > golpes[o + 4]) { golpes[o + 1] = this.P[a3] + C[g + 9]; golpes[o + 2] = this.P[a3 + 1] + C[g + 10]; golpes[o + 3] = this.P[a3 + 2] + C[g + 11]; golpes[o + 4] = -v0; } }
      const din = CI[c * 4 + 2], b3 = din ? b * 3 : 0, rx = C[g + 9], ry = C[g + 10], rz = C[g + 11];
      let vx = V[a3] + W[a3 + 1] * rz - W[a3 + 2] * ry, vy = V[a3 + 1] + W[a3 + 2] * rx - W[a3] * rz, vz = V[a3 + 2] + W[a3] * ry - W[a3 + 1] * rx;
      if (din) { const sx = C[g + 12], sy = C[g + 13], sz = C[g + 14]; vx -= V[b3] + W[b3 + 1] * sz - W[b3 + 2] * sy; vy -= V[b3 + 1] + W[b3 + 2] * sx - W[b3] * sz; vz -= V[b3 + 2] + W[b3] * sy - W[b3 + 1] * sx; }
      const vn = vx * C[g] + vy * C[g + 1] + vz * C[g + 2];
      const p = -C[g + 22] * (vn + C[g + 31] * v0);
      if (p <= 0) continue;
      const ma = im[a] * p;
      V[a3] += C[g] * ma; V[a3 + 1] += C[g + 1] * ma; V[a3 + 2] += C[g + 2] * ma; W[a3] += C[g + 33] * p; W[a3 + 1] += C[g + 34] * p; W[a3 + 2] += C[g + 35] * p;
      if (din) { const mb = im[b] * p; V[b3] -= C[g] * mb; V[b3 + 1] -= C[g + 1] * mb; V[b3 + 2] -= C[g + 2] * mb; W[b3] -= C[g + 42] * p; W[b3 + 1] -= C[g + 43] * p; W[b3 + 2] -= C[g + 44] * p; }
    }
  }

  /** Roce del aire y de rodar, y a dormir: los que se tocan, todos a la vez. */
  _asienta() {
    const { lista, V, W, t0, ed, toca, uf, tm, CI, C, sl, rad } = this;
    for (let k = 0; k < this.nd; k++) { uf[k] = k; tm[k] = 1e9; ORDEN[lista[k]] = k; }
    for (let k = 0; k < this.nd; k++) {
      const i = lista[k], a = i * 3;
      ed[i] += PASO;
      if (toca[i]) toca[i]--;
      let v = Math.sqrt(V[a] * V[a] + V[a + 1] * V[a + 1] + V[a + 2] * V[a + 2]), w = Math.sqrt(W[a] * W[a] + W[a + 1] * W[a + 1] + W[a + 2] * W[a + 2]);
      let fv = 1 - 0.06 * PASO, fw = 1 - (toca[i] ? (this.ru[i] ? 0.12 : 1.2) : 0.12) * PASO;
      if (toca[i]) {
        if (this.ru[i] && w > 0) fw *= Math.max(0, 1 - (this.ru[i] * G * PASO * 0.67) / (this._rueda(i) * w)); // resistencia a rodar
        if (v < 0.22 && w * rad[i] < 0.35) { fv *= 0.965; fw *= 0.93; } // al final, el tembleque se apaga
        if (ed[i] > 5 && v < 0.6) { fv *= 0.97; fw *= 0.95; }
      }
      V[a] *= fv; V[a + 1] *= fv; V[a + 2] *= fv; W[a] *= fw; W[a + 1] *= fw; W[a + 2] *= fw;
      v *= fv; w *= fw;
      const viejo = ed[i] > 6 ? 2.5 : 1;
      if (toca[i] && v < 0.05 * viejo && w * rad[i] < 0.06 * viejo) t0[i] += PASO; else t0[i] = 0;
      if (this.P[a + 1] < this.P0[a + 1] - 80) { t0[i] = 1e3; toca[i] = 1; } // se ha caído del mundo
    }
    for (let c = 0; c < this.nc; c++) {
      if (!CI[c * 4 + 2] || C[c * NC + 28] <= 0) continue;
      let p = ORDEN[CI[c * 4]], q = ORDEN[CI[c * 4 + 1]];
      while (uf[p] !== p) p = uf[p] = uf[uf[p]];
      while (uf[q] !== q) q = uf[q] = uf[uf[q]];
      if (p !== q) uf[q] = p;
    }
    for (let k = 0; k < this.nd; k++) { let p = k; while (uf[p] !== p) p = uf[p]; uf[k] = p; }
    for (let k = 0; k < this.nd; k++) { const i = lista[k]; if (t0[i] < tm[uf[k]]) tm[uf[k]] = t0[i]; }
    for (let k = this.nd - 1; k >= 0; k--) FUERA[k] = tm[uf[k]] > T_DORMIR ? 1 : 0;
    for (let k = this.nd - 1; k >= 0; k--) if (FUERA[k]) this._duerme(lista[k]);
    void sl;
  }

  /** Radio con que rueda (el de su pieza más gorda). */
  _rueda(i) { const d = this.fo[i].d; return Math.max(d[7], d[8], 0.05) * this.esc[i]; }

  /** Avanza lo que toque. Devuelve true si algo se mueve (hay que volver a poner sus matrices). */
  update(dt) {
    if (!this.nd && !this.nq) { this.resto = 0; return false; }
    this.resto += dt;
    let n = 0;
    while (this.resto >= PASO && n < 3) {
      if (this.nq) this._reparte();
      this.paso(); this.resto -= PASO; n++;
      if (this.ng && this.alGolpear) this.alGolpear(); // `golpes` se rehace en cada paso
    }
    if (n === 3 && this.resto > PASO) this.resto = 0; // el juego va a tirones: la caída se ralentiza en vez de acumularse
    this.alfa = this.resto / PASO;
    return true;
  }

  // ---------------------------------------------------------------------------------------------- preguntas
  /** Rayo (dirección de longitud 1) contra lo que ya no está en su sitio; `todos`: también contra lo que sigue en él.
   *  `finos`: solo contra lo que las balas atraviesan, esté donde esté (si no, eso no cuenta). El resultado se reutiliza. */
  rayo(o, d, lejos, todos = false, finos = false) {
    const h = this._hit, cj = this.cj, ox = o.x, oy = o.y, oz = o.z, ix = 1 / d.x, iy = 1 / d.y, iz = 1 / d.z;
    let m = lejos, hay = false;
    const n = todos || finos ? this.n : this.nm;
    for (let q = 0; q < n; q++) {
      const i = todos || finos ? q : this.mov[q], b = i * 6;
      if (this.E[i] === QUITADO || (!todos && this.fino[i] !== (finos ? 1 : 0))) continue;
      const x0 = (cj[b] - ox) * ix, x1 = (cj[b + 3] - ox) * ix, y0 = (cj[b + 1] - oy) * iy, y1 = (cj[b + 4] - oy) * iy, z0 = (cj[b + 2] - oz) * iz, z1 = (cj[b + 5] - oz) * iz;
      const e = Math.max(Math.min(x0, x1), Math.min(y0, y1), Math.min(z0, z1)), s = Math.min(Math.max(x0, x1), Math.max(y0, y1), Math.max(z0, z1));
      if (!(e <= s && s >= 0 && e < m)) continue;
      const hu = this.E[i] === DESPIERTO ? this.sl[i] : this.tope; if (hu === this.tope) this._pone(i, hu);
      const f = this.fo[i], R = this.R, r = i * 9, W = this.pw;
      for (let k = 0; k < f.n; k++) {
        const w = (hu * MAXP + k) * NW, px = ox - W[w], py = oy - W[w + 1], pz = oz - W[w + 2], t = W[w + 8];
        // en los ejes de la pieza
        const a = px * R[r] + py * R[r + 1] + pz * R[r + 2], c = px * R[r + 3] + py * R[r + 4] + pz * R[r + 5], g = px * R[r + 6] + py * R[r + 7] + pz * R[r + 8];
        const u = d.x * R[r] + d.y * R[r + 1] + d.z * R[r + 2], v = d.x * R[r + 3] + d.y * R[r + 4] + d.z * R[r + 5], y = d.x * R[r + 6] + d.y * R[r + 7] + d.z * R[r + 8];
        let t0 = -1e9, t1 = 1e9, nx = 0, ny = 0, nz = 0;
        if (t === BOLA) continue; // las hojas no paran balas
        if (t === CAJA) {
          for (let ej = 0; ej < 3; ej++) { const oo = ej === 0 ? a : ej === 1 ? c : g, dd = ej === 0 ? u : ej === 1 ? v : y, hh = W[w + 3 + ej]; let q0 = (-hh - oo) / dd, q1 = (hh - oo) / dd, sg = -1; if (q0 > q1) { const z = q0; q0 = q1; q1 = z; sg = 1; } if (q0 > t0) { t0 = q0; nx = ej === 0 ? sg : 0; ny = ej === 1 ? sg : 0; nz = ej === 2 ? sg : 0; } if (q1 < t1) t1 = q1; }
        } else { // cilindro del radio medio
          const ra = (W[w + 6] + W[w + 7]) / 2, hh = W[w + 4], A = u * u + y * y, B = a * u + g * y, C = a * a + g * g - ra * ra, D = B * B - A * C;
          let q0 = (-hh - c) / v, q1 = (hh - c) / v, sg = -1; if (q0 > q1) { const z = q0; q0 = q1; q1 = z; sg = 1; }
          t0 = q0; t1 = q1; ny = sg;
          if (A > 1e-12) { if (D < 0) continue; const rq = Math.sqrt(D), s0 = (-B - rq) / A, s1 = (-B + rq) / A; if (s0 > t0) { t0 = s0; nx = (a + u * s0) / ra; nz = (g + y * s0) / ra; ny = 0; } if (s1 < t1) t1 = s1; } else if (C > 0) continue;
        }
        if (!(t0 <= t1) || t0 < 0 || t0 >= m) continue;
        m = t0; hay = true; h.i = i; h.distance = t0;
        h.point.x = ox + d.x * t0; h.point.y = oy + d.y * t0; h.point.z = oz + d.z * t0;
        h.normal.x = R[r] * nx + R[r + 3] * ny + R[r + 6] * nz; h.normal.y = R[r + 1] * nx + R[r + 4] * ny + R[r + 7] * nz; h.normal.z = R[r + 2] * nx + R[r + 5] * ny + R[r + 8] * nz;
      }
    }
    return hay ? h : null;
  }

  /** Objeto en su sitio que contiene el punto (para saber a cuál ha dado una bala que ha chocado con la malla fija), o −1. */
  cual(p, holgura = 0.06) {
    BX[0] = p.x - holgura; BX[1] = p.y - holgura; BX[2] = p.z - holgura; BX[3] = p.x + holgura; BX[4] = p.y + holgura; BX[5] = p.z + holgura;
    const n = this._vecinos();
    let m = 1e9, q = -1;
    for (let k = 0; k < n; k++) { const i = VEC[k], a = i * 3, d = Math.hypot(this.P[a] - p.x, this.P[a + 1] - p.y, this.P[a + 2] - p.z) / this.rad[i]; if (d < m) { m = d; q = i; } }
    return q;
  }

  /** Saca a una persona de lo pesado que ya no está en su sitio (lo ligero se aparta). Mueve `p` (los pies) y devuelve si ha tocado algo. */
  choca(p, radio = 0.34, alto = 1.78, peso = 30, dt = 0) {
    let toca = false;
    const cj = this.cj, G9 = this.gp, g = 15 * 9; // la última plaza de `gente` hace de borrador
    for (let q = 0; q < this.nm; q++) {
      const i = this.mov[q], b = i * 6;
      if (this.im[i] > 1 / peso || this.E[i] === QUITADO || cj[b] > p.x + radio || cj[b + 3] < p.x - radio || cj[b + 2] > p.z + radio || cj[b + 5] < p.z - radio || cj[b + 1] > p.y + alto || cj[b + 4] < p.y + 0.3) continue;
      const hu = this.E[i] === DESPIERTO ? this.sl[i] : this.tope; if (hu === this.tope) this._pone(i, hu);
      G9[g] = p.x; G9[g + 1] = p.y; G9[g + 2] = p.z; G9[g + 6] = radio; G9[g + 7] = alto; X[0] = 0; N[0] = 0;
      this._cuerpoContra(i, hu, g);
      let m = 0, k = -1; for (let c = 0; c < N[0]; c++) if (K[c * NK + 6] < m) { m = K[c * NK + 6]; k = c * NK; }
      if (k < 0) continue;
      if (dt > 0) { // nada cierra el paso para siempre: quien lleva un segundo largo empujando contra algo atascado acaba pasando por encima
        if (this.reloj - this.visto[i] > 0.6) this.terco[i] = 0;
        this.visto[i] = this.reloj;
        if ((this.terco[i] += dt) > 1.2) continue;
      }
      p.x += K[k + 3] * m; p.z += K[k + 5] * m; toca = true; // la normal va de la persona al objeto
    }
    return toca;
  }

  // ---------------------------------------------------------------------------------------------- salida
  /** Matriz de mundo del modelo (16 números, por columnas) en `m` desde `o`. */
  matriz(i, m, o = 0) {
    const { P, Q, PV, QV } = this, a = i * 3, q = i * 4, e = this.esc[i], c = this.fo[i].cdm, k = this.E[i] === DESPIERTO ? this.alfa : 1, l = 1 - k;
    const s = QV[q] * Q[q] + QV[q + 1] * Q[q + 1] + QV[q + 2] * Q[q + 2] + QV[q + 3] * Q[q + 3] < 0 ? -k : k;
    let x = QV[q] * l + Q[q] * s, y = QV[q + 1] * l + Q[q + 1] * s, z = QV[q + 2] * l + Q[q + 2] * s, w = QV[q + 3] * l + Q[q + 3] * s;
    const g = 1 / Math.sqrt(x * x + y * y + z * z + w * w); x *= g; y *= g; z *= g; w *= g;
    m[o] = (1 - 2 * (y * y + z * z)) * e; m[o + 1] = 2 * (x * y + w * z) * e; m[o + 2] = 2 * (x * z - w * y) * e; m[o + 3] = 0;
    m[o + 4] = 2 * (x * y - w * z) * e; m[o + 5] = (1 - 2 * (x * x + z * z)) * e; m[o + 6] = 2 * (y * z + w * x) * e; m[o + 7] = 0;
    m[o + 8] = 2 * (x * z + w * y) * e; m[o + 9] = 2 * (y * z - w * x) * e; m[o + 10] = (1 - 2 * (x * x + y * y)) * e; m[o + 11] = 0;
    for (let d = 0; d < 3; d++) m[o + 12 + d] = PV[a + d] * l + P[a + d] * k - m[o + d] * c[0] - m[o + 4 + d] * c[1] - m[o + 8 + d] * c[2];
    m[o + 15] = 1;
  }
}

const BX = new Float64Array(6); // caja de búsqueda
const GENTE = new Int16Array(256), DORM = new Int16Array(256), FUERA = new Uint8Array(256), ORDEN = new Int16Array(4096);
