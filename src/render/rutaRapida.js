// Ruta rápida de dibujo: lo que está quieto se dibuja sin volver a calcular nada.
//
// three r188 repasa en cada dibujo todo lo que podría haber cambiado (nodos, uniformes, texturas, atributos, estado del pipeline) si el
// material lleva algún nodo propio, si el pase tiene contexto o si escribe la velocidad: aquí, siempre. En una partida son unas 800
// veces por fotograma, casi todas para muros, coches y árboles que no se han movido, y se llevaba la mitad del tiempo del juego.
//
// Cada pareja objeto + pase tiene una ficha. La primera vez, y siempre que cambie algo, el objeto sigue el camino normal de three; si no ha
// cambiado nada desde entonces, se manda dibujar tal cual. Qué se mira para darlo por quieto:
//   · el objeto: matriz de mundo, geometría y versión de sus atributos, material, si recibe sombra
//   · su material: propiedades que leen los sombreadores y estado de mezcla (una vez por fotograma y material)
//   · su sombreador: los uniformes sueltos y las texturas que usa (una vez por pase y sombreador), y lo que es común a todo el pase
//   · la escena: luces, entorno y niebla
// Un objeto con onBeforeRender propio puede cambiar cualquier cosa ahí: sigue el camino normal.
// Los morfos y los atributos dinámicos (partículas) nunca van por aquí.
//
// Si solo cambia lo suyo (se mueve, es un soldado, se funde) va por un camino intermedio: se recalculan sus uniformes y nada más.
//
// `?ruta=0` la quita (para comparar). globalThis.__BDB_RUTA lleva la cuenta de dibujos rápidos y normales.
import * as THREE from 'three/webgpu';
import { modelNormalMatrix, modelWorldMatrixInverse, materialEnvIntensity, materialEnvRotation, materialRefractionRatio } from 'three/tsl';

// Los avisos por objeto cuya función no pide nada (matriz de una textura, por ejemplo) no dependen del objeto: se apunta al crearlos.
const { onObjectUpdate } = THREE.Node.prototype;
const sinArgumentos = new WeakSet();
THREE.Node.prototype.onObjectUpdate = function (f) {
  if (f.length === 0) sinArgumentos.add(this);
  return onObjectUpdate.call(this, f);
};
// Cambiar un atributo (o el índice) de una geometría por otro no toca ninguna versión de three: se cuenta aquí.
const G = THREE.BufferGeometry.prototype;
for (const m of ['setAttribute', 'deleteAttribute', 'setIndex']) {
  const f = G[m];
  G[m] = function (...a) { this.cambiosAtributos = (this.cambiosAtributos | 0) + 1; return f.apply(this, a); };
}
// Mientras no se marque ningún atributo como cambiado no hace falta mirar las versiones de los de cada objeto.
let movidos = 0;
for (const C of [THREE.BufferAttribute, THREE.InterleavedBuffer]) {
  Object.defineProperty(C.prototype, 'needsUpdate', { configurable: true, set(v) { if (v === true) { this.version++; if (this.usage !== THREE.DynamicDrawUsage) movidos++; } } });
}

const DE_OBJETO = new Set([modelNormalMatrix, modelWorldMatrixInverse]);
const DE_MATERIAL = new Set([materialEnvIntensity, materialEnvRotation, materialRefractionRatio]);
const { onBeforeRender, onAfterRender, onBeforeShadow, onAfterShadow } = THREE.Object3D.prototype;
const LADO_SOMBRA = { [THREE.FrontSide]: THREE.BackSide, [THREE.BackSide]: THREE.FrontSide, [THREE.DoubleSide]: THREE.DoubleSide }; // el de three con sombras PCF
const O = THREE.NodeUpdateType.OBJECT;

/** Valor de un uniforme o textura: sube `ver` cuando cambia. */
class Vigia {
  constructor(node) { this.node = node; this.usan = new Set(); this.vivo = false; this.v = undefined; this.tex = -1; this.a = null; this.ver = 0; this.rid = -1; }

  mira() {
    const v = this.node.value;
    if (v === null || typeof v !== 'object') { if (v !== this.v) { this.v = v; this.ver++; } return; }
    if (v.isTexture === true) { if (v !== this.v || v.version !== this.tex) { this.v = v; this.tex = v.version; this.ver++; } return; }
    const e = v.elements;
    if (e !== undefined) {
      const n = e.length, a = (this.a ??= new Array(n).fill(NaN));
      for (let i = 0; i < n; i++) if (a[i] !== e[i]) { for (; i < n; i++) a[i] = e[i]; this.ver++; return; }
      return;
    }
    const a = (this.a ??= [NaN, NaN, NaN, NaN]);
    if (v.isColor === true) { if (a[0] !== v.r || a[1] !== v.g || a[2] !== v.b) { a[0] = v.r; a[1] = v.g; a[2] = v.b; this.ver++; } return; }
    const x = v.x, y = v.y, z = v.z ?? 0, w = v.w ?? 0;
    if (a[0] !== x || a[1] !== y || a[2] !== z || a[3] !== w) { a[0] = x; a[1] = y; a[2] = z; a[3] = w; this.ver++; }
  }
}

export function ponRutaRapida(renderer, { activa = true } = {}) {
  const nodos = renderer._nodes, frame = nodos.nodeFrame, be = renderer.backend, bindings = renderer._bindings, objetos = renderer._objects;
  const gpu = be.isWebGPUBackend === true, attrs = renderer._attributes, texturas = renderer._textures, info = renderer.info;
  const cuenta = { activa, quads: true, media: true, vacios: true, sinOrden: true, saltados: 0, rapidos: 0, medias: 0, normales: 0, nunca: 0, compartidos: 0, desvios: 0 };
  let epoca = 0; // sube cuando se destruye una textura: los grupos de enlaces que la usaban ya no valen

  const destruye = be.destroyTexture;
  be.destroyTexture = function (...a) { epoca++; return destruye.apply(this, a); };

  // ------------------------------------------------------------------ sombreador (NodeBuilderState): lo que comparten sus objetos
  const vigias = new WeakMap(), estados = new WeakMap(), materiales = new WeakMap();
  const vigia = (node) => { let v = vigias.get(node); if (!v) vigias.set(node, (v = new Vigia(node))); return v; };
  const raizTextura = (t) => { while (t.referenceNode) t = t.referenceNode; return t; };

  function estadoDe(ro) {
    const s = ro.getNodeBuilderState();
    let E = estados.get(s);
    if (E) return E;
    // objeto: nodos que hay que recalcular por cada objeto · refs: los que salen de su material · fijos: por objeto según three, pero iguales para todos
    E = { s, nunca: false, siempre: false, porque: '', rid: -1, fid: 0, ver: 0, en: new Set(), comunes: [], sueltos: [], objeto: [], refs: [], fijos: [], propias: new Set(), instancias: false, previas: false, velocidad: null, pares: new WeakMap() };
    estados.set(s, E);
    const nunca = (q) => { E.nunca = true; E.porque ||= q; }, siempre = (q) => { E.siempre = true; E.porque ||= q; };
    const o = ro.object;
    if (o.isBatchedMesh || o.morphTargetInfluences?.length || o.isSprite) nunca('se deforma');
    if (o.isSkinnedMesh) siempre('huesos');
    const suyos = new Set(DE_OBJETO); // uniformes que ya se vigilan por otro lado: no son sueltos
    for (const n of s.updateNodes) {
      if (n.updateType !== O) { E.comunes.push(n); continue; }
      if (n.isUniformGroup) continue;
      if (n.isUniformNode && sinArgumentos.has(n)) { E.fijos.push(vigia(n)); continue; }
      E.objeto.push(n);
      if (n.isMaterialReferenceNode && n.material === null) { E.refs.push(n); if (n.node) suyos.add(n.node); }
      else if (n.property !== undefined && n.properties && n.object) { E.refs.push(n); if (n.node) suyos.add(n.node); } // referencia a un objeto fijo
      else if (DE_MATERIAL.has(n)) { E.refs.push(n); suyos.add(n); }
      else if (n.previousModelWorldMatrix) { E.velocidad = n; suyos.add(n.previousModelWorldMatrix); }
      else if (n.scope !== undefined && n.uniformNode && n.scope !== 'viewPosition') suyos.add(n.uniformNode);
      else if (!DE_OBJETO.has(n)) siempre(`nodo por objeto ${n.constructor.type || ''} ${n.name || ''}`);
    }
    for (const n of s.updateBeforeNodes) if (n.updateBeforeType === O || n.getUpdateBeforeType() === O) nunca('nodo previo por objeto');
    for (const n of s.updateAfterNodes) if (o.isInstancedMesh && n.updateAfterType === O && s.updateAfterNodes.length === 1) E.previas = true; else nunca('nodo posterior');
    const huesos = o.isSkinnedMesh ? [o.skeleton.boneTexture, o.skeleton.previousBoneTexture] : [];
    for (const g of ro.getBindings()) {
      if (g.bindings[0]?.groupNode?.shared === true) continue;
      for (const b of g.bindings) {
        if (b.isNodeUniformsGroup) {
          if (!E.siempre) for (const u of b.uniforms) { const n = u.nodeUniform.node; if (!suyos.has(n)) E.sueltos.push(vigia(n)); }
        } else if (b.textureNode) {
          const t = b.textureNode;
          if (huesos.includes(t.value)) E.propias.add(t);
          else if (!suyos.has(raizTextura(t))) { const v = vigia(t); if (!E.sueltos.includes(v)) E.sueltos.push(v); }
        } else if (b.isNodeUniformBuffer && o.isInstancedMesh && b.buffer?.length === o.instanceMatrix.array.length) E.instancias = true; // sus matrices: se mira la versión
        else if (b.isNodeUniformBuffer) siempre('búfer propio');
        else nunca('enlace desconocido');
      }
    }
    return E;
  }

  /** Pone al día lo común del pase para ese sombreador. La primera vez en cada pase mira además si ha cambiado algo de lo que usan todos. */
  function alDia(P, E, ro, rid, fid) {
    if (E.rid === rid) return;
    E.rid = rid; E.fid = fid;
    cuenta.compartidos++;
    const antes = info.calls;
    if (E.s.updateBeforeNodes.length > 0) nodos.updateBefore(ro); // puede dibujar otros pases: va lo primero
    const f = nodos.getNodeFrameForRender(ro);
    for (const n of E.comunes) f.updateNode(n);
    if (E.velocidad !== null) E.velocidad.update(f); // las matrices de la cámara anterior van en lo común
    const gs = ro.getBindings();
    for (let i = 0; i < gs.length; i++) if (gs[i].bindings[0].groupNode.shared === true) bindings._update(gs[i], gs);
    if (!P.estados.has(E)) { // primer dibujo de este sombreador en este pase
      P.estados.add(E);
      if (E.en.size === 0) { E.ver++; for (const v of E.sueltos) v.usan.add(E); for (const v of E.fijos) v.usan.add(E); }
      E.en.add(P);
      for (const v of E.sueltos) { if (!P.sueltos.includes(v)) P.sueltos.push(v); mira(v); }
      for (const v of E.fijos) { if (!P.fijos.includes(v)) P.fijos.push(v); v.node.update(f); mira(v); }
    }
    if (P.pantalla) { // un solo objeto por pase: se mira lo suyo y no lo de las demás pasadas
      for (const v of E.sueltos) mira(v);
      for (const v of E.fijos) if (v.rid !== fid) { v.rid = fid; v.node.update(f); mira(v); }
    } else if (P.rid !== rid || info.calls !== antes) { // y otra vez si por medio se ha dibujado otro pase, que puede haber cambiado una textura
      P.rid = rid;
      for (const v of P.sueltos) mira(v);
      if (P.fid !== fid) { // el giro o el desplazamiento de una textura: los que nunca cambian, uno de cada ocho por fotograma
        P.fid = fid;
        let k = fid;
        for (const v of P.fijos) if (v.vivo || (++k & 7) === 0) { v.node.update(f); if (mira(v)) v.vivo = true; }
      }
    }
  }
  /** Cada quince segundos se olvida lo que ya no se dibuja (otro mapa, armas que nadie lleva): si no, sus texturas no se soltarían nunca. */
  function limpia(P, fid) {
    P.limpio = fid;
    let sobra = false;
    for (const E of P.estados) {
      if (fid - E.fid < 900) continue;
      sobra = true;
      P.estados.delete(E); E.en.delete(P);
      if (E.en.size === 0) { for (const v of E.sueltos) v.usan.delete(E); for (const v of E.fijos) v.usan.delete(E); }
    }
    if (!sobra) return;
    P.sueltos = [...new Set([...P.estados].flatMap((E) => E.sueltos))];
    P.fijos = [...new Set([...P.estados].flatMap((E) => E.fijos))];
  }
  function mira(v) {
    const n = v.ver;
    v.mira();
    if (v.ver === n) return false;
    for (const E of v.usan) E.ver++;
    return true;
  }

  /** Lo que ese sombreador lee de ese material. Una vez por fotograma. */
  function parDe(E, m) {
    let p = E.pares.get(m);
    if (p) return p;
    let M = materiales.get(m);
    if (!M) materiales.set(m, (M = { fid: -1, ver: 0, e: [] }));
    const de = E.refs.filter((n) => !DE_MATERIAL.has(n));
    p = { fid: -1, ver: 0, M, entorno: de.length < E.refs.length, de: de.map((n) => n.material === null || !n.object ? m : n.object), prop: de.map((n) => n.properties.length === 1 ? n.properties[0] : n.properties), a: [], x: [], y: [], z: [], m: [], e: [] };
    E.pares.set(m, p);
    return p;
  }
  function miraPar(E, p, scene, m, fid) {
    p.fid = fid;
    const { de, prop, a, x, y, z } = p;
    let cambia = false;
    for (let i = 0; i < prop.length; i++) {
      let v = de[i], q = prop[i];
      if (typeof q === 'string') v = v[q]; else for (const k of q) v = v?.[k];
      if (a[i] !== v) { a[i] = v; cambia = true; }
      if (v !== null && typeof v === 'object') { // colores, vectores, texturas y matrices: también por dentro
        let r, g, b = 0;
        if (v.isTexture === true) { r = v.version; g = 0; } else if (v.isColor === true) { r = v.r; g = v.g; b = v.b; } else if (v.isVector2 === true || v.isVector3 === true || v.isEuler === true) { r = v.x; g = v.y; b = v.z; } else {
          const e = v.elements, c = (p.m[i] ??= []);
          if (e === undefined) cambia = true; else for (let k = 0; k < e.length; k++) if (c[k] !== e[k]) { c[k] = e[k]; cambia = true; }
          continue;
        }
        if (x[i] !== r || y[i] !== g || z[i] !== b) { x[i] = r; y[i] = g; z[i] = b; cambia = true; }
      }
    }
    if (p.entorno) {
      const e = p.e, r = (scene.environment !== null || scene.environmentNode?.isNode) && m.envMap === null ? scene.environmentRotation : m.envMapRotation, k = m.envMap ? m.envMapIntensity : scene.environmentIntensity;
      if (e[0] !== k || e[1] !== r?.x || e[2] !== r?.y || e[3] !== r?.z || e[4] !== m.refractionRatio) { p.e = [k, r?.x, r?.y, r?.z, m.refractionRatio]; cambia = true; }
    }
    if (cambia) p.ver++;
    const M = p.M;
    if (M.fid !== fid) {
      M.fid = fid;
      const e = M.e;
      if (e[0] !== m.transparent || e[1] !== m.blending || e[2] !== m.depthWrite || e[3] !== m.depthTest || e[4] !== m.depthFunc || e[5] !== m.colorWrite
        || e[6] !== m.alphaToCoverage || e[7] !== m.polygonOffset || e[8] !== m.polygonOffsetFactor || e[9] !== m.polygonOffsetUnits || e[10] !== m.premultipliedAlpha
        || e[11] !== m.shadowSide || e[12] !== m.alphaTest || e[13] !== m.wireframe) {
        M.e = [m.transparent, m.blending, m.depthWrite, m.depthTest, m.depthFunc, m.colorWrite, m.alphaToCoverage, m.polygonOffset, m.polygonOffsetFactor,
          m.polygonOffsetUnits, m.premultipliedAlpha, m.shadowSide, m.alphaTest, m.wireframe];
        M.ver++;
      }
    }
  }

  // ------------------------------------------------------------------ pases y fichas
  const pases = new WeakMap(); // contexto → [{ luces, encima, paso, i, clave, ver }]. Las fichas van en cada objeto (object.rutas[i]): se van con él
  let nPases = 0;
  function paseDe(ctx, luces, encima, paso) {
    let l = pases.get(ctx);
    if (!l) pases.set(ctx, (l = []));
    for (const p of l) if (p.luces === luces && p.encima === encima && p.paso === paso) return p;
    const p = { luces, encima, paso, i: nPases++, clave: null, ctxId: -1, ctxVer: -1, clip: '', bajas: -1, ver: 0, rid: -1, fid: -1, estados: new Set(), sueltos: [], fijos: [], limpio: 0, pantalla: false };
    l.push(p);
    return p;
  }

  let visto = null, vistos = 0; // último objeto de dibujo que ha pedido three
  const pide = objetos.get;
  objetos.get = function (...a) { const ro = pide.apply(this, a); visto = ro; vistos++; return ro; };

  function mismasVersiones(f) {
    if (versiones(f.vb) !== f.av || (f.idx !== null && f.idx.version !== f.iv)) return false;
    f.am = movidos;
    return true;
  }
  const versiones = (vb) => { let s = 0; for (let i = 0; i < vb.length; i++) s += vb[i].version; return s; };

  function quita(object, id, f) {
    let a = object.rutas[id];
    if (a === f) { object.rutas[id] = f.otra; return; }
    while (a !== undefined && a.otra !== f) a = a.otra;
    if (a !== undefined) a.otra = f.otra;
  }

  /** Tras un dibujo normal: apunta con qué se ha dibujado, por si la próxima vez sigue igual. */
  function anota(P, object, material, ro, rid, fid) {
    const id = P.i;
    let f = object.rutas?.[id];
    while (f !== undefined && f.material !== material) f = f.otra;
    if (f !== undefined && f.ro !== ro) { quita(object, id, f); f = undefined; }
    if (f === undefined) {
      const geo = object.geometry, E = estadoDe(ro), idx = ro.getIndex(), vb = ro.getVertexBuffers();
      let porque = E.nunca ? E.porque : '';
      if (geo.isInstancedBufferGeometry || geo.indirect || material.wireframe) porque ||= 'geometría especial';
      if (material.stencilWrite || material.blending === THREE.CustomBlending) porque ||= 'plantilla o mezcla propia';
      for (const b of vb) if (b.usage === THREE.DynamicDrawUsage) porque ||= 'atributo dinámico';
      f = { ro, material, nunca: porque !== '', porque, E, par: porque ? null : parDe(E, material), geo, idx, vb, n: 0, fid: -1, mw: null, ep: -1, av: 0, iv: 0, ga: 0, mv: 0, ev: 0, pv: 0, Mv: 0, Pv: 0,
        am: -1, rs: false, dr0: -1, dr1: -1, vc: 0, fv: 0, bg: null, vbd: null, idxd: null, fmt: '', pipe: null, im: 0, otra: (object.rutas ??= [])[id] };
      const suelta = ro.onDispose;
      ro.onDispose = function () { quita(object, id, f); return suelta.call(this); };
      object.rutas[id] = f;
      if (f.nunca) return;
      f.mw = object.matrixWorld.elements.slice();
      f.mw[0] = NaN;
    }
    if (f.nunca) return;
    const pipe = ro.pipeline && be.get(ro.pipeline);
    if (!pipe || pipe.error === true || renderer._pipelines.isReady(ro) !== true) { f.n = 0; f.ep = -1; return; } // sombreador aún sin compilar
    const { E, par } = f, geo = object.geometry;
    alDia(P, E, ro, rid, fid);
    if (par.fid !== fid) miraPar(E, par, ro.scene, material, fid);
    // quieto = igual que la vez anterior, y en otro fotograma: hace falta un dibujo más para que la posición anterior (velocidad) alcance a la actual
    const e = object.matrixWorld.elements, w = f.mw, vb = ro.getVertexBuffers(), av = versiones(vb);
    let igual = f.geo === geo && f.vb === vb && f.av === av && f.ga === (geo.cambiosAtributos | 0) && (E.instancias === false || f.im === object.instanceMatrix.version);
    if (E.instancias) f.im = object.instanceMatrix.version;
    for (let i = 0; i < 16; i++) if (w[i] !== e[i]) { igual = false; w[i] = e[i]; }
    if (!igual) f.n = 0; else if (f.fid !== fid) f.n++;
    f.fid = fid;
    f.ep = epoca; f.geo = geo; f.vb = vb; f.av = av; f.ga = geo.cambiosAtributos | 0; f.idx = ro.getIndex(); f.iv = f.idx !== null ? f.idx.version : 0;
    f.mv = material.version; f.ev = E.ver; f.pv = par.ver; f.Mv = par.M.ver; f.Pv = P.ver; f.am = movidos; f.rs = object.receiveShadow;
    f.dr0 = -1;
    if (gpu) {
      f.pipe = pipe.pipeline;
      f.bg = ro.getBindings().map((g) => be.get(g));
      f.vbd = vb.map((b) => be.get(b));
      f.idxd = f.idx !== null ? be.get(f.idx) : null;
      f.fmt = f.idx !== null && f.idx.array instanceof Uint16Array ? 'uint16' : 'uint32';
    }
  }

  // ------------------------------------------------------------------ dibujo
  // En un mapa de sombras da igual el orden: sin ordenar por distancia salen seguidos los trozos de una misma malla, que comparten búferes.
  const pasada = renderer._renderScene;
  renderer._renderScene = function (scene, ...a) {
    if (cuenta.activa === false || cuenta.sinOrden === false || scene.overrideMaterial?.isShadowPassMaterial !== true) return pasada.call(this, scene, ...a);
    const orden = this.sortObjects;
    this.sortObjects = false;
    try { return pasada.call(this, scene, ...a); } finally { this.sortObjects = orden; }
  };
  const dibuja = renderer._renderObjects;
  renderer._renderObjects = function (lista, camera, scene, lightsNode, passId = null) {
    const fn = this._currentRenderObjectFunction, encima = scene.overrideMaterial, ctx = this._currentRenderContext;
    const sombra = encima !== null && encima.isShadowPassMaterial === true && fn.shadowType !== undefined && fn.shadowType !== THREE.VSMShadowMap;
    if (cuenta.activa === false || !(sombra || (encima === null && fn === this.renderObject)) || this._currentRenderBundle !== null
      || this._handleObjectFunction !== this._renderObjectDirect || camera.isArrayCamera === true || ctx.occlusionQueryCount > 0 || (cuenta.quads === false && lista.length > 0 && lista[0].object.isQuadMesh === true)) {
      const a = visto, n = vistos;
      if (lista.length > 0 && !lista[0].object.isQuadMesh) { epoca++; cuenta.desvios++; } // lo apuntado puede quedarse atrás
      dibuja.call(this, lista, camera, scene, lightsNode, passId);
      visto = a; vistos = n;
      return;
    }
    const antes = visto, antesN = vistos, rid = frame.renderId, fid = frame.frameId, clip = ctx.clippingContext.cacheKey;
    const P = paseDe(ctx, lightsNode, encima, passId), id = P.i, datos = gpu ? be.get(ctx) : null;
    P.pantalla = lista.length === 1 && lista[0].object.isQuadMesh === true;
    const clave = sombra || P.pantalla ? 0 : nodos.getCacheKey(scene, lightsNode), cn = this.contextNode;
    if (P.clave !== clave || P.ctxId !== cn.id || P.ctxVer !== cn.version || P.clip !== clip || P.bajas !== attrs.disposeVersion) {
      P.clave = clave; P.ctxId = cn.id; P.ctxVer = cn.version; P.clip = clip; P.bajas = attrs.disposeVersion; P.ver++;
    }
    if (fid - P.limpio > 900) limpia(P, fid);
    for (let k = 0, l = lista.length; k < l; k++) {
      const item = lista[k], object = item.object, material = item.material;
      if (sombra && object.castShadow !== true) continue;
      let f = object.rutas === undefined ? undefined : object.rutas[id];
      // sin ninguna instancia (partículas, casquillos, trozos): con el sombreador ya pedido no hay nada que hacer
      const vacio = object.isInstancedMesh === true ? object.count === 0 : item.geometry.isInstancedBufferGeometry === true && item.geometry.instanceCount === 0;
      if (vacio && cuenta.vacios && object.vacio !== undefined && object.vacio[id] === P.ver) { cuenta.saltados++; continue; }
      while (f !== undefined && f.material !== material) f = f.otra;
      if (f !== undefined && f.nunca === false && item.group === null && f.ep === epoca && f.mv === material.version && f.Pv === P.ver && f.geo === object.geometry
        && f.ga === (f.geo.cambiosAtributos | 0) && f.rs === object.receiveShadow && (f.am === movidos || mismasVersiones(f))) {
        const E = f.E, par = f.par, ro = f.ro;
        const quieto = f.n > 0 && E.siempre === false && object.onBeforeRender === onBeforeRender && igualMatriz(f.mw, object.matrixWorld.elements) && (E.instancias === false || f.im === object.instanceMatrix.version);
        if (quieto || (cuenta.media && E.previas === false && E.instancias === false)) {
          ro.camera = camera;
          ro.group = null;
          if (E.rid !== rid) alDia(P, E, ro, rid, fid);
          if (par.fid !== fid) miraPar(E, par, scene, material, fid);
          const igual = quieto && f.ev === E.ver && f.pv === par.ver;
          if (f.Mv === par.M.ver && f.ep === epoca && (igual || (cuenta.media && E.previas === false && E.instancias === false))) {
            if (igual) cuenta.rapidos++; else cuenta.medias++;
            const normal = cuenta.comprueba && (() => fn.call(this, object, scene, camera, item.geometry, material, item.group, lightsNode, item.clippingContext, passId)); // pruebas
            if (normal && igual) { cuenta.comprueba(object, material, f, normal); continue; }
            if (sombra) { if (object.onBeforeShadow !== onBeforeShadow) object.onBeforeShadow(this, object, camera, camera, f.geo, encima, null); }
            if (!igual) {
              if (object.onBeforeRender !== onBeforeRender) object.onBeforeRender(this, scene, camera, f.geo, material, null);
              recalcula(f, E, ro, object, material, fid);
            }
            if (gpu) manda(f, object, datos.currentPass, datos.currentSets);
            else {
              ro.drawRange = f.geo.drawRange;
              const m = ro.material;
              if (m !== material && m.isShadowPassMaterial === true) { // WebGL mira la cara al dibujar, y el material de las sombras es uno para todos: three se la pone en renderObject
                const lado = m.side;
                m.side = material.shadowSide ?? LADO_SOMBRA[material.side];
                be.draw(ro, info);
                m.side = lado;
              } else be.draw(ro, info);
            }
            if (object.onAfterRender !== onAfterRender) object.onAfterRender(this, scene, camera, f.geo, material, null);
            if (sombra && object.onAfterShadow !== onAfterShadow) object.onAfterShadow(this, object, camera, camera, f.geo, encima, null);
            if (normal) cuenta.compruebaMedia(object, material, f, normal);
            continue;
          }
        }
      }
      cuenta.normales++;
      if (f !== undefined && f.nunca) { cuenta.nunca++; if (cuenta.porque) cuenta.porque[f.porque] = (cuenta.porque[f.porque] | 0) + 1; }
      else if (cuenta.motivos) motivo(f, P, object, material);
      if (vacio) (object.vacio ??= [])[id] = P.ver;
      vistos = 0;
      fn.call(this, object, scene, camera, item.geometry, material, item.group, lightsNode, item.clippingContext, passId);
      if (vistos === 1 && item.group === null && (f === undefined || f.nunca === false || f.ro !== visto)) anota(P, object, material, visto, rid, fid);
    }
    visto = antes; vistos = antesN;
  };

  /** Lo que se mueve o ha cambiado de color, con lo demás igual: se recalcula lo suyo y nada más. */
  function recalcula(f, E, ro, object, material, fid) {
    const fr = nodos.getNodeFrameForRender(ro), gs = ro.getBindings();
    if (ro.material !== material) { ro.material._alphaTest = material.alphaTest; ro.material.alphaMap = material.alphaMap; } // el material de las sombras toma lo del objeto
    for (const n of E.objeto) { n.updateReference(fr); n.update(fr); }
    for (let i = 0; i < gs.length; i++) {
      const g = gs[i], bs = g.bindings;
      if (bs[0].groupNode.shared === true) continue;
      let entero = f.ev !== E.ver; // ha cambiado una textura: puede hacer falta otro grupo de enlaces
      for (let k = 0; k < bs.length && !entero; k++) {
        const b = bs[k];
        if (b.isUniformBuffer === true) {
          if (b.update()) be.updateBinding(b);
          if (b.updateRanges.length > 0) b.clearUpdateRanges();
        } else if (E.propias.size > 0 && b.isSampledTexture === true && E.propias.has(b.textureNode) && b.update()) {
          if (texturas.updateTexture(b.texture) !== b.generation) entero = true;
        }
      }
      if (entero) bindings._update(g, gs);
    }
    const e = object.matrixWorld.elements, w = f.mw;
    let igual = true;
    for (let i = 0; i < 16; i++) if (w[i] !== e[i]) { igual = false; w[i] = e[i]; }
    if (!igual) f.n = 0; else if (f.fid !== fid) f.n++;
    f.fid = fid; f.ev = E.ver; f.pv = f.par.ver;
  }

  /** Solo para depurar: por qué un objeto no ha ido por la ruta rápida (cuenta.motivos = {}). */
  function motivo(f, P, object, material) {
    let q = 'otra';
    if (f === undefined) q = 'sin ficha'; else if (f.n < 1) q = 'recién movido'; else if (f.ep !== epoca) q = 'época'; else if (f.mv !== material.version) q = 'versión de material';
    else if (f.Pv !== P.ver) q = 'escena o luces'; else if (f.geo !== object.geometry || f.ga !== (f.geo.cambiosAtributos | 0)) q = 'geometría';
    else if (!igualMatriz(f.mw, object.matrixWorld.elements)) q = 'se mueve'; else if (versiones(f.vb) !== f.av) q = 'atributos';
    else if (f.ev !== f.E.ver) q = 'uniforme o textura del sombreador'; else if (f.pv !== f.par.ver || f.Mv !== f.par.M.ver) q = 'material';
    cuenta.motivos[q] = (cuenta.motivos[q] | 0) + 1;
    if (cuenta.quien) { const k = `${q}|${object.name || object.type}|${material.name}`; cuenta.quien[k] = (cuenta.quien[k] | 0) + 1; }
  }

  function igualMatriz(a, b) {
    return a[12] === b[12] && a[13] === b[13] && a[14] === b[14] && a[0] === b[0] && a[1] === b[1] && a[2] === b[2] && a[4] === b[4] && a[5] === b[5] && a[6] === b[6]
      && a[8] === b[8] && a[9] === b[9] && a[10] === b[10];
  }

  /** Lo mismo que WebGPUBackend._draw, con todo lo que hay que buscar ya buscado. */
  function manda(f, object, pass, puesto) {
    const dr = f.geo.drawRange;
    if (dr.start !== f.dr0 || dr.count !== f.dr1) {
      const total = f.idx !== null ? f.idx.count : f.geo.attributes.position.count, a = Math.max(dr.start, 0), b = Math.min(dr.start + dr.count, total);
      f.dr0 = dr.start; f.dr1 = dr.count; f.fv = a; f.vc = b - a;
    }
    const inst = object.count === undefined ? 1 : object.count, vc = f.vc;
    if (vc < 0 || inst <= 0) return;
    if (puesto.pipeline !== f.pipe) { pass.setPipeline(f.pipe); puesto.pipeline = f.pipe; }
    const bg = f.bg, g = puesto.bindingGroups;
    for (let i = 0; i < bg.length; i++) { const x = bg[i].group; if (g[i] !== x) { pass.setBindGroup(i, x); g[i] = x; } }
    const vb = f.vb, vd = f.vbd, at = puesto.attributes;
    for (let i = 0; i < vb.length; i++) if (at[i] !== vb[i]) { pass.setVertexBuffer(i, vd[i].buffer); at[i] = vb[i]; }
    if (f.idx !== null) {
      if (puesto.index !== f.idx) { pass.setIndexBuffer(f.idxd.buffer, f.fmt); puesto.index = f.idx; }
      pass.drawIndexed(vc, inst, f.fv, 0, 0);
    } else pass.draw(vc, inst, f.fv, 0);
    info.update(object, vc, inst);
  }

  globalThis.__BDB_RUTA = cuenta;
  return cuenta;
}
