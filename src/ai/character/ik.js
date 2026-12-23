// Utilidades de pose procedural: rotaciones de hueso en espacio mundo e IK analítica de dos huesos.
import * as THREE from 'three/webgpu';

const _pq = new THREE.Quaternion();
const _wq = new THREE.Quaternion();
const _q = new THREE.Quaternion();
const _a = new THREE.Vector3();
const _b = new THREE.Vector3();
const _c = new THREE.Vector3();
const _e = new THREE.Vector3();
const _d = new THREE.Vector3();
const _p = new THREE.Vector3();
const _u = new THREE.Vector3();
const _v = new THREE.Vector3();

/** Aplica una rotación en espacio mundo (premultiplicada) a un hueso y actualiza su subárbol. */
export function rotateBoneWorld(bone, qWorld, updateChildren = true) {
  bone.parent.getWorldQuaternion(_pq);
  bone.getWorldQuaternion(_wq);
  _wq.premultiply(qWorld);
  bone.quaternion.copy(_pq.invert().multiply(_wq));
  if (updateChildren) bone.updateMatrixWorld(true);
}

/** Rota un hueso alrededor de un eje mundo. */
export function rotateBoneAxis(bone, axisWorld, angle, updateChildren = true) {
  if (Math.abs(angle) < 1e-6) return;
  _q.setFromAxisAngle(axisWorld, angle);
  rotateBoneWorld(bone, _q, updateChildren);
}

/** Fija la orientación mundo de un hueso. */
export function setBoneWorldQuaternion(bone, qWorld, updateChildren = true) {
  bone.parent.getWorldQuaternion(_pq);
  bone.quaternion.copy(_pq.invert().multiply(qWorld));
  if (updateChildren) bone.updateMatrixWorld(true);
}

/** Gira `bone` para que el vector (from→to) actual pase a apuntar hacia `target` (todo en mundo). */
export function aimBone(bone, from, to, target, weight = 1) {
  _u.subVectors(to, from);
  _v.subVectors(target, from);
  if (_u.lengthSq() < 1e-10 || _v.lengthSq() < 1e-10) return;
  _q.setFromUnitVectors(_u.normalize(), _v.normalize());
  if (weight < 1) _q.slerp(_wq.identity(), 1 - weight);
  // sin actualizar el subárbol: las lecturas posteriores usan getWorldPosition (actualiza ancestros)
  rotateBoneWorld(bone, _q, false);
}

/**
 * IK de dos huesos (hombro-codo-muñeca). `pole`: punto mundo hacia el que se dobla el codo.
 * Mueve upper y lower para que la muñeca (origen de `end`) llegue a `target`.
 */
export function solveTwoBone(upper, lower, end, target, pole, weight = 1) {
  if (weight <= 0.001) return;
  upper.getWorldPosition(_a);
  lower.getWorldPosition(_b);
  end.getWorldPosition(_c);
  const l1 = _a.distanceTo(_b);
  const l2 = _b.distanceTo(_c);
  _p.copy(target);
  if (weight < 1) _p.lerpVectors(_c, target, weight);
  _d.subVectors(_p, _a);
  let dist = _d.length();
  const maxR = (l1 + l2) * 0.999;
  const minR = Math.abs(l1 - l2) * 1.001 + 1e-4;
  if (dist < 1e-5) return;
  _d.divideScalar(dist);
  dist = Math.min(maxR, Math.max(minR, dist));
  // ángulo en el hombro (ley de cosenos)
  const cosA = THREE.MathUtils.clamp((l1 * l1 + dist * dist - l2 * l2) / (2 * l1 * dist), -1, 1);
  const sinA = Math.sqrt(1 - cosA * cosA);
  // dirección perpendicular hacia el polo
  _u.subVectors(pole, _a);
  _u.addScaledVector(_d, -_u.dot(_d));
  if (_u.lengthSq() < 1e-8) {
    _u.subVectors(_b, _a);
    _u.addScaledVector(_d, -_u.dot(_d));
  }
  _u.normalize();
  _e.copy(_a).addScaledVector(_d, l1 * cosA).addScaledVector(_u, l1 * sinA);
  // 1) brazo: codo actual → codo deseado
  aimBone(upper, _a, _b, _e, 1);
  // 2) antebrazo: muñeca actual → objetivo
  lower.getWorldPosition(_b);
  end.getWorldPosition(_c);
  _v.copy(_a).addScaledVector(_d, dist);
  aimBone(lower, _b, _c, _v, 1);
}
