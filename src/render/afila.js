// Afilado RCAS (FSR 1 de AMD, el mismo cálculo que SharpenNode de three) como función: se aplica dentro del pase que compone el arma, y
// así no gasta un pase propio.
import { Fn, float, vec3, vec4, ivec2, max, min, exp2, floor, textureLoad, textureSize } from 'three/tsl';

/** @param tex nodo de textura · @param p coordenadas de pantalla 0..1 · @param nitidez 0 = máxima, 2 = ninguna */
export const afila = (tex, p, nitidez) => Fn(() => {
  const tam = ivec2(textureSize(textureLoad(tex))).toConst();
  const c = ivec2(floor(p.mul(tam))).toConst();
  const lee = (x, y) => textureLoad(tex, c.add(ivec2(x, y)));
  const e = lee(0, 0).toConst(), b = lee(0, -1).rgb.toConst(), d = lee(-1, 0).rgb.toConst(), f = lee(1, 0).rgb.toConst(), h = lee(0, 1).rgb.toConst();
  const mn = min(min(b, d), min(f, h)).toConst(), mx = max(max(b, d), max(f, h)).toConst();
  const a = min(mn, e.rgb).div(mx.mul(4)), z = vec3(1).sub(max(mx, e.rgb)).div(mn.mul(4).sub(4));
  const l = max(a.negate(), z).toConst();
  const k = max(float(-0.1875), min(max(l.r, max(l.g, l.b)), 0)).mul(exp2(nitidez.negate())).toConst();
  return vec4(b.add(d).add(f).add(h).mul(k).add(e.rgb).div(k.mul(4).add(1)), e.a);
})();
