// Tabla de puntuaciones (Tab) con equipos en columnas (o lista única en todos contra todos).
import { el, esc, fmtTime, TEAM_UI } from '../dom.js';

export class Scoreboard {
  constructor({ player, match }) {
    this.player = player;
    this.match = match;
    this.el = el('div.h-board');
    this.visible = false;
    this._t = 0;
  }

  _table(list) {
    const rows = list.map((e) => {
      const me = e === this.player;
      const name = me ? (e.name || 'Tú') : (e.name || 'Soldado');
      return `<tr class="${me ? 'me' : ''}"><td class="nm"><i class="${e.alive ? '' : 'dead'}"></i>${esc(name)}</td><td>${e.kills || 0}</td><td>${e.deaths || 0}</td><td>${e.score || 0}</td></tr>`;
    }).join('');
    return `<table><thead><tr><th>Jugador</th><th>Bajas</th><th>Muertes</th><th>Puntos</th></tr></thead><tbody>${rows}</tbody></table>`;
  }

  render() {
    const m = this.match;
    if (!m) return;
    const teams = !!m.mode?.teams;
    const list = m.standings ? m.standings() : [...(m.participants || [])];
    const modeName = m.mode?.name || '';
    const t = Number.isFinite(m.timeLeft) ? fmtTime(m.timeLeft) : '∞';
    let body;
    if (teams) {
      const col = (id) => {
        const T = TEAM_UI[id];
        const score = m.scores?.[id] ?? 0;
        return `<div><div class="sb-team" style="border-color:${T.color}"><span style="color:${T.text}">${T.name}</span><b>${score}</b></div>${this._table(list.filter((e) => e.team === id))}</div>`;
      };
      body = `<div class="sb-cols">${col('A')}${col('B')}</div>`;
    } else {
      body = `<div class="sb-cols ffa"><div>${this._table(list)}</div></div>`;
    }
    const limit = Number.isFinite(m.mode?.scoreLimit) ? `Objetivo ${m.mode.scoreLimit} bajas` : 'Sin límite';
    this.el.innerHTML = `<div class="sb-head"><div class="sb-t">${esc(m.world?.name || 'Calle del Sol')}</div><div class="sb-m">${esc(modeName)} · ${limit} · ${t}</div></div>${body}`;
  }

  set(visible, dt = 0) {
    if (visible !== this.visible) {
      this.visible = visible;
      this.el.classList.toggle('on', visible);
      if (visible) {
        this.render();
        this._t = 0;
      }
    } else if (visible) {
      this._t += dt;
      if (this._t > 0.5) {
        this._t = 0;
        this.render();
      }
    }
  }
}
