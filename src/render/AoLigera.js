// Oclusión ambiental: la misma que GTAONode de three (Activision, GTAO), sin que se dispare cuando hay algo pegado a la cámara.
//
// El radio es de 0,55 m: con una hoja o una esquina delante son cientos de píxeles, y leer la profundidad a saltos tan largos deja sin
// servir la memoria rápida de la gráfica (de 1,2 a 2,9 ms). Las muestras que caen lejos del píxel leen de una copia pequeña de la
// profundidad: uno de cada 4 × 4 puntos, tal cual, sin promediar. Cada muestra sigue siendo un punto exacto de la imagen, a lo sumo
// dos píxeles más allá, y no se mezclan superficies.
import GTAONode from 'three/addons/tsl/display/GTAONode.js';
import * as THREE from 'three/webgpu';
import {
  Fn, If, Loop, abs, acos, clamp, context, cos, cross, dot, float, fract, int, interleavedGradientNoise, isBackgroundDepth, ivec2, max, min, mix,
  nodeObject, normalize, pow, rand, screenCoordinate, sin, textureLoad, texture, textureSize, uniform, uv, vec2, vec3, vec4,
} from 'three/tsl';

const PASO = 4; // un punto de cada PASO × PASO
const LEJOS = 14; // px: a partir de aquí se lee de la copia
const _quad = new THREE.QuadMesh();
const _size = new THREE.Vector2();
let _state;

export class AoLigera extends GTAONode {
  static get type() { return 'AoLigera'; }

  constructor(depth, normal, camera) {
    super(nodeObject(depth), nodeObject(normal), camera);
    this._rec = uniform(new THREE.Vector4()); // de coordenada de pantalla a posición de vista, por metro de fondo
    this._lin = uniform(new THREE.Vector3()); // de profundidad guardada a metros
    this._pro = uniform(new THREE.Vector2()); // de metros a coordenada de pantalla, a un metro de fondo
    this._copia = new THREE.RenderTarget(1, 1, { depthBuffer: false, type: THREE.FloatType, format: THREE.RedFormat, minFilter: THREE.NearestFilter, magFilter: THREE.NearestFilter });
    this._copia.texture.name = 'AO / fondo';
    this._ladoCopia = uniform(new THREE.Vector2(1, 1)); // en uniforme: el pase que la escribe no puede preguntarle a la propia textura
    this._matCopia = new THREE.NodeMaterial();
    this._matCopia.name = 'AO_fondo';
  }

  updateBefore(frame) {
    const { renderer } = frame, { near, far, projectionMatrix: { elements: p } } = this._camera;
    this._rec.value.set(2 / p[0], -2 / p[5], (p[8] - 1) / p[0], (p[9] + 1) / p[5]);
    this._lin.value.set(near * far, far, far - near);
    this._pro.value.set(p[0] / 2, -p[5] / 2);
    _state = THREE.RendererUtils.resetRendererState(renderer, _state);
    renderer.getDrawingBufferSize(_size);
    this._copia.setSize(Math.max(1, Math.floor(_size.x / PASO)), Math.max(1, Math.floor(_size.y / PASO)));
    this._ladoCopia.value.set(this._copia.width, this._copia.height);
    renderer.setRenderTarget(this._copia);
    _quad.material = this._matCopia;
    _quad.name = 'AO / fondo';
    _quad.render(renderer);
    THREE.RendererUtils.restoreRendererState(renderer, _state);
    super.updateBefore(frame);
  }

  setup(builder) {
    const p0 = uv(), { depthNode, _rec: rec, _lin: lin, _pro: pro, radius } = this;
    const metros = (d) => lin.x.div(lin.y.sub(d.mul(lin.z)));
    const punto = (p, z) => vec3(p.mul(rec.xy).add(rec.zw).mul(z), z.negate());
    const chica = texture(this._copia.texture);
    this._matCopia.fragmentNode = Fn(() => vec4(metros(textureLoad(depthNode, ivec2(screenCoordinate.floor()).mul(PASO).add(1), int(0)).r), 0, 0, 1))();
    this._ao = Fn(() => {
      const d = depthNode.sample(p0).r.toConst();
      isBackgroundDepth(d).discard();
      const tam = vec2(textureSize(depthNode, 0)).toConst(), tamC = this._ladoCopia, centro = p0.mul(tam).floor().toConst();
      const z = metros(d).toConst(), P = punto(p0, z).toConst(), N = this.normalNode.sample(p0).rgb.normalize().toConst();
      const V = normalize(P.negate()).toConst();
      const O = P.add(V.mul(z.mul(0.0005))).toConst(); // despegado hacia la cámara (XeGTAO)
      const rot = this._noiseNode.sample(vec2(p0.x, p0.y.oneMinus()).mul(this._resolution.div(textureSize(this._noiseNode, 0)))).xy.mul(2).sub(1).normalize().toConst();
      const DIR = this.samples.value < 30 ? 3 : 5, PASOS = Math.ceil(this.samples.value / DIR);
      const salto = fract(interleavedGradientNoise(screenCoordinate.add(this._temporalOffset)).add(rand(p0.add(this._temporalDirection.mul(0.02))))).toConst();
      const inv = radius.reciprocal().toConst();
      const ao = float(0).toVar();
      const mira = (q, lejos, cosH) => {
        const t = q.mul(tam).floor().toConst(), zq = float(0).toVar(), pq = vec2(q).toVar();
        If(lejos, () => {
          const i = clamp(q.mul(tamC).floor(), vec2(0), tamC.sub(1)).toConst();
          zq.assign(textureLoad(chica, ivec2(i), int(0)).r);
          pq.assign(i.mul(PASO).add(1.5).div(tam));
        }).Else(() => { zq.assign(metros(depthNode.sample(q).r)); });
        const D = punto(pq, zq).sub(O).toConst(), l = D.length().toConst();
        const f = min(l.mul(inv), 1).toConst();
        const vale = q.greaterThan(0).all().and(q.lessThan(1).all()).and(t.notEqual(centro).any()).and(abs(D.z).lessThan(this.thickness));
        return vale.select(mix(max(cosH, dot(V, D).div(max(l, 0.0001))), cosH, f.mul(f)), cosH);
      };
      Loop({ start: int(0), end: int(DIR), type: 'int', condition: '<' }, ({ i }) => {
        const a = float(i).add(this._temporalDirection).div(DIR).mul(Math.PI).toConst(), c = cos(a).toConst(), s = sin(a).toConst();
        const dir = vec3(rot.x.mul(c).sub(rot.y.mul(s)), rot.y.mul(c).add(rot.x.mul(s)), 0).toConst();
        const paso = dir.xy.mul(pro).mul(radius.div(z)).toConst(); // el radio entero, en pantalla
        const largo = paso.mul(tam).length().toConst();
        const B = normalize(cross(dir, V)).toConst(), T = cross(B, V).toConst();
        const nr = N.sub(B.mul(dot(N, B))).toConst(), nl = nr.length().toConst(), n = nr.div(max(nl, 0.0001)).toConst();
        const nSin = dot(n, T).toConst(), nCos = clamp(dot(n, V), 0, 1).toConst();
        const g = nSin.greaterThanEqual(0).select(1, -1).mul(acos(nCos)).toConst();
        const h0 = dot(V, cross(n, B)).toConst();
        const hx = h0.toVar(), hy = h0.negate().toVar();
        Loop({ start: int(0), end: int(PASOS), type: 'int', name: 'j', condition: '<' }, ({ j }) => {
          const t = float(j).add(salto).div(PASOS).toConst(), t2 = t.mul(t).toConst(), o = paso.mul(t2).toConst(), lejos = largo.mul(t2).greaterThan(LEJOS).toConst();
          hx.assign(mira(p0.add(o).toConst(), lejos, hx));
          hy.assign(mira(p0.sub(o).toConst(), lejos, hy));
        });
        const hp = acos(clamp(hy, -1, 1)).toConst(), hn = acos(clamp(hx, -1, 1)).negate().toConst();
        const tr = (h) => cos(h.mul(2).sub(g)).negate().add(nCos).add(h.mul(2).mul(nSin));
        ao.addAssign(nl.mul(tr(hp).add(tr(hn)).mul(0.25)));
      });
      return pow(clamp(ao.div(DIR), 0, 1), this.scale);
    });
    this._sharedContext = builder.getSharedContext();
    this._currentSamples = this.samples.value;
    for (const m of [this._material, this._matCopia]) { m.contextNode = context(this._sharedContext); m.needsUpdate = true; }
    this._material.fragmentNode = this._ao();
    return this._textureNode;
  }

  dispose() {
    super.dispose();
    this._copia.dispose();
    this._matCopia.dispose();
  }
}
