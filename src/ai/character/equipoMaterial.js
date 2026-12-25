// Material del equipo táctico (NodeMaterial: WebGPU y WebGL2). Lee tres texturas propias: color del bando, normal y ORM
// (R oclusión, G rugosidad, B metal), hechas por tools/characters/blender/hs_equipo_texturas.py.
//
// - Los mapas se hornean con +Y = +v de Blender y la v de glTF va hacia abajo: de ahí el vec2(1, -1) de la normal.
// - No hay alfa recortada (las piezas son malla cerrada), así que el equipo entra en el descarte temprano por profundidad.
// - El nailon y el punto reflejan de frente cerca del 2 %, y el polímero, el 4 %: la especular baja con la rugosidad.
import * as THREE from 'three/webgpu';
import { texture, uv, vec2, float, normalMap, smoothstep, mix, max, min, vec3, dot } from 'three/tsl';
import { normalTexel } from '../../core/TextureCompressor.js';

/** Sube el color sin quemar lo que ya es vivo o claro (brazalete, etiquetas): por encima de 0,25 el aumento se apaga y a 0,6 ya no hay. */
export function aclara(c, luz) {
  return luz === 1 ? c : c.mul(mix(float(luz), float(1), smoothstep(0.25, 0.6, max(c.r, max(c.g, c.b)))));
}

/** El brazalete es tela teñida, no plástico: lo muy vivo pierde un 30 % de color. Lo demás del equipo es casi gris y no cambia. */
function tintado(c) {
  return mix(c, vec3(dot(c, vec3(0.2126, 0.7152, 0.0722))).mul(0.96), viva(c).mul(0.3));
}

/** 1 en lo muy vivo (brazalete). No se aclara: el aumento depende de lo claro que sea cada téxel y convertía el sombreado del horneado en manchas. */
function viva(c) {
  const a = max(c.r, max(c.g, c.b)), b = min(c.r, min(c.g, c.b));
  return smoothstep(0.66, 0.84, a.sub(b).div(a.add(0.02))).mul(smoothstep(0.08, 0.18, a));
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
  const c = texture(tex.color, U).rgb;
  m.colorNode = tintado(mix(aclara(c, luz), c, viva(c)));
  m.normalNode = normalMap(normalTexel(texture(tex.normal, U), tex.normal), vec2(1, -1));
  m.roughnessNode = orm.g;
  m.metalnessNode = orm.b;
  m.aoNode = orm.r;
  m.specularIntensityNode = mix(float(1), float(0.5), smoothstep(0.55, 0.8, orm.g));
  m.envMapIntensity = 1;
  return m;
}
