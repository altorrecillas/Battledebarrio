// Fogonazo del arma en 1ª persona: vive colgado del nodo "Muzzle" del viewmodel (escena vmScene).
// Estrella frontal orientada a cámara + dos llamas laterales cruzadas a lo largo del cañón + halo,
// todo aditivo y en HDR para que el bloom lo recoja. Incluye una luz puntual que ilumina arma y brazos.
import * as THREE from 'three/webgpu';
import { uniform, texture, uv, vec2, vec3, vec4, mix, mod, floor, length, exp, saturate } from 'three/tsl';

const _q = new THREE.Quaternion();
const _q2 = new THREE.Quaternion();
const _z = new THREE.Vector3(0, 0, 1);

export const MUZZLE_PRESETS = {
  rifle: { front: 0.3, side: 0.44, sideW: 0.15, glow: 0.78, color: [7.0, 3.7, 1.45], dur: 0.055, light: 3.0 },
  smg: { front: 0.23, side: 0.33, sideW: 0.115, glow: 0.58, color: [6.4, 3.4, 1.4], dur: 0.045, light: 2.2 },
  pistol: { front: 0.21, side: 0.25, sideW: 0.1, glow: 0.52, color: [6.2, 3.3, 1.35], dur: 0.05, light: 2.2 },
  shotgun: { front: 0.5, side: 0.62, sideW: 0.25, glow: 1.15, color: [8.0, 4.0, 1.5], dur: 0.075, light: 4.6 },
  sniper: { front: 0.48, side: 0.7, sideW: 0.22, glow: 1.15, color: [8.5, 4.4, 1.7], dur: 0.07, light: 4.8 },
};

function flashMaterial(tex, { glow = false } = {}) {
  const mat = new THREE.MeshBasicNodeMaterial();
  mat.transparent = true;
  mat.depthWrite = false;
  mat.depthTest = true;
  // Suma luz sin tapar lo de detrás. Con el aditivo normal también se suma el alfa, y como hay cuatro llamas una sobre otra pasaba de 1:
  // al componer el arma se restaba el fondo y, sobre suelo al sol, el final del fogonazo salía en negativo (azul con borde rojo).
  mat.blending = THREE.CustomBlending;
  mat.blendSrc = THREE.SrcAlphaFactor;
  mat.blendDst = THREE.OneFactor;
  mat.blendSrcAlpha = THREE.ZeroFactor;
  mat.blendDstAlpha = THREE.OneFactor;
  mat.side = THREE.DoubleSide;
  mat.fog = false;
  const uFrame = uniform(0);
  const uInt = uniform(0);
  const uCol = uniform(new THREE.Color(6, 3.3, 1.35));
  if (glow) {
    const p = uv().mul(2).sub(1);
    const r = length(p);
    const g = saturate(exp(r.mul(r).mul(-6.0)).sub(0.0025));
    mat.colorNode = vec4(vec3(uCol).mul(0.25).mul(uInt), 1.0);
    mat.opacityNode = g;
  } else {
    const cell = vec2(mod(uFrame, 2.0), floor(uFrame.div(2.0)));
    const auv = uv().mul(0.96).add(0.02).add(cell).mul(0.5);
    const f = texture(tex, auv).r;
    const tint = mix(vec3(1.0, 0.4, 0.09), vec3(1.0, 0.93, 0.78), f.mul(f));
    mat.colorNode = vec4(tint.mul(vec3(uCol)).mul(uInt), 1.0);
    mat.opacityNode = saturate(f);
  }
  mat.userData.u = { frame: uFrame, intensity: uInt, color: uCol };
  return mat;
}

export class MuzzleFlashVM {
  constructor({ textures, withLight = true }) {
    this.group = new THREE.Group();
    this.group.name = 'muzzleFlashVM';
    const quad = new THREE.PlaneGeometry(1, 1);
    // llama lateral: plano YZ, u a lo largo de -Z (0 en la boca)
    const side = new THREE.BufferGeometry();
    side.setAttribute('position', new THREE.BufferAttribute(new Float32Array([0, -0.5, 0, 0, -0.5, -1, 0, 0.5, -1, 0, 0.5, 0]), 3));
    side.setAttribute('uv', new THREE.BufferAttribute(new Float32Array([0, 0, 1, 0, 1, 1, 0, 1]), 2));
    side.setIndex([0, 1, 2, 0, 2, 3]);

    this.matFront = flashMaterial(textures.flash);
    this.matSide = flashMaterial(textures.flash);
    this.matGlow = flashMaterial(textures.flash, { glow: true });

    this.front = new THREE.Mesh(quad, this.matFront);
    this.glow = new THREE.Mesh(quad, this.matGlow);
    this.sideA = new THREE.Mesh(side, this.matSide);
    this.sideB = new THREE.Mesh(side, this.matSide);
    this.sideRoot = new THREE.Group();
    this.sideRoot.add(this.sideA, this.sideB);
    this.sideB.rotation.z = Math.PI / 2;
    for (const m of [this.front, this.glow, this.sideA, this.sideB]) {
      m.frustumCulled = false;
      m.renderOrder = 20;
      m.castShadow = false;
      m.receiveShadow = false;
    }
    this.front.renderOrder = 21;
    this.group.add(this.glow, this.sideRoot, this.front);
    this.group.visible = false;

    // La luz vive siempre en la escena del viewmodel (colgada de un padre estable) para no cambiar
    // el número de luces al cambiar de arma; se recoloca en la boca del cañón en cada disparo.
    this.light = null;
    if (withLight) {
      this.light = new THREE.PointLight(0xffb070, 0, 3.0, 2);
      this.light.name = 'vmMuzzleLight';
      this.light.castShadow = false;
    }
    this.t = 1;
    this.dur = 0.05;
    this.preset = MUZZLE_PRESETS.rifle;
    this.scale = 1;
  }

  /** Engancha el fogonazo al nodo de la boca del cañón (y la luz al viewmodel). */
  attach(muzzleNode) {
    muzzleNode.add(this.group);
    this.muzzle = muzzleNode;
  }

  /** Cuelga la luz de un padre estable dentro de vmScene (una sola vez). */
  setLightParent(parent) {
    if (this.light && this.light.parent !== parent) parent.add(this.light);
  }

  detach() {
    this.group.removeFromParent();
    this.muzzle = null;
  }

  _placeLight() {
    const l = this.light;
    if (!l || !l.parent || !this.muzzle) return;
    this.muzzle.getWorldPosition(l.position);
    l.parent.worldToLocal(l.position);
    l.position.z += 0.05;
  }

  fire(presetName = 'rifle', scale = 1) {
    const p = MUZZLE_PRESETS[presetName] || MUZZLE_PRESETS.rifle;
    this.preset = p;
    this.t = 0;
    this.dur = p.dur * (0.85 + Math.random() * 0.3);
    this.scale = scale * (0.85 + Math.random() * 0.35);
    const s = this.scale;
    this.matFront.userData.u.frame.value = Math.random() < 0.5 ? 0 : 1;
    this.matSide.userData.u.frame.value = Math.random() < 0.5 ? 2 : 3;
    this.matFront.userData.u.color.value.setRGB(p.color[0], p.color[1], p.color[2]);
    this.matSide.userData.u.color.value.setRGB(p.color[0], p.color[1], p.color[2]);
    this.matGlow.userData.u.color.value.setRGB(p.color[0], p.color[1], p.color[2]);
    this.front.scale.set(p.front * s, p.front * s, 1);
    this.glow.scale.set(p.glow * s, p.glow * s, 1);
    const len = p.side * s * (0.8 + Math.random() * 0.4);
    this.sideA.scale.set(1, p.sideW * s, len);
    this.sideB.scale.set(1, p.sideW * s * (0.8 + Math.random() * 0.3), len * (0.85 + Math.random() * 0.2));
    this.sideRoot.rotation.z = Math.random() * Math.PI;
    this.frontRoll = Math.random() * Math.PI * 2;
    this.group.visible = true;
    this.fresh = true; // el primer fotograma se ve a plena intensidad
    this._placeLight();
    this._apply(1);
  }

  _apply(k) {
    this.matFront.userData.u.intensity.value = k;
    this.matSide.userData.u.intensity.value = k * 0.9;
    this.matGlow.userData.u.intensity.value = k;
    if (this.light) this.light.intensity = this.preset.light * k;
  }

  /** @param camera la cámara que renderiza el viewmodel (para orientar la estrella frontal). */
  update(dt, camera) {
    if (this.t >= 1) return;
    if (this.fresh) this.fresh = false;
    else this.t = Math.min(1, this.t + dt / this.dur);
    const k = Math.pow(1 - this.t, 1.5);
    this._apply(k);
    if (this.t >= 1) {
      this.group.visible = false;
      if (this.light) this.light.intensity = 0;
      return;
    }
    // billboard: rotación de mundo = la de la cámara (+ giro aleatorio en Z)
    if (camera && this.group.parent) {
      this.group.parent.getWorldQuaternion(_q).invert();
      camera.getWorldQuaternion(_q2);
      _q.multiply(_q2);
      _q2.setFromAxisAngle(_z, this.frontRoll);
      _q.multiply(_q2);
      this.front.quaternion.copy(_q);
      this.glow.quaternion.copy(_q);
    }
  }

  dispose() {
    this.detach();
    this.light?.removeFromParent();
    this.front.geometry.dispose(); // compartida con glow
    this.sideA.geometry.dispose(); // compartida con sideB
    this.matFront.dispose();
    this.matSide.dispose();
    this.matGlow.dispose();
  }
}
