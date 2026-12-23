// Rachas de bajas (killstreaks) originales de Battle de Barrio:
//   3 bajas → CHIVATO (radar: revela a los enemigos en el minimapa 30 s)
//   5 bajas → MORTERO (6 proyectiles sobre posiciones enemigas)
//   7 bajas → BOMBARDEO (pasada de 10 explosiones en línea sobre la zona con más enemigos)
// El jugador las activa con la tecla 4 (o N); los bots las usan solos tras un pequeño retraso.
//
// Eventos: killstreak:earned {entity, kind, isPlayer}, killstreak:activated {entity, kind, team, isPlayer},
//          killstreak:incoming {position, kind, eta, team}, killstreak:end {kind, team}, killstreak:progress {entity, streak, next}
import * as THREE from 'three/webgpu';

export const KILLSTREAKS = {
  radar: { id: 'radar', name: 'CHIVATO', kills: 3, desc: 'Revela a los enemigos en el minimapa durante 30 s', duration: 30 },
  mortar: { id: 'mortar', name: 'MORTERO', kills: 5, desc: 'Seis proyectiles de mortero sobre posiciones enemigas' },
  barrage: { id: 'barrage', name: 'BOMBARDEO', kills: 7, desc: 'Una pasada de explosiones en línea sobre el enemigo' },
};
const ORDER = ['radar', 'mortar', 'barrage'];

export class Killstreaks {
  constructor({ engine, bus, combat, match, collision, player }) {
    this.engine = engine;
    this.bus = bus;
    this.combat = combat;
    this.match = match;
    this.collision = collision;
    this.player = player;
    this.priority = 85;
    this.radar = new Map(); // equipo (o entidad en FFA) → instante de fin
    this._scheduled = [];
    this._offs = [
      bus.on('kill', (e) => this._onKill(e)),
      bus.on('player:death', () => { this.player.streak = 0; }),
    ];
    player.streak = 0;
    player.killstreaks = [];
    match.radarActive = (teamOrEntity) => this.radarActive(teamOrEntity);
    match.killstreaks = this;
  }

  _key(entity) {
    return this.match.mode.teams ? entity.team : entity;
  }

  radarActive(teamOrEntity) {
    const until = this.radar.get(teamOrEntity);
    return until !== undefined && until > this.engine.time.elapsed;
  }

  _onKill({ killer, victim }) {
    if (victim) victim.streak = 0;
    if (!killer || killer === victim || !killer.alive) return;
    if (this.match.mode.teams && killer.team === victim?.team) return;
    killer.streak = (killer.streak || 0) + 1;
    const next = ORDER.map((k) => KILLSTREAKS[k]).find((k) => k.kills > killer.streak) || null;
    this.bus.emit('killstreak:progress', { entity: killer, streak: killer.streak, next, isPlayer: !!killer.isPlayer });
    for (const kind of ORDER) {
      if (KILLSTREAKS[kind].kills === killer.streak) this._grant(killer, kind);
    }
  }

  _grant(entity, kind) {
    this.bus.emit('killstreak:earned', { entity, kind, def: KILLSTREAKS[kind], isPlayer: !!entity.isPlayer });
    if (entity.isPlayer) {
      entity.killstreaks.push(kind);
    } else {
      // Los bots la usan tras 1–3 s
      this._schedule(1 + Math.random() * 2, () => { if (this.match.state === 'playing') this.activate(entity, kind); });
    }
  }

  activate(entity, kind) {
    const def = KILLSTREAKS[kind];
    if (!def) return false;
    this.bus.emit('killstreak:activated', { entity, kind, def, team: entity.team, isPlayer: !!entity.isPlayer });
    if (kind === 'radar') {
      const key = this._key(entity);
      const until = Math.max(this.radar.get(key) || 0, this.engine.time.elapsed) + def.duration;
      this.radar.set(key, until);
      this._schedule(until - this.engine.time.elapsed, () => {
        if (!this.radarActive(key)) this.bus.emit('killstreak:end', { kind, team: entity.team, entity });
      });
    } else if (kind === 'mortar') {
      const targets = this._enemyTargets(entity);
      for (let i = 0; i < 6; i++) {
        const base = targets.length ? targets[i % targets.length] : this._randomPoint();
        const p = base.clone().add(new THREE.Vector3((Math.random() - 0.5) * 9, 0, (Math.random() - 0.5) * 9));
        this._shell(entity, p, 1.6 + i * 0.75, 'mortar', { radius: 7.5, maxDamage: 170 });
      }
    } else if (kind === 'barrage') {
      const targets = this._enemyTargets(entity);
      const center = targets.length
        ? targets.reduce((a, b) => a.add(b), new THREE.Vector3()).multiplyScalar(1 / targets.length)
        : this._randomPoint();
      const dir = new THREE.Vector3(Math.random() - 0.5, 0, Math.random() - 0.5).normalize();
      for (let i = 0; i < 10; i++) {
        const p = center.clone().addScaledVector(dir, (i - 4.5) * 5.5);
        p.x += (Math.random() - 0.5) * 3;
        p.z += (Math.random() - 0.5) * 3;
        this._shell(entity, p, 2.2 + i * 0.22, 'barrage', { radius: 6.5, maxDamage: 150 });
      }
    }
    return true;
  }

  /** El jugador usa su racha más reciente. */
  usePlayerStreak() {
    const p = this.player;
    if (!p.alive || !p.killstreaks.length) return false;
    const kind = p.killstreaks.pop();
    return this.activate(p, kind);
  }

  _enemyTargets(entity) {
    return this.combat.entities
      .filter((e) => e.alive && e !== entity && (!this.match.mode.teams || e.team !== entity.team))
      .map((e) => e.position.clone());
  }

  _randomPoint() {
    const b = this.match.world?.bounds;
    if (!b) return new THREE.Vector3();
    return new THREE.Vector3(THREE.MathUtils.lerp(b.min.x, b.max.x, Math.random()), 0, THREE.MathUtils.lerp(b.min.z, b.max.z, Math.random()));
  }

  _shell(owner, point, delay, kind, { radius, maxDamage }) {
    const y = this.collision.groundHeight(point.x, point.z, 120) ?? point.y;
    const pos = new THREE.Vector3(point.x, y, point.z);
    const warn = Math.max(0, delay - 1.3);
    this._schedule(warn, () => {
      this.bus.emit('killstreak:incoming', { position: pos.clone(), kind, eta: delay - warn, team: owner.team, owner });
    });
    this._schedule(delay, () => {
      if (this.match.state !== 'playing') return;
      // Tu propio mortero o bombardeo no te hace daño (ni a tus aliados)
      this.combat.explode(pos, { radius, maxDamage, attacker: owner, weaponId: kind, innerRadius: 1.5, selfDamage: false });
      // Temblor según la distancia al jugador
      const d = pos.distanceTo(this.player.position);
      if (d < 40) this.player.addCameraShake(Math.max(0, 0.6 - d / 60));
    });
  }

  _schedule(delay, fn) {
    this._scheduled.push({ at: this.engine.time.elapsed + delay, fn });
  }

  update() {
    const input = this.engine.input;
    if (input.pressed('Digit4') || input.pressed('KeyN')) this.usePlayerStreak();
    const now = this.engine.time.elapsed;
    for (let i = this._scheduled.length - 1; i >= 0; i--) {
      const s = this._scheduled[i];
      if (now >= s.at) {
        this._scheduled.splice(i, 1);
        try { s.fn(); } catch (e) { console.error('[killstreaks]', e); }
      }
    }
  }

  dispose() {
    for (const off of this._offs) off();
    this._offs = [];
    this._scheduled = [];
  }
}
