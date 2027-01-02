// Trozos físicos instanciados (cascotes, astillas, esquirlas de cristal, casquillos).
// Física simple: gravedad, arrastre, rebote contra un plano de suelo por pieza (floorY) con fricción,
// giro libre y encogido al final de su vida. Sin asignaciones por frame.
import * as THREE from 'three/webgpu';
import { RoundedBoxGeometry } from 'three/addons/geometries/RoundedBoxGeometry.js';

const _m = new THREE.Matrix4();
const _q = new THREE.Quaternion();
const _dq = new THREE.Quaternion();
const _p = new THREE.Vector3();
const _s = new THREE.Vector3();
const _w = new THREE.Vector3();
const _c = new THREE.Color();
const _e = new THREE.Euler();

export class ChunkSystem {
  constructor({ geometry, material, capacity = 128, name = 'chunks', castShadow = false, gravity = 9.81 }) {
    this.capacity = capacity;
    this.count = 0;
    this.gravity = gravity;
    const F = (n = 1) => new Float32Array(capacity * n);
    this.p = F(3); this.v = F(3); this.q = F(4); this.w = F(3);
    this.scale = F(3); this.age = F(); this.life = F(); this.floorY = F(); this.bounce = F(); this.drag = F();
    this.rest = new Uint8Array(capacity);
    this.col = F(3);
    this.agua = null; // el mar, si el mapa tiene: lo que cae dentro se frena y se hunde
    this.onAgua = null; // (x, z, speed) => void (el anillo)
    this.mojado = new Uint8Array(capacity);
    this.onBounce = null; // (x, y, z, speed) => void (sonido de casquillos)

    const mesh = new THREE.InstancedMesh(geometry, material, capacity);
    mesh.name = name;
    mesh.count = 0;
    mesh.frustumCulled = false;
    mesh.castShadow = castShadow;
    mesh.receiveShadow = true;
    mesh.instanceMatrix.setUsage(THREE.DynamicDrawUsage);
    mesh.instanceColor = new THREE.InstancedBufferAttribute(new Float32Array(capacity * 3), 3);
    mesh.instanceColor.setUsage(THREE.DynamicDrawUsage);
    this.mesh = mesh;
  }

  spawn(x, y, z, vx, vy, vz, sx, sy, sz, life, floorY = -1e9, r = 1, g = 1, b = 1, spin = 18, bounce = 0.35, drag = 0.2) {
    if (this.count >= this.capacity) this._kill(0);
    const i = this.count++;
    const i3 = i * 3, i4 = i * 4;
    this.p[i3] = x; this.p[i3 + 1] = y; this.p[i3 + 2] = z;
    this.v[i3] = vx; this.v[i3 + 1] = vy; this.v[i3 + 2] = vz;
    _q.setFromEuler(_e.set(Math.random() * 6.28, Math.random() * 6.28, Math.random() * 6.28));
    this.q[i4] = _q.x; this.q[i4 + 1] = _q.y; this.q[i4 + 2] = _q.z; this.q[i4 + 3] = _q.w;
    this.w[i3] = (Math.random() - 0.5) * spin; this.w[i3 + 1] = (Math.random() - 0.5) * spin; this.w[i3 + 2] = (Math.random() - 0.5) * spin;
    this.scale[i3] = sx; this.scale[i3 + 1] = sy; this.scale[i3 + 2] = sz;
    this.age[i] = 0; this.life[i] = life; this.floorY[i] = floorY; this.bounce[i] = bounce; this.drag[i] = drag;
    this.rest[i] = this.mojado[i] = 0;
    this.col[i3] = r; this.col[i3 + 1] = g; this.col[i3 + 2] = b;
    return i;
  }

  /** Igual que spawn, pero con orientación inicial dada (casquillos). */
  spawnOriented(x, y, z, vx, vy, vz, quat, wx, wy, wz, sx, sy, sz, life, floorY, r = 1, g = 1, b = 1, bounce = 0.35, drag = 0.1) {
    const i = this.spawn(x, y, z, vx, vy, vz, sx, sy, sz, life, floorY, r, g, b, 0, bounce, drag);
    const i3 = i * 3, i4 = i * 4;
    this.q[i4] = quat.x; this.q[i4 + 1] = quat.y; this.q[i4 + 2] = quat.z; this.q[i4 + 3] = quat.w;
    this.w[i3] = wx; this.w[i3 + 1] = wy; this.w[i3 + 2] = wz;
    return i;
  }

  _kill(i) {
    const last = --this.count;
    if (i === last) return;
    for (let k = 0; k < 3; k++) {
      this.p[i * 3 + k] = this.p[last * 3 + k];
      this.v[i * 3 + k] = this.v[last * 3 + k];
      this.w[i * 3 + k] = this.w[last * 3 + k];
      this.scale[i * 3 + k] = this.scale[last * 3 + k];
      this.col[i * 3 + k] = this.col[last * 3 + k];
    }
    for (let k = 0; k < 4; k++) this.q[i * 4 + k] = this.q[last * 4 + k];
    this.age[i] = this.age[last]; this.life[i] = this.life[last]; this.floorY[i] = this.floorY[last];
    this.bounce[i] = this.bounce[last]; this.drag[i] = this.drag[last]; this.rest[i] = this.rest[last]; this.mojado[i] = this.mojado[last];
  }

  update(dt) {
    const P = this.p, V = this.v, Q = this.q, W = this.w, agua = this.agua;
    for (let i = this.count - 1; i >= 0; i--) {
      this.age[i] += dt;
      if (this.age[i] >= this.life[i]) {
        this._kill(i);
        continue;
      }
      if (this.rest[i]) continue;
      const i3 = i * 3, i4 = i * 4;
      const k = 1 / (1 + this.drag[i] * dt);
      V[i3] *= k; V[i3 + 2] *= k;
      V[i3 + 1] = V[i3 + 1] * k - this.gravity * dt;
      P[i3] += V[i3] * dt; P[i3 + 1] += V[i3 + 1] * dt; P[i3 + 2] += V[i3 + 2] * dt;
      if (agua && P[i3 + 1] < agua.cota && agua.hondo(P[i3], P[i3 + 1], P[i3 + 2]) > 0) {
        if (!this.mojado[i]) { this.mojado[i] = 1; this.onAgua?.(P[i3], P[i3 + 2], -V[i3 + 1]); }
        const f = 1 / (1 + 7 * dt);
        V[i3] *= f; V[i3 + 1] = V[i3 + 1] * f + this.gravity * dt * 0.7; V[i3 + 2] *= f;
        W[i3] *= f; W[i3 + 1] *= f; W[i3 + 2] *= f;
      }
      const fy = this.floorY[i] + this.scale[i3 + 1] * 0.5;
      if (P[i3 + 1] < fy && V[i3 + 1] < 0) {
        const sp = -V[i3 + 1];
        P[i3 + 1] = fy;
        V[i3 + 1] = sp * this.bounce[i];
        V[i3] *= 0.55; V[i3 + 2] *= 0.55;
        W[i3] *= 0.6; W[i3 + 1] *= 0.6; W[i3 + 2] *= 0.6;
        if (this.onBounce && sp > 1.2 && !this.mojado[i]) this.onBounce(P[i3], P[i3 + 1], P[i3 + 2], sp);
        if (sp < 0.9) {
          V[i3] = V[i3 + 1] = V[i3 + 2] = 0;
          // tumbado: alinear el eje largo con el suelo (rotación aleatoria en Y)
          this.rest[i] = 1;
        }
      }
      // integrar giro
      const wx = W[i3], wy = W[i3 + 1], wz = W[i3 + 2];
      const wl = Math.hypot(wx, wy, wz);
      if (wl > 1e-4) {
        _w.set(wx / wl, wy / wl, wz / wl);
        _dq.setFromAxisAngle(_w, wl * dt);
        _q.set(Q[i4], Q[i4 + 1], Q[i4 + 2], Q[i4 + 3]).premultiply(_dq).normalize();
        Q[i4] = _q.x; Q[i4 + 1] = _q.y; Q[i4 + 2] = _q.z; Q[i4 + 3] = _q.w;
      }
    }
    const n = this.count;
    this.mesh.count = n;
    if (!n) return;
    const col = this.mesh.instanceColor.array;
    for (let i = 0; i < n; i++) {
      const i3 = i * 3, i4 = i * 4;
      const t = this.age[i] / this.life[i];
      const shrink = t > 0.85 ? Math.max(0, 1 - (t - 0.85) / 0.15) : 1;
      _p.set(P[i3], P[i3 + 1], P[i3 + 2]);
      _q.set(Q[i4], Q[i4 + 1], Q[i4 + 2], Q[i4 + 3]);
      _s.set(this.scale[i3] * shrink, this.scale[i3 + 1] * shrink, this.scale[i3 + 2] * shrink);
      _m.compose(_p, _q, _s);
      this.mesh.setMatrixAt(i, _m);
      col[i3] = this.col[i3]; col[i3 + 1] = this.col[i3 + 1]; col[i3 + 2] = this.col[i3 + 2];
    }
    this.mesh.instanceMatrix.clearUpdateRanges();
    this.mesh.instanceMatrix.addUpdateRange(0, n * 16);
    this.mesh.instanceMatrix.needsUpdate = true;
    this.mesh.instanceColor.clearUpdateRanges();
    this.mesh.instanceColor.addUpdateRange(0, n * 3);
    this.mesh.instanceColor.needsUpdate = true;
  }

  clear() {
    this.count = 0;
    this.mesh.count = 0;
  }

  dispose() {
    this.mesh.removeFromParent();
    this.mesh.geometry.dispose(); // (los casquillos comparten geometría y material: liberar dos veces no hace nada)
    this.mesh.material.dispose();
    this.mesh.dispose?.();
  }
}

// --- Geometrías de trozos -------------------------------------------------------------------------

/** Cascote irregular (unidad ~1 m, se escala por instancia). */
export function rockGeometry() {
  const g = new THREE.IcosahedronGeometry(0.5, 0);
  const pos = g.getAttribute('position');
  const rand = (() => { let s = 7; return () => (s = (s * 16807) % 2147483647) / 2147483647; })();
  // deformar los vértices compartidos de forma coherente
  const map = new Map();
  for (let i = 0; i < pos.count; i++) {
    const key = `${pos.getX(i).toFixed(3)},${pos.getY(i).toFixed(3)},${pos.getZ(i).toFixed(3)}`;
    if (!map.has(key)) map.set(key, 0.7 + rand() * 0.5);
    const k = map.get(key);
    pos.setXYZ(i, pos.getX(i) * k, pos.getY(i) * k * 0.8, pos.getZ(i) * k);
  }
  g.computeVertexNormals();
  return g;
}

/** Astilla de madera (alargada en X). */
export function splinterGeometry() {
  const g = new THREE.BoxGeometry(1, 0.18, 0.28);
  const pos = g.getAttribute('position');
  for (let i = 0; i < pos.count; i++) {
    const x = pos.getX(i);
    const taper = 1 - Math.abs(x) * 1.2;
    pos.setY(i, pos.getY(i) * Math.max(0.15, taper));
    pos.setZ(i, pos.getZ(i) * Math.max(0.15, taper));
  }
  g.computeVertexNormals();
  return g;
}

/** Esquirla de cristal: triángulo fino. */
export function shardGeometry() {
  const g = new THREE.BufferGeometry();
  const v = new Float32Array([
    -0.5, 0, -0.3, 0.5, 0, -0.2, 0.0, 0, 0.55,
    -0.5, 0.04, -0.3, 0.0, 0.04, 0.55, 0.5, 0.04, -0.2,
  ]);
  g.setAttribute('position', new THREE.BufferAttribute(v, 3));
  g.setIndex([0, 1, 2, 3, 4, 5, 0, 3, 5, 0, 5, 1, 1, 5, 4, 1, 4, 2, 2, 4, 3, 2, 3, 0]);
  g.computeVertexNormals();
  return g;
}

/**
 * Casquillo (unidad: eje en +Z, longitud 1, diámetro ~0.22). Colores de vértice: latón,
 * o cuerpo de plástico rojo + base de latón para la escopeta.
 */
export function shellGeometry(kind = 'rifle') {
  const brass = [0.86, 0.62, 0.3], hull = [0.55, 0.06, 0.04], inside = [0.16, 0.11, 0.06], primer = [0.72, 0.68, 0.6];
  // perfil [radio, z, color] del culote a la boca y vuelta por dentro (la vaina sale vacía); un punto repetido marca una arista viva
  const base = (r, k = 1) => [[0, -0.485, primer], [r * 0.36, -0.485, primer], [r * 0.36, -0.485, primer], [r * 0.4, -0.5, brass], [r * 0.4, -0.5, brass],
    [r * 0.94, -0.5, brass], [r, -0.5 + 0.012 * k, brass], [r, -0.5 + 0.05 * k, brass], [r, -0.5 + 0.05 * k, brass]];
  const P = kind === 'shotgun'
    ? [...base(0.55), [0.505, -0.44, brass], [0.505, -0.24, brass], [0.5, -0.225, brass], [0.5, -0.225, brass], [0.485, -0.222, hull], [0.485, -0.222, hull],
      [0.485, 0.47, hull], [0.47, 0.5, hull], [0.41, 0.5, hull], [0.41, 0.5, inside], [0.4, 0.2, inside], [0, 0.1, inside]]
    : kind === 'pistol'
      ? [...base(0.53), [0.44, -0.44, brass], [0.44, -0.4, brass], [0.5, -0.36, brass], [0.5, -0.36, brass], [0.49, 0.49, brass], [0.475, 0.5, brass], [0.44, 0.5, brass],
        [0.44, 0.5, inside], [0.42, 0.1, inside], [0, 0, inside]]
      : [...base(0.53), [0.43, -0.455, brass], [0.43, -0.43, brass], [0.5, -0.4, brass], [0.5, -0.4, brass], [0.475, 0.24, brass], [0.46, 0.265, brass],
        [0.365, 0.345, brass], [0.35, 0.37, brass], [0.35, 0.49, brass], [0.34, 0.5, brass], [0.3, 0.5, brass], [0.3, 0.5, inside], [0.28, 0.25, inside], [0, 0.2, inside]];
  // normales suaves alrededor y a lo largo, salvo en las aristas marcadas
  const n = P.length, seg = [];
  for (let i = 0; i + 1 < n; i++) { const a = P[i], b = P[i + 1], dr = b[0] - a[0], dz = b[1] - a[1], l = Math.hypot(dr, dz); seg.push(l < 1e-6 ? null : [dz / l, -dr / l, l]); }
  const S = 14, pos = [], nor = [], col = [], idx = [];
  for (let i = 0; i < n; i++) {
    const a = seg[i - 1] || null, b = seg[i] || null;
    let nr = (a ? a[0] : 0) + (b ? b[0] : 0), nz = (a ? a[1] : 0) + (b ? b[1] : 0);
    const l = Math.hypot(nr, nz) || 1; nr /= l; nz /= l;
    for (let k = 0; k <= S; k++) {
      const t = (k / S) * Math.PI * 2, c = Math.cos(t), s = Math.sin(t);
      pos.push(P[i][0] * c, P[i][0] * s, P[i][1]); nor.push(nr * c, nr * s, nz); col.push(...P[i][2]);
    }
    if (!seg[i]) continue;
    for (let k = 0; k < S; k++) {
      const p = i * (S + 1) + k, q = p + S + 1;
      if (P[i][0] > 0) idx.push(p, p + 1, q + 1);
      if (P[i + 1][0] > 0) idx.push(p, q + 1, q);
    }
  }
  const g = new THREE.BufferGeometry();
  g.setAttribute('position', new THREE.Float32BufferAttribute(pos, 3));
  g.setAttribute('normal', new THREE.Float32BufferAttribute(nor, 3));
  g.setAttribute('color', new THREE.Float32BufferAttribute(col, 3));
  g.setIndex(idx);
  return g;
}

export function roundedChunkGeometry() {
  return new RoundedBoxGeometry(1, 1, 1, 1, 0.2);
}

export const _tmpColor = _c;
