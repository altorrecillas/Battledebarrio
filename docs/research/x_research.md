# Investigación X: FPS de alta calidad con three.js

**Nota de método:** Claude in Chrome no estaba conectado, así que no se pudo leer X directamente. Se usó búsqueda web (`site:x.com ...`) y se leyeron páginas públicas (GitHub, Substack). Varios posts de X devolvieron HTTP 402 al abrirlos, por lo que de ellos solo se conocen los títulos y fragmentos que mostró el buscador. Las afirmaciones de X no están verificadas.

## 1. Proyectos y demos destacados

| Proyecto | Autor / enlace | Qué lo hace destacar |
|---|---|---|
| **Claude of Duty** | mshumer — [repo](https://github.com/mshumer/Claude-of-Duty), [post X](https://x.com/GithubProjects/status/2081757801807040590) | FPS tipo CoD en three.js r180/WebGL2, unas 55k líneas, MIT, "de un solo prompt" (hay un `prompt.md` en el repo). Usa CSM, prepass de profundidad/normales/velocidad, AO, TAA, motion blur, bloom, LUT, AgX, POM y triplanar. Todo es procedural, sin assets externos, y la física es propia (BVH, ragdolls). Audio sintetizado con Web Audio. |
| Port de Claude of Duty a "Kaigen" | [@gdechichi](https://x.com/gdechichi/status/2109360220178989281) | Afirma ~6x más FPS, carga ~5x más rápida y 21k líneas menos. Indica que el rendimiento de la versión three.js era un problema. |
| FPS multijugador Grok 3 + Cursor | Tejas Kulkarni — [Substack](https://tejaskulkarni.substack.com/p/vibe-coding-a-3d-game-using-ai) | Estilo CoD, multijugador, unas 5000 líneas. Assets de CSM.ai. |
| Orb Shooter | [naurs727](https://github.com/naurs727/orb-shooter) | FPS demo hecho con Gemini 3.1 Pro y Opus 4.6 en Antigravity. |
| Riposte: Frontline, Undersphere | listados en [awesome-ai-built-games](https://github.com/BogerHou/awesome-ai-built-games) y [vibegamer.io](https://vibegamer.io/games/fps) | FPS tácticos hechos con Claude Code. Riposte tiene multijugador P2P. |
| Zombie FPS one-shot | [@ItsmeAjayKV](https://x.com/ItsmeAjayKV/status/2103182241367220407) | Modelo MiMo, sin assets externos, con SFX. |
| Guía "se ve como Unreal con Claude" | [@alexsssaint](https://x.com/alexsssaint/status/2118297765092442622) | Apila unos 10 efectos de post-procesado e iluminación. No se pudo leer el contenido completo. |
| Workflow FPS por sistemas | [@rewind02](https://x.com/rewind02/status/2120175295659426063) | Montar el juego "como un motor real, un sistema a la vez". Empieza con three.js + vite, pointer lock y cápsula. |
| Ciudad solarpunk three.js + Blender | [@0xDeliriumm](https://x.com/0xDeliriumm/status/2131426489035894954) | Luz volumétrica, reflejos en suelo mojado. Demuestra la combinación Blender + three.js. |
| Fortnite/Minecraft en three.js | [@minchoi](https://x.com/minchoi/status/1903089440886583672) | Ejemplos de vibe coding con Grok, Cursor y Claude. |

**Lección del propio autor de Claude of Duty:** admite que no iguala a un CoD real. Los críticos le dieron 3.6-5.0 sobre 10 y en comparación ciega siempre elegían el juego real. Los puntos débiles que cita son manos/armas, detalle de materiales, modelos de enemigos e iluminación indirecta. Un juego 100 % procedural llega a un techo visual.

## 2. Prompts y qué funcionó o falló

- Prompt tipo "Claude of Duty": un único prompt largo, que el repo guarda como `prompt.md`. No se pudo leer su contenido.
- Kulkarni empezó con "a 3D multiplayer, COD-style, browser-based game" con cajas como placeholder. Resumen de su experiencia:
  - Funcionó describir cómo se *siente* el juego en vez de cómo programarlo. Grok 3 dio la mejor primera versión. Pasó a Cursor + Sonnet 3.7 al superar unas 3000 líneas.
  - Falló: cambios visuales que rompían WASD, hit detection con datos de equipo `undefined`, temblor sobre bloques elevados y mallas duplicadas en multijugador. La lógica multi-sala necesitó un prompt de reescritura completa.
- Workflow de @rewind02: construir por sistemas (controles, físicas, armas, IA, etc.), no pedir todo de golpe.
- Patrón común: 1) esqueleto con cajas, 2) sensación de movimiento y disparo, 3) enemigos y mapa, 4) arte y post-procesado al final.

## 3. Técnicas gráficas mencionadas

- **Post-procesado** (según la guía de @alexsssaint): AO, motion blur, bloom, tone mapping (ACES/AgX), TAA y film grain. Orden de pasadas: AO, motion blur, bloom, tone mapping, TAA, grano.
- **WebGPU/TSL en three.js:** los nodos viven en `three/addons/tsl/display/`: GTAO, SSR, SSGI, TRAA, SMAA, motion blur, god rays, lens flare, LUT, film grain. Se componen con `RenderPipeline` (sustituye a EffectComposer). Ver [manual oficial](https://threejs.org/manual/pages/webgpu-postprocessing.html) y [guía](https://threejsresources.com/webgpu/post-processing). SSR y GTAO necesitan normales y profundidad; TRAA necesita velocidad (MRT).
- **Sombras:** cascadas (CSM, 3 cascadas) con sol direccional.
- **Luz:** HDRI para IBL, y ojo con el MSAA del canvas: no sirve una vez activo el post-procesado.
- **Lightmaps horneados desde Blender:** se asignan a `material.lightMap`/`aoMap` con `texture.channel = 1` (segundo UV).
- Los gaussian splats y las decals no aparecieron en lo que se pudo leer.

## 4. Assets y pipeline

- **Compresión:** `gltf-transform optimize in.glb out.glb --compress meshopt --texture-compress ktx2`. KTX2 es lo único que reduce la VRAM (una textura de 64 MB baja a unos 4 MB). WebP no reduce VRAM. Meshopt también comprime animaciones, por lo que conviene para clips esqueléticos. Más datos en [digitalgarden](https://digitalgarden.si/blog/draco-vs-meshopt-ktx2-benchmark/) y en [iniGlowee](https://github.com/iniGlowee/threejs-game-optimization).
- **Otras fuentes citadas:** CSM.ai (assets generados), Blender para escenas y bakes. No se encontraron datos concretos sobre Mixamo ni sonidos en lo accesible.
- **Skills de Claude para three.js** (postprocessing, escena, HDR): listadas en [skillsdirectory](https://www.skillsdirectory.com/skills/henryalouf-threejs-skills) y [thickiran/threejs-hdr-lighting](https://github.com/thickiran/threejs-hdr-lighting).

## 5. Trampas y rendimiento

- Claude of Duty pasó de 12-17 FPS a 28-30 FPS (p50) con **pre-calentamiento de shaders** (de 34 compilaciones durante el juego a 0). El peor frame bajó de más de 700 ms a unos 70 ms.
- El mismo juego tardaba 9-12 s en arrancar. Bajó a unos 4 s.
- Técnicas medidas por [iniGlowee](https://github.com/iniGlowee/threejs-game-optimization): KTX2 con caché, menos programas de shader, congelar matrices estáticas, raycast con BVH, limitar el pixel ratio y desvanecer por oclusión.
- Reducir draw calls con InstancedMesh/BatchedMesh, una sola luz con sombras, mapas de sombra de 1024 o menos.
- Medir en hardware real, no solo en un portátil potente.
- Multijugador: sincronizar estado y sesiones duplicadas es lo que más tiempo consume.

## Recomendaciones para Battle de Barrio

1. **Usar WebGPU + TSL con fallback a WebGL2.** Cadena: GTAO, SSR selectivo, bloom, LUT/grading, TRAA, tone mapping. Hacerlo configurable con presets de calidad (low a ultra).
2. **Pre-calentar shaders** (`compileAsync`) durante la pantalla de carga, y vigilar los tirones por compilación.
3. **Hornear iluminación en Blender** (lightmaps en UV2, `channel = 1`) para el mapa estático, más CSM con sol y HDRI para IBL. Es la mayor mejora visual por coste, y atiende la debilidad de iluminación indirecta de Claude of Duty.
4. **No ser 100 % procedural.** Usar assets reales de PBR, armas y personajes en glTF. Pipeline: Blender, gltf-transform con meshopt + KTX2, cargados con KTX2Loader y MeshoptDecoder.
5. **Invertir en armas en primera persona y manos**, que fue el punto débil citado. Animaciones de Mixamo u originales con retargeting (por verificar).
6. **Raycasts con BVH** (three-mesh-bvh) y colisiones simples. Limitar el pixel ratio (1.5-2) y presupuestar draw calls con instancing.
7. **Prompts por sistemas** en pasos pequeños y probados, dando la sensación deseada. Dejar el arte para el final y reescribir módulos completos cuando el código se vuelva frágil.
8. **Verificar manualmente** los posts de X clave que no se pudieron abrir (@alexsssaint, @rewind02, `prompt.md` de Claude of Duty) cuando haya Chrome conectado.

## Verificación directa (22-12-2026, navegador integrado, solo lectura)

Claude in Chrome seguía sin conexión, pero el navegador integrado de la app sí abre los posts públicos de X sin
iniciar sesión. Se leyeron los dos posts que antes solo se conocían por el buscador:

- **@alexsssaint, guía «three.js que parezca Unreal» (5-11-2026).** Juego de zombis en un crucero, 21 días con Claude
  y sin archivos de arte propios. Su tesis: el aspecto «Unreal» sale de unos diez efectos apilados en orden, con un
  presupuesto medido en cada paso:
  1. luz horneada;
  2. un reflejo por sala;
  3. sombras del sol en 3 cascadas;
  4. niebla de altura;
  5. haces volumétricos;
  6. suelos mojados con reflejo;
  7. AO y motion blur;
  8. bloom con adaptación de la exposición;
  9. gradación de color;
  10. TAA.

  Además recomienda:
  - pedir los efectos por su nombre;
  - elegir el nivel de calidad según la GPU al arrancar y bajarlo si los frames se alargan;
  - compilar todos los shaders en la pantalla de carga;
  - vigilar las draw calls de cada asset nuevo (un cristal con transmisión le duplicó el render de la escena).

  También usa personajes y animaciones de Mixamo y sonido sintetizado.
- **@rewind02, flujo «como un motor real, un sistema cada vez» (10-11-2026).** Ocho pasos: proyecto con
  three.js + Vite y cápsula; maqueta con InstancedMesh; luz (sol bajo, cascadas, cielo HDRI, niebla); post-proceso;
  fusil glTF en su propia cámara de viewmodel con balanceo y retroceso; punto rojo con zoom de FOV; combate; HUD.
  Su conclusión: el aspecto AAA es sobre todo luz y post-proceso.

**Comparación con Battle de Barrio.** Ya implementa 8 de los 10 efectos de la guía (lightmaps de Cycles, CSM,
niebla de altura, god rays, GTAO, motion blur, bloom con autoexposición, gradación y TRAA), además del
precalentamiento de shaders y los presets por calidad. Faltan:
- los reflejos por sala: en interiores, el especular del IBL se ocluye con la luz horneada;
- los reflejos de suelo mojado: el SSR quedó como siguiente paso.

Battle de Barrio también sigue el flujo por sistemas de @rewind02, repartido entre agentes. A diferencia de los dos,
todo el arte es original y hecho en Blender: armas con brazos horneados, mapa con luz horneada y personajes.
