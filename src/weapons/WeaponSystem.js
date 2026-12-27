// Sistema de armas del jugador (sistema del motor, prioridad 20: después de Player, antes de Combat/Match).
//   new WeaponSystem({ engine, player, combat, bus, fx? })  → await ws.equip({ primary, secondary, grenades })
//   engine.addSystem(ws) → ws.update(dt) · ws.state (para el HUD) · ws.dispose()
// Lee el Input, dispara con combat.fire (perdigones y francotirador incluidos), gestiona ADS (alinea el
// nodo ADS con la cámara del viewmodel + zoom del mundo y del viewmodel + mira telescópica), recargas
// (táctica/vacía, cartucho a cartucho interrumpible, cerrojo), cambio de arma, inspección, cuchillo (V)
// y granadas (G, cocinado). Emite los eventos weapon:* y grenade:* del contrato.
// Armas del suelo (ArmasSuelo.js): F, o mantener en el mando el botón de recargar, cambia la que se lleva en la mano por la que está a los pies.
// Pasar por encima de una como la que se lleva recoge su munición. Al reaparecer se vuelve al equipo elegido.
import * as THREE from 'three/webgpu';
import { WEAPONS, FRAG, KNIFE, DEFAULT_LOADOUT, recoilPatternAt, fireInterval } from './WeaponDefs.js';
import { loadWeaponModel, setArmbandColor } from './WeaponModels.js';
import { sueltaArma } from './weaponMaterials.js';
import { Viewmodel } from './Viewmodel.js';
import { GrenadeSystem } from './Grenades.js';
import { DEG, damp, clamp, lerp, smooth01 } from './anim.js';
import { FXSystem } from '../fx/FXSystem.js';
import { MuzzleFlashVM } from '../fx/MuzzleFlashVM.js';
import { ScopeOverlay } from '../ui/ScopeOverlay.js';
import { ArmasSuelo } from './ArmasSuelo.js';
import { KEYMAP } from '../config.js';
import { AutoTest } from './dev/AutoTest.js';

const _fwd = new THREE.Vector3();
const _right = new THREE.Vector3();
const _up = new THREE.Vector3();
const _dir = new THREE.Vector3();
const _org = new THREE.Vector3();
const _mz = new THREE.Vector3();
const _p = new THREE.Vector3();
const _p2 = new THREE.Vector3();
const _q = new THREE.Quaternion();
const _q2 = new THREE.Quaternion();
const _vel = new THREE.Vector3();
const _e = new THREE.Euler();
const _camQ = new THREE.Quaternion();
const _camP = new THREE.Vector3();
const _ndc = new THREE.Vector3();

const MANTENER = 0.3; // s con el botón del mando apretado para coger un arma; menos, recarga

const TEAM_COLORS = { A: '#2f6bff', B: '#ff6a2a' };

export class WeaponSystem {
  constructor({ engine, player, combat, bus, fx = null }) {
    this.engine = engine;
    this.player = player;
    this.combat = combat;
    this.bus = bus || engine.bus;
    this.input = engine.input;
    this.priority = 20;
    this.enabled = true;

    this.fx = fx || new FXSystem({ engine, bus: this.bus, player });
    this._ownsFx = !fx;
    if (!this.fx.player) this.fx.player = player;
    this.vm = new Viewmodel({ engine, fx: this.fx });
    this.flash = new MuzzleFlashVM({ textures: this.fx.textures });
    this.flash.setLightParent(this.vm.root);
    this.grenades = new GrenadeSystem({ engine, combat, bus: this.bus });
    this.suelo = new ArmasSuelo({ engine, bus: this.bus, player });
    this.suelo.vale = (a) => !!this.models[a.id] && a.balas + a.reserva > 0 && !this._lleva(a.id);
    this._mant = 0; // s que lleva apretado el botón de coger
    this.scope = new ScopeOverlay();
    this.autotest = AutoTest.fromURL(this);
    if (typeof window !== 'undefined' && (engine.params?.has?.('dev') || this.autotest)) window.__BDB_WEAPONS = this;

    this.slots = { primary: null, secondary: null };
    this.models = {};
    this.current = 'primary';
    this.loadout = { ...DEFAULT_LOADOUT };
    this.grenadeCount = FRAG.count;
    this.ready = false;

    // estado dinámico
    this.time = 0;
    this.action = null; // { kind, t, dur, ... }
    this.adsRaw = 0;
    this.ads = 0;
    this.sprintW = 0;
    this.crouchW = 0;
    this.slideW = 0;
    this.mantleW = 0; // peso de la pose al trepar (player.mantling)
    this.mantling = false;
    this._downed = false;
    this.wall = 0;
    this.bloom = 0;
    this.shotIndex = 0;
    this.lastShot = -10;
    this.nextFire = 0;
    this.buffered = -10;
    this.tracerCount = 0;
    this.lastYaw = player.yaw;
    this.lastPitch = player.pitch;
    this.yawVel = 0;
    this.pitchVel = 0;
    this.spreadDeg = 0;
    this.breath = 1;
    this.breathExhaust = 0;
    this.holdingBreath = false;
    this.swayX = 0;
    this.swayY = 0;
    this.scopeK = 0;
    this._wasAdsWanted = false;
    this._wasScoped = false;
    this._drawFromSpawn = true;
    this._triggerHeldSince = -1;
    this._lastAutoReloadCheck = 0;

    this.state = {
      weaponId: null, name: '', type: '', slot: 'primary', ammo: 0, magSize: 0, reserve: 0,
      reloading: false, reloadProgress: 0, ads: 0, scoped: false, fireMode: 'auto', grenades: FRAG.count,
      spread: 0, spreadDeg: 0, crosshair: 1, switching: false, inspecting: false, lowAmmo: false, noAmmo: false,
      breath: 1, holdingBreath: false, action: null, primary: null, secondary: null, ready: false, sprint: 0,
      cooking: 0, knife: false, coge: null,
    };

    this._offs = [
      this.bus.on('land', (e) => { if (e?.isPlayer) this.vm.landImpact(e.impactSpeed || 4); }),
      this.bus.on('player:mantle', (e) => {
        if (e && e.player && e.player !== this.player) return;
        this.vm.mantleStart(e?.height || 1);
        // el ADS se suelta al trepar; acciones que no se pueden hacer con las manos ocupadas se cancelan
        if (this.action && this.action.kind === 'inspect') this.action = null;
      }),
      this.bus.on('player:jump', () => this.vm.jump()),
      this.bus.on('player:damaged', (e) => this.vm.flinch(clamp((e?.amount || 10) / 40, 0.3, 1.2))),
      this.bus.on('player:spawn', (e) => { if (!e || e.player === this.player) this._onSpawn(); }),
      this.bus.on('player:death', (e) => { if (!e || e.player === this.player) this._onDeath(); }),
      this.bus.on('match:end', () => { this.matchOver = true; this.action = null; }),
      this.bus.on('match:start', () => { this.matchOver = false; }),
    ];
    setArmbandColor(TEAM_COLORS[player.team] || '#2f6bff', player.team);
  }

  // ------------------------------------------------------------------ equipamiento
  async equip(loadout = {}) {
    this.loadout = { ...DEFAULT_LOADOUT, ...loadout };
    const pid = WEAPONS[this.loadout.primary] ? this.loadout.primary : DEFAULT_LOADOUT.primary;
    const sid = WEAPONS[this.loadout.secondary] ? this.loadout.secondary : DEFAULT_LOADOUT.secondary;
    // cuchillo y granada (knife.glb / frag.glb) en el mismo await: así el precalentamiento compila sus materiales
    const [pm, sm] = await Promise.all([this._model(WEAPONS[pid]), this._model(WEAPONS[sid]), this.vm.loadGear(this.engine)]);
    // las granadas lanzadas (las del jugador y las de los bots) usan el mismo cuerpo de la PIÑA-5 que el viewmodel
    this.grenades.setModel(this.vm.fragGlb?.nodes?.Body);
    this.slots.primary = this._slot(WEAPONS[pid], pm);
    this.slots.secondary = this._slot(WEAPONS[sid], sm);
    this.grenadeCount = this.loadout.grenades ?? FRAG.count;
    this.current = 'primary';
    this._setActive('primary');
    this._startDraw(true);
    this.ready = true;
    this.bus.emit('weapon:switch', { shooter: this.player, weaponId: pid, isPlayer: true });
    this._updateState();
    return this;
  }

  async _model(def) {
    if (this.models[def.id]) return this.models[def.id];
    const m = await loadWeaponModel(this.engine, def);
    this.models[def.id] = m;
    return m;
  }

  /** Trae los modelos de armas que se podrán coger del suelo. */
  async trae(ids) {
    await Promise.all(ids.filter((id) => WEAPONS[id]).map((id) => this._model(WEAPONS[id])));
  }

  /** Todo lo que hace falta para que las armas de la partida se queden en el suelo y se puedan coger. ids: las que llevan los soldados. */
  async preparaSuelo(ids = []) {
    const todas = [...new Set([...ids, ...Object.values(this.slots).map((s) => s?.def.id)])].filter(Boolean);
    await Promise.all([this.trae(todas), this.suelo.prepara(todas)]);
  }

  /** Cuelga también las armas que no se llevan en la mano, para que el precalentado las dibuje. Devuelve cómo recogerlas. */
  muestraTodas() {
    const sueltas = Object.values(this.models).map((m) => m.holder).filter((h) => h && !h.parent);
    for (const h of sueltas) this.vm.rig.add(h);
    return () => { for (const h of sueltas) if (h !== this.vm.model?.holder) h.removeFromParent(); };
  }

  _slot(def, model) {
    return { def, model, ammo: def.magSize, reserve: def.reserve, fireMode: def.fireModes[0] };
  }

  get slot() {
    return this.slots[this.current];
  }

  get def() {
    return this.slot?.def;
  }

  _setActive(name) {
    this.current = name;
    const s = this.slots[name];
    if (!s) return;
    this.vm.setWeapon(s.model);
    this.flash.detach();
    this.flash.attach(s.model.nodes.Muzzle);
    this.shotIndex = 0;
    this.bloom = 0;
  }

  /** El hueco donde se lleva esa arma, o undefined. */
  _lleva(id) {
    return Object.values(this.slots).find((s) => s?.def.id === id);
  }

  _onSpawn() {
    // reabastecer y volver al arma principal con animación de subida; lo cogido del suelo se pierde
    for (const k of ['primary', 'secondary']) {
      const s = this.slots[k];
      const suya = WEAPONS[this.loadout[k]] ? this.loadout[k] : DEFAULT_LOADOUT[k];
      if (s && s.def.id !== suya && this.models[suya]) this.slots[k] = this._slot(WEAPONS[suya], this.models[suya]);
      else if (s) {
        s.ammo = s.def.magSize;
        s.reserve = s.def.reserve;
      }
    }
    this.grenadeCount = this.loadout.grenades ?? FRAG.count;
    this.action = null;
    this.adsRaw = this.ads = 0;
    this.breath = 1;
    this.breathExhaust = 0;
    if (this.slots.primary) {
      this._setActive('primary');
      this._startDraw(true);
    }
  }

  _onDeath() {
    this.action = null;
    this._mant = 0;
    this.adsRaw = this.ads = 0;
    if (this.slot) this._tira(this.slot, 0.7);
    this._applyFov(0);
  }

  // ------------------------------------------------------------------ utilidades
  _emit(type, payload) {
    this.bus.emit(type, payload);
  }

  _startDraw(first = false) {
    const def = this.def;
    this.action = { kind: 'draw', t: 0, dur: first ? def.drawTime * 1.5 : def.drawTime };
    this._emit('weapon:draw', { shooter: this.player, weaponId: def.id, isPlayer: true, first });
  }

  _cancelAction(keepDraw = false) {
    const a = this.action;
    if (!a) return;
    if (keepDraw && (a.kind === 'draw' || a.kind === 'holster')) return;
    if (a.kind === 'reload' || a.kind === 'boltmag' || a.kind.startsWith('sg')) {
      this._emit('weapon:reload', { shooter: this.player, weaponId: this.def.id, stage: 'cancel', isPlayer: true });
    }
    this.action = null;
  }

  _busy() {
    const a = this.action;
    return !!a && a.kind !== 'inspect';
  }

  /** Cámara del mundo con matrices actualizadas (Player la colocó en este frame). */
  _camera() {
    const cam = this.engine.camera;
    cam.updateMatrixWorld();
    return cam;
  }

  /** Convierte un punto de la escena del viewmodel en un punto del mundo que cae en el mismo píxel. */
  _vmToWorldScreen(p, out) {
    const cam = this.engine.camera;
    const vmc = this.engine.vmCamera;
    out.copy(p);
    cam.worldToLocal(out);
    const k = Math.tan((cam.fov * DEG) / 2) / Math.tan((vmc.fov * DEG) / 2);
    out.x *= k;
    out.y *= k;
    return cam.localToWorld(out);
  }

  // ------------------------------------------------------------------ bucle
  update(dt) {
    if (!this.ready || !this.slot) return;
    const engine = this.engine;
    const player = this.player;
    const input = this.input;

    // La cámara del viewmodel copia a la del mundo (el motor lo hace después; aquí lo adelantamos
    // para que las posiciones de boca/expulsión de este frame sean exactas).
    const cam = this._camera();
    const vmc = engine.vmCamera;
    cam.getWorldPosition(_camP);
    cam.getWorldQuaternion(_camQ);
    vmc.position.copy(_camP);
    vmc.quaternion.copy(_camQ);
    vmc.updateMatrixWorld(true);

    if (!player.alive || this.matchOver) {
      // Una sola vez al morir / acabar: después la cámara de muerte controla el FOV (zoom al asesino)
      if (!this._downed) {
        this._downed = true;
        this.vm.root.visible = false;
        this.scope.set(0);
        this._applyFov(0);
        this.adsRaw = this.ads = 0;
        this.scopeK = 0;
        this.mantleW = 0;
        player.adsFactor = 0;
      }
      // El mundo sigue: granadas en vuelo, explosiones, humo, casquillos y luces no se congelan
      if (dt > 0) {
        this.grenades.update(dt);
        this.suelo.update(dt);
        if (this._ownsFx) this.fx.update(dt);
      }
      this._updateState();
      return;
    }
    this._downed = false;
    if (dt <= 0) {
      // pausa / congelado: mantener la última pose
      this._updateState();
      return;
    }
    this.time += dt;
    if (this.autotest) this.autotest.update(dt);

    const def = this.def;
    const slot = this.slot;
    const ctl = player.controlsEnabled !== false && input.enabled !== false;
    const mantling = !!player.mantling || player.state === 'mantle';
    this.mantling = mantling;

    // velocidad angular de la vista (para la inercia del arma)
    let dyaw = player.yaw - this.lastYaw;
    if (dyaw > Math.PI) dyaw -= Math.PI * 2;
    if (dyaw < -Math.PI) dyaw += Math.PI * 2;
    const dpitch = player.pitch - this.lastPitch;
    this.lastYaw = player.yaw;
    this.lastPitch = player.pitch;
    this.yawVel = damp(this.yawVel, dyaw / dt, 18, dt);
    this.pitchVel = damp(this.pitchVel, dpitch / dt, 18, dt);

    // ---------------- entrada ----------------
    const firePressed = ctl && input.actionPressed('fire');
    const fireDown = ctl && input.action('fire');
    // mando con «pulsar para apuntar»: echar a correr deja de apuntar (con mira telescópica ese botón aguanta la respiración)
    if (ctl && engine.mando?.alternado && input.actionPressed('sprint') && !def.ads.scope) engine.mando.sueltaAlternado();
    const adsDown = ctl && input.action('ads');
    if (firePressed) this.buffered = this.time;

    // cambio de arma
    if (ctl && !this._lockedAction()) {
      let want = null;
      if (input.actionPressed('primary')) want = 'primary';
      else if (input.actionPressed('secondary')) want = 'secondary';
      else if (input.actionPressed('swap') || (input.wheel && input.wheel !== 0)) want = this.current === 'primary' ? 'secondary' : 'primary';
      if (want && want !== this.current && this.slots[want]) this._switchTo(want);
    }
    // recarga, y armas del suelo (en el mando, el mismo botón)
    this._suelo(dt, ctl);
    // granada
    if (ctl && !mantling && input.actionPressed('grenade')) this._startGrenade();
    // cuchillo
    if (ctl && !mantling && input.actionPressed('melee')) this._startKnife();
    // inspección
    if (ctl && !mantling && input.actionPressed('inspect') && !this.action && this.ads < 0.05) {
      this.action = { kind: 'inspect', t: 0, dur: 3.3 };
      this._emit('weapon:inspect', { shooter: player, weaponId: def.id, isPlayer: true });
    }
    // modo de fuego
    if (ctl && input.actionPressed('fireMode') && def.fireModes.length > 1 && !this._busy()) {
      const i = def.fireModes.indexOf(slot.fireMode);
      slot.fireMode = def.fireModes[(i + 1) % def.fireModes.length];
      this.vm.rc.roll.kick(2 * DEG);
      this._emit('weapon:firemode', { shooter: player, weaponId: def.id, mode: slot.fireMode, isPlayer: true });
    }

    // ---------------- acción en curso ----------------
    this._updateAction(dt, fireDown, firePressed);

    // ---------------- esprint / movimiento ----------------
    const sprinting = !!player.sprinting;
    const a = this.action;
    const actionBlocksSprintPose = a && (a.kind === 'knife' || a.kind === 'grenade');
    const sprintTarget = sprinting && !actionBlocksSprintPose ? (a && (a.kind === 'reload' || a.kind.startsWith('sg') || a.kind === 'boltmag') ? 0.35 : 1) : 0;
    const sprintRate = sprintTarget > this.sprintW ? 7 : 1 / Math.max(0.05, def.sprintOutTime) * 2.2;
    this.sprintW = damp(this.sprintW, sprintTarget, sprintRate, dt);
    this.crouchW = damp(this.crouchW, player.crouched && !player.sliding ? 1 : 0, 8, dt);
    this.slideW = damp(this.slideW, player.sliding ? 1 : 0, 9, dt);
    // Trepar / saltar un obstáculo: el arma baja y gira (manos apoyadas), entra rápido y sale suave
    this.mantleW = damp(this.mantleW || 0, mantling ? 1 : 0, mantling ? 16 : 7, dt);

    // ---------------- ADS ----------------
    const canAds = !this._lockedAction(true) && this.sprintW < 0.6 && !mantling && this.mantleW < 0.35;
    const wantAds = adsDown && canAds;
    if (adsDown && a && a.kind === 'inspect') this.action = null;
    if (wantAds !== this._wasAdsWanted) {
      this._emit('weapon:ads', { shooter: player, weaponId: def.id, in: wantAds, isPlayer: true, sound: wantAds ? def.sounds.ads : def.sounds.adsOut });
      this._wasAdsWanted = wantAds;
    }
    const adsSpeed = 1 / Math.max(0.05, def.ads.time);
    this.adsRaw = clamp(this.adsRaw + (wantAds ? 1 : -1.25) * adsSpeed * dt, 0, 1);
    this.ads = smooth01(this.adsRaw);

    // bloqueos de esprint para el Player
    const firingRecently = this.time - this.lastShot < 0.3;
    player.sprintBlocked = !!(fireDown || adsDown || firingRecently || (a && (a.kind === 'knife' || a.kind === 'grenade')));
    player.adsFactor = this.ads;
    player.speedMultiplier = def.mobility ?? 1;

    // ---------------- disparo ----------------
    this._updateFire(dt, fireDown, firePressed);

    // recarga automática con el cargador vacío
    if (!this.action && slot.ammo === 0 && slot.reserve > 0 && this.time - this.lastShot > 0.28 && !fireDown) {
      this._tryReload();
    }

    // ---------------- dispersión ----------------
    this._updateSpread(dt);

    // ---------------- mira telescópica / respiración ----------------
    this._updateScope(dt, ctl);

    // ---------------- pared cercana ----------------
    this._updateWall(dt);

    // ---------------- viewmodel ----------------
    const draw = a && (a.kind === 'draw' || a.kind === 'holster') ? (a.kind === 'draw' ? a.t / a.dur : 1 - a.t / a.dur) : 1;
    const hv = player.velocity;
    _right.set(Math.cos(player.yaw), 0, -Math.sin(player.yaw));
    const lateral = hv.x * _right.x + hv.z * _right.z;
    this.vm.update(dt, {
      ads: this.ads,
      sprint: this.sprintW,
      crouch: this.crouchW,
      slide: this.slideW,
      mantle: this.mantleW,
      air: !player.onGround && !mantling,
      speed: Math.hypot(hv.x, hv.z),
      lateral,
      lookYawVel: this.yawVel,
      lookPitchVel: this.pitchVel,
      wall: this.wall,
      action: this.action,
      draw,
      drawing: a && a.kind === 'draw',
      slideLocked: def.class === 'pistol' && slot.ammo === 0 && !(a && a.kind === 'reload' && a.t > a.stages.magIn),
      hidden: this.scopeK > 0.5,
      holdBreath: this.holdingBreath,
    });
    this.flash.update(dt, vmc);

    this._applyFov(this.ads);
    this.grenades.update(dt);
    this.suelo.update(dt);
    if (this._ownsFx) this.fx.update(dt);
    this._updateState();
  }

  /** Acciones que impiden cambiar de arma / disparar. */
  _lockedAction(forAds = false) {
    const a = this.action;
    if (!a) return false;
    switch (a.kind) {
      case 'inspect': return false;
      case 'draw': return forAds ? a.t / a.dur < 0.55 : true;
      case 'pump': case 'bolt': return forAds ? false : true;
      default: return true;
    }
  }

  _applyFov(ads) {
    const engine = this.engine;
    const def = this.def;
    const base = engine.baseFov || engine.settings?.fov || 80;
    const vmBase = engine.settings?.vmFov || 56;
    if (!def) {
      engine.setWorldFov(base);
      engine.setViewmodelFov(vmBase);
      return;
    }
    engine.setWorldFov(base * lerp(1, def.ads.fovMul, ads));
    engine.setViewmodelFov(vmBase * lerp(1, def.ads.vmFovMul ?? 0.9, ads));
  }

  // ------------------------------------------------------------------ disparo
  // Sin efectos secundarios: se consulta cada frame. La inspección no bloquea el disparo; la cancela
  // _cancelInspect() solo cuando de verdad se dispara (antes se cancelaba aquí y la inspección no llegaba a verse).
  _canFire() {
    const a = this.action;
    if (a) {
      if (a.kind === 'inspect') return this.sprintW < 0.3;
      if (a.kind === 'sgShell' || a.kind === 'sgStart') return false; // se interrumpe en _updateAction
      return false;
    }
    return this.sprintW < 0.3;
  }

  _cancelInspect() {
    if (this.action && this.action.kind === 'inspect') this.action = null;
  }

  _updateFire(dt, fireDown, firePressed) {
    const slot = this.slot;
    const def = slot.def;
    if (fireDown && this.player.sprinting) return; // primero sale del esprint (sprintBlocked)
    if (this.mantling || this.mantleW > 0.3) return; // trepando: manos ocupadas
    const mode = slot.fireMode;
    const interval = fireInterval(def);
    if (slot.ammo <= 0) {
      if (firePressed) this._cancelInspect();
      if (firePressed && !this.action) {
        this._emit('weapon:dryfire', { shooter: this.player, weaponId: def.id, isPlayer: true });
        this.vm.rc.pitch.kick(0.6 * DEG);
        if (slot.reserve > 0) this._tryReload();
      }
      return;
    }
    if (!this._canFire()) return;
    if (mode === 'auto') {
      if (!fireDown) return;
      this._cancelInspect();
      let guard = 0;
      while (this.time >= this.nextFire && slot.ammo > 0 && guard++ < 4) {
        this._fireOnce();
        this.nextFire = Math.max(this.nextFire + interval, this.time - dt);
        if (this.action) break;
      }
    } else {
      const wants = firePressed || this.time - this.buffered < 0.14;
      if (wants && this.time >= this.nextFire) {
        this.buffered = -10;
        this._cancelInspect();
        this._fireOnce();
        const minInt = 60 / (def.semiMaxRpm || def.rpm);
        this.nextFire = this.time + minInt;
      }
    }
  }

  _fireOnce() {
    const player = this.player;
    const slot = this.slot;
    const def = slot.def;
    const cam = this.engine.camera;
    const ads = this.ads;

    slot.ammo--;
    if (this.time - this.lastShot > (def.recoil.recoveryDelay + fireInterval(def) * 1.6)) this.shotIndex = 0;
    this.lastShot = this.time;

    // dirección con dispersión
    cam.getWorldPosition(_org);
    cam.getWorldQuaternion(_q);
    _fwd.set(0, 0, -1).applyQuaternion(_q);
    _right.set(1, 0, 0).applyQuaternion(_q);
    _up.set(0, 1, 0).applyQuaternion(_q);
    const spread = this.spreadDeg * DEG;
    const ang = Math.random() * Math.PI * 2;
    const rad = Math.tan(spread) * Math.sqrt(Math.random());
    _dir.copy(_fwd)
      .addScaledVector(_right, Math.cos(ang) * rad + Math.tan(this.swayX))
      .addScaledVector(_up, Math.sin(ang) * rad + Math.tan(this.swayY))
      .normalize();

    // resolver (Combat se encarga de perdigones, caída y zonas)
    let cdef = def;
    if (def.pellets > 1 && def.pelletSpreadAds != null) {
      cdef = this._sgDef || (this._sgDef = { ...def });
      cdef.pelletSpread = lerp(def.pelletSpread, def.pelletSpreadAds, ads);
    }
    let results = null;
    try {
      results = this.combat ? this.combat.fire(player, cdef, _org, _dir) : null;
    } catch (e) {
      console.error('[weapons] combat.fire', e);
    }
    const first = Array.isArray(results) && results.length ? results[0] : null;
    this._emit('weapon:fire', {
      shooter: player, weaponId: def.id, origin: _org.clone(), dir: _dir.clone(), isPlayer: true,
      hitPoint: first ? first.point : null, ammo: slot.ammo,
    });

    // retroceso
    const pat = recoilPatternAt(def, this.shotIndex);
    const r = def.recoil;
    const mul = (this.shotIndex === 0 ? r.firstShotMul : 1) * lerp(1, r.adsMul, ads) * (this.player.crouched ? r.crouchMul : 1);
    const v = (pat[0] + (Math.random() * 2 - 1) * r.randomV) * mul;
    const h = (pat[1] + (Math.random() * 2 - 1) * r.randomH) * mul;
    player.addRecoil?.(v * DEG, -h * DEG);
    player.addCameraShake?.(r.cameraShake * lerp(1, 0.6, ads));
    this.vm.kick(def, ads, this.crouchW);
    this.shotIndex++;
    this.bloom = Math.min(def.spread.max, this.bloom + lerp(def.spread.perShot, def.spread.perShotAds, ads));

    // efectos
    this._muzzleFX(def, results);
    if (this.autotest) this.autotest.onShot();
    if (this.debugShotHook) this.debugShotHook(this.shotIndex, this);

    // ciclo de corredera / cerrojo
    if (def.class === 'shotgun' && slot.ammo > 0) {
      this.action = { kind: 'pump', t: -def.pumpDelay, dur: def.pumpTime, ejected: false };
      this.nextFire = Math.max(this.nextFire, this.time + def.pumpDelay + def.pumpTime);
    } else if (def.class === 'sniper' && slot.ammo > 0) {
      this.action = { kind: 'bolt', t: -def.boltDelay, dur: def.boltTime, ejected: false };
      this.nextFire = Math.max(this.nextFire, this.time + def.boltDelay + def.boltTime);
    } else if (def.class !== 'shotgun' && def.class !== 'sniper') {
      this._ejectShell(def);
    }
  }

  _muzzleFX(def, results) {
    const fx = this.fx;
    const scoped = this.scopeK > 0.5;
    // fogonazo del viewmodel (no visible con la mira telescópica)
    if (!scoped) this.flash.fire(def.fx.muzzle, lerp(1, 0.55, this.ads));
    // posición de boca en el mundo, en el mismo píxel que la del viewmodel
    this.vm.rig.updateMatrixWorld(true);
    this.vm.nodeWorld('Muzzle', _p);
    this._vmToWorldScreen(_p, _mz);
    if (scoped) {
      // con mira: la boca está bajo el centro de la pantalla
      _mz.copy(_org).addScaledVector(_fwd, 0.9).addScaledVector(_up, -0.08);
    }
    fx.playerMuzzle(_mz, _dir, def.fx.muzzle, (def.fx.smoke ?? 0.6) * (1 - this.ads * 0.6));
    // trazadoras
    this.tracerCount++;
    const every = def.fx.tracerEvery || 3;
    if (this.tracerCount % every === 0 || def.class === 'sniper') {
      const res = Array.isArray(results) ? results : [];
      if (def.pellets > 1) {
        for (let i = 0; i < Math.min(3, res.length); i++) {
          const rr = res[(Math.random() * res.length) | 0];
          if (rr?.point) fx.tracer(_mz, rr.point, 'pellet');
        }
      } else {
        const end = res[0]?.point || _p2.copy(_org).addScaledVector(_dir, Math.min(def.range, 320));
        // la trazadora apunta al mismo destino que la bala
        fx.tracer(_mz, end, def.fx.tracer === 'sniper' ? 'sniper' : 'standard');
      }
    }
  }

  _ejectShell(def) {
    const vm = this.vm;
    if (!vm.model) return;
    vm.rig.updateMatrixWorld(true);
    vm.nodeWorld('Eject', _p);
    vm.rig.getWorldQuaternion(_q);
    const pistol = def.class === 'pistol';
    // velocidad en el espacio del arma: derecha, arriba, algo hacia atrás
    _vel.set(
      (pistol ? 1.2 : 1.7) + Math.random() * 0.9,
      (pistol ? 2.2 : 1.3) + Math.random() * 0.8,
      0.25 + Math.random() * 0.55,
    ).applyQuaternion(_q);
    _vel.add(this.player.velocity);
    // el casquillo sale con su eje a lo largo del cañón (−Z) con algo de giro
    _e.set((Math.random() - 0.5) * 0.4, (Math.random() - 0.5) * 0.4, Math.random() * 6.28);
    _q2.setFromEuler(_e);
    _q.multiply(_q2);
    this.fx.ejectShell(def.fx.shell || 'rifle', _p, _vel, _q);
  }

  // ------------------------------------------------------------------ dispersión
  _updateSpread(dt) {
    const def = this.def;
    const sp = def.spread;
    const p = this.player;
    if (this.time - this.lastShot > sp.recoveryDelay) this.bloom = Math.max(0, this.bloom - sp.recovery * dt);
    const ads = this.ads;
    let s = lerp(sp.hip, sp.ads, ads);
    const move = p.moveSpeed01 ?? 0;
    s += sp.move * move * (1 - ads * 0.75);
    if (sp.adsMove) s += sp.adsMove * move * ads;
    if (!p.onGround) s += sp.air * (1 - ads * 0.5);
    if (p.sliding) s += sp.slide;
    s += this.bloom;
    if (p.crouched && !p.sliding) s *= sp.crouchMul;
    s = Math.min(s, sp.max + sp.air);
    this.spreadDeg = s;
  }

  // ------------------------------------------------------------------ mira / respiración
  _updateScope(dt, ctl) {
    const def = this.def;
    const scopeDef = def.ads.scope;
    const target = scopeDef && this.ads >= (def.ads.scopeIn ?? 0.82) ? 1 : 0;
    this.scopeK = target ? Math.min(1, this.scopeK + dt * 14) : 0;
    const scoped = this.scopeK > 0.5;
    if (scoped !== this._wasScoped) {
      this._wasScoped = scoped;
      this._emit('weapon:scope', { shooter: this.player, weaponId: def.id, scoped, isPlayer: true });
    }
    // respiración
    if (scoped) {
      const wantHold = ctl && this.input.action('holdBreath');
      if (this.breathExhaust > 0) {
        this.breathExhaust -= dt;
        this.holdingBreath = false;
        this.breath = Math.min(1, this.breath + dt / (def.ads.breathRecover || 3));
      } else if (wantHold && this.breath > 0) {
        if (!this.holdingBreath) this._emit('weapon:breath', { holding: true, isPlayer: true });
        this.holdingBreath = true;
        this.breath -= dt / (def.ads.holdBreath || 4.5);
        if (this.breath <= 0) {
          this.breath = 0;
          this.breathExhaust = 1.6;
          this.holdingBreath = false;
          this._emit('weapon:breath', { holding: false, exhausted: true, isPlayer: true });
        }
      } else {
        if (this.holdingBreath) this._emit('weapon:breath', { holding: false, isPlayer: true });
        this.holdingBreath = false;
        this.breath = Math.min(1, this.breath + dt / (def.ads.breathRecover || 3));
      }
    } else {
      this.holdingBreath = false;
      this.breathExhaust = Math.max(0, this.breathExhaust - dt);
      this.breath = Math.min(1, this.breath + dt / 2);
    }
    // balanceo de la mira (la bala sale por el centro de la retícula desplazada)
    const amp = (def.ads.sway || 0) * DEG * this.scopeK * (this.holdingBreath ? 0.1 : this.breathExhaust > 0 ? 1.7 : 1)
      * (1 + (this.player.moveSpeed01 || 0) * 1.5) * (this.player.crouched ? 0.6 : 1);
    const t = this.time;
    const tx = (Math.sin(t * 0.62) * 0.65 + Math.sin(t * 1.43 + 1.1) * 0.35) * amp;
    const ty = (Math.sin(t * 0.94 + 2.0) * 0.6 + Math.sin(t * 1.77 + 0.4) * 0.4) * amp * 0.85;
    this.swayX = damp(this.swayX, tx, 6, dt);
    this.swayY = damp(this.swayY, ty, 6, dt);
    const cam = this.engine.camera;
    const W = window.innerWidth, H = window.innerHeight;
    const th = Math.tan((cam.fov * DEG) / 2);
    const px = (Math.tan(this.swayX) / (th * cam.aspect)) * (W / 2);
    const py = (Math.tan(this.swayY) / th) * (H / 2);
    // pequeño "golpe" de la mira con el retroceso del arma
    const kickY = this.vm.rc.pitch.x * 900 * this.scopeK;
    this.scope.set(this.scopeK, px, py - kickY * 0.15, this.breath, this.holdingBreath);
  }

  _updateWall(dt) {
    const col = this.engine.collision;
    let target = 0;
    if (col?.raycast && (this.engine.time.frame & 1) === 0) {
      this.engine.camera.getWorldDirection(_p2);
      const hit = col.raycast(_camP, _p2, 0.95);
      this._wallTarget = hit ? clamp((0.95 - hit.distance) / 0.5, 0, 1) : 0;
    }
    target = this._wallTarget || 0;
    this.wall = damp(this.wall, target * (1 - this.ads), 10, dt);
  }

  // ------------------------------------------------------------------ acciones
  _switchTo(name) {
    if (!this.slots[name]) return;
    this._cancelAction();
    this.action = { kind: 'holster', t: 0, dur: this.def.holsterTime, to: name };
    this._emit('weapon:holster', { shooter: this.player, weaponId: this.def.id, isPlayer: true });
  }

  /** Recargar, coger el arma que está a los pies y la munición de las que son como las que se llevan. */
  _suelo(dt, ctl) {
    const { input, suelo } = this;
    const a = ctl ? suelo.cerca : null;
    let recarga = ctl && input.actionPressed('reload');
    let coge = false;
    // En el mando los dos usan el mismo botón: un toque recarga y mantenerlo coge el arma. Sin arma cerca, recarga al apretar, como siempre
    const boton = KEYMAP.interact.find((k) => k.startsWith('Pad'));
    if (a) {
      const conMando = boton && input.pressed(boton);
      if (input.actionPressed('interact') && !conMando) coge = true;
      if (conMando) { this._mant = 1e-3; recarga = false; }
    }
    if (this._mant > 0) {
      if (!a || !input.isDown(boton)) { this._mant = 0; recarga = ctl; }
      else if ((this._mant += dt) >= MANTENER) { this._mant = 0; coge = true; }
    }
    if (coge) this._coge(a);
    else if (recarga) this._tryReload();
    if (!ctl || (this.engine.time.frame & 7) !== 0) return;
    for (const o of suelo.lista) {
      const s = o.reserva > 0 && suelo.pisada(o) && this._lleva(o.id);
      const n = s ? Math.min(o.reserva, s.def.reserve - s.reserve) : 0;
      if (!(n > 0)) continue;
      s.reserve += n;
      o.reserva -= n;
      this._emit('weapon:municion', { shooter: this.player, weaponId: o.id, balas: n, isPlayer: true });
    }
  }

  _coge(a) {
    const k = this.action?.kind;
    if (k === 'holster' || k === 'draw' || k === 'knife' || k === 'grenade' || this.mantling) return;
    this._cancelAction();
    this.suelo.espera(a);
    this.action = { kind: 'holster', t: 0, dur: this.def.holsterTime, to: this.current, coge: a };
    this._emit('weapon:holster', { shooter: this.player, weaponId: this.def.id, isPlayer: true });
  }

  /** El cambio, con las manos ya abajo: la del suelo pasa a la mano y la que se llevaba cae delante. */
  _cambia(a) {
    if (!this.suelo.lista.includes(a) || this._lleva(a.id)) return; // ya no está
    const vieja = this.slot;
    this.suelo.quita(a);
    const s = this._slot(WEAPONS[a.id], this.models[a.id]);
    s.ammo = a.balas;
    s.reserve = Math.min(a.reserva, s.def.reserve);
    this.slots[this.current] = s;
    this._tira(vieja, 1.5);
    this._emit('weapon:recoge', { shooter: this.player, weaponId: a.id, deja: vieja.def.id, isPlayer: true });
  }

  /** Suelta un arma delante del jugador, sin atravesar una pared. */
  _tira(slot, fuerza) {
    const p = this.player, yaw = p.yaw + (Math.random() - 0.5) * 0.5;
    _dir.set(-Math.sin(yaw), 0, -Math.cos(yaw));
    _org.copy(p.eyePosition);
    _org.y -= 0.45;
    const g = this.engine.collision?.raycast?.(_org, _dir, 0.65, { solid: true });
    _p.copy(_org).addScaledVector(_dir, g ? Math.max(0, g.distance - 0.25) : 0.4);
    _vel.copy(_dir).multiplyScalar(g ? 0 : fuerza).addScaledVector(p.velocity, 0.5);
    _vel.y = 0.9;
    this.suelo.deja({ id: slot.def.id, balas: slot.ammo, reserva: slot.reserve, origen: _p, vel: _vel, yaw });
  }

  _tryReload() {
    const slot = this.slot;
    const def = slot.def;
    if (this.action && this.action.kind !== 'inspect' && this.action.kind !== 'pump' && this.action.kind !== 'bolt') return;
    const cap = def.magSize + (def.chamber && slot.ammo > 0 ? 1 : 0);
    if (slot.ammo >= cap || slot.reserve <= 0) return;
    const empty = slot.ammo === 0;
    const R = def.reload;
    if (R.style === 'shells') {
      this.action = { kind: 'sgStart', t: 0, dur: R.start, empty, interrupt: false };
    } else if (R.style === 'boltmag') {
      const S = empty ? R.empty : R.tactical;
      this.action = { kind: 'boltmag', t: 0, dur: S.time, stages: S, empty, emitted: {} };
    } else {
      const S = empty ? R.empty : R.tactical;
      this.action = { kind: 'reload', t: 0, dur: S.time, stages: S, empty, style: R.style, emitted: {} };
    }
    this._emit('weapon:reload', { shooter: this.player, weaponId: def.id, stage: 'start', empty, isPlayer: true });
  }

  _refill(n = Infinity) {
    const slot = this.slot;
    const def = slot.def;
    const cap = def.magSize + (def.chamber && slot.ammo > 0 && n === Infinity && !this.action?.empty ? 1 : 0);
    const need = Math.max(0, Math.min(n, cap - slot.ammo));
    const take = Math.min(need, slot.reserve);
    slot.ammo += take;
    slot.reserve -= take;
    return take;
  }

  _startKnife() {
    const a = this.action;
    if (a && (a.kind === 'knife' || a.kind === 'grenade')) return;
    this._cancelAction();
    this.action = { kind: 'knife', t: 0, dur: KNIFE.time, hit: false };
    this.adsRaw = 0;
    this._emit('weapon:melee', { shooter: this.player, weaponId: 'knife', stage: 'swing', isPlayer: true, sound: KNIFE.sounds.swing });
  }

  _knifeHit() {
    const player = this.player;
    const cam = this.engine.camera;
    cam.getWorldPosition(_org);
    cam.getWorldQuaternion(_q);
    let best = null;
    const offs = [[0, 0], [0.06, 0], [-0.06, 0], [0, -0.06], [0, 0.05], [0.12, -0.04], [-0.12, -0.04]];
    // primero, el rayo por la punta de la hoja (Blade → Tip): el impacto sale de donde se ve el cuchillo
    const tip = this.vm.knifeTipNDC?.(_ndc);
    const tipRay = tip && Math.abs(tip.x) < 0.6 && Math.abs(tip.y) < 0.6;
    for (let i = tipRay ? -1 : 0; i < offs.length; i++) {
      if (i < 0) _dir.set(tip.x, tip.y, 0.5).unproject(cam).sub(_org).normalize();
      else _dir.set(offs[i][0], offs[i][1], -1).normalize().applyQuaternion(_q);
      const hit = this.combat?.hitscan ? this.combat.hitscan(_org, _dir, KNIFE.lunge, { shooter: player }) : null;
      if (hit && hit.kind === 'entity') { best = hit; best.dir = _dir.clone(); break; }
      if (hit && !best && hit.distance < KNIFE.range) { best = hit; best.dir = _dir.clone(); }
    }
    if (!best) return;
    if (best.kind === 'entity' && best.entity && this.combat?.applyDamage) {
      this.combat.applyDamage(player, best.entity, KNIFE.damage, { weaponId: 'knife', zone: best.zone || 'torso', point: best.point, dir: best.dir, distance: best.distance });
      this.vm.rc.roll.kick(-4 * DEG);
      player.addCameraShake?.(0.12);
      this._emit('weapon:melee', { shooter: player, weaponId: 'knife', stage: 'hit', target: best.entity, isPlayer: true, sound: KNIFE.sounds.hit });
    } else if (best.kind === 'world') {
      this._emit('impact', { point: best.point, normal: best.normal, surface: best.surface, weaponId: 'knife', shooter: player, dir: best.dir });
      this.vm.rc.pitch.kick(-3 * DEG);
      player.addCameraShake?.(0.08);
      this._emit('weapon:melee', { shooter: player, weaponId: 'knife', stage: 'hitWorld', surface: best.surface, isPlayer: true, sound: KNIFE.sounds.hitWorld });
    }
  }

  _startGrenade() {
    if (this.grenadeCount <= 0) {
      this._emit('weapon:dryfire', { shooter: this.player, weaponId: 'frag', isPlayer: true });
      return;
    }
    const a = this.action;
    if (a && (a.kind === 'knife' || a.kind === 'grenade')) return;
    this._cancelAction();
    this.adsRaw = 0;
    // el evento grenade:pin (sonido) sale en FRAG.pinPullAt, cuando el índice izquierdo saca el pasador
    this.action = { kind: 'grenade', phase: 'pin', t: 0, cook: 0, thrown: false, pinned: false };
  }

  _throwGrenade(fuseLeft) {
    const player = this.player;
    const cam = this.engine.camera;
    cam.getWorldPosition(_org);
    cam.getWorldQuaternion(_q);
    _fwd.set(0, 0, -1).applyQuaternion(_q);
    _right.set(1, 0, 0).applyQuaternion(_q);
    // punto de salida: a 0,45 m en la dirección en la que se ve la granada del viewmodel (si no, delante y un
    // poco a la izquierda); si hay pared, se queda antes
    const ndc = this.vm.grenadeNDC?.(_ndc);
    if (ndc && Math.abs(ndc.x) < 1.2 && Math.abs(ndc.y) < 1.2) {
      _dir.set(ndc.x, ndc.y, 0.5).unproject(cam).sub(_org).normalize();
      _p.copy(_org).addScaledVector(_dir, 0.45);
    } else {
      _p.copy(_org).addScaledVector(_fwd, 0.45).addScaledVector(_right, -0.12);
      _p.y += 0.05;
    }
    _p2.copy(_p).sub(_org);
    const len = _p2.length();
    _p2.divideScalar(len);
    const block = this.engine.collision?.raycast ? this.engine.collision.raycast(_org, _p2, len + 0.1, { solid: true }) : null;
    if (block) _p.copy(_org).addScaledVector(_p2, Math.max(0.05, block.distance - 0.15));
    // velocidad: hacia donde mira + algo de elevación + inercia del jugador
    _dir.copy(_fwd);
    _dir.y += FRAG.throwUp;
    _dir.normalize();
    _vel.copy(_dir).multiplyScalar(FRAG.throwSpeed).addScaledVector(player.velocity, 0.6);
    const g = this.grenades.throw({ thrower: player, origin: _p, velocity: _vel, fuse: fuseLeft, isPlayer: true });
    this.grenadeCount = Math.max(0, this.grenadeCount - 1);
    this._emit('grenade:throw', { position: _p.clone(), velocity: _vel.clone(), thrower: player, isPlayer: true, fuse: fuseLeft, grenade: g, sound: FRAG.sounds.throw });
  }

  _updateAction(dt, fireDown, firePressed) {
    const a = this.action;
    if (!a) return;
    const def = this.def;
    const slot = this.slot;
    const player = this.player;
    a.t += dt;

    switch (a.kind) {
      case 'draw':
        if (a.t >= a.dur) this.action = null;
        break;
      case 'holster':
        if (a.t >= a.dur) {
          if (a.coge) this._cambia(a.coge);
          this._setActive(a.to);
          this._emit('weapon:switch', { shooter: player, weaponId: this.def.id, isPlayer: true });
          this._startDraw(false);
        }
        break;
      case 'inspect':
        if (a.t >= a.dur || this.player.sprinting) this.action = null;
        break;
      case 'pump':
      case 'bolt': {
        if (!a.ejected && a.t >= (a.kind === 'pump' ? 0.24 : 0.45 * (a.dur / 1.05))) {
          a.ejected = true;
          this._ejectShell(def);
          this._emit('weapon:cycle', { shooter: player, weaponId: def.id, kind: a.kind, isPlayer: true, sound: a.kind === 'pump' ? def.sounds.pump : def.sounds.bolt });
        }
        if (a.t >= a.dur) this.action = null;
        break;
      }
      case 'reload':
      case 'boltmag': {
        const S = a.stages;
        const em = a.emitted;
        const stageList = a.kind === 'boltmag' ? ['bolt', 'magOut', 'magIn', 'boltClose'] : ['magOut', 'magIn', 'bolt'];
        for (const st of stageList) {
          if (S[st] != null && !em[st] && a.t >= S[st]) {
            em[st] = true;
            if (st === 'magIn') this._refill();
            const stage = st === 'boltClose' ? 'bolt' : st;
            this._emit('weapon:reload', { shooter: player, weaponId: def.id, stage, sub: st, empty: a.empty, isPlayer: true, sound: def.sounds[stage === 'bolt' ? 'bolt' : st] });
          }
        }
        if (a.t >= a.dur) {
          if (!em.magIn) this._refill();
          this.action = null;
          this._emit('weapon:reload', { shooter: player, weaponId: def.id, stage: 'end', isPlayer: true });
        }
        break;
      }
      case 'sgStart':
        if (firePressed && slot.ammo > 0) a.interrupt = true;
        if (a.t >= a.dur) {
          if (a.interrupt) this.action = { kind: 'sgEnd', t: 0, dur: def.reload.end * 0.7, pump: false };
          else this.action = { kind: 'sgShell', t: 0, dur: def.reload.perShell, inserted: false, empty: a.empty };
        }
        break;
      case 'sgShell': {
        if (firePressed && slot.ammo > 0) a.interrupt = true;
        if (!a.inserted && a.t >= def.reload.shellInsert) {
          a.inserted = true;
          this._refill(1);
          this._emit('weapon:reload', { shooter: player, weaponId: def.id, stage: 'magIn', shell: true, isPlayer: true, sound: def.sounds.shellIn });
        }
        if (a.interrupt && a.t < def.reload.shellInsert - 0.06) {
          // abortar este cartucho y salir ya
          this.action = { kind: 'sgEnd', t: 0, dur: def.reload.end * 0.7, pump: a.empty && slot.ammo > 0 };
          break;
        }
        if (a.t >= a.dur) {
          const full = slot.ammo >= def.magSize || slot.reserve <= 0;
          if (full || a.interrupt) {
            const pump = a.empty;
            this.action = { kind: 'sgEnd', t: 0, dur: def.reload.end + (pump ? def.reload.endPump : 0), pump };
          } else {
            this.action = { kind: 'sgShell', t: 0, dur: def.reload.perShell, inserted: false, empty: a.empty };
          }
        }
        break;
      }
      case 'sgEnd':
        if (a.pump && !a.cycled && a.t >= (def.reload.endPumpSfx ?? 0.54)) {
          a.cycled = true;
          this._emit('weapon:reload', { shooter: player, weaponId: def.id, stage: 'bolt', isPlayer: true, sound: def.sounds.pump });
        }
        if (a.t >= a.dur) {
          this.action = null;
          this._emit('weapon:reload', { shooter: player, weaponId: def.id, stage: 'end', isPlayer: true });
        }
        break;
      case 'knife':
        if (!a.hit && a.t >= KNIFE.hitTime) {
          a.hit = true;
          this._knifeHit();
        }
        if (a.t >= a.dur) this.action = null;
        break;
      case 'grenade': {
        const G = FRAG;
        const gDown = this.input.action('grenade');
        if (a.phase === 'pin') {
          if (!a.pinned && a.t >= (G.pinPullAt ?? 0)) {
            a.pinned = true;
            this._emit('grenade:pin', { shooter: player, isPlayer: true, sound: G.sounds.pin });
          }
          if (a.t >= G.pinTime) {
            a.phase = gDown ? 'cook' : 'throw';
            a.t = 0;
            a.cookStart = this.time;
          }
        } else if (a.phase === 'cook') {
          a.cook = this.time - a.cookStart;
          if (a.cook >= G.fuse - 0.05) {
            // ¡explota en la mano!
            this._throwGrenade(0.01);
            this.action = { kind: 'grenade', phase: 'recover', t: 0, cook: 0, inHand: true };
          } else if (!gDown) {
            a.phase = 'throw';
            a.t = 0;
          }
        } else if (a.phase === 'throw') {
          if (!a.thrown && a.t >= G.throwTime * 0.6) {
            a.thrown = true;
            const cooked = a.cookStart != null ? this.time - a.cookStart : 0;
            this._throwGrenade(Math.max(0.05, G.fuse - cooked));
          }
          if (a.t >= G.throwTime) {
            a.phase = 'recover';
            a.t = 0;
          }
        } else if (a.phase === 'recover') {
          if (a.t >= G.recoverTime) this.action = null;
        }
        break;
      }
      default:
        if (a.dur && a.t >= a.dur) this.action = null;
    }
  }

  // ------------------------------------------------------------------ estado para el HUD
  _updateState() {
    const s = this.state;
    const slot = this.slot;
    if (!slot) return;
    const def = slot.def;
    const a = this.action;
    s.weaponId = def.id;
    s.name = def.name;
    s.type = def.type;
    s.slot = this.current;
    s.ammo = slot.ammo;
    s.magSize = def.magSize;
    s.reserve = slot.reserve;
    s.fireMode = slot.fireMode;
    const reloading = !!a && (a.kind === 'reload' || a.kind === 'boltmag' || a.kind === 'sgStart' || a.kind === 'sgShell' || a.kind === 'sgEnd');
    s.reloading = reloading;
    s.reloadProgress = reloading && a.dur ? clamp(a.t / a.dur, 0, 1) : 0;
    s.ads = this.ads;
    s.scoped = this.scopeK > 0.5;
    s.grenades = this.grenadeCount;
    s.spreadDeg = this.spreadDeg;
    s.spread = this.spreadDeg * DEG;
    s.sprint = this.sprintW;
    s.switching = !!a && (a.kind === 'holster' || a.kind === 'draw');
    s.inspecting = !!a && a.kind === 'inspect';
    s.knife = !!a && a.kind === 'knife';
    s.cooking = a && a.kind === 'grenade' && a.phase === 'cook' ? clamp(a.cook / FRAG.fuse, 0, 1) : 0;
    s.mantle = this.mantleW || 0;
    s.crosshair = clamp(1 - this.ads * 1.6, 0, 1) * clamp(1 - this.sprintW * 1.5, 0, 1) * clamp(1 - s.mantle * 2, 0, 1) * (s.knife ? 0.4 : 1);
    s.lowAmmo = slot.ammo > 0 && slot.ammo <= Math.ceil(def.magSize * 0.3);
    s.noAmmo = slot.ammo === 0;
    s.breath = this.breath;
    s.holdingBreath = this.holdingBreath;
    s.action = a ? a.kind : null;
    const suelo = this.player.alive && !this.matchOver && !(a?.coge) ? this.suelo.cerca : null;
    s.coge = suelo ? suelo.id : null; // la que se puede coger ahora
    s.cogiendo = suelo ? clamp(this._mant / MANTENER, 0, 1) : 0;
    s.ready = this.ready;
    const p = this.slots.primary, q = this.slots.secondary;
    s.primary = p ? { id: p.def.id, name: p.def.name, ammo: p.ammo, reserve: p.reserve } : null;
    s.secondary = q ? { id: q.def.id, name: q.def.name, ammo: q.ammo, reserve: q.reserve } : null;
    s.liveGrenades = this.grenades.active;
  }

  dispose() {
    for (const off of this._offs) off();
    this._offs = [];
    this.flash.dispose();
    this.vm.dispose();
    for (const o of [this.vm.root, ...Object.values(this.models).map((m) => m.holder)]) sueltaArma(o);
    this.grenades.dispose();
    this.suelo.dispose();
    this.scope.dispose();
    if (this._ownsFx) this.fx.dispose();
    const engine = this.engine;
    engine.setWorldFov(engine.baseFov || engine.settings?.fov || 80);
    engine.setViewmodelFov(engine.settings?.vmFov || 56);
    if (this.player) {
      this.player.adsFactor = 0;
      this.player.sprintBlocked = false;
      this.player.speedMultiplier = 1;
    }
    this.autotest?.dispose?.();
  }
}

export function createWeaponSystem(opts) {
  return new WeaponSystem(opts);
}

export { WEAPONS };
