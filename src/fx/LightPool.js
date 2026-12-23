// Pool de luces puntuales para fogonazos y explosiones.
// Las luces existen siempre (intensidad 0 en reposo) para no cambiar el número de luces de la escena
// y provocar recompilaciones de sombreadores. Sin sombras.
import * as THREE from 'three/webgpu';

export class LightPool {
  constructor(scene, count = 2, { distance = 12, name = 'fxLight' } = {}) {
    this.lights = [];
    for (let i = 0; i < count; i++) {
      const l = new THREE.PointLight(0xffa860, 0, distance, 2);
      l.name = `${name}${i}`;
      l.castShadow = false;
      l.userData.t = 1;
      l.userData.dur = 1;
      l.userData.i0 = 0;
      l.userData.d0 = distance;
      scene.add(l);
      this.lights.push(l);
    }
  }

  /** Destello: intensidad i0 (cd) que cae con (1-t)^2 durante dur segundos. */
  flash(x, y, z, r, g, b, i0, dur, distance) {
    if (!this.lights.length) return null;
    // la luz con menos intensidad restante
    let best = this.lights[0];
    let bestI = Infinity;
    for (const l of this.lights) {
      const rem = l.userData.i0 * Math.pow(Math.max(0, 1 - l.userData.t), 2);
      if (rem < bestI) { bestI = rem; best = l; }
    }
    if (bestI > i0 * 1.5) return null; // todas ocupadas con algo más fuerte
    best.position.set(x, y, z);
    best.color.setRGB(r, g, b);
    best.userData.t = 0;
    best.userData.dur = dur;
    best.userData.i0 = i0;
    best.distance = distance ?? best.userData.d0;
    best.intensity = i0;
    return best;
  }

  update(dt) {
    for (const l of this.lights) {
      const u = l.userData;
      if (u.t >= 1) {
        if (l.intensity !== 0) l.intensity = 0;
        continue;
      }
      u.t = Math.min(1, u.t + dt / Math.max(1e-3, u.dur));
      const k = 1 - u.t;
      l.intensity = u.i0 * k * k;
    }
  }

  dispose() {
    for (const l of this.lights) l.removeFromParent();
    this.lights = [];
  }
}
