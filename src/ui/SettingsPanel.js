// Panel de ajustes compartido por el menú principal y el de pausa.
// Nunca modifica `settings` directamente si hay un receptor: envía objetos PARCIALES con solo las claves
// cambiadas (main.js hace Object.assign + saveSettings y aplica FOV/calidad/volúmenes).
import { el, uiSound } from './dom.js';
import { KEYMAP, saveSettings } from '../config.js';
import { filasDeCalidad } from './AjustesGraficos.js';

const DIFF = [['recluta', 'Recluta'], ['regular', 'Regular'], ['veterano', 'Veterano']];
const BACKENDS = [['auto', 'Auto'], ['webgpu', 'WebGPU'], ['webgl', 'WebGL2']];

const KEY_LABEL = (code) => {
  if (!code) return '—';
  if (code === 'Mouse0') return 'CLIC IZQ.';
  if (code === 'Mouse2') return 'CLIC DCHO.';
  if (code === 'Mouse1') return 'RUEDA';
  if (code.startsWith('Key')) return code.slice(3);
  if (code.startsWith('Digit')) return code.slice(5);
  const map = { ShiftLeft: 'MAYÚS', ShiftRight: 'MAYÚS DCHA.', ControlLeft: 'CTRL', Space: 'ESPACIO', Escape: 'ESC', Tab: 'TAB', ArrowUp: '↑', ArrowDown: '↓', ArrowLeft: '←', ArrowRight: '→' };
  return map[code] || code;
};

export const CONTROL_LIST = [
  ['Moverse', 'W A S D'],
  ['Saltar', KEY_LABEL(KEYMAP.jump?.[0])],
  ['Esprintar', KEY_LABEL(KEYMAP.sprint?.[0])],
  ['Agacharse / deslizar', `${KEY_LABEL(KEYMAP.crouch?.[0])} · ${KEY_LABEL(KEYMAP.crouch?.[1])}`],
  ['Disparar', KEY_LABEL(KEYMAP.fire?.[0])],
  ['Apuntar', KEY_LABEL(KEYMAP.ads?.[0])],
  ['Recargar', KEY_LABEL(KEYMAP.reload?.[0])],
  ['Arma principal / secundaria', `${KEY_LABEL(KEYMAP.primary?.[0])} · ${KEY_LABEL(KEYMAP.secondary?.[0])}`],
  ['Cambiar de arma', `${KEY_LABEL(KEYMAP.swap?.[0])} · RUEDA`],
  ['Granada (mantener = cocinar)', KEY_LABEL(KEYMAP.grenade?.[0])],
  ['Cuchillo', KEY_LABEL(KEYMAP.melee?.[0])],
  ['Inspeccionar arma', KEY_LABEL(KEYMAP.inspect?.[0])],
  ['Modo de fuego', 'B'],
  ['Racha de bajas', '4 · N'],
  ['Aguantar respiración (mira)', KEY_LABEL(KEYMAP.holdBreath?.[0])],
  ['Puntuaciones', KEY_LABEL(KEYMAP.scoreboard?.[0])],
  ['Pausa', KEY_LABEL(KEYMAP.pause?.[0])],
];

export class SettingsPanel {
  /**
   * @param {object} o
   * @param {object} o.settings  objeto de ajustes (se lee; solo se escribe si no hay onChange)
   * @param {(partial: object) => void} [o.onChange]
   * @param {object} [o.bus]
   * @param {object} [o.engine]  con él, la pestaña Gráficos dice quién frena y deja volver a medir el equipo
   * @param {string} [o.backendAtStart]  motor con el que arrancó (para avisar del reinicio)
   */
  constructor({ settings, onChange = null, bus = null, engine = null, inGame = false }) {
    this.engine = engine;
    this.settings = settings;
    this.onChange = onChange;
    this.bus = bus;
    this.inGame = inGame;
    this.tab = 'juego';
    this.backendAtStart = settings.backend;
    this.el = el('div.bdb-settings');
    this.render();
  }

  _emit(partial) {
    if (this.onChange) this.onChange(partial);
    else {
      Object.assign(this.settings, partial);
      saveSettings(this.settings);
    }
  }

  _slider({ label, hint, min, max, step, value, fmt = (v) => v, onInput }) {
    const out = el('output', { text: fmt(value) });
    const input = el('input', { type: 'range', min, max, step, value });
    const setP = () => input.style.setProperty('--p', `${((input.value - min) / (max - min)) * 100}%`);
    setP();
    input.addEventListener('input', () => {
      out.textContent = fmt(Number(input.value));
      setP();
      onInput(Number(input.value));
    });
    return el('div.bdb-row', null, [
      el('label', { html: `${label}${hint ? `<small>${hint}</small>` : ''}` }),
      el('div.bdb-slider', null, [input, out]),
    ]);
  }

  _seg({ label, hint, options, value, onPick }) {
    const seg = el('div.bdb-seg');
    for (const [id, name] of options) {
      const b = el('button', { type: 'button', text: name, class: id === value ? 'sel' : null });
      b.addEventListener('click', () => {
        for (const x of seg.children) x.classList.remove('sel');
        b.classList.add('sel');
        uiSound(this.bus, 'click');
        onPick(id);
      });
      seg.appendChild(b);
    }
    return el('div.bdb-row', null, [el('label', { html: `${label}${hint ? `<small>${hint}</small>` : ''}` }), seg]);
  }

  _toggle({ label, hint, value, onToggle }) {
    const t = el('div.bdb-toggle', { class: value ? 'bdb-toggle on' : 'bdb-toggle', role: 'switch' });
    t.addEventListener('click', () => {
      t.classList.toggle('on');
      uiSound(this.bus, 'click');
      onToggle(t.classList.contains('on'));
    });
    return el('div.bdb-row', null, [el('label', { html: `${label}${hint ? `<small>${hint}</small>` : ''}` }), t]);
  }

  render() {
    const s = this.settings;
    const root = this.el;
    root.innerHTML = '';
    const tabs = el('div.bdb-tabs');
    const names = [['juego', 'Juego'], ['graficos', 'Gráficos'], ['audio', 'Audio'], ['controles', 'Controles']];
    for (const [id, name] of names) {
      const b = el('button.bdb-tab', { type: 'button', text: name, class: `bdb-tab${id === this.tab ? ' sel' : ''}` });
      b.addEventListener('click', () => {
        this.tab = id;
        uiSound(this.bus, 'tab');
        this.render();
      });
      tabs.appendChild(b);
    }
    root.appendChild(tabs);
    const rows = el('div.bdb-rows');
    root.appendChild(rows);

    if (this.tab === 'juego') {
      rows.append(
        this._slider({ label: 'Sensibilidad del ratón', min: 0.2, max: 3, step: 0.05, value: s.sensitivity ?? 1, fmt: (v) => v.toFixed(2), onInput: (v) => this._emit({ sensitivity: v }) }),
        this._slider({ label: 'Sensibilidad apuntando', hint: 'Multiplicador al apuntar con la mira', min: 0.3, max: 1.3, step: 0.05, value: s.adsSensitivity ?? 0.85, fmt: (v) => v.toFixed(2), onInput: (v) => this._emit({ adsSensitivity: v }) }),
        this._toggle({ label: 'Invertir eje vertical', value: !!s.invertY, onToggle: (v) => this._emit({ invertY: v }) }),
        this._slider({ label: 'Campo de visión', hint: 'Horizontal equivalente en 16:9', min: 70, max: 100, step: 1, value: s.fov ?? 80, fmt: (v) => `${Math.round(v)}°`, onInput: (v) => this._emit({ fov: v }) }),
        this._toggle({ label: 'Nombres de los compañeros', hint: 'Marca y nombre sobre los de tu equipo a la vista', value: s.teamNames !== false, onToggle: (v) => this._emit({ teamNames: v }) }),
        this._seg({ label: 'Dificultad de los bots', hint: this.inGame ? 'Se aplica en la próxima partida' : null, options: DIFF, value: s.difficulty ?? 'regular', onPick: (v) => this._emit({ difficulty: v }) }),
      );
      const name = el('input.bdb-text', { type: 'text', maxlength: 16, value: s.playerName || 'Tú' });
      name.addEventListener('change', () => this._emit({ playerName: (name.value || 'Tú').trim().slice(0, 16) }));
      name.addEventListener('keydown', (e) => e.stopPropagation());
      rows.append(el('div.bdb-row', null, [el('label', { html: 'Nombre<small>Aparece en el marcador y en el feed de bajas</small>' }), name]));
    } else if (this.tab === 'graficos') {
      const calidad = filasDeCalidad(this), falla = this.engine?.guard.sinWebGPU;
      rows.append(
        ...calidad.arriba,
        this._seg({ label: 'Motor gráfico', hint: falla ? 'WebGPU ha fallado aquí: se usa WebGL2. Elígelo para volver a probar' : 'Auto elige WebGPU si está disponible', options: BACKENDS, value: s.backend ?? 'auto', onPick: (v) => { this._emit({ backend: v }); note.textContent = v !== this.backendAtStart || (falla && v === 'webgpu') ? 'Se aplicará al recargar la página.' : ''; } }),
        this._slider({ label: 'Campo de visión del arma', min: 46, max: 70, step: 1, value: s.vmFov ?? 56, fmt: (v) => `${Math.round(v)}°`, onInput: (v) => this._emit({ vmFov: v }) }),
        this._toggle({ label: 'Mostrar FPS', value: !!s.showFps, onToggle: (v) => this._emit({ showFps: v }) }),
      );
      const note = el('div.bdb-note');
      rows.append(note, ...calidad.abajo);
    } else if (this.tab === 'audio') {
      const vols = { master: 0.9, sfx: 1, music: 0.45, ui: 0.8, ambience: 0.7, ...(s.volumes || {}) };
      const mk = (key, label) => this._slider({ label, min: 0, max: 100, step: 1, value: Math.round((vols[key] ?? 1) * 100), fmt: (v) => `${Math.round(v)}`,
        onInput: (v) => { vols[key] = v / 100; this._emit({ volumes: { ...vols } }); } });
      rows.append(mk('master', 'Volumen general'), mk('sfx', 'Efectos'), mk('music', 'Música'), mk('ambience', 'Ambiente'), mk('ui', 'Interfaz'));
    } else {
      const keys = el('div.bdb-keys');
      for (const [a, k] of CONTROL_LIST) keys.append(el('div', null, [el('span', { text: a }), el('kbd', { text: k })]));
      rows.append(keys);
    }
  }
}
