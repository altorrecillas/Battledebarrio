// Matrices de los huesos de un soldado, de una pasada. three.js baja por el árbol hueso a hueso (97 objetos por soldado, con varias llamadas y
// comprobaciones en cada uno) y lo hace al menos dos veces por fotograma: cuando se anima y cuando se dibuja. Aquí la lista se prepara una vez y
// se recorre seguida, con las mismas operaciones en el mismo orden: el resultado es idéntico, cifra a cifra.
//
//   aplanaHuesos(model, skeleton)   al montar el soldado. Sustituye model.updateMatrixWorld y skeleton.update en ese soldado; quien los llamaba
//                                   (el dibujado, el muñeco articulado, los impactos…) no cambia nada.
// Lo que se cuelgue después de un hueso no entra en la lista: habría que volver a llamar.

const _inversas = new WeakMap(); // por lista de inversas: las mismas, seguidas

export function aplanaHuesos(model, skeleton) {
  const N = [], mallas = [];
  model.traverse((o) => {
    N.push(o);
    if (o.isSkinnedMesh) mallas.push(o);
  });

  model.updateMatrixWorld = function updateMatrixWorldPlano() {
    for (let n = 0; n < N.length; n++) {
      const o = N[n], m = o.matrix.elements, w = o.matrixWorld.elements, P = o.parent.matrixWorld.elements, p = o.position, q = o.quaternion, s = o.scale;
      const x = q._x, y = q._y, z = q._z, u = q._w, x2 = x + x, y2 = y + y, z2 = z + z;
      const xx = x * x2, xy = x * y2, xz = x * z2, yy = y * y2, yz = y * z2, zz = z * z2, wx = u * x2, wy = u * y2, wz = u * z2;
      const sx = s.x, sy = s.y, sz = s.z;
      const a = (m[0] = (1 - (yy + zz)) * sx), b = (m[1] = (xy + wz) * sx), c = (m[2] = (xz - wy) * sx);
      const d = (m[4] = (xy - wz) * sy), e = (m[5] = (1 - (xx + zz)) * sy), f = (m[6] = (yz + wx) * sy);
      const g = (m[8] = (xz + wy) * sz), h = (m[9] = (yz - wx) * sz), i = (m[10] = (1 - (xx + yy)) * sz);
      const j = (m[12] = p.x), k = (m[13] = p.y), l = (m[14] = p.z);
      m[3] = m[7] = m[11] = 0; m[15] = 1;
      const A = P[0], B = P[1], C = P[2], D = P[4], E = P[5], F = P[6], G = P[8], H = P[9], I = P[10];
      w[0] = A * a + D * b + G * c; w[1] = B * a + E * b + H * c; w[2] = C * a + F * b + I * c; w[3] = 0;
      w[4] = A * d + D * e + G * f; w[5] = B * d + E * e + H * f; w[6] = C * d + F * e + I * f; w[7] = 0;
      w[8] = A * g + D * h + G * i; w[9] = B * g + E * h + H * i; w[10] = C * g + F * h + I * i; w[11] = 0;
      w[12] = A * j + D * k + G * l + P[12]; w[13] = B * j + E * k + H * l + P[13]; w[14] = C * j + F * k + I * l + P[14]; w[15] = 1;
      o.matrixWorldNeedsUpdate = false;
    }
    for (const o of mallas) o.bindMatrixInverse.copy(o.bindMode === 'detached' ? o.bindMatrix : o.matrixWorld).invert();
  };

  const B = skeleton.bones;
  let inv = _inversas.get(skeleton.boneInverses[0]);
  if (!inv || inv.length !== B.length * 16) {
    inv = new Float64Array(B.length * 16);
    skeleton.boneInverses.forEach((m, i) => inv.set(m.elements, i * 16));
    _inversas.set(skeleton.boneInverses[0], inv);
  }
  skeleton.update = function updatePlano() {
    const M = this.boneMatrices;
    for (let n = 0, o = 0; n < B.length; n++, o += 16) {
      const w = B[n].matrixWorld.elements;
      const A = w[0], b = w[1], C = w[2], D = w[4], E = w[5], F = w[6], G = w[8], H = w[9], I = w[10];
      let x = inv[o], y = inv[o + 1], z = inv[o + 2];
      M[o] = A * x + D * y + G * z; M[o + 1] = b * x + E * y + H * z; M[o + 2] = C * x + F * y + I * z; M[o + 3] = 0;
      x = inv[o + 4]; y = inv[o + 5]; z = inv[o + 6];
      M[o + 4] = A * x + D * y + G * z; M[o + 5] = b * x + E * y + H * z; M[o + 6] = C * x + F * y + I * z; M[o + 7] = 0;
      x = inv[o + 8]; y = inv[o + 9]; z = inv[o + 10];
      M[o + 8] = A * x + D * y + G * z; M[o + 9] = b * x + E * y + H * z; M[o + 10] = C * x + F * y + I * z; M[o + 11] = 0;
      x = inv[o + 12]; y = inv[o + 13]; z = inv[o + 14];
      M[o + 12] = A * x + D * y + G * z + w[12]; M[o + 13] = b * x + E * y + H * z + w[13]; M[o + 14] = C * x + F * y + I * z + w[14]; M[o + 15] = 1;
    }
    if (this.boneTexture !== null) this.boneTexture.needsUpdate = true;
  };
}
