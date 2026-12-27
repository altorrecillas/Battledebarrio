// Sistema de partículas con pool fijo: quads instanciados orientados a cámara, simulados en CPU
// (sin asignaciones por frame) y dibujados en 1 draw call por modo de mezcla.
// Funciona igual en WebGPU y WebGL2 (InstancedBufferGeometry + atributos por instancia).
//
// Modos (iPar.y):
//  aditivo: 0 brillo radial · 1 chispa estirada por velocidad · 2 fogonazo frontal (atlas flash 0/1)
//           3 llama lateral anclada a un eje (atlas flash 2/3) · 4 bola de fuego (atlas humo + rampa de calor) · 5 anillo
//  alfa:    0 bocanada de humo/polvo iluminada (atlas humo, erosión) · 1 gota/punto suave · 2 estela estirada
// Orientación (iVel.w): > 0 estirada por velocidad (s de exposición) · < 0 anclada al eje iVel.xyz con longitud -w · 0 billboard
import * as THREE from 'three/webgpu';
import { fxOnlyColor } from './fxMRT.js';
import {
  Fn, attribute, uniform, texture, uv, vec2, vec3, vec4, float, cos, sin, mix, smoothstep, max, min,
  length, normalize, dot, cross, select, exp, pow, abs, floor, mod, saturate, cameraWorldMatrix,
  cameraPosition, positionGeometry,
} from 'three/tsl';

// Uniforms de iluminación compartidos por todo el humo (los actualiza FXSystem desde el sol del mundo)
export const fxLighting = {
  lit: uniform(new THREE.Color(1.15, 1.02, 0.86)),
  shadow: uniform(new THREE.Color(0.36, 0.42, 0.5)),
  onda: 1, destello: 1, // brillo de la onda expansiva y de la luz de los disparos; de noche los cambia luces.js
  humo: null, // color de la luz del humo en los mapas de noche (luces.js); null = la del sol
};

function fireRamp(t) {
  // 0 negro -> rojo oscuro -> naranja -> amarillo -> blanco caliente (HDR)
  const c0 = vec3(0.0, 0.0, 0.0);
  const c1 = vec3(0.55, 0.06, 0.01);
  const c2 = vec3(2.4, 0.75, 0.12);
  const c3 = vec3(5.0, 2.9, 0.9);
  const c4 = vec3(9.0, 7.6, 5.2);
  const a = mix(c0, c1, saturate(t.mul(4.0)));
  const b = mix(a, c2, saturate(t.sub(0.25).mul(4.0)));
  const c = mix(b, c3, saturate(t.sub(0.5).mul(4.0)));
  return mix(c, c4, saturate(t.sub(0.75).mul(4.0)));
}

function buildMaterial(additive, textures) {
  const mat = new THREE.MeshBasicNodeMaterial();
  mat.transparent = true;
  mat.depthWrite = false;
  fxOnlyColor(mat);
  mat.depthTest = true;
  mat.side = THREE.DoubleSide;
  mat.blending = additive ? THREE.AdditiveBlending : THREE.NormalBlending;
  mat.fog = false;
  mat.toneMapped = true;

  const iPos = attribute('iPos', 'vec4');
  const iCol = attribute('iCol', 'vec4');
  const iPar = attribute('iPar', 'vec4');
  const iVel = attribute('iVel', 'vec4');

  mat.positionNode = Fn(() => {
    const corner = positionGeometry.xy;
    const center = iPos.xyz;
    const size = iPos.w;
    const right = cameraWorldMatrix[0].xyz;
    const up = cameraWorldMatrix[1].xyz;
    // billboard rotado
    const c = cos(iPar.x);
    const s = sin(iPar.x);
    const rx = corner.x.mul(c).sub(corner.y.mul(s));
    const ry = corner.x.mul(s).add(corner.y.mul(c));
    const offBill = right.mul(rx).add(up.mul(ry)).mul(size);
    // estirado por velocidad (proyectada en el plano de cámara)
    const vel = iVel.xyz;
    const vr = dot(vel, right);
    const vu = dot(vel, up);
    const vlen = max(length(vec2(vr, vu)), 0.0001);
    const dx = vr.div(vlen);
    const dy = vu.div(vlen);
    const axisW = right.mul(dx).add(up.mul(dy));
    const perpW = right.mul(dy.negate()).add(up.mul(dx));
    const len = size.add(vlen.mul(max(iVel.w, 0.0)));
    const offStr = axisW.mul(corner.x.mul(len)).add(perpW.mul(corner.y.mul(size)));
    // anclado a un eje (llamas laterales): u = 0 en el ancla
    const ax = normalize(vel.add(vec3(0.0, 0.00001, 0.0)));
    const viewDir = normalize(center.sub(cameraPosition));
    const side = normalize(cross(ax, viewDir).add(vec3(0.00001, 0.0, 0.0)));
    const offAx = ax.mul(corner.x.add(0.5).mul(iVel.w.negate())).add(side.mul(corner.y.mul(size)));
    const off = select(iVel.w.greaterThan(0.0), offStr, select(iVel.w.lessThan(0.0), offAx, offBill));
    return center.add(off);
  })();

  const vUv = uv();
  const p = vUv.mul(2.0).sub(1.0);
  const r = length(p);
  const mode = iPar.y;
  const frame = iPar.z;
  const ero = iPar.w;
  const cell = vec2(mod(frame, 2.0), floor(frame.div(2.0)));
  const auv = vUv.mul(0.96).add(0.02).add(cell).mul(0.5);
  const smoke = texture(textures.smoke, auv);

  if (additive) {
    const flash = texture(textures.flash, auv);
    const glow = saturate(exp(r.mul(r).mul(-5.0)).sub(0.007));
    const spark = saturate(float(1.0).sub(p.y.mul(p.y))).mul(saturate(float(1.0).sub(p.x.mul(p.x)))).mul(mix(0.35, 1.0, p.x.mul(0.5).add(0.5)));
    const fl = flash.r;
    const flashCol = mix(vec3(1.0, 0.42, 0.1), vec3(1.0, 0.92, 0.75), fl.mul(fl));
    const dens = smoke.r;
    const fireA = smoothstep(ero.mul(0.85), ero.mul(0.85).add(0.22), dens);
    const heat = saturate(dens.mul(1.35).sub(ero.mul(0.95)));
    const ring = exp(r.sub(0.78).div(0.09).pow(2.0).negate()).mul(r.lessThan(1.0).select(1.0, 0.0));

    const intensity = select(mode.lessThan(0.5), glow,
      select(mode.lessThan(1.5), spark,
        select(mode.lessThan(3.5), fl,
          select(mode.lessThan(4.5), fireA, ring))));
    const tint = select(mode.lessThan(1.5), vec3(1.0),
      select(mode.lessThan(3.5), flashCol,
        select(mode.lessThan(4.5), fireRamp(heat), vec3(1.0))));
    mat.colorNode = vec4(iCol.rgb.mul(tint), 1.0);
    mat.opacityNode = saturate(intensity.mul(iCol.a));
  } else {
    const dens = smoke.r;
    // borde radial suave: sin él, el contorno del atlas se leía como una 'piedra' opaca
    const radial = float(1.0).sub(smoothstep(0.42, 1.0, r));
    const puffA = smoothstep(ero, ero.add(0.66), dens).mul(dens.mul(0.55).add(0.38)).mul(radial);
    const lightT = smoke.g;
    const puffCol = iCol.rgb.mul(mix(fxLighting.shadow, fxLighting.lit, lightT)).mul(smoke.b.mul(0.3).add(0.85));
    const dot1 = pow(saturate(float(1.0).sub(r.mul(r))), 1.5);
    const streak = saturate(float(1.0).sub(p.y.mul(p.y))).mul(saturate(float(1.0).sub(abs(p.x))));
    const dotCol = iCol.rgb.mul(mix(fxLighting.shadow, fxLighting.lit, 0.75));
    const a = select(mode.lessThan(0.5), puffA, select(mode.lessThan(1.5), dot1, streak));
    const col = select(mode.lessThan(0.5), puffCol, dotCol);
    mat.colorNode = vec4(col, 1.0);
    mat.opacityNode = saturate(a.mul(iCol.a));
  }
  return mat;
}

/**
 * Plantilla de emisión reutilizable. Rellena los campos y llama a renderer.emit(tpl).
 * Ninguna emisión asigna memoria.
 */
export function particleTemplate(o = {}) {
  return Object.assign({
    x: 0, y: 0, z: 0, vx: 0, vy: 0, vz: 0,
    life: 1, size0: 0.1, size1: 0.2, sizePow: 1,
    r: 1, g: 1, b: 1, r1: -1, g1: -1, b1: -1, alpha: 1, fadeIn: 0.05, fadePow: 1,
    mode: 0, frame: 0, rot: 0, rotVel: 0, gravity: 0, drag: 0,
    stretch: 0, axisLen: 0, ero0: 0, ero1: 0, eroPow: 1, floorY: -1e9, bounce: 0.3,
  }, o);
}

export class ParticleRenderer {
  /**
   * @param {object} opts
   * @param {number} opts.capacity
   * @param {boolean} opts.additive
   * @param {object} opts.textures  { smoke, flash }
   * @param {boolean} [opts.sort] ordenar de atrás a delante (humo)
   */
  constructor({ capacity = 1024, additive = true, textures, sort = false, name = 'particles', renderOrder = 10 }) {
    this.capacity = capacity;
    this.additive = additive;
    this.sort = sort;
    this.count = 0;

    // --- datos de simulación (SoA) ---
    const F = (n = 1) => new Float32Array(capacity * n);
    this.p = F(3); this.v = F(3);
    this.age = F(); this.life = F();
    this.s0 = F(); this.s1 = F(); this.sp = F();
    this.c0 = F(3); this.c1 = F(3); this.al = F(); this.fi = F(); this.fp = F();
    this.mode = F(); this.frame = F(); this.rot = F(); this.rv = F();
    this.grav = F(); this.drag = F(); this.str = F(); this.axl = F();
    this.e0 = F(); this.e1 = F(); this.ep = F(); this.floorY = F(); this.bounce = F();
    this.axis = F(3);

    // --- geometría instanciada ---
    const geo = new THREE.InstancedBufferGeometry();
    geo.setAttribute('position', new THREE.BufferAttribute(new Float32Array([-0.5, -0.5, 0, 0.5, -0.5, 0, 0.5, 0.5, 0, -0.5, 0.5, 0]), 3));
    geo.setAttribute('uv', new THREE.BufferAttribute(new Float32Array([0, 0, 1, 0, 1, 1, 0, 1]), 2));
    geo.setIndex([0, 1, 2, 0, 2, 3]);
    const mk = () => {
      const a = new THREE.InstancedBufferAttribute(new Float32Array(capacity * 4), 4);
      a.setUsage(THREE.DynamicDrawUsage);
      return a;
    };
    this.aPos = mk(); this.aCol = mk(); this.aPar = mk(); this.aVel = mk();
    geo.setAttribute('iPos', this.aPos);
    geo.setAttribute('iCol', this.aCol);
    geo.setAttribute('iPar', this.aPar);
    geo.setAttribute('iVel', this.aVel);
    geo.instanceCount = 0;
    geo.boundingSphere = new THREE.Sphere(new THREE.Vector3(), 1e6);
    this.geometry = geo;

    this.material = buildMaterial(additive, textures);
    this.mesh = new THREE.Mesh(geo, this.material);
    this.mesh.name = name;
    this.mesh.frustumCulled = false;
    this.mesh.renderOrder = renderOrder;
    this.mesh.castShadow = false;
    this.mesh.receiveShadow = false;
    this.mesh.matrixAutoUpdate = false;

    if (sort) {
      this._keys = new Uint32Array(capacity);
      this._tmpPos = new Float32Array(capacity * 4);
      this._tmpCol = new Float32Array(capacity * 4);
      this._tmpPar = new Float32Array(capacity * 4);
      this._tmpVel = new Float32Array(capacity * 4);
    }
    this._camPos = new THREE.Vector3();
    this._camDir = new THREE.Vector3();
  }

  /** Emite una partícula a partir de una plantilla. Devuelve false si el pool está lleno. */
  emit(t) {
    if (this.count >= this.capacity) return false;
    const i = this.count++;
    const i3 = i * 3;
    this.p[i3] = t.x; this.p[i3 + 1] = t.y; this.p[i3 + 2] = t.z;
    this.v[i3] = t.vx; this.v[i3 + 1] = t.vy; this.v[i3 + 2] = t.vz;
    this.age[i] = 0;
    this.life[i] = Math.max(0.001, t.life);
    this.s0[i] = t.size0; this.s1[i] = t.size1; this.sp[i] = t.sizePow;
    this.c0[i3] = t.r; this.c0[i3 + 1] = t.g; this.c0[i3 + 2] = t.b;
    if (t.r1 < 0) {
      this.c1[i3] = t.r; this.c1[i3 + 1] = t.g; this.c1[i3 + 2] = t.b;
    } else {
      this.c1[i3] = t.r1; this.c1[i3 + 1] = t.g1; this.c1[i3 + 2] = t.b1;
    }
    this.al[i] = t.alpha; this.fi[i] = t.fadeIn; this.fp[i] = t.fadePow;
    this.mode[i] = t.mode; this.frame[i] = t.frame;
    this.rot[i] = t.rot; this.rv[i] = t.rotVel;
    this.grav[i] = t.gravity; this.drag[i] = t.drag;
    this.str[i] = t.stretch; this.axl[i] = t.axisLen;
    this.e0[i] = t.ero0; this.e1[i] = t.ero1; this.ep[i] = t.eroPow;
    this.floorY[i] = t.floorY; this.bounce[i] = t.bounce;
    if (t.axisLen > 0) {
      // en modo eje, la "velocidad" del atributo es el eje: lo guardamos aparte
      this.axis[i3] = t.ax ?? 0; this.axis[i3 + 1] = t.ay ?? 0; this.axis[i3 + 2] = t.az ?? -1;
    }
    return true;
  }

  _kill(i) {
    const last = --this.count;
    if (i === last) return;
    const copy3 = (arr) => {
      arr[i * 3] = arr[last * 3]; arr[i * 3 + 1] = arr[last * 3 + 1]; arr[i * 3 + 2] = arr[last * 3 + 2];
    };
    copy3(this.p); copy3(this.v); copy3(this.c0); copy3(this.c1); copy3(this.axis);
    this.age[i] = this.age[last]; this.life[i] = this.life[last];
    this.s0[i] = this.s0[last]; this.s1[i] = this.s1[last]; this.sp[i] = this.sp[last];
    this.al[i] = this.al[last]; this.fi[i] = this.fi[last]; this.fp[i] = this.fp[last];
    this.mode[i] = this.mode[last]; this.frame[i] = this.frame[last];
    this.rot[i] = this.rot[last]; this.rv[i] = this.rv[last];
    this.grav[i] = this.grav[last]; this.drag[i] = this.drag[last];
    this.str[i] = this.str[last]; this.axl[i] = this.axl[last];
    this.e0[i] = this.e0[last]; this.e1[i] = this.e1[last]; this.ep[i] = this.ep[last];
    this.floorY[i] = this.floorY[last]; this.bounce[i] = this.bounce[last];
  }

  clear() {
    this.count = 0;
    this.geometry.instanceCount = 0;
  }

  update(dt, camera) {
    const P = this.p, V = this.v;
    // simular (recorrido inverso para poder borrar con swap)
    for (let i = this.count - 1; i >= 0; i--) {
      const a = (this.age[i] += dt);
      if (a >= this.life[i]) {
        this._kill(i);
        continue;
      }
      const i3 = i * 3;
      const dr = this.drag[i];
      if (dr > 0) {
        const k = 1 / (1 + dr * dt);
        V[i3] *= k; V[i3 + 1] *= k; V[i3 + 2] *= k;
      }
      V[i3 + 1] -= this.grav[i] * dt;
      P[i3] += V[i3] * dt;
      P[i3 + 1] += V[i3 + 1] * dt;
      P[i3 + 2] += V[i3 + 2] * dt;
      if (P[i3 + 1] < this.floorY[i] && V[i3 + 1] < 0) {
        P[i3 + 1] = this.floorY[i];
        V[i3 + 1] = -V[i3 + 1] * this.bounce[i];
        V[i3] *= 0.55; V[i3 + 2] *= 0.55;
      }
      this.rot[i] += this.rv[i] * dt;
    }

    const n = this.count;
    this.geometry.instanceCount = n;
    if (n === 0) return;

    let order = null;
    if (this.sort && n > 1 && camera) {
      camera.getWorldPosition(this._camPos);
      camera.getWorldDirection(this._camDir);
      const cx = this._camPos.x, cy = this._camPos.y, cz = this._camPos.z;
      const fx = this._camDir.x, fy = this._camDir.y, fz = this._camDir.z;
      const keys = this._keys;
      for (let i = 0; i < n; i++) {
        const d = (P[i * 3] - cx) * fx + (P[i * 3 + 1] - cy) * fy + (P[i * 3 + 2] - cz) * fz;
        // lejos primero: clave mayor = más cerca -> invertimos
        const q = Math.max(0, Math.min(1048575, Math.floor((1 - Math.min(1, Math.max(0, d / 400))) * 1048575)));
        keys[i] = (q << 11) | i; // 20 bits profundidad + 11 bits índice (capacidad <= 2048)
      }
      order = keys.subarray(0, n);
      order.sort();
    }

    const pos = this.aPos.array, col = this.aCol.array, par = this.aPar.array, vel = this.aVel.array;
    for (let k = 0; k < n; k++) {
      const i = order ? order[k] & 2047 : k;
      const i3 = i * 3;
      const o = k * 4;
      const t = this.age[i] / this.life[i];
      const sz = this.s0[i] + (this.s1[i] - this.s0[i]) * (1 - Math.pow(1 - t, this.sp[i]));
      pos[o] = P[i3]; pos[o + 1] = P[i3 + 1]; pos[o + 2] = P[i3 + 2]; pos[o + 3] = sz;
      const fin = this.fi[i] > 0 ? Math.min(1, t / this.fi[i]) : 1;
      const fout = Math.pow(1 - t, this.fp[i]);
      col[o] = this.c0[i3] + (this.c1[i3] - this.c0[i3]) * t;
      col[o + 1] = this.c0[i3 + 1] + (this.c1[i3 + 1] - this.c0[i3 + 1]) * t;
      col[o + 2] = this.c0[i3 + 2] + (this.c1[i3 + 2] - this.c0[i3 + 2]) * t;
      col[o + 3] = this.al[i] * fin * fout;
      par[o] = this.rot[i]; par[o + 1] = this.mode[i]; par[o + 2] = this.frame[i];
      par[o + 3] = this.e0[i] + (this.e1[i] - this.e0[i]) * Math.pow(t, this.ep[i]);
      if (this.axl[i] > 0) {
        vel[o] = this.axis[i3]; vel[o + 1] = this.axis[i3 + 1]; vel[o + 2] = this.axis[i3 + 2];
        vel[o + 3] = -this.axl[i] * (sz / Math.max(1e-4, this.s0[i]));
      } else {
        vel[o] = V[i3]; vel[o + 1] = V[i3 + 1]; vel[o + 2] = V[i3 + 2]; vel[o + 3] = this.str[i];
      }
    }
    const cnt = n * 4;
    const attrs = this._attrs || (this._attrs = [this.aPos, this.aCol, this.aPar, this.aVel]);
    for (let j = 0; j < 4; j++) {
      const a = attrs[j];
      a.clearUpdateRanges();
      a.addUpdateRange(0, cnt);
      a.needsUpdate = true;
    }
  }

  dispose() {
    this.mesh.removeFromParent();
    this.geometry.dispose();
    this.material.dispose();
  }
}
