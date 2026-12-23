// Feed de bajas (arriba a la derecha): asesino · arma · [cabeza] · víctima. Las rachas muestran su nombre.
import { el, esc } from '../dom.js';
import { weaponIcon, icon } from '../icons.js';
import { KILLSTREAKS } from '../../game/Killstreaks.js';

const MAX = 5;
const LIFE = 6.5;

export class KillFeed {
  constructor({ player, match }) {
    this.player = player;
    this.match = match;
    this.el = el('div.h-feed');
    this.items = []; // { node, t }
  }

  _nameHTML(e) {
    if (!e) return '';
    const teams = !!this.match?.mode?.teams;
    const isMe = e === this.player;
    const cls = isMe ? 'n' : teams ? (e.team === 'B' ? 'b' : 'a') : (isMe ? 'n' : 'b');
    const name = isMe ? (e.name || 'Tú') : (e.name || 'Soldado');
    return `<span class="${cls}">${esc(name)}</span>`;
  }

  add({ killer, victim, weaponId, headshot }) {
    const ks = KILLSTREAKS[weaponId];
    const me = killer === this.player && victim !== this.player;
    const dead = victim === this.player;
    const self = !killer || killer === victim;
    const hs = headshot ? `<span class="hs">${icon('head')}</span>` : '';
    const tag = ks ? `<span class="ks">${esc(ks.name)}</span>` : '';
    const html = self
      ? `${weaponIcon(weaponId || 'explosion')}${tag}${this._nameHTML(victim)}`
      : `${this._nameHTML(killer)}${tag}${weaponIcon(weaponId)}${hs}${this._nameHTML(victim)}`;
    const node = el('div.kf', { class: `kf${me ? ' me' : ''}${dead ? ' dead' : ''}`, html });
    this.el.appendChild(node);
    this.items.push({ node, t: LIFE });
    while (this.items.length > MAX) this.items.shift().node.remove();
  }

  update(dt) {
    for (let i = this.items.length - 1; i >= 0; i--) {
      const it = this.items[i];
      it.t -= dt;
      if (it.t < 0.6 && !it.fading) {
        it.fading = true;
        it.node.style.opacity = '0';
      }
      if (it.t <= 0) {
        it.node.remove();
        this.items.splice(i, 1);
      }
    }
  }

  clear() {
    for (const it of this.items) it.node.remove();
    this.items = [];
  }
}
