// Lo que cae, rueda o se arrastra entero, mientras se mueve.
//
// Una malla instanciada por modelo, aparte de la de las piezas quietas: vacía no se dibuja. Su material sí cuenta la velocidad de cada
// instancia (el de las quietas la da por cero, y con el antialias temporal dejarían estela). Todo se crea al cargar el mapa.
//
// Un objeto conserva su hueco mientras se mueve: el fotograma anterior de cada hueco es el suyo, y al irse no se cambia a nadie de sitio.
import * as THREE from 'three/webgpu';

const NADA = new THREE.Matrix4().makeScale(0, 0, 0);
const _m = new THREE.Matrix4(), _m2 = new THREE.Matrix4(), _b = new THREE.Box3(), _a = new Float32Array(16), _c = new THREE.Color(), _v = new THREE.Vector3();

export class Moviles {
  /** @param {Map<string, {geometry, local, material: Function, tinte}[]>} modelos id → sus mallas, del modelo fino · @param {number} tope a la vez */
  constructor(grupo, modelos, tope) {
    this.modelos = new Map();
    this.de = new Map(); // objeto → { M, h: hueco }
    for (const [id, partes] of modelos) {
      const mallas = partes.map(({ geometry, local, material, tinte }) => {
        const o = new THREE.InstancedMesh(geometry, material(), tope);
        o.instanceMatrix.setUsage(THREE.DynamicDrawUsage);
        for (let i = 0; i < tope; i++) o.setMatrixAt(i, NADA);
        if (tinte) for (let i = 0; i < tope; i++) o.setColorAt(i, _c.setRGB(1, 1, 1));
        Object.assign(o, { name: `movil:${id}`, count: 0, visible: false, castShadow: true, receiveShadow: true, boundingSphere: new THREE.Sphere(), matrixAutoUpdate: false });
        o.userData.local = local;
        grupo.add(o);
        return o;
      });
      const b = new THREE.Box3(); // lo que asoma desde el origen del modelo, en cualquier postura
      for (const o of mallas) { if (!o.geometry.boundingBox) o.geometry.computeBoundingBox(); b.union(_b.copy(o.geometry.boundingBox).applyMatrix4(o.userData.local)); }
      const e = b.getBoundingSphere(new THREE.Sphere());
      this.modelos.set(id, { mallas, usa: new Uint8Array(tope), n: 0, sitio: new Float32Array(tope * 3), radio: e.center.length() + e.radius, sucio: false });
    }
  }

  /** Empieza a dibujarse el objeto i donde diga `sueltos.matriz` (en este mismo fotograma: el que lo esconde de las quietas, en el siguiente). */
  entra(i, id, fisica, tinte = null) {
    const M = this.modelos.get(id);
    if (!M) return;
    let h = 0;
    while (M.usa[h]) h++;
    if (h >= M.usa.length) return;
    M.usa[h] = 1;
    if (h >= M.n) M.n = h + 1;
    this.de.set(i, { M, h });
    if (tinte) for (const o of M.mallas) if (o.instanceColor) { o.setColorAt(h, tinte); o.instanceColor.needsUpdate = true; }
    this.pon(i, fisica);
  }

  pon(i, fisica) {
    const d = this.de.get(i);
    if (!d) return;
    fisica.matriz(i, _a, 0);
    this._escribe(d, _m.fromArray(_a));
  }

  _escribe({ M, h }, m) {
    for (const o of M.mallas) o.setMatrixAt(h, _m2.multiplyMatrices(m, o.userData.local));
    M.sitio.set([m.elements[12], m.elements[13], m.elements[14]], h * 3);
    M.sucio = true;
  }

  sale(i) {
    const d = this.de.get(i);
    if (!d) return;
    this.de.delete(i);
    const { M, h } = d;
    M.usa[h] = 0;
    this._escribe(d, NADA);
    while (M.n > 0 && !M.usa[M.n - 1]) M.n--;
  }

  /** Una vez por fotograma, con las posturas ya puestas. */
  update() {
    for (const M of this.modelos.values()) {
      if (!M.sucio) continue;
      M.sucio = false;
      _b.makeEmpty();
      for (let h = 0; h < M.n; h++) if (M.usa[h]) _b.expandByPoint(_v.fromArray(M.sitio, h * 3));
      for (const o of M.mallas) {
        o.count = M.n;
        o.visible = M.n > 0;
        o.instanceMatrix.needsUpdate = true;
        if (M.n) { _b.getBoundingSphere(o.boundingSphere); o.boundingSphere.radius += M.radio * 1.7; } // la mayor escala del mapa es 1,62
      }
    }
  }

  recoge() { for (const i of [...this.de.keys()]) this.sale(i); }

  dispose() {
    for (const M of this.modelos.values()) for (const o of M.mallas) { o.removeFromParent(); o.material.dispose(); o.dispose(); } // la geometría es del modelo
    this.modelos.clear();
    this.de.clear();
  }
}
