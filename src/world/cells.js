// Trocea por zonas las mallas estáticas grandes: así la cámara y cada capa de sombra solo dibujan los trozos que ven.
// El generador del mapa funde todo lo de un mismo material en una malla (pocos draw calls), y eso está bien para las pequeñas;
// una de 200.000 triángulos, en cambio, se dibujaba entera en cada capa aunque solo se viera una esquina.
import * as THREE from 'three/webgpu';

const _a = new THREE.Vector3(), _b = new THREE.Vector3(), _c = new THREE.Vector3();

/**
 * Trozos de `mesh` en una rejilla de `cell` metros en planta. Comparten los atributos de vértice con la original (no gastan
 * memoria): cada uno solo lleva sus índices y su esfera envolvente. Devuelve null si no merece la pena.
 */
export function splitMesh(mesh, { cell = 30, minTris = 15000 } = {}) {
  const geo = mesh.geometry, pos = geo.attributes.position;
  const n = (geo.index ? geo.index.count : pos.count) / 3;
  if (n < minTris || geo.groups.length > 1) return null;
  const at = geo.index ? (i) => geo.index.getX(i) : (i) => i;
  const cells = new Map();
  for (let t = 0; t < n; t++) {
    const i = at(t * 3), j = at(t * 3 + 1), k = at(t * 3 + 2);
    _a.fromBufferAttribute(pos, i); _b.fromBufferAttribute(pos, j); _c.fromBufferAttribute(pos, k);
    const key = `${Math.floor((_a.x + _b.x + _c.x) / 3 / cell)},${Math.floor((_a.z + _b.z + _c.z) / 3 / cell)}`;
    let q = cells.get(key);
    if (!q) cells.set(key, (q = { idx: [], box: new THREE.Box3() }));
    q.idx.push(i, j, k);
    q.box.expandByPoint(_a).expandByPoint(_b).expandByPoint(_c);
  }
  if (cells.size < 2) return null;
  const Tipo = pos.count > 65535 ? Uint32Array : Uint16Array;
  return [...cells].map(([key, { idx, box }]) => {
    const g = new THREE.BufferGeometry();
    for (const [name, attr] of Object.entries(geo.attributes)) g.setAttribute(name, attr);
    g.setIndex(new THREE.BufferAttribute(new Tipo(idx), 1));
    g.boundingBox = box;
    g.boundingSphere = box.getBoundingSphere(new THREE.Sphere());
    const m = new THREE.Mesh(g, mesh.material);
    m.name = `${mesh.name}@${key}`;
    m.userData = mesh.userData;
    m.castShadow = mesh.castShadow;
    m.receiveShadow = mesh.receiveShadow;
    m.renderOrder = mesh.renderOrder;
    m.position.copy(mesh.position); m.quaternion.copy(mesh.quaternion); m.scale.copy(mesh.scale);
    m.matrixAutoUpdate = false;
    m.updateMatrix();
    return m;
  });
}
