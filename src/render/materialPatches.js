// Ajustes a los materiales de three.js que valen para todo el juego. Se importa una vez, desde Engine.
import * as THREE from 'three/webgpu';
import { cross, dFdx, dFdy, positionWorld } from 'three/tsl';
import { faceP, hasCutout } from './SunShadows.js';

// glTF guarda oclusión, rugosidad y metal en los tres canales de una sola imagen, pero three la enlaza y la lee tres veces. Son
// dos huecos de textura y dos lecturas de más en cada coche, arma y objeto, y WebGPU solo admite 16 por sombreador: con las
// cascadas de sombra y las sondas, la granada pedía 17 y no se dibujaba. Si comparten imagen, comparten también la lectura.
const shared = (m, k) => !!m?.roughnessMap && m[k] === m.roughnessMap;

const proto = THREE.MaterialNode.prototype;
const { setup, getTexture } = proto;
let _current = null;
proto.setup = function (builder) {
  const prev = _current;
  _current = builder.context.material ?? builder.material;
  try { return setup.call(this, builder); } finally { _current = prev; }
};
proto.getTexture = function (property) {
  const same = (property === 'metalness' || property === 'ao') && shared(_current, `${property}Map`);
  return getTexture.call(this, same ? 'roughness' : property);
};

// Plano del triángulo para la sombra del sol, calculado antes de recortar por alfa (ver faceP en SunShadows.js).
const { setupDiffuseColor } = THREE.NodeMaterial.prototype;
THREE.NodeMaterial.prototype.setupDiffuseColor = function (builder) {
  if (this.lights && hasCutout(this)) faceP.assign(cross(dFdx(positionWorld), dFdy(positionWorld)));
  return setupDiffuseColor.call(this, builder);
};

// Sombra de los materiales con recorte: three fabrica unos nodos por material, y con ellos una clave distinta y un sombreador montado
// otra vez (5-10 ms) para cada soldado, aunque todos sean copias del mismo material. Las copias (userData.origen: ver ambient.js)
// usan los del original; el programa ya era el mismo.
const IGUALES = ['map', 'colorNode', 'castShadowNode', 'maskShadowNode', 'maskNode', 'depthNode', 'castShadowPositionNode', 'positionNode', 'alphaTest', 'alphaHash', 'transparent'];
const R = Object.getPrototypeOf(THREE.WebGPURenderer.prototype), nodosDeSombra = R._getShadowNodes;
if (nodosDeSombra) {
  R._getShadowNodes = function (m) {
    const o = m.userData.origen;
    return nodosDeSombra.call(this, o && IGUALES.every((k) => o[k] === m[k]) ? o : m);
  };
}

// dos materiales iguales salvo en esto necesitan programas distintos
for (const C of [THREE.Material, THREE.NodeMaterial]) {
  const key = C.prototype.customProgramCacheKey;
  C.prototype.customProgramCacheKey = function () {
    return `${key.call(this)}${shared(this, 'metalnessMap') ? '|m' : ''}${shared(this, 'aoMap') ? '|a' : ''}`;
  };
}
