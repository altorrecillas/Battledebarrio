// Decals de impacto (agujeros de bala, quemaduras): quads proyectados instanciados en un buffer
// circular. Un draw call, material PBR iluminado (recibe sombras), atlas de color + normales.
import * as THREE from 'three/webgpu';
import { fxOnlyColor } from './fxMRT.js';
import { attribute, texture, uv, vec4, float, normalMap, saturate } from 'three/tsl';

const _q = new THREE.Quaternion();
const _q2 = new THREE.Quaternion();
const _m = new THREE.Matrix4();
const _p = new THREE.Vector3();
const _s = new THREE.Vector3();
const _z = new THREE.Vector3(0, 0, 1);
const _n = new THREE.Vector3();

export class DecalSystem {
  constructor({ textures, capacity = 160, lifetime = 50 }) {
    this.capacity = capacity;
    this.lifetime = lifetime;
    this.rects = textures.decalRects;
    this.next = 0;
    this.used = 0;
    this.birth = new Float32Array(capacity).fill(-1e9);
    this.baseAlpha = new Float32Array(capacity);
    this.time = 0;
    this._fadeTimer = 0;

    const geo = new THREE.PlaneGeometry(1, 1);
    geo.computeTangents();
    this.aRect = new THREE.InstancedBufferAttribute(new Float32Array(capacity * 4), 4);
    this.aCol = new THREE.InstancedBufferAttribute(new Float32Array(capacity * 4), 4);
    this.aRect.setUsage(THREE.DynamicDrawUsage);
    this.aCol.setUsage(THREE.DynamicDrawUsage);
    geo.setAttribute('dRect', this.aRect);
    geo.setAttribute('dCol', this.aCol);

    const mat = new THREE.MeshStandardNodeMaterial();
    mat.transparent = true;
    mat.depthWrite = false;
    fxOnlyColor(mat);
    mat.polygonOffset = true;
    mat.polygonOffsetFactor = -2;
    mat.polygonOffsetUnits = -4;
    const rect = attribute('dRect', 'vec4');
    const dcol = attribute('dCol', 'vec4');
    const auv = uv().mul(rect.zw).add(rect.xy);
    const tex = texture(textures.decal, auv);
    mat.colorNode = vec4(tex.rgb.mul(dcol.rgb), 1.0);
    mat.opacityNode = saturate(tex.a.mul(dcol.a));
    mat.normalNode = normalMap(texture(textures.decalNormal, auv), float(1.2));
    mat.roughnessNode = float(0.86);
    mat.metalnessNode = float(0.0);
    this.material = mat;

    const mesh = new THREE.InstancedMesh(geo, mat, capacity);
    mesh.name = 'decals';
    mesh.count = 0;
    mesh.frustumCulled = false;
    mesh.receiveShadow = true;
    mesh.castShadow = false;
    mesh.renderOrder = 2;
    mesh.instanceMatrix.setUsage(THREE.DynamicDrawUsage);
    // matrices a cero hasta que se usen
    _m.makeScale(0, 0, 0);
    for (let i = 0; i < capacity; i++) mesh.setMatrixAt(i, _m);
    this.mesh = mesh;
    this.geometry = geo;
  }

  /**
   * @param {THREE.Vector3} point
   * @param {THREE.Vector3} normal  (normalizada)
   * @param {string} kind  clave de decalRects (concrete0..2, metal0/1, wood0/1, glass0/1, dirt, fabric, dent, scorch)
   * @param {number} size  metros
   */
  add(point, normal, kind, size, r = 1, g = 1, b = 1, alpha = 1, rotation = Math.random() * Math.PI * 2, stretch = 1) {
    const rect = this.rects[kind] || this.rects.concrete0;
    const i = this.next;
    this.next = (this.next + 1) % this.capacity;
    if (this.used < this.capacity) this.used++;

    _n.copy(normal).normalize();
    _q.setFromUnitVectors(_z, _n);
    _q2.setFromAxisAngle(_z, rotation);
    _q.multiply(_q2);
    _p.copy(point).addScaledVector(_n, 0.0025 + Math.random() * 0.0015);
    _s.set(size * stretch, size, 1);
    _m.compose(_p, _q, _s);
    this.mesh.setMatrixAt(i, _m);
    this.mesh.instanceMatrix.needsUpdate = true;
    this.mesh.instanceMatrix.clearUpdateRanges();

    const R = this.aRect.array, C = this.aCol.array;
    R[i * 4] = rect[0]; R[i * 4 + 1] = rect[1]; R[i * 4 + 2] = rect[2]; R[i * 4 + 3] = rect[3];
    C[i * 4] = r; C[i * 4 + 1] = g; C[i * 4 + 2] = b; C[i * 4 + 3] = alpha;
    this.aRect.needsUpdate = true;
    this.aCol.needsUpdate = true;
    this.birth[i] = this.time;
    this.baseAlpha[i] = alpha;
    this.mesh.count = this.used;
  }

  update(dt) {
    this.time += dt;
    this._fadeTimer += dt;
    if (this._fadeTimer < 0.2) return;
    this._fadeTimer = 0;
    const C = this.aCol.array;
    const fadeStart = this.lifetime - 4;
    let dirty = false;
    for (let i = 0; i < this.used; i++) {
      const age = this.time - this.birth[i];
      if (age > fadeStart) {
        const a = this.baseAlpha[i] * Math.max(0, 1 - (age - fadeStart) / 4);
        if (C[i * 4 + 3] !== a) {
          C[i * 4 + 3] = a;
          dirty = true;
        }
      }
    }
    if (dirty) this.aCol.needsUpdate = true;
  }

  clear() {
    this.used = 0;
    this.next = 0;
    this.mesh.count = 0;
  }

  dispose() {
    this.mesh.removeFromParent();
    this.geometry.dispose();
    this.material.dispose();
  }
}
