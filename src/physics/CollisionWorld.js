// Mundo de colisión estático con BVH (three-mesh-bvh).
// Dos BVH: "solid" (movimiento de personajes) y "shoot" (balas, línea de visión).
import * as THREE from 'three/webgpu';
import { MeshBVH } from 'three-mesh-bvh';
import { mergeGeometries } from 'three/addons/utils/BufferGeometryUtils.js';
import { Consultas } from './consultas.js';

export const SURFACES = ['concrete', 'brick', 'plaster', 'metal', 'wood', 'glass', 'dirt', 'grass', 'tile', 'asphalt', 'fabric', 'water', 'plastic', 'flesh', 'cobble', 'gravel', 'cierre', 'caucho', 'picon', 'chapa'];
// «cierre»: pared invisible que solo cuenta para quien anda o trepa. Los rayos contra lo sólido (granadas, armas que caen, sonido) la atraviesan, salvo que pidan `cierres`
const SURFACE_INDEX = Object.fromEntries(SURFACES.map((s, i) => [s, i]));

const _ray = new THREE.Ray();
const _box = new THREE.Box3();
const _seg = new THREE.Line3();
const _triPoint = new THREE.Vector3();
const _capPoint = new THREE.Vector3();
const _dir = new THREE.Vector3();
const _v = new THREE.Vector3();
const _start0 = new THREE.Vector3();
const _normalAcc = new THREE.Vector3();
const _groundAcc = new THREE.Vector3();
const _probe = new THREE.Vector3();

// Un contacto cuya normal mira hacia arriba más que esto es suelo por el que se anda (hasta 44° de pendiente)
const WALK_Y = 0.72;
// dónde se busca el escalón, en radios por delante del centro
const LEDGE_SAMPLES = [1.1, 0.8, 0.5, 0.2];
const _s = new THREE.Vector3();
const _e = new THREE.Vector3();
const _s0 = new THREE.Vector3();

/** Velocidad según la pendiente en la dirección de marcha: subir cuesta y bajar obliga a frenar un poco. n = normal del suelo. */
export function slopeFactor(n, dx, dz) {
  const l = Math.hypot(dx, dz);
  if (l < 1e-4 || n.y > 0.9995) return 1;
  const g = -(n.x * dx + n.z * dz) / (l * Math.max(n.y, 0.3)); // pendiente (h/v) hacia donde se anda; + = sube
  return g > 0 ? 1 - 0.5 * Math.min(g, 0.7) : 1 + 0.15 * Math.max(g, -0.7);
}

// un vértice a 1e5 m, donde se llevan los triángulos de lo que se ha movido: ninguna caja ni ningún rayo del mapa llega
const LEJOS = new THREE.BufferGeometry().setAttribute('position', new THREE.BufferAttribute(new Float32Array(3).fill(1e5), 3)).setAttribute('meta', new THREE.BufferAttribute(new Float32Array(2), 2)).setIndex(new THREE.BufferAttribute(new Uint32Array(0), 1));

/** Triángulos de cada objeto suelto dentro de un BVH ya hecho (el árbol los ha cambiado de orden, los vértices no). */
function reparte(bvh, lista, n) {
  const g = bvh.geometry, ix = g.index.array, nt = ix.length / 3, de = new Int16Array(nt), dv = new Int16Array(g.attributes.position.count);
  let v = 0;
  for (const q of lista) { const c = q.attributes.position.count; if (q.userData.suelto >= 0) dv.fill(q.userData.suelto + 1, v, v + c); v += c; }
  const ini = new Int32Array(n + 2);
  for (let t = 0; t < nt; t++) if ((de[t] = dv[ix[t * 3]])) ini[de[t] + 1]++;
  for (let i = 1; i < n + 2; i++) ini[i] += ini[i - 1];
  const tri = new Int32Array(ini[n + 1]), abc = new Uint32Array(tri.length * 3);
  for (let t = 0; t < nt; t++) if (de[t]) { const k = ini[de[t]]++; tri[k] = t; abc[k * 3] = ix[t * 3]; abc[k * 3 + 1] = ix[t * 3 + 1]; abc[k * 3 + 2] = ix[t * 3 + 2]; }
  return { ix, de, ini, tri, abc, lejos: v - 1, consultas: null }; // los de i: tri[ini[i]] … tri[ini[i + 1] − 1]
}

export class CollisionWorld {
  constructor() {
    this._solid = [];
    this._shoot = [];
    this.objects = []; // índice → Object3D de origen
    this._quien = null; // de quién es la consulta en curso
    this.sueltos = null; // objetos que pueden moverse (Sueltos), si el mapa los tiene
    this.objetos = null; // y quien sabe qué hacer con ellos (world/Sueltos.js)
    this._mios = null; // qué triángulos son de cada uno, en cada BVH
    this.agua = null; // el mar (world/sea.js), si el mapa tiene: no choca, pero frena, salpica y se traga las balas
    this._cierres = false; // ¿tiene paredes invisibles de las que solo paran a las personas?
    this.solidBVH = null;
    this.shootBVH = null;
    this.ready = false;
    this.stats = { solidTris: 0, shootTris: 0 };
  }

  /**
   * Registra una malla (o un grupo: se recorren sus mallas hijas).
   * opts: { surface, solid = true, shootable = true, sueltos: por instancia, orden del objeto en Sueltos (−1: fijo) }
   */
  addMesh(object, opts = {}) {
    object.updateWorldMatrix(true, true);
    object.traverse((o) => {
      if (!o.isMesh || !o.geometry) return;
      if (o.isSkinnedMesh) return;
      const surface = opts.surface || o.userData?.surface || 'concrete';
      if (o.isInstancedMesh) {
        const m = new THREE.Matrix4();
        for (let i = 0; i < o.count; i++) {
          o.getMatrixAt(i, m);
          m.premultiply(o.matrixWorld);
          this._push(o.geometry, m, surface, opts, o, opts.sueltos ? opts.sueltos[i] : -1);
        }
      } else {
        this._push(o.geometry, o.matrixWorld, surface, opts, o);
      }
    });
  }

  /** Registra una geometría ya en coordenadas de mundo. */
  addGeometry(geometry, opts = {}) {
    this._push(geometry, null, opts.surface || 'concrete', opts, null);
  }

  _push(geometry, matrix, surface, opts, srcObject, suelto = -1) {
    const solid = opts.solid !== false;
    const shootable = opts.shootable !== false;
    if (!solid && !shootable) return;
    const pos = geometry.getAttribute('position');
    if (!pos) return;
    let g = new THREE.BufferGeometry();
    // Copiar solo posiciones (deinterleave si hace falta)
    const arr = new Float32Array(pos.count * 3);
    for (let i = 0; i < pos.count; i++) {
      arr[i * 3] = pos.getX(i);
      arr[i * 3 + 1] = pos.getY(i);
      arr[i * 3 + 2] = pos.getZ(i);
    }
    g.setAttribute('position', new THREE.BufferAttribute(arr, 3));
    if (geometry.index) {
      g.setIndex(new THREE.BufferAttribute(new Uint32Array(geometry.index.array), 1));
    } else {
      const idx = new Uint32Array(pos.count);
      for (let i = 0; i < idx.length; i++) idx[i] = i;
      g.setIndex(new THREE.BufferAttribute(idx, 1));
    }
    if (geometry.drawRange && geometry.drawRange.count !== Infinity && geometry.index) {
      const { start, count } = geometry.drawRange;
      g.setIndex(new THREE.BufferAttribute(new Uint32Array(geometry.index.array.slice(start, start + count)), 1));
    }
    if (matrix) g.applyMatrix4(matrix);
    const sid = SURFACE_INDEX[surface] ?? 0;
    if (surface === 'cierre') this._cierres = true;
    let oid = 0;
    if (srcObject) {
      oid = this.objects.indexOf(srcObject);
      if (oid === -1) { oid = this.objects.length; this.objects.push(srcObject); }
    }
    const meta = new Float32Array(pos.count * 2);
    for (let i = 0; i < pos.count; i++) { meta[i * 2] = sid; meta[i * 2 + 1] = oid; }
    g.setAttribute('meta', new THREE.BufferAttribute(meta, 2));
    if (suelto >= 0) { g.userData.suelto = suelto; this.sueltos.piel[suelto] = surface; }
    if (solid) this._solid.push(g);
    if (shootable) this._shoot.push(g);
  }

  finalize() {
    this._mios = [];
    const build = (list) => {
      if (!list.length) return null;
      if (this.sueltos) list.push(LEJOS.clone());
      const merged = list.length === 1 ? list[0] : mergeGeometries(list, false);
      if (!merged) throw new Error('CollisionWorld: no se pudieron fusionar las geometrías');
      const bvh = new MeshBVH(merged, { maxLeafSize: 8, strategy: 0 /* CENTER, rápido de construir */ });
      if (this.sueltos) this._mios.push(reparte(bvh, list, this.sueltos.n));
      return bvh;
    };
    const t0 = performance.now();
    this.solidBVH = build(this._solid);
    // Si las listas son idénticas reutilizamos el mismo BVH
    const same = this._solid.length === this._shoot.length && this._solid.every((g, i) => g === this._shoot[i]);
    this.shootBVH = same ? this.solidBVH : build(this._shoot);
    this.stats.solidTris = this.solidBVH ? this.solidBVH.geometry.index.count / 3 : 0;
    this.stats.shootTris = this.shootBVH ? this.shootBVH.geometry.index.count / 3 : 0;
    this._solid = [];
    this._shoot = [];
    this._listo();
    this.ready = true;
    console.info(`[collision] BVH listo en ${(performance.now() - t0).toFixed(0)} ms (${this.stats.solidTris} tris sólidos, ${this.stats.shootTris} disparables)`);
  }

  _listo() {
    this._solidas = this.solidBVH && new Consultas(this.solidBVH);
    this._tiros = this.shootBVH === this.solidBVH ? this._solidas : this.shootBVH && new Consultas(this.shootBVH);
    for (const m of this._mios || []) for (const c of [this._solidas, this._tiros]) if (c?.vale && c.i === m.ix) { c.deSuelto = m.de; m.consultas = c; }
  }

  /** El objeto suelto i deja su sitio: sus triángulos se van lejos (sin tocar el árbol) hasta que `posa` los devuelva. */
  alza(i) { for (const m of this._mios) { for (let k = m.ini[i]; k < m.ini[i + 1]; k++) { const t = m.tri[k] * 3; m.ix[t] = m.ix[t + 1] = m.ix[t + 2] = m.lejos; } if (m.consultas) m.consultas.vez++; } }
  posa(i) { for (const m of this._mios) { for (let k = m.ini[i]; k < m.ini[i + 1]; k++) { const t = m.tri[k] * 3; m.ix[t] = m.abc[k * 3]; m.ix[t + 1] = m.abc[k * 3 + 1]; m.ix[t + 2] = m.abc[k * 3 + 2]; } if (m.consultas) m.consultas.vez++; } }

  clear() {
    this._solidas = this._tiros = this.sueltos = this.objetos = this._mios = this.agua = null;
    this.solidBVH?.geometry?.dispose();
    if (this.shootBVH !== this.solidBVH) this.shootBVH?.geometry?.dispose();
    this.solidBVH = this.shootBVH = null;
    this._cierres = false;
    this._solid = [];
    this._shoot = [];
    this.objects = [];
    this.ready = false;
  }

  _metaOf(bvh, faceIndex) {
    const geo = bvh.geometry;
    const vi = geo.index.getX(faceIndex * 3);
    const meta = geo.getAttribute('meta');
    return { surface: SURFACES[meta.getX(vi)] || 'concrete', object: this.objects[meta.getY(vi)] || null };
  }

  /** _ray contra uno de los dos BVH: choque más cercano { distance, point, normal, faceIndex } (se reutiliza: copiar lo que se guarde) o null. */
  _choque(bvh, rapidas, far) {
    if (rapidas.vale) return rapidas.primero(_ray, far);
    const hit = bvh.raycastFirst(_ray, THREE.DoubleSide, 0, far);
    if (hit) hit.normal = hit.face.normal;
    return hit;
  }

  /** Triángulos sólidos que tocan una caja, seguidos en un vector (ver Consultas.cercanos), o null si hay que preguntar al BVH. */
  cercanos(caja) { return this._solidas?.vale ? this._solidas.cercanos(caja.min, caja.max) : null; }

  /** Lo mismo sin los objetos que pueden moverse. */
  fijos(caja) { return this._solidas?.vale ? this._solidas.fijos(caja.min, caja.max) : null; }

  /** ¿Hay mapa (sin contar los objetos sueltos) entre a y b? Para lo que empuja una explosión: con lo que paran las balas, como en Combat.explode. */
  tapaMapa(a, b) {
    _dir.set(b.x - a.x, b.y - a.y, b.z - a.z);
    const l = _dir.length();
    if (l < 0.1 || !this._tiros?.vale) return false;
    _ray.origin.copy(a);
    _ray.direction.copy(_dir.divideScalar(l));
    return this._tiros.tapado(_ray, l - 0.05, this._tiros.deSuelto);
  }

  /**
   * Primer choque de un rayo con el mapa, sin los objetos sueltos: { distance, point, normal } (se reutiliza) o null. Con lo que paran las balas, que
   * es lo que se ve: en la Calle del Sol las losas de los balcones no están en el mundo sólido. `solido`: con lo que para a las personas.
   */
  rayoMapa(origin, dir, maxDist, solido = false) {
    const c = solido ? this._solidas : this._tiros;
    if (!c?.vale) return null;
    _ray.origin.copy(origin);
    _ray.direction.copy(dir);
    const h = c.primero(_ray, maxDist, c.deSuelto);
    if (h && h.normal.dot(dir) > 0) h.normal.negate();
    return h;
  }

  /**
   * Rayo contra el mundo disparable. dir debe estar normalizado. `suelto`: número del objeto que puede moverse al que ha dado, o −1.
   * movidos = false: sin contar lo que ya no está en su sitio (nadie trepa a una mesa volcada).
   */
  raycast(origin, dir, maxDist = 1000, { solid = false, movidos = true, cierres = false } = {}) {
    const bvh = solid ? this.solidBVH : this.shootBVH;
    if (!bvh) return null;
    _ray.origin.copy(origin);
    _ray.direction.copy(dir);
    const rapidas = solid ? this._solidas : this._tiros;
    let hit = this._choque(bvh, rapidas, maxDist), pasado = 0;
    if (solid && this._cierres && !cierres) {
      while (hit && hit.distance + pasado <= maxDist && this._metaOf(bvh, hit.faceIndex).surface === 'cierre') { // sigue desde el otro lado de la pared
        pasado += hit.distance + 1e-3;
        _ray.origin.copy(origin).addScaledVector(dir, pasado);
        _ray.direction.copy(dir);
        hit = this._choque(bvh, rapidas, maxDist - pasado);
      }
      if (hit) hit.distance += pasado;
    }
    const hay = hit && hit.distance <= maxDist;
    const s = movidos && this.sueltos?.nm ? this.sueltos.rayo(origin, dir, hay ? hit.distance : maxDist) : null;
    if (s) return { point: new THREE.Vector3().copy(s.point), normal: new THREE.Vector3().copy(s.normal), distance: s.distance, surface: this.sueltos.piel[s.i], object: null, suelto: s.i };
    if (!hay) return null;
    const normal = hit.normal.clone();
    if (normal.dot(dir) > 0) normal.negate();
    const meta = this._metaOf(bvh, hit.faceIndex);
    return { point: hit.point.clone(), normal, distance: hit.distance, surface: meta.surface, object: meta.object, suelto: rapidas.deSuelto ? rapidas.deSuelto[hit.faceIndex] - 1 : -1 };
  }

  lineOfSight(a, b) {
    if (!this.shootBVH) return true;
    _dir.subVectors(b, a);
    const dist = _dir.length();
    if (dist < 1e-4) return true;
    _dir.divideScalar(dist);
    _ray.origin.copy(a);
    _ray.direction.copy(_dir);
    if (this.sueltos?.nm && this.sueltos.rayo(a, _dir, dist - 0.02)) return false;
    if (this._tiros.vale) return !this._tiros.tapado(_ray, dist - 0.02);
    const hit = this.shootBVH.raycastFirst(_ray, THREE.DoubleSide, 0, dist);
    return !hit || hit.distance >= dist - 0.02;
  }

  groundHeight(x, z, fromY = 200, maxDist = 400) {
    if (!this.solidBVH) return null;
    _ray.origin.set(x, fromY, z);
    _ray.direction.set(0, -1, 0);
    const hit = this._choque(this.solidBVH, this._solidas, maxDist);
    return hit ? hit.point.y : null;
  }

  /**
   * Resuelve la penetración de una cápsula (segmento start-end + radio) contra el mundo sólido.
   * Modifica start/end in situ y devuelve el desplazamiento aplicado y la normal media de contacto.
   * walk: personaje andando. El suelo transitable empuja solo en vertical (el empuje según la normal lo haría
   * resbalar cuesta abajo y frenar al subir); la normal de ese suelo queda en _groundAcc.
   */
  resolveCapsule(start, end, radius, outNormal = null, walk = false) {
    if (!this.solidBVH) return 0;
    _seg.start.copy(start);
    _seg.end.copy(end);
    _start0.copy(start);
    _box.makeEmpty();
    _box.expandByPoint(_seg.start);
    _box.expandByPoint(_seg.end);
    _box.min.addScalar(-radius);
    _box.max.addScalar(radius);
    _normalAcc.set(0, 0, 0);
    _groundAcc.set(0, 0, 0);
    let contacts = 0;
    if (this._solidas.vale) contacts = this._solidas.empuja(_seg, radius, walk, _normalAcc, _groundAcc, WALK_Y, this._quien);
    else this.solidBVH.shapecast({
      intersectsBounds: (box) => box.intersectsBox(_box),
      intersectsTriangle: (tri) => {
        const distance = tri.closestPointToSegment(_seg, _triPoint, _capPoint);
        if (distance < radius) {
          const depth = radius - distance;
          _dir.subVectors(_capPoint, _triPoint);
          if (_dir.lengthSq() < 1e-12) tri.getNormal(_dir);
          else _dir.normalize();
          if (walk && _dir.y > WALK_Y) {
            const up = depth / _dir.y;
            _seg.start.y += up;
            _seg.end.y += up;
            _groundAcc.add(_dir);
          } else {
            _seg.start.addScaledVector(_dir, depth);
            _seg.end.addScaledVector(_dir, depth);
          }
          _normalAcc.add(_dir);
          contacts++;
        }
      },
    });
    start.copy(_seg.start);
    end.copy(_seg.end);
    if (outNormal) {
      if (contacts) outNormal.copy(_normalAcc).normalize();
      else outNormal.set(0, 0, 0);
    }
    return contacts;
  }

  /** Atajo del contrato: mueve una cápsula {start, end, radius} con delta y devuelve el delta corregido. */
  capsuleMove(capsule, delta) {
    const s = capsule.start.clone().add(delta);
    const e = capsule.end.clone().add(delta);
    const n = new THREE.Vector3();
    this._quien = null;
    this.resolveCapsule(s, e, capsule.radius, n);
    const corrected = s.sub(capsule.start);
    return { delta: corrected, onGround: n.y > 0.55, groundNormal: n };
  }

  /** Movimiento de personaje, con los objetos sueltos: aparta lo ligero y no se mete en lo pesado que ya no está en su sitio. */
  moveCharacter(position, velocity, dt, op = {}) {
    const S = this.sueltos, { radius = 0.34, height = 1.78 } = op;
    if (S) S.pasa(position, velocity, radius, height);
    const x0 = position.x, y0 = position.y, z0 = position.z, baja = -velocity.y * dt;
    const res = this._mueve(position, velocity, dt, op);
    // En una rendija más estrecha que la persona (un camión contra una barandilla), lo que empuja por un lado puede meterla en lo del
    // otro, y se queda encerrada dentro. Su eje no cruza nunca una cara maciza: si la ha cruzado, no avanza.
    const dx = position.x - x0, dy = position.y - y0, dz = position.z - z0, l = Math.hypot(dx, dy, dz);
    if (l > 1e-4 && Math.abs(dx) + Math.abs(dz) > 1e-5 && this.rayoMapa(_s.set(x0, y0 + height / 2, z0), _e.set(dx / l, dy / l, dz / l), l, true)) {
      position.x = x0;
      position.z = z0;
      velocity.x = velocity.z = 0;
      res.hitWall = true;
    }
    // Acuñado entre dos cosas que lo sujetan en el aire, la caída se iba acumulando hasta atravesar el suelo. El suelo que corta su eje lo para,
    // y si cuelga sin bajar a un palmo de él, está de pie. Solo en los mapas con cierres: en los demás, todo como estaba.
    if (this._cierres && !res.onGround && baja > 0 && position.y <= y0) {
      const cadera = y0 + height / 2, cuelga = y0 - position.y < baja * 0.25 ? 0.08 : 0;
      const g = this.rayoMapa(_s.set(position.x, cadera, position.z), _e.set(0, -1, 0), cadera - position.y + cuelga, true);
      if (g && g.normal.y > 0.6) {
        position.y = Math.max(position.y, cadera - g.distance);
        velocity.y = 0;
        res.onGround = true;
        res.groundNormal.copy(g.normal);
      }
    }
    if (S?.nm && S.choca(position, radius, height, 30, dt)) {
      res.hitWall = true;
      _s.set(position.x, position.y + radius, position.z); // y que al apartarlo no acabe dentro de una pared
      _e.set(position.x, position.y + Math.max(radius, height - radius), position.z);
      this.resolveCapsule(_s, _e, radius, null, true);
      position.set(_s.x, _s.y - radius, _s.z);
    }
    return res;
  }

  /**
   * Movimiento de personaje (jugador y bots). position = pies. Modifica position y velocity.
   * Devuelve { onGround, groundNormal, hitCeiling, hitWall, step }: groundNormal es la del suelo transitable (hacia
   * arriba si no lo hay) y step lo que ha subido de golpe por un escalón (m).
   */
  _mueve(position, velocity, dt, { radius = 0.34, height = 1.78, substeps = 4, stickToGround = true, wasOnGround = false, stepHeight = 0.42 } = {}) {
    const res = { onGround: false, groundNormal: new THREE.Vector3(0, 1, 0), hitCeiling: false, hitWall: false, step: 0 };
    this._quien = position; // las consultas de este personaje comparten los triángulos que tiene alrededor
    if (!this.solidBVH) {
      position.addScaledVector(velocity, dt);
      if (position.y < 0) { position.y = 0; velocity.y = Math.max(0, velocity.y); res.onGround = true; }
      return res;
    }
    const n = new THREE.Vector3();
    const start = new THREE.Vector3();
    const end = new THREE.Vector3();
    const h = dt / substeps;
    const x0 = position.x, z0 = position.z;
    const vx0 = velocity.x, vz0 = velocity.z;
    let touching = false; // ¿acaba el último paso apoyado en el suelo?
    for (let i = 0; i < substeps; i++) {
      position.addScaledVector(velocity, h);
      start.set(position.x, position.y + radius, position.z);
      end.set(position.x, position.y + Math.max(radius, height - radius), position.z);
      const contacts = this.resolveCapsule(start, end, radius, n, true);
      touching = false;
      const corrected = _v.set(start.x, start.y - radius, start.z);
      const push = corrected.clone().sub(position);
      position.copy(corrected);
      if (contacts) {
        // Suelo: empuje hacia arriba relevante
        if (push.y > Math.abs(h * velocity.y) * 0.25 + 1e-5 || n.y > 0.6) {
          if (n.y > 0.5) {
            res.onGround = true;
            touching = true;
            if (_groundAcc.y > 0) res.groundNormal.copy(_groundAcc).normalize();
            if (velocity.y < 0) velocity.y = 0;
          }
        }
        if (n.y < -0.5 && velocity.y > 0) { velocity.y = 0; res.hitCeiling = true; }
        // Eliminar la componente de la velocidad que entra en la superficie (paredes)
        if (Math.abs(n.y) < 0.5) {
          const horiz = _dir.set(n.x, 0, n.z);
          if (horiz.lengthSq() > 1e-6) {
            horiz.normalize();
            const vn = velocity.x * horiz.x + velocity.z * horiz.z;
            if (vn < 0) { velocity.x -= horiz.x * vn; velocity.z -= horiz.z * vn; res.hitWall = true; }
          }
        }
      }
    }
    // Escalón: andando por el suelo, algo bajo corta el paso (la cápsula sola solo remonta unos 20 cm). Se busca la
    // altura a la que descansaría la cápsula un paso más allá: la semiesfera rueda por el canto y la subida es continua,
    // con cualquier huella y a cualquier frecuencia de imagen.
    if (wasOnGround && stepHeight > 0 && velocity.y <= 0 && !res.hitCeiling) {
      const wl = Math.hypot(vx0, vz0) * dt;
      if (wl > 1e-4 && ((position.x - x0) * vx0 + (position.z - z0) * vz0) * dt / wl < wl * 0.9) {
        const ux = (vx0 * dt) / wl, uz = (vz0 * dt) / wl;
        _probe.set(x0 + ux * wl, position.y, z0 + uz * wl);
        // Solo si hay suelo andable por encima de los pies al alcance (una pared inclinada no se escala). Se busca hacia lo
        // que frena, que en diagonal no es hacia donde se anda.
        const bx = _probe.x - position.x, bz = _probe.z - position.z, bl = Math.hypot(bx, bz) || 1;
        const ledge = Math.max(this._ledgeAhead(_probe, bx / bl, bz / bl, radius, stepHeight), this._ledgeAhead(_probe, ux, uz, radius, stepHeight));
        if (ledge > 0) {
          let top = this._lowestFree(_probe, position.y, stepHeight, radius, height);
          if (top === null) { // rozando además una pared: a la altura del peldaño, se resbala por ella
            start.set(_probe.x, position.y + ledge + 0.01 + radius, _probe.z);
            end.set(_probe.x, position.y + ledge + 0.01 + Math.max(radius, height - radius), _probe.z);
            this.resolveCapsule(start, end, radius);
            this.resolveCapsule(start, end, radius);
            _probe.set(start.x, position.y, start.z);
            const gain = ((_probe.x - position.x) * ux + (_probe.z - position.z) * uz) / wl;
            if (gain > 0.1) top = this._lowestFree(_probe, position.y, stepHeight, radius, height);
          }
          if (top !== null) {
            _probe.y = top;
            res.step = top - position.y;
            position.copy(_probe);
            velocity.set(vx0, 0, vz0);
            res.onGround = true;
            res.hitWall = false;
            return res;
          }
        }
      }
    }
    // Pegarse al suelo al bajar escalones / rampas (también si el apoyo se ha perdido a mitad del fotograma: corriendo
    // cuesta abajo la cápsula quedaría en el aire y volvería a caer al siguiente, y la cámara vibraría)
    if (stickToGround && wasOnGround && !touching && velocity.y <= 0) {
      _ray.origin.set(position.x, position.y + 0.3, position.z);
      _ray.direction.set(0, -1, 0);
      const hit = this._choque(this.solidBVH, this._solidas, 0.3 + 0.45);
      if (hit && Math.abs(hit.normal.y) > 0.6) {
        // altura de reposo: en una cuesta la cápsula apoya de lado y su punto más bajo queda algo por encima del suelo;
        // al bajar un escalón rueda por el canto en vez de hundirse en él (saldría despedida al fotograma siguiente)
        const rest0 = hit.point.y + radius * (1 / Math.abs(hit.normal.y) - 1);
        const rest = rest0 < position.y ? this._lowestFree(position, rest0, position.y - rest0, radius, height) ?? position.y : position.y;
        if (rest < position.y) position.y = rest;
        velocity.y = 0;
        res.onGround = true;
        res.groundNormal.copy(hit.normal);
        if (res.groundNormal.y < 0) res.groundNormal.negate();
      }
    }
    return res;
  }

  /** ¿Cabe una cápsula de esta altura aquí? (para levantarse de agachado) */
  /** Altura sobre pos.y del suelo andable más alto (a menos de `up`) bajo el frente de la cápsula colocada en `pos`; 0 si no hay. */
  _ledgeAhead(pos, ux, uz, radius, up) {
    _ray.direction.set(0, -1, 0);
    let best = 0;
    for (const f of LEDGE_SAMPLES) {
      _ray.origin.set(pos.x + ux * f * radius, pos.y + up + 0.02, pos.z + uz * f * radius);
      const hit = this._choque(this.solidBVH, this._solidas, up + 0.017);
      if (hit && Math.abs(hit.normal.y) > WALK_Y) best = Math.max(best, hit.point.y - pos.y);
    }
    return best;
  }

  /** Cota más baja entre y0 e y0 + up a la que la cápsula queda libre en (pos.x, pos.z), con 3 mm de margen; null si no cabe. */
  _lowestFree(pos, y0, up, radius, height) {
    const free = (y) => {
      _s0.set(pos.x, y + radius, pos.z);
      _s.copy(_s0);
      _e.set(pos.x, y + Math.max(radius, height - radius), pos.z);
      this.resolveCapsule(_s, _e, radius - 0.003);
      return _s.distanceToSquared(_s0) < 1e-8;
    };
    if (free(y0) || up <= 0) return y0;
    // a tramos: bajo un dintel puede caber un poco más arriba y no a la altura máxima
    let lo = y0, hi = null;
    for (let k = 1; k <= 6 && hi === null; k++) {
      const y = y0 + (up * k) / 6;
      if (free(y)) hi = y; else lo = y;
    }
    if (hi === null) return null;
    for (let i = 0; i < 5; i++) {
      const m = (lo + hi) / 2;
      if (free(m)) hi = m; else lo = m;
    }
    return hi;
  }

  capsuleFits(position, radius, height) {
    if (!this.solidBVH) return true;
    const s = new THREE.Vector3(position.x, position.y + radius + 0.02, position.z);
    const e = new THREE.Vector3(position.x, position.y + height - radius, position.z);
    const s0 = s.clone();
    this._quien = this._solidas.zonas?.has(position) ? position : null;
    this.resolveCapsule(s, e, radius * 0.95);
    return s.distanceToSquared(s0) < 1e-6;
  }

  /** Superficie bajo un punto (para pasos). */
  surfaceBelow(position, maxDist = 0.6) {
    if (!this.solidBVH) return 'concrete';
    _ray.origin.set(position.x, position.y + 0.2, position.z);
    _ray.direction.set(0, -1, 0);
    const hit = this._choque(this.solidBVH, this._solidas, maxDist + 0.2);
    if (!hit) return null;
    return this._metaOf(this.solidBVH, hit.faceIndex).surface;
  }
}
