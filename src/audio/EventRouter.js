// Turns the game's bus events into sounds (positions, layers, timing). See docs/assets/AUDIO.md.
import { WEAPONS, FAR_GAIN, weaponKey, footSurface, impactSurface, casingSurface } from './SoundDefs.js';

const clamp = (x, a, b) => (x < a ? a : x > b ? b : x);
const smooth = (a, b, x) => {
  const t = clamp((x - a) / (b - a), 0, 1);
  return t * t * (3 - 2 * t);
};
const dist = (a, b) => Math.hypot(a.x - b.x, a.y - b.y, a.z - b.z);
const SOUND_SPEED = 343;
const RICOCHET = { metal: 1.5, concrete: 1, brick: 0.6, tile: 0.8, glass: 0, wood: 0.15, dirt: 0.1, plaster: 0.3, chapa: 1, picon: 0.3 };

export class EventRouter {
  constructor(audio) {
    this.a = audio;
    this.offs = [];
    this.player = null;
    this._impacts = 0;
    this._lastFxShell = -10;
    this._sawDraw = false;
    this._lastFoot = new WeakMap();
    this._surface = new WeakMap();
    this._tails = new WeakMap();
    this._charcos = null; // { world, celdas: Map('x,z' of 2 m → puddles) }
    this._playerTail = null;
    this._loops = {};
    this._radar = null;
    this._lastTick = -1;
    this._lastShotT = -1;
  }

  attach(bus) {
    // `always`: state events that must be tracked even before the AudioContext exists (menu at boot)
    const on = (type, fn, always = false) => {
      const off = bus.on(type, (e) => {
        if (!this.a.ctx && !always) return;
        try {
          fn.call(this, e || {});
        } catch (err) {
          console.error('[audio]', type, err);
        }
      });
      this.offs.push(typeof off === 'function' ? off : () => bus.off?.(type, fn));
    };
    // weapons
    on('weapon:fire', this.onFire);
    on('weapon:reload', this.onReload);
    on('weapon:dryfire', this.onDryfire);
    on('weapon:draw', this.onDraw);
    on('weapon:switch', this.onSwitch);
    on('weapon:holster', (e) => this._mech(e, 'wpn.holster', 0.8));
    on('weapon:ads', (e) => this._mech(e, e.in === false ? 'wpn.ads_out' : 'wpn.ads_in', 0.75));
    on('weapon:scope', (e) => e.scoped && this._mech(e, 'wpn.scope_in', 0.8));
    on('weapon:breath', (e) => this._mech(e, e.holding ? 'wpn.hold_breath' : 'wpn.exhale', e.holding ? 0.8 : e.exhausted ? 1 : 0.6));
    on('weapon:firemode', (e) => this._mech(e, 'wpn.firemode', 0.9));
    on('weapon:inspect', (e) => this._mech(e, this.a.has('wpn.inspect') ? 'wpn.inspect' : 'wpn.draw_rifle', 0.6));
    on('weapon:melee', this.onMelee);
    on('weapon:municion', (e) => this._mech(e, 'wpn.holster', 0.55)); // recoge munición del suelo
    on('fx:shell', this.onShell);
    // grenades & explosions
    on('grenade:pin', (e) => this._mech(e, 'grenade.pin', 0.9));
    on('grenade:throw', (e) => this._mech(e, 'grenade.throw', 0.9, e.position));
    on('grenade:spawn', (e) => !this._isP(e, e.thrower) && this._mech(e, 'grenade.throw', 0.9, e.origin));
    on('grenade:bounce', this.onGrenadeBounce);
    on('agua', this.onAgua);
    on('explosion', this.onExplosion);
    // bullets
    on('impact', this.onImpact);
    on('hit', this.onHit);
    on('kill', this.onKill);
    // movement
    on('footstep', this.onFootstep);
    on('land', this.onLand);
    on('player:jump', () => this.a.play('foot.jump', { volume: 0.6 }));
    on('player:slide', () => this.a.play('foot.slide', { volume: 0.85 }));
    on('player:mantle', this.onMantle);
    // player state
    on('player:spawn', this.onSpawn, true);
    on('player:damaged', this.onDamaged);
    on('player:death', this.onDeath);
    // match, music, ui
    on('match:start', () => {
      this.a.music.stinger('stinger.match_start');
      this.a.ambience.setMode('game');
    }, true);
    on('match:end', this.onMatchEnd);
    on('match:tick', this.onTick);
    on('ui:menu', (e) => {
      this.a.state.menu = !!e.open;
      this.a.music.setMenu(!!e.open);
      this.a.ambience.setMode(e.open ? 'menu' : 'game');
    }, true);
    on('ui:pause', (e) => (this.a.state.paused = !!e.paused), true);
    for (const k of ['hover', 'click', 'back', 'confirm', 'error', 'toggle', 'slider', 'open', 'close', 'tab']) {
      on('ui:' + k, () => this.a.uiSound(k === 'tab' ? 'click' : k));
    }
    on('ui:sound', (e) => e.name && this.a.play(e.name, { volume: e.volume ?? 1 }));
    // killstreaks
    on('killstreak:earned', (e) => this._isP(e, e.entity) && this.a.music.stinger('ks.earned', 0.5));
    on('killstreak:activated', this.onKsActivated);
    on('killstreak:incoming', this.onKsIncoming);
    on('killstreak:end', this.onKsEnd);
  }

  detach() {
    for (const off of this.offs) off();
    this.offs.length = 0;
  }

  // ------------------------------------------------------------------ helpers
  _isP(e, ent) {
    if (e && typeof e.isPlayer === 'boolean') return e.isPlayer;
    const x = ent || e?.shooter || e?.entity;
    return !!x && (x === this.player || x.isPlayer === true);
  }

  _posOf(e, fallback) {
    return fallback || e.position || e.origin || e.shooter?.position || e.entity?.position || e.thrower?.position || null;
  }

  /**
   * How wet the ground is at p: 0 dry, 0.3–0.7 damp, above that standing water. From the map's own list, world.charcos =
   * [[x, y, z, rx, rz, yaw, k]…] (ellipses, yaw as in the map data); maps without one are dry.
   */
  _mojado(p) {
    const w = this.a.engine?.world;
    const lista = w?.charcos;
    if (!p || !Array.isArray(lista) || !lista.length) return 0;
    if (this._charcos?.world !== w) {
      const celdas = new Map();
      for (const c of lista) {
        const r = Math.max(c[3], c[4]);
        for (let i = Math.floor((c[0] - r) / 2); i <= (c[0] + r) / 2; i++) {
          for (let j = Math.floor((c[2] - r) / 2); j <= (c[2] + r) / 2; j++) {
            const q = `${i},${j}`;
            if (!celdas.has(q)) celdas.set(q, []);
            celdas.get(q).push(c);
          }
        }
      }
      this._charcos = { world: w, celdas };
    }
    let k = 0;
    for (const c of this._charcos.celdas.get(`${Math.floor(p.x / 2)},${Math.floor(p.z / 2)}`) || []) {
      if (c[6] <= k || Math.abs(p.y - c[1]) > 0.6) continue;
      const dx = p.x - c[0], dz = p.z - c[2], co = Math.cos(c[5]), se = Math.sin(c[5]);
      const u = (dx * co - dz * se) / c[3], v = (dx * se + dz * co) / c[4];
      k = Math.max(k, c[6] * (1 - smooth(0.55, 1, Math.hypot(u, v)))); // same falloff as the drawn one (wearmask.py), without its noise
    }
    return k;
  }

  /** Handling/foley sound: 2D for the local player, positional for everyone else. */
  _mech(e, name, vol = 1, pos = null, extra = null) {
    if (this._isP(e, e.shooter || e.thrower)) return this.a.play(name, { volume: vol, priority: 80, ...extra });
    const p = this._posOf(e, pos);
    return p ? this.a.play(name, { position: p, volume: vol, ...extra }) : null;
  }

  _pan(p) {
    const a = this.a;
    const L = a.listenerPos;
    const f = a.listenerFwd;
    const u = a.listenerUp;
    // right = forward × up
    const rx = f.y * u.z - f.z * u.y, ry = f.z * u.x - f.x * u.z, rz = f.x * u.y - f.y * u.x;
    const dx = p.x - L.x, dy = p.y - L.y, dz = p.z - L.z;
    const d = Math.hypot(dx, dy, dz) || 1;
    return clamp(((dx * rx + dy * ry + dz * rz) / d) * 0.6, -0.6, 0.6);
  }

  /**
   * Environment tail(s) of a shot for where the listener is (Acoustics.js weights): interior → `.tail_in`;
   * outdoors the narrow-street and plaza tails, crossfaded (two voices, own shots) or the dominant one
   * (`single`, other shooters: keeps the tail group from churning in big fights). Returns the voices.
   */
  _tail(wid, opts, prev, single = false) {
    const a = this.a;
    const W = a.acoustics?.w || { interior: a.indoor, street: 1 - a.indoor, plaza: 0 };
    if (prev) for (const v of prev) if (v?.playing) v.stop(0.09);
    const out = [];
    const vol = opts.volume ?? 1;
    if (W.interior > 0.5) {
      out.push(a.play(`${wid}.tail_in`, { ...opts, volume: vol }));
      return out;
    }
    const outdoor = Math.max(1e-6, W.street + W.plaza);
    const ws = W.street / outdoor, wp = W.plaza / outdoor;
    const hasPlaza = a.has(`${wid}.tail_plaza`);
    // narrow-street tail of this map (Albanchez: lime-washed alley `.tail_cal`), else the city street one
    const suf = a.acoustics?.preset?.tail;
    const street = suf && a.has(`${wid}.${suf}`) ? `${wid}.${suf}` : `${wid}.tail`;
    if (!hasPlaza || ws >= 0.8 || (single && ws >= 0.5)) out.push(a.play(street, { ...opts, volume: vol }));
    else if (wp >= 0.8 || single) out.push(a.play(`${wid}.tail_plaza`, { ...opts, volume: vol }));
    else {
      // equal-power crossfade between the two spaces
      out.push(a.play(street, { ...opts, volume: vol * Math.sqrt(ws) }));
      out.push(a.play(`${wid}.tail_plaza`, { ...opts, volume: vol * Math.sqrt(wp), priority: (opts.priority ?? 55) - 5 }));
    }
    return out;
  }

  // ------------------------------------------------------------------ weapons
  onFire(e) {
    const a = this.a;
    const wid = weaponKey(e.weaponId);
    const W = WEAPONS[wid];
    if (this._isP(e, e.shooter)) {
      // two shots in one frame (frame hitch / catch-up): keep both, spaced, instead of stacking them
      const now = a.now();
      const delay = now - this._lastShotT < 0.03 ? Math.max(0, this._lastShotT + 0.06 - now) : 0;
      this._lastShotT = now + delay;
      a.play(`${wid}.fire`, { priority: 100, delay, cooldown: 0 });
      this._playerTail = this._tail(wid, { volume: 0.85, priority: 90, delay, cooldown: 0 }, this._playerTail);
      a.noteLoud(0.45);
      if (W.cycle && e.ammo !== 0) a.play(W.cycle.sound, { delay: W.cycle.delay, volume: 0.9, priority: 85 });
      if (W.casing === 'pistol' || W.casing === 'rifle') this._casingFallback(W.casing);
      // low-ammo cue: hollow mechanical click under the last rounds of a magazine
      const low = W.cls === 'pistol' ? 2 : W.cls === 'rifle' || W.cls === 'smg' ? 5 : 0;
      if (typeof e.ammo === 'number' && e.ammo > 0 && e.ammo <= low) {
        a.play(W.cls === 'pistol' ? 'wpn.dryfire_pistol' : 'wpn.dryfire', { delay: 0.035, volume: 0.22, pitch: 1.25, priority: 60 });
      }
      a.ambience.onCombat(0);
      return;
    }
    // muzzle origin, sanity-checked against the shooter's position (a stale/garbage muzzle must not mute the shot)
    let o = e.origin;
    let dir = e.dir;
    const sp = e.position || e.shooter?.position;
    if (!o || !Number.isFinite(o.x + o.y + o.z) || (sp && dist(o, sp) > 4)) {
      if (!sp) return;
      o = { x: sp.x, y: sp.y + 1.5, z: sp.z };
      dir = null;
      if (e.hitPoint) {
        const h = e.hitPoint;
        const l = dist(h, o) || 1;
        dir = { x: (h.x - o.x) / l, y: (h.y - o.y) / l, z: (h.z - o.z) / l };
      }
    }
    const L = a.listenerPos;
    const d = dist(L, o);
    if (d > 900) return;
    const delay = Math.max(0, d - 15) / SOUND_SPEED;
    const occluded = a.isOccluded(o, d);
    const gClose = 1 - smooth(25, 90, d);
    const gFar = smooth(12, 60, d);
    if (gClose > 0.01) a.play(`${wid}.fire`, { position: o, volume: gClose, delay, occluded, occlusionFreq: 1500, ref: 5 });
    const lvl = 0.13 * (60 / Math.max(d, 60)) ** 0.85 * (FAR_GAIN[wid] ?? 1.8);
    if (gFar * lvl > 0.006) a.play(`${wid}.far`, { position: o, volume: gFar * lvl, delay, occluded, occlusionFreq: 800, rolloff: 0, ref: 1 });
    const tg = 0.6 * (12 / (12 + d)) ** 0.6 * (1 - smooth(60, 140, d)) * (occluded ? 0.7 : 1);
    if (tg > 0.02 && e.shooter) {
      this._tails.set(e.shooter, this._tail(wid, { volume: tg, delay, pan: this._pan(o) }, this._tails.get(e.shooter), true));
    }
    if (W.cycle && e.ammo !== 0 && d < 30) a.play(W.cycle.sound, { position: o, delay: W.cycle.delay + delay, volume: 0.85 });
    this._bulletPass(e, wid, o, dir);
    a.noteLoud(clamp(1 - d / 60, 0, 1) * 0.35);
    a.ambience.onCombat(d);
  }

  /** Supersonic crack / subsonic whizz when an enemy round passes close to the listener. */
  _bulletPass(e, wid, o, dir) {
    if (!dir) return;
    const a = this.a;
    const L = a.listenerPos;
    const t = (L.x - o.x) * dir.x + (L.y - o.y) * dir.y + (L.z - o.z) * dir.z;
    if (t < 3 || t > 350) return;
    if (e.hitPoint && dist(o, e.hitPoint) < t - 1.5) return; // stopped before reaching us
    const c = { x: o.x + dir.x * t, y: o.y + dir.y * t, z: o.z + dir.z * t };
    const miss = dist(L, c);
    const W = WEAPONS[wid];
    const R = W.supersonic ? 6 : 3.5;
    if (miss > R) return;
    const k = 1 - miss / R;
    const tPass = t / W.speed;
    const pellets = wid === 'trueno_sg' ? 1.3 : 1;
    const motion = (s) => {
      const u = (s - 0.12) * 120;
      return { x: c.x + dir.x * u, y: c.y + dir.y * u, z: c.z + dir.z * u };
    };
    if (W.supersonic) a.play('bullet.crack', { position: c, volume: 0.3 + 0.7 * k, delay: tPass, priority: 90 });
    if (!W.supersonic || miss < 3) {
      a.play('bullet.whizz', { position: { ...c }, motion, volume: Math.min(1, (0.35 + 0.65 * k) * pellets), delay: Math.max(0, tPass - 0.12), priority: 88 });
    }
  }

  _casingFallback(kind) {
    const a = this.a;
    const t0 = a.now();
    a.schedule(0.45 + Math.random() * 0.15, () => {
      if (this._lastFxShell >= t0) return; // the FX system reports real bounces
      a.play(`casing.${kind}`, { volume: 0.5 });
    });
  }

  onShell(e) {
    const a = this.a;
    this._lastFxShell = a.now();
    if (!e.position) return;
    const kind = e.type === 'shotgun' ? 'shell' : e.type === 'pistol' ? 'pistol' : 'rifle';
    const vol = clamp(((e.speed ?? 3) - 1.2) / 4, 0.12, 1);
    // what the brass lands on (one short downward ray per bounce, at most ~12 per second)
    let name = `casing.tink_${kind}`;
    const t = a.now();
    let surf = e.surface;
    if (!surf && kind !== 'shell' && t - (this._shellRayT ?? -1) > 0.08 && a.engine?.collision?.surfaceBelow) {
      this._shellRayT = t;
      try {
        surf = a.engine.collision.surfaceBelow(e.position, 0.4);
      } catch { /* optional */ }
      this._shellSurf = surf;
    } else if (!surf) surf = this._shellSurf;
    const suf = kind !== 'shell' ? casingSurface(surf) : '';
    if (suf && a.has(name + suf)) name += suf;
    a.play(name, { position: e.position, volume: vol });
  }

  onReload(e) {
    const wid = weaponKey(e.weaponId);
    let name = null;
    let vol = 0.95;
    switch (e.stage) {
      case 'start':
        name = 'wpn.ads_out';
        vol = 0.45;
        break;
      case 'magOut':
        name = wid === 'trueno_sg' ? null : `${wid}.mag_out`;
        break;
      case 'magIn':
        name = e.shell || wid === 'trueno_sg' ? 'trueno_sg.shell_in' : `${wid}.mag_in`;
        break;
      case 'bolt':
        if (wid === 'halcon_sr') name = e.sub === 'boltClose' ? 'halcon_sr.bolt_close' : 'halcon_sr.bolt_open';
        else if (wid === 'trueno_sg') name = 'trueno_sg.pump';
        else if (wid === 'bravo_pistol') name = 'bravo_pistol.slide';
        else name = `${wid}.bolt`;
        break;
      case 'shell':
        name = 'trueno_sg.shell_in';
        break;
      case 'pump':
        name = 'trueno_sg.pump';
        break;
      default:
        return;
    }
    if (!name || !this.a.bank.resolve(name)) name = this.a.bank.resolve(e.sound);
    // `lead`: seconds of the gesture already animated when the event fires → skip that much of the sound
    const lead = Number.isFinite(e.lead) && e.lead > 0 ? Math.min(e.lead, 0.5) : 0;
    if (name) this._mech(e, name, vol, null, lead ? { offset: lead } : null);
  }

  onDryfire(e) {
    if (e.weaponId === 'frag') return void this.a.uiSound('error', 0.5);
    this._mech(e, weaponKey(e.weaponId) === 'bravo_pistol' ? 'wpn.dryfire_pistol' : 'wpn.dryfire', 0.9);
  }

  _drawName(id) {
    const w = String(id || '');
    return w.includes('pistol') || w === 'knife' || w === 'frag' ? 'wpn.draw_pistol' : 'wpn.draw_rifle';
  }

  onDraw(e) {
    this._sawDraw = true;
    if (e.weaponId === 'knife' && this.a.has('wpn.draw_knife')) return void this._mech(e, 'wpn.draw_knife', 0.7);
    this._mech(e, this._drawName(e.weaponId), e.weaponId === 'knife' || e.weaponId === 'frag' ? 0.6 : 0.85);
  }

  onSwitch(e) {
    if (!this._sawDraw) this._mech(e, this._drawName(e.weaponId), 0.85);
  }

  onMelee(e) {
    const name = e.stage === 'hit' ? 'melee.hit' : e.stage === 'hitWorld' ? 'melee.hit_world' : 'melee.swing';
    this._mech(e, name, 1);
  }

  onGrenadeBounce(e) {
    if (!e.position) return;
    const vol = clamp((e.speed ?? 4) / 7, 0.15, 1) * (e.surface === 'water' ? 0.2 : 1); // against the seabed
    this.a.play('grenade.bounce', { position: e.position, volume: vol });
  }

  /** Something falls into the sea: strength 1 = grenade, 2.5 = body. */
  onAgua(e) {
    if (!e.position) return;
    const k = clamp(e.fuerza ?? 1, 0.3, 3);
    this.a.play('foot.water.sprint', { position: e.position, volume: clamp(0.45 + 0.25 * k, 0, 1.2), pitch: 1.05 - 0.12 * k });
    if (k > 1.6) this.a.play('foot.water.sprint', { position: e.position, volume: 0.8, pitch: 0.62, delay: 0.05 });
  }

  // ------------------------------------------------------------------ impacts & hits
  onImpact(e) {
    if (e.weaponId === 'knife' || !e.point) return;
    if (this._impacts >= 3) return;
    this._impacts++;
    const a = this.a;
    const s = impactSurface(e.surface);
    a.play(`impact.${s}`, { position: e.point, volume: this._isP(e, e.shooter) ? 0.9 : 1 });
    if (e.normal?.y > 0.7 && this._mojado(e.point) >= 0.7) a.play('impact.water', { position: e.point, volume: 0.6 }); // a bullet into a puddle
    const dir = e.dir;
    const n = e.normal;
    const r = RICOCHET[s] || 0;
    if (r && dir && n) {
      const c = Math.abs(dir.x * n.x + dir.y * n.y + dir.z * n.z);
      if (Math.random() < (c < 0.35 ? 0.4 : 0.06) * r) {
        a.play('bullet.ricochet', { position: e.point, delay: 0.01 + Math.random() * 0.03, volume: 0.75 });
      }
    }
  }

  onHit(e) {
    const a = this.a;
    if (e.point && !e.target?.isPlayer && !e.explosive && e.weaponId !== 'knife' && this._impacts < 4) {
      this._impacts++;
      a.play('impact.flesh', { position: e.point, volume: 0.8 });
    }
    if (!this._isP({}, e.attacker) || e.killed) return;
    a.play(e.headshot ? 'ui.headshot' : 'ui.hitmarker', { volume: e.headshot ? 0.9 : 0.8 });
  }

  onKill(e) {
    if (!this._isP({}, e.killer)) return;
    this.a.play(e.headshot ? 'ui.kill_headshot' : 'ui.kill', { volume: 0.9, delay: 0.02 });
  }

  // ------------------------------------------------------------------ movement
  onFootstep(e) {
    const a = this.a;
    const ent = e.entity;
    const s = footSurface(e.surface);
    if (ent) this._surface.set(ent, s);
    const run = !!e.sprint || (e.speed ?? 0) > 6.5;
    let vol = run ? 1 : 0.8;
    if (e.crouch) vol *= 0.45;
    let name = `foot.${s}.${run ? 'sprint' : 'walk'}`;
    if (!a.has(name)) name = `foot.concrete.${run ? 'sprint' : 'walk'}`;
    const p = e.position || ent?.position;
    // puddles: the splash goes over the ground that is under the water; damp ground only adds the wet sole
    const k = s === 'water' ? 0 : this._mojado(p);
    const charco = k >= 0.7;
    const agua = charco ? `foot.water.${run ? 'sprint' : 'walk'}` : k > 0.25 ? 'foot.mojado' : null;
    const va = vol * (charco ? 0.85 : 0.5 + k * 0.6);
    if (charco) vol *= 0.6;
    if (this._isP(e, ent)) {
      if (agua) a.play(agua, { volume: va * 0.62, priority: 69 });
      return void a.play(name, { volume: vol * 0.62, priority: 70 });
    }
    if (!p) return;
    if (ent) {
      const t = a.now();
      if (t - (this._lastFoot.get(ent) ?? -1) < 0.12) return;
      this._lastFoot.set(ent, t);
    }
    a.play(name, { position: p, volume: vol * 1.5 });
    if (agua && dist(a.listenerPos, p) < 22) a.play(agua, { position: p, volume: va * 1.5 });
  }

  onLand(e) {
    const a = this.a;
    const v = e.impactSpeed ?? 4;
    const heavy = v > 8;
    const vol = clamp(0.45 + v / 14, 0.45, 1);
    const ent = e.entity;
    let s = ent && this._surface.get(ent);
    if (e.position && a.engine?.collision?.agua?.moja(e.position.x, e.position.y, e.position.z)) s = 'water';
    if (!s && e.position && a.engine?.collision?.surfaceBelow) {
      try {
        s = footSurface(a.engine.collision.surfaceBelow(e.position));
      } catch { /* optional */ }
    }
    s = s || 'concrete';
    if (this._mojado(e.position || ent?.position) >= 0.7) s = 'water';
    if (this._isP(e, ent)) {
      a.play(heavy ? 'foot.land_heavy' : 'foot.land', { volume: vol * 0.8, priority: 75 });
      a.play(`foot.${s}.sprint`, { volume: vol * 0.55 });
      return;
    }
    const p = e.position || ent?.position;
    if (!p) return;
    a.play(heavy ? 'foot.land_heavy' : 'foot.land', { position: p, volume: vol });
    a.play(`foot.${s}.sprint`, { position: p, volume: vol * 0.8 });
  }

  /** Vault / climb (0.45–1.65 m): hand slaps + gear; effort exhale above 1.1 m. The feet come with 'land'. */
  onMantle(e) {
    const h = e.height ?? 1;
    const name = h > 1.1 ? 'foot.mantle_high' : 'foot.mantle';
    const vol = clamp(0.55 + h * 0.3, 0.6, 1);
    const ent = e.player || e.entity;
    // a 'player:*' event is the local player unless it clearly names someone else (bots have isPlayer === false)
    const other = e.isPlayer === false || (!!ent && ent !== this.player && ent.isPlayer === false);
    const p = e.position || ent?.position;
    if (!other || !p) return void this.a.play(name, { volume: vol * 0.75, priority: 75 });
    this.a.play(name, { position: p, volume: vol * 1.2 });
  }

  // ------------------------------------------------------------------ explosions
  onExplosion(e) {
    const a = this.a;
    const p = e.position;
    if (!p) return;
    const big = e.weaponId === 'mortar' || e.weaponId === 'barrage';
    const d = dist(a.listenerPos, p);
    const delay = Math.max(0, d - 20) / SOUND_SPEED;
    const occluded = a.isOccluded(p, d);
    const gClose = 1 - smooth(35, 140, d);
    const gFar = smooth(20, 90, d);
    if (gClose > 0.01) a.play(big ? 'explosion.big' : 'explosion.close', { position: p, volume: gClose, delay, occluded, occlusionFreq: 1400, priority: 98 });
    if (gFar > 0.01) {
      const lvl = 0.35 * (80 / Math.max(d, 80)) * (big ? 1.3 : 1);
      a.play(big ? 'explosion.big_far' : 'explosion.far', { position: p, volume: gFar * lvl, delay, occluded, occlusionFreq: 900, rolloff: 0, ref: 1 });
    }
    if (d < 60) a.play('explosion.debris', { position: p, volume: 0.8, delay: delay + 0.2 + Math.random() * 0.15 });
    const R = big ? 16 : 9;
    if (d < R && this.player?.alive !== false) a.shellShock(1 - d / R, delay);
    a.noteLoud(clamp(1.2 - d / 70, 0, 1));
    a.ambience.onExplosion(p, d);
  }

  // ------------------------------------------------------------------ player state
  onSpawn(e) {
    if (e.player) this.player = e.player;
    this.a.state.dead = false;
    this.a.state.shock = 0;
    if (this.a.ctx) this.a.play('player.respawn', { volume: 0.75 });
  }

  onDamaged(e) {
    const a = this.a;
    const amt = e.amount ?? 10;
    a.play('player.hurt', { volume: clamp(0.5 + amt / 60, 0.5, 1) });
    const f = e.fromPosition;
    if (f && !e.explosive) {
      // a muffled body hit from the side the damage came from (directional cue)
      const L = a.listenerPos;
      const dx = f.x - L.x, dz = f.z - L.z;
      const k = 0.8 / (Math.hypot(dx, dz) || 1);
      a.play('impact.flesh', { position: { x: L.x + dx * k, y: L.y - 0.3, z: L.z + dz * k }, volume: 0.6, occlusion: false });
    }
  }

  onDeath() {
    const a = this.a;
    a.state.dead = true;
    a.play('player.death', { volume: 0.9 });
    for (const k in this._loops) {
      this._loops[k]?.stop(0.8);
      this._loops[k] = null;
    }
  }

  _loop(name, on, vol) {
    let v = this._loops[name];
    if (on) {
      if (!v || !v.playing) this._loops[name] = this.a.play(name, { loop: true, volume: vol, fadeIn: 0.5 });
      else v.setVolume(vol, 0.3);
    } else if (v) {
      v.stop(0.8);
      this._loops[name] = null;
    }
  }

  // ------------------------------------------------------------------ match
  onMatchEnd(e) {
    const p = this.player;
    let won = e.playerWon;
    if (won == null && p && e.winner != null) won = e.winner === p.team || e.winner === p;
    this.a.music.stinger(won === false ? 'stinger.lose' : 'stinger.win');
    this.a.ambience.setMode('menu');
  }

  onTick(e) {
    const t = Math.ceil(e.timeLeft ?? 99);
    if (t === this._lastTick) return;
    this._lastTick = t;
    if (t >= 1 && t <= 10) this.a.play(t <= 3 ? 'ui.countdown_final' : 'ui.countdown', { volume: 0.75 });
  }

  // ------------------------------------------------------------------ killstreaks
  _friendly(e) {
    if (this._isP(e, e.entity)) return true;
    const p = this.player;
    if (!p) return false;
    if (e.team == null || p.team == null) return e.entity === p;
    return e.team === p.team;
  }

  onKsActivated(e) {
    const a = this.a;
    if (this._friendly(e)) {
      a.play('ks.radio', { volume: 0.9 });
      if (e.kind === 'radar') {
        if (!this._radar?.playing) this._radar = a.play('ks.radar_loop', { loop: true, volume: 0.22, fadeIn: 1, delay: 0.8 });
        this._radarTeam = e.team;
      }
    } else if (e.kind === 'radar') {
      a.play('ks.warning', { volume: 0.55 });
    } else {
      a.play('ks.warning', { volume: 0.9 });
      a.play('ks.alarm', { volume: 0.75, delay: 0.45 });
    }
  }

  onKsIncoming(e) {
    const a = this.a;
    const p = e.position;
    if (!p) return;
    const eta = Math.max(0.1, e.eta ?? 1.3);
    const dur = a.duration('ks.incoming') || 1.4;
    const offset = Math.max(0, dur - eta);
    const delay = Math.max(0, eta - dur);
    const len = dur - offset;
    const start = { x: p.x, y: p.y + 3 + len * 60, z: p.z };
    a.play('ks.incoming', {
      position: start,
      motion: (t) => ({ x: p.x, y: p.y + 3 + Math.max(0, len - t) * 60, z: p.z }),
      offset, delay, volume: 1,
    });
  }

  onKsEnd(e) {
    if (e.kind === 'radar' && this._radar && (e.team == null || e.team === this._radarTeam)) {
      this._radar.stop(1.2);
      this._radar = null;
    }
  }

  /** Per-frame bookkeeping: impact budget, low-health loops. */
  update() {
    this._impacts = 0;
    const a = this.a;
    const p = this.player;
    let hb = 0;
    let br = 0;
    if (p && p.alive && p.maxHealth > 0 && !a.state.paused && !a.state.menu) {
      const h = p.health / p.maxHealth;
      hb = h < 0.4 ? (0.4 - h) / 0.4 : 0;
      br = h < 0.25 ? (0.25 - h) / 0.25 : 0;
    }
    a.state.lowHealth = hb;
    this._loop('player.heartbeat', hb > 0.02, 0.35 + 0.65 * hb);
    this._loop('player.breath_low', br > 0.02, 0.25 + 0.5 * br);
  }
}
