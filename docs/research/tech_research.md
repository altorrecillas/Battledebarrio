# Battle de Barrio: investigación técnica (three.js r188)

> Fecha: 2026-12-22. APIs verificadas contra `three@0.188.0` (npm, publicado el 2026-12-21; código del tarball y ejemplos del tag `r188`). Versiones sacadas del registro npm y URLs de assets comprobadas con peticiones HEAD/JSON. Las cifras de rendimiento de terceros son orientativas: hay que medir en la 3060 Ti con `GPUTimer`.

## 0. Decisiones recomendadas

1. **Renderer:** `WebGPURenderer` (`three/webgpu`) + `RenderPipeline` + TSL, con caída automática a WebGL2 (Firefox en Linux). **No** usar `postprocessing` (pmndrs) ni `n8ao`.
2. **Iluminación:** sol con CSM, lightmaps de Blender en `uv1`, HDRI de atardecer y `LightProbeGrid` para objetos dinámicos.
3. **Post:** GTAO a ½ resolución, TRAA (TAAU a 1440p), bloom, LUT y grano. SSR y SSGI solo en Ultra.
4. **Gameplay:** controlador de personaje de Rapier, hitboxes por hueso y `recast-navigation`.
5. **Rendimiento:** el límite es la CPU por draw call. Fusionar geometría estática, instancing, KTX2 + meshopt.

## 1. Renderer

| Paquete | Versión | Nota |
|---|---|---|
| `three`, `@types/three` | 0.188.0 | MIT |
| `postprocessing` | 6.39.6 | peer `three >=0.168.0 <0.188.0`: **no admite r188** (hay 7.0.0-beta.16) |
| `n8ao` | 2.1.2 | su README: "not yet compatible with WebGPU" |
| `three-mesh-bvh` | 0.10.1 | |
| `@dimforge/rapier3d-compat` | 0.21.0 | WASM embebido (también `-simd-compat`) |
| `recast-navigation`, `@recast-navigation/three` | 0.44.0 | MIT |
| `@gltf-transform/cli` | 4.5.1 | |
| `meshoptimizer` / `gltfpack` | 1.3.0 | |
| `ktx2-encoder` | 0.6.0 | alternativa npm a KTX-Software |

**Por qué WebGPURenderer:** r188 **eliminó** de WebGL `SSRPass`, `TAARenderPass`, `GTAOPass`, `SAOPass` y `SSAOPass`, y deprecó `LightProbe` en favor de `LightProbeGrid`. Todo lo nuevo es TSL: GTAO, TRAA/TAAU, SSR, SSGI, sombras de contacto, `LightProbeGrid`, `DynamicLighting` y `GPUTimer`. Con pmndrs habría que congelar three en 0.187.

**Contra conocido:** el coste de CPU por objeto ([issue #30560](https://github.com/mrdoob/three.js/issues/30560), abierta, prioridad alta). Con r186, el backend WebGL2 gastó un 31 % más de CPU y un 80 % más de llamadas GL que WebGLRenderer. De ahí el presupuesto estricto de draw calls (§5).

**Soporte en Linux (Debian 13, NVIDIA):**
- **Chrome/Chromium:** WebGPU por defecto en Linux desde la 144 (solo Intel Gen12+). Chrome 147–148 añade "modern NVIDIA drivers on Wayland" (la wiki de gpuweb pide driver ≥ 535.183.01). Compruébalo en `chrome://gpu`. En X11, o si sale deshabilitado: `--enable-unsafe-webgpu --ozone-platform=x11 --use-angle=vulkan --enable-features=Vulkan,VulkanFromANGLE`.
- **Firefox:** sin WebGPU en Linux estable (MDN, bug 2006676). Desde la 152 puede forzarse `dom.webgpu.enabled` (experimental). Sin eso, three usa el fallback WebGL2 y lo avisa en consola. Para probar el fallback en Chrome: `forceWebGL: true`.
- **Fallback WebGL2:** funcionan todos los nodos de post (son fragment shaders). Solo WebGPU: VXGI, `LightMapper`/`RayTracedRadiosity` y `BundleGroup`. `reversedDepthBuffer` en WebGL2 necesita `EXT_clip_control`.

**Nodos TSL** (`import { f } from 'three/addons/tsl/display/<Archivo>.js'`):

| Efecto | Archivo → función |
|---|---|
| AO | `GTAONode` → `ao(depth, normal, camera)`; `.resolutionScale`, `.radius`, `.samples`, `.useTemporalFiltering`; se aplica con `builtinAOContext` |
| AA temporal | `TRAANode` → `traa(beauty, depth, velocity, camera)` (sin MSAA) |
| Upscaling | `TAAUNode` → `taau(...)` + `pass.setResolutionScale(s)`; `SharpenNode` → `sharpen`; `FSR1Node` → `fsr1` |
| AA en post | `FXAANode` → `fxaa`, `SMAANode` → `smaa` (después de `renderOutput()`) |
| Sombras de contacto | `SSSNode` → `sss(depth, camera, light)` + `builtinShadowContext` |
| Reflejos / GI | `SSRNode` → `ssr(color, depth, normal, { roughnessNode, metalnessNode, camera })`; `SSGINode` → `ssgi(beauty, depth, normal, camera)` |
| Bloom | `BloomNode` → `bloom(node, strength, radius, threshold)` (selectivo con MRT `emissive`) |
| DOF / motion blur | `DepthOfFieldNode` → `dof(node, viewZ, focus, focalLength, bokehScale)`; `MotionBlur` → `motionBlur(color, velocity, samples)` |
| Gradación | `Lut3DNode` → `lut3D(node, texture3D(lut), size, intensity)` con `LUTCubeLoader`; `FilmNode` → `film`; `ChromaticAberrationNode` → `chromaticAberration` |
| Otros | `OutlineNode` → `outline`, `GodraysNode` → `godrays`, `LensflareNode`, `DenoiseNode` (SVGF), `GaussianBlurNode`, `SSAAPassNode` |

**Pipeline mínimo** (API comprobada con los ejemplos `webgpu_postprocessing_ao`, `_traa` y `_3dlut`):

```js
import * as THREE from 'three/webgpu';
import { pass, mrt, output, emissive, velocity, normalView, screenUV, sample, texture3D, uniform,
  packNormalToRGB, unpackRGBToNormal, builtinAOContext, renderOutput } from 'three/tsl';
import { ao } from 'three/addons/tsl/display/GTAONode.js';
import { traa } from 'three/addons/tsl/display/TRAANode.js';
import { bloom } from 'three/addons/tsl/display/BloomNode.js';
import { lut3D } from 'three/addons/tsl/display/Lut3DNode.js';
import { film } from 'three/addons/tsl/display/FilmNode.js';

const renderer = new THREE.WebGPURenderer({ antialias: false, reversedDepthBuffer: true, powerPreference: 'high-performance' });
await renderer.init();                                   // cae a WebGL2 si no hay WebGPU
renderer.toneMapping = THREE.AgXToneMapping; renderer.shadowMap.enabled = true;
const pipeline = new THREE.RenderPipeline(renderer);

const pre = pass(scene, camera, { type: THREE.UnsignedByteType }); // normales 8 bit
pre.transparent = false;
pre.setMRT(mrt({ output: packNormalToRGB(normalView), velocity }));
const vt = pre.getTexture('velocity'); vt.type = THREE.HalfFloatType; vt.format = THREE.RGFormat;
const depth = pre.getTextureNode('depth'), vel = pre.getTextureNode('velocity');
const normal = sample(uv => unpackRGBToNormal(pre.getTextureNode().sample(uv)));

const aoPass = ao(depth, normal, camera);
aoPass.resolutionScale = 0.5; aoPass.useTemporalFiltering = true;

const beauty = pass(scene, camera);
beauty.setMRT(mrt({ output, emissive }));
beauty.contextNode = builtinAOContext(aoPass.getTextureNode().sample(screenUV).r);

const aa = traa(beauty.getTextureNode('output'), depth, vel, camera);
pipeline.outputColorTransform = false;                   // controlar tonemap → LUT → grano
const ldr = renderOutput(aa.add(bloom(beauty.getTextureNode('emissive'), 1.0, 0.4)));
pipeline.outputNode = film(lut3D(ldr, texture3D(lut.texture3D), lut.texture3D.image.width, uniform(1)));
renderer.setAnimationLoop(() => pipeline.render());
```

- **TAAU a 1440p:** aplica el mismo factor a ambas pasadas (`pre.setResolutionScale(0.75)` y `beauty.setResolutionScale(0.75)`), usa `taau(...)` en lugar de `traa` y termina con `sharpen(taauNode.getTextureNode(), 0.2)`.
- **Sombras de contacto:** `const s = sss(depth, camera, sun); s.maxDistance.value = 0.2; s.useTemporalFiltering = true;`. Después, `beauty.contextNode = builtinShadowContext(s.getTextureNode().sample(screenUV).r, sun, builtinAOContext(aoTex))`; los contextos se encadenan pasando uno como tercer argumento del otro (verificado en `ContextNode`).
- El pre-pass duplica los draw calls. Si la CPU no da abasto, la alternativa es una sola pasada con MRT `{output, normal, velocity}` y el AO multiplicado en post (más barato y menos correcto).
- **Costes de referencia:** GTAO a ½ resolución añade unos 1.6 ms a 2880×1620 (blog Threejs-Punk). La SSR lineal cuesta 8–27 ms a 1080p ([ben3d.ca](https://ben3d.ca)), así que queda para Ultra con `resolutionScale` 0.5. Lo que no escribe velocity (lluvia, humo) produce ghosting con TRAA.

| Preset | AA / escala | AO | Sombras | Extras |
|---|---|---|---|---|
| Bajo (fallback WebGL2) | FXAA | sin AO | `SunLight` 2×1024 | bloom, LUT |
| Medio | TRAA | GTAO ½ | CSM 3×2048 | + grano |
| Alto (3060 Ti) | TRAA a 1080p / TAAU 0.75 a 1440p | GTAO ½ temporal | CSM 4×2048 + SSS | + aberración cromática sutil, motion blur opcional |
| Ultra | TRAA nativo | GTAO 1.0 | CSM 4×4096 | + SSR ½ (charcos, cristales), DOF al apuntar (ADS) |

## 2. Sombras (mapa de unos 150×100 m)

```js
import { CSMShadowNode } from 'three/addons/csm/CSMShadowNode.js';
sun.castShadow = true; sun.shadow.mapSize.set(2048, 2048);
sun.shadow.camera.near = 1; sun.shadow.camera.far = 500;   // ortho amplia, como en webgpu_shadowmap_csm
const csm = new CSMShadowNode(sun, { cascades: 4, maxFar: 160, mode: 'practical' }); // lightMargin por defecto 200
csm.fade = true; sun.shadow.shadowNode = csm;
```
- **`SunLight` (nuevo en r188):** se importa de `three/addons/lights/SunLight.js` y en WebGPU requiere `SunLight.registerNode(SunLightNode)`. Usa 2 cascadas fijas en un atlas, `shadow.camera.far` marca la distancia máxima y la resolución por defecto es 1024. Funciona en ambos renderers, así que encaja en el preset Bajo. Con WebGLRenderer la alternativa sería `three/addons/csm/CSM.js`.
- **`TileShadowNode`** (`three/addons/tsl/shadows/TileShadowNode.js`; `new TileShadowNode(sun, { tilesX: 2, tilesY: 2, resolution: 2048 })`): un único mapa en mosaico para todo el mapa acotado, de unos 3.7 cm/texel en 150 m. Es alternativa si las cascadas "nadan". No admite VSM.
- **Suavizado:** `PCFShadowMap` (en r188: 5 muestras Vogel rotadas por IGN + PCF hardware, ancho con `shadow.radius`) o `VSMShadowMap` (`radius`, `blurSamples`).
- **Ahorro:** `castShadow = false` en props pequeños. Las luces secundarias, con `shadow.autoUpdate = false` y `shadow.needsUpdate = true` solo cuando cambian.
- **Contacto:** `SSSNode` (§1) para pies, armas y marcos. Opcional: plano de contacto bajo los personajes (ejemplo `webgpu_shadow_contact`).

## 3. Iluminación horneada (Blender 5.3 / 5.2 LTS)

1. **UV2:** capa UV "Lightmap" (Lightmap Pack o Smart UV Project, margen de 2–4 px). Con una densidad de 10–16 px/m salen entre 2 y 4 atlas de 2048² para todo el mapa.
2. **Bake con Cycles en GPU (OptiX):** una imagen float de 32 bits por atlas, con el nodo Image Texture activo; desde 5.0 solo se hornea a las imágenes seleccionadas. Tipo **Diffuse** con Color desactivado. Para no duplicar el sol, que va en tiempo real, se hacen dos pasadas:
   - A = *Indirect* con sol y cielo.
   - B = *Direct* con el sol apagado (solo cielo).
   - El lightmap es A + B. Margen de 8–16 px, denoise y guardado en EXR half.
3. **Exportar glTF:** se exportan las dos UV (`TEXCOORD_0` y `TEXCOORD_1`). glTF no tiene ranura de lightmap, así que el atlas se carga aparte y se asigna por nombre de malla o por `extras` → `userData` (marcar "Custom Properties" al exportar). El AO puede ir en `occlusionTexture` con `texCoord: 1`, y GLTFLoader asigna entonces `texture.channel = 1`.
4. **En three r188:**
```js
lm.channel = 1; lm.flipY = false; lm.colorSpace = THREE.LinearSRGBColorSpace;
mat.lightMap = lm; mat.lightMapIntensity = k;   // se suma como irradiancia indirecta
mat.lightsNode = lights([sun]);                  // estáticos: solo el sol, sin la grid de probes
```
   El lightMap y la irradiancia del entorno **se suman**, lo que cuenta el cielo dos veces. Hay dos remedios: bajar `envMapIntensity` en los estáticos, o (avanzado) `material.contextNode = builtinIndirectDiffuseContext(vec4(irr, 1))`, que reemplaza toda la difusa indirecta de ese material (`applyIndirectCoverage`; en ese caso hay que multiplicar el AO a mano).
5. **IBL:** `HDRLoader` (`three/addons/loaders/HDRLoader.js`; `RGBELoader` ya no existe). Con `tex.mapping = THREE.EquirectangularReflectionMapping` y `scene.environment = scene.background = tex`, WebGPURenderer genera la PMREM solo. Orienta el sol según el HDRI. Si se quiere ciclo de día: `SkyMesh` (`three/addons/objects/SkyMesh.js`).
6. **Objetos dinámicos:** `LightProbeGrid` (`three/addons/lighting/LightProbeGrid.js`, SH L2; para WebGL existe `LightProbeGridWebGL.js`):
   - Se crea con `new LightProbeGrid(150, 12, 100, 30, 4, 20)` (tamaño en metros y número de probes) y se coloca con `probes.position.set(...)`.
   - Se hornea con `probes.bake(renderer, scene, { cubemapSize: 16, near: 0.05, far: 30 })`; es síncrono, así que conviene hacerlo por tandas con `start`/`count`. `LightProbeGridVoxelBaker` hornea más rápido.
   - Es una `Light` que afecta a todos los materiales. Para que solo afecte a los dinámicos: `lights([sun, probes])` en ellos y `lights([sun])` en los estáticos.
7. **Horneado en el navegador (solo WebGPU):** `LightMapper` + `RayTracedRadiosity` + `unwrapUVs` (`three/addons/utils/unwrapUVs.js`); ejemplo `webgpu_baking_lightmap`. Útil como herramienta de editor.

## 4. Assets

### 4a. Texturas y HDRI
**Poly Haven** (CC0). Sus términos piden un User-Agent propio; solo exigen crédito si la app consume la API en vivo. [Documentación de la API](https://redocly.github.io/redoc/?url=https://api.polyhaven.com/api-docs/swagger.json).
- **API:** `https://api.polyhaven.com/assets?t=textures&c=<categoria>`, `/info/{id}` y `/files/{id}` (este último devuelve un JSON con todas las URLs).
- **Textura:** `https://dl.polyhaven.org/file/ph-assets/Textures/jpg/2k/{id}/{id}_{diff|nor_gl|rough|ao|arm|disp}_2k.jpg`. `arm` empaqueta AO, rugosidad y metal, como el ORM de glTF.
- **HDRI:** `https://dl.polyhaven.org/file/ph-assets/HDRIs/hdr/{2k|4k}/{id}_{2k|4k}.hdr`
- **Modelo:** `https://dl.polyhaven.org/file/ph-assets/Models/gltf/2k/{id}/{id}_2k.gltf`; el `.bin` y las texturas aparecen en `/files/{id}`.

**ambientCG** (todo CC0):
- **API v3:** `https://ambientcg.com/api/v3/assets?type=material&q=plaster&sort=popular&limit=30&include=title,tags,downloads,maps` (`type` puede ser `decal`, `atlas`, `hdri` o `3d-model`).
- **Descarga:** zip en `https://ambientcg.com/get?file={Id}_2K-JPG.zip`, que redirige a una CDN e incluye `NormalGL`.

| Material | Poly Haven | ambientCG |
|---|---|---|
| Estuco / pintado | `painted_plaster_wall`, `beige_wall_001/002`, `white_rough_plaster`, `plastered_wall_04`, `concrete_wall_003` | `PaintedPlaster016/015/013/010`, `Plaster001`–`004` |
| Ladrillo | `red_brick_03`, `brick_wall_006`, `red_bricks_04`, `rough_plasterbrick_05` | `Bricks105` |
| Adoquín | `cobblestone_floor_04/08`, `cobblestone_01`, `patterned_cobblestone` | `PavingStones150/151` (en abanico), `046`, `119` |
| Asfalto | `asphalt_02/04`, `worn_asphalt`, `road_damaged` | `Road012A/013A`, `Asphalt031/033` |
| Acera / baldosa | `pavement_02/03`, `concrete_pavement`, `hexagonal_concrete_paving`, `floor_tiles_08`, `checkered_pavement_tiles` | `Tiles139`–`144`, `TactilePaving001`–`003` |
| Teja | `clay_roof_tiles_02/03`, `ceramic_roof_01`, `roof_09` | `RoofingTiles011A`–`014B` |
| Chapa / óxido | `corrugated_iron(_02)`, `worn_corrugated_iron`, `rusty_metal_02/03/04`, `green_metal_rust`, `painted_metal_shutter` | `CorrugatedSteel005`–`009`, `Rust009`, `PaintedMetal006` |
| Hormigón | `concrete_wall_007/008`, `concrete_floor_worn_001`, `painted_concrete` | `Concrete034/036/046/048` |
| Madera (puertas, postigos) | `wood_peeling_paint_weathered`, `blue_painted_planks`, `green_rough_planks`, `weathered_brown_planks` | `PaintedWood001`–`009` |

**HDRI de atardecer:** `lonely_road_afternoon_puresky` (solo cielo, sol bajo y cálido; 19 MB en 4K): https://dl.polyhaven.org/file/ph-assets/HDRIs/hdr/4k/lonely_road_afternoon_puresky_4k.hdr
- Alternativas: `qwantani_late_afternoon_puresky`, `qwantani_sunset_puresky`, `belfast_sunset_puresky`.
- Como referencia urbana (no como cielo): `vatican_road`, `quattro_canti`, `venice_sunset`.

### 4b. Props (modelos CC0 de Poly Haven)
- **Colección "hidden_alley":** `rollershutter_door`, `rollershutter_window_01`–`03` (~1.1k triángulos), `metal_trash_can`, `exterior_aircon_unit`, `utility_box_01/02`, `street_lamp_01/02`, `security_camera_01/02`, `water_manhole_cover`, `concrete_road_barrier(_02)`, `large_iron_gate`, `modular_fire_escape`, `modular_metal_gutter`, `modular_electricity_poles`, `modular_chainlink_fence`, `old_tyre`, `covered_car`, `fire_hydrant`.
- **Otros:** `Barrel_01/02`, `wooden_crate_01/02`, `cardboard_box_01`, `plastic_crate_01`–`03`, `wooden_military_crate`, `ammo_box`, `metal_jerrycan`, `propane_tank`, `plastic_monobloc_chair_01`, `potted_plant_01/02/04`.
- **Ojo con los polígonos:** `fire_hydrant` tiene 86k y `modular_electricity_poles` 200k; necesitan `gltf-transform simplify` y LODs.

### 4c. Soldados y animaciones

| Fuente | Licencia | Qué ofrece |
|---|---|---|
| [Mesh2Motion](https://github.com/Mesh2Motion/mesh2motion-app) | código MIT, arte CC0 | `rifle-idle/walk/run/fire/reload`, `pistol-*`, strafe, crouch, hits, `death-a..d`, `grenade-throw`, sprint, y `model.glb`/`skeleton.glb`. URL: `https://raw.githubusercontent.com/Mesh2Motion/mesh2motion-app/main/static/assets/human/animations/{nombre}.glb`. Calidad modesta. **Evitar** los personajes sintel/jay/bunny/sophia (CC-BY-SA) |
| [Quaternius UAL 1+2](https://quaternius.com/packs/universalanimationlibrary.html) + Universal Base Characters | QAL v1.0 (28-08-2026): uso comercial sin crédito, pero no se pueden redistribuir los assets sueltos | más de 250 animaciones: locomoción en 8 direcciones, agachado, `Pistol_*`, impactos y muertes. **Sin animaciones de rifle**. Espejo en glTF (publicado como CC0): https://github.com/J-Ponzo/gltf-universal-animation-library |
| Mixamo | términos de Adobe, requiere login | el mejor catálogo de rifle, pero sin redistribución suelta. Los `Soldier.glb`/`Xbot.glb` de three.js vienen de Mixamo: sirven solo para prototipos |

**Retargeting:** mejor offline en Blender. En runtime: `SkeletonUtils.retargetClip(target, sourceSkeleton, clip, { names, hip, scale })` (`three/addons/utils/SkeletonUtils.js`). Para separar torso y piernas, filtra las pistas de los clips; para retroceso y apuntado, `AnimationUtils.makeClipAdditive`.

### 4d. Armas
Hay muy pocas realistas con licencia libre. La mejor es [Free Sniper Rifle M700 de Stein Games](https://stein-indie.itch.io/r700): CC0, FBX, sin logos. Las de Quaternius son low-poly. Las de Sketchfab con CC-BY exigen login y atribución. **Recomendación:** modelar 4–6 armas propias con nombres ficticios y empties `Sight`, `Muzzle` y `Mag` en el glTF.

### 4e. Sonido
- **[Sonniss GDC 2026](https://sonniss.com/gameaudiogdc):** 7.47 GB en WAV, sin login, en cinco zips: `https://downloads.sonniss.com/Sonniss.com-GDC2026-GameAudioBundle1of5.zip` … `5of5.zip`. La [licencia v2.0](https://sonniss.com/gdc-bundle-license/) permite uso comercial sin atribución, pero prohíbe redistribuir los SFX sueltos y entrenar IA: no deben subirse a un repo público. Hay que revisar qué armas, foley y ambientes trae.
- **[Kenney Impact Sounds](https://kenney.nl/assets/impact-sounds):** CC0, 130 sonidos, incluye pasos.
- **[SFXMint](https://sfxmint.com/sounds/impact-gunshot):** CC0, sin registro y se permite el hotlink. Los disparos son sintéticos o generados por IA; útil para prototipar.
- **OpenGameArt:** bloquea las descargas automáticas, así que hay que bajar a mano. "Q009's weapon sounds" es CC-BY-SA 3.0. De "The Free Firearm Sound Library" (grabaciones reales) hay que verificar la licencia. Freesound tiene filtro CC0 pero exige login.

### 4f. Decals y VFX
- **Kenney:** [Particle Pack](https://kenney.nl/assets/particle-pack) (CC0, 80 texturas de 512²: fogonazos, humo, chispas) y [Smoke Particles](https://kenney.nl/assets/smoke-particles) (CC0).
- **Flipbooks de Unity Labs** (CC0): `https://unity3d.com/files/labs/downloads/vfx/assets01/{Nombre}/{Nombre}-flipbooks.zip`, por ejemplo `Explosion02HD` o `WispySmoke01`.
- **Decals de ambientCG:** `Leaking012`–`019`, `RoadLines019`–`022`, `ManholeCover010/011`, `AsphaltDamageSet001`, `GraffitiSet001`, `Door001/002`.
- **Impactos de bala:** de producción propia. Se colocan con `DecalGeometry` (`three/addons/geometries/DecalGeometry.js`) y un pool.

## 5. Implementación FPS

**Viewmodel:**
- **A (recomendada):** el arma va en la misma escena, como hija de la cámara, con escala en espacio de cámara `(k·s, k·s, s)`.
  - `k = tan(fovMundo/2) / tan(fovArma/2)` simula un FOV propio para el arma.
  - `s ≈ 0.1–0.2` es una compresión uniforme que no altera la proyección y deja el arma a pocos centímetros de la cámara, así que nunca atraviesa paredes.
  - Hay que usarla con `camera.near = 0.01` y `reversedDepthBuffer`.
  - Ventajas: depth y velocity salen correctos (TRAA sin ghosting) y el arma recibe las sombras del CSM. Lleva `castShadow = false`.
- **B:** `pass(vmScene, vmCamera, { samples: 4 })` compuesto tras TRAA con `mix(color, vm.rgb, vm.a)`. FOV real y MSAA propio, pero sin AO, sin sombras del mundo y con luz propia. En WebGLRenderer clásico: `autoClear = false`, mundo, `clearDepth()`, arma.

**ADS, retroceso y balanceo:**
- **ADS:** interpola entre la pose de cadera y la que alinea el empty `Sight` con el eje óptico, en unos 0.2 s con easing. Baja el FOV de 75 a 55 y multiplica la sensibilidad por `tan(fovADS/2) / tan(fov/2)`.
- **Retroceso:** patrón por arma (pitch/yaw más ruido) sobre la cámara, recuperado con un muelle críticamente amortiguado. Aparte, una patada del viewmodel (z, pitch, roll) con otro muelle.
- **Balanceo:** retraso del arma respecto al ratón y bob según la velocidad. Todo con `THREE.MathUtils.damp(a, b, λ, dt)` para que no dependa del framerate.

**Colisiones (recomendado: Rapier, que corre igual en cliente y en servidor Node):**
```js
import RAPIER from '@dimforge/rapier3d-compat'; await RAPIER.init();
const cc = world.createCharacterController(0.02);
cc.setMaxSlopeClimbAngle(45 * Math.PI / 180); cc.enableAutostep(0.35, 0.2, false); cc.enableSnapToGround(0.3);
cc.computeColliderMovement(collider, desired);  // la gravedad se suma a mano en `desired`
const m = cc.computedMovement(); const grounded = cc.computedGrounded();
// body.setNextKinematicTranslation(pos + m)
```
- **Mallas de colisión:** simplificadas desde Blender (cajas o convexos); `ColliderDesc.trimesh` solo donde haga falta.
- **`three-mesh-bvh` 0.10.1:** raycasts sobre la malla visual (decals, material del impacto, línea de visión de los bots) con `computeBoundsTree`, `acceleratedRaycast` y `firstHitOnly`. Su ejemplo `characterMovement` sirve como controlador de cápsula ligero. En 0.10, `MeshBVHHelper` pasó a llamarse `BVHHelper`.
- **Impactos:** hitscan con `world.castRayAndGetNormal` y grupos de colisión (mundo / hitboxes / jugador propio).
  - Las hitboxes son cápsulas cinemáticas por hueso; `userData.surface` decide FX, sonido y penetración.
  - Las granadas son cuerpos dinámicos.
  - Más adelante: compensación de lag en el servidor.

**Navmesh para bots:**
```js
import { init, NavMeshQuery, Crowd, exportNavMesh, importNavMesh } from 'recast-navigation';
import { threeToSoloNavMesh, NavMeshHelper } from '@recast-navigation/three';
await init();
const { navMesh } = threeToSoloNavMesh(meshes, { cs: 0.2, ch: 0.2, walkableRadius: 2, walkableHeight: 9, walkableClimb: 2 });
const { path } = new NavMeshQuery(navMesh).computePath(start, end);
const crowd = new Crowd(navMesh, { maxAgents: 16, maxAgentRadius: 0.5 }); crowd.update(dt);
```
- Los parámetros `walkable*` van en vóxeles, no en metros.
- Hornéalo offline y sirve el binario: `exportNavMesh` al generarlo, `importNavMesh` en runtime.
- En Vite hay que añadir `optimizeDeps.exclude: ['recast-navigation']`.
- Hay un editor en https://navmesh.isaacmason.com/.

**Rendimiento** (60+ fps a 1440p = 16.6 ms; a la 3060 Ti le sobra GPU, el límite será la CPU):
- **Draw calls:**
  - Fusiona la geometría estática por material (`BufferGeometryUtils.mergeGeometries`) y usa trim sheets.
  - `InstancedMesh` para props repetidos y `BatchedMesh` para props distintos que comparten material.
  - `object.static = true` hace que WebGPURenderer se salte comprobaciones; `BundleGroup` solo rinde con el backend WebGPU; `THREE.LOD` para las distancias.
  - Cada pasada (pre-pass, beauty, cada cascada) repite los draw calls; objetivo orientativo: < 1 000 en el beauty. Mide con `renderer.info`, `new THREE.GPUTimer(renderer)` y `renderer.inspector = new Inspector()`.
- **Tirones:** `await renderer.compileAsync(scene, camera)` al cargar; `renderer.lighting = new DynamicLighting({ maxPointLights: 16 })` (`three/addons/lighting/DynamicLighting.js`) enciende fogonazos sin recompilar.
- **Texturas en KTX2:** una 2K en BC7 con mips ocupa ~5.3 MB frente a ~21 MB en RGBA8; presupuesto ≤ 1.5 GB de VRAM. UASTC para normales y ORM, ETC1S para albedo de fondo.
  - `npx gltf-transform optimize in.glb out.glb --compress meshopt --texture-compress ktx2` (requiere `ktx` de KTX-Software en el PATH).
  - Al cargar: `new KTX2Loader().setTranscoderPath('/basis/').detectSupport(renderer)` (copiando `three/examples/jsm/libs/basis`) y `GLTFLoader().setKTX2Loader(ktx2).setMeshoptDecoder(MeshoptDecoder)` (`three/addons/libs/meshopt_decoder.module.js`).

## 6. Proyectos open-source de referencia

| Proyecto | Stack y licencia | Qué tomar |
|---|---|---|
| [keenoy009/foundry-tactical](https://github.com/keenoy009/foundry-tactical) | three 0.187 en WebGPU con fallback, TS, Vite 8, Rapier 0.21, Colyseus 0.18; activo en dic 2026. **Sin licencia** (solo para estudiar) | pipeline gltf-transform + ktx2-encoder + meshopt, integración WebGPU + Rapier, netcode 5v5 |
| [madeyexz/turfwar](https://github.com/madeyexz/turfwar) | "Turf War: Taipei", urbano SWAT contra milicia; TS + three 0.180 + SpacetimeDB; **MIT** | mapa urbano, rondas, servidor autoritativo |
| [corosolto/client](https://github.com/corosolto/client) | FPS grande: 27 armas, 925 clips, bots y multijugador; **AGPL-3.0** (no copiar código) | organización de contenido, máquina de estados de animación |
| [iErcann/enari-engine](https://github.com/iErcann/enari-engine) | estilo Counter-Strike, three 0.164, Ammo.js; **MIT** | manejo de armas y viewmodel |
| [Mugen87/dive](https://github.com/Mugen87/dive) | bots de deathmatch con Yuka; **MIT** | IA por objetivos, percepción, elección de arma |
| `games_fps.html` de three.js y `characterMovement` de three-mesh-bvh | MIT | base mínima de movimiento con cápsula |

## 7. Riesgos y pendientes
- Coste de CPU por objeto en WebGPURenderer (#30560), y Firefox en Linux limitado al fallback WebGL2: preset Bajo y disciplina de draw calls desde el primer día.
- No mezclar `postprocessing` de pmndrs con r188.
- **Licencias:** Mixamo, Sonniss y Quaternius (QAL) no permiten redistribuir assets sueltos (fuera de repos públicos). Evitar CC-BY-SA y nombres o logos reales de armas.
- **Por medir en la 3060 Ti:** el coste real de GTAO, TRAA/TAAU, SSS y CSM a 1440p, y si Chrome activa WebGPU por defecto en esta sesión (Wayland frente a X11).
