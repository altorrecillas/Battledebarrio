// Detalle fino de la sombra del sol, en dos partes que solo afectan a su luz directa:
//
// - Sombras de contacto: un rayo corto hacia el sol en espacio de pantalla. Los mapas de sombra tienen una resolución de
//   centímetros y un sesgo que despega la sombra del objeto; aquí se recupera el pie de cada cosa: bordillos, tejas,
//   cables grapados a la fachada, rejas, botas, hierba. Se traza sobre la profundidad del fotograma anterior (como el
//   SSR), así que no hace falta un pase previo de geometría, y los materiales la leen reproyectada con su velocidad.
// - Microsombra: con el sol rasante, las cavidades que la textura marca como ocluidas (juntas, poros, llagas) dejan de
//   recibir luz directa. Con la luz de frente no cambia nada.
import * as THREE from 'three/webgpu';
import {
  Fn, If, Loop, Break, uniform, uv, vec2, vec4, float, mix, smoothstep, clamp, passTexture, screenUV, screenCoordinate,
  velocity, normalView, ambientOcclusion, cameraViewMatrix, interleavedGradientNoise, getViewPosition, getScreenPosition,
  isBackgroundDepth, perspectiveDepthToViewZ, unpackRGBToNormal, texture,
} from 'three/tsl';
import { edgeBlur } from './edgeBlur.js';

const STEPS = 24; // el tramo más largo entre muestras, cerca de la cámara, es de 15 mm: no se cuela un barrote de reja
const _quad = new THREE.QuadMesh();
const _size = new THREE.Vector2();
const _white = new THREE.Color(0xffffff);
let _state;

export class ContactShadowNode extends THREE.Node {
  static get type() { return 'ContactShadowNode'; }

  /**
   * @param depthTex nodo de textura con la profundidad del pase del mundo (fotograma anterior)
   * @param normalTex nodo de textura con las normales de vista empaquetadas
   * @param camera cámara del mundo
   * @param mar el mapa tiene mar: su lámina está en la profundidad, pero no tapa el sol
   */
  constructor(depthTex, normalTex, camera, mar = false) {
    super('float');
    this.updateBeforeType = THREE.NodeUpdateType.FRAME;
    this.camera = camera;
    this.mar = mar;
    this.sun = null; // DirectionalLight
    this.resolutionScale = 1;
    this.depthTex = depthTex;
    this.normalTex = normalTex;
    this.u = {
      proj: uniform(new THREE.Matrix4()),
      projInv: uniform(new THREE.Matrix4()),
      near: uniform(0.1),
      far: uniform(1000),
      dir: uniform(new THREE.Vector3(0, 1, 0)), // hacia el sol, en espacio de vista
      frame: uniform(0),
      lenNear: uniform(0.24), // m: alcance del rayo junto a la cámara
      lenFar: uniform(1.1), // m: alcance en el límite (allí el mapa de sombras es más basto y despega más)
      range: uniform(60), // m: más allá no se traza
    };
    // cámara del fotograma que escribió la profundidad
    this._view = new THREE.Matrix4();
    this._proj = new THREE.Matrix4();
    this._projInv = new THREE.Matrix4();
    this._seen = false;
    this._rt = new THREE.RenderTarget(1, 1, { depthBuffer: false, format: THREE.RedFormat, type: THREE.UnsignedByteType });
    this._rt.texture.name = 'ContactShadows';
    this._material = new THREE.NodeMaterial();
    this._material.name = 'ContactShadows';
    this._material.fragmentNode = this._trace();
    // El ruido del trazado se reparte entre píxeles vecinos; el TRAA solo no lo limpia en bordes de mucho contraste
    this._rtClean = this._rt.clone();
    this._rtClean.texture.name = 'ContactShadows.limpio';
    this._clean = new THREE.NodeMaterial();
    this._clean.name = 'ContactShadows.limpio';
    this._raw = texture(this._rt.texture);
    this._clean.fragmentNode = vec4(edgeBlur(this._raw, depthTex, normalTex, uv(), this.u.projInv), 0, 0, 1);
    this._tex = passTexture(this, this._rtClean.texture);
  }

  getTextureNode() { return this._tex; }

  _trace() {
    const { u, depthTex, normalTex } = this;
    return Fn(() => {
      const p = uv();
      const raw = depthTex.sample(p).r.toVar();
      isBackgroundDepth(raw).discard(); // lo descartado se queda en 1: sin sombra
      const P = getViewPosition(p, raw, u.projInv).toVar();
      const dist = P.z.negate().toConst();
      dist.greaterThan(u.range).discard();
      const N = unpackRGBToNormal(normalTex.sample(p).rgb).normalize().toConst();
      // La normal lleva el relieve de la textura: en un enlucido con sol rasante, un píxel sí y otro no miran de espaldas al
      // sol. Descartarlos uno a uno dejaba puntos en «sin sombra» que el filtro repartía; solo se salta lo que mira claramente
      // al otro lado, donde no hay luz directa que tapar.
      N.dot(u.dir).lessThan(-0.35).discard();
      // El rayo sale despegado de la superficie según el tamaño del píxel a esa distancia: sin esto, los planos
      // vistos en rasante se tapan a sí mismos por el escalón entre dos píxeles de profundidad.
      P.addAssign(N.mul(dist.mul(0.0016).add(0.002)));
      const len = mix(u.lenNear, u.lenFar, dist.div(u.range)).toConst();
      const thick = len.mul(0.6).toConst();
      const bias = dist.mul(0.0004).add(0.0008).toConst();
      const noise = interleavedGradientNoise(screenCoordinate.xy.add(u.frame.mul(5.588238))).toConst();
      const occ = float(0).toVar();
      Loop(STEPS, ({ i }) => {
        const t = float(i).add(noise).div(STEPS).toConst();
        const S = P.add(u.dir.mul(t.pow(1.5).mul(len))).toConst(); // más muestras junto al contacto
        If(S.z.greaterThan(u.near.negate()), () => { Break(); });
        const q = getScreenPosition(S, u.proj).toConst();
        If(q.lessThan(vec2(0)).any().or(q.greaterThan(vec2(1)).any()), () => { Break(); });
        const dz = perspectiveDepthToViewZ(depthTex.sample(q).r, u.near, u.far).sub(S.z).toConst(); // > 0: algo tapa el rayo
        If(dz.greaterThan(bias).and(dz.lessThan(thick)), () => {
          const tapa = () => { occ.assign(float(1).sub(smoothstep(0.55, 1.0, t))); Break(); }; // se apaga al final del alcance, sin corte
          if (this.mar) If(normalTex.sample(q).a.greaterThan(0.26), tapa); // el agua se reconoce por la poca oclusión que admite (sea.js)
          else tapa();
        });
      });
      const k = occ.mul(float(1).sub(smoothstep(u.range.mul(0.6), u.range, dist))).oneMinus();
      return vec4(k, 0, 0, 1);
    })();
  }

  updateBefore(frame) {
    const { renderer } = frame;
    const { u, camera: cam, sun } = this;
    if (!this._seen) this._remember(cam);
    if (sun) u.dir.value.copy(sun.position).sub(sun.target.position).normalize().transformDirection(this._view);
    u.proj.value.copy(this._proj);
    u.projInv.value.copy(this._projInv);
    u.near.value = cam.near;
    u.far.value = cam.far;
    u.frame.value = frame.frameId % 64;

    _state = THREE.RendererUtils.resetRendererState(renderer, _state);
    const size = renderer.getDrawingBufferSize(_size);
    for (const rt of [this._rt, this._rtClean]) rt.setSize(Math.max(1, Math.round(size.width * this.resolutionScale)), Math.max(1, Math.round(size.height * this.resolutionScale)));
    renderer.setClearColor(_white, 1);
    renderer.setRenderTarget(this._rt);
    _quad.material = this._material;
    _quad.name = 'ContactShadows';
    _quad.render(renderer);
    renderer.setRenderTarget(this._rtClean);
    _quad.material = this._clean;
    _quad.name = 'ContactShadows.limpio';
    _quad.render(renderer);
    THREE.RendererUtils.restoreRendererState(renderer, _state);
    this._remember(cam);
  }

  _remember(cam) {
    cam.updateMatrixWorld();
    this._view.copy(cam.matrixWorldInverse);
    this._proj.copy(cam.projectionMatrix);
    this._projInv.copy(cam.projectionMatrixInverse);
    this._seen = true;
  }

  setup() { return this._tex; }

  dispose() {
    super.dispose();
    this._rt.dispose();
    this._rtClean.dispose();
    this._material.dispose();
    this._clean.dispose();
  }
}

/** Factor que multiplica la luz directa del sol en cada material opaco del mundo (contexto de sombra del pase). */
export class SunDetailNode extends THREE.Node {
  static get type() { return 'SunDetailNode'; }

  /**
   * @param contact ContactShadowNode
   * @param sunDir uniform vec3: dirección hacia el sol en espacio de mundo
   * @param contactStrength, microStrength uniforms 0..1
   */
  constructor(contact, sunDir, contactStrength, microStrength) {
    super('float');
    this.contact = contact;
    this.sunDir = sunDir;
    this.contactStrength = contactStrength;
    this.microStrength = microStrength;
  }

  setup(builder) {
    // Los transparentes (humo, calcas, agua) leerían la sombra de lo que tienen detrás
    if (builder.material?.transparent || builder.material?.sinContacto) return float(1);
    const prevUV = screenUV.sub(velocity.xy.mul(vec2(0.5, -0.5)));
    let k = mix(float(1), this.contact.getTextureNode().sample(prevUV).r, this.contactStrength);
    // `ambientOcclusion` es la oclusión que fija el material. La del contexto (builder.context.ambientOcclusion) no vale:
    // aquí todavía es 1, porque las luces directas se suman antes de aplicarla.
    if (builder.material?.aoNode || builder.material?.aoMap) {
      const ao = ambientOcclusion;
      const nl = clamp(normalView.dot(cameraViewMatrix.transformDirection(this.sunDir)), 0, 1);
      const micro = clamp(nl.add(ao.mul(ao).mul(2)).sub(1), 0, 1);
      k = k.mul(mix(float(1), micro, this.microStrength));
    }
    return k;
  }
}
