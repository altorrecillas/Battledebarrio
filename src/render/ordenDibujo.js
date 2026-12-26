// Orden de dibujo de lo opaco: primero lo que tiene un punto más cerca de la cámara.
//
// three ordena por el centro de cada objeto. Aquí las paredes de un material van fundidas en mallas grandes, y el centro de una
// calle entera no dice nada de lo cerca que está la pared de al lado: se sombreaban los coches de detrás y luego la fachada que los tapa.
// Con la distancia a la caja, lo que rodea a la cámara va primero y lo de detrás ya no se sombrea. Misma imagen, menos trabajo.
import * as THREE from 'three/webgpu';

const _p = new THREE.Vector3(), ojo = new THREE.Vector3();
const cajas = new WeakMap(); // de lo que no se mueve
let turno = 0;

function caja(o) {
  let c = cajas.get(o);
  if (c !== undefined) return c;
  const g = o.geometry;
  if (!g.boundingBox) g.computeBoundingBox();
  c = g.boundingBox && !g.boundingBox.isEmpty() ? g.boundingBox.clone().applyMatrix4(o.matrixWorld) : null;
  cajas.set(o, c);
  return c;
}

const lejos = (q) => {
  const o = q.object;
  if (q.turno === turno && q.de === o) return q.lejos;
  q.turno = turno;
  q.de = o;
  let d;
  if (o.isInstancedMesh || o.isSkinnedMesh || o.matrixAutoUpdate) {
    const s = o.boundingSphere || o.geometry.boundingSphere;
    if (s) d = Math.max(0, _p.copy(s.center).applyMatrix4(o.matrixWorld).distanceTo(ojo) - s.radius * o.matrixWorld.getMaxScaleOnAxis());
    else d = 0;
  } else d = caja(o)?.distanceToPoint(ojo) ?? 0;
  return (q.lejos = d + q.z * 0.001); // los que rodean a la cámara, entre sí, como antes
};

const porCercania = (a, b) => a.groupOrder - b.groupOrder || a.renderOrder - b.renderOrder || lejos(a) - lejos(b) || a.id - b.id;

/** Lo pone en lo que se dibuja desde la cámara del jugador; las sombras y el arma siguen con el orden de three. */
export function ordena({ antesDeDibujar, vmScene, camera }) {
  antesDeDibujar.set('orden', (renderer, cam) => {
    const mundo = cam === camera;
    renderer.setOpaqueSort(mundo ? porCercania : null);
    if (mundo) { turno++; ojo.setFromMatrixPosition(cam.matrixWorld); }
  });
  vmScene.onBeforeRender = (renderer) => renderer.setOpaqueSort(null);
}
