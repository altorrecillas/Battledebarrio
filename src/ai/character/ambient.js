// Luz ambiente por soldado: cada uno lleva materiales propios (comparten texturas y shader) con el IBL de la
// escena como envMap explícito, porque three r188 solo aplica material.envMapIntensity cuando material.envMap
// está puesto (si no, usa scene.environmentIntensity, global). El factor sale de la sonda del lightmap
// (src/world/AmbientProbe.js): 1 en la calle, 0.3-0.4 dentro de los edificios.

//
// Con sondas de reflexión locales (src/render/ReflectionProbes.js) el motor instala scene.environmentNode: el
// material lo usa como envNode (tiene prioridad sobre envMap), así que el soldado refleja el sitio donde está.
// El envMap se mantiene igualmente: three solo usa material.envMapIntensity (la escala de la sonda de luz) cuando
// material.envMap existe. Con el nodo de sondas esa escala afecta al cielo (difusa y especular); la especular de
// las sondas viene ya en unidades de escena (dividida por materialEnvIntensity) y no se escala.

/** Copia de un material compartido con el IBL de la escena propio (intensidad base en userData.envBase). */
export function ownMaterial(m, scene) {
  const c = m.clone();
  Object.defineProperty(c.userData, 'origen', { value: m, enumerable: false, configurable: true }); // comparten los nodos de sombra (materialPatches.js); fuera de copias y JSON
  if (scene?.environment) {
    c.envMap = scene.environment;
    c.envMapIntensity = (m.envMapIntensity ?? 1) * (scene.environmentIntensity ?? 1);
  }
  if (scene?.environmentNode) c.envNode = scene.environmentNode;
  c.userData.envBase = c.envMapIntensity;
  return c;
}

/** Escala el IBL de los materiales propios de un soldado (k: factor de la sonda). */
export function applyAmbient(mats, k) {
  for (const m of mats) {
    if (!m.envMap) continue;
    const v = (m.userData.envBase ?? 1) * k;
    if (Math.abs(m.envMapIntensity - v) > 1e-3) m.envMapIntensity = v;
  }
}
