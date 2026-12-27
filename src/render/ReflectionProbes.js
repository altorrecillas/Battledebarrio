// Sondas de reflexión locales.
//
// El IBL de la escena es el cielo (HDRI). Sirve para lo que ve el cielo, pero una ventana a pie de calle refleja la
// fachada de enfrente, y el suelo pulido de un bar refleja el bar: con el cielo como único entorno todo lo que el
// SSR no encuentra en pantalla (lo que queda detrás de la cámara, sobre todo) reflejaba un cielo que no está ahí.
//
// Cada zona del mapa (world.rooms: salas, tramos de calle y plazas, con su caja y su punto de captura) tiene un
// cubemap capturado EN EL MOTOR al cargar, prefiltrado por rugosidad (PMREM). En el shader hay 4 ranuras activas
// (las 2 salas y las 2 zonas de exterior más cercanas a la cámara) y cada píxel elige por SU posición:
//   · dentro de la caja de una sala → la sonda de esa sala, proyectada sobre la caja (corrección de paralaje);
//   · en la calle → la sonda del tramo, proyectada sobre las fachadas y abierta por arriba (el cielo sigue en el
//     infinito), fundida con la del tramo vecino y, lejos de las dos, con el cielo.
// Las sondas solo cambian la parte especular. La difusa de lo que no lleva luz horneada sale de la rejilla de luz del mapa
// (LightGrid.js) si la hay, y si no, del cielo.
//
// La captura reutiliza el destino, el MRT y el contexto del pase de escena, y las sombras en cascada siguen a su cámara: así
// no se compila ni una variante nueva de material y el coste es solo el de renderizar. La cámara es suya: si moviera la del
// jugador, lo que recuerda «la cámara del fotograma anterior» (sombras de contacto, velocidad, SSR) se quedaría con la de la
// sonda, y en las capturas a ratos el menú parpadeaba.
import * as THREE from 'three/webgpu';
import {
  Fn, If, vec3, float, cubeTexture, texture, positionWorld, mix, max, min, smoothstep, normalize, length,
  pmremTexture, materialEnvIntensity, cameraPosition,
} from 'three/tsl';
import { comun } from './comun.js';
import { figura } from './LightGrid.js';

const SLOTS = 4; // 0,1: salas (interior) · 2,3: exterior
const INTERIOR_EDGE = 0.2; // m: margen de fundido fuera de la caja de una sala
const EXTERIOR_FADE = 7; // m: fundido de una sonda de exterior fuera de su caja
const FADE_TIME = 0.22; // s: fundido de una ranura al cambiar de zona
const MAX_DIST = { interior: 30, exterior: 70 };
// Elección de ranuras: manda la distancia, pero una zona que no se ve desde la cámara cuenta como si estuviera más
// lejos (dentro de un bar, la calle de detrás del muro no pinta nada; la plaza que se ve por la puerta, sí).
const RESCORE = 0.15; // s entre evaluaciones
const HIDDEN = { interior: 7, exterior: 26 }; // m de penalización si un muro tapa la zona
const BEHIND = 5; // m de penalización si queda a la espalda
const STICKY = 1.5; // m de ventaja de las zonas que ya están puestas (evita vaivenes en las fronteras)
const CANDIDATES = 7; // zonas por tipo a las que se les prueba la visibilidad (rayos)

// ---------------------------------------------------------------- uniformes compartidos (una instancia activa)
const sharedTex = () => {
  // misma clase de textura que un PMREM (cubo de render target) para que el shader no cambie al asignar la real
  const t = new THREE.CubeTexture();
  t.isRenderTargetTexture = true;
  return t;
};
const U = {
  slots: Array.from({ length: SLOTS }, () => ({
    bmin: comun(new THREE.Vector3(-1, -1, -1)),
    bmax: comun(new THREE.Vector3(1, 1, 1)),
    pos: comun(new THREE.Vector3()),
    w: comun(0),
    maxLod: comun(0),
    tex: cubeTexture(sharedTex()),
  })),
  vmPos: comun(new THREE.Vector3()), // posición de la cámara del mundo (para el arma en primera persona)
  strength: comun(1), // 0 = solo cielo (depuración / A-B)
  // cuánto se relaja, donde manda una sonda, la oclusión especular que los materiales del nivel aplican al cielo
  // (0 = se mantiene entera, 1 = desaparece). La sonda ya trae el brillo del sitio; queda algo para los rincones.
  soRelax: comun(0.65),
};

// ---------------------------------------------------------------- TSL
/** Distancia (m) de P a la caja; 0 dentro. */
const distToBox = (P, bmin, bmax) => length(max(max(bmin.sub(P), P.sub(bmax)), 0.0));

/** Distancias por eje hasta salir de la caja desde P (dentro) en la dirección R. */
const exitT = (P, R, bmin, bmax) => {
  const pos = R.greaterThanEqual(0);
  const d = pos.select(R.max(1e-4), R.min(-1e-4));
  return pos.select(bmax, bmin).sub(P).div(d);
};

function slotWeights(P) {
  const w = U.slots.map((s, i) => {
    const d = distToBox(P, s.bmin, s.bmax);
    const fade = i < 2 ? INTERIOR_EDGE : EXTERIOR_FADE;
    return smoothstep(0.0, fade, d).oneMinus().mul(s.w);
  });
  const wI = min(w[0].add(w[1]), 1.0);
  const wE = min(w[2].add(w[3]), 1.0);
  return { w, wI, wE };
}

/** Peso total de sonda en el píxel (0 = entorno de cielo, 1 = sonda local). Para quien module el especular del cielo. */
export const probeWeight = () => {
  const { wI, wE } = slotWeights(positionWorld);
  return wI.oneMinus().mul(wE.oneMinus()).oneMinus().mul(U.strength);
};

/** Oclusión especular `so` (pensada para el cielo) relajada donde el píxel usa una sonda local. */
export const probeSpecularOcclusion = (so) => mix(so, float(1), probeWeight().mul(U.soRelax));

class ProbeEnvNode extends THREE.Node {
  static get type() {
    return 'ProbeEnvNode';
  }

  /** @param fixedPosition nodo vec3 con la posición a usar en vez de la del fragmento (arma en primera persona) */
  constructor(owner, fixedPosition = null) {
    super('vec3');
    this.owner = owner;
    this.fixedPosition = fixedPosition;
  }

  setup(builder) {
    const sky = this.owner.skyNode;
    const ctx = builder.context;
    const level = ctx.getTextureLevel ? ctx.getTextureLevel(this) : null;
    const mat = builder.material;
    if (!this.owner.active || !ctx.getUV || !level) return sky;
    const P = this.fixedPosition || positionWorld;
    if (level.isConstNode === true) {
      // irradiancia (nivel constante 1). EnvironmentNode la multiplica por π y por la intensidad de entorno del material
      const grid = this.owner.grid;
      if (!grid || mat?.userData?.baked) return sky;
      const k = max(materialEnvIntensity, 1e-4).mul(Math.PI);
      return grid.irradiance(P, normalize(ctx.getUV(this, builder)), sky.rgb.mul(k), mat?.leafBack ?? null,
        ...(figura.activa && builder.object?.isSkinnedMesh ? [normalize(cameraPosition.sub(P)), mat?.name.slice(-1)] : [])).div(k);
    }
    // sin zonas (calidad baja) o materiales que renuncian: el cielo de siempre
    if (!this.owner.local || mat?.userData?.envProbes === false) return sky;
    const R = normalize(ctx.getUV(this, builder));
    const r = float(level).clamp();
    const sample = (s, dir) => s.tex.sample(dir).level(s.maxLod.mul(r).mul(float(2.0).sub(r))).rgb;
    const refleja = (s, i) => {
      const Pc = P.clamp(s.bmin, s.bmax);
      const t3 = exitT(Pc, R, s.bmin, s.bmax);
      if (i < 2) {
        // sala: caja cerrada
        const t = min(t3.x, min(t3.y, t3.z));
        return sample(s, Pc.add(R.mul(t)).sub(s.pos));
      }
      // exterior: las fachadas (y el suelo) se proyectan; lo que sale por arriba es cielo y no tiene paralaje
      const tWall = min(t3.x, t3.z);
      const hit = normalize(Pc.add(R.mul(min(tWall, t3.y))).sub(s.pos));
      const k = R.y.greaterThan(0).select(smoothstep(0.55, 1.0, t3.y.div(tWall)), 1.0);
      return sample(s, mix(R, hit, k));
    };
    // Cada píxel lee solo lo que le toca: casi siempre es una sonda de calle, y las otras tres ranuras y el cielo pesan cero.
    return Fn(() => {
      const q = slotWeights(P);
      const w = q.w.map((v) => v.toVar()), wI = q.wI.toVar(), wE = q.wE.toVar();
      const suma = (i) => {
        const c = vec3(0).toVar();
        for (const k of [i, i + 1]) If(w[k].greaterThan(0), () => { c.addAssign(refleja(U.slots[k], k).mul(w[k])); });
        return c.div(max(w[i].add(w[i + 1]), 1e-4));
      };
      const cI = suma(0), cE = suma(2);
      // las sondas ya están en unidades de escena; el cielo se multiplica después por la intensidad de entorno del
      // material (EnvironmentNode), así que aquí se divide para que esa multiplicación no las toque
      const luz = mix(cE.mul(wE), cI, wI).div(max(materialEnvIntensity, 1e-4)).mul(U.strength).toVar();
      const wSky = mix(1, wI.oneMinus().mul(wE.oneMinus()), U.strength).toVar();
      If(wSky.greaterThan(0), () => { luz.addAssign(sky.rgb.mul(wSky)); });
      return luz;
    })();
  }
}

// ---------------------------------------------------------------- sistema
const _pt = new THREE.Vector3();
const _fwd = new THREE.Vector3();

export class ReflectionProbes {
  constructor(engine) {
    this.engine = engine;
    this.u = U;
    this.zones = [];
    this.active = false; // decide la forma del shader: se fija al instalar, antes de compilar
    this.local = false; // hay zonas de reflexión (en calidad baja, no)
    this.grid = null; // rejilla de luz del mapa (LightGrid)
    this.ready = false; // hay capturas
    this.size = 128;
    this.skyNode = null;
    this.envNode = null;
    this.vmEnvNode = null;
    this._slots = U.slots.map((u, i) => ({ u, kind: i < 2 ? 'interior' : 'exterior', zone: null, want: null }));
    this._lastPos = new THREE.Vector3();
    this._scoreT = 0;
    this._debug = null;
  }

  /**
   * Instala el entorno con sondas en la escena y en la del arma. Hay que llamarlo antes de compilar materiales.
   * @param world mundo con `rooms` ([{ id, kind: 'interior'|'street'|'plaza', box: Box3, probe: Vector3 }]) y `sky.envRT`
   */
  setWorld(world, { size = 128 } = {}) {
    this.dispose();
    const { scene, vmScene } = this.engine;
    const sky = world?.sky?.envRT?.texture || scene.environment;
    const rooms = world?.rooms || [];
    this.local = !!sky && rooms.length > 0 && size > 0;
    this.grid = world?.lightGrid || null;
    this.active = this.local || !!(sky && this.grid);
    this.skyNode = sky ? pmremTexture(sky) : null; // también sin sondas: los soldados conservan el nodo de entorno
    if (!this.active) return;
    this.size = size;
    // las salas se ven bien con 128 (reflejos anchos, superficies cercanas); la calle necesita más para que un
    // escaparate devuelva algo reconocible de la acera de enfrente
    this.zones = (this.local ? rooms : []).map((r) => {
      const kind = r.kind === 'interior' ? 'interior' : 'exterior';
      return { id: r.id, kind, box: r.box.clone(), probe: r.probe.clone(), pmrem: null, size: kind === 'interior' ? Math.min(size, 128) : size };
    });
    // ranuras vacías: el PMREM del cielo (textura válida del mismo tipo), con peso 0
    for (const s of U.slots) {
      s.tex.value = sky;
      s.maxLod.value = (sky.mipmaps?.length || 1) - 1;
      s.w.value = 0;
    }
    this.envNode = new ProbeEnvNode(this);
    this.vmEnvNode = new ProbeEnvNode(this, U.vmPos);
    scene.environmentNode = this.envNode;
    vmScene.environmentNode = this.vmEnvNode;
  }

  /**
   * Captura todas las zonas (6 caras cada una) y las prefiltra.
   * turno (opcional): se llama tras cada cara; si devuelve una promesa, se deja todo como estaba hasta que se cumpla. Así se capturan a
   * ratos con el menú en pantalla. Si entretanto se cambia de mapa, la captura se abandona.
   */
  async capture(onProgress, turno = null) {
    if (!this.active || !this.zones.length) return;
    // una captura cada vez: la siguiente espera a que acabe la que está en curso
    while (this._capturing) await this._capturing;
    let release;
    this._capturing = new Promise((res) => { release = res; });
    try {
      await this._capture(onProgress, turno);
    } finally {
      this._capturing = null;
      release();
    }
  }

  async _capture(onProgress, turno) {
    if (!this.active || !this.zones.length) return;
    const zonas = this.zones;
    const engine = this.engine;
    const r = engine.renderer;
    const pass = engine.pipeline?.scenePass;
    if (!pass?.renderTarget) return;
    const t0 = performance.now();
    for (const z of this.zones) z.size = z.kind === 'interior' ? Math.min(this.size, 128) : this.size;
    const cam = new THREE.PerspectiveCamera().copy(engine.camera, false);
    const scene = engine.scene;
    const csm = engine.world?.sky?.csm || null;
    const pu = engine.pipeline.u;

    // por tamaño: destino con los mismos adjuntos que el pase de escena (mismas variantes de shader), cubo de
    // salida y copia de uno a otro; cada tamaño con su generador de PMREM (el generador reserva por tamaño)
    const kits = new Map();
    const kitFor = (S) => {
      let k = kits.get(S);
      if (k) return k;
      const rt = pass.renderTarget.clone(); // cada textura del clon tiene su propia imagen (no toca las del pase)
      rt.setSize(S, S);
      const cube = new THREE.CubeRenderTarget(S, { type: THREE.HalfFloatType, generateMipmaps: false, depthBuffer: false });
      const blitMat = new THREE.MeshBasicNodeMaterial();
      blitMat.colorNode = texture(rt.textures[0]);
      blitMat.fog = false;
      blitMat.toneMapped = false;
      blitMat.depthTest = false;
      blitMat.depthWrite = false;
      k = { rt, cube, blitMat, blit: new THREE.QuadMesh(blitMat), pmrem: new THREE.PMREMGenerator(r) };
      kits.set(S, k);
      return k;
    };
    const cubeCam = new THREE.CubeCamera(cam.near, cam.far, null);
    cubeCam.coordinateSystem = r.coordinateSystem;
    cubeCam.updateCoordinateSystem();

    // estado a restaurar
    let saved = null;
    const debugWasVisible = this._debug?.visible;
    const pon = () => {
      saved = {
        rt: r.getRenderTarget(), face: r.getActiveCubeFace?.() ?? 0, mip: r.getActiveMipmapLevel?.() ?? 0,
        mrt: r.getMRT(), ctx: r.contextNode, autoClear: r.autoClear,
        ssr: pu.ssrStrength?.value, contact: pu.contactStrength?.value, hold: engine._holdRender, csmCam: csm?.camera,
        weights: U.slots.map((s) => s.w.value),
      };
      if (this._debug) this._debug.visible = false;
      engine._holdRender = true;
      // el SSR y las sombras de contacto leen los búferes de la pantalla: en una cara de cubo no pintan nada
      if (pu.ssrStrength) pu.ssrStrength.value = 0;
      if (pu.contactStrength) pu.contactStrength.value = 0;
      for (const s of U.slots) s.w.value = 0; // primera vuelta: las capturas ven el entorno de cielo
      if (csm) { csm.camera = cam; csm.updateFrustums(); } // sombras nuevas para la primera cara
    };
    const quita = () => {
      if (csm) { csm.camera = saved.csmCam || engine.camera; csm.updateFrustums(); }
      r.setRenderTarget(saved.rt, saved.face, saved.mip);
      r.setMRT(saved.mrt);
      r.contextNode = saved.ctx;
      r.autoClear = saved.autoClear;
      if (pu.ssrStrength) pu.ssrStrength.value = saved.ssr;
      if (pu.contactStrength) pu.contactStrength.value = saved.contact;
      U.slots.forEach((s, i) => { s.w.value = saved.weights[i]; });
      engine._holdRender = saved.hold;
      if (this._debug) this._debug.visible = debugWasVisible;
      saved = null;
    };
    // Las salas dan otra vuelta con la primera captura ya puesta: si no, el acero y los espejos de un bar salen en su propia
    // sonda reflejando cielo azul, y luego toda la sala lo repite.
    const vueltas = [...this.zones, ...this.zones.filter((z) => z.kind === 'interior')];
    const nodeFrame = r._nodes?.nodeFrame;
    let done = 0;
    try {
      pon();
      for (const z of vueltas) {
        const { rt, cube, blit, pmrem } = kitFor(z.size);
        if (done >= this.zones.length) { this._bind(this._slots[0], z); U.slots[0].w.value = 1; }
        cubeCam.position.copy(z.probe);
        cubeCam.updateMatrixWorld(true);
        for (let face = 0; face < 6; face++) {
          const fc = cubeCam.children[face];
          fc.matrixWorld.decompose(cam.position, cam.quaternion, cam.scale);
          cam.updateMatrixWorld(true);
          cam.projectionMatrix.copy(fc.projectionMatrix);
          cam.projectionMatrixInverse.copy(fc.projectionMatrixInverse);
          nodeFrame?.update?.(); // frame nuevo para los nodos: las sombras se renderizan una vez por frame y cámara
          r.setRenderTarget(rt);
          r.setMRT(pass.getMRT?.() ?? null);
          r.contextNode = pass.contextNode !== null && pass._getContextNode ? pass._getContextNode(r) : saved.ctx;
          r.autoClear = true;
          r.render(scene, cam);
          r.setMRT(null);
          r.contextNode = saved.ctx; // el renderer siempre tiene un contexto (nunca null)
          r.setRenderTarget(cube, face);
          blit.render(r);
          const espera = turno?.();
          if (espera) {
            quita();
            await espera;
            if (this.zones !== zonas) return;
            pon();
            if (done >= zonas.length) { this._bind(this._slots[0], z); U.slots[0].w.value = 1; }
          }
        }
        const previa = z.pmrem;
        z.pmrem = pmrem.fromCubemap(cube.texture);
        if (done >= this.zones.length) this._bind(this._slots[0], z);
        previa?.dispose();
        done++;
        onProgress?.(done / vueltas.length);
        if (!turno && done % 4 === 0) await new Promise((res) => setTimeout(res, 0)); // que la página respire
      }
    } finally {
      if (saved) quita();
      for (const k of kits.values()) { k.rt.dispose(); k.cube.dispose(); k.blitMat.dispose(); k.pmrem.dispose(); }
    }
    this.ready = true;
    for (const s of this._slots) { s.zone = null; s.want = null; s.u.w.value = 0; }
    this._assign(!turno); // con el menú delante, los reflejos entran fundidos
    console.info(`[engine] sondas de reflexión: ${this.zones.length} zonas, ${done} capturas (exterior ${this.size}², salas ${Math.min(this.size, 128)}²) en ${Math.round(performance.now() - t0)} ms`);
  }

  /** Elige las zonas de las 4 ranuras según la cámara y funde los cambios. */
  update(dt) {
    if (!this.active) return;
    const cam = this.engine.camera;
    cam.getWorldPosition(U.vmPos.value);
    if (!this.ready) return;
    const jumped = U.vmPos.value.distanceToSquared(this._lastPos) > 36; // reaparición o teletransporte
    this._lastPos.copy(U.vmPos.value);
    this._scoreT -= dt;
    if (jumped || this._scoreT <= 0) {
      this._scoreT = RESCORE;
      this._assign(jumped);
    }
    const k = dt > 0 ? dt / FADE_TIME : 1;
    for (const s of this._slots) {
      if (s.zone !== s.want) {
        s.u.w.value = Math.max(0, s.u.w.value - k);
        if (s.u.w.value <= 0) this._bind(s, s.want);
      } else if (s.zone) {
        s.u.w.value = Math.min(1, s.u.w.value + k);
      }
    }
  }

  _bind(slot, zone) {
    slot.zone = zone;
    if (!zone) { slot.u.w.value = 0; return; }
    const u = slot.u;
    u.bmin.value.copy(zone.box.min);
    u.bmax.value.copy(zone.box.max);
    u.pos.value.copy(zone.probe);
    u.tex.value = this._enRanura(slot, zone.pmrem.texture);
    u.maxLod.value = (zone.pmrem.texture.mipmaps?.length || 1) - 1;
  }

  /**
   * Copia la sonda a la textura propia de la ranura y devuelve esa. Si se cambiara la textura por otra, la gráfica tendría que volver
   * a enlazar todos los materiales del nivel a la vez, y eso era un tirón cada vez que se cruzaba de una zona a otra.
   */
  _enRanura(slot, src) {
    const r = this.engine.renderer, be = r.backend;
    if (!be.isWebGPUBackend || be.compatibilityMode || !src.isCompressedCubeTexture) return src; // WebGL2 no copia texturas comprimidas
    const niveles = src.mipmaps, clave = `${niveles[0].width}/${niveles.length}/${src.format}`;
    if (slot.fija?.clave !== clave) {
      slot.fija?.tex.dispose();
      const caras = Array.from({ length: 6 }, () => ({ ...niveles[0], mipmaps: niveles.map((m) => ({ width: m.width, height: m.height, data: new Uint8Array(Math.ceil(m.width / 4) * Math.ceil(m.height / 4) * 16) })) }));
      const t = new THREE.CompressedCubeTexture(caras, src.format, src.type);
      Object.assign(t, { name: 'ranura de reflejos', mapping: src.mapping, minFilter: src.minFilter, magFilter: src.magFilter, colorSpace: src.colorSpace, generateMipmaps: false, isPMREMTexture: src.isPMREMTexture });
      t.needsUpdate = true;
      r.initTexture(t);
      t.isRenderTargetTexture = true; // como las de comprimeCubo: mismo sentido de las caras
      t.mipmaps = caras[0].mipmaps;
      for (const k of caras) for (const m of k.mipmaps) m.data = null;
      slot.fija = { clave, tex: t };
    }
    const de = be.get(src).texture, a = be.get(slot.fija.tex).texture;
    if (!de || !a) return src;
    const enc = be.device.createCommandEncoder({ label: 'ranura de reflejos' });
    niveles.forEach((m, i) => enc.copyTextureToTexture({ texture: de, mipLevel: i }, { texture: a, mipLevel: i }, [Math.ceil(m.width / 4) * 4, Math.ceil(m.height / 4) * 4, 6]));
    be.device.queue.submit([enc.finish()]);
    return slot.fija.tex;
  }

  /** ¿Se ve la zona desde p? Rayo al punto de captura y, si lo tapan, al punto de la caja más cercano a la altura del ojo. */
  _visible(z, p) {
    const col = this.engine.collision;
    if (!col?.shootBVH) return true;
    if (col.lineOfSight(p, z.probe)) return true;
    z.box.clampPoint(p, _pt);
    _pt.lerp(z.probe, 0.35);
    return col.lineOfSight(p, _pt);
  }

  _assign(snap) {
    const p = U.vmPos.value;
    this.engine.camera.getWorldDirection(_fwd);
    for (const kind of ['interior', 'exterior']) {
      let near = [];
      for (const z of this.zones) {
        if (z.kind !== kind || !z.pmrem) continue;
        const d = z.box.distanceToPoint(p);
        if (d <= MAX_DIST[kind]) near.push({ z, d });
      }
      near.sort((a, b) => a.d - b.d);
      near = near.slice(0, CANDIDATES);
      const slots = this._slots.filter((s) => s.kind === kind);
      for (const n of near) {
        n.s = n.d;
        if (n.d > 0) {
          if (!this._visible(n.z, p)) n.s += HIDDEN[kind];
          _pt.copy(n.z.probe).sub(p);
          if (_pt.dot(_fwd) < 0) n.s += BEHIND;
        }
        if (slots.some((s) => (s.want ?? s.zone) === n.z)) n.s -= STICKY;
      }
      near.sort((a, b) => a.s - b.s);
      const want = near.slice(0, 2).map((n) => n.z);
      // las zonas que ya están en una ranura se quedan en ella; las nuevas ocupan las que quedan libres
      const keep = new Set();
      for (const s of slots) {
        const z = s.want ?? s.zone;
        if (z && want.includes(z)) { s.want = z; keep.add(z); } else s.want = null;
      }
      const fresh = want.filter((z) => !keep.has(z));
      for (const s of slots) if (!s.want && fresh.length) s.want = fresh.shift();
      if (snap) {
        for (const s of slots) { this._bind(s, s.want); s.u.w.value = s.want ? 1 : 0; }
      }
    }
  }

  /** Esferas espejo en cada punto de captura (depuración: ?probedebug=1). */
  showDebug(on = true) {
    if (!on) { this._debug?.removeFromParent(); this._debug = null; return; }
    if (this._debug || !this.zones.length) return;
    const g = new THREE.Group();
    g.name = 'probe-debug';
    const geo = new THREE.SphereGeometry(0.28, 32, 16);
    const mat = new THREE.MeshStandardNodeMaterial({ color: 0xffffff, metalness: 1, roughness: 0.02 });
    for (const z of this.zones) {
      const m = new THREE.Mesh(geo, mat);
      m.position.copy(z.probe);
      m.userData.noCollide = true;
      g.add(m);
    }
    this.engine.scene.add(g);
    this._debug = g;
  }

  info() {
    return {
      active: this.active, ready: this.ready, size: this.size, zones: this.zones.length,
      slots: this._slots.map((s) => `${s.zone?.id ?? '-'}:${s.u.w.value.toFixed(2)}`),
    };
  }

  dispose() {
    const { scene, vmScene } = this.engine;
    if (this.envNode && scene.environmentNode === this.envNode) scene.environmentNode = null;
    if (this.vmEnvNode && vmScene.environmentNode === this.vmEnvNode) vmScene.environmentNode = null;
    for (const z of this.zones) z.pmrem?.dispose();
    this.showDebug(false);
    this.zones = [];
    for (const s of this._slots) { s.zone = null; s.want = null; s.u.w.value = 0; s.fija?.tex.dispose(); s.fija = null; }
    this.active = this.local = false;
    this.grid = null;
    this.ready = false;
    this.envNode = this.vmEnvNode = this.skyNode = null;
  }
}
