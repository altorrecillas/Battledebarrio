// Lo que se ha roto: tiestos en cascos con su cepellón y su planta, cajas en tablas y su fruta.
//
// Un solo dibujo por modelo. Cada instancia es una pieza rota ENTERA: la geometría lleva todos sus trozos con el número de trozo por
// vértice (`_pieza`) y las posturas, ya en el mundo, salen de una textura con una fila por pieza rota. Mover un trozo es escribir ocho
// números. Sin nada roto no hay dibujo, ni subida, ni cuentas.
//
// Los modelos (public/assets/env/props/rotos/*.glb, de tools/world/blender/props/parte.py) no traen texturas: usan el material del
// modelo entero, así que el color del casco es el del tiesto que había. Todo se crea al cargar el mapa: jugando no se hace ni un
// sombreador ni se pide un archivo.
//
// La física es de otro (Cascos.js): aquí solo se pinta. Quien la lleve pide `rompe(id, matriz, tinte)` y, mientras algo se mueva, llama a
// `pon(rota, k, …)`; al dormirse deja de llamar. Para lo que se rompe lejos, para calidad Baja y para lo que un servidor diga que ya
// estaba roto, `enReposo()` lo deja caído de una vez en una de las tres posturas calculadas de antemano (rotos.json).
import * as THREE from 'three/webgpu';
import { attribute, Fn, instanceIndex, int, ivec2, normalGeometry, normalLocal, positionGeometry, positionPrevious, textureLoad } from 'three/tsl';

/** Cuántas de cada modelo pueden estar rotas a la vez; la siguiente ocupa el sitio de la más vieja que no se vea. */
export const TOPE = { pot_geraniums_01: 40, pot_gitanilla_01: 32, pot_basil_01: 24, pot_geraniums_wall_01: 16, aspidistra_pot_01: 12, agave_pot_01: 10, palm_pot_01: 8, crate_fruit_01: 8, crate_fruit_02: 12 };
export const ROMPIBLES = new Set(Object.keys(TOPE));
const FILAS = 40; // el mismo hueco para todos: el tamaño va escrito en el sombreador y así comparten uno
const LEJOS = 70; // m: lo mismo que las macetas enteras (TINY_CULL de props.js)
const SOMBRA = 28; // m: más allá, los trozos no echan sombra
const TX = 4; // por trozo: posición y tamaño, giro, y los dos del fotograma anterior (para el antialias temporal)

const gira = (v, q) => v.add(q.xyz.cross(q.xyz.cross(v).add(v.mul(q.w))).mul(2));

/** Vértice en el mundo según la postura de su trozo. La matriz de la instancia no cuenta (se queda a uno). */
function posicionTrozos(posturas) {
  return Fn((builder) => {
    const x = int(attribute('_pieza', 'float').add(0.5)).mul(TX), y = int(instanceIndex);
    const lee = (k) => textureLoad(posturas, ivec2(x.add(k), y), int(0)).toVar();
    const a = lee(0), q = lee(1);
    normalLocal.assign(gira(normalGeometry, q));
    if (builder.needsPreviousData?.()) positionPrevious.assign((() => { const a0 = lee(2), q0 = lee(3); return gira(positionGeometry.mul(a0.w), q0).add(a0.xyz); })());
    return gira(positionGeometry.mul(a.w), q).add(a.xyz);
  })();
}

const _m = new THREE.Matrix4(), _m2 = new THREE.Matrix4(), _p = new THREE.Vector3(), _q = new THREE.Quaternion(), _q2 = new THREE.Quaternion(), _s = new THREE.Vector3(), _v = new THREE.Vector3(), _c = new THREE.Color();
const ARRIBA = new THREE.Vector3(0, 1, 0), ABAJO = new THREE.Vector3(0, -1, 0), _o = new THREE.Vector3(), _d = new THREE.Vector3();
const _fr = new THREE.Frustum();

export class Trozos {
  /**
   * @param {object} o
   * @param {THREE.Group} o.grupo   dónde cuelgan las mallas (sin transformar)
   * @param {object} o.fichas       rotos.json
   * @param {Function} o.gltf       (id) => Promise del .glb roto
   * @param {Function} o.material   (id, nodoPosicion) => material del modelo entero con esa posición
   * @param {Function} o.materialFruta (id) => material para la fruta suelta (el del modelo entero, tal cual)
   * @param {Function} o.funde      foliage.mergeParts
   */
  constructor({ grupo, fichas, gltf, material, materialFruta, funde }) {
    Object.assign(this, { grupo, fichas, gltf, material, materialFruta, funde });
    this.modelos = new Map();
    this.vivas = 0; // piezas rotas ahora mismo
    this.sucio = false;
    this._orden = 0;
    this._acc = 0;
  }

  /** Carga y monta los modelos rotos de los `ids` que haya en el mapa. */
  async carga(ids) {
    await Promise.all([...new Set(ids)].filter((id) => ROMPIBLES.has(id) && this.fichas[id]).map(async (id) => {
      let g;
      try { g = await this.gltf(id); } catch (e) { console.warn('[trozos] falta', id, e.message); return; } // sin él, el modelo no se rompe
      this.modelos.set(id, this._monta(id, g.scene));
    }));
  }

  _monta(id, scene) {
    const F = this.fichas[id], partes = [], de = [];
    const nombres = [...F.piezas.map((p) => p.n), ...F.quietas];
    nombres.forEach((n, k) => scene.getObjectByName(n)?.traverse((o) => {
      if (!o.isMesh) return;
      partes.push({ mesh: o, local: IDENTIDAD, solid: !/_leaves$/.test(o.material.name) });
      de.push(k);
    }));
    const geo = this.funde(partes);
    const pieza = new Float32Array(geo.attributes.position.count);
    partes.reduce((i, p, j) => { const n = p.mesh.geometry.attributes.position.count; pieza.fill(de[j], i, i + n); return i + n; }, 0);
    geo.setAttribute('_pieza', new THREE.BufferAttribute(pieza, 1));
    if (F.clase === 'caja') { geo.deleteAttribute('_wind'); geo.deleteAttribute('_veg'); }
    const ancho = nombres.length * TX;
    const tex = new THREE.DataTexture(new Float32Array(ancho * FILAS * 4), ancho, FILAS, THREE.RGBAFormat, THREE.FloatType);
    tex.name = `trozos:${id}`;
    tex.needsUpdate = true;
    const malla = new THREE.InstancedMesh(geo, this.material(id, posicionTrozos(tex)), FILAS);
    for (let i = 0; i < FILAS; i++) malla.setMatrixAt(i, IDENTIDAD);
    if (F.clase === 'tiesto') malla.setColorAt(0, _c.setRGB(1, 1, 1));
    malla.name = `trozos:${id}`;
    malla.count = 0;
    malla.visible = false;
    malla.castShadow = malla.receiveShadow = true;
    malla.boundingSphere = new THREE.Sphere();
    malla.matrixAutoUpdate = false;
    this.grupo.add(malla);
    let fruta = null;
    if (F.fruta) {
      const o = scene.getObjectByName(F.fruta.n);
      fruta = new THREE.InstancedMesh(o.geometry, this.materialFruta(id), TOPE[id] * F.fruta.sitios.length);
      Object.assign(fruta, { name: `trozos:${id}:fruta`, count: 0, visible: false, castShadow: true, receiveShadow: true, boundingSphere: new THREE.Sphere(), matrixAutoUpdate: false });
      this.grupo.add(fruta);
    }
    return { id, F, n: nombres.length, malla, tex, fruta, rotas: [], dibujadas: [], cambia: false };
  }

  /** Mallas nuevas, para quien reparta luces, reflejos o sombras por malla. */
  get mallas() { return [...this.modelos.values()].flatMap((M) => (M.fruta ? [M.malla, M.fruta] : [M.malla])); }

  /**
   * Rompe una pieza: sus trozos salen exactamente donde estaba (matriz del modelo entero). Devuelve la rota, o null si no se puede.
   * El que la tenía escondida (props) debe quitar la entera en el mismo fotograma.
   */
  rompe(id, matriz, tinte = null, prop = -1) {
    const M = this.modelos.get(id);
    if (!M) return null;
    if (M.rotas.length >= TOPE[id]) this.suelta(this._sobra(M));
    const F = M.F, nf = F.fruta?.sitios.length ?? 0;
    const r = { id, M, prop, orden: this._orden++, n: F.piezas.length, frutas: nf, escala: matriz.getMaxScaleOnAxis(), d: new Float32Array(M.n * TX * 4), fr: new Float32Array(nf * 8), centro: new THREE.Vector3(), movida: 2, visto: true, tinte: tinte ? tinte.clone() : null };
    matriz.decompose(_p, _q, _s);
    _m.copy(matriz).multiply(_m2.makeTranslation(...F.base));
    F.piezas.forEach((p, k) => { _v.fromArray(p.centro).applyMatrix4(_m); this.pon(r, k, _v.x, _v.y, _v.z, _q.x, _q.y, _q.z, _q.w); });
    F.quietas.forEach((n, j) => {
      const k = F.piezas.length + j;
      if (n === 'aro') { _v.setFromMatrixPosition(_m); this._escribe(r, k, _v, _q, r.escala); } else this._escribe(r, k, _p, _q, 0); // la tierra, cuando se sepa dónde cae
    });
    for (let i = 0; i < nf; i++) { const s = F.fruta.sitios[i]; _v.set(s[0], s[1], s[2]).applyMatrix4(_m); this.ponFruta(r, i, _v.x, _v.y, _v.z, _q.x, _q.y, _q.z, _q.w); }
    this._iguala(r);
    M.rotas.push(r);
    this.vivas++;
    this._acc = 1; // que entre ya en el reparto
    this.sucio = true;
    return r;
  }

  _escribe(r, k, p, q, s) {
    const i = k * TX * 4, d = r.d;
    d[i] = p.x; d[i + 1] = p.y; d[i + 2] = p.z; d[i + 3] = s;
    d[i + 4] = q.x; d[i + 5] = q.y; d[i + 6] = q.z; d[i + 7] = q.w;
    r.movida = 2;
    this.sucio = true;
  }

  /** Postura en el mundo del trozo k (centro de gravedad y giro). */
  pon(r, k, x, y, z, qx, qy, qz, qw) {
    const i = k * TX * 4, d = r.d;
    d[i] = x; d[i + 1] = y; d[i + 2] = z; d[i + 3] = r.escala;
    d[i + 4] = qx; d[i + 5] = qy; d[i + 6] = qz; d[i + 7] = qw;
    r.movida = 2;
    this.sucio = true;
  }

  ponFruta(r, i, x, y, z, qx, qy, qz, qw) {
    r.fr.set([x, y, z, qx, qy, qz, qw, r.escala * r.M.F.fruta.sitios[i][3]], i * 8);
    r.movida = 2;
    this.sucio = true;
  }

  /** La tierra derramada: un montón posado en `p` según la cuesta del suelo. Con `s` de 0 a 1 crece (0,2 s bastan). */
  derrama(r, p, normal = ARRIBA, s = 1) {
    const k = r.n + r.M.F.quietas.indexOf('tierra');
    if (k < r.n) return;
    this._escribe(r, k, p, _q.setFromUnitVectors(ARRIBA, normal), r.escala * s);
  }

  /**
   * La deja ya rota y caída, sin física: `suelo` es el punto bajo el centro; `giro`, el rumbo; `manera`, 0-2 (2: ha caído de alto).
   * Con `colision`, ningún trozo atraviesa un muro y el que cae fuera de un balcón o una repisa acaba en el suelo de debajo.
   */
  enReposo(r, suelo, normal = ARRIBA, giro = 0, manera = 0, colision = null) {
    const F = r.M.F, R = F.reposo[manera % F.reposo.length];
    _q2.setFromUnitVectors(ARRIBA, normal).multiply(_q.setFromAxisAngle(ARRIBA, giro));
    const g = _q2.clone();
    R.forEach((v, k) => {
      _v.set(v[0], v[1], v[2]).multiplyScalar(r.escala).applyQuaternion(g).add(suelo);
      if (colision) this._asienta(_v, suelo, v[1] * r.escala, colision);
      _q.set(v[3], v[4], v[5], v[6]).premultiply(g);
      if (k < r.n) this.pon(r, k, _v.x, _v.y, _v.z, _q.x, _q.y, _q.z, _q.w);
      else this.ponFruta(r, k - r.n, _v.x, _v.y, _v.z, _q.x, _q.y, _q.z, _q.w);
    });
    this.derrama(r, suelo, normal);
    this._iguala(r);
  }

  /** Lleva `p`, pensado para un suelo llano, a donde de verdad cabría; `alto` es lo que levanta del suelo. */
  _asienta(p, suelo, alto, colision) {
    _d.set(p.x - suelo.x, 0, p.z - suelo.z);
    const L = _d.length();
    if (L > 0.05) {
      const h = colision.rayoMapa(_o.copy(suelo).setY(Math.max(suelo.y, p.y - alto) + 0.12), _d.divideScalar(L), L + 0.08);
      if (h) { const q = Math.max(0, h.distance - 0.08 - (L + 0.08 - h.distance) * 0.5) / L; p.x = suelo.x + (p.x - suelo.x) * q; p.z = suelo.z + (p.z - suelo.z) * q; } // rebota: si no, quedaban en fila contra el muro
    }
    const x = p.x - suelo.x, z = p.z - suelo.z, y = Math.max(suelo.y, p.y - alto) + 0.3;
    for (const q of [1, 0.4, 0]) { // sin nada debajo (el borde del mapa), más cerca de donde estaba la maceta, que en algo se apoyaba
      p.x = suelo.x + x * q;
      p.z = suelo.z + z * q;
      const h = colision.rayoMapa(_o.set(p.x, y, p.z), ABAJO, 20);
      if (h) { p.y = h.point.y + alto; return; }
    }
    p.y = suelo.y + alto;
  }

  _iguala(r) {
    for (let i = 0; i < r.d.length; i += TX * 4) r.d.copyWithin(i + 8, i, i + 8);
  }

  _sobra(M) { // la más vieja de las que no se ven; si se ven todas, la más vieja
    return M.rotas.find((r) => !r.visto) ?? M.rotas[0];
  }

  /** Quita una pieza rota (acaba la ronda, o hace falta el hueco). */
  suelta(r) {
    const i = r.M.rotas.indexOf(r);
    if (i < 0) return;
    r.M.rotas.splice(i, 1);
    this.vivas--;
    this._acc = 1;
    this.sucio = true;
  }

  /** Fin de la ronda: no queda nada roto. */
  recoge() { for (const M of this.modelos.values()) while (M.rotas.length) this.suelta(M.rotas[M.rotas.length - 1]); }

  /** Una vez por fotograma, después de la física. Si nada ha cambiado, no hace nada. */
  update(dt, camara) {
    if (this.vivas === 0 && !this.sucio) return;
    this._acc += dt;
    const reparte = this._acc >= 0.25;
    if (!reparte && !this.sucio) return;
    this.sucio = false;
    if (reparte) {
      this._acc = 0;
      camara.updateMatrixWorld();
      _fr.setFromProjectionMatrix(_m.multiplyMatrices(camara.projectionMatrix, _m2.copy(camara.matrixWorld).invert()));
      _p.setFromMatrixPosition(camara.matrixWorld);
    }
    for (const M of this.modelos.values()) {
      if (reparte) this._reparte(M, _p);
      if (M.dibujadas.length || M.malla.count) this._sube(M);
    }
  }

  _reparte(M, ojo) {
    for (const r of M.rotas) { // su esfera: los trozos y lo que asome la planta
      r.centro.set(r.d[r.n * TX * 4 - TX * 4], r.d[r.n * TX * 4 - TX * 4 + 1], r.d[r.n * TX * 4 - TX * 4 + 2]);
      r.dist = r.centro.distanceTo(ojo);
      r.visto = r.dist < LEJOS && _fr.intersectsSphere(_esf.set(r.centro, 1.6));
    }
    const antes = M.dibujadas;
    M.dibujadas = M.rotas.filter((r) => r.dist < LEJOS);
    M.cambia = antes.length !== M.dibujadas.length || antes.some((r, i) => r !== M.dibujadas[i]);
    M.malla.castShadow = !M.dibujadas.length || M.dibujadas.some((r) => r.dist < SOMBRA); // sin nada que pintar, que la carga prepare también su sombra
    if (M.fruta) M.fruta.castShadow = M.malla.castShadow;
  }

  _sube(M) {
    const { dibujadas: D, malla, tex, fruta, F, cambia } = M;
    let toca = cambia;
    M.cambia = false;
    for (const r of D) if (r.movida > 0) toca = true;
    if (!toca) return;
    const ancho = M.n * TX * 4, caja = _caja.makeEmpty();
    let j = 0;
    D.forEach((r, i) => {
      tex.image.data.set(r.d, i * ancho);
      for (let k = 0; k < r.n; k++) caja.expandByPoint(_v.set(r.d[k * TX * 4], r.d[k * TX * 4 + 1], r.d[k * TX * 4 + 2]));
      if (malla.instanceColor) malla.setColorAt(i, r.tinte ?? _c.setRGB(1, 1, 1));
      for (let k = 0; k < r.frutas; k++, j++) {
        const e = r.fr, o = k * 8;
        _v.set(e[o], e[o + 1], e[o + 2]);
        caja.expandByPoint(_v);
        fruta.setMatrixAt(j, _m2.compose(_v, _q.set(e[o + 3], e[o + 4], e[o + 5], e[o + 6]), _s.setScalar(e[o + 7])));
      }
      if (r.movida > 0) { this._iguala(r); if (--r.movida > 0) this.sucio = true; } // un fotograma más para que «anterior» y «actual» queden iguales
    });
    tex.needsUpdate = true;
    malla.count = D.length;
    malla.visible = D.length > 0;
    if (malla.instanceColor && cambia) malla.instanceColor.needsUpdate = true;
    caja.getBoundingSphere(malla.boundingSphere);
    malla.boundingSphere.radius += (F.clase === 'caja' ? 0.35 : 0.8);
    if (fruta) {
      fruta.count = j;
      fruta.visible = j > 0;
      fruta.instanceMatrix.needsUpdate = true;
      fruta.boundingSphere.copy(malla.boundingSphere);
    }
  }

  dispose() {
    for (const M of this.modelos.values()) {
      M.malla.removeFromParent();
      M.malla.geometry.dispose();
      M.malla.material.dispose();
      M.malla.dispose();
      M.tex.dispose();
      M.fruta?.removeFromParent();
      M.fruta?.dispose();
    }
    this.modelos.clear();
    this.vivas = 0;
  }
}

const IDENTIDAD = new THREE.Matrix4(), _esf = new THREE.Sphere(), _caja = new THREE.Box3();
