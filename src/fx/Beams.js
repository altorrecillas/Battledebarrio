// Trazadoras y estelas: segmentos orientados a cámara con ancho mínimo en píxeles.
// Un único draw call aditivo. La simulación (cabeza/cola que avanzan) es en CPU y sin asignaciones.
import * as THREE from 'three/webgpu';
import { fxOnlyColor } from './fxMRT.js';
import {
  Fn, attribute, uniform, uv, vec3, vec4, float, mix, normalize, cross, length, max, min, pow, abs, saturate,
  cameraPosition, positionGeometry,
} from 'three/tsl';

export class BeamRenderer {
  constructor({ capacity = 128, name = 'tracers' } = {}) {
    this.capacity = capacity;
    this.count = 0;
    // pixelWorld = 2*tan(fov/2)/alturaPantallaPx (lo actualiza FXSystem cada frame)
    this.uPixelWorld = uniform(0.0015);
    // ancho máximo en píxeles: una trazadora que pasa junto a la cámara sigue siendo un hilo, no un palo
    this.uMaxPx = uniform(3.2);

    // Simulación
    const F = (n = 1) => new Float32Array(capacity * n);
    this.o = F(3); this.d = F(3); // origen y dirección
    this.total = F(); this.speed = F(); this.len = F(); this.age = F(); this.life = F();
    this.width = F(); this.inten = F(); this.col = F(3); this.style = F(); this.minPx = F();

    const geo = new THREE.InstancedBufferGeometry();
    // x: 0 cola, 1 cabeza · y: -1..1 a lo ancho
    geo.setAttribute('position', new THREE.BufferAttribute(new Float32Array([0, -1, 0, 1, -1, 0, 1, 1, 0, 0, 1, 0]), 3));
    geo.setAttribute('uv', new THREE.BufferAttribute(new Float32Array([0, 0, 1, 0, 1, 1, 0, 1]), 2));
    geo.setIndex([0, 1, 2, 0, 2, 3]);
    const mk = () => {
      const a = new THREE.InstancedBufferAttribute(new Float32Array(capacity * 4), 4);
      a.setUsage(THREE.DynamicDrawUsage);
      return a;
    };
    this.aA = mk(); this.aB = mk(); this.aC = mk();
    geo.setAttribute('bTail', this.aA);
    geo.setAttribute('bHead', this.aB);
    geo.setAttribute('bCol', this.aC);
    geo.instanceCount = 0;
    geo.boundingSphere = new THREE.Sphere(new THREE.Vector3(), 1e6);
    this.geometry = geo;

    const mat = new THREE.MeshBasicNodeMaterial();
    mat.transparent = true;
    mat.depthWrite = false;
    fxOnlyColor(mat);
    mat.blending = THREE.AdditiveBlending;
    mat.side = THREE.DoubleSide;
    mat.fog = false;

    const tail = attribute('bTail', 'vec4');
    const head = attribute('bHead', 'vec4');
    const bcol = attribute('bCol', 'vec4');
    const pixelWorld = this.uPixelWorld;

    mat.positionNode = Fn(() => {
      const along = positionGeometry.x;
      const across = positionGeometry.y;
      const P = mix(tail.xyz, head.xyz, along);
      const dir = normalize(head.xyz.sub(tail.xyz).add(vec3(0.0, 0.000001, 0.0)));
      const toCam = cameraPosition.sub(P);
      const dist = length(toCam);
      const side = normalize(cross(dir, toCam.div(max(dist, 0.0001))).add(vec3(0.000001, 0.0, 0.0)));
      // ancho mínimo en píxeles (bCol.w = px mínimos) para que se vean a distancia
      const pxW = pixelWorld.mul(dist);
      const w = min(max(tail.w, pxW.mul(bcol.w)), pxW.mul(this.uMaxPx));
      return P.add(side.mul(across.mul(w).mul(0.5)));
    })();

    const vUv = uv();
    const y = vUv.y.mul(2.0).sub(1.0);
    const core = pow(saturate(float(1.0).sub(abs(y))), 1.6);
    const along = pow(vUv.x, 1.4);
    const a = core.mul(mix(0.06, 1.0, along)).mul(head.w);
    mat.colorNode = vec4(bcol.rgb.mul(mix(vec3(1.0), vec3(1.6, 1.5, 1.4), core.mul(core))), 1.0);
    mat.opacityNode = saturate(a);
    this.material = mat;

    this.mesh = new THREE.Mesh(geo, mat);
    this.mesh.name = name;
    this.mesh.frustumCulled = false;
    this.mesh.renderOrder = 12;
    this.mesh.matrixAutoUpdate = false;
  }

  /**
   * Trazadora móvil (style 0) o estela fija que se desvanece (style 1).
   * @param from Vector3 origen  @param to Vector3 destino
   */
  spawn(from, to, { speed = 600, length = 9, width = 0.022, intensity = 1, r = 6, g = 3.4, b = 1.4, style = 0, life = 0.6, minPx = 1.6 } = {}) {
    if (this.count >= this.capacity) this._kill(0);
    const i = this.count++;
    const dx = to.x - from.x, dy = to.y - from.y, dz = to.z - from.z;
    const dist = Math.hypot(dx, dy, dz) || 0.001;
    this.o[i * 3] = from.x; this.o[i * 3 + 1] = from.y; this.o[i * 3 + 2] = from.z;
    this.d[i * 3] = dx / dist; this.d[i * 3 + 1] = dy / dist; this.d[i * 3 + 2] = dz / dist;
    this.total[i] = dist;
    this.speed[i] = speed;
    this.len[i] = length;
    this.age[i] = style === 0 ? 0.004 + Math.random() * 0.006 : 0; // la cabeza ya sale algo adelantada
    this.life[i] = style === 0 ? (dist + length) / speed + 0.02 : life;
    this.width[i] = width;
    this.inten[i] = intensity;
    this.col[i * 3] = r; this.col[i * 3 + 1] = g; this.col[i * 3 + 2] = b;
    this.style[i] = style;
    this.minPx[i] = minPx;
  }

  _kill(i) {
    const last = --this.count;
    if (i === last) return;
    for (let k = 0; k < 3; k++) {
      this.o[i * 3 + k] = this.o[last * 3 + k];
      this.d[i * 3 + k] = this.d[last * 3 + k];
      this.col[i * 3 + k] = this.col[last * 3 + k];
    }
    this.total[i] = this.total[last]; this.speed[i] = this.speed[last]; this.len[i] = this.len[last];
    this.age[i] = this.age[last]; this.life[i] = this.life[last]; this.width[i] = this.width[last];
    this.inten[i] = this.inten[last]; this.style[i] = this.style[last]; this.minPx[i] = this.minPx[last];
  }

  update(dt) {
    for (let i = this.count - 1; i >= 0; i--) {
      this.age[i] += dt;
      if (this.age[i] >= this.life[i]) this._kill(i);
    }
    const n = this.count;
    this.geometry.instanceCount = n;
    if (!n) return;
    const A = this.aA.array, B = this.aB.array, C = this.aC.array;
    for (let i = 0; i < n; i++) {
      const o = i * 4, i3 = i * 3;
      let h, t, alpha;
      if (this.style[i] === 0) {
        h = Math.min(this.total[i], this.speed[i] * this.age[i]);
        t = Math.max(0, Math.min(this.total[i], this.speed[i] * this.age[i] - this.len[i]));
        alpha = this.inten[i];
        if (h - t < 0.05) alpha = 0;
      } else {
        h = this.total[i];
        t = 0;
        const k = this.age[i] / this.life[i];
        alpha = this.inten[i] * (1 - k) * (1 - k);
      }
      const ox = this.o[i3], oy = this.o[i3 + 1], oz = this.o[i3 + 2];
      const dx = this.d[i3], dy = this.d[i3 + 1], dz = this.d[i3 + 2];
      A[o] = ox + dx * t; A[o + 1] = oy + dy * t; A[o + 2] = oz + dz * t; A[o + 3] = this.width[i];
      B[o] = ox + dx * h; B[o + 1] = oy + dy * h; B[o + 2] = oz + dz * h; B[o + 3] = alpha;
      C[o] = this.col[i3]; C[o + 1] = this.col[i3 + 1]; C[o + 2] = this.col[i3 + 2]; C[o + 3] = this.minPx[i];
    }
    for (const a of [this.aA, this.aB, this.aC]) {
      a.clearUpdateRanges();
      a.addUpdateRange(0, n * 4);
      a.needsUpdate = true;
    }
  }

  clear() {
    this.count = 0;
    this.geometry.instanceCount = 0;
  }

  dispose() {
    this.mesh.removeFromParent();
    this.geometry.dispose();
    this.material.dispose();
  }
}
