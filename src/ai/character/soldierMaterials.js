// Materiales de los soldados realistas (NodeMaterial → compatibles con WebGPU/WebGL2, SSR y el MRT metalrough).
//
// Cuerpo (opaco): uniforme + botas + cabeza en una sola malla. UV u∈[0,1] = atlas del uniforme del bando,
// u∈[1,2] = atlas de la cara. La piel lleva difusa envolvente (wrap) teñida de rojo y transluminiscencia en
// orejas/nariz (canal B del ORM de la cabeza); la tela lleva brillo de fibras (sheen) y poca especular.
// Equipo (alpha test): placas, cintas, casco, gafas, ojos, cejas y pestañas en el atlas RGBA del bando.
//
// Todos los clones (ownMaterial de ambient.js) comparten los nodos → el mismo programa de sombreado.
import * as THREE from 'three/webgpu';
import { texture, uv, vec2, vec3, float, step, mix, normalMap, normalView, positionViewDirection, diffuseColor } from 'three/tsl';
import { normalTexel } from '../../core/TextureCompressor.js';

const RECIPROCAL_PI = 1 / Math.PI;

class BodyLightingModel extends THREE.PhysicalLightingModel {
  direct({ lightDirection, lightColor, reflectedLight }, builder) {
    const m = builder.material;
    if (m.skinNode) {
      const ndl = normalView.dot(lightDirection);
      // difusa envolvente: luz que la piel "dobla" más allá del terminador (dispersión subsuperficial barata)
      const w = float(0.5);
      const wrap = ndl.add(w).div(w.add(1.0)).clamp().sub(ndl.clamp());
      const tint = vec3(0.95, 0.42, 0.3);
      const extra = wrap.mul(tint).mul(m.skinNode);
      // transluminiscencia (contraluz en orejas, aletas de la nariz)
      const h = lightDirection.add(normalView.mul(0.25)).normalize();
      const back = positionViewDirection.dot(h.negate()).clamp().pow(3.0).mul(m.sssNode).mul(1.2);
      const add = extra.add(vec3(1.0, 0.28, 0.16).mul(back));
      reflectedLight.directDiffuse.addAssign(add.mul(lightColor).mul(diffuseColor.rgb).mul(RECIPROCAL_PI));
    }
    super.direct({ lightDirection, lightColor, reflectedLight }, builder);
  }
}

export class SoldierBodyMaterial extends THREE.MeshPhysicalNodeMaterial {
  static get type() {
    return 'SoldierBodyMaterial';
  }

  constructor(params) {
    super(params);
    this.skinNode = null;
    this.sssNode = null;
  }

  setupLightingModel() {
    return new BodyLightingModel(this.useClearcoat, this.useSheen, this.useIridescence, this.useAnisotropy, this.useTransmission, this.useDispersion);
  }

  copy(source) {
    super.copy(source);
    this.skinNode = source.skinNode;
    this.sssNode = source.sssNode;
    return this;
  }
}

/**
 * Material del cuerpo. tex = { uniform, head, bodyN, bodyORM } (normal y ORM en un atlas [uniforme | cabeza]) o, con
 * assets antiguos, { uniform, uniformN, uniformORM, head, headN, headORM } (THREE.Texture).
 */
export function makeBodyMaterial(tex, name) {
  const m = new SoldierBodyMaterial();
  m.name = name;
  const U = uv();
  const head = step(1.0, U.x); // 1 en la cabeza
  const uvH = vec2(U.x.sub(1.0), U.y);
  const cU = texture(tex.uniform, U);
  const cH = texture(tex.head, uvH);
  // normal y ORM: atlas combinado [uniforme | cabeza] (u/2) si existe → 4 texturas propias en vez de 6
  const uvB = vec2(U.x.mul(0.5), U.y);
  const nB = tex.bodyN ? texture(tex.bodyN, uvB) : null;
  const oB = tex.bodyORM ? texture(tex.bodyORM, uvB) : null;
  const oH = oB ?? texture(tex.headORM, uvH);
  const orm = oB ?? mix(texture(tex.uniformORM, U), oH, head);
  // alfa del atlas de la cara = 1 - 0,9·pelo (barba y cuero cabelludo)
  const hair = cH.a.oneMinus().div(0.9).clamp().mul(head);
  m.colorNode = mix(cU.rgb, cH.rgb, head);
  m.normalNode = nB
    ? normalMap(normalTexel(nB, tex.bodyN))
    : normalMap(mix(normalTexel(texture(tex.uniformN, U), tex.uniformN), normalTexel(texture(tex.headN, uvH), tex.headN), head));
  // el pelo es mate y fibroso: más rugosidad, menos especular, brillo de fibras (sheen) y sin dispersión de piel
  m.roughnessNode = mix(orm.g, float(0.62), hair);
  m.metalnessNode = float(0);
  m.aoNode = orm.r;
  // especular: tela ~2 % de F0, piel ~2,8 %
  m.specularIntensityNode = mix(float(0.5), float(0.7), head).mul(hair.mul(-0.45).add(1.0));
  // brillo de fibras en la tela (color del propio tejido, aclarado) y en el pelo
  m.sheenNode = mix(cU.rgb.mul(0.6).add(0.06), cH.rgb.mul(1.5).add(0.025), head).mul(head.oneMinus().add(hair));
  m.sheenRoughnessNode = mix(float(0.7), float(0.45), hair);
  m.skinNode = head.mul(hair.mul(-0.75).add(1.0));
  m.sssNode = oH.b.mul(head).mul(hair.oneMinus());
  m.envMapIntensity = 1.0;
  return m;
}

/** Material del equipo: atlas RGBA (alfa recortada: cejas, pestañas, bordes de tela), normal y ORM. */
export function makeGearMaterial(tex, name) {
  const m = new THREE.MeshStandardNodeMaterial({
    map: tex.color,
    normalMap: tex.normal,
    roughnessMap: tex.orm,
    metalnessMap: tex.orm,
    aoMap: tex.orm,
    roughness: 1,
    metalness: 1,
    alphaTest: 0.5,
  });
  // Sin retoque del color: el atlas ya trae albedos de tela reales (nailon negro 3-6 %, plástico ~3 %) y la oclusión por
  // variante de blender/gear_ao.py. La subida de negros que había aquí (pie de la curva hasta ~3,4 %) se probó el 23-12
  // con las cajas del equipo ya del derecho: apenas cambiaba nada y volvía grisáceo el plástico negro (cascos de la
  // diadema, gafas), así que se quitó.
  m.name = name;
  m.envMapIntensity = 1.0;
  return m;
}
