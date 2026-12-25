// Lo que lleva el soldado en la mano al lanzar una granada o al meter cartuchos: mallas propias, sencillas y compartidas por
// todos. Hay una por soldado, oculta desde el principio (así el
// precalentamiento compila su material y no hay tirón en la primera granada). Ejes de la mano: X a lo ancho de la palma, Y hacia los nudillos, Z palma.
import * as THREE from 'three/webgpu';

let _geo = null, _mat = null;

/** Torno alrededor de X con color por vértice: perfil [[x, radio, [r, g, b]], …] */
function torno(perfil, n = 14) {
  const p = [], c = [], ix = [];
  perfil.forEach(([x, r, col], i) => {
    for (let k = 0; k <= n; k++) {
      const a = (k / n) * Math.PI * 2;
      p.push(x, Math.cos(a) * r, Math.sin(a) * r); c.push(...col);
      if (i && k) { const q = i * (n + 1) + k, s = q - n - 1; ix.push(s - 1, q, q - 1, s - 1, s, q); } // la cara, hacia fuera
    }
  });
  const g = new THREE.BufferGeometry();
  g.setAttribute('position', new THREE.Float32BufferAttribute(p, 3)); g.setAttribute('color', new THREE.Float32BufferAttribute(c, 3));
  g.setIndex(ix); g.computeVertexNormals();
  return g;
}

function crea() {
  const V = [0.045, 0.052, 0.03], M = [0.09, 0.09, 0.085], R = [0.24, 0.022, 0.016], L = [0.42, 0.29, 0.1];
  _geo = {
    // cuerpo ovoide con faja, cuello y espoleta
    1: torno([[-0.042, 0.004, V], [-0.04, 0.014, V], [-0.03, 0.024, V], [-0.012, 0.0295, V], [0.002, 0.03, V], [0.003, 0.0312, M], [0.007, 0.0312, M], [0.008, 0.0295, V], [0.022, 0.0245, V], [0.032, 0.015, V],
      [0.033, 0.0105, M], [0.046, 0.0105, M], [0.047, 0.0125, M], [0.056, 0.0125, M], [0.058, 0.008, M], [0.058, 0.0005, M]]),
    // cartucho: culote de latón y vaina roja
    2: torno([[-0.032, 0.0005, L], [-0.032, 0.0112, L], [-0.0295, 0.0112, L], [-0.0293, 0.0102, L], [-0.017, 0.0102, L], [-0.0168, 0.0099, R], [0.029, 0.0099, R], [0.031, 0.008, R], [0.0305, 0.0005, R]], 10),
  };
  _mat = new THREE.MeshStandardMaterial({ vertexColors: true, roughness: 0.55, metalness: 0.25 });
  _mat.name = 'en_mano';
}

export class EnMano3p {
  constructor() {
    if (!_geo) crea();
    this.que = 0;
    this.root = new THREE.Mesh(_geo[1], _mat);
    this.root.name = 'en_mano'; this.root.matrixAutoUpdate = false; this.root.frustumCulled = false; this.root.castShadow = true; this.root.visible = false;
  }

  /** que: 0 nada, 1 granada, 2 cartucho · hueso: el de la mano · M: { q ejes de la mano en el hueso, palma } */
  pon(que, hueso, M) {
    if (this.que !== que) { this.que = que; this.root.visible = !!que; if (que) this.root.geometry = _geo[que]; }
    if (!que) return;
    const f = que === 1 ? 0.024 : 0.002, y = que === 1 ? 0 : 0.055;
    _q.fromArray(M.q);
    _p.set(que === 1 ? -0.006 : 0.012, y, f).applyQuaternion(_q); _p.x += M.palma[0]; _p.y += M.palma[1]; _p.z += M.palma[2];
    this.root.matrix.compose(_p, _q, _u).premultiply(hueso.matrixWorld);
    this.root.matrixWorld.copy(this.root.matrix);
  }
}
const _q = new THREE.Quaternion(), _p = new THREE.Vector3(), _u = new THREE.Vector3(1, 1, 1);
