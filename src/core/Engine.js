// Motor: renderer WebGPU (con fallback WebGL2), escenas, cámaras, bucle y sistemas.
import * as THREE from 'three/webgpu';
import { GpuGuard } from './GpuGuard.js';
import { ponCola } from './colaPipelines.js';
import '../render/materialPatches.js';
import { EventBus } from './EventBus.js';
import { Input } from './Input.js';
import { Assets } from './Assets.js';
import { Pipeline, LOCAL_EXPOSURE } from '../render/Pipeline.js';
import { ReflectionProbes } from '../render/ReflectionProbes.js';
import { CollisionWorld } from '../physics/CollisionWorld.js';
import { getPreset, URLP } from '../config.js';
import { DynamicLighting } from 'three/addons/lighting/DynamicLighting.js';

// Resolución dinámica: a partir de cuántos ms por fotograma va lento (54 fps), a cuántos se quiere volver y lo menos que baja
const DYN_LENTO = 18.5, DYN_META = 15.5, DYN_MIN = 0.7;

export class Engine {
  constructor({ container, settings }) {
    this.container = container;
    this.settings = settings;
    this.preset = getPreset(settings);
    this.params = URLP;
    this.bus = new EventBus();
    this.guard = new GpuGuard((f) => this.bus.emit('engine:gpu', f));
    this.systems = [];
    this.time = { dt: 0, elapsed: 0, frame: 0, scale: 1 };
    this.paused = false;
    this.sunVisibility = 1;
    this.ambientLevel = 1; // luz ambiente en los ojos (0..1, sonda del lightmap; 1 = calle abierta)
    this.world = null;
    this._fps = 60;
    this._frameMs = 16.7;
    // resolución dinámica (ver _updateDynamicRes): multiplica la escala de render del preset
    this.dynScale = 1;
    this.dynamicRes = !['0', 'off'].includes(URLP.get('dynres')) && !URLP.has('cam') && !URLP.has('bench') && !URLP.has('freecam');
    this._dyn = { t: 0, ms: 16.7, js: 0, grafica: 0, n: 0, espera: 0, mide: false, ultima: 0, subio: false, paciencia: 8, lento: 0, antes: 0 };
    this._jsMs = 0;
    this._last = performance.now();
    this._tmpV = new THREE.Vector3();
    this._tmpV2 = new THREE.Vector3();
  }

  async init() {
    const wantWebGL = this.settings.backend === 'webgl' || this.guard.escalon.webgl;
    try {
      this.renderer = await this._createRenderer(wantWebGL);
    } catch (e) {
      console.warn('[engine] fallo al iniciar el backend, reintentando con WebGL2', e);
      this.renderer = await this._createRenderer(true);
    }
    const r = this.renderer;
    this.isWebGPU = !!(r.backend && r.backend.isWebGPUBackend);
    this.backendName = this.isWebGPU ? 'WebGPU' : 'WebGL2';
    console.info(`[engine] backend: ${this.backendName}`);

    const tm = { agx: THREE.AgXToneMapping, aces: THREE.ACESFilmicToneMapping, neutral: THREE.NeutralToneMapping }[URLP.get('tm') || 'aces'];
    r.toneMapping = tm ?? THREE.ACESFilmicToneMapping;
    r.toneMappingExposure = 1.0;
    r.outputColorSpace = THREE.SRGBColorSpace;
    r.shadowMap.enabled = true;
    r.shadowMap.type = THREE.PCFShadowMap; // en WebGPURenderer PCF ya es suave (PCFSoft fue eliminado)
    r.setClearColor(0x000000, 0); // los pases se limpian a transparente (composición del viewmodel)
    r.info.autoReset = false;
    // Luces puntuales/foco en arrays de uniformes: encender/apagar fogonazos no recompila materiales
    try {
      r.lighting = new DynamicLighting({ maxPointLights: 32, maxSpotLights: 8 });
    } catch (e) {
      console.warn('[engine] DynamicLighting no disponible', e);
    }
    r.domElement.classList.add('bdb-canvas');
    r.domElement.tabIndex = 0;
    this.container.appendChild(r.domElement);

    // Escena del mundo
    this.scene = new THREE.Scene();
    this.scene.name = 'world';
    this.camera = new THREE.PerspectiveCamera(this.settings.fov, 16 / 9, 0.05, 1600);
    this.camera.name = 'worldCamera';
    this.baseFov = this.settings.fov;
    this.scene.add(this.camera);

    // Escena del viewmodel: su cámara copia la transformación de la del mundo cada frame,
    // así que la iluminación (sol, entorno) del arma está en coordenadas de mundo.
    this.vmScene = new THREE.Scene();
    this.vmScene.name = 'viewmodel';
    this.vmCamera = new THREE.PerspectiveCamera(this.settings.vmFov, 16 / 9, 0.01, 20);
    this.vmCamera.name = 'viewmodelCamera';
    this.vmScene.add(this.vmCamera);
    this.vmSun = new THREE.DirectionalLight(0xfff1dc, 3.0);
    this.vmSun.name = 'vmSun';
    this.vmScene.add(this.vmSun);
    this.vmScene.add(this.vmSun.target);
    // sombra propia del arma y los brazos: caja de 1,2 m delante de la cámara, 0,6 mm por texel (?vmshadow=0 la quita)
    const vs = this.vmSun.shadow;
    vs.mapSize.set(2048, 2048);
    Object.assign(vs.camera, { left: -0.6, right: 0.6, top: 0.6, bottom: -0.6, near: 0.05, far: 2.4 });
    vs.bias = -0.0005;
    vs.normalBias = 0.0011;
    vs.radius = 2.6;
    this.vmSun.castShadow = this._vmShadow();
    // Relleno del viewmodel (el rebote que da el lightmap al mundo y que el IBL del cielo no da): con el sol bajo casi
    // todo el mapa queda a la sombra y, mirando hacia el sol o dentro de una casa, guantes y cuchillo se quedaban en
    // silueta negra (RGB 2-11, frente a paredes de 88-180). Cielo frío arriba, rebote cálido del suelo abajo; escalado
    // como el IBL del arma (sombra/sonda) y al 40 % a pleno sol. Medido con el cuchillo: dentro 2→13-24, sombra a
    // contraluz 11→26-40, sol de cara 149→154 (docs/renders/core/vm_fill_cmp.jpg).
    this.vmFill = new THREE.HemisphereLight(0xbfd6ff, 0x5a4636, 0.0);
    this.vmFillK = 6;
    this.vmScene.add(this.vmFill);

    this.input = new Input(r.domElement, this.bus);
    this.assets = new Assets(r);
    this.assets.maxAnisotropy = this.preset.anisotropy;
    this.assets.compressor.maxSize = this._texMax();
    this.collision = new CollisionWorld();

    this.pipeline = new Pipeline(this);
    this._applySize();
    this.pipeline.build(this.preset);
    this.probes = new ReflectionProbes(this);

    this._onResize = () => this._applySize();
    window.addEventListener('resize', this._onResize);

    window.__BDB_ENGINE = this;
    window.__BDB_STATS = () => this.stats();
    return this;
  }

  /**
   * WebGPU garantiza 16 texturas por sombreador y no da más si no se piden, aunque la gráfica las tenga. Un muro con
   * lightmap, desgaste, detalle, cuatro cascadas de sombra y las sondas de reflexión las roza.
   */
  async _textureLimits() {
    try {
      const a = await navigator.gpu?.requestAdapter({ powerPreference: 'high-performance' });
      const want = {};
      for (const k of ['maxSampledTexturesPerShaderStage', 'maxSamplersPerShaderStage', 'maxInterStageShaderVariables']) {
        const n = Math.min(32, a?.limits?.[k] ?? 0);
        if (n > 16) want[k] = n;
      }
      return want;
    } catch { return {}; }
  }

  async _createRenderer(forceWebGL) {
    const requiredLimits = forceWebGL ? {} : await this._textureLimits();
    const renderer = new THREE.WebGPURenderer({
      antialias: false,
      forceWebGL,
      powerPreference: 'high-performance',
      alpha: false,
      stencil: false,
      requiredLimits,
    });
    await renderer.init();
    this.guard.vigila(renderer);
    const b = renderer.backend;
    if (b?.isWebGPUBackend) ponCola(b.device, Number(URLP.get('cola') ?? 1));
    /** texturas que admite un sombreador de fragmentos en esta gráfica */
    this.maxTextures = b?.isWebGPUBackend ? Math.min(b.device.limits.maxSampledTexturesPerShaderStage, b.device.limits.maxSamplersPerShaderStage)
      : b?.gl?.getParameter(b.gl.MAX_TEXTURE_IMAGE_UNITS) ?? 16;
    return renderer;
  }

  _applySize() {
    const w = this.container.clientWidth || window.innerWidth;
    const h = this.container.clientHeight || window.innerHeight;
    // ventana minimizada o a medio redimensionar: se conserva el tamaño anterior (con 1×1 los efectos que reservan
    // varios niveles de mip piden texturas imposibles)
    if (this._sized && (w < 16 || h < 16)) return;
    this._sized = true;
    const base = Math.min(window.devicePixelRatio || 1, this.preset.maxPixelRatio) * this.preset.renderScale;
    this.superSample = this._superSampleFactor(w, h, base);
    const pr = base * this.superSample * this.dynScale;
    // con supermuestreo el afilado trabaja sobre píxeles más pequeños que los de pantalla: se refuerza
    const sharp = this.pipeline?.u?.sharpness;
    if (sharp) sharp.value = 0.55 - 0.45 * Math.min(1, Math.max(0, (this.superSample * this.dynScale - 1) / 0.5));
    this.renderer.setPixelRatio(pr);
    this.renderer.setSize(w, h, true);
    this.camera.aspect = w / h;
    this.camera.updateProjectionMatrix();
    this.vmCamera.aspect = w / h;
    this.vmCamera.updateProjectionMatrix();
    this.pipeline?.onResize();
    this.bus.emit('engine:resize', { width: w, height: h });
  }

  /**
   * Supermuestreo (preset.superSample, Ultra): en pantallas de hasta ~1080p-1200p el mundo se renderiza por encima
   * de la resolución nativa (hasta 1,5×, ~4,7 Mpx internos) y el navegador lo reduce al componer: aristas,
   * barandillas, cables, follaje y texturas lejanas mucho más definidos que con solo TAA. En 1440p sube poco y en
   * 4K nada. La resolución dinámica sigue actuando por debajo si el frame no llega. ?ss=0 lo quita; ?ss=2 lo fuerza.
   */
  _superSampleFactor(w, h, base) {
    const q = URLP.get('ss');
    if (q !== null && Number.isFinite(Number(q))) {
      const f = Number(q);
      return f > 1 ? Math.min(f, 2) : 1;
    }
    const cap = this.preset.superSample || 1;
    if (cap <= 1) return 1;
    const px = Math.max(1, w * h * base * base);
    return Math.round(Math.max(1, Math.min(cap, Math.sqrt(4.7e6 / px))) * 100) / 100;
  }

  /** Lado máximo de las texturas: el del preset, o menos si la gráfica ya se ha quedado sin memoria (GpuGuard). */
  _texMax() { return Math.min(this.preset.texMax ?? Infinity, this.guard.escalon.texMax); }

  setQuality(name) {
    this.settings.quality = name;
    this.preset = getPreset(this.settings);
    this.renderer.shadowMap.type = THREE.PCFShadowMap; // en WebGPURenderer PCF ya es suave (PCFSoft fue eliminado)
    this.assets.maxAnisotropy = this.preset.anisotropy;
    this.assets.compressor.maxSize = this._texMax(); // vale para lo que se cargue desde ahora
    this.dynScale = 1; // preset nuevo: la resolución dinámica vuelve a empezar desde la escala completa
    Object.assign(this._dyn, { espera: 3, ultima: 0, subio: false, paciencia: 8, lento: 0, antes: 0 });
    this._applySize();
    this.vmSun.castShadow = this._vmShadow();
    this.world?.sky?.setQuality?.(this.preset);
    this.pipeline.build(this.preset);
    // las sondas cambian la forma de los materiales: si el preset las activa, desactiva o cambia de tamaño, se rehacen
    const size = this._probeSize();
    if (this.world && (size > 0) !== this.probes.local) {
      this.probes.setWorld(this.world, { size });
      for (const sc of [this.scene, this.vmScene]) sc.traverse((o) => { for (const m of [].concat(o.material || [])) m.needsUpdate = true; });
      if (this.probes.local) this.captureProbes();
    } else if (this.probes.local && size !== this.probes.size) {
      this.probes.size = size;
      this.captureProbes();
    }
    this.bus.emit('engine:quality', { preset: this.preset, name });
  }

  _vmShadow() { return this.settings.quality !== 'low' && URLP.get('vmshadow') !== '0'; }

  /** Lado del cubemap de las sondas de reflexión (0 = sin sondas). ?probes=0|64|128|256 lo fuerza. */
  _probeSize() {
    if (URLP.has('probes')) return Math.max(0, Math.min(512, Number(URLP.get('probes')) || 0));
    const v = this.preset.probes;
    return v === true ? 128 : Number(v) || 0;
  }

  /** Captura las sondas de reflexión del mundo (con la pantalla de carga delante: mueve la cámara). */
  async captureProbes(onProgress) {
    if (!this.probes.local) return;
    try {
      await this.probes.capture(onProgress);
      if (URLP.get('probedebug') === '1') this.probes.showDebug(true);
    } catch (e) {
      console.warn('[engine] captura de sondas de reflexión: ' + (e?.stack || e));
    }
  }

  setWorldFov(fov) {
    if (Math.abs(this.camera.fov - fov) < 1e-4) return;
    this.camera.fov = fov;
    this.camera.updateProjectionMatrix();
  }

  setViewmodelFov(fov) {
    if (Math.abs(this.vmCamera.fov - fov) < 1e-4) return;
    this.vmCamera.fov = fov;
    this.vmCamera.updateProjectionMatrix();
  }

  setWorld(world) {
    this.world = world;
    // los mapas con horizonte modelado (sierra a varios km) piden más alcance; la precisión la fija `near`
    const far = world?.look?.far ?? 1600;
    if (this.camera.far !== far) { this.camera.far = far; this.camera.updateProjectionMatrix(); }
    this.vmScene.environment = this.scene.environment;
    this.vmScene.environmentIntensity = this.scene.environmentIntensity ?? 1;
    this.pipeline.u.localHi.value = LOCAL_EXPOSURE.hi; // lo que ajuste un mapa (postFX) no pasa al siguiente
    this.pipeline.u.localLo.value = LOCAL_EXPOSURE.lo;
    this.pipeline.setWorld(world); // antes de compilar: los materiales reciben de aquí el detalle de la sombra del sol
    // sondas de reflexión locales: se instalan antes de compilar; se capturan después (captureProbes)
    this.probes.setWorld(world, { size: this._probeSize() });
    this.applyPostFX(world?.postFX);
  }

  /**
   * El mundo controla su "look": { toneMapping: 'aces'|'agx'|'neutral', exposure, contrast, saturation,
   * vignette, grain, aoStrength, giStrength, localHi, localLo (exposición local), shadowTint: [r,g,b], highlightTint: [r,g,b], bloom: { strength, radius, threshold },
   * autoExposure: { enabled, refLum, strength, min, max, speedUp, speedDown },
   * bakedGI: true si el mundo trae luz indirecta horneada (lightmaps): Ultra usa GTAO en vez de SSGI }
   */
  applyPostFX(fx) {
    if (!fx) return;
    const r = this.renderer;
    const tmMap = { agx: THREE.AgXToneMapping, aces: THREE.ACESFilmicToneMapping, neutral: THREE.NeutralToneMapping };
    if (fx.toneMapping && tmMap[fx.toneMapping] !== undefined && !URLP.has('tm')) r.toneMapping = tmMap[fx.toneMapping];
    const u = this.pipeline.u;
    for (const k of ['exposure', 'contrast', 'saturation', 'vignette', 'grain', 'aoStrength', 'giStrength', 'localHi', 'localLo']) {
      if (typeof fx[k] === 'number') u[k].value = fx[k];
    }
    if (Array.isArray(fx.shadowTint)) u.shadowTint.value.setRGB(...fx.shadowTint);
    if (Array.isArray(fx.highlightTint)) u.highlightTint.value.setRGB(...fx.highlightTint);
    if (fx.bloom) this.pipeline.setBloom(fx.bloom);
    if (fx.autoExposure) this.pipeline.setAutoExposure(fx.autoExposure); // { enabled, refLum, strength, min, max, speedUp, speedDown }
    // Mundo con luz indirecta horneada: el pipeline cambia el SSGI por GTAO (si no, la GI se cuenta dos veces)
    const baked = !!fx.bakedGI;
    if (baked !== this.pipeline.bakedGI) {
      this.pipeline.bakedGI = baked;
      if (this.preset.ssgi) this.pipeline.build(this.preset);
    }
    this._postFX = fx;
  }

  addSystem(sys) {
    if (this.systems.includes(sys)) return sys;
    this.systems.push(sys);
    this.systems.sort((a, b) => (a.priority ?? 0) - (b.priority ?? 0));
    return sys;
  }

  removeSystem(sys) {
    const i = this.systems.indexOf(sys);
    if (i !== -1) this.systems.splice(i, 1);
  }

  start() {
    this._last = performance.now();
    this.renderer.setAnimationLoop(() => this._loop());
  }

  stop() {
    this.renderer.setAnimationLoop(null);
  }

  _loop() {
    const now = performance.now();
    let dt = (now - this._last) / 1000;
    this._last = now;
    if (this.dynamicRes) this._updateDynamicRes(dt);
    this._frameMs = this._frameMs * 0.9 + dt * 1000 * 0.1;
    if (dt > 0) this._fps = this._fps * 0.95 + (1 / dt) * 0.05;
    dt = Math.min(dt, 1 / 20);
    const sdt = this.paused ? 0 : dt * this.time.scale;
    this.time.dt = sdt;
    this.time.realDt = dt;
    this.time.elapsed += sdt;
    this.time.frame++;

    for (let i = 0; i < this.systems.length; i++) {
      const s = this.systems[i];
      if (s.enabled === false) continue;
      if (this._prewarming) break; // durante el precalentamiento no se toca el estado de la escena
      if (this.paused && !s.runWhenPaused) continue;
      s.update(s.runWhenPaused ? dt : sdt, this);
    }

    this._syncViewmodel();
    this.probes.update(dt);
    this.pipeline.update(this.paused ? 0 : dt);
    if (!this._holdRender) {
      this.renderer.info.reset();
      const mide = this.dynamicRes && this._dyn.mide && this.time.frame % 11 === 0;
      if (mide) this._cronometra(() => this.pipeline.render()); else this.pipeline.render();
    }
    this.input.endFrame();
    if (this.dynamicRes) this._jsMs = performance.now() - now;
  }

  /**
   * Resolución dinámica: baja la escala de render (mínimo 0,7 de la del preset) solo cuando quien no llega es la gráfica. Si manda el
   * procesador, bajarla no gana nada y cada cambio cuesta un tirón (se vuelven a reservar todas las imágenes), así que no se toca.
   * Se sabe comparando `js`, lo que tarda el procesador en preparar el fotograma, con `grafica`, lo que suman los pases de la
   * gráfica: solo se baja si va lento y ella trabaja claramente más que él.
   */
  _updateDynamicRes(dt) {
    const d = this._dyn;
    if (!this.world || this.paused || this._prewarming || this._holdRender || dt <= 0 || dt > 0.25 || document.hidden) {
      d.t = 0;
      return;
    }
    d.ultima += dt;
    if (d.espera > 0) { d.espera -= dt; d.t = 0; return; }
    const ms = dt * 1000, k = Math.min(1, dt / 0.5);
    if (d.t === 0) { d.ms = ms; d.js = this._jsMs; d.grafica = d.n = 0; } else {
      d.ms += (Math.min(ms, d.ms * 3) - d.ms) * k;
      d.js += (Math.min(this._jsMs, d.js * 3) - d.js) * k;
    }
    d.t += dt;
    const crono = this.renderer.backend.hasTimestamp, lento = d.ms > (crono ? DYN_LENTO : 20.5);
    d.lento = lento ? d.lento + dt : 0;
    const mide = lento || this.dynScale < 1;
    if (mide && !d.mide) d.grafica = d.n = 0; // lo medido en otro momento no vale
    d.mide = mide;
    if (d.t < 2 || d.n < 6) return;
    let v = this.dynScale;
    // Cuánto más que el procesador ha de trabajar la gráfica para que bajar sirva. Si él solo ya no cabe en 60 por segundo, bajar apenas
    // gana; y en WebGL2 el cronómetro cuenta también los ratos en que la gráfica espera
    const manda = d.js * (this.isWebGPU && d.js < 16.5 ? 1.15 : 1.5);
    if (d.lento > 2 && !crono && d.antes && d.ms > d.antes * 0.92) {
      v = 1; d.antes = 0; d.espera = 60; // sin cronómetro: bajar no ha servido, no era la gráfica
    } else if (d.lento > 2 && d.grafica > Math.max(manda, DYN_META * 0.95)) {
      // manda la gráfica: lo justo para que quepa, entre 0,1 y 0,2 de una vez
      v *= Math.min(0.9, Math.max(0.8, Math.sqrt(Math.max(DYN_META, d.js) / d.grafica)));
      d.antes = d.ms;
      // si se acababa de subir, esa subida sobraba: la próxima se piensa cuatro veces más, y así no va y viene
      if (d.subio && d.ultima < 20) d.paciencia = Math.min(480, d.paciencia * 4);
    } else if (v < 1 && d.ultima > d.paciencia) {
      // sube si va a seguir cabiendo, o si aun así seguiría mandando el procesador: verlo menos nítido sin ganar nada no tiene sentido
      const sube = Math.min(1, v + 0.1), g = d.grafica * (sube / v) ** 2;
      if ((!crono && !lento) || g < DYN_META * 0.95 || (this.isWebGPU ? g : d.grafica) < manda * 0.85) v = sube; // las esperas no crecen con la escala
      if (d.subio && d.ultima > 60) d.paciencia = 8;
    }
    v = Math.min(1, Math.max(DYN_MIN, Math.round(v * 20) / 20));
    if (v === this.dynScale) return;
    d.subio = v > this.dynScale;
    d.ultima = 0;
    console.info(`[engine] resolución dinámica: ${d.ms.toFixed(1)} ms por fotograma (procesador ${d.js.toFixed(1)}, gráfica ${d.grafica.toFixed(1)}): escala ${this.dynScale} → ${v}`);
    this.dynScale = v;
    this._applySize();
    d.espera = Math.max(d.espera, 0.6); // los fotogramas del cambio no cuentan
    d.t = d.lento = 0;
    if (d.subio) d.antes = 0;
  }

  /**
   * Pinta un fotograma cronometrando la gráfica (uno de cada diez, y solo si va lento o reducido). En WebGPU, pase a pase y sumando:
   * de principio a fin contaría también los huecos en que la gráfica espera al procesador.
   */
  _cronometra(pinta) {
    const d = this._dyn, be = this.renderer.backend;
    // sin cronómetro en este navegador solo se da por seguro que manda la gráfica si al procesador le sobra más de medio fotograma
    if (!be.hasTimestamp) { pinta(); d.grafica = d.js < d.ms * 0.8 ? d.ms : d.js; d.n++; return; }
    let suma = 0, faltan = 1, vale = true;
    const cuenta = (x) => {
      if (x && x.delta >= 0 && x.delta < 250) suma += x.delta; else vale = false; // un reloj reiniciado da cifras absurdas
      if (--faltan === 0 && vale && d.mide) d.grafica += (suma - d.grafica) / Math.min(++d.n, 10);
    };
    const roto = () => cuenta(null);
    if (!be.isWebGPUBackend) {
      const t = be.beginTimer();
      try { pinta(); } finally { be.endTimer(t).then(cuenta, roto); }
      return;
    }
    const abre = be.beginRender;
    be.beginRender = function (pase) {
      const t = this.beginTimer();
      faltan++;
      try { return abre.call(this, pase); } finally { this.endTimer(t).then(cuenta, roto); }
    };
    try { pinta(); } finally { be.beginRender = abre; }
    cuenta({ delta: 0 });
  }

  /** La cámara del viewmodel copia la del mundo; el sol del viewmodel copia al del mundo. */
  _syncViewmodel() {
    const cam = this.camera;
    cam.updateMatrixWorld();
    const vc = this.vmCamera;
    cam.getWorldPosition(vc.position);
    cam.getWorldQuaternion(vc.quaternion);
    vc.updateMatrixWorld(true);

    const sun = this.world?.sun;
    if (sun) {
      const dir = this._tmpV.copy(sun.position).sub(sun.target.position).normalize();
      const c = this.vmSun.target.position.set(0, -0.08, -0.42).applyMatrix4(vc.matrixWorld); // centro de la caja de sombra
      this.vmSun.position.copy(c).addScaledVector(dir, 1.2);
      this.vmSun.color.copy(sun.color);
      this.vmSun.intensity = sun.intensity * (0.06 + 0.94 * this.sunVisibility);
      this.vmSun.target.updateMatrixWorld();
    }
    if (this.vmScene.environment !== this.scene.environment) {
      this.vmScene.environment = this.scene.environment;
    }
    // IBL del arma: menos a la sombra que al sol (rebote del suelo soleado) y, con la sonda del lightmap, la luz
    // ambiente del sitio (1 en la calle, 0.3-0.4 dentro de los edificios). Se toma la más oscura de las dos, sin
    // multiplicarlas: dentro de una casa la sonda ya cuenta lo que tapan techo y paredes, y multiplicar por la sombra
    // del sol dejaba guantes y cuchillo en silueta negra (0,17-0,22 frente al 0,3-0,4 de los soldados del mismo cuarto)
    const shade = 0.55 + 0.45 * this.sunVisibility;
    const amb = this.world?.ambientProbe ? Math.min(shade, this.ambientLevel) : shade;
    this.vmScene.environmentIntensity = (this.scene.environmentIntensity ?? 1) * amb;
    // Con la rejilla de luz (LightGrid.js) el arma ya recibe el rebote del sitio con su color: el relleno azul de antes lo contaba
    // dos veces y dejaba las mangas azules en cuartos cálidos. Queda un hilo neutro para que el metal negro no se pierda.
    const rejilla = !!(this.lightGrid ?? this.world?.lightGrid);
    if (rejilla !== this._vmRejilla) {
      this._vmRejilla = rejilla;
      this.vmFill.color.setHex(rejilla ? 0xf2efe9 : 0xbfd6ff);
      this.vmFill.groundColor.setHex(rejilla ? 0x6b625a : 0x5a4636);
    }
    this.vmFill.intensity = (rejilla ? this.vmFillK * 0.12 : this.vmFillK) * amb * (1 - 0.6 * this.sunVisibility);
  }

  /** Fuerza la compilación de todos los materiales visibles (evita tirones al empezar). */
  /**
   * Compila de antemano todos los materiales/pipelines para evitar tirones a mitad de partida.
   * Fuerza visibles los objetos ocultos (reservas de efectos, armas no equipadas, LODs) y las mallas
   * instanciadas vacías, renderiza `frames` frames a través del pipeline real (MRT, sombras, viewmodel)
   * y lo restaura todo. Hay que llamarlo con una pantalla de carga delante: esos frames se ven raros.
   * Los objetos con `userData.noPrewarm` se respetan.
   */
  async prewarm(frames = 3, { forceVisible = true } = {}) {
    const culled = [];
    const hidden = [];
    const counts = [];
    const visit = (root) => root.traverse((o) => {
      if (o.userData?.noPrewarm) return;
      if (forceVisible && o.visible === false) { hidden.push(o); o.visible = true; }
      if (o.isMesh || o.isPoints || o.isLine || o.isSprite) {
        if (o.frustumCulled) { culled.push(o); o.frustumCulled = false; }
        if (forceVisible && o.isInstancedMesh && o.count === 0 && o.instanceMatrix?.count > 0) { counts.push(o); o.count = 1; }
      }
    });
    visit(this.scene);
    visit(this.vmScene);
    const t0 = performance.now();
    const steps = []; // tiempos por fase, para el registro
    let tPrev = t0;
    const progs = () => this.renderer._pipelines?.programs?.fragment?.size ?? '?';
    const mark = (name) => { const t = performance.now(); steps.push(`${name} ${Math.round(t - tPrev)} ms/${progs()} prog`); tPrev = t; };
    this._prewarming = true;
    try {
      if (this.renderer.compileAsync) {
        await this._compileForPass(this.pipeline.scenePass, this.scene, this.camera);
        mark('escena');
        await this._compileForPass(this.pipeline.vmPass, this.vmScene, this.vmCamera);
        mark('arma');
      }
      for (let i = 0; i < frames; i++) {
        this._syncViewmodel();
        this.renderer.info.reset();
        this.pipeline.render();
        mark(`frame${i + 1}`);
        // rAF se detiene si la ventana está tapada o en segundo plano: con el temporizador la carga sigue igualmente
        await new Promise((r) => { const t = setTimeout(r, 60); requestAnimationFrame(() => { clearTimeout(t); r(); }); });
      }
    } finally {
      for (const o of culled) o.frustumCulled = true;
      for (const o of hidden) o.visible = false;
      for (const o of counts) o.count = 0;
      this._prewarming = false;
    }
    console.info(`[engine] prewarm: ${Math.round(performance.now() - t0)} ms (${hidden.length} ocultos, ${counts.length} instanciados vacíos; fases: ${steps.join(', ')})`);
  }

  /**
   * Compila los materiales de `scene` con el mismo render target y MRT que usa `passNode` al renderizar.
   * compileAsync arma el contexto con el destino y el MRT activos: sin ellos compila variantes que el pase de
   * escena (MRT: color, normal, velocidad...) no usa, y el primer frame volvía a compilarlo todo de forma síncrona
   * (en frío, ~9 s de los ~14 s del precalentamiento). Mientras dura, el bucle no renderiza (el destino activo es
   * el del pase).
   */
  async _compileForPass(passNode, scene, camera) {
    const r = this.renderer;
    if (!passNode?.renderTarget) {
      await r.compileAsync(scene, camera).catch(() => {});
      return;
    }
    // r188: el pase sabe compilarse con su destino, su MRT y su contexto (el del SSR cambia todos los materiales)
    if (typeof passNode.compileAsync === 'function') {
      this._holdRender = true;
      try {
        await passNode.compileAsync(r);
      } catch (e) {
        console.warn('[engine] compileAsync (pase)', e);
      } finally {
        this._holdRender = false;
      }
      return;
    }
    const prevRT = r.getRenderTarget();
    const prevMRT = r.getMRT();
    this._holdRender = true;
    r.setRenderTarget(passNode.renderTarget);
    r.setMRT(passNode.getMRT?.() ?? null);
    try {
      await r.compileAsync(scene, camera);
    } catch (e) {
      console.warn('[engine] compileAsync', e);
    } finally {
      r.setRenderTarget(prevRT);
      r.setMRT(prevMRT);
      this._holdRender = false;
    }
  }

  stats() {
    const info = this.renderer?.info;
    return {
      backend: this.backendName,
      fps: Math.round(this._fps),
      frameMs: +this._frameMs.toFixed(2),
      drawCalls: info?.render?.drawCalls ?? info?.render?.calls ?? 0,
      triangles: info?.render?.triangles ?? 0,
      geometries: info?.memory?.geometries ?? 0,
      textures: info?.memory?.textures ?? 0,
      quality: this.settings.quality,
      pixelRatio: this.renderer?.getPixelRatio(),
      superSample: this.superSample,
      texturesMB: Math.round((info?.memory?.texturesSize ?? 0) / 1048576),
      dynScale: this.dynScale,
    };
  }

  dispose() {
    this.stop();
    window.removeEventListener('resize', this._onResize);
    this.input.dispose();
    this.pipeline.dispose();
    this.renderer.dispose();
  }
}
