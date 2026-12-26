// Menú de pausa: Continuar · Ajustes · Controles · Salir al menú (con confirmación).
//   const pm = new PauseMenu({ engine, bus, settings }); pm.onResume(cb); pm.onQuit(cb); pm.onSettingsChange(cb);
import { el, uiRoot, uiSound } from './dom.js';
import { SettingsPanel, CONTROL_LIST } from './SettingsPanel.js';

export class PauseMenu {
  constructor({ engine, bus, settings }) {
    this.engine = engine;
    this.bus = bus || engine?.bus;
    this.settings = settings || engine?.settings || {};
    this._resume = [];
    this._quit = [];
    this._settingsCbs = [];
    this.panel = null;
    this._build();
  }

  onResume(cb) { this._resume.push(cb); }

  onQuit(cb) { this._quit.push(cb); }

  onSettingsChange(cb) { this._settingsCbs.push(cb); }

  _build() {
    const root = el('div.bdb-ui.bdb-pause');
    const left = el('div.pz-left');
    left.append(el('div.pz-k', { text: 'PARTIDA EN PAUSA' }), el('div.pz-t', { text: 'PAUSA' }));
    const nav = el('div.m-nav');
    const items = [
      ['resume', 'Continuar', true],
      ['settings', 'Ajustes'],
      ['controls', 'Controles'],
      ['quit', 'Salir al menú'],
    ];
    this.navItems = {};
    for (const [id, label, primary] of items) {
      const b = el('button.m-item', { type: 'button', class: `m-item${primary ? ' primary' : ''}` }, [el('i'), el('span', { text: label })]);
      b.addEventListener('mouseenter', () => uiSound(this.bus, 'hover'));
      b.addEventListener('click', () => {
        uiSound(this.bus, 'click');
        this._open(id);
      });
      this.navItems[id] = b;
      nav.append(b);
    }
    left.append(nav);
    this.info = el('div.pz-info');
    left.append(this.info);
    root.append(left);
    // reutilizamos los estilos del menú principal para los elementos de navegación
    root.classList.add('bdb-menu-like');
    this.root = root;
    uiRoot().appendChild(root);
  }

  _setSel(id) {
    for (const [k, b] of Object.entries(this.navItems)) b.classList.toggle('sel', k === id);
  }

  _closePanel() {
    if (this.panel) this.panel.remove();
    this.panel = null;
    this._setSel(null);
  }

  _panel(title, hint) {
    this._closePanel();
    const p = el('div.bdb-panel');
    const close = el('button.p-close', { type: 'button', text: 'Cerrar ✕' });
    close.addEventListener('click', () => this._closePanel());
    p.append(close, el('h2', { text: title }));
    if (hint) p.append(el('div.p-hint', { text: hint }));
    this.root.append(p);
    this.panel = p;
    return p;
  }

  _open(id) {
    if (id === 'resume') {
      this.hide();
      for (const cb of this._resume) cb();
      return;
    }
    this._setSel(id);
    if (id === 'settings') {
      const p = this._panel('Ajustes', 'Los cambios se guardan al instante');
      const sp = new SettingsPanel({
        settings: this.settings,
        bus: this.bus,
        engine: this.engine,
        inGame: true,
        onChange: this._settingsCbs.length ? (partial) => { for (const cb of this._settingsCbs) cb(partial); } : null,
      });
      p.append(sp.el);
    } else if (id === 'controls') {
      const p = this._panel('Controles', '');
      const keys = el('div.bdb-keys');
      for (const [a, k] of CONTROL_LIST) keys.append(el('div', null, [el('span', { text: a }), el('kbd', { text: k })]));
      p.append(keys);
    } else if (id === 'quit') {
      this._closePanel();
      const cf = el('div.bdb-confirm');
      const box = el('div');
      box.append(el('h4', { text: '¿Abandonar la partida?' }), el('p', { text: 'Perderás el progreso de esta partida y volverás al menú principal.' }));
      const row = el('div.cf-b');
      const yes = el('button.bdb-btn.danger', { type: 'button', text: 'Abandonar' });
      const no = el('button.bdb-btn', { type: 'button', text: 'Seguir jugando' });
      no.addEventListener('click', () => { cf.remove(); this._setSel(null); });
      yes.addEventListener('click', () => {
        cf.remove();
        this.hide();
        for (const cb of this._quit) cb();
      });
      row.append(yes, no);
      box.append(row);
      cf.append(box);
      this.root.append(cf);
      this.panel = cf;
    }
  }

  show() {
    this._closePanel();
    this.root.classList.add('open');
    const name = { tdm: 'Duelo por equipos', ffa: 'Todos contra todos', practice: 'Práctica' };
    const modeId = this.engine?.__bdbMode || '';
    this.info.innerHTML = `${this.engine?.world?.name || 'Calle del Sol'}${modeId ? ` · <b>${name[modeId] || modeId}</b>` : ''}<br>Haz clic en <b>Continuar</b> para volver al combate`;
  }

  hide() {
    this._closePanel();
    this.root.classList.remove('open');
  }

  dispose() {
    this.root.remove();
  }
}
