// Material del equipo táctico (NodeMaterial: WebGPU y WebGL2). Lee tres texturas propias: color del bando, normal y ORM
// (R oclusión, G rugosidad, B metal), hechas por tools/characters/blender/hs_equipo_texturas.py.
//
// - Los mapas se hornean con +Y = +v de Blender y la v de glTF va hacia abajo: de ahí el vec2(1, -1) de la normal.
// - No hay alfa recortada (las piezas son malla cerrada), así que el equipo entra en el descarte temprano por profundidad.
// - El nailon y el punto reflejan de frente cerca del 2 %, y el polímero, el 4 %: la especular baja con la rugosidad.
import * as THREE from 'three/webgpu';
import { texture, uv, vec2, float, normalMap, smoothstep, mix, max } from 'three/tsl';
import { normalTexel } from '../../core/TextureCompressor.js';

/** Sube el color sin quemar lo que ya es vivo o claro (brazalete, etiquetas): por encima de 0,25 el aumento se apaga y a 0,6 ya no hay. */
export function aclara(c, luz) {
  return luz === 1 ? c : c.mul(mix(float(luz), float(1), smoothstep(0.25, 0.6, max(c.r, max(c.g, c.b)))));
}

/**
 * @param {{color: THREE.Texture, normal: THREE.Texture, orm: THREE.Texture}} tex
 * @param {string} name
 * @param {number} luz  cuánto se aclara el color (1 = como está horneado)
 */
export function materialEquipo(tex, name, luz = 1) {
  const m = new THREE.MeshPhysicalNodeMaterial();
  m.name = name;
  const U = uv();
  const orm = texture(tex.orm, U);
  m.colorNode = aclara(texture(tex.color, U).rgb, luz);
  m.normalNode = normalMap(normalTexel(texture(tex.normal, U), tex.normal), vec2(1, -1));
  m.roughnessNode = orm.g;
  m.metalnessNode = orm.b;
  m.aoNode = orm.r;
  m.specularIntensityNode = mix(float(1), float(0.5), smoothstep(0.55, 0.8, orm.g));
  m.envMapIntensity = 1;
  return m;
}
