// Cielo, sol y atmósfera del mapa. Cada mapa trae su HDRI (assets/env/hdri/<id>_sky*, tools/world/process_hdri.py)
// y sus ajustes (look.sky en src/world/maps.js); los de serie son los de "calle_del_sol": hora dorada (sol a 22°, OSO).
// - Fondo: HDRI CC0 de Poly Haven con el disco solar BORRADO y rotado para que su
//   resplandor coincida con el sol; el disco se dibuja aquí exactamente en la dirección de la luz.
// - Entorno (IBL): PMREM del mismo HDRI sin sol → no hay doble conteo con la DirectionalLight.
// - Niebla: neblina dependiente de la dirección del sol (más cálida y densa a contraluz).
// - Nubes: una foto de cielo a 8K (clave "fondo" de <id>_sky.json, tools/world/process_fondo.py), con su sol llevado al del
//   mapa y su brillo igualado al del HDRI: se ve y se refleja en las sondas, pero no cambia la luz horneada. Sin ella (o con
//   ?clouds=proc), altocúmulos y cirros procedurales iluminados con la irradiancia medida del HDRI.
// - Cielos calculados (tools/world/miami_platja/cielos/hace_cielo.py): el JSON trae además `halo` (cuánto del resplandor de aquí se suma: el
//   suyo ya lleva la aureola del sol) y `fondo.corte` (el fondo a 8K también manda bajo el horizonte: trae el mar y las sierras).
// - De noche (irradiancia del sol a cero): el sol no se enciende, no hay mapas de sombra ni en la escena ni en el arma.
import * as THREE from 'three/webgpu';
import {
  texture, equirectUV, positionWorldDirection, vec3, vec4, float, uniform, smoothstep, pow, max, mix, Fn,
  positionView, positionWorld, cameraPosition, exp, normalize, clamp, fog,
  vec2, time, If, asin, atan, exp2, mx_fractal_noise_float, mx_worley_noise_float_2d,
  positionLocal, modelViewMatrix, cameraProjectionMatrix,
} from 'three/tsl';
import { comun } from '../render/comun.js';
import { CSMShadowNode } from 'three/addons/csm/CSMShadowNode.js';
import { SunShadows } from '../render/SunShadows.js';

const BASE = import.meta.env.BASE_URL || '/';

export async function createSky(engine, root, cfg = {}) {
  const { renderer, scene, assets } = engine;
  const HDRI = BASE + 'assets/env/hdri/';
  let hid = cfg.mapId || 'calle_del_sol';
  let info;
  try {
    info = await assets.json(`${HDRI}${hid}_sky.json`);
  } catch (e) {
    if (hid === 'calle_del_sol') throw e;
    console.warn(`[sky] el mapa "${hid}" no tiene cielo propio; se usa el de calle_del_sol`);
    hid = 'calle_del_sol';
    info = await assets.json(`${HDRI}${hid}_sky.json`);
  }
  const modoNubes = new URLSearchParams(globalThis.location?.search || '').get('clouds');
  const fondo = info.fondo && cfg.clouds !== false && !modoNubes ? info.fondo : null;
  const [hdr, fondoTex] = await Promise.all([
    assets.hdr(`${HDRI}${hid}_sky_2k.hdr`),
    fondo && assets.texture(HDRI + fondo.file, { srgb: false, flipY: false }).catch((e) => { console.warn('[sky] sin foto de fondo', e); return null; }),
  ]);
  hdr.colorSpace = THREE.LinearSRGBColorSpace;
  hdr.mapping = THREE.EquirectangularReflectionMapping;
  hdr.generateMipmaps = false;
  hdr.minFilter = THREE.LinearFilter;
  hdr.magFilter = THREE.LinearFilter;

  const sunDir = new THREE.Vector3(...info.sunDirection).normalize();
  const sunColor = new THREE.Color(...info.sunColorHdri);
  // irradiancia normal del sol en unidades del HDRI → intensidad de la DirectionalLight
  const eSun = info.sunIrradiance;
  const sunLum = 0.2126 * eSun[0] + 0.7152 * eSun[1] + 0.0722 * eSun[2];

  const noche = !(sunLum > 0);

  // escala absoluta de la escena (calibración de exposición): sol, cielo, IBL y niebla se multiplican por igual
  const S = cfg.scale ?? 1.0;
  const u = {
    sceneGain: comun(S),
    sunDir: comun(sunDir.clone()),
    sunColor: comun(noche ? new THREE.Color(0, 0, 0) : sunColor.clone()),
    skyGain: comun(cfg.skyGain ?? 1.0),
    discGain: comun(cfg.discGain ?? 1.0),
    fogDensity: comun(cfg.fogDensity ?? 0.0021),
    fogHeight: comun(cfg.fogHeight ?? 26.0),
    fogColor: comun(new THREE.Color(...(cfg.fogColor ?? [0.62, 0.55, 0.47]))),
    fogSunColor: comun(new THREE.Color(...(cfg.fogSunColor ?? [1.35, 0.95, 0.58]))),
    fogMax: comun(cfg.fogMax ?? 0.45),
  };

  // ---------------- nubes
  // Colores en unidades del HDRI a partir de su irradiancia medida: cara al sol ≈ albedo·E_sol/π + cielo;
  // en sombra, solo el cielo y algo de dispersión múltiple. Así las nubes salen tan brillantes como el cielo
  // de verdad las haría (≈2,5× el horizonte al sol), no un gris pegado.
  const sI = info.sunIrradiance;
  const kI = info.skyIrradianceHorizontal ?? [1.0, 1.3, 1.8];
  const cu = {
    cover: uniform(cfg.cloudCover ?? 0.72), // umbral de los altocúmulos: más alto = menos nubes
    scale: uniform(cfg.cloudScale ?? 1.0), // tamaño de los grupos de nubecillas
    cirrus: uniform(cfg.cirrusCover ?? 0.55),
    cirrusAlpha: uniform(cfg.cirrusAlpha ?? 0.12),
    opacity: uniform(cfg.cloudOpacity ?? 0.92),
    speed: uniform(cfg.cloudSpeed ?? 0.004), // deriva (unidades del plano de nubes por segundo)
    cellW: uniform(0.8), // peso de las celdas (nubecillas) frente a los grupos
    groupW: uniform(0.75),
    cellFreq: uniform(2.6),
    edge: uniform(0.1), // anchura del borde (más bajo = nubecillas más definidas)
    erode: uniform(0.09), // cuánto se comen los bordes las turbulencias finas
    lit: uniform(new THREE.Color(sI[0] * 0.2 + kI[0] * 0.22, sI[1] * 0.2 + kI[1] * 0.22, sI[2] * 0.2 + kI[2] * 0.22)),
    shade: uniform(new THREE.Color(kI[0] * 0.26 + sI[0] * 0.03, kI[1] * 0.26 + sI[1] * 0.03, kI[2] * 0.26 + sI[2] * 0.03)),
    sun: uniform(new THREE.Color(sI[0], sI[1], sI[2])),
    sunXZ: uniform(new THREE.Vector2(sunDir.x, sunDir.z).normalize()),
  };
  u.clouds = cu;
  const noClouds = cfg.clouds === false || modoNubes === '0' || !!fondoTex;
  // Altocúmulos ("cielo aborregado"): fbm de 6 octavas (bordes con detalle de coliflor) modulado por celdas de
  // Worley (nubecillas), agrupado a gran escala. Devuelve la densidad 0..1 en un punto del plano de nubes.
  const cumulus = (q, octaves = 6) => {
    const base = mx_fractal_noise_float(vec3(q.mul(0.55), 4.2), octaves, 2.05, 0.55, 1.0).mul(0.5).add(0.5);
    const cells = mx_worley_noise_float_2d(q.mul(cu.cellFreq)).oneMinus();
    let v = base.mul(cu.groupW).add(cells.mul(base).mul(cu.cellW));
    // erosión fina de los bordes (jirones): solo en la muestra principal, no en las de luz
    if (octaves >= 6) v = v.sub(mx_fractal_noise_float(vec3(q.mul(7.0), 2.9), 3, 2.2, 0.55, 1.0).mul(0.5).add(0.5).mul(cu.erode));
    return smoothstep(cu.cover, cu.cover.add(cu.edge), v);
  };
  const cloudsFn = Fn(([dir]) => {
    const out = vec4(0).toVar();
    const up = dir.y;
    If(up.greaterThan(0.012), () => {
      // proyección a un plano de nubes: se comprimen hacia el horizonte como en la realidad
      const p = dir.xz.div(up.add(0.07));
      const t = time.mul(cu.speed);
      const wind = vec2(t, t.mul(0.45));
      const q = p.mul(cu.scale).add(wind);
      const warp = mx_fractal_noise_float(vec3(q.mul(0.4), 7.3), 2, 2.0, 0.5, 1.0);
      const qw = q.add(vec2(warp, warp.mul(-0.7)).mul(0.3));
      // se abren alrededor del sol: el disco nunca queda tapado (la luz de la escena no cambia)
      const c = max(dir.dot(u.sunDir), 0.0);
      const nearSun = smoothstep(0.988, 0.9985, c);
      const d0 = cumulus(qw);
      const dens = d0.mul(nearSun.oneMinus());
      // luz (Beer): profundidad óptica hacia el sol con dos muestras; el lado que da al sol, dorado, y el
      // interior espeso, gris azulado. "Powder": los bordes muy finos tampoco se encienden del todo.
      const s1 = cumulus(qw.add(cu.sunXZ.mul(0.05)), 4);
      const s2 = cumulus(qw.add(cu.sunXZ.mul(0.12)), 3);
      const T = exp(s1.add(s2.mul(0.7)).mul(-1.6));
      const powder = float(1).sub(exp(d0.mul(-3.0)));
      const lit = T.mul(powder.mul(0.6).add(0.4));
      // dispersión hacia delante: bordes finos encendidos cerca del sol
      const phase = pow(c, 10.0).mul(0.45).add(pow(c, 60.0).mul(2.2));
      const col = mix(cu.shade, cu.lit, lit).add(cu.sun.mul(phase).mul(T).mul(dens.oneMinus().mul(0.7).add(0.3)));
      // velo de cirros: muy tenue, sin estrías (solo da textura al azul)
      const cq = p.mul(0.6).add(wind.mul(1.7));
      const cv = mx_fractal_noise_float(vec3(cq, 9.0), 5, 2.2, 0.55, 1.0).mul(0.5).add(0.5);
      const cdens = smoothstep(cu.cirrus, cu.cirrus.add(0.25), cv).mul(cu.cirrusAlpha).mul(nearSun.mul(0.7).oneMinus());
      const ccol = cu.lit.mul(0.95).add(cu.sun.mul(phase.mul(0.9)));
      // composición (premultiplicada): altocúmulos delante del velo, y fundido con la calima del horizonte
      const a1 = dens.mul(cu.opacity);
      const fade = smoothstep(0.012, 0.16, up);
      const rgb = col.mul(a1).add(ccol.mul(cdens).mul(a1.oneMinus()));
      const a = a1.add(cdens.mul(a1.oneMinus()));
      out.assign(vec4(rgb, a).mul(fade));
    });
    return out;
  });

  // ---------------- fondo
  const skyTex = texture(hdr, equirectUV(positionWorldDirection));
  // foto del cielo: log2 por canal, de +90° a −bajo°; por debajo del horizonte, el suelo del HDRI
  const fotoCielo = (dir) => {
    const v = float(Math.PI / 2).sub(asin(clamp(dir.y, -1, 1))).mul(180 / Math.PI / (90 + fondo.bajo));
    const uvF = vec2(atan(dir.z, dir.x).mul(1 / (2 * Math.PI)).add(0.5), clamp(v, 0.0005, 0.9995));
    const [lo, hi] = fondo.log2;
    // sin mipmaps en el muestreo: las derivadas saltan en la costura (u = 0/1) y a esta resolución no hacen falta
    return exp2(texture(fondoTex, uvF).level(0).rgb.mul(hi - lo).add(lo));
  };
  const skyNode = Fn(() => {
    const dir = positionWorldDirection;
    const sky = skyTex.rgb.toVar();
    if (fondoTex) sky.assign(mix(sky, fotoCielo(dir), smoothstep(...(fondo.corte ?? [-0.02, 0.0]), dir.y)));
    const cl = noClouds ? vec4(0) : cloudsFn(dir);
    sky.assign(sky.mul(cl.a.oneMinus()).add(cl.rgb).mul(u.skyGain));
    const c = max(dir.dot(u.sunDir), 0.0);
    // disco (0.53° de diámetro) con oscurecimiento al borde + halo de Mie
    const disc = smoothstep(0.999953, 0.999968, c);
    const limb = smoothstep(0.99994, 0.99999, c).mul(0.4).add(0.6);
    let halo = pow(c, 1800.0).mul(6.0).add(pow(c, 140.0).mul(0.9)).add(pow(c, 9.0).mul(0.18));
    if (info.halo !== undefined) halo = halo.mul(info.halo);
    const sun = u.sunColor.mul(disc.mul(limb).mul(2600.0).mul(u.discGain).add(halo));
    return vec4(sky.add(sun).mul(u.sceneGain), 1.0);
  })();
  // Cúpula propia en lugar de scene.backgroundNode: three dibuja el fondo EL PRIMERO y sin test de profundidad,
  // así que su shader corre en todos los píxeles de la pantalla, y con las nubes eso ya no es gratis. Esta cúpula
  // va en el plano lejano, con test de profundidad y la última de los opacos: solo se sombrea el cielo que se ve.
  const domeMat = new THREE.NodeMaterial();
  domeMat.name = 'sky.dome';
  domeMat.side = THREE.BackSide;
  domeMat.depthWrite = false; // la profundidad se queda en 1 (lejos): AO, SSR y rayos de sol lo tratan como cielo
  domeMat.fog = false;
  domeMat.lights = false;
  const domeView = modelViewMatrix.mul(vec4(positionLocal, 0.0)); // w = 0: no se traslada con la cámara
  const domeClip = cameraProjectionMatrix.mul(vec4(domeView.xyz, 1.0));
  domeMat.vertexNode = domeClip.setZ(domeClip.w);
  domeMat.colorNode = skyNode;
  const dome = new THREE.Mesh(new THREE.SphereGeometry(1, 32, 16), domeMat);
  dome.name = 'skyDome';
  dome.frustumCulled = false;
  dome.renderOrder = 10000;
  dome.matrixAutoUpdate = false;
  dome.matrixWorldAutoUpdate = false;
  // sigue a la cámara (como el fondo de three): así su vector de movimiento es solo el giro, que es lo que necesita el TRAA
  dome.onBeforeRender = function (_r, _s, camera) { this.matrixWorld.copyPosition(camera.matrixWorld); };
  dome.userData.noCollide = true;
  root.add(dome);

  // ---------------- entorno (IBL)
  const pmrem = new THREE.PMREMGenerator(renderer);
  const envRT = pmrem.fromEquirectangular(hdr);
  scene.environment = envRT.texture;
  scene.environmentIntensity = (cfg.envIntensity ?? 1.0) * S;

  // ---------------- sol
  const preset = engine.preset;
  const sun = new THREE.DirectionalLight(sunColor.clone(), sunLum * (cfg.sunGain ?? 1.0) * S);
  sun.name = 'sun';
  sun.position.copy(sunDir).multiplyScalar(150);
  sun.target.position.set(0, 0, 0);
  sun.castShadow = !noche;
  sun.visible = !noche;
  sun.shadow.camera.near = 1;
  sun.shadow.camera.far = 500;
  const qsS = new URLSearchParams(globalThis.location?.search || '');
  const qnS = (k, d) => (qsS.has(k) && Number.isFinite(Number(qsS.get(k))) ? Number(qsS.get(k)) : d);
  sun.shadow.bias = qnS('sbias', -0.00025);
  sun.shadow.normalBias = qnS('snbias', 0.035);
  const s0 = 70; // sin capas (?sol=0 y cascades: 1), una sola sombra de 140 m
  Object.assign(sun.shadow.camera, { left: -s0, right: s0, top: s0, bottom: -s0 });
  let csm = null;
  const montaSombras = (p) => {
    if (noche) return;
    sun.shadow.mapSize.set(p.shadowMapSize, p.shadowMapSize);
    csm = null;
    if ((p.cascades ?? 1) > 1 && qnS('sol', 1)) {
      csm = new SunShadows(sun, { cascades: p.cascades, size: p.shadowMapSize, soft: !!p.traa });
    } else if ((p.cascades ?? 1) > 1) {
      csm = new CSMShadowNode(sun, { cascades: p.cascades, maxFar: p.shadowFar ?? 140, mode: 'practical', lightMargin: 80 });
      csm.fade = true;
    }
    sun.shadow.shadowNode = csm;
  };
  const sueltaSombras = () => {
    // CSMShadowNode.dispose() quita sus luces pero no libera el mapa de sombra de cada cascada
    for (const n of csm?._shadowNodes || []) n.dispose();
    for (const l of csm?.lights || []) l.shadow?.dispose();
    csm?.dispose?.();
    sun.dispose(); // three suelta la sombra que tenía montada y rehace los materiales que la usaban
  };
  montaSombras(preset);
  root.add(sun);
  root.add(sun.target);
  // el arma tiene su propio sol, con un mapa de sombra de 2048²: de noche tampoco se dibuja
  const vmSun = engine.vmSun;
  if (vmSun) { vmSun.visible = !noche; vmSun.userData.apagado = noche ? root : null; }

  // ---------------- niebla / neblina atmosférica
  const fogNode = Fn(() => {
    const d = positionView.z.negate();
    const viewDir = normalize(positionWorld.sub(cameraPosition));
    // más densa cerca del suelo (altura) y a contraluz (Mie hacia el sol)
    const hf = exp(positionWorld.y.max(0).div(u.fogHeight).negate());
    const f = float(1).sub(exp(d.mul(u.fogDensity).mul(hf.mul(0.7).add(0.3)).negate())).min(u.fogMax);
    const mie = pow(max(viewDir.dot(u.sunDir), 0.0), 6.0);
    const col = mix(u.fogColor, u.fogSunColor, mie).mul(u.sceneGain);
    return vec4(col, f);
  })();
  scene.fogNode = fog(fogNode.rgb, fogNode.a);

  return {
    get csm() { return csm; },
    /** Sombras del preset nuevo: número de capas, tamaño y penumbra. */
    setQuality(p) {
      const { casters, siluetas } = csm || {};
      sueltaSombras();
      montaSombras(p);
      csm?.setCasters?.(casters);
      csm?.setSiluetas?.(siluetas);
    },
    sun, u, info, sunDir, pmrem, envRT, hdr, dome, skyNode,
    /** Color del fondo del cielo, sin sol ni nubes calculadas, en una dirección (para que el mar lejano case con él: sea.js). */
    lejos: (dir) => (fondoTex ? fotoCielo(dir) : texture(hdr, equirectUV(dir)).level(0).rgb).mul(u.skyGain).mul(u.sceneGain),
    noche,
    dispose() {
      if (vmSun?.userData.apagado === root) vmSun.visible = true;
      dome.removeFromParent();
      dome.geometry.dispose();
      domeMat.dispose();
      envRT.dispose();
      pmrem.dispose();
      hdr.dispose();
      sueltaSombras();
    },
  };
}
