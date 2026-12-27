// Menú de pausa: Continuar · Ajustes · Controles · Salir al menú (con confirmación).
//   const pm = new PauseMenu({ engine, bus, settings }); pm.onResume(cb); pm.onQuit(cb); pm.onSettingsChange(cb);
import { el, uiRoot, uiSound } from './dom.js';
import { SettingsPanel, listaDeControles } from './SettingsPanel.js';
import { NavegaMando } from './NavegaMando.js';
import { boton } from './glifos.js';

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
    this.nav = new NavegaMando({ mando: this.engine?.mando, bus: this.bus });
    const alDia = () => { if (this.abierta) { this._info(); this._miraMando(); } };
    this._offs = [this.bus?.on('mando:conectado', () => { this.nav.perdido = -1e9; alDia(); }), this.bus?.on('mando:desconectado', alDia)];
  }

  get abierta() { return this.root.classList.contains('open'); }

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
      const b = el('button.m-item', { type: 'button', class: `m-item${primary ? ' primary' : ''}`, 'data-volver': id === 'resume' && 'Continuar' }, [el('i'), el('span', { text: label })]);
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
    this.root.querySelector('.ma-asigna')?.remove();
    this.panel = null;
    this._setSel(null);
  }

  _panel(title, hint) {
    this._closePanel();
    const p = el('div.bdb-panel');
    const close = el('button.p-close', { type: 'button', text: 'Cerrar ✕', 'data-volver': 'Volver' });
    close.addEventListener('click', () => this._closePanel());
    p.append(close, el('h2', { text: title }));
    if (hint) p.append(el('div.p-hint', { text: hint }));
    this.root.append(p);
    this.panel = p;
    return p;
  }

  _open(id, opciones = {}) {
    if (id === 'resume') {
      this.hide();
      for (const cb of this._resume) cb();
      return;
    }
    if (id === 'settings') {
      const p = this._panel('Ajustes', 'Los cambios se guardan al instante');
      const sp = new SettingsPanel({
        settings: this.settings,
        bus: this.bus,
        engine: this.engine,
        inGame: true,
        tab: this.engine?.mando?.activo ? 'mando' : 'juego', // lo suyo, para quien lo tiene en la mano
        ...opciones,
        onChange: this._settingsCbs.length ? (partial) => { for (const cb of this._settingsCbs) cb(partial); } : null,
      });
      p.append(sp.el);
    } else if (id === 'controls') {
      const p = this._panel('Controles', '');
      p.append(listaDeControles());
    } else if (id === 'quit') {
      this._closePanel();
      const cf = el('div.bdb-confirm');
      const box = el('div');
      box.append(el('h4', { text: '¿Abandonar la partida?' }), el('p', { text: 'Perderás el progreso de esta partida y volverás al menú principal.' }));
      const row = el('div.cf-b');
      const yes = el('button.bdb-btn.danger', { type: 'button', text: 'Abandonar' });
      const no = el('button.bdb-btn', { type: 'button', text: 'Seguir jugando', 'data-foco': 1, 'data-volver': 'Cancelar' });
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
    this._setSel(id); // al abrir un panel se cierra el de antes, que lo borra
  }

  show() {
    this._closePanel();
    this.nav.olvida(this.root); // se empieza en Continuar
    this.root.classList.add('open');
    this._info();
    this._miraMando();
  }

  _info() {
    const name = { tdm: 'Duelo por equipos', ffa: 'Todos contra todos', practice: 'Práctica' };
    const modeId = this.engine?.__bdbMode || '';
    const perdido = !this.engine?.mando?.conectado && performance.now() - this.nav.perdido < 60e3;
    this.info.innerHTML = `${perdido ? '<div class="pz-perdido"><b>Se ha desconectado el mando</b><br>Enciéndelo y pulsa uno de sus botones, o sigue con teclado y ratón</div>' : ''
      }${this.engine?.world?.name || 'Calle del Sol'}${modeId ? ` · <b>${name[modeId] || modeId}</b>` : ''}<br><span class="nm-raton">Haz clic en <b>Continuar</b> para volver al combate</span><span class="nm-mando">Pulsa <i data-boton="PadB">${boton('PadB')}</i> para volver al combate</span>`;
  }

  /** Si el mando no se reconoce, se ofrece asignar sus botones. */
  async _miraMando() {
    const { mando } = this.engine || {};
    if (!mando?.conectado || mando.reconocido) return;
    const { mandoSinReconocer } = await import('./Avisos.js');
    if (this.abierta) mandoSinReconocer({ mando, bus: this.bus, alAsignar: () => this._open('settings', { tab: 'mando' }) });
  }

  hide() {
    this._closePanel();
    this.root.classList.remove('open');
  }

  dispose() {
    for (const off of this._offs) off?.();
    this.root.remove();
  }
}
