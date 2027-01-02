// Sistema de efectos visuales de Battle de Barrio.
// - Se suscribe al bus: `impact` (impactos por superficie + decals), `hit` (impacto en carne, sin gore),
//   `weapon:fire` de bots (fogonazo, trazadora, luz), `explosion` (explosión completa).
// - API directa para el arma del jugador: muzzleWorld(), tracer(), ejectShell(), explosion()...
// Todo con pools fijos: cero asignaciones durante el combate.
import { Roturas } from './roturas.js';
import * as THREE from 'three/webgpu';
import { fxOnlyColor, protectGBuffer } from './fxMRT.js';
import { getFXTextures } from './FXTextures.js';
import { ParticleRenderer, particleTemplate, fxLighting } from './Particles.js';
import { BeamRenderer } from './Beams.js';
import { DecalSystem } from './Decals.js';
import { attribute, mix, smoothstep } from 'three/tsl';
import { ChunkSystem, rockGeometry, splinterGeometry, shardGeometry, shellGeometry } from './Debris.js';
import { LightPool } from './LightPool.js';

const rnd = (a, b) => a + Math.random() * (b - a);
const _v = new THREE.Vector3();
const _v2 = new THREE.Vector3();
const _u = new THREE.Vector3();
const _w = new THREE.Vector3();
const _n = new THREE.Vector3();
const _r = new THREE.Vector3();
const _q = new THREE.Quaternion();
const _down = new THREE.Vector3(0, -1, 0);
const _camPos = new THREE.Vector3();
const _sunDir = new THREE.Vector3();
const _sunO = new THREE.Vector3();

// Superficie → respuesta visual
const SURF = {
  concrete: { kind: 'masonry', dust: [0.6, 0.58, 0.55], tint: [0.8, 0.79, 0.76], chunk: [0.5, 0.49, 0.46] },
  plaster: { kind: 'masonry', dust: [0.84, 0.79, 0.7], tint: [1.0, 0.96, 0.9], chunk: [0.86, 0.82, 0.74] },
  brick: { kind: 'masonry', dust: [0.62, 0.4, 0.3], tint: [0.86, 0.58, 0.48], chunk: [0.55, 0.27, 0.19] },
  tile: { kind: 'masonry', dust: [0.78, 0.72, 0.66], tint: [0.95, 0.9, 0.86], chunk: [0.78, 0.42, 0.3] },
  asphalt: { kind: 'masonry', dust: [0.38, 0.37, 0.36], tint: [0.55, 0.55, 0.55], chunk: [0.17, 0.17, 0.17] },
  stone: { kind: 'masonry', dust: [0.66, 0.63, 0.58], tint: [0.85, 0.83, 0.8], chunk: [0.55, 0.53, 0.5] },
  cobble: { kind: 'masonry', dust: [0.62, 0.59, 0.55], tint: [0.82, 0.8, 0.77], chunk: [0.48, 0.46, 0.43] },
  gravel: { kind: 'dirt', dust: [0.55, 0.5, 0.43], tint: [1, 1, 1], chunk: [0.46, 0.43, 0.38] },
  metal: { kind: 'metal', dust: [0.5, 0.5, 0.5], tint: [1, 1, 1], chunk: [0.4, 0.4, 0.42] },
  wood: { kind: 'wood', dust: [0.58, 0.45, 0.31], tint: [1, 1, 1], chunk: [0.62, 0.45, 0.28] },
  glass: { kind: 'glass', dust: [0.85, 0.88, 0.9], tint: [1, 1, 1], chunk: [0.75, 0.85, 0.9] },
  dirt: { kind: 'dirt', dust: [0.45, 0.36, 0.26], tint: [1, 1, 1], chunk: [0.3, 0.22, 0.15] },
  grass: { kind: 'dirt', dust: [0.4, 0.38, 0.25], tint: [1, 1, 1], chunk: [0.25, 0.22, 0.13] },
  water: { kind: 'water', dust: [0.85, 0.9, 0.95], tint: [1, 1, 1], chunk: [1, 1, 1] },
  fabric: { kind: 'fabric', dust: [0.62, 0.6, 0.56], tint: [1, 1, 1], chunk: [0.5, 0.5, 0.5] },
  plastic: { kind: 'fabric', dust: [0.7, 0.7, 0.7], tint: [1, 1, 1], chunk: [0.6, 0.6, 0.6] },
  // Barri de Jaén: caucho continuo, grava volcánica y chapa grande (contenedores): como la tela, la tierra y el metal
  caucho: { kind: 'fabric', dust: [0.3, 0.32, 0.36], tint: [1, 1, 1], chunk: [0.16, 0.2, 0.3] },
  picon: { kind: 'dirt', dust: [0.34, 0.24, 0.21], tint: [1, 1, 1], chunk: [0.2, 0.12, 0.1] },
  chapa: { kind: 'metal', dust: [0.5, 0.5, 0.5], tint: [1, 1, 1], chunk: [0.4, 0.4, 0.42] },
};

// Trazadoras: hilo fino (2-3 cm, como mucho ~3 px en pantalla) y aditivo (el bloom pone el halo), con
// una raya corta que recorre la trayectoria a velocidad de bala; vive lo que tarda en llegar (≈0,05-0,1 s).
export const TRACER_PRESETS = {
  standard: { speed: 560, length: 2.6, width: 0.022, r: 5.2, g: 3.1, b: 1.4, intensity: 1.0, minPx: 1.25 },
  pellet: { speed: 460, length: 1.6, width: 0.014, r: 4.2, g: 2.7, b: 1.3, intensity: 0.7, minPx: 1.0 },
  sniper: { speed: 820, length: 4.0, width: 0.028, r: 7.0, g: 4.5, b: 2.1, intensity: 1.25, minPx: 1.6 },
  bot: { speed: 500, length: 2.4, width: 0.022, r: 4.8, g: 2.7, b: 1.15, intensity: 0.9, minPx: 1.2 },
};

const SHELL_TYPES = {
  rifle: { len: 0.045, dia: 0.0098, geo: 'brass' },
  pistol: { len: 0.023, dia: 0.0118, geo: 'pistol' },
  shotgun: { len: 0.068, dia: 0.0205, geo: 'shotgun' },
  sniper: { len: 0.07, dia: 0.0135, geo: 'brass' },
};

/** Una luz el doble de fuerte se nota 1,4 veces más lejos. */
const alcance = () => Math.sqrt(fxLighting.destello);

const BLANCA = 2.1; // el agua deshecha devuelve casi toda la luz, y a contraluz más: a 1 salía gris contra el mar

export class FXSystem {
  /**
   * @param {object} o
   * @param {object} o.engine  Engine (scene, vmScene, camera, collision, preset, pipeline)
   * @param {object} o.bus
   * @param {object} [o.player] para el temblor de cámara de las explosiones
   */
  constructor({ engine, bus, player = null }) {
    this.engine = engine;
    this.bus = bus;
    this.player = player;
    this.priority = 60;
    const preset = engine.preset || {};
    this.quality = preset.particles ?? 1;
    this.roturas = bus?.on ? new Roturas(this, bus) : null;
    this.textures = getFXTextures();

    const scene = engine.scene;
    // Los efectos transparentes no deben pisar normal/velocidad del pase del mundo (AO/TRAA)
    this._gbufPass = protectGBuffer(engine);
    this.add = new ParticleRenderer({ capacity: 1600, additive: true, textures: this.textures, name: 'fxAdd', renderOrder: 11 });
    this.alpha = new ParticleRenderer({ capacity: 1400, additive: false, textures: this.textures, sort: true, name: 'fxAlpha', renderOrder: 10 });
    this.beams = new BeamRenderer({ capacity: 128 });
    this.decals = new DecalSystem({ textures: this.textures, capacity: preset.decals ?? 160, lifetime: 60 });
    scene.add(this.alpha.mesh, this.add.mesh, this.beams.mesh, this.decals.mesh);

    // Trozos
    const rockMat = new THREE.MeshStandardNodeMaterial({ roughness: 0.92, metalness: 0 });
    const woodMat = new THREE.MeshStandardNodeMaterial({ roughness: 0.8, metalness: 0 });
    const glassMat = fxOnlyColor(new THREE.MeshStandardNodeMaterial({ roughness: 0.04, metalness: 0.1, transparent: true, opacity: 0.75, depthWrite: false }));
    this.rocks = new ChunkSystem({ geometry: rockGeometry(), material: rockMat, capacity: 200, name: 'fxRocks', castShadow: false });
    this.splinters = new ChunkSystem({ geometry: splinterGeometry(), material: woodMat, capacity: 96, name: 'fxSplinters' });
    this.shards = new ChunkSystem({ geometry: shardGeometry(), material: glassMat, capacity: 96, name: 'fxShards' });
    scene.add(this.rocks.mesh, this.splinters.mesh, this.shards.mesh);

    // Casquillos: en el mundo (persisten unos segundos) y en el viewmodel (primer tramo del vuelo)
    const brassMat = new THREE.MeshStandardNodeMaterial({ roughness: 0.32, metalness: 0.9, vertexColors: true });
    const sgMat = new THREE.MeshStandardNodeMaterial({ roughness: 0.42, metalness: 0, vertexColors: true });
    // cartucho de escopeta: culote de latón y tubo de plástico en la misma malla; el verde del color por vértice los distingue
    const laton = smoothstep(0.08, 0.1, attribute('color', 'vec3').y);
    sgMat.metalnessNode = laton;
    sgMat.roughnessNode = mix(0.45, 0.32, laton);
    this.shellGeos = { brass: shellGeometry('rifle'), pistol: shellGeometry('pistol'), shotgun: shellGeometry('shotgun') };
    this.worldShells = {
      brass: new ChunkSystem({ geometry: this.shellGeos.brass, material: brassMat, capacity: 64, name: 'shellsW', gravity: 9.81 }),
      pistol: new ChunkSystem({ geometry: this.shellGeos.pistol, material: brassMat, capacity: 48, name: 'shellsWp', gravity: 9.81 }),
      shotgun: new ChunkSystem({ geometry: this.shellGeos.shotgun, material: sgMat, capacity: 24, name: 'shellsWs', gravity: 9.81 }),
    };
    this.vmShells = {
      brass: new ChunkSystem({ geometry: this.shellGeos.brass, material: brassMat, capacity: 16, name: 'shellsVM', gravity: 9.81 }),
      pistol: new ChunkSystem({ geometry: this.shellGeos.pistol, material: brassMat, capacity: 12, name: 'shellsVMp', gravity: 9.81 }),
      shotgun: new ChunkSystem({ geometry: this.shellGeos.shotgun, material: sgMat, capacity: 8, name: 'shellsVMs', gravity: 9.81 }),
    };
    for (const k in this.worldShells) {
      scene.add(this.worldShells[k].mesh);
      this.worldShells[k].onBounce = (x, y, z, sp) => this._shellBounce(x, y, z, sp, k);
    }
    for (const k in this.vmShells) {
      engine.vmScene.add(this.vmShells[k].mesh);
      this.vmShells[k].mesh.receiveShadow = false;
    }

    // Luces (existen siempre)
    const nLights = { low: 2, medium: 3, high: 4, ultra: 5 }[engine.settings?.quality] ?? 4;
    this.lights = new LightPool(scene, nLights, { distance: 10, name: 'fxLight' });

    // Emisiones programadas (explosiones, humo de cañón)
    this._sched = [];
    for (let i = 0; i < 256; i++) this._sched.push({ t: -1, add: false, tpl: particleTemplate() });
    this.T = particleTemplate();

    this._flash = 0;
    this._lightSyncT = 0;
    this._barrelHeat = 0;
    this._botTracerCount = new WeakMap();
    this._offs = [];
    if (bus) {
      this._offs.push(bus.on('engine:quality', () => { this._gbufPass = protectGBuffer(this.engine); }));
      this._offs.push(bus.on('impact', (e) => this.onImpact(e)));
      this._offs.push(bus.on('hit', (e) => this.onHit(e)));
      this._offs.push(bus.on('weapon:fire', (e) => this.onWeaponFire(e)));
      this._offs.push(bus.on('explosion', (e) => this.explosion(e.position, e)));
      // agua (mapas con mar): chapoteo al andar, al saltar dentro y de lo que cae en ella
      this._offs.push(bus.on('footstep', (e) => { if (e?.surface === 'water') this._chapoteo(e); }));
      this._offs.push(bus.on('land', (e) => { if (this.mar?.moja(e.position.x, e.position.y, e.position.z)) this.salpica(e.position, Math.min(2.6, e.impactSpeed * 0.32)); }));
      this._offs.push(bus.on('agua', (e) => this.salpica(e.position, e.fuerza)));
    }
    this.syncLighting();
  }

  get mar() { return this.engine.collision?.agua ?? null; }

  // ------------------------------------------------------------------ utilidades
  _t() {
    const T = this.T;
    T.x = T.y = T.z = T.vx = T.vy = T.vz = 0;
    T.life = 1; T.size0 = 0.1; T.size1 = 0.2; T.sizePow = 1;
    T.r = T.g = T.b = 1; T.r1 = T.g1 = T.b1 = -1; T.alpha = 1; T.fadeIn = 0.05; T.fadePow = 1;
    T.mode = 0; T.frame = (Math.random() * 4) | 0; T.rot = Math.random() * 6.283; T.rotVel = 0;
    T.gravity = 0; T.drag = 0; T.stretch = 0; T.axisLen = 0; T.ero0 = 0; T.ero1 = 0; T.eroPow = 1;
    T.floorY = -1e9; T.bounce = 0.3;
    return T;
  }

  _count(n) {
    const k = n * this.quality;
    const f = Math.floor(k);
    return f + (Math.random() < k - f ? 1 : 0);
  }

  /** Humo y polvo: lo que tapa la vista es igual en todas las calidades, para que nadie vea más por tener menos gráfica. */
  _humo(n) { return Math.floor(n) + (Math.random() < n % 1 ? 1 : 0); }

  /** Base ortonormal alrededor de una dirección: devuelve _u y _w perpendiculares a d. */
  _basis(d) {
    if (Math.abs(d.y) < 0.95) _u.set(0, 1, 0).cross(d).normalize();
    else _u.set(1, 0, 0).cross(d).normalize();
    _w.copy(d).cross(_u).normalize();
  }

  /** Dirección aleatoria en un cono de semiángulo `cone` (rad) alrededor de d → out. */
  _cone(d, cone, out) {
    this._basis(d);
    const a = Math.random() * Math.PI * 2;
    const r = Math.tan(cone) * Math.sqrt(Math.random());
    return out.copy(d).addScaledVector(_u, Math.cos(a) * r).addScaledVector(_w, Math.sin(a) * r).normalize();
  }

  _floorBelow(p, maxDist = 6) {
    const col = this.engine.collision;
    if (!col?.raycast) return p.y - 1.2;
    _v2.set(p.x, p.y + 0.05, p.z);
    const hit = col.raycast(_v2, _down, maxDist, { solid: true });
    return hit ? hit.point.y : p.y - maxDist;
  }

  _schedule(delay, additive) {
    for (let i = 0; i < this._sched.length; i++) {
      const s = this._sched[i];
      if (s.t < 0) {
        s.t = delay;
        s.add = additive;
        Object.assign(s.tpl, this.T);
        return s.tpl;
      }
    }
    return null;
  }

  /**
   * ¿Le da el sol a este punto? (un rayo hacia el sol; 1 = al sol, 0 = a la sombra).
   * Sirve para que el polvo de un impacto en una pared en sombra no salga iluminado como si
   * estuviera al sol (se leía como "piedras grises flotando").
   */
  _sunVis(point, normal) {
    const sun = this.engine.world?.sun;
    const col = this.engine.collision;
    if (!sun || !col?.raycast) return 1;
    _sunDir.copy(sun.position);
    if (sun.target) _sunDir.sub(sun.target.position);
    if (_sunDir.lengthSq() < 1e-6) return 1;
    _sunDir.normalize();
    if (normal && normal.x * _sunDir.x + normal.y * _sunDir.y + normal.z * _sunDir.z < -0.05) return 0; // cara de espaldas al sol
    _sunO.copy(point);
    if (normal) _sunO.addScaledVector(normal, 0.06);
    const hit = col.raycast(_sunO, _sunDir, 90);
    return hit ? 0 : 1;
  }

  /** Lee el sol del mundo para iluminar el humo de forma coherente. */
  syncLighting() {
    if (fxLighting.humo) { // de noche no manda el sol, sino lo que diga el mapa
      fxLighting.shadow.value.copy(fxLighting.humo).multiplyScalar(0.8);
      fxLighting.lit.value.copy(fxLighting.humo).multiplyScalar(1.4);
      return;
    }
    const w = this.engine.world;
    const sun = w?.sun;
    const env = this.engine.scene?.environmentIntensity ?? 1;
    const amb = 0.32 + 0.25 * Math.min(2, env);
    fxLighting.shadow.value.setRGB(0.62 * amb + 0.08, 0.7 * amb + 0.08, 0.84 * amb + 0.08);
    if (sun) {
      const k = Math.min(1.6, sun.intensity * 0.2);
      fxLighting.lit.value.setRGB(
        fxLighting.shadow.value.r + sun.color.r * k,
        fxLighting.shadow.value.g + sun.color.g * k,
        fxLighting.shadow.value.b + sun.color.b * k,
      );
    }
  }

  // ------------------------------------------------------------------ eventos del bus
  onImpact(e) {
    if (!e || !e.point) return;
    const heavy = e.weaponId === 'halcon_sr';
    const pellet = e.weaponId === 'trueno_sg';
    // Impactos en personajes: solo bocanada oscura, nunca decal (se quedaría flotando al moverse)
    if (e.entity || e.surface === 'flesh') { this.fleshHit(e.point, e.dir || null, false, pellet ? 0.7 : 1); return; }
    // Decal solo sobre geometría que se ve: los proxies de colisión (sin objeto) o las mallas de
    // colisión que no están en la escena no coinciden con lo visible → agujeros en el aire.
    const o = e.object;
    // (userData.decals: true/false en el objeto de colisión fuerza el comportamiento)
    const decal = o === undefined || !!(o && (o.userData?.decals ?? (o.visible !== false && !!o.parent)));
    this.impact(e.point, e.normal || _n.set(0, 1, 0), e.surface || 'concrete', e.dir || null, heavy ? 1.8 : pellet ? 0.45 : 1, decal);
  }

  onHit(e) {
    if (!e || !e.point || e.explosive) return;
    this.fleshHit(e.point, e.dir, e.headshot, e.weaponId === 'trueno_sg' ? 0.7 : 1);
  }

  onWeaponFire(e) {
    if (!e || e.isPlayer || !e.origin || !e.dir) return;
    // Fogonazo y trazadora de bots / otros tiradores
    const cam = this.engine.camera;
    cam.getWorldPosition(_camPos);
    const dist = _camPos.distanceTo(e.origin);
    if (dist > 220) return;
    const wid = e.weaponId || 'toro_ar';
    const preset = wid === 'trueno_sg' ? 'shotgun' : wid === 'halcon_sr' ? 'sniper' : wid === 'bravo_pistol' ? 'pistol' : wid === 'chispa_smg' ? 'smg' : 'rifle';
    this.muzzleWorld(e.origin, e.dir, preset, dist < 45);
    // Trazadora ~1 de cada 3 disparos por tirador (escopeta 1/2, francotirador siempre)
    let c = this._botTracerCount.get(e.shooter || this) || 0;
    c++;
    this._botTracerCount.set(e.shooter || this, c);
    const every = wid === 'halcon_sr' ? 1 : wid === 'trueno_sg' ? 2 : 3;
    if (c % every === 0) {
      let end = e.hitPoint;
      if (!end) {
        const col = this.engine.collision;
        const hit = col?.raycast ? col.raycast(e.origin, e.dir, 300) : null;
        end = hit ? hit.point : _v.copy(e.origin).addScaledVector(e.dir, 300);
      }
      _v.copy(end);
      // si la bala viene hacia nosotros, la raya se corta ~2,5 m antes de la cámara
      const dEnd = _v.distanceTo(_camPos);
      if (dEnd < 2.5) _v.addScaledVector(e.dir, -(2.5 - dEnd));
      _v2.copy(e.origin).addScaledVector(e.dir, 0.6);
      if (_v.distanceTo(_v2) > 1.5) this.tracer(_v2, _v, wid === 'halcon_sr' ? 'sniper' : 'bot');
    }
  }

  // ------------------------------------------------------------------ fogonazos y trazadoras
  /** Fogonazo en el mundo (bots): estrella + llama lateral + humo + luz. */
  muzzleWorld(origin, dir, preset = 'rifle', withLight = true) {
    const big = preset === 'shotgun' || preset === 'sniper' ? 1.6 : preset === 'pistol' || preset === 'smg' ? 0.8 : 1;
    const T = this._t();
    T.x = origin.x + dir.x * 0.05; T.y = origin.y + dir.y * 0.05; T.z = origin.z + dir.z * 0.05;
    T.mode = 2; T.frame = Math.random() < 0.5 ? 0 : 1; T.life = 0.055; T.size0 = 0.32 * big; T.size1 = 0.4 * big;
    T.r = 1.4; T.g = 1.2; T.b = 1.0; T.alpha = 1; T.fadeIn = 0; T.fadePow = 1.5;
    this.add.emit(T);
    T.mode = 3; T.frame = Math.random() < 0.5 ? 2 : 3; T.size0 = 0.16 * big; T.size1 = 0.2 * big; T.axisLen = 0.55 * big;
    T.ax = dir.x; T.ay = dir.y; T.az = dir.z; T.r = 1.2; T.g = 1.1; T.b = 1.0;
    this.add.emit(T);
    // halo
    const G = this._t();
    G.x = origin.x; G.y = origin.y; G.z = origin.z; G.mode = 0; G.life = 0.06; G.size0 = 0.7 * big; G.size1 = 0.8 * big;
    G.r = 3.5; G.g = 2.0; G.b = 0.8; G.alpha = 0.8; G.fadeIn = 0; G.fadePow = 2;
    this.add.emit(G);
    // humo
    this.smokePuff(origin, dir, 0.6 * big, 0.25);
    if (withLight) this.lights.flash(origin.x, origin.y, origin.z, 1, 0.62, 0.3, 14 * big * fxLighting.destello, 0.06, 7 * alcance());
  }

  /** Luz + humo del arma del jugador (el fogonazo visible lo hace el viewmodel). */
  playerMuzzle(worldPos, dir, preset = 'rifle', smokeMul = 0.6) {
    const big = preset === 'shotgun' || preset === 'sniper' ? 1.7 : preset === 'pistol' || preset === 'smg' ? 0.85 : 1;
    this.lights.flash(worldPos.x + dir.x * 0.3, worldPos.y + dir.y * 0.3, worldPos.z + dir.z * 0.3, 1, 0.6, 0.28, 22 * big * fxLighting.destello, 0.055, 8 * alcance());
    if (smokeMul > 0) this.smokePuff(worldPos, dir, smokeMul, 0.16);
    this._barrelHeat = Math.min(3, this._barrelHeat + 0.12 * big);
    this._heatPos = this._heatPos || new THREE.Vector3();
    this._heatPos.copy(worldPos);
  }

  /** Humo tenue de boca de cañón. */
  smokePuff(pos, dir, mul = 1, alpha = 0.2) {
    const n = this._humo(2);
    for (let i = 0; i < n; i++) {
      const T = this._t();
      const sp = rnd(0.4, 1.4) * mul;
      T.x = pos.x + dir.x * rnd(0.02, 0.12); T.y = pos.y + dir.y * rnd(0.02, 0.12); T.z = pos.z + dir.z * rnd(0.02, 0.12);
      T.vx = dir.x * sp + rnd(-0.15, 0.15); T.vy = dir.y * sp + rnd(0.15, 0.45); T.vz = dir.z * sp + rnd(-0.15, 0.15);
      T.drag = 2.5; T.life = rnd(0.6, 1.1); T.size0 = 0.04 * mul; T.size1 = rnd(0.25, 0.4) * mul; T.sizePow = 2;
      T.r = T.g = T.b = 0.78; T.alpha = alpha; T.fadeIn = 0.1; T.fadePow = 1.2;
      T.ero0 = 0.05; T.ero1 = 0.7; T.rotVel = rnd(-1, 1);
      this.alpha.emit(T);
    }
  }

  tracer(from, to, preset = 'standard') {
    const p = TRACER_PRESETS[preset] || TRACER_PRESETS.standard;
    this.beams.spawn(from, to, p);
    if (preset === 'sniper') {
      // estela de vapor que se queda un instante
      this.beams.spawn(from, to, { style: 1, life: 0.9, width: 0.012, intensity: 0.22, r: 1.6, g: 1.6, b: 1.7, minPx: 1.2 });
    }
  }

  // ------------------------------------------------------------------ impactos
  impact(point, normal, surface = 'concrete', dir = null, power = 1, decal = true) {
    if (surface === 'flesh') { this.fleshHit(point, dir, false, power); return; }
    const s = SURF[surface] || SURF.concrete;
    const nx = normal.x, ny = normal.y, nz = normal.z;
    _n.set(nx, ny, nz);
    const graze = dir ? -dir.dot(_n) : 1; // 1 = perpendicular
    const floorY = ny > 0.7 ? point.y : this._floorBelow(point, 4);
    const dust = s.dust;
    const pw = power;

    // fogonazo de impacto (muy breve)
    if (s.kind !== 'water') {
      const G = this._t();
      G.x = point.x + nx * 0.03; G.y = point.y + ny * 0.03; G.z = point.z + nz * 0.03;
      G.mode = 0; G.life = 0.05; G.size0 = 0.12 * pw; G.size1 = 0.18 * pw; G.fadeIn = 0; G.fadePow = 2;
      if (s.kind === 'metal') { G.r = 7; G.g = 4.8; G.b = 2.4; G.size0 *= 2; G.size1 *= 2.2; }
      else { G.r = 2.2; G.g = 1.8; G.b = 1.3; G.alpha = 0.6; }
      this.add.emit(G);
    }

    switch (s.kind) {
      case 'metal': this._sparks(point, _n, dir, pw); break;
      case 'water': this._splash(point, pw); return;
      default: break;
    }

    // Polvo: chorro rápido (sale con fuerza por la normal, se abre y se desvanece en 0,4-0,8 s) + un
    // velo muy tenue que tarda algo más en irse. En sombra, el polvo se tiñe con la luz ambiente.
    const shade = s.kind === 'metal' ? 1 : 0.45 + 0.55 * this._sunVis(point, _n);
    const dr = dust[0] * shade, dg = dust[1] * shade, db = dust[2] * shade;
    const nSpurt = this._humo(s.kind === 'metal' ? 1 : 4 * Math.min(1.6, pw));
    for (let i = 0; i < nSpurt; i++) {
      this._cone(_n, 0.34, _r);
      const sp = rnd(1.6, 5.5) * (s.kind === 'dirt' ? 1.3 : 1);
      const T = this._t();
      T.x = point.x + nx * 0.03; T.y = point.y + ny * 0.03; T.z = point.z + nz * 0.03;
      T.vx = _r.x * sp; T.vy = _r.y * sp + 0.15; T.vz = _r.z * sp;
      T.drag = 6.5; T.gravity = -0.1; T.life = rnd(0.4, 0.8) * (0.85 + 0.15 * pw);
      T.size0 = 0.05 * pw; T.size1 = rnd(0.3, 0.52) * Math.sqrt(pw); T.sizePow = 2.0;
      T.r = dr; T.g = dg; T.b = db; T.alpha = s.kind === 'metal' ? 0.18 : 0.34; T.fadeIn = 0.02; T.fadePow = 1.7;
      T.ero0 = 0.18; T.ero1 = 0.9; T.eroPow = 0.7; T.rotVel = rnd(-2.5, 2.5); T.rot = rnd(0, 6.28); T.frame = (Math.random() * 4) | 0;
      this.alpha.emit(T);
    }
    if (s.kind !== 'metal' && Math.random() < 0.7) {
      const T = this._t();
      T.x = point.x + nx * 0.12; T.y = point.y + ny * 0.12; T.z = point.z + nz * 0.12;
      T.vx = nx * 0.3 + rnd(-0.08, 0.08); T.vy = ny * 0.3 + rnd(0.04, 0.16); T.vz = nz * 0.3 + rnd(-0.08, 0.08);
      T.drag = 1.6; T.life = rnd(1.1, 1.8); T.size0 = 0.18 * pw; T.size1 = rnd(0.8, 1.15) * Math.sqrt(pw); T.sizePow = 1.4;
      T.r = dr; T.g = dg; T.b = db; T.alpha = 0.1; T.fadeIn = 0.18; T.fadePow = 1.3;
      T.ero0 = 0.12; T.ero1 = 0.8; T.rotVel = rnd(-0.4, 0.4); T.rot = rnd(0, 6.28); T.frame = (Math.random() * 4) | 0;
      this.alpha.emit(T);
    }

    // Granos finos (estelas oscuras rápidas)
    const nGrain = this._count(s.kind === 'metal' ? 0 : s.kind === 'glass' ? 6 : 5 * pw);
    for (let i = 0; i < nGrain; i++) {
      this._cone(_n, 0.7, _r);
      const sp = rnd(3, 8);
      const T = this._t();
      T.x = point.x + nx * 0.02; T.y = point.y + ny * 0.02; T.z = point.z + nz * 0.02;
      T.vx = _r.x * sp; T.vy = _r.y * sp + 1; T.vz = _r.z * sp;
      T.gravity = 9.8; T.drag = 0.8; T.life = rnd(0.3, 0.6); T.size0 = T.size1 = rnd(0.008, 0.016);
      T.mode = 2; T.stretch = 0.035;
      const c = s.kind === 'glass' ? 0.95 : 0.55;
      T.r = s.chunk[0] * c * 1.4; T.g = s.chunk[1] * c * 1.4; T.b = s.chunk[2] * c * 1.4; T.alpha = 0.9; T.fadeIn = 0; T.fadePow = 0.5;
      T.floorY = floorY; T.bounce = 0.2;
      this.alpha.emit(T);
    }

    // Trozos físicos
    const ch = s.chunk;
    if (s.kind === 'masonry' || s.kind === 'dirt') {
      const nc = this._count((s.kind === 'dirt' ? 2 : 3) * pw);
      for (let i = 0; i < nc; i++) {
        this._cone(_n, 0.8, _r);
        const sp = rnd(1.5, 4.5);
        const sc = rnd(0.008, 0.022) * Math.sqrt(pw);
        const shade = rnd(0.75, 1.15);
        this.rocks.spawn(point.x + nx * 0.02, point.y + ny * 0.02, point.z + nz * 0.02,
          _r.x * sp, _r.y * sp + rnd(0.5, 2), _r.z * sp, sc, sc, sc, rnd(2.5, 5), floorY,
          ch[0] * shade, ch[1] * shade, ch[2] * shade, 22, 0.3, 0.3);
      }
    } else if (s.kind === 'wood') {
      const nc = this._count(4 * pw);
      for (let i = 0; i < nc; i++) {
        this._cone(_n, 0.7, _r);
        const sp = rnd(2, 5);
        const len = rnd(0.02, 0.05);
        const shade = rnd(0.8, 1.2);
        this.splinters.spawn(point.x + nx * 0.02, point.y + ny * 0.02, point.z + nz * 0.02,
          _r.x * sp, _r.y * sp + 1, _r.z * sp, len, len * 0.6, len * 0.6, rnd(2.5, 4.5), floorY,
          ch[0] * shade, ch[1] * shade, ch[2] * shade, 30, 0.25, 0.4);
      }
    } else if (s.kind === 'glass') {
      const nc = this._count(7 * pw);
      for (let i = 0; i < nc; i++) {
        _r.copy(_n).multiplyScalar(-rnd(0.2, 1)).add(_v.set(rnd(-1, 1), rnd(-0.6, 0.6), rnd(-1, 1)).multiplyScalar(0.8));
        const sp = rnd(1, 3.5);
        const sc = rnd(0.015, 0.045);
        this.shards.spawn(point.x, point.y, point.z, _r.x * sp, _r.y * sp, _r.z * sp, sc, sc, sc, rnd(2.5, 4), floorY,
          0.85, 0.92, 1.0, 26, 0.2, 0.3);
      }
      // destellos
      for (let i = 0; i < this._count(5); i++) {
        this._cone(_n, 1.0, _r);
        const T = this._t();
        const sp = rnd(1, 4);
        T.x = point.x; T.y = point.y; T.z = point.z; T.vx = _r.x * sp; T.vy = _r.y * sp; T.vz = _r.z * sp;
        T.gravity = 9.8; T.mode = 0; T.life = rnd(0.2, 0.5); T.size0 = T.size1 = rnd(0.02, 0.04);
        T.r = 4; T.g = 4.2; T.b = 4.6; T.alpha = 0.9; T.fadeIn = 0; T.fadePow = 1;
        this.add.emit(T);
      }
    }

    // Decal
    if (decal && surface !== 'water' && pw > 0.3) {
      let kind;
      let size;
      let rot = Math.random() * 6.283;
      let stretch = 1;
      const tint = s.tint;
      switch (s.kind) {
        case 'metal':
          if (graze < 0.35) { kind = 'dent'; size = rnd(0.07, 0.11); stretch = 1.6; if (dir) rot = Math.atan2(dir.y, dir.x); }
          else { kind = Math.random() < 0.5 ? 'metal0' : 'metal1'; size = rnd(0.055, 0.075); }
          break;
        case 'wood': kind = Math.random() < 0.5 ? 'wood0' : 'wood1'; size = rnd(0.08, 0.12); rot = rnd(-0.25, 0.25) + (Math.random() < 0.5 ? 0 : Math.PI); break;
        case 'glass': kind = Math.random() < 0.5 ? 'glass0' : 'glass1'; size = rnd(0.2, 0.32); break;
        case 'dirt': kind = 'dirt'; size = rnd(0.1, 0.16); break;
        case 'fabric': kind = 'fabric'; size = rnd(0.05, 0.07); break;
        default: kind = 'concrete' + ((Math.random() * 3) | 0); size = rnd(0.1, 0.15); break;
      }
      size *= pw > 1.2 ? 1.35 : pw < 0.6 ? 0.75 : 1;
      this.decals.add(point, _n, kind, size, tint[0], tint[1], tint[2], 1, rot, stretch);
    }
  }

  _sparks(point, n, dir, pw) {
    const ns = this._count(14 * pw);
    if (dir) _v.copy(dir).reflect(n); else _v.copy(n);
    _v.lerp(n, 0.35).normalize();
    const floorY = n.y > 0.7 ? point.y : this._floorBelow(point, 4);
    for (let i = 0; i < ns; i++) {
      this._cone(_v, 0.65, _r);
      const sp = rnd(3, 11);
      const T = this._t();
      T.x = point.x + n.x * 0.01; T.y = point.y + n.y * 0.01; T.z = point.z + n.z * 0.01;
      T.vx = _r.x * sp; T.vy = _r.y * sp; T.vz = _r.z * sp;
      T.gravity = 9.8; T.drag = 1.6; T.life = rnd(0.15, 0.5); T.size0 = rnd(0.008, 0.014); T.size1 = T.size0 * 0.6;
      T.mode = 1; T.stretch = 0.028; T.r = 9; T.g = 5.2; T.b = 1.6; T.r1 = 3.0; T.g1 = 0.7; T.b1 = 0.12;
      T.alpha = 1; T.fadeIn = 0; T.fadePow = 0.6; T.floorY = floorY; T.bounce = 0.35;
      this.add.emit(T);
    }
  }

  /** Bala en el agua: un surtidor fino que sube a plomo, se deshace y cae, y el anillo que deja. */
  _splash(point, pw) {
    const k = Math.sqrt(pw), y = point.y;
    this.mar?.onda(point.x, point.z, 0.55 * k);
    const nc = this._humo(9);
    for (let i = 0; i < nc; i++) { // la columna: cuanto más arriba llega, más fina
      const T = this._t(), f = (i + 0.6) / nc;
      T.x = point.x + rnd(-0.02, 0.02); T.y = y + 0.03; T.z = point.z + rnd(-0.02, 0.02);
      T.vx = rnd(-0.16, 0.16); T.vy = (0.9 + 4.6 * f) * k * rnd(0.85, 1.12); T.vz = rnd(-0.16, 0.16);
      T.gravity = 9.8; T.drag = 0.7; T.life = rnd(0.34, 0.5) * (0.6 + 0.6 * f) * Math.sqrt(k); T.size0 = 0.12 * k * (1.25 - 0.6 * f); T.size1 = rnd(0.24, 0.36) * k; T.sizePow = 0.9;
      T.r = T.g = BLANCA; T.b = BLANCA * 1.03; T.alpha = 1; T.fadeIn = 0; T.fadePow = 1; T.ero1 = 0.7; T.rotVel = rnd(-2, 2);
      this.alpha.emit(T);
    }
    for (let i = this._humo(6); i > 0; i--) { // y los hilos de agua que la envuelven
      const T = this._t();
      T.x = point.x; T.y = y + 0.02; T.z = point.z; T.vx = rnd(-0.3, 0.3); T.vy = rnd(2.4, 5.4) * k; T.vz = rnd(-0.3, 0.3);
      T.gravity = 9.8; T.drag = 0.6; T.life = 0.1 + T.vy * 0.11; T.size0 = 0.035 * k; T.size1 = 0.012; T.mode = 2; T.stretch = 0.055;
      T.r = T.g = BLANCA; T.b = BLANCA * 1.03; T.alpha = 0.95; T.fadeIn = 0; T.fadePow = 0.7; T.floorY = y - 0.02; T.bounce = 0;
      this.alpha.emit(T);
    }
    this._gotas(point.x, y, point.z, 12 * pw, 0.25, 1.15, 2 * k, 5.6 * k, 0.014);
    this._flor(point.x, y, point.z, 0.36 * k, 0.8);
  }

  /** Gotas que saltan de un punto de la lámina: n, rapidez hacia fuera (v0…v1) y hacia arriba (s0…s1), tamaño en metros. */
  _gotas(x, y, z, n, v0, v1, s0, s1, g, hx = 0, hz = 0) {
    for (let i = this._count(n); i > 0; i--) {
      const T = this._t(), a = Math.random() * 6.283, r = rnd(v0, v1);
      T.x = x + Math.cos(a) * 0.03; T.y = y + 0.02; T.z = z + Math.sin(a) * 0.03;
      T.vx = Math.cos(a) * r + hx; T.vy = rnd(s0, s1); T.vz = Math.sin(a) * r + hz;
      T.gravity = 9.8; T.drag = 0.5; T.life = Math.min(1.3, 0.12 + T.vy * 0.21); T.size0 = T.size1 = g * rnd(0.7, 1.9);
      T.mode = 2; T.stretch = 0.03; T.r = T.g = BLANCA; T.b = BLANCA * 1.03; T.alpha = 0.95; T.fadeIn = 0; T.fadePow = 0.5;
      T.floorY = y - 0.02; T.bounce = 0;
      this.alpha.emit(T);
    }
  }

  /** Espuma que se abre a ras de agua y se deshace. */
  _flor(x, y, z, r, alfa) {
    const T = this._t();
    T.x = x; T.y = y + r * 0.16; T.z = z; T.vy = 0.25; T.drag = 3; T.gravity = 0.6;
    T.life = rnd(0.5, 0.75); T.size0 = r * 0.5; T.size1 = r * 1.7; T.sizePow = 0.8;
    T.r = T.g = BLANCA * 0.95; T.b = BLANCA; T.alpha = alfa; T.fadeIn = 0.03; T.fadePow = 1.2; T.ero0 = 0.05; T.ero1 = 0.85;
    this.alpha.emit(T);
  }

  /** Algo entra en el agua. fuerza: 1 una granada, 2,5 un cuerpo. */
  salpica(p, fuerza = 1) {
    const mar = this.mar;
    if (!mar || !(fuerza > 0)) return;
    const y = Math.max(mar.cota, p.y), k = Math.sqrt(fuerza);
    mar.onda(p.x, p.z, 0.6 * fuerza);
    this._gotas(p.x, y, p.z, 11 * fuerza, 0.4 * k, 1.5 * k, 1.1 * k, 3.1 * k, 0.018);
    for (let i = this._humo(2 * k); i > 0; i--) this._flor(p.x + rnd(-0.1, 0.1) * fuerza, y, p.z + rnd(-0.1, 0.1) * fuerza, 0.34 * k, 0.9);
  }

  /** Un paso en el agua: anillo, y gotas hacia delante que dependen de lo honda que esté y de lo deprisa que se vaya. */
  _chapoteo(e) {
    const mar = this.mar, p = e.position;
    if (!mar) return;
    const h = e.hondo || 0, v = e.entity?.velocity, k = Math.min(1.5, (e.speed ?? 3) / 4), y = Math.max(mar.cota, p.y);
    if (h > 0.02) mar.onda(p.x, p.z, (0.35 + Math.min(0.5, h)) * (0.6 + 0.5 * k));
    this.engine.camera.getWorldPosition(_camPos);
    if (_camPos.distanceToSquared(p) > 2500) return;
    const flojo = e.crouch ? 0.4 : 1, hx = (v?.x || 0) * 0.45, hz = (v?.z || 0) * 0.45;
    const ax = p.x + hx * 0.12, az = p.z + hz * 0.12;
    this._gotas(ax, y, az, (h > 0.05 ? 9 : 5) * k * flojo, 0.3, 1.1 * k, 0.7, (h > 0.05 ? 2.3 : 1.5) * k, 0.014, hx, hz);
    if (h > 0.05) this._flor(ax, y, az, 0.2 + 0.2 * k * flojo, 0.6 * flojo);
  }

  /** Impacto en personaje: bruma oscura y breve (sin gore). */
  fleshHit(point, dir, headshot = false, mul = 1) {
    const k = (headshot ? 1.35 : 1) * mul;
    for (let i = 0; i < this._count(2); i++) {
      const T = this._t();
      T.x = point.x; T.y = point.y; T.z = point.z;
      const sp = rnd(0.4, 1.4);
      if (dir) { T.vx = dir.x * sp + rnd(-0.3, 0.3); T.vy = dir.y * sp + rnd(-0.1, 0.3); T.vz = dir.z * sp + rnd(-0.3, 0.3); }
      T.drag = 4; T.life = rnd(0.25, 0.45); T.size0 = 0.06 * k; T.size1 = rnd(0.22, 0.35) * k; T.sizePow = 2;
      T.r = 0.32; T.g = 0.07; T.b = 0.06; T.alpha = 0.55; T.fadeIn = 0.02; T.fadePow = 1.2; T.ero0 = 0.1; T.ero1 = 0.85;
      this.alpha.emit(T);
    }
    for (let i = 0; i < this._count(4); i++) {
      const T = this._t();
      T.x = point.x; T.y = point.y; T.z = point.z;
      const sp = rnd(1, 3);
      if (dir) this._cone(dir, 0.6, _r); else _r.set(rnd(-1, 1), rnd(0, 1), rnd(-1, 1)).normalize();
      T.vx = _r.x * sp; T.vy = _r.y * sp + 0.5; T.vz = _r.z * sp;
      T.gravity = 9.8; T.life = rnd(0.25, 0.45); T.size0 = T.size1 = rnd(0.01, 0.018); T.mode = 1;
      T.r = 0.25; T.g = 0.04; T.b = 0.03; T.alpha = 0.8; T.fadeIn = 0; T.fadePow = 0.7;
      this.alpha.emit(T);
    }
  }

  // ------------------------------------------------------------------ casquillos
  /**
   * Expulsa un casquillo desde el viewmodel.
   * @param pos  posición en coordenadas de mundo (la escena del viewmodel usa coordenadas de mundo)
   * @param vel  velocidad inicial (mundo)
   * @param quat orientación inicial (eje largo del casquillo = +Z local)
   */
  ejectShell(type, pos, vel, quat) {
    const st = SHELL_TYPES[type] || SHELL_TYPES.rifle;
    const sys = this.vmShells[st.geo] || this.vmShells.brass;
    const floorY = this._floorBelow(pos, 3);
    const i = sys.spawnOriented(pos.x, pos.y, pos.z, vel.x, vel.y, vel.z, quat,
      rnd(-6, 6), rnd(-25, -10), rnd(-14, 14), st.dia, st.dia, st.len, 0.42, -1e9, 1, 1, 1, 0.3, 0.05);
    sys.floorY[i] = floorY;
  }

  _handoffShells() {
    // Al final de su vida en el viewmodel, el casquillo pasa a la escena del mundo (mismo punto en pantalla)
    const cam = this.engine.camera;
    const vmCam = this.engine.vmCamera;
    const k = Math.tan(THREE.MathUtils.degToRad(cam.fov) / 2) / Math.tan(THREE.MathUtils.degToRad(vmCam.fov) / 2);
    for (const key in this.vmShells) {
      const sys = this.vmShells[key];
      const wsys = this.worldShells[key];
      for (let i = sys.count - 1; i >= 0; i--) {
        if (sys.age[i] < sys.life[i] - 0.03) continue;
        const i3 = i * 3, i4 = i * 4;
        // pasar del espacio de vista del viewmodel al del mundo conservando el punto en pantalla
        _v.set(sys.p[i3], sys.p[i3 + 1], sys.p[i3 + 2]);
        cam.worldToLocal(_v);
        _v.x *= k; _v.y *= k;
        cam.localToWorld(_v);
        _q.set(sys.q[i4], sys.q[i4 + 1], sys.q[i4 + 2], sys.q[i4 + 3]);
        wsys.spawnOriented(_v.x, _v.y, _v.z, sys.v[i3], sys.v[i3 + 1], sys.v[i3 + 2], _q,
          sys.w[i3], sys.w[i3 + 1], sys.w[i3 + 2], sys.scale[i3], sys.scale[i3 + 1], sys.scale[i3 + 2],
          rnd(5, 8), sys.floorY[i], 1, 1, 1, 0.32, 0.05);
        sys._kill(i);
      }
    }
  }

  _shellBounce(x, y, z, speed, type) {
    if (this.bus && speed > 1.5) this.bus.emit('fx:shell', { position: _v2.set(x, y, z), speed, type });
  }

  // ------------------------------------------------------------------ explosión
  explosion(position, { radius = 7.5 } = {}) {
    const p = position;
    const R = Math.max(3, radius);
    const q = this.quality;
    const floorY = this._floorBelow(_v.set(p.x, p.y + 0.3, p.z), 3);
    const onGround = p.y - floorY < 1.2;
    const gy = onGround ? floorY : p.y;
    const mar = this.mar, agua = mar && p.y < mar.cota + 0.8 ? mar.hondo(p.x, floorY, p.z) : 0; // metros de agua donde estalla
    if (agua > 0.12) { this._tromba(p, mar.cota, Math.min(1, agua / 0.7), R); return; }

    // luz y destello
    this.lights.flash(p.x, p.y + 0.6, p.z, 1, 0.62, 0.32, 650, 0.45, 26);
    let T = this._t();
    T.x = p.x; T.y = p.y + 0.4; T.z = p.z; T.mode = 0; T.life = 0.16; T.size0 = 2.5; T.size1 = 7; T.sizePow = 0.4;
    T.r = 14; T.g = 9; T.b = 5; T.alpha = 1; T.fadeIn = 0; T.fadePow = 1.6;
    this.add.emit(T);

    // bola de fuego
    const nf = this._humo(12);
    for (let i = 0; i < nf; i++) {
      _r.set(rnd(-1, 1), rnd(-0.2, 1), rnd(-1, 1)).normalize();
      const sp = rnd(3, 9);
      T = this._t();
      T.x = p.x + _r.x * 0.3; T.y = gy + 0.3 + _r.y * 0.4; T.z = p.z + _r.z * 0.3;
      T.vx = _r.x * sp; T.vy = _r.y * sp * 0.8 + 1.5; T.vz = _r.z * sp;
      T.drag = 5; T.gravity = -1.5; T.mode = 4; T.life = rnd(0.45, 0.85);
      T.size0 = rnd(0.7, 1.1); T.size1 = rnd(2.2, 3.2); T.sizePow = 0.45;
      T.r = T.g = T.b = 1.0; T.alpha = 1; T.fadeIn = 0; T.fadePow = 0.5; T.ero0 = 0.0; T.ero1 = 1.0; T.eroPow = 1.3;
      T.rotVel = rnd(-1.5, 1.5);
      this.add.emit(T);
    }

    // humo oscuro que sube (programado)
    const ns = this._humo(16);
    for (let i = 0; i < ns; i++) {
      _r.set(rnd(-1, 1), rnd(0, 1), rnd(-1, 1)).normalize();
      T = this._t();
      T.x = p.x + _r.x * rnd(0.2, 1.2); T.y = gy + rnd(0.3, 1.4); T.z = p.z + _r.z * rnd(0.2, 1.2);
      T.vx = _r.x * rnd(0.8, 2.2); T.vy = rnd(1.2, 3.4); T.vz = _r.z * rnd(0.8, 2.2);
      T.drag = 1.1; T.gravity = -0.25; T.life = rnd(3.5, 6.5);
      T.size0 = rnd(1.0, 1.6); T.size1 = rnd(3.5, 5.5); T.sizePow = 0.7;
      const dark = rnd(0.12, 0.2);
      T.r = dark; T.g = dark * 0.96; T.b = dark * 0.92; T.r1 = 0.42; T.g1 = 0.4; T.b1 = 0.38;
      T.alpha = 0.9; T.fadeIn = 0.06; T.fadePow = 1.1; T.ero0 = 0.02; T.ero1 = 0.85; T.eroPow = 1.6; T.rotVel = rnd(-0.35, 0.35);
      const s = this._schedule(rnd(0.03, 0.35), false);
      if (!s) this.alpha.emit(T);
    }

    // anillo de polvo a ras de suelo
    if (onGround) {
      const nd = this._humo(12);
      for (let i = 0; i < nd; i++) {
        const a = (i / nd) * Math.PI * 2 + rnd(-0.2, 0.2);
        T = this._t();
        T.x = p.x + Math.cos(a) * 0.6; T.y = floorY + 0.3; T.z = p.z + Math.sin(a) * 0.6;
        const sp = rnd(5, 9);
        T.vx = Math.cos(a) * sp; T.vy = rnd(0.2, 0.8); T.vz = Math.sin(a) * sp;
        T.drag = 2.6; T.life = rnd(1.6, 2.6); T.size0 = 0.6; T.size1 = rnd(2.2, 3.2); T.sizePow = 0.8;
        T.r = 0.55; T.g = 0.5; T.b = 0.42; T.alpha = 0.6; T.fadeIn = 0.05; T.fadePow = 1.2; T.ero1 = 0.85;
        this.alpha.emit(T);
      }
    }

    // chispas y ascuas
    const ne = this._count(45);
    for (let i = 0; i < ne; i++) {
      _r.set(rnd(-1, 1), rnd(0.05, 1.2), rnd(-1, 1)).normalize();
      const sp = rnd(7, 22);
      T = this._t();
      T.x = p.x; T.y = gy + 0.3; T.z = p.z; T.vx = _r.x * sp; T.vy = _r.y * sp; T.vz = _r.z * sp;
      T.gravity = 9.8; T.drag = 0.9; T.life = rnd(0.5, 1.4); T.size0 = rnd(0.018, 0.032); T.size1 = T.size0 * 0.5;
      T.mode = 1; T.stretch = 0.03; T.r = 9; T.g = 5; T.b = 1.6; T.r1 = 2.5; T.g1 = 0.5; T.b1 = 0.08;
      T.alpha = 1; T.fadeIn = 0; T.fadePow = 0.7; T.floorY = floorY; T.bounce = 0.3;
      this.add.emit(T);
    }

    // trozos y tierra
    const nc = this._count(16);
    for (let i = 0; i < nc; i++) {
      _r.set(rnd(-1, 1), rnd(0.4, 1.5), rnd(-1, 1)).normalize();
      const sp = rnd(5, 13);
      const sc = rnd(0.02, 0.06);
      const sh = rnd(0.25, 0.45);
      this.rocks.spawn(p.x, gy + 0.2, p.z, _r.x * sp, _r.y * sp, _r.z * sp, sc, sc, sc, rnd(3, 5.5), floorY, sh, sh * 0.95, sh * 0.9, 20, 0.3, 0.15);
    }
    for (let i = 0; i < this._count(18); i++) {
      _r.set(rnd(-1, 1), rnd(0.6, 1.6), rnd(-1, 1)).normalize();
      const sp = rnd(6, 14);
      T = this._t();
      T.x = p.x; T.y = gy + 0.2; T.z = p.z; T.vx = _r.x * sp; T.vy = _r.y * sp; T.vz = _r.z * sp;
      T.gravity = 9.8; T.drag = 0.6; T.life = rnd(0.6, 1.2); T.size0 = T.size1 = rnd(0.03, 0.06);
      T.mode = 2; T.stretch = 0.04; T.r = 0.16; T.g = 0.14; T.b = 0.12; T.alpha = 0.9; T.fadeIn = 0; T.fadePow = 0.8;
      T.floorY = floorY; T.bounce = 0.1;
      this.alpha.emit(T);
    }

    // onda expansiva
    T = this._t();
    T.x = p.x; T.y = gy + 0.5; T.z = p.z; T.mode = 5; T.life = 0.3; T.size0 = 0.6; T.size1 = R * 2.2; T.sizePow = 0.5;
    const onda = fxLighting.onda; // es aire que se comprime, no luz: de noche casi no se ve
    T.r = 2.2 * onda; T.g = 2.0 * onda; T.b = 1.8 * onda; T.alpha = 0.55; T.fadeIn = 0; T.fadePow = 1.4;
    this.add.emit(T);

    // brasas que quedan en el suelo
    for (let i = 0; i < this._count(6); i++) {
      T = this._t();
      T.x = p.x + rnd(-1.2, 1.2); T.y = floorY + 0.05; T.z = p.z + rnd(-1.2, 1.2);
      T.mode = 0; T.life = rnd(0.8, 1.8); T.size0 = rnd(0.15, 0.3); T.size1 = T.size0 * 0.6;
      T.r = 4; T.g = 1.4; T.b = 0.3; T.alpha = 0.7; T.fadeIn = 0.1; T.fadePow = 1;
      this.add.emit(T);
    }

    // quemadura
    if (onGround) {
      _n.set(0, 1, 0);
      this.decals.add(_v.set(p.x, floorY, p.z), _n, 'scorch', rnd(3.0, 3.8), 1, 1, 1, 0.92);
    }

    this._sacude(p, R);
    void q;
  }

  /** Estalla bajo el agua: ni fuego ni polvo; una columna blanca que sube, se abre y cae alrededor. */
  _tromba(p, y, k, R) {
    this.lights.flash(p.x, y + 0.5, p.z, 0.9, 0.95, 1, 160, 0.16, 16);
    for (let i = this._humo(22); i > 0; i--) { // chorros: lo primero que sale, a plomo y abriéndose
      const T = this._t(), a = Math.random() * 6.283, sp = rnd(0.3, 3.2);
      T.x = p.x + Math.cos(a) * 0.3; T.y = y; T.z = p.z + Math.sin(a) * 0.3; T.vx = Math.cos(a) * sp; T.vy = rnd(7, 13.5) * (0.75 + 0.25 * k); T.vz = Math.sin(a) * sp;
      T.gravity = 9.8; T.drag = 0.35; T.life = rnd(0.8, 1.5); T.size0 = rnd(0.12, 0.26); T.size1 = 0.05; T.mode = 2; T.stretch = 0.09;
      T.r = T.g = BLANCA; T.b = BLANCA * 1.03; T.alpha = 0.9; T.fadeIn = 0; T.fadePow = 0.8; T.floorY = y - 0.1; T.bounce = 0;
      this.alpha.emit(T);
    }
    for (let i = this._humo(38); i > 0; i--) {
      const T = this._t(), a = Math.random() * 6.283, f = Math.random(), r = rnd(0.1, 0.6), sp = rnd(0.3, 1.5) * (1.3 - f);
      T.x = p.x + Math.cos(a) * r; T.y = y + rnd(0, 0.35); T.z = p.z + Math.sin(a) * r;
      T.vx = Math.cos(a) * sp; T.vy = (3 + 9.5 * f) * (0.75 + 0.25 * k); T.vz = Math.sin(a) * sp;
      T.gravity = 9.8; T.drag = 0.55; T.life = rnd(1, 1.6) * (0.75 + 0.5 * f); T.size0 = rnd(1, 1.7); T.size1 = rnd(2, 3.3) * (1.25 - 0.5 * f); T.sizePow = 0.7;
      T.r = T.g = BLANCA * 0.8; T.b = BLANCA * 0.85; T.alpha = 1; T.fadeIn = 0; T.fadePow = 0.8; T.ero1 = 0.5; T.rotVel = rnd(-0.8, 0.8);
      this.alpha.emit(T);
    }
    for (let i = this._humo(12); i > 0; i--) { // rocío que se queda en el aire, y la espuma que corre a ras de agua
      const T = this._t(), a = Math.random() * 6.283, bajo = i % 2, sp = bajo ? rnd(3, 6) : rnd(0.4, 1.3);
      T.x = p.x + Math.cos(a) * 0.5; T.y = y + (bajo ? 0.15 : rnd(1, 2.8)); T.z = p.z + Math.sin(a) * 0.5;
      T.vx = Math.cos(a) * sp; T.vy = bajo ? 0.3 : rnd(0.6, 1.8); T.vz = Math.sin(a) * sp;
      T.drag = bajo ? 2.6 : 1.2; T.gravity = bajo ? 0 : 0.5; T.life = rnd(1.2, 2.2); T.size0 = 0.6; T.size1 = rnd(1.8, 3); T.sizePow = 0.8;
      T.r = T.g = BLANCA * 0.9; T.b = BLANCA * 0.95; T.alpha = bajo ? 0.85 : 0.4; T.fadeIn = 0.04; T.fadePow = 1.3; T.ero0 = 0.1; T.ero1 = 0.9; T.rotVel = rnd(-0.4, 0.4);
      this.alpha.emit(T);
    }
    this._gotas(p.x, y, p.z, 70, 0.8, 4.5, 4, 11, 0.034);
    for (let i = 0; i < 4; i++) this.mar?.onda(p.x + rnd(-0.5, 0.5), p.z + rnd(-0.5, 0.5), 2.6);
    this._sacude(p, R);
  }

  _sacude(p, R) {
    // temblor y destello según distancia a la cámara
    const cam = this.engine.camera;
    cam.getWorldPosition(_camPos);
    const d = _camPos.distanceTo(p);
    const shake = Math.max(0, 1 - d / (R * 4));
    if (shake > 0 && this.player?.addCameraShake) this.player.addCameraShake(Math.min(1, shake * 1.1));
    if (d < R * 0.9) this._flash = Math.max(this._flash, 0.35 * (1 - d / (R * 0.9)));
  }

  // ------------------------------------------------------------------ bucle
  update(dt) {
    // el pipeline se reconstruye al cambiar la calidad: volver a proteger su MRT
    const sp = this.engine.pipeline?.scenePass || null;
    if (sp !== this._gbufPass) this._gbufPass = protectGBuffer(this.engine);
    if (dt <= 0) return;
    this.roturas?.update(dt);
    const cam = this.engine.camera;
    // emisiones programadas
    for (let i = 0; i < this._sched.length; i++) {
      const s = this._sched[i];
      if (s.t < 0) continue;
      s.t -= dt;
      if (s.t <= 0) {
        s.t = -1;
        (s.add ? this.add : this.alpha).emit(s.tpl);
      }
    }
    // calor del cañón: hilillos de humo tras ráfagas largas
    if (this._barrelHeat > 0) {
      this._barrelHeat = Math.max(0, this._barrelHeat - dt * 0.8);
    }

    this.add.update(dt, cam);
    this.alpha.update(dt, cam);
    const h = this.engine.renderer?.domElement?.height || 900;
    this.beams.uPixelWorld.value = (2 * Math.tan(THREE.MathUtils.degToRad(cam.fov) / 2)) / h;
    this.beams.update(dt);
    this.decals.update(dt);
    const mar = this.mar;
    if (mar !== this._mar) { // lo que cae en el agua se hunde
      this._mar = mar;
      const anillo = mar && ((x, z, sp) => { if (sp > 0.8) mar.onda(x, z, 0.16); });
      for (const s of [this.rocks, this.splinters, this.shards, ...Object.values(this.worldShells)]) { s.agua = mar; s.onAgua = anillo; }
    }
    this.rocks.update(dt);
    this.splinters.update(dt);
    this.shards.update(dt);
    for (const k in this.vmShells) this.vmShells[k].update(dt);
    this._handoffShells();
    for (const k in this.worldShells) this.worldShells[k].update(dt);
    this.lights.update(dt);

    // destello de pantalla (explosión cercana)
    const u = this.engine.pipeline?.u;
    if (u?.flash) {
      if (this._flash > 0.001) {
        u.flash.value = this._flash;
        this._flash *= Math.exp(-dt * 9);
      } else if (u.flash.value !== 0 && this._flashOwned) {
        u.flash.value = 0;
      }
      this._flashOwned = this._flash > 0.001;
    }

    this._lightSyncT -= dt;
    if (this._lightSyncT <= 0) {
      this._lightSyncT = 2;
      this.syncLighting();
    }
  }

  clear() {
    this.add.clear();
    this.alpha.clear();
    this.beams.clear();
    this.decals.clear();
    this.rocks.clear(); this.splinters.clear(); this.shards.clear();
    for (const k in this.vmShells) this.vmShells[k].clear();
    for (const k in this.worldShells) this.worldShells[k].clear();
    for (const s of this._sched) s.t = -1;
  }

  dispose() {
    this.roturas?.dispose();
    for (const off of this._offs) off();
    this._offs = [];
    this.add.dispose();
    this.alpha.dispose();
    this.beams.dispose();
    this.decals.dispose();
    this.rocks.dispose(); this.splinters.dispose(); this.shards.dispose();
    for (const k in this.vmShells) this.vmShells[k].dispose();
    for (const k in this.worldShells) this.worldShells[k].dispose();
    this.lights.dispose();
    if (this.engine.pipeline?.u?.flash && this._flashOwned) this.engine.pipeline.u.flash.value = 0;
  }
}
