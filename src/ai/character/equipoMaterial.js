// Material del equipo táctico (NodeMaterial: WebGPU y WebGL2). Lee tres texturas propias: color del bando, normal y ORM
// (R oclusión, G rugosidad, B metal), hechas por tools/characters/blender/hs_equipo_texturas.py.
//
// - Los mapas se hornean con +Y = +v de Blender y la v de glTF va hacia abajo: de ahí el vec2(1, -1) de la normal.
// - No hay alfa recortada (las piezas son malla cerrada), así que el equipo entra en el descarte temprano por profundidad.
// - El nailon y el punto reflejan de frente cerca del 2 %, y el polímero, el 4 %: la especular baja con la rugosidad.
import * as THREE from 'three/webgpu';
import { texture, uv, vec2, float, normalMap, smoothstep, mix } from 'three/tsl';
import { normalTexel } from '../../core/TextureCompressor.js';

/**
 * @param {{color: THREE.Texture, normal: THREE.Texture, orm: THREE.Texture}} tex
 * @param {string} name
 */
export function materialEquipo(tex, name) {
  const m = new THREE.MeshPhysicalNodeMaterial();
  m.name = name;
  const U = uv();
  const orm = texture(tex.orm, U);
  m.colorNode = texture(tex.color, U).rgb;
  m.normalNode = normalMap(normalTexel(texture(tex.normal, U), tex.normal), vec2(1, -1));
  m.roughnessNode = orm.g;
  m.metalnessNode = orm.b;
  m.aoNode = orm.r;
  m.specularIntensityNode = mix(float(1), float(0.5), smoothstep(0.55, 0.8, orm.g));
  m.envMapIntensity = 1;
  return m;
}
