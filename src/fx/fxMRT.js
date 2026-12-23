// Efectos transparentes (partículas, decals, trazadoras, cristales) frente al MRT del pase del mundo.
//
// El pase del mundo escribe varios destinos a la vez: output + normal (AO/SSGI) + velocity (TRAA,
// desenfoque) + diffuseColor (SSGI). Para los destinos que no son 'output', three.js usa por defecto
// SIN mezcla, así que cada quad transparente sobrescribía la normal y la velocidad del suelo o la pared
// que tiene detrás con las del propio quad: el GTAO calculaba la oclusión con normales "de cartel" y
// aparecían cuadrados oscuros con el patrón de ruido del AO (y fantasmas en el TRAA).
//
// Solución en dos partes (ambas necesarias; el backend aplica la mezcla del MRT del PASE, no la del
// material):
//  1) fxOnlyColor(material): el material emite vec4(0) (alfa 0) en esos destinos.
//  2) protectGBuffer(engine): en el MRT del pase, esos destinos usan la mezcla del MATERIAL.
//     · Materiales opacos: sin mezcla (el blending global está desactivado) → escriben normal y
//       velocidad como siempre.
//     · Transparentes del mundo: emiten alfa 1 en la normal → mismo resultado que antes.
//     · Nuestros efectos: alfa 0 con mezcla SrcAlpha/One… → el destino queda intacto.
//  Si el backend no admite mezcla por destino (WebGL sin OES_draw_buffers_indexed, WebGPU en modo
//  compatibilidad) usa la mezcla del material en todos, que con alfa 0 tampoco toca nada.
import * as THREE from 'three/webgpu';
import { mrt, vec4 } from 'three/tsl';

const GBUFFER = ['normal', 'velocity', 'diffuseColor', 'emissive', 'metalrough', 'albedo'];
let _shared = null;
const _materialBlend = new THREE.BlendMode(THREE.MaterialBlending);
const _patched = new WeakSet();

export function fxMRT() {
  if (_shared) return _shared;
  const outputs = {};
  for (const k of GBUFFER) outputs[k] = vec4(0);
  _shared = mrt(outputs);
  return _shared;
}

/** Marca un material transparente para que no escriba en los destinos auxiliares del pase. */
export function fxOnlyColor(material) {
  material.mrtNode = fxMRT();
  return material;
}

/**
 * Hace que los destinos auxiliares del MRT del pase del mundo usen la mezcla del material.
 * Idempotente; llamar de nuevo si el pipeline se reconstruye (cambio de calidad).
 * @returns {object|null} el pase parcheado (para detectar reconstrucciones)
 */
export function protectGBuffer(engine) {
  const pass = engine?.pipeline?.scenePass || null;
  const m = pass ? (typeof pass.getMRT === 'function' ? pass.getMRT() : pass._mrt) : null;
  if (!m || !m.isMRTNode || _patched.has(m)) return pass;
  for (const k of GBUFFER) {
    if (m.outputNodes && m.outputNodes[k] !== undefined && typeof m.setBlendMode === 'function') m.setBlendMode(k, _materialBlend);
  }
  _patched.add(m);
  return pass;
}
