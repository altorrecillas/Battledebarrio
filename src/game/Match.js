// Reglas de partida: Duelo por equipos (TDM), Todos contra todos (FFA) y Práctica.
import * as THREE from 'three/webgpu';
import { TEAMS } from '../config.js';
import { mapInfo } from '../world/maps.js';

export const MODES = {
  tdm: { id: 'tdm', name: 'Duelo por equipos', scoreLimit: 75, timeLimit: 600, teams: true, botsPerTeam: [5, 6], respawnDelay: 3 },
  ffa: { id: 'ffa', name: 'Todos contra todos', scoreLimit: 30, timeLimit: 600, teams: false, bots: 7, respawnDelay: 2.5 },
  practice: { id: 'practice', name: 'Práctica', scoreLimit: Infinity, timeLimit: Infinity, teams: true, botsPerTeam: [0, 4], respawnDelay: 2 },
};

/** Reglas del modo en ese mapa. Sin equipos, la ficha del mapa puede decir cuántos juegan (`jugadores` en src/world/maps.js, contándote a ti). */
export function reglas(mode, mapa) {
  const m = MODES[mode] || MODES.tdm;
  const n = m.teams ? 0 : mapInfo(mapa).jugadores?.[m.id];
  return n > 1 ? { ...m, bots: n - 1 } : m;
}

export class Match {
  constructor({ engine, bus, combat, world, player, mode = 'tdm', collision }) {
    this.engine = engine;
    this.bus = bus;
    this.combat = combat;
    this.world = world;
    this.player = player;
    this.collision = collision || engine.collision;
    this.mode = reglas(mode, world?.id);
    this.priority = 90;
    this.state = 'idle'; // idle | playing | ended
    this.timeLeft = this.mode.timeLimit;
    this.scores = { A: 0, B: 0 };
    this.botManager = null;
    this.participants = []; // entidades con estadísticas
    this._respawnQueue = [];
    this._tick = 0;
    this._offs = [];
    this.lastKill = null;
  }

  setBotManager(bm) {
    this.botManager = bm;
  }

  start() {
    this.state = 'playing';
    this.timeLeft = this.mode.timeLimit;
    this.scores = { A: 0, B: 0 };
    this._offs.push(this.bus.on('kill', (e) => this._onKill(e)));
    this._offs.push(this.bus.on('player:death', (e) => this._onPlayerDeath(e)));
    this.bus.emit('match:start', { mode: this.mode, teams: TEAMS });
  }

  addParticipant(entity) {
    if (!this.participants.includes(entity)) {
      entity.kills = entity.kills || 0;
      entity.deaths = entity.deaths || 0;
      entity.score = entity.score || 0;
      this.participants.push(entity);
    }
  }

  _onKill({ killer, victim, weaponId, headshot }) {
    if (this.state !== 'playing') return;
    const suicide = !killer || killer === victim;
    if (!suicide) {
      killer.kills = (killer.kills || 0) + 1;
      killer.score = (killer.score || 0) + (headshot ? 150 : 100);
      if (this.mode.teams && killer.team && killer.team !== victim.team) this.scores[killer.team]++;
    } else if (this.mode.teams && victim.team) {
      // suicidio: no puntúa
    }
    if (!victim.isPlayer) victim.deaths = (victim.deaths || 0) + 1;
    this.lastKill = { killer, victim, weaponId, headshot, time: this.engine.time.elapsed };
    this.bus.emit('match:score', { scores: { ...this.scores }, killer, victim, leader: this.leader() });

    if (!victim.isPlayer && this.botManager) {
      this._respawnQueue.push({ entity: victim, at: this.engine.time.elapsed + this.mode.respawnDelay });
    }
    this._checkEnd();
  }

  _onPlayerDeath() {
    if (this.state !== 'playing') return;
    this._respawnQueue.push({ entity: this.player, at: this.engine.time.elapsed + this.mode.respawnDelay + 0.5 });
  }

  leader() {
    if (this.mode.teams) return this.scores.A === this.scores.B ? null : this.scores.A > this.scores.B ? 'A' : 'B';
    let best = null;
    for (const p of this.participants) if (!best || p.kills > best.kills) best = p;
    return best;
  }

  _checkEnd() {
    if (this.mode.teams) {
      if (this.scores.A >= this.mode.scoreLimit || this.scores.B >= this.mode.scoreLimit) this.end();
    } else {
      for (const p of this.participants) if (p.kills >= this.mode.scoreLimit) { this.end(); return; }
    }
  }

  end() {
    if (this.state === 'ended') return;
    this.state = 'ended';
    const winner = this.leader();
    this.bus.emit('match:end', {
      mode: this.mode,
      scores: { ...this.scores },
      winner,
      playerWon: this.mode.teams ? winner === this.player.team : winner === this.player,
      participants: this.standings(),
    });
  }

  standings() {
    return [...this.participants].sort((a, b) => (b.score || 0) - (a.score || 0) || (b.kills || 0) - (a.kills || 0));
  }

  /** Respawn más seguro: lejos de enemigos y fuera de su línea de visión. */
  pickSpawn(entity) {
    const sp = this.world.spawnPoints || {};
    let list = this.mode.teams ? sp[entity.team] : sp.FFA;
    if (!list || !list.length) list = [...(sp.A || []), ...(sp.B || []), ...(sp.FFA || [])];
    if (!list.length) return { position: new THREE.Vector3(0, 0, 0), yaw: 0 };
    const enemies = this.combat.entities.filter((e) => e.alive && e !== entity && (!this.mode.teams || e.team !== entity.team));
    let best = null;
    let bestScore = -Infinity;
    const eye = new THREE.Vector3();
    for (const s of list) {
      let minD = 1e9;
      let visible = 0;
      for (const e of enemies) {
        const d = e.position.distanceTo(s.position);
        minD = Math.min(minD, d);
        if (d < 60) {
          eye.copy(s.position).y += 1.6;
          if (this.collision.lineOfSight(e.eyePosition || e.position, eye)) visible++;
        }
      }
      // También evitar spawnear encima de aliados
      let crowd = 0;
      for (const e of this.combat.entities) if (e.alive && e !== entity && e.position.distanceTo(s.position) < 1.5) crowd++;
      const score = Math.min(minD, 60) - visible * 40 - crowd * 25 + Math.random() * 6;
      if (score > bestScore) { bestScore = score; best = s; }
    }
    return best;
  }

  respawnEntity(entity) {
    const s = this.pickSpawn(entity);
    if (entity.isPlayer) entity.respawn(s.position.clone(), s.yaw);
    else if (this.botManager) this.botManager.respawn(entity, s.position.clone(), s.yaw);
  }

  update(dt) {
    if (this.state !== 'playing') return;
    if (Number.isFinite(this.timeLeft)) {
      this.timeLeft -= dt;
      this._tick += dt;
      if (this._tick >= 1) {
        this._tick = 0;
        this.bus.emit('match:tick', { timeLeft: Math.max(0, this.timeLeft) });
      }
      if (this.timeLeft <= 0) { this.timeLeft = 0; this.end(); return; }
    }
    const now = this.engine.time.elapsed;
    for (let i = this._respawnQueue.length - 1; i >= 0; i--) {
      const r = this._respawnQueue[i];
      if (now >= r.at) {
        this._respawnQueue.splice(i, 1);
        if (!r.entity.alive) this.respawnEntity(r.entity);
      }
    }
  }

  respawnTimeLeft(entity) {
    const r = this._respawnQueue.find((q) => q.entity === entity);
    return r ? Math.max(0, r.at - this.engine.time.elapsed) : 0;
  }

  dispose() {
    for (const off of this._offs) off();
    this._offs = [];
  }
}
