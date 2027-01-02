// Jugador en primera persona: movimiento (andar, esprint, agacharse, deslizar, saltar),
// cámara (bob, roll, aterrizaje, temblor, retroceso), salud con regeneración e hitboxes.
import * as THREE from 'three/webgpu';
import { PLAYER_CONST as P, URLP } from '../config.js';
import { slopeFactor } from '../physics/CollisionWorld.js';

const BASE_SENS = 0.0022; // rad por píxel con sensibilidad 1.0
// Mirar con la palanca del mando a tope, en rad/s con sensibilidad 1; manteniéndola, los giros largos ganan TOPE_MAS
const PAD_YAW = THREE.MathUtils.degToRad(200);
const PAD_PITCH = THREE.MathUtils.degToRad(130);
const TOPE_MAS = 0.45;
const _fwd = new THREE.Vector3();
const _right = new THREE.Vector3();
const _wish = new THREE.Vector3();
const _v = new THREE.Vector3();
const _euler = new THREE.Euler(0, 0, 0, 'YXZ');
const _mo = new THREE.Vector3();
const _md = new THREE.Vector3();
const _DOWN = new THREE.Vector3(0, -1, 0);
// Saltar obstáculos (mantle): alturas de borde admitidas sobre los pies
const MANTLE_MIN = 0.45;
const MANTLE_MAX = 1.65;

function damp(a, b, lambda, dt) {
  return a + (b - a) * (1 - Math.exp(-lambda * dt));
}

export class Player {
  constructor({ engine, collision, bus, team = 'A', name = 'Tú' }) {
    this.engine = engine;
    this.collision = collision;
    this.bus = bus;
    this.input = engine.input;
    this.mando = engine.mando || null;
    this.ayuda = null; // ayuda a la puntería con mando (AyudaPunteria.js); la pone main.js
    this._tope = 0; // s con la palanca de mirar a tope
    this._corre = false; // corriendo con el mando sin tener que mantener el botón
    this.camera = engine.camera;
    this.priority = 10;

    // Contrato de entidad
    this.id = 'player';
    this.isPlayer = true;
    this.team = team;
    this.name = name;
    this.alive = false;
    this.position = new THREE.Vector3();
    this.velocity = new THREE.Vector3();
    this.eyePosition = new THREE.Vector3();
    this.boundsCenter = new THREE.Vector3();
    this.health = P.maxHealth;
    this.maxHealth = P.maxHealth;
    this.kills = 0;
    this.deaths = 0;
    this.score = 0;
    this.assists = 0;

    // Estado de movimiento
    this.yaw = 0;
    this.pitch = 0;
    this.height = P.height;
    this.radius = P.radius;
    this.crouched = false;
    this.crouchAmount = 0;
    this.sliding = false;
    this.slideTimer = 0;
    this.slideDir = new THREE.Vector3();
    this.mantling = null; // { t, dur, from: Vector3, top: Vector3, end: Vector3, crouch }
    this.onGround = false;
    this.state = 'walk';
    this.sprinting = false;
    this.moveSpeed01 = 0;
    this.speedMultiplier = 1; // lo ajusta el arma (peso)
    this.adsFactor = 0; // 0..1, lo ajusta el arma
    this.sprintBlocked = false; // lo ajusta el arma (disparando, recargando...)
    this.controlsEnabled = true;
    this.invulnerableUntil = 0;
    this.lastDamageTime = -100;
    this.lastShotTime = -100;
    this.lastKiller = null;

    // Cámara
    this.bobPhase = 0;
    this.bobAmount = 0;
    this.landDip = 0;
    this.landDipVel = 0;
    this.groundNormal = new THREE.Vector3(0, 1, 0);
    this.eyeLag = 0; // m: lo que el ojo va por detrás de un escalón
    this.roll = 0;
    this.trauma = 0;
    this._shakeT = 0;
    this.deathT = 0;

    // Retroceso
    this._recoilPending = new THREE.Vector2();
    this._recoilAccum = 0;
    this._recoilYawAccum = 0;
    this._lastRecoilTime = -100;

    this._stepDist = 0;
    this._sunCheck = 0;
    this._sunTarget = 1;
    this._ambTarget = 1; // luz ambiente en los ojos (sonda del lightmap): oscurece el arma dentro de los edificios
    this._wasOnGround = false;
    this._airVy = 0;

    this._hitboxes = [
      { zone: 'head', type: 'sphere', center: new THREE.Vector3(), radius: 0.14 },
      { zone: 'torso', type: 'capsule', a: new THREE.Vector3(), b: new THREE.Vector3(), radius: 0.25 },
      { zone: 'leg', type: 'capsule', a: new THREE.Vector3(), b: new THREE.Vector3(), radius: 0.17 },
    ];

    // Modos de depuración
    this.freecam = URLP.has('freecam');
    this.fixedCam = null;
    if (URLP.has('cam')) {
      const c = URLP.get('cam').split(',').map(Number);
      if (c.length >= 3 && c.every((x) => Number.isFinite(x))) {
        this.fixedCam = { x: c[0], y: c[1], z: c[2], yaw: THREE.MathUtils.degToRad(c[3] || 0), pitch: THREE.MathUtils.degToRad(c[4] || 0) };
      }
    }
  }

  // ------------------------------------------------------------------ contrato
  respawn(position, yaw = 0) {
    this.position.copy(position);
    this.velocity.set(0, 0, 0);
    this.yaw = yaw;
    this.pitch = 0;
    this.health = this.maxHealth;
    this.alive = true;
    this.crouched = false;
    this.crouchAmount = 0;
    this.sliding = false;
    this.hondo = 0;
    this.height = P.height;
    this.eyeLag = 0;
    this.groundNormal.set(0, 1, 0);
    this.deathT = 0;
    this.trauma = 0;
    this._recoilPending.set(0, 0);
    this._recoilAccum = 0;
    this.invulnerableUntil = this.engine.time.elapsed + 1.5;
    this.lastKiller = null;
    this.mantling = null;
    this._corre = false;
    this.mando?.sueltaAlternado();
    this.ayuda?.olvida();
    this._deathFov = null;
    this._deathLosT = 0;
    this._killerVisible = false;
    this.engine.setWorldFov(this.engine.baseFov);
    this._updateDerived();
    this.bus.emit('player:spawn', { player: this });
  }

  spawn(position, yaw) {
    this.respawn(position, yaw);
  }

  takeDamage(amount, info = {}) {
    if (!this.alive) return { killed: false };
    if (this.engine.time.elapsed < this.invulnerableUntil && !info.explosive) amount *= 0.25;
    this.health -= amount;
    this.lastDamageTime = this.engine.time.elapsed;
    this.addCameraShake(Math.min(0.35, 0.08 + amount / 160));
    this.bus.emit('player:damaged', {
      amount,
      fromPosition: info.attacker?.position ? info.attacker.position.clone() : null,
      attacker: info.attacker || null,
      zone: info.zone,
      explosive: !!info.explosive,
    });
    if (this.health <= 0) {
      this.health = 0;
      this.alive = false;
      this.deaths++;
      this.lastKiller = info.attacker || null;
      this.deathT = 0;
      this.bus.emit('player:death', { player: this, killer: info.attacker || null, weaponId: info.weaponId, headshot: !!info.headshot });
      return { killed: true };
    }
    return { killed: false };
  }

  getHitboxes() {
    return this._hitboxes;
  }

  addRecoil(pitchRad, yawRad = 0) {
    this._recoilPending.x += pitchRad;
    this._recoilPending.y += yawRad;
    this._lastRecoilTime = this.engine.time.elapsed;
  }

  addCameraShake(amount) {
    this.trauma = Math.min(1, this.trauma + amount);
  }

  // ------------------------------------------------------------------ update
  update(dt) {
    if (this.fixedCam) {
      const c = this.fixedCam;
      this.camera.position.set(c.x, c.y, c.z);
      _euler.set(c.pitch, c.yaw, 0);
      this.camera.quaternion.setFromEuler(_euler);
      this.eyePosition.copy(this.camera.position);
      this._updateSun(dt, true);
      return;
    }
    if (this.freecam) {
      this._updateFreecam(dt);
      this._updateSun(dt, true);
      return;
    }
    if (!this.alive) {
      this._updateDeathCam(dt);
      return;
    }
    if (dt <= 0) return;

    this._look(dt);
    this._move(dt);
    this._regen(dt);
    this._updateDerived();
    this._updateCamera(dt);
    this._updateSun(dt, false);
  }

  _look(dt) {
    const input = this.input;
    const d = input.consumeMouseDelta();
    if (!this.controlsEnabled) return;
    const s = this.engine.settings;
    const sens = BASE_SENS * s.sensitivity * (1 - this.adsFactor * (1 - s.adsSensitivity));
    const zoomScale = this.engine.camera.fov / this.engine.baseFov; // la sensibilidad escala con el zoom
    const k = sens * (this.adsFactor > 0.01 ? Math.max(0.25, zoomScale) : 1);
    let dyaw = -d.x * k;
    let dpitch = -d.y * k * (s.invertY ? -1 : 1);
    if (this.mando?.conectado) {
      const g = this._lookPad(dt, zoomScale);
      dyaw += g.yaw;
      dpitch += g.pitch;
    }
    this.yaw += dyaw;
    this.pitch += dpitch;
    // Si el jugador compensa el retroceso hacia abajo, se reduce lo que hay que recuperar
    if (dpitch < 0 && this._recoilAccum > 0) this._recoilAccum = Math.max(0, this._recoilAccum + dpitch);

    // Aplicar retroceso pendiente rápidamente (~50 ms)
    const kk = Math.min(1, dt * 22);
    const rp = this._recoilPending.x * kk;
    const ry = this._recoilPending.y * kk;
    this.pitch += rp;
    this.yaw += ry;
    this._recoilPending.x -= rp;
    this._recoilPending.y -= ry;
    this._recoilAccum += rp;

    // Recuperación parcial cuando se deja de disparar
    const since = this.engine.time.elapsed - this._lastRecoilTime;
    if (since > 0.12 && this._recoilAccum > 0) {
      const rec = this._recoilAccum * Math.min(1, dt * 7) * 0.75;
      this.pitch -= rec;
      this._recoilAccum -= rec / 0.75;
      if (this._recoilAccum < 1e-4) this._recoilAccum = 0;
    }
    const lim = THREE.MathUtils.degToRad(88);
    this.pitch = THREE.MathUtils.clamp(this.pitch, -lim, lim);
  }

  /** Giro de este fotograma con la palanca del mando: velocidad por tiempo, así que no depende de las imágenes por segundo. */
  _lookPad(dt, zoomScale) {
    const m = this.mando, { x, y } = m.mira, s = m.ajustes, f = Math.hypot(x, y), g = (this._giro ??= { yaw: 0, pitch: 0 });
    const sens = (1 - this.adsFactor * (1 - s.adsSens)) * (this.adsFactor > 0.01 ? Math.max(0.25, zoomScale) : 1);
    // a tope un rato, gira más: para darse la vuelta. Apuntando, no
    this._tope = f > 0.95 && Math.abs(x) > 0.8 ? this._tope + dt : 0;
    const mas = 1 + TOPE_MAS * Math.min(1, Math.max(0, (this._tope - 0.12) / 0.3)) * (1 - this.adsFactor);
    g.yaw = -x * PAD_YAW * s.sensX * sens * mas * dt;
    g.pitch = y * PAD_PITCH * s.sensY * sens * (s.invertirY ? -1 : 1) * dt;
    const a = this.ayuda;
    if (a) {
      const o = (this._pide ??= { mirando: 0, andando: 0, gira: 0, apunta: false, telescopica: false });
      o.mirando = f;
      o.gira = -x;
      o.andando = Math.hypot(m.mueve.x, m.mueve.y);
      o.apunta = this.input.action('ads');
      o.telescopica = this.engine.camera.fov < this.engine.baseFov * 0.5;
      a.update(dt, o);
      g.yaw = g.yaw * a.freno + a.yaw;
      g.pitch = g.pitch * a.freno + a.pitch;
    }
    return g;
  }

  _move(dt) {
    const input = this.input;
    const ctl = this.controlsEnabled;
    if (this.mantling) { this._updateMantle(dt); return; }
    let fwdIn = ctl ? (input.action('forward') ? 1 : 0) - (input.action('back') ? 1 : 0) : 0;
    let rightIn = ctl ? (input.action('right') ? 1 : 0) - (input.action('left') ? 1 : 0) : 0;
    // Palanca del mando: dirección libre y velocidad según cuánto se empuje. Si se pulsa alguna tecla de andar, mandan las teclas
    const pad = ctl && !fwdIn && !rightIn ? this.mando?.mueve : null;
    const empuje = pad ? Math.min(1, Math.hypot(pad.x, pad.y) * 1.03) : 0;
    if (empuje > 0) { fwdIn = pad.y; rightIn = pad.x; } else if (pad) this._corre = false; // ha soltado la palanca
    _fwd.set(-Math.sin(this.yaw), 0, -Math.cos(this.yaw));
    _right.set(Math.cos(this.yaw), 0, -Math.sin(this.yaw));
    _wish.set(0, 0, 0).addScaledVector(_fwd, fwdIn).addScaledVector(_right, rightIn);
    const hasInput = _wish.lengthSq() > 0;
    if (hasInput) _wish.normalize();

    // Metros de agua sobre los pies. En el aire cuenta la de donde se saltó: saltando no se cruza más deprisa
    const agua = this.collision.agua;
    if (!agua) this.hondo = 0;
    else if (this.onGround) this.hondo = agua.hondo(this.position.x, this.position.y, this.position.z);
    const vadea = this.hondo > 0.45; // por el muslo: ni agacharse, que se quedaría bajo el agua

    // Agacharse (C alterna, Ctrl mantiene) y deslizar
    const crouchPressed = ctl && !vadea && input.actionPressed('crouch');
    if (vadea && this.crouched && !this.sliding && this.collision.capsuleFits(this.position, this.radius, P.height)) this.crouched = false;
    if (crouchPressed) {
      if (this.sprinting && this.onGround && !this.sliding && this.hondo <= 0.1) {
        this._startSlide();
      } else if (this.sliding) {
        this.sliding = false;
      } else {
        this.crouched = !this.crouched;
        if (!this.crouched && !this.collision.capsuleFits(this.position, this.radius, P.height)) this.crouched = true;
      }
    }
    if (ctl && !vadea && input.isDown('ControlLeft') && !this.sliding && !this.crouched && !this.sprinting) this.crouched = true;
    if (ctl && input.released('ControlLeft') && this.crouched && !this.sliding) {
      if (this.collision.capsuleFits(this.position, this.radius, P.height)) this.crouched = false;
    }

    // Esprint
    const wantSprint = ctl && (empuje > 0 ? this._correPad(pad, empuje) : input.action('sprint') && fwdIn > 0) && !this.crouched && !this.sliding && !this.sprintBlocked && this.adsFactor < 0.35;
    this.sprinting = wantSprint && this.onGround ? true : (this.sprinting && wantSprint);

    // Saltar obstáculos: con salto delante de un borde (en el suelo o en el aire subiendo hacia él)
    const jumpPressed = ctl && input.actionPressed('jump');
    if (ctl && (jumpPressed || (!this.onGround && input.action('jump') && fwdIn > 0)) && this._tryMantle()) return;

    // Salto
    if (jumpPressed && this.onGround) {
      if (this.crouched && !this.sliding) {
        if (this.collision.capsuleFits(this.position, this.radius, P.height)) this.crouched = false;
      } else {
        this.velocity.y = Math.sqrt(2 * P.gravity * P.jumpHeight);
        this.onGround = false;
        if (this.sliding) { this.sliding = false; this.crouched = false; }
        this.bus.emit('player:jump', { player: this });
      }
    }

    // Altura de la cápsula
    const targetCrouch = this.crouched || this.sliding ? 1 : 0;
    this.crouchAmount = damp(this.crouchAmount, targetCrouch, 12, dt);
    this.height = THREE.MathUtils.lerp(P.height, P.crouchHeight, this.crouchAmount);

    // Velocidad objetivo
    let speed = P.walkSpeed;
    if (this.sprinting) speed = P.sprintSpeed;
    else if (this.crouched) speed = P.crouchSpeed;
    speed = THREE.MathUtils.lerp(speed, Math.min(speed, P.adsSpeed), this.adsFactor);
    speed *= this.speedMultiplier;
    if (this.hondo > 0) speed *= agua.freno(this.hondo);
    if (empuje > 0) speed *= (this.sprinting ? 1 : empuje) * (1 - 0.15 * Math.min(1, Math.max(0, (-fwdIn / empuje) * 1.4142)));
    else if (fwdIn < 0) speed *= 0.85;

    const hv = _v.set(this.velocity.x, 0, this.velocity.z);
    if (this.sliding) {
      this.slideTimer -= this.hondo > 0.1 ? dt * 3 : dt;
      const k = Math.max(0, this.slideTimer / P.slideTime);
      const slideSpeed = THREE.MathUtils.lerp(P.crouchSpeed, P.slideSpeed, k * k);
      const steer = _wish.lengthSq() > 0 ? _wish : this.slideDir;
      this.slideDir.lerp(steer, Math.min(1, dt * 1.5)).normalize();
      hv.copy(this.slideDir).multiplyScalar(slideSpeed);
      if (this.slideTimer <= 0 || !this.onGround) {
        this.sliding = false;
        this.crouched = true;
      }
    } else if (this.onGround) {
      if (hasInput) speed *= slopeFactor(this.groundNormal, _wish.x, _wish.z);
      const target = _wish.clone().multiplyScalar(hasInput ? speed : 0);
      const accel = hasInput ? 14 : P.groundFriction;
      hv.x = damp(hv.x, target.x, accel, dt);
      hv.z = damp(hv.z, target.z, accel, dt);
    } else {
      // Control aéreo limitado
      const target = _wish.clone().multiplyScalar(speed);
      if (hasInput) {
        hv.x = damp(hv.x, target.x, 14 * P.airControl, dt);
        hv.z = damp(hv.z, target.z, 14 * P.airControl, dt);
      }
    }
    this.velocity.x = hv.x;
    this.velocity.z = hv.z;

    // Gravedad
    if (this.onGround && this.velocity.y <= 0) this.velocity.y = -2.0;
    else this.velocity.y -= P.gravity * dt;
    this.velocity.y = Math.max(this.velocity.y, -40);
    const vyBefore = this.velocity.y;

    const wasOnGround = this.onGround;
    const { x: x0, y: y0, z: z0 } = this.position;
    const res = this.collision.moveCharacter(this.position, this.velocity, dt, {
      radius: this.radius,
      height: this.height,
      substeps: 4,
      wasOnGround,
      stepHeight: P.stepHeight,
    });
    this.onGround = res.onGround;
    // Escalones: el ojo reparte en unos 0,15 s el salto de altura que la pendiente no explica
    this.eyeLag *= Math.exp(-dt * 13);
    if (wasOnGround && this.onGround) {
      const n = res.groundNormal;
      const jump = this.position.y - y0 + (n.x * (this.position.x - x0) + n.z * (this.position.z - z0)) / Math.max(n.y, 0.3);
      if (Math.abs(jump) > 0.004) this.eyeLag = THREE.MathUtils.clamp(this.eyeLag - jump, -0.3, 0.3);
    }
    if (this.onGround) this.groundNormal.lerp(res.groundNormal, 1 - Math.exp(-dt * 14)).normalize();
    if (!wasOnGround && !this.onGround) this._airVy = Math.min(this._airVy, vyBefore);
    if (!wasOnGround && this.onGround) {
      const impact = -Math.min(this._airVy, vyBefore);
      if (impact > 2.5) {
        this.landDipVel -= Math.min(2.2, impact * 0.16);
        this.bus.emit('land', { entity: this, position: this.position.clone(), impactSpeed: impact, isPlayer: true });
        if (impact > 13) {
          // Daño por caída
          this.takeDamage((impact - 13) * 9, { attacker: this, weaponId: 'fall' });
        }
      }
      this._airVy = 0;
    }
    if (this.onGround) this._airVy = 0;

    // Fuera del mapa: matar y reaparecer
    if (this.position.y < Math.min(-30, (this.engine.world?.bounds?.min.y ?? 0) - 10)) this.takeDamage(1000, { attacker: this, weaponId: 'fall' });

    // Estado y pasos
    const hspeed = Math.hypot(this.velocity.x, this.velocity.z);
    this.moveSpeed01 = Math.min(1, hspeed / P.sprintSpeed);
    this.state = !this.onGround ? 'air' : this.sliding ? 'slide' : this.sprinting ? 'sprint' : this.crouched ? 'crouch' : 'walk';
    if (this.onGround && hspeed > 0.6 && !this.sliding) {
      this._stepDist += hspeed * dt;
      const stride = this.sprinting ? 2.15 : this.crouched ? 1.25 : 1.7;
      if (this._stepDist >= stride) {
        this._stepDist = 0;
        const surface = agua?.moja(this.position.x, this.position.y, this.position.z) ? 'water' : this.collision.surfaceBelow(this.position) || 'concrete';
        this.bus.emit('footstep', { entity: this, position: this.position.clone(), surface, hondo: this.hondo, speed: hspeed, isPlayer: true, sprint: this.sprinting, crouch: this.crouched });
      }
    }
  }

  /** ¿Se quiere correr con el mando? Hacia delante y con la palanca casi a tope; «pulsar» se queda corriendo hasta soltarla, apuntar o disparar. */
  _correPad(pad, empuje) {
    const { input } = this, { correr } = this.mando.ajustes, adelante = pad.y > 0.35 && pad.y > Math.abs(pad.x) * 0.6 && empuje > 0.6;
    const pulsa = input.actionPressed('sprint') && this.adsFactor < 0.35;
    if (pulsa && this.crouched && !this.sliding && this.collision.capsuleFits(this.position, this.radius, P.height)) this.crouched = false; // y si está agachado, se levanta
    if (!adelante || this.crouched || this.sliding || this.sprintBlocked || this.adsFactor >= 0.35) this._corre = false;
    else if (pulsa && correr !== 'mantener') this._corre = true;
    if (!adelante) return false;
    return this._corre || input.action('sprint') || (correr === 'auto' && empuje > 0.92 && pad.y > 0.7);
  }

  /** Busca un borde delante (muro bajo, jardinera, coche...) y, si cabe encima, empieza a encaramarse. */
  _tryMantle() {
    if (this.sliding) return false;
    const col = this.collision;
    const pos = this.position;
    _md.set(-Math.sin(this.yaw), 0, -Math.cos(this.yaw));
    // 1) Pared delante a la altura de rodilla/cadera
    let wall = null;
    for (const h of [0.55, 0.85, 1.15]) {
      _mo.set(pos.x, pos.y + h, pos.z);
      const hit = col.raycast(_mo, _md, this.radius + 0.6, { solid: true, movidos: false }); // a lo que se ha volcado no se trepa
      if (hit && Math.abs(hit.normal.y) < 0.5) { wall = hit; break; }
    }
    if (!wall) return false;
    // 2) Parte superior del obstáculo, un poco por dentro de la cara de la pared
    const inset = this.radius + 0.12;
    _mo.set(wall.point.x + _md.x * inset, pos.y + MANTLE_MAX + 0.4, wall.point.z + _md.z * inset);
    const top = col.raycast(_mo, _DOWN, MANTLE_MAX + 0.4, { solid: true, movidos: false });
    if (!top || top.normal.y < 0.7 || top.object?.userData.planta) return false;
    const rise = top.point.y - pos.y;
    if (rise < MANTLE_MIN || rise > MANTLE_MAX) return false;
    // 3) ¿Se puede subir en vertical (sin techo encima) y cabe arriba, de pie o agachado?
    const lift = new THREE.Vector3(pos.x, top.point.y + 0.03, pos.z);
    const end = new THREE.Vector3(top.point.x, top.point.y + 0.03, top.point.z);
    let crouch = false;
    if (!col.capsuleFits(end, this.radius, P.height)) {
      if (!col.capsuleFits(end, this.radius, P.crouchHeight)) return false;
      crouch = true;
    }
    if (!col.capsuleFits(lift, this.radius * 0.9, P.crouchHeight)) return false;
    // ¿Hay algo entre el punto de subida y el de llegada (p. ej. una barandilla)?
    _mo.set(lift.x, lift.y + 0.5, lift.z);
    const clear = col.raycast(_mo, _md, lift.distanceTo(end) + this.radius, { solid: true, movidos: false, cierres: true });
    if (clear && clear.distance < lift.distanceTo(end)) return false;

    const dur = 0.3 + 0.2 * ((rise - MANTLE_MIN) / (MANTLE_MAX - MANTLE_MIN));
    this.mantling = { t: 0, dur, from: pos.clone(), lift, end, crouch, carry: this.sprinting ? P.walkSpeed : P.walkSpeed * 0.6 };
    this.sprinting = false;
    this.crouched = crouch;
    this.velocity.set(0, 0, 0);
    this.onGround = false;
    this.landDipVel -= 0.9;
    this.bus.emit('player:mantle', { player: this, height: rise, position: end.clone() });
    return true;
  }

  _updateMantle(dt) {
    const m = this.mantling;
    m.t += dt;
    const k = Math.min(1, m.t / m.dur);
    // Primero sube (60 %), luego avanza sobre el borde; con suavizado
    const up = Math.min(1, k / 0.6);
    const fwd = Math.max(0, (k - 0.45) / 0.55);
    const eu = 1 - Math.pow(1 - up, 3);
    const ef = fwd * fwd * (3 - 2 * fwd);
    this.position.set(
      THREE.MathUtils.lerp(m.from.x, m.end.x, ef),
      THREE.MathUtils.lerp(m.from.y, m.lift.y, eu),
      THREE.MathUtils.lerp(m.from.z, m.end.z, ef),
    );
    this.roll = Math.sin(k * Math.PI) * 0.05;
    const targetCrouch = m.crouch ? 1 : 0;
    this.crouchAmount = damp(this.crouchAmount, Math.max(targetCrouch, Math.sin(k * Math.PI) * 0.35), 14, dt);
    this.height = THREE.MathUtils.lerp(P.height, P.crouchHeight, this.crouchAmount);
    this.state = 'mantle';
    if (k >= 1) {
      this.mantling = null;
      this.onGround = true;
      _md.set(-Math.sin(this.yaw), 0, -Math.cos(this.yaw));
      this.velocity.set(_md.x * m.carry, -2, _md.z * m.carry);
      this.landDipVel -= 0.6;
      this.bus.emit('land', { entity: this, position: this.position.clone(), impactSpeed: 3, isPlayer: true });
    }
  }

  _startSlide() {
    this.sliding = true;
    this.sprinting = false;
    this.slideTimer = P.slideTime;
    this.slideDir.set(this.velocity.x, 0, this.velocity.z);
    if (this.slideDir.lengthSq() < 0.01) this.slideDir.set(-Math.sin(this.yaw), 0, -Math.cos(this.yaw));
    this.slideDir.normalize();
    this.bus.emit('player:slide', { player: this });
  }

  _regen(dt) {
    const t = this.engine.time.elapsed;
    if (this.health < this.maxHealth && t - this.lastDamageTime > P.regenDelay) {
      this.health = Math.min(this.maxHealth, this.health + P.regenRate * dt);
    }
    const pipe = this.engine.pipeline;
    const hp01 = this.health / this.maxHealth;
    pipe.u.lowHealth.value = damp(pipe.u.lowHealth.value, hp01 < 0.45 ? (0.45 - hp01) / 0.45 : 0, 4, dt);
  }

  _updateDerived() {
    const eyeY = this.position.y + this.height - P.eyeOffset + this.eyeLag;
    this.eyePosition.set(this.position.x, eyeY, this.position.z);
    this.boundsCenter.set(this.position.x, this.position.y + this.height * 0.5, this.position.z);
    const [head, torso, legs] = this._hitboxes;
    head.center.set(this.position.x, eyeY + 0.02, this.position.z);
    torso.a.set(this.position.x, this.position.y + this.height * 0.48, this.position.z);
    torso.b.set(this.position.x, eyeY - 0.32, this.position.z);
    legs.a.set(this.position.x, this.position.y + 0.12, this.position.z);
    legs.b.set(this.position.x, this.position.y + this.height * 0.45, this.position.z);
  }

  _updateCamera(dt) {
    const cam = this.camera;
    // Bob de cámara (sutil: el grueso del balanceo lo hace el viewmodel)
    const hspeed = Math.hypot(this.velocity.x, this.velocity.z);
    const moving = this.onGround && hspeed > 0.5 && !this.sliding;
    const freq = this.sprinting ? 1.45 : this.crouched ? 0.85 : 1.1; // pasos por metro → fase
    this.bobPhase += hspeed * dt * freq * Math.PI * 0.62;
    const targetBob = moving ? (this.sprinting ? 1 : 0.55) * (1 - this.adsFactor * 0.85) : 0;
    this.bobAmount = damp(this.bobAmount, targetBob, 8, dt);
    const bobY = Math.abs(Math.sin(this.bobPhase)) * 0.028 * this.bobAmount - 0.014 * this.bobAmount;
    const bobX = Math.cos(this.bobPhase) * 0.012 * this.bobAmount;

    // Aterrizaje (muelle)
    const k = 90;
    const c = 14;
    this.landDipVel += (-k * this.landDip - c * this.landDipVel) * dt;
    this.landDip += this.landDipVel * dt;

    // Roll al moverse lateralmente y al deslizar
    const rightIn = (this.input.action('right') ? 1 : 0) - (this.input.action('left') ? 1 : 0) || this.mando?.mueve.x || 0;
    const targetRoll = (this.sliding ? 0.07 : 0) + (this.controlsEnabled ? -rightIn * 0.008 * (1 - this.adsFactor) : 0);
    this.roll = damp(this.roll, targetRoll, 6, dt);

    // Temblor (trauma²)
    this.trauma = Math.max(0, this.trauma - dt * 1.4);
    this._shakeT += dt * 38;
    const sh = this.trauma * this.trauma;
    const shX = (Math.sin(this._shakeT * 1.13) + Math.sin(this._shakeT * 2.71) * 0.5) * 0.02 * sh;
    const shY = (Math.sin(this._shakeT * 1.71 + 1.3) + Math.sin(this._shakeT * 3.07) * 0.5) * 0.02 * sh;
    const shR = Math.sin(this._shakeT * 0.93 + 2.1) * 0.03 * sh;

    _right.set(Math.cos(this.yaw), 0, -Math.sin(this.yaw));
    cam.position.copy(this.eyePosition);
    cam.position.y += bobY + this.landDip * 0.12;
    cam.position.addScaledVector(_right, bobX);
    _euler.set(this.pitch + shY, this.yaw + shX, this.roll + shR, 'YXZ');
    cam.quaternion.setFromEuler(_euler);
  }

  _updateDeathCam(dt) {
    // 1) Caída al suelo (0–0,7 s). 2) La cámara busca al asesino y hace zoom (estilo "death cam").
    this.deathT += dt;
    const k = Math.min(1, this.deathT / 0.7);
    const e = 1 - Math.pow(1 - k, 3);
    const cam = this.camera;
    const groundY = Math.max(this.position.y + 0.35, this.hondo > 0 ? this.collision.agua.cota + 0.28 : -Infinity); // en el agua, la cámara se queda a flote
    cam.position.set(this.eyePosition.x, THREE.MathUtils.lerp(this.eyePosition.y, groundY, e), this.eyePosition.z);
    _euler.set(THREE.MathUtils.lerp(this.pitch, -0.25, e), this.yaw, THREE.MathUtils.lerp(0, 0.9, e), 'YXZ');
    const fallQ = new THREE.Quaternion().setFromEuler(_euler);

    const killer = this.lastKiller && this.lastKiller !== this ? this.lastKiller : null;
    const lookT = THREE.MathUtils.clamp((this.deathT - 0.9) / 0.8, 0, 1);
    if (killer && lookT > 0) {
      const target = (killer.eyePosition || killer.position).clone();
      if (!killer.eyePosition) target.y += 1.5;
      const m = new THREE.Matrix4().lookAt(cam.position, target, new THREE.Vector3(0, 1, 0));
      const lookQ = new THREE.Quaternion().setFromRotationMatrix(m);
      const s = lookT * lookT * (3 - 2 * lookT);
      cam.quaternion.copy(fallQ).slerp(lookQ, s);
      // Zoom hacia el asesino según la distancia (solo si se le ve; si no, solo se gira hacia él)
      const dist = cam.position.distanceTo(target);
      if ((this._deathLosT = (this._deathLosT || 0) - 1) <= 0) {
        this._deathLosT = 10;
        this._killerVisible = this.collision.lineOfSight(cam.position, target);
      }
      const zoomFov = this._killerVisible
        ? THREE.MathUtils.clamp(THREE.MathUtils.radToDeg(2 * Math.atan(1.6 / Math.max(1, dist))), 14, this.engine.baseFov)
        : this.engine.baseFov * 0.92;
      // Se aplica en lateUpdate (después del sistema de armas, que resetea el FOV mientras estás muerto)
      this._deathFov = THREE.MathUtils.lerp(this.engine.baseFov, zoomFov, s);
    } else {
      cam.quaternion.copy(fallQ);
      this._deathFov = null;
    }
    this.input.consumeMouseDelta();
    const pipe = this.engine.pipeline;
    pipe.u.lowHealth.value = damp(pipe.u.lowHealth.value, 0.9, 3, dt);
  }

  /** Fase tardía del frame (la llama un sistema con prioridad alta): FOV de la cámara de muerte. */
  lateUpdate() {
    if (!this.alive && this._deathFov != null) this.engine.setWorldFov(this._deathFov);
  }

  _updateFreecam(dt) {
    const input = this.input;
    const d = input.consumeMouseDelta();
    const { mueve, mira } = this.mando || {};
    this.yaw -= d.x * BASE_SENS + (mira ? mira.x * PAD_YAW * dt : 0);
    this.pitch = THREE.MathUtils.clamp(this.pitch - d.y * BASE_SENS + (mira ? mira.y * PAD_PITCH * dt : 0), -1.5, 1.5);
    const sp = (input.action('sprint') ? 30 : 8) * dt;
    _fwd.set(-Math.sin(this.yaw) * Math.cos(this.pitch), Math.sin(this.pitch), -Math.cos(this.yaw) * Math.cos(this.pitch));
    _right.set(Math.cos(this.yaw), 0, -Math.sin(this.yaw));
    const f = (input.action('forward') ? 1 : 0) - (input.action('back') ? 1 : 0) || mueve?.y || 0;
    const r = (input.action('right') ? 1 : 0) - (input.action('left') ? 1 : 0) || mueve?.x || 0;
    const u = (input.isDown('KeyE') || input.isDown('PadRT') ? 1 : 0) - (input.isDown('KeyQ') || input.isDown('PadLT') ? 1 : 0);
    this.position.addScaledVector(_fwd, f * sp).addScaledVector(_right, r * sp);
    this.position.y += u * sp;
    this.eyePosition.copy(this.position);
    this.camera.position.copy(this.position);
    _euler.set(this.pitch, this.yaw, 0, 'YXZ');
    this.camera.quaternion.setFromEuler(_euler);
  }

  /** Visibilidad del sol en el ojo → ilumina o sombrea el arma en 1ª persona. */
  _updateSun(dt, force) {
    const sun = this.engine.world?.sun;
    if (!sun) return;
    if (++this._sunCheck % 3 === 0 || force) {
      const dir = _v.copy(sun.position).sub(sun.target.position).normalize();
      const from = this.camera.position;
      const to = dir.multiplyScalar(160).add(from);
      this._sunTarget = this.collision.lineOfSight(from, to) ? 1 : 0;
    }
    this.engine.sunVisibility = damp(this.engine.sunVisibility, this._sunTarget, 5, dt || 0.016);
    const probe = this.engine.world?.ambientProbe;
    if (probe) {
      if (this._sunCheck % 6 === 1 || force) this._ambTarget = probe.factor(this.camera.position) ?? this._ambTarget;
      this.engine.ambientLevel = force ? this._ambTarget : damp(this.engine.ambientLevel ?? 1, this._ambTarget, 3, dt || 0.016);
    }
  }

  get forward() {
    return new THREE.Vector3(0, 0, -1).applyQuaternion(this.camera.quaternion);
  }

  dispose() {}
}
