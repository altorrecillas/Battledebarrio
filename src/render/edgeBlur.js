// Filtro de máscaras con ruido (oclusión ambiental, sombras de contacto) que no mezcla superficies distintas.
import { Fn, vec2, float, clamp, smoothstep, textureSize, getViewPosition, unpackRGBToNormal } from 'three/tsl';

// Molinete de cuatro lecturas bilineales: cada una promedia 2 × 2 texeles y entre todas cubren 16 distintos alrededor del centro
const TAPS = [[-1.5, -0.5], [0.5, -1.5], [1.5, 0.5], [-0.5, 1.5]];

/**
 * Media de 17 texeles alrededor de p. Una muestra cuenta si está en el plano de la superficie del centro y mira hacia el mismo
 * lado. Comparar profundidades a secas no sirve: para aceptar un suelo de canto hay que tolerar tanto que las hojas de un árbol
 * a 25 m se mezclan entre sí y la copa pierde el contraste.
 * @param tex nodo de textura (canal r) con filtro lineal
 * @param depthTex, normalTex nodos de textura del pase del mundo (profundidad y normal de vista empaquetada)
 * @param p coordenadas de pantalla 0..1
 * @param projInv inversa de la proyección de la cámara (nodo mat4)
 */
export const edgeBlur = (tex, depthTex, normalTex, p, projInv) => Fn(() => {
  const at = (q) => getViewPosition(q, depthTex.sample(q).r, projInv);
  const normal = (q) => unpackRGBToNormal(normalTex.sample(q).rgb).normalize();
  const P = at(p).toConst();
  const N = normal(p).toConst();
  const px = vec2(1).div(vec2(textureSize(tex, 0))).toConst();
  const tol = float(1).div(P.z.negate().mul(0.0009).add(0.004)).toConst(); // 1 / (6 mm a 2 m, 26 mm a 25 m)
  const sum = tex.sample(p).r.toVar();
  const w = float(1).toVar();
  for (const [x, y] of TAPS) {
    const q = p.add(px.mul(vec2(x, y))).toConst();
    const off = at(q).sub(P).dot(N).abs().mul(tol);
    const k = clamp(float(1.6).sub(off), 0, 1).mul(smoothstep(0.45, 0.9, normal(q).dot(N))).mul(4).toConst();
    sum.addAssign(tex.sample(q).r.mul(k));
    w.addAssign(k);
  }
  return sum.div(w);
})();
