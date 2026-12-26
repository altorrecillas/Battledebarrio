// SSR de three sin los desenfoques que nadie lee. El nivel que usa cada material es 4·rugosidad², y por encima de la rugosidad en la que el
// reflejo en pantalla deja de contar (SSR_R1 en Pipeline.js) su peso es 0: los dos niveles más borrosos se dibujaban para nada.
import SSRNode from 'three/addons/tsl/display/SSRNode.js';
import { nodeObject, passTexture } from 'three/tsl';

export class SSRCorto extends SSRNode {
  static get type() { return 'SSRCorto'; }

  /** @param rMax rugosidad a partir de la cual el reflejo no cuenta */
  constructor(color, depth, normal, { rMax = 1, ...o }) {
    super(nodeObject(color), nodeObject(depth), nodeObject(normal), o);
    this._blurRenderTarget.texture.mipmaps.length = Math.min(5, Math.ceil(4 * rMax * rMax) + 1);
  }

  getBlurredTextureNode(roughness) {
    this._blurEnabled = true;
    return passTexture(this, this._blurRenderTarget.texture).level(roughness.mul(roughness).mul(4).clamp(0, 4));
  }
}
