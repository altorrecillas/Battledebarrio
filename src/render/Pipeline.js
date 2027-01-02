// Pipeline de post-procesado AAA con TSL (WebGPU y fallback WebGL2).
//
// Grafo:
//   SSR (reflejos en pantalla, del frame anterior)  →  scenePass (MRT: color HDR, normal, diffuse, velocity,
//     rugosidad); los materiales del mundo leen el SSR reproyectado como luz especular indirecta [Alta/Ultra]
//     y las sombras de contacto, también del frame anterior, solo en la luz directa del sol [Alta/Ultra]
//     → AO (GTAO) o SSGI (GI + AO en pantalla)          [según preset]
//     → TRAA (anti-aliasing temporal) + sharpen (CAS)   [según preset]
//     → motion blur por objeto                          [opcional]
//   viewmodelPass (escena del arma, otra cámara/FOV, MSAA 4x, fondo transparente)
//     → composición "over" premultiplicada sobre el mundo
//   → bloom HDR + lens flare + rayos de sol en pantalla (crepusculares) → exposición (+ autoexposición)
//   → exposición local (baja las zonas grandes muy claras y sube un poco las muy oscuras, sin tocar el contraste fino)
//   → tone mapping (ACES/AgX/Neutral) + sRGB (renderOutput)
//   → gradación de color (contraste, saturación, split toning) → aberración cromática sutil
//   → viñeta, borde de daño, destello, grano → FXAA (solo si no hay TRAA)
import * as THREE from 'three/webgpu';
import { ordena } from './ordenDibujo.js';
import {
  pass, mrt, output, normalView, velocity, diffuseColor, packNormalToRGB, unpackRGBToNormal,
  sample, vec2, vec3, vec4, float, int, uniform, mix, screenUV, renderOutput, smoothstep, luminance,
  convertToTexture, rtt, log2, exp2, rand, time, max, clamp, step, Fn, Loop, texture, uv,
  roughness, metalness, clearcoat, clearcoatRoughness, builtinIndirectSpecularContext, builtinShadowContext, reference,
} from 'three/tsl';
import { comun } from './comun.js';
import { AoLigera } from './AoLigera.js';
import { ao } from 'three/addons/tsl/display/GTAONode.js';
import { ssgi } from 'three/addons/tsl/display/SSGINode.js';
import { traa } from 'three/addons/tsl/display/TRAANode.js';
import { bloom } from 'three/addons/tsl/display/BloomNode.js';
import { gaussianBlur } from 'three/addons/tsl/display/GaussianBlurNode.js';
import { fxaa } from 'three/addons/tsl/display/FXAANode.js';
import { sharpen } from 'three/addons/tsl/display/SharpenNode.js';
import { lensflare } from 'three/addons/tsl/display/LensflareNode.js';
import { chromaticAberration } from 'three/addons/tsl/display/ChromaticAberrationNode.js';
import { motionBlur } from 'three/addons/tsl/display/MotionBlur.js';
import { ContactShadowNode, SunDetailNode } from './ContactShadows.js';
import { edgeBlur } from './edgeBlur.js';
import { BloomAtlas } from './BloomAtlas.js';
import { afila } from './afila.js';
import { SSRCorto } from './SSRCorto.js';

const RAY_SAMPLES = 36;
// Autoexposición: la luminancia del mundo se mide en una textura pequeña (log2 codificado en RGBA8)
const MATERIAL_BLEND = new THREE.BlendMode(THREE.MaterialBlending);

// SSR: por encima de SSR_R1 de rugosidad no se traza (revoco, piedra, asfalto seco: su reflejo es el del
// entorno); entre SSR_R0 y SSR_R1 el reflejo en pantalla se funde con el del entorno sin costura.
const SSR_R0 = 0.3;
const SSR_R1 = 0.62;
const ssrWeight = (r) => float(1).sub(smoothstep(SSR_R0, SSR_R1, r));

/**
 * Destino 'metalrough' del pase del mundo: (rugosidad, peso del SSR, metal, 1). Solo los materiales PBR
 * opacos escriben su rugosidad. El resto emite vec4(0): los opacos sin PBR (cielo, sin iluminar; en GLSL
 * su rugosidad quedaría sin inicializar) quedan como "no refleja", y los transparentes (calcas, agua), con
 * alfa 0 y la mezcla del material, no pisan la rugosidad del suelo que tienen debajo.
 */
/**
 * Normal de vista empaquetada y, en el canal alfa, cuánta oclusión de pantalla admite la superficie. Las hojas ya traen horneada la
 * sombra de la copa (textura y vértice): sumarles la de pantalla, que toma cada racimo por un muro, dejaba manojos negros.
 */
const LEAF_AO = comun(0.3);
class NormalAONode extends THREE.Node {
  static get type() { return 'NormalAONode'; }

  constructor() { super('vec4'); }

  setup(builder) {
    const m = builder.material;
    const k = m?.isFoliageMaterial ? mix(float(1), LEAF_AO, float(m.foliageParams.leafK ?? 1)) : m?.aoPantalla ?? float(1); // aoPantalla: sea.js
    return vec4(packNormalToRGB(normalView), k);
  }
}

class SSRSurfaceNode extends THREE.Node {
  static get type() { return 'SSRSurfaceNode'; }
  constructor() { super('vec4'); }
  setup(builder) {
    const m = builder.material;
    if (m && (m.isMeshStandardNodeMaterial || m.isMeshStandardMaterial) && !m.transparent) {
      // con laca (coches), el reflejo que se ve es el suyo y no el del pigmento de debajo
      const r = m.useClearcoat ? mix(roughness, clearcoatRoughness, clearcoat) : roughness;
      return vec4(r, ssrWeight(r), metalness, 1.0);
    }
    return vec4(0.0);
  }
}

// Suciedad de la lente (procedural, una vez): motas, manchas difusas, bokeh hexagonal y algún arrastre de dedo.
// Multiplica el bloom: solo se ve cuando entra mucha luz (el sol, un fogonazo, una explosión), como en cámara real.
let _lensDirtTex = null;
function lensDirtTexture() {
  if (_lensDirtTex) return _lensDirtTex;
  const W = 1024, H = 576;
  const cv = document.createElement('canvas');
  cv.width = W; cv.height = H;
  const g = cv.getContext('2d');
  let seed = 1337;
  const rnd = () => { seed = (seed * 16807) % 2147483647; return (seed - 1) / 2147483646; };
  g.fillStyle = '#000';
  g.fillRect(0, 0, W, H);
  g.globalCompositeOperation = 'lighter';
  const blob = (x, y, r, a) => {
    const gr = g.createRadialGradient(x, y, 0, x, y, r);
    gr.addColorStop(0, `rgba(255,255,255,${a})`);
    gr.addColorStop(1, 'rgba(255,255,255,0)');
    g.fillStyle = gr;
    g.beginPath(); g.arc(x, y, r, 0, Math.PI * 2); g.fill();
  };
  // manchas grandes y difusas, más hacia los bordes
  for (let i = 0; i < 46; i++) {
    const x = rnd() * W, y = rnd() * H;
    const edge = Math.min(1, Math.hypot((x / W - 0.5) * 2, (y / H - 0.5) * 2));
    blob(x, y, 25 + rnd() * 95, 0.04 + 0.12 * edge * rnd());
  }
  // motas de polvo
  for (let i = 0; i < 260; i++) blob(rnd() * W, rnd() * H, 1.5 + rnd() * rnd() * 9, 0.12 + rnd() * 0.5);
  // bokeh hexagonal: relleno tenue y borde difuminado (un contorno nítido se lee como un dibujo sobre la pantalla)
  g.filter = 'blur(2px)';
  for (let i = 0; i < 14; i++) {
    const x = rnd() * W, y = rnd() * H, r = 10 + rnd() * 26, rot = rnd();
    g.fillStyle = `rgba(255,255,255,${0.03 + rnd() * 0.05})`;
    g.beginPath();
    for (let k = 0; k < 6; k++) {
      const a = rot + (k / 6) * Math.PI * 2;
      const px = x + Math.cos(a) * r, py = y + Math.sin(a) * r;
      if (k === 0) g.moveTo(px, py); else g.lineTo(px, py);
    }
    g.closePath(); g.fill();
  }
  g.filter = 'none';
  // arrastres (huellas de dedo)
  g.lineCap = 'round';
  for (let i = 0; i < 7; i++) {
    let x = rnd() * W, y = rnd() * H;
    g.strokeStyle = `rgba(255,255,255,${0.025 + rnd() * 0.035})`;
    g.lineWidth = 18 + rnd() * 30;
    g.beginPath(); g.moveTo(x, y);
    for (let k = 0; k < 4; k++) { x += (rnd() - 0.5) * 220; y += (rnd() - 0.3) * 120; g.lineTo(x, y); }
    g.stroke();
  }
  const tex = new THREE.CanvasTexture(cv);
  tex.colorSpace = THREE.NoColorSpace;
  tex.generateMipmaps = true;
  tex.minFilter = THREE.LinearMipmapLinearFilter;
  _lensDirtTex = tex;
  return tex;
}
export const LOCAL_EXPOSURE = { hi: 0.45, lo: 0.18 }; // de serie; cada mapa puede ajustarla (postFX.localHi, localLo)
const LOCAL_W = 120, LOCAL_H = 68; // mapa de la exposición local
const LOCAL_HI = Math.log2(0.42), LOCAL_LO = Math.log2(0.06); // entre estas dos luces (ya expuestas) no se toca nada
const LUM_W = 48;
const LUM_H = 27;
const LOG_MIN = -11; // rango de log2(luminancia) codificado en 0..1
const LOG_RANGE = 18;
const _v = new THREE.Vector3();
const _fwd = new THREE.Vector3();
const _size = new THREE.Vector2();

export class Pipeline {
  constructor(engine) {
    this.engine = engine;
    this.rp = null;
    this.preset = null;
    // Uniformes que otros sistemas pueden animar (HUD, jugador, explosiones, mundo...)
    this.u = {
      exposure: uniform(1.0),
      contrast: uniform(1.05),
      saturation: uniform(1.06),
      vignette: uniform(0.32),
      grain: uniform(0.022),
      damage: uniform(0.0), // 0..1 borde rojo
      lowHealth: uniform(0.0), // 0..1 desaturación y oscurecimiento
      flash: uniform(0.0), // 0..1 destello blanco
      aoStrength: uniform(1.0),
      leafAO: LEAF_AO, // parte de la oclusión de pantalla que reciben las hojas
      aoBlur: uniform(1.0), // 0 = oclusión sin filtrar (para comparar)
      giStrength: comun(1.0),
      ssrStrength: comun(1.0), // 0 = sin reflejos en pantalla (solo los del entorno)
      contactStrength: comun(1.0), // 0 = sin sombras de contacto (solo los mapas de sombra)
      microShadow: comun(0.6), // cuánto cierran al sol rasante las cavidades que marca la textura de oclusión
      sunDir: comun(new THREE.Vector3(0, 1, 0)), // hacia el sol, en espacio de mundo
      // nitidez tras el TAA (CAS): 0 = máxima, 2 = ninguna. Con supermuestreo se afila más, porque la reducción
      // a la resolución de pantalla vuelve a suavizar (lo ajusta Engine._applySize)
      sharpness: uniform(0.55),
      shadowTint: uniform(new THREE.Color(0.95, 0.99, 1.05)),
      highlightTint: uniform(new THREE.Color(1.05, 1.0, 0.94)),
      // Rayos de sol en pantalla
      sunUV: uniform(new THREE.Vector2(0.5, 0.3)),
      sunFade: uniform(0.0),
      raysStrength: uniform(0.9),
      raysDecay: uniform(0.955),
      raysDensity: uniform(0.9),
      raysColor: uniform(new THREE.Color(1.0, 0.78, 0.52)),
      flareStrength: uniform(0.05),
      lensDirt: uniform(4.5), // cuánto realza la suciedad de la lente el bloom (0 = lente limpia)
      motionBlurAmount: uniform(0.6),
      chroma: uniform(0.05), // aberración cromática sutil (solo Ultra)
      aspect: uniform(16 / 9),
      // Exposición local: pasos de luz que se quitan por cada paso que una zona se pasa de clara (hi) o se dan a la oscura (lo)
      localHi: uniform(LOCAL_EXPOSURE.hi),
      localLo: uniform(LOCAL_EXPOSURE.lo),
      autoExposure: uniform(1.0), // multiplicador de la adaptación del ojo (lo calcula _measureLuminance)
    };
    // Adaptación del ojo: se aclara despacio en sitios oscuros y se oscurece rápido ante el sol.
    // refLum: luminancia media "normal" (exposición 1); strength: 0 = sin compensar, 1 = compensación total.
    this.autoExposure = { enabled: true, refLum: 0.22, strength: 0.35, min: 0.7, max: 1.45, speedUp: 1.1, speedDown: 2.6,
      target: 1, avgLum: 0, frame: 0, pending: false };
    this._lumSrc = texture(new THREE.Texture());
    this._lumRT = null;
    this._lumQuad = null;
    this.bakedGI = false; // lo fija el mundo con postFX.bakedGI
    this._sun = null; // DirectionalLight del mundo (setWorld)
    this._owned = [];
    this.nodes = {};
  }

  build(preset) {
    this.dispose();
    this.preset = preset;
    // Con luz indirecta horneada (lightmaps) el SSGI la contaría dos veces y lava la imagen:
    // entonces se usa GTAO (con la resolución del preset) en lugar del SSGI.
    const useSSGI = !!preset.ssgi && !this.bakedGI;
    this.useSSGI = useSSGI;
    const { renderer, scene, camera, vmScene, vmCamera, settings } = this.engine;
    const u = this.u;
    const wantMotionBlur = !!(preset.motionBlur || settings?.motionBlur);

    const rp = new THREE.RenderPipeline(renderer);
    this.rp = rp;
    ordena(this.engine);
    // Nodos con render targets propios: se liberan en dispose() (si no, cada cambio de calidad los filtra)
    const own = (node) => { this._owned.push(node); return node; };

    // ---------------- Pase del mundo ----------------
    const scenePass = own(pass(scene, camera));
    this._lumSrc.value = scenePass.getTexture('output');
    const needVelocity = preset.traa || wantMotionBlur;
    // El SSR reproyecta con la velocidad (la del TRAA). Con SSGI no cabe: WebGPU limita los destinos MRT a
    // 32 bytes por píxel (y con GI horneada el SSGI no se usa).
    const useSSR = !!preset.ssr && !!preset.traa && !useSSGI;
    this.useSSR = useSSR;
    const needNormal = preset.ao || useSSGI || useSSR;
    const targets = { output };
    if (needNormal) targets.normal = new NormalAONode();
    if (useSSGI) targets.diffuseColor = diffuseColor;
    if (needVelocity) targets.velocity = velocity;
    if (useSSR) targets.metalrough = new SSRSurfaceNode();
    const sceneMRT = mrt(targets);
    // Los destinos auxiliares usan la mezcla del MATERIAL (por defecto no se mezclan): así los efectos
    // transparentes, que emiten alfa 0 en ellos (fxOnlyColor de src/fx/fxMRT.js), no pisan la normal ni la
    // velocidad de lo que tienen detrás. Sin esto el GTAO pintaba cuadrados oscuros bajo cada partícula o
    // decal. Los opacos no cambian (mezcla desactivada) y los transparentes del mundo emiten alfa 1.
    for (const k of ['normal', 'velocity', 'diffuseColor', 'metalrough']) if (targets[k]) sceneMRT.setBlendMode(k, MATERIAL_BLEND);
    scenePass.setMRT(sceneMRT);
    // Con SSR, normales en 16 bits: en 8 bits el reflejo sobre superficies curvas (coches, farolas) sale escalonado
    if (needNormal) scenePass.getTexture('normal').type = useSSR ? THREE.HalfFloatType : THREE.UnsignedByteType;
    if (useSSGI) scenePass.getTexture('diffuseColor').type = THREE.UnsignedByteType;
    if (useSSR) scenePass.getTexture('metalrough').type = THREE.UnsignedByteType;
    // Lo que el pase da a los materiales del mundo (reflejos en pantalla y detalle de la sombra del sol)
    let ctx = useSSR ? builtinIndirectSpecularContext(this._buildSSR(scenePass, camera, preset)) : null;
    if (preset.contact && preset.traa && needNormal && this._sun) ctx = builtinShadowContext(this._buildContact(scenePass, camera, preset), this._sun, ctx);
    if (ctx) scenePass.contextNode = ctx;

    const sceneColor = scenePass.getTextureNode('output');
    const sceneDepth = scenePass.getTextureNode('depth');
    let world = sceneColor;

    if (needNormal) {
      const normalTex = scenePass.getTextureNode('normal');
      const sceneNormal = sample((uvNode) => unpackRGBToNormal(normalTex.sample(uvNode).rgb));
      const admite = normalTex.sample(screenUV).a; // NormalAONode

      if (useSSGI) {
        // Entrada de la GI: sin cielo (lo aporta el IBL) y con el HDR acotado; si no,
        // los píxeles del cielo junto al sol (valores de miles) inundan la escena de luz.
        const giInput = Fn(() => {
          const c = sceneColor.sample(screenUV);
          const notSky = step(sceneDepth.sample(screenUV).r, 0.99995);
          return vec4(c.rgb.min(vec3(3.0)).mul(notSky), c.a);
        });
        const gi = own(ssgi(own(convertToTexture(giInput())), sceneDepth, sceneNormal, camera));
        gi.sliceCount.value = 2;
        gi.stepCount.value = 10;
        gi.radius.value = 6;
        gi.giIntensity.value = 0.7;
        gi.aoIntensity.value = 1.0;
        gi.thickness.value = 0.6;
        gi.useTemporalFiltering = preset.traa;
        const diffuse = scenePass.getTextureNode('diffuseColor');
        const aoTerm = mix(float(1), gi.a, u.aoStrength.mul(admite));
        world = vec4(sceneColor.rgb.mul(aoTerm).add(diffuse.rgb.mul(gi.rgb).mul(u.giStrength)), sceneColor.a);
        this.nodes.ssgi = gi;
      } else {
        const aoNode = own((preset.aoScale ?? 1) < 1 ? ao(sceneDepth, sceneNormal, camera) : new AoLigera(sceneDepth, sceneNormal, camera));
        aoNode.resolutionScale = preset.aoScale ?? 1;
        aoNode.radius.value = 0.55;
        aoNode.thickness.value = 1.2;
        aoNode.distanceExponent.value = 1.4;
        aoNode.scale.value = 1.15;
        aoNode.samples.value = preset.aoScale && preset.aoScale < 1 ? 12 : 16;
        aoNode.useTemporalFiltering = preset.traa;
        const aoTex = aoNode.getTextureNode();
        // GTAO reparte su error como ruido blanco. Al sol no se ve; en sombra, donde solo queda luz ambiental, era grano
        const aoRaw = aoTex.sample(screenUV).r;
        const aoVal = preset.aoBlur === false ? aoRaw
          : mix(aoRaw, edgeBlur(aoTex, sceneDepth, normalTex, screenUV, reference('projectionMatrixInverse', 'mat4', camera)), u.aoBlur);
        // Aproximación de "AO solo en luz indirecta": se atenúa en píxeles muy iluminados por el sol.
        const lum = luminance(sceneColor.rgb);
        const directMask = smoothstep(0.8, 4.0, lum).mul(0.55);
        const aoTerm = mix(float(1), aoVal, u.aoStrength.mul(float(1).sub(directMask)).mul(admite));
        world = vec4(sceneColor.rgb.mul(aoTerm), sceneColor.a);
        this.nodes.ao = aoNode;
      }
    }

    if (preset.traa) {
      const vel = scenePass.getTextureNode('velocity');
      // Las entradas se convierten aquí (y no dentro de cada nodo) para poder liberarlas: si no, cada reconstrucción de la
      // imagen dejaba dos búferes de pantalla completa sin soltar (~50 MB a 1080p). El TAA se lee de su propia textura, sin copia.
      const conTAA = own(traa(own(convertToTexture(world)), sceneDepth, vel, camera));
      // El TAA suaviza: devolvemos nitidez con un sharpen tipo CAS
      // (dentro del pase que compone el arma; con desenfoque de movimiento, que lee la imagen varias veces, en un pase propio)
      world = wantMotionBlur ? own(sharpen(conTAA.getTextureNode(), u.sharpness)) : afila(conTAA.getTextureNode(), screenUV, u.sharpness);
    }

    if (wantMotionBlur) {
      const vel = scenePass.getTextureNode('velocity');
      world = motionBlur(own(convertToTexture(world)), vel.mul(u.motionBlurAmount), int(10));
    }

    // ---------------- Pase del viewmodel ----------------
    const vmPass = own(pass(vmScene, vmCamera, { samples: 4 }));
    const vm = vmPass.getTextureNode('output');
    // Composición "over" premultiplicada (el fondo del pase es transparente)
    const composite = vec4(world.rgb.mul(vm.a.min(1).oneMinus()).add(vm.rgb), float(1));
    const compTex = own(convertToTexture(composite));

    // ---------------- HDR: bloom, lens flare, rayos de sol ----------------
    let hdr = compTex.rgb;
    // Brillo y luz media de la exposición local en tres pases. El destello de lente (Ultra) lee la textura del brillo de three: ahí se queda.
    const atlas = preset.bloom && !preset.lensflare ? own(new BloomAtlas(compTex, 0.08, 0.4, 1.4)) : null;
    if (atlas) {
      const b = atlas.brillo();
      hdr = hdr.add(preset.lensDirt ? b.mul(float(1).add(texture(lensDirtTexture(), screenUV).r.mul(u.lensDirt))) : b);
      this.nodes.bloom = atlas;
    } else if (preset.bloom) {
      const b = own(bloom(compTex, 0.08, 0.4, 1.4));
      if (preset.lensDirt) {
        // Suciedad de la lente: el bloom se ve más donde hay motas/manchas (solo Alta/Ultra)
        const dirt = texture(lensDirtTexture(), screenUV).r;
        hdr = hdr.add(b.rgb.mul(float(1).add(dirt.mul(u.lensDirt))));
      } else {
        hdr = hdr.add(b.rgb);
      }
      this.nodes.bloom = b;
      if (preset.lensflare) {
        const flare = own(lensflare(b.getTextureNode(), {
          ghostTint: vec3(1.0, 0.82, 0.62),
          threshold: float(1.5),
          ghostSamples: float(4),
          ghostSpacing: float(0.27),
          ghostAttenuationFactor: float(22),
          downSampleRatio: 4,
        }));
        hdr = hdr.add(flare.rgb.mul(u.flareStrength));
        this.nodes.flare = flare;
      }
    }

    if (preset.godrays) {
      // Máscara: solo cielo (profundidad lejana) cerca del sol
      const maskFn = Fn(() => {
        const d = sceneDepth.sample(screenUV).r;
        const isSky = step(0.99995, d);
        const c = sceneColor.sample(screenUV).rgb;
        const p = screenUV.sub(u.sunUV).mul(vec2(u.aspect, 1.0));
        const fall = smoothstep(0.85, 0.0, p.length());
        // Máscara escalar acotada (0..1): el cielo HDR cerca del sol puede valer cientos
        const bright = smoothstep(1.0, 12.0, luminance(c));
        const m = isSky.mul(fall).mul(bright.mul(0.85).add(0.15));
        return vec4(vec3(m), 1.0);
      });
      const maskTex = own(convertToTexture(maskFn()));
      const raysFn = Fn(() => {
        const coord = screenUV.toVar();
        const delta = screenUV.sub(u.sunUV).mul(u.raysDensity.div(RAY_SAMPLES)).toVar();
        const acc = vec3(0).toVar();
        const w = float(1).toVar();
        Loop(RAY_SAMPLES, () => {
          coord.subAssign(delta);
          acc.addAssign(maskTex.sample(coord).rgb.mul(w));
          w.mulAssign(u.raysDecay);
        });
        return acc.div(RAY_SAMPLES).mul(u.raysStrength).mul(u.sunFade).mul(u.raysColor);
      });
      hdr = hdr.add(raysFn());
    }

    hdr = hdr.mul(u.exposure).mul(u.autoExposure);

    // ---------------- Exposición local ----------------
    // Una fachada blanca a pleno sol queda 2-3 pasos por encima de la calle en sombra y se quemaba entera: sin textura ni letras.
    // Se mide la luz media alrededor de cada píxel (log2, borrosa) y se corrige la exposición de esa zona; el detalle fino pasa tal
    // cual. La media se acota a ±1,2 pasos del propio píxel para que no salgan halos en el borde entre un muro al sol y otro en sombra.
    if (preset.localExposure !== false) {
      const lum4 = (c) => log2(max(luminance(c), 1e-3));
      // 16 lecturas repartidas por la celda: con cuatro, un brillo pequeño entraba y salía de la medida al moverse
      let media = atlas?.luzMedia();
      if (!media) {
        const taps = [];
        for (let y = 0; y < 4; y++) for (let x = 0; x < 4; x++) {
          taps.push(lum4(compTex.sample(screenUV.add(vec2((x - 1.5) / 4 / LOCAL_W, (y - 1.5) / 4 / LOCAL_H))).rgb.min(64)));
        }
        const small = own(rtt(vec4(vec3(taps.reduce((a, b) => a.add(b)).div(taps.length)), 1), LOCAL_W, LOCAL_H));
        media = own(gaussianBlur(small, 1, 5)).r;
      }
      const own1 = log2(max(luminance(hdr), 1e-3));
      const around = media.add(log2(u.exposure.mul(u.autoExposure)));
      const base = clamp(around, own1.sub(1.2), own1.add(1.2));
      const over = max(base.sub(LOCAL_HI), 0).mul(u.localHi).min(1.6);
      const under = max(float(LOCAL_LO).sub(base), 0).mul(u.localLo).min(0.8);
      hdr = hdr.mul(exp2(under.sub(over)));
    }

    // ---------------- Tone mapping + espacio de color de salida ----------------
    const ldr = renderOutput(vec4(hdr, 1.0));
    let g = ldr.rgb;

    // ---------------- Gradación ----------------
    g = g.sub(0.5).mul(u.contrast).add(0.5);
    const l = luminance(g);
    const sat = u.saturation.mul(float(1).sub(u.lowHealth.mul(0.8)));
    g = mix(vec3(l), g, sat);
    g = g.mul(mix(vec3(u.shadowTint), vec3(u.highlightTint), smoothstep(0.12, 0.8, l)));
    g = max(g, vec3(0));

    if (preset.lensflare) {
      // Aberración cromática muy sutil hacia los bordes (lente)
      g = chromaticAberration(own(convertToTexture(vec4(g, 1.0))), u.chroma, vec2(0.5, 0.5), 1.0).rgb;
    }

    // Viñeta (corrigiendo la relación de aspecto)
    const p = screenUV.sub(0.5).mul(vec2(u.aspect, 1.0));
    const d = p.length();
    g = g.mul(float(1).sub(u.vignette.mul(smoothstep(0.38, 1.05, d))));
    g = g.mul(float(1).sub(u.lowHealth.mul(0.35).mul(smoothstep(0.2, 0.9, d))));

    // Daño: borde rojo
    const redEdge = smoothstep(0.32, 0.95, d).mul(u.damage);
    g = mix(g, vec3(0.42, 0.0, 0.0), clamp(redEdge, 0, 0.85));

    // Destello (explosión muy cercana)
    g = mix(g, vec3(1.0), u.flash);

    // Grano de película
    const n = rand(screenUV.add(vec2(time.mul(0.73).fract(), time.mul(0.41).fract())));
    g = g.add(n.sub(0.5).mul(u.grain));
    g = max(g, vec3(0));

    let out = vec4(g, 1.0);
    if (preset.fxaa) out = fxaa(own(convertToTexture(out)));

    rp.outputNode = out;
    rp.outputColorTransform = false;
    this.scenePass = scenePass;
    this.vmPass = vmPass;
    this.onResize();
    if (this.engine._postFX?.bloom && this.nodes.bloom) this.setBloom(this.engine._postFX.bloom);
  }

  /**
   * Reflejos en pantalla sin pre-pase de geometría: el SSR se traza ANTES del pase del mundo con el color,
   * la profundidad, las normales y la rugosidad del frame anterior (texturas simples: un nodo de pase forzaría
   * a renderizar el mundo primero), y los materiales del mundo lo leen como luz especular indirecta en su
   * posición reproyectada (su velocidad). Donde el rayo acierta sustituye al reflejo del entorno (que dentro de
   * los edificios era el cielo); donde falla queda el del entorno. El material aplica su BRDF (Fresnel,
   * rugosidad), así que el charco y el cristal reflejan mucho en rasante y poco al mirar hacia abajo.
   * Coste: un frame de retraso en el reflejo, invisible a 60 fps.
   */
  _buildSSR(scenePass, camera, preset) {
    const colorTex = texture(scenePass.getTexture('output'));
    const depthTex = texture(scenePass.getTexture('depth'));
    const normalTex = texture(scenePass.getTexture('normal'));
    const surfTex = texture(scenePass.getTexture('metalrough'));
    const prevColor = sample((uvNode) => vec4(colorTex.sample(uvNode).rgb, 1.0));
    const prevNormal = sample((uvNode) => unpackRGBToNormal(normalTex.sample(uvNode).rgb));
    // metalnessNode = peso del SSR: con reflectNonMetals desactivado, los píxeles con peso 0 se descartan
    // (la mayor parte de la ciudad es rugosa: el trazado solo corre en charcos, cristal, metal y coches).
    // binaryRefine (Ultra): afina cada impacto entre dos pasos; sin él los bordes reflejados salen algo en
    // escalera. Cuesta ~1,5 s más de compilación en frío en WebGL2, por eso no va en Alta.
    const node = new SSRCorto(prevColor, depthTex, prevNormal, { camera, metalnessNode: surfTex.g, roughnessNode: surfTex.r, binaryRefine: !!preset.ssrRefine, rMax: SSR_R1 });
    node.resolutionScale = preset.ssrScale ?? 0.5;
    node.maxDistance.value = 40; // m: una fachada entera reflejada en un charco
    node.thickness.value = 0.25; // m: farolas y bolardos sin agujeros ni estelas
    node.quality.value = preset.ssrQuality ?? 0.5;
    node.maxLuminance.value = 12;
    this._owned.push(node);
    this.nodes.ssr = node;
    const prevUV = screenUV.sub(velocity.xy.mul(vec2(0.5, -0.5)));
    return node.getBlurredTextureNode(roughness).sample(prevUV).mul(ssrWeight(roughness).mul(this.u.ssrStrength));
  }

  /** Sombras de contacto y microsombra del sol (ver ContactShadows.js): devuelve el factor de su luz directa. */
  _buildContact(scenePass, camera, preset) {
    const node = new ContactShadowNode(texture(scenePass.getTexture('depth')), texture(scenePass.getTexture('normal')), camera, this._mar);
    node.sun = this._sun;
    node.resolutionScale = preset.contact === true ? 1 : preset.contact;
    this.u.sunDir.value.copy(this._sun.position).sub(this._sun.target.position).normalize();
    this._owned.push(node);
    this.nodes.contact = node;
    return new SunDetailNode(node, this.u.sunDir, this.u.contactStrength, this.u.microShadow);
  }

  /** El sol es de cada mapa y los materiales reciben su sombra por contexto: al cambiar de mundo se rehace el grafo. */
  setWorld(world) {
    const sun = world?.sun?.visible === false ? null : world?.sun || null; // de noche no hay sol (sky.js): ni sombras de contacto ni microsombra
    if (sun === this._sun) return;
    this._sun = sun;
    this._mar = !!world?.mar;
    if (this.rp && this.preset?.contact) this.build(this.preset);
  }

  /** Ajusta el bloom en caliente (p. ej. el mundo lo sube o baja según su exposición). */
  setBloom({ strength, radius, threshold } = {}) {
    const b = this.nodes.bloom;
    if (!b) return;
    if (strength !== undefined) b.strength.value = strength;
    if (radius !== undefined) b.radius.value = radius;
    if (threshold !== undefined) b.threshold.value = threshold;
  }

  onResize() {
    const res = this.engine.renderer.getDrawingBufferSize(_size);
    this.u.aspect.value = res.x / Math.max(1, res.y);
  }

  /** Ajustes de la autoexposición desde el mundo (postFX.autoExposure) o los ajustes. */
  setAutoExposure(opts = {}) {
    Object.assign(this.autoExposure, opts);
    if (!this.autoExposure.enabled) this.u.autoExposure.value = 1;
  }

  _ensureLumPass() {
    if (this._lumRT) return;
    this._lumRT = new THREE.RenderTarget(LUM_W, LUM_H, { depthBuffer: false, type: THREE.UnsignedByteType });
    const src = this._lumSrc;
    const mat = new THREE.NodeMaterial();
    // 3×3 muestras por texel de salida → promedio de log2(luminancia), acotado (el disco solar no domina)
    mat.fragmentNode = Fn(() => {
      const acc = float(0).toVar();
      const st = vec2(1 / LUM_W / 3, 1 / LUM_H / 3);
      for (let i = -1; i <= 1; i++) {
        for (let j = -1; j <= 1; j++) {
          const c = src.sample(uv().add(st.mul(vec2(i, j)))).rgb;
          const l = luminance(c).clamp(0.0005, 64.0);
          acc.addAssign(l.log2());
        }
      }
      const e = acc.div(9).sub(LOG_MIN).div(LOG_RANGE).clamp(0, 1);
      return vec4(e, e, e, 1);
    })();
    mat.depthTest = false;
    mat.depthWrite = false;
    this._lumQuad = new THREE.QuadMesh(mat);
  }

  /** Tras renderizar: cada pocos frames mide la luminancia media (lectura asíncrona, sin bloquear la GPU). */
  _measureLuminance() {
    const ae = this.autoExposure;
    if (!ae.enabled || ae.pending || this.preset?.autoExposure === false) return;
    if ((ae.frame = (ae.frame + 1) % 5) !== 0) return;
    const renderer = this.engine.renderer;
    if (!renderer.readRenderTargetPixelsAsync) return;
    this._ensureLumPass();
    const prev = renderer.getRenderTarget();
    renderer.setRenderTarget(this._lumRT);
    this._lumQuad.render(renderer);
    renderer.setRenderTarget(prev);
    ae.pending = true;
    renderer.readRenderTargetPixelsAsync(this._lumRT, 0, 0, LUM_W, LUM_H).then((buf) => {
      ae.pending = false;
      if (!buf || buf.length < LUM_W * LUM_H * 4) return;
      // Medición ponderada al centro (como un fotómetro): el centro pesa ~3× más que las esquinas
      let sum = 0;
      let wsum = 0;
      for (let y = 0; y < LUM_H; y++) {
        for (let x = 0; x < LUM_W; x++) {
          const dx = (x + 0.5) / LUM_W - 0.5;
          const dy = (y + 0.5) / LUM_H - 0.5;
          const w = 1 + 2 * Math.max(0, 1 - Math.hypot(dx * 1.6, dy * 2.2));
          const e = buf[(y * LUM_W + x) * 4] / 255;
          sum += (e * LOG_RANGE + LOG_MIN) * w;
          wsum += w;
        }
      }
      const avgLum = Math.pow(2, sum / wsum);
      ae.avgLum = avgLum;
      ae.target = THREE.MathUtils.clamp(Math.pow(ae.refLum / Math.max(1e-4, avgLum), ae.strength), ae.min, ae.max);
    }).catch(() => { ae.pending = false; });
  }

  /** Cada frame: adaptación de la exposición y posición del sol en pantalla para los rayos crepusculares. */
  update(dt = 0) {
    const ae = this.autoExposure;
    if (ae.enabled && this.preset?.autoExposure !== false && dt > 0) {
      const cur = this.u.autoExposure.value;
      const speed = ae.target > cur ? ae.speedUp : ae.speedDown;
      this.u.autoExposure.value = cur + (ae.target - cur) * (1 - Math.exp(-dt * speed));
    }
    if (!this.preset?.godrays) return;
    const sun = this.engine.world?.sun;
    const cam = this.engine.camera;
    if (!sun?.visible) { this.u.sunFade.value = 0; return; }
    const dir = _v.copy(sun.position).sub(sun.target.position).normalize();
    cam.getWorldDirection(_fwd);
    const facing = _fwd.dot(dir);
    const p = dir.multiplyScalar(1000).add(cam.position).project(cam);
    const uvx = p.x * 0.5 + 0.5;
    const uvy = 1 - (p.y * 0.5 + 0.5);
    this.u.sunUV.value.set(uvx, uvy);
    // Desvanecer si el sol queda detrás o lejos de la pantalla
    const off = Math.max(0, Math.abs(uvx - 0.5) - 0.5, Math.abs(uvy - 0.5) - 0.5);
    const onScreen = THREE.MathUtils.clamp(1 - off / 0.45, 0, 1);
    this.u.sunFade.value = facing > 0 ? onScreen * THREE.MathUtils.smoothstep(facing, 0.0, 0.35) * (0.35 + 0.65 * this.engine.sunVisibility) : 0;
  }

  render() {
    if (!this.rp) return;
    this.rp.render();
    this._measureLuminance();
  }

  async renderAsync() {
    this.render();
  }

  dispose() {
    for (const n of this._owned || []) {
      try { n.dispose?.(); } catch (e) { /* noop */ }
    }
    this._owned = [];
    if (this.rp) {
      try { this.rp.dispose(); } catch (e) { /* noop */ }
    }
    this.rp = null;
    this.nodes = {};
  }
}
