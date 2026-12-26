// Sombras del sol en cascada, con penumbra real y solo el trabajo necesario.
//
// Sustituye a CSMShadowNode de three. Diferencias:
//  - Reparto en metros: la primera capa llega a 6 m y tiene puntos de menos de 1 cm (con el reparto de three, 3 cm). La última
//    es FIJA y cubre todo lo que da sombra en el mapa: no baila al girar y no hay distancia a la que desaparezcan las sombras.
//  - Encuadre por esfera y según el zoom: al mirar por un visor las capas se estrechan y la sombra lejana gana definición.
//  - Las capas lejanas no se dibujan en todos los fotogramas (`EVERY`), salvo que la cámara se salga de lo ya dibujado.
//  - Penumbra: el sol mide medio grado, así que el borde de una sombra se ensancha con la distancia a lo que la proyecta. Se
//    busca a qué distancia está el objeto que tapa y se filtra con ese radio. El ruido lo resuelve el antialias temporal.
//  - El sesgo contra el «acné» se calcula con el plano real de la superficie y el centro exacto de cada punto del mapa: 1-5 cm en
//    vez de 12-50, así que las sombras nacen pegadas al objeto.
//
// Mantiene lo que usan los demás de CSMShadowNode: `camera`, `updateFrustums()`, `lights`, `_shadowNodes`, `dispose()`.
import * as THREE from 'three/webgpu';
import { CAPA_CERCA, CAPA_MEDIA, CAPA_LEJOS } from './ShadowProxies.js';
import {
  Fn, If, Loop, float, vec2, vec4, ivec2, int, uniform, property, renderGroup, texture, positionView, positionWorld, dFdx, dFdy, cross,
  dot, exp, floor, clamp, max, min, screenCoordinate, interleavedGradientNoise, vogelDiskSample,
} from 'three/tsl';
import { comun } from './comun.js';

const SPLITS = { 2: [14], 3: [9, 32], 4: [6, 18, 50] }; // m, hasta dónde llega cada capa móvil
const EVERY = { 2: [1, 3], 3: [1, 2, 4], 4: [1, 1, 2, 4] }; // fotogramas entre dos dibujos de cada capa
const HIP_TAN = Math.tan((75 / 2) * (Math.PI / 180)); // campo de visión normal: con más zoom, las capas llegan más lejos
const MARGIN = 80; // m por encima de la zona iluminada en los que se buscan objetos que den sombra
const SLACK = 0.07; // parte de más en las capas que no se dibujan siempre: lo que puede moverse la cámara entre dibujos

const slopeP = /*@__PURE__*/ property('vec2', 'sunSlope'); // inclinación de la superficie vista desde el sol (m de fondo por m)
const leafP = /*@__PURE__*/ property('float', 'sunLeaf'); // luz que pasa a través de una hoja (0 en lo que no es follaje)
/**
 * Plano real del triángulo (sin normalizar) de los materiales con recorte (hojas, mallas, rejas). Las derivadas de un píxel cuyo vecino
 * se ha recortado salen mal, y el canto de cada hoja se veía ribeteado de sol: materialPatches.js lo guarda ANTES del recorte.
 */
export const faceP = /*@__PURE__*/ property('vec3', 'sunFace');
export const hasCutout = (m) => !!m && (m.alphaTest > 0 || !!m.alphaTestNode || !!m.maskNode);

const phiP = /*@__PURE__*/ property('float', 'sunPhi'); // giro de la rejilla de muestras en este píxel

const _dir = new THREE.Vector3(), _up = new THREE.Vector3(0, 1, 0), _zero = new THREE.Vector3(), _c = new THREE.Vector3(), _v = new THREE.Vector3();
const _B = new THREE.Matrix4(), _BI = new THREE.Matrix4();

class CascadeLight extends THREE.Object3D {
  constructor() { super(); this.target = new THREE.Object3D(); this.castShadow = true; }
}

class SunShadowNode extends THREE.ShadowNode {
  /** Lo quieto se dibuja fundido (ShadowProxies.js), si el mapa trae siluetas. */
  renderShadow(frame) {
    const s = this.siluetas?.();
    if (s) s.con(() => super.renderShadow(frame)); else super.renderShadow(frame);
  }
}

/** Capa que se lee sin comparación de la gráfica: hace falta la profundidad tal cual para medir la distancia al objeto. */
class RawShadowNode extends SunShadowNode {
  setupRenderTarget(shadow, builder) {
    const r = super.setupRenderTarget(shadow, builder);
    r.depthTexture.compareFunction = null;
    return r;
  }

  setupShadow(builder) {
    const n = super.setupShadow(builder);
    const t = this.shadowMap.depthTexture;
    t.minFilter = t.magFilter = THREE.NearestFilter; // three pone Linear, que sin comparación deja la textura incompleta
    return n;
  }
}

export class SunShadows extends THREE.ShadowBaseNode {
  /**
   * @param {THREE.DirectionalLight} sun
   * @param {{cascades:number, size:number, soft?:boolean, search?:number, taps?:number, noise?:boolean}} o
   *   soft: penumbra real (necesita antialias temporal); search y taps: muestras para buscar el objeto y para filtrar
   */
  constructor(sun, o) {
    super(sun);
    this.camera = null;
    this.cascades = o.cascades;
    this.o = { soft: true, search: 7, taps: 10, ...o };
    this.lights = [];
    this._shadowNodes = [];
    this.list = [];
    this.casters = null; // Box3 de lo que da sombra (setCasters)
    this.siluetas = null; // ShadowProxies del mapa (setSiluetas)
    this.stagger = true;
    this._fid = -1;
    this._tick = 0;
    this._force = true;
    this._ld = new THREE.Vector3();
    this.softness = comun(0.0085); // tangente del radio del sol; el real es 0,0047 y se exagera algo por la bruma
    this.leaf = comun(0.3);
    this._splits = new THREE.Vector4(1e6, 1e6, 1e6, 1e6);
    this._axX = new THREE.Vector3();
    this._axY = new THREE.Vector3();
    this._axZ = new THREE.Vector3();
    this._noise = 0;
    const up = (v, type) => uniform(v, type).setGroup(renderGroup);
    this.u = {
      splits: up(this._splits), x: up(this._axX), y: up(this._axY), z: up(this._axZ),
      noise: uniform(0).setGroup(renderGroup).onRenderUpdate(() => this._noise),
    };
  }

  /** Zona que ocupa en el mundo lo que da sombra: fija el encuadre de la última capa. */
  setCasters(box) {
    this.casters = box && !box.isEmpty() ? box.clone() : null;
    this._force = true;
  }

  /** Mallas fundidas de lo que está quieto. */
  setSiluetas(s) { this.siluetas = s; this._force = true; }

  /** Compatibilidad con CSMShadowNode: la cámara ha cambiado, hay que volver a encuadrarlo todo. */
  updateFrustums() { this._force = true; }

  _init({ camera }) {
    this.camera ??= camera;
    const n = this.cascades;
    for (let i = 0; i < n; i++) {
      const light = new CascadeLight();
      light.name = `sol, capa ${i}`;
      const s = this.shadow.clone();
      s.shadowNode = undefined;
      s.bias = 0;
      s.normalBias = 0;
      s.autoUpdate = false;
      s.needsUpdate = true;
      s.camera.userData.cascade = i;
      s.camera.userData.fit = 0;
      s.camera.layers.enable(i === n - 1 ? CAPA_LEJOS : i === n - 2 && n > 2 ? CAPA_MEDIA : CAPA_CERCA);
      light.shadow = s;
      const data = new THREE.Vector4(1, 1, 1, 0); // ancho y alto en metros, fondo en metros, sesgo en metros
      const c = { i, light, shadow: s, data, center: new THREE.Vector2(1e9, 1e9), w: 0, every: EVERY[n][i], fixed: i === n - 1 };
      if (this.o.soft) {
        const u = uniform(data).setGroup(renderGroup);
        s.filterNode = (a) => this._filter(c, u, a);
      }
      this.list.push(c);
      this.lights.push(light);
      const nodo = this.o.soft ? new RawShadowNode(light, s) : new SunShadowNode(light, s);
      nodo.siluetas = () => this.siluetas;
      this._shadowNodes.push(nodo);
    }
  }

  // ------------------------------------------------------------------ sombreador
  /** Parte iluminada (0-1) según el mapa de una capa. a.shadowCoord: uv y profundidad, con 0 en el lado del sol. */
  _filter(c, u, { depthTexture, shadowCoord }) {
    const size = float(this.o.size);
    const near = !c.fixed && c.i < Math.max(1, this.cascades - 2); // solo de cerca se nota la penumbra
    const N = this.o.search, M = near ? this.o.taps : Math.ceil(this.o.taps * 0.6);
    const uvm = shadowCoord.xy.mul(size).toVar(); // en puntos del mapa
    const perM = vec2(size).div(u.xy).toConst(); // puntos por metro
    const texel = float(1).div(min(perM.x, perM.y)).toConst(); // m
    const z = shadowCoord.z;
    const bias = u.w.div(u.z);
    // profundidad guardada en el punto que cae a `off` metros, y si ese punto tapa el sol a nuestra superficie
    const tap = (off) => {
      const q = floor(uvm.add(off.mul(perM))).clamp(0, this.o.size - 1).toVar();
      const d = texture(depthTexture).load(ivec2(q)).x.toVar();
      const m = q.add(0.5).sub(uvm).div(perM); // del punto que miramos al centro exacto del que se ha leído
      const ref = z.add(slopeP.x.mul(m.x).sub(slopeP.y.mul(m.y)).div(u.z)).sub(bias);
      return { d, hit: d.lessThan(ref) };
    };
    const filtro = (r) => {
      const lit = float(0).toVar();
      Loop({ start: int(0), end: int(M), type: 'int', condition: '<' }, ({ i }) => {
        const { hit } = tap(vogelDiskSample(float(i), float(M), phiP).mul(r));
        lit.addAssign(hit.select(0, 1));
      });
      return lit.div(M);
    };
    // Hojas: el sol atraviesa las de su propia copa. Lo que tapa a pocos palmos es otra hoja y deja pasar parte de la luz; lo que
    // tapa a metros es una pared y no pasa nada.
    const trasluz = (out, dist) => If(leafP.greaterThan(0), () => { out.assign(max(out, leafP.mul(exp(dist.mul(-1.6))))); });
    if (!near) {
      const lit = filtro(texel.mul(1.15)).toVar();
      trasluz(lit, z.sub(tap(vec2(0)).d).mul(u.z).max(0));
      return lit;
    }
    const out = float(1).toVar();
    const R = max(this.softness.mul(16), texel.mul(1.5)).toConst(); // hasta 16 m entre el objeto y su sombra
    const sum = float(0).toVar(), cnt = float(0).toVar();
    Loop({ start: int(0), end: int(N), type: 'int', condition: '<' }, ({ i }) => {
      const { d, hit } = tap(vogelDiskSample(float(i), float(N), phiP).mul(R));
      If(hit, () => { sum.addAssign(d); cnt.addAssign(1); });
    });
    If(cnt.greaterThan(0.5), () => {
      const dist = z.sub(sum.div(cnt)).mul(u.z).max(0).toConst(); // m entre la superficie y lo que la tapa
      If(cnt.greaterThan(N - 0.5), () => { out.assign(0); }).Else(() => {
        out.assign(filtro(clamp(dist.mul(this.softness), texel.mul(0.9), R)));
      });
      trasluz(out, dist);
    });
    return out;
  }

  build(builder) {
    builder.addSequentialNode(this); // antes que las capas: su updateBefore() decide cuáles se dibujan
    return super.build(builder);
  }

  setup(builder) {
    if (!this.list.length) this._init(builder); // la cámara puede haberla puesto ya la captura de sondas
    const { u } = this;
    const n = this.cascades;
    return Fn((b) => {
      this.setupShadowPosition(b);
      const hoja = b.material?.isFoliageMaterial ? b.material.foliageParams?.leafK ?? 1 : 0; // 0 en tronco, fruta y maceta
      leafP.assign(this.leaf.mul(hoja));
      // plano real del triángulo (no la normal suavizada ni la del relieve), visto desde el sol
      const g = (hasCutout(b.material) ? faceP : cross(dFdx(positionWorld), dFdy(positionWorld))).toVar();
      const nz = dot(g, u.z).toVar();
      nz.assign(nz.abs().max(g.length().mul(0.12)).mul(nz.lessThan(0).select(-1, 1)));
      slopeP.assign(vec2(dot(g, u.x), dot(g, u.y)).div(nz));
      const len = slopeP.length().max(1e-4).toConst();
      slopeP.assign(slopeP.mul(min(len, 6).div(len)));
      const ign = interleavedGradientNoise(screenCoordinate.xy.add(u.noise.mul(5.588238))).toConst();
      phiP.assign(ign.mul(6.28318530718));
      // el paso de una capa a otra se difumina repartiendo los píxeles entre las dos: así solo se evalúa una
      const fade = this.o.soft ? 0.14 : 0.03;
      const zv = positionView.z.negate().mul(ign.mul(17.31).fract().sub(0.5).mul(fade).add(1)).toConst();
      const out = float(1).toVar('sunLit');
      const rama = (i) => () => { out.assign(this._shadowNodes[i]); };
      const s = [u.splits.x, u.splits.y, u.splits.z];
      let cadena = If(zv.lessThan(s[0]), rama(0));
      for (let i = 1; i < n - 1; i++) cadena = cadena.ElseIf(zv.lessThan(s[i]), rama(i));
      cadena.Else(rama(n - 1));
      return vec4(out);
    })();
  }

  // ------------------------------------------------------------------ encuadre
  updateBefore(frame) {
    const { light: sun, camera: cam, list } = this;
    if (!cam || !list.length || frame.frameId === this._fid) return;
    this._fid = frame.frameId;
    this._tick++;
    this._noise = this.o.soft ? this._tick % 64 : 0;
    const parent = sun.parent;
    for (const c of list) {
      if (c.light.parent !== parent) { parent.add(c.light.target); parent.add(c.light); }
    }
    _dir.copy(sun.position).sub(sun.target.position).normalize(); // hacia el sol
    if (_dir.distanceToSquared(this._ld) > 1e-10) { this._ld.copy(_dir); this._force = true; }
    _B.lookAt(_dir, _zero, _up);
    _BI.copy(_B).invert();
    _B.extractBasis(this._axX, this._axY, this._axZ);

    const P = cam.projectionMatrix.elements;
    const tx = 1 / P[0], ty = 1 / P[5], k2 = tx * tx + ty * ty;
    const zoom = Math.min(8, Math.max(1, HIP_TAN / ty));
    const base = SPLITS[this.cascades];
    let from = 0;
    for (const c of list) {
      let due = this._force || !this.stagger || (this._tick + c.i) % c.every === 0; // desfasadas: las que no van siempre no caen juntas
      if (c.fixed) {
        if (due) this._fitFixed(c);
      } else {
        const to = base[c.i] * zoom;
        this._splits.setComponent(c.i, to);
        // esfera mínima que contiene el trozo de vista [zn, zf]: no cambia de tamaño al girar
        const zn = from * 0.9, zf = to * 1.08;
        const cz = Math.min(zf, ((zn + zf) / 2) * (1 + k2));
        const r = Math.sqrt((zf - cz) ** 2 + zf * zf * k2);
        _c.set(0, 0, -cz).applyMatrix4(cam.matrixWorld).applyMatrix4(_BI);
        const slack = c.every > 1 ? SLACK : 0;
        const w = 2 * r * (1 + slack);
        if (!due) due = Math.abs(w - c.w) > c.w * 0.01 || Math.max(Math.abs(_c.x - c.center.x), Math.abs(_c.y - c.center.y)) > r * slack;
        if (due) this._fit(c, _c, w, w, _c.z + r + MARGIN, 2 * r + MARGIN);
        from = to;
      }
      if (due) c.shadow.needsUpdate = true;
    }
    this._force = false;
  }

  /** Última capa: encuadre fijo de todo lo que da sombra. Sin zona conocida, 90 m alrededor de la cámara. */
  _fitFixed(c) {
    const b = this.casters;
    if (!b) {
      _c.setFromMatrixPosition(this.camera.matrixWorld).applyMatrix4(_BI);
      this._fit(c, _c, 180, 180, _c.z + 90 + MARGIN, 260);
      return;
    }
    const lo = _v.set(Infinity, Infinity, Infinity), hi = new THREE.Vector3(-Infinity, -Infinity, -Infinity), p = new THREE.Vector3();
    for (let i = 0; i < 8; i++) {
      p.set(i & 1 ? b.max.x : b.min.x, i & 2 ? b.max.y : b.min.y, i & 4 ? b.max.z : b.min.z).applyMatrix4(_BI);
      lo.min(p); hi.max(p);
    }
    _c.set((lo.x + hi.x) / 2, (lo.y + hi.y) / 2, 0);
    this._fit(c, _c, hi.x - lo.x + 2, hi.y - lo.y + 2, hi.z + 2, hi.z - lo.z + 84); // 80 m más allá: la ladera que recibe la sombra sin darla
  }

  /** Coloca la cámara de una capa. center: centro en ejes del sol; top: cota (hacia el sol) desde la que mira; depth: fondo. */
  _fit(c, center, w, h, top, depth) {
    const size = this.o.size;
    const s = c.shadow, sc = s.camera;
    // en pasos de un punto del mapa: las sombras quietas no hormiguean al andar
    const x = Math.round(center.x / (w / size)) * (w / size), y = Math.round(center.y / (h / size)) * (h / size);
    sc.left = -w / 2; sc.right = w / 2; sc.top = h / 2; sc.bottom = -h / 2;
    sc.near = 0; sc.far = depth;
    sc.updateProjectionMatrix();
    sc.userData.fit++;
    const t = Math.max(w, h) / size;
    const bias = this.o.soft ? 0.006 + 0.45 * t : 0.02 + 1.1 * t;
    c.data.set(w, h, depth, bias);
    if (!this.o.soft) { s.bias = -bias / depth; s.normalBias = t; }
    c.w = w;
    c.center.set(center.x, center.y);
    _v.set(x, y, top).applyMatrix4(_B);
    c.light.position.copy(_v);
    c.light.target.position.copy(_v).sub(_dir);
    c.light.updateMatrixWorld();
    c.light.target.updateMatrixWorld();
  }

  dispose() {
    for (const l of this.lights) { l.target.removeFromParent(); l.removeFromParent(); }
    super.dispose();
    this.siluetas = this.casters = null; // el estado de los materiales ya compilados sigue apuntando aquí
  }
}

const _p = new THREE.Vector3();
/**
 * Cuántas de las primeras instancias hay que dibujar en el mapa de sombra de esa cámara. `list` = [{ p:[x,y,z], r }] ordenada de
 * cerca a lejos: así las capas cercanas se saltan de golpe todo lo que queda más allá.
 */
export function shadowPrefix(list, cam) {
  const e = cam.matrixWorldInverse;
  for (let i = list.length - 1; i >= 0; i--) {
    const { p, r } = list[i];
    _p.set(p[0], p[1], p[2]).applyMatrix4(e);
    if (Math.abs(_p.x) < cam.right + r && Math.abs(_p.y) < cam.top + r && -_p.z > cam.near - r && -_p.z < cam.far + r) return i + 1;
  }
  return 0;
}
