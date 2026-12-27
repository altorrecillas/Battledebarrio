// Panel de ajustes compartido por el menú principal y el de pausa.
// Nunca modifica `settings` directamente si hay un receptor: envía objetos PARCIALES con solo las claves
// cambiadas (main.js hace Object.assign + saveSettings y aplica FOV/calidad/volúmenes).
import { el, esc, uiRoot, uiSound } from './dom.js';
import { KEYMAP, MANDO_BASE, saveSettings } from '../config.js';
import { filasDeCalidad } from './AjustesGraficos.js';
import { boton, botonDe } from './glifos.js';
import { NavegaMando } from './NavegaMando.js';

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

// Qué hace, con qué tecla y con qué acción se busca el botón del mando
const CONTROLES = [
  ['Moverse', 'W A S D', 'mover'],
  ['Mirar', 'RATÓN', 'mirar'],
  ['Saltar / trepar', KEY_LABEL(KEYMAP.jump?.[0]), 'jump'],
  ['Esprintar', KEY_LABEL(KEYMAP.sprint?.[0]), 'sprint'],
  ['Agacharse / deslizar', `${KEY_LABEL(KEYMAP.crouch?.[0])} · ${KEY_LABEL(KEYMAP.crouch?.[1])}`, 'crouch'],
  ['Disparar', KEY_LABEL(KEYMAP.fire?.[0]), 'fire'],
  ['Apuntar', KEY_LABEL(KEYMAP.ads?.[0]), 'ads'],
  ['Recargar', KEY_LABEL(KEYMAP.reload?.[0]), 'reload'],
  ['Arma principal', KEY_LABEL(KEYMAP.primary?.[0]), 'primary'],
  ['Arma secundaria', KEY_LABEL(KEYMAP.secondary?.[0]), 'secondary'],
  ['Cambiar de arma', `${KEY_LABEL(KEYMAP.swap?.[0])} · RUEDA`, 'swap'],
  ['Cambiar por un arma del suelo (mando: mantener)', KEY_LABEL(KEYMAP.interact?.[0]), 'interact'],
  ['Granada (mantener = cocinar)', KEY_LABEL(KEYMAP.grenade?.[0]), 'grenade'],
  ['Cuchillo', KEY_LABEL(KEYMAP.melee?.[0]), 'melee'],
  ['Inspeccionar arma', KEY_LABEL(KEYMAP.inspect?.[0]), 'inspect'],
  ['Modo de fuego', 'B', 'fireMode'],
  ['Racha de bajas', '4 · N', 'streak'],
  ['Aguantar respiración (mira)', KEY_LABEL(KEYMAP.holdBreath?.[0]), 'holdBreath'],
  ['Puntuaciones', KEY_LABEL(KEYMAP.scoreboard?.[0]), 'scoreboard'],
  ['Pausa', KEY_LABEL(KEYMAP.pause?.[0]), 'pause'],
];

/** Lista de controles, con la tecla y el botón del mando (el del esquema elegido). */
export function listaDeControles() {
  return el('div.bdb-keys', null, CONTROLES.map(([que, teclas, accion]) => {
    const b = botonDe(accion);
    return el('div', null, [el('span', { text: que }), el('kbd', { text: teclas }), el('span.k-mando', null, b ? el('i', { 'data-boton': b, html: boton(b) }) : null)]);
  }));
}

export class SettingsPanel {
  /**
   * @param {object} o
   * @param {object} o.settings  objeto de ajustes (se lee; solo se escribe si no hay onChange)
   * @param {(partial: object) => void} [o.onChange]
   * @param {object} [o.bus]
   * @param {object} [o.engine]  con él, la pestaña Gráficos dice quién frena y deja volver a medir el equipo
   * @param {string} [o.tab]  pestaña con la que se abre
   */
  constructor({ settings, onChange = null, bus = null, engine = null, inGame = false, tab = 'juego' }) {
    this.engine = engine;
    this.settings = settings;
    this.onChange = onChange;
    this.bus = bus;
    this.inGame = inGame;
    this.tab = tab;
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
    const names = [['juego', 'Juego'], ['graficos', 'Gráficos'], ['audio', 'Audio'], ['mando', 'Mando'], ['controles', 'Controles']];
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
        this._slider({ label: 'Sensibilidad del ratón apuntando', hint: 'Multiplicador al apuntar con la mira', min: 0.3, max: 1.3, step: 0.05, value: s.adsSensitivity ?? 0.85, fmt: (v) => v.toFixed(2), onInput: (v) => this._emit({ adsSensitivity: v }) }),
        this._toggle({ label: 'Invertir eje vertical del ratón', value: !!s.invertY, onToggle: (v) => this._emit({ invertY: v }) }),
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
    } else if (this.tab === 'mando') this._mando(rows);
    else rows.append(listaDeControles());
  }

  // ------------------------------------------------------------------ pestaña Mando
  _mando(rows) {
    const mando = this.engine?.mando, s = { ...MANDO_BASE, ...this.settings.mando };
    const pon = (clave, valor) => {
      this._emit({ mando: { ...MANDO_BASE, ...this.settings.mando, [clave]: valor } });
      mando?.ajusta(this.settings.mando); // main.js ya lo hace; esto vale para cuando el panel guarda por su cuenta
    };
    const desliza = (clave, label, min, max, step, hint = null, fmt = (v) => v.toFixed(2)) => this._slider({ label, hint, min, max, step, value: s[clave], fmt, onInput: (v) => pon(clave, v) });
    const elige = (clave, label, options, hint = null) => {
      const f = this._seg({ label, hint, options, value: s[clave], onPick: (v) => pon(clave, v) });
      f.classList.add('ma-ancha');
      return f;
    };
    const conmuta = (clave, label, hint = null) => this._toggle({ label, hint, value: s[clave], onToggle: (v) => pon(clave, v) });
    const pct = (v) => `${Math.round(v * 100)} %`;

    if (mando) rows.append(...this._estadoDelMando(mando));
    const vibra = desliza('vibracion', 'Vibración', 0, 1, 0.05, null, (v) => (v ? pct(v) : 'No'));
    const probar = el('button.bdb-btn', { type: 'button', text: 'Probar' });
    probar.addEventListener('click', () => mando?.vibra(0.9, 0.5, 350, { prueba: true }));
    const caja = vibra.querySelector('.bdb-slider'), dos = el('div.ma-vibra');
    caja.replaceWith(dos);
    dos.append(caja, probar);

    const fabrica = el('button.bdb-btn', { type: 'button', text: 'Valores de fábrica', 'data-ayuda': 'Restaurar' });
    fabrica.addEventListener('click', () => {
      uiSound(this.bus, 'click');
      this._emit({ mando: { ...MANDO_BASE, asignaciones: this.settings.mando?.asignaciones || {} } }); // los botones asignados a mano no son un ajuste de gusto: se quedan
      mando?.ajusta(this.settings.mando);
      this.render();
    });

    const esquemas = { normal: 'RT dispara, LT apunta, B se agacha', tactico: 'Como el normal, con agacharse y cuchillo cambiados', gatillos: 'RB dispara y LB apunta; granada y racha, en los gatillos' };
    const esquema = this._seg({ label: 'Esquema', hint: esquemas[s.esquema], options: [['normal', 'Normal'], ['tactico', 'Táctico'], ['gatillos', 'Arriba']], value: s.esquema,
      onPick: (v) => { pon('esquema', v); esquema.querySelector('small').textContent = esquemas[v]; } });
    esquema.classList.add('ma-ancha');

    const sensX = desliza('sensX', 'Sensibilidad horizontal', 0.2, 3, 0.05);
    sensX.querySelector('input').dataset.foco = 1;
    rows.append(
      el('h3', { text: 'Mirar y apuntar' }),
      sensX,
      desliza('sensY', 'Sensibilidad vertical', 0.2, 3, 0.05),
      desliza('adsSens', 'Sensibilidad apuntando', 0.2, 1.5, 0.05, 'Multiplicador al apuntar con la mira'),
      elige('ayuda', 'Ayuda de puntería', [['normal', 'Normal'], ['suave', 'Suave'], ['no', 'Sin ayuda']], 'Frena la mira al pasar sobre un enemigo'),
      elige('curva', 'Respuesta de la palanca', [['progresiva', 'Progresiva'], ['lineal', 'Lineal']], 'Progresiva: más fina cerca del centro'),
      conmuta('invertirY', 'Invertir eje vertical'),
      el('h3', { text: 'Botones' }),
      esquema,
      elige('apuntar', 'Apuntar', [['mantener', 'Mantener'], ['alternar', 'Pulsar una vez']]),
      elige('correr', 'Correr', [['pulsar', 'Pulsar una vez'], ['mantener', 'Mantener'], ['auto', 'Siempre']]),
      conmuta('zurdo', 'Palancas para zurdos', 'Moverse con la derecha y mirar con la izquierda'),
      el('h3', { text: 'Palancas y vibración' }),
      desliza('zonaIzq', 'Zona muerta izquierda', 0, 0.4, 0.01, 'Súbela si el soldado anda solo', pct),
      desliza('zonaDer', 'Zona muerta derecha', 0, 0.4, 0.01, 'Súbela si la vista se mueve sola', pct),
      vibra,
      el('div.ag-botones', null, [fabrica]),
    );
  }

  /** Qué ve el navegador, con el mando dibujado y encendido en directo, o qué hacer si no ve ninguno. */
  _estadoDelMando(mando) {
    const estado = el('div.ma-estado'), que = el('div.ma-que', { role: 'status' }), nota = el('div.bdb-note', { role: 'status' });
    const informe = el('textarea.ag-informe', { readonly: true, rows: 7, spellcheck: 'false' });
    informe.hidden = true;
    informe.addEventListener('keydown', (e) => e.stopPropagation());
    const btn = (texto, hace) => {
      const b = el('button.bdb-btn', { type: 'button', text: texto });
      b.addEventListener('click', () => { uiSound(this.bus, 'click'); nota.textContent = ''; hace(); });
      return b;
    };
    const asignar = btn('Asignar botones', () => {
      if (!mando.conectado) nota.textContent = 'Primero pulsa un botón del mando, para que el navegador lo enseñe';
      else asignaBotones({ mando, raiz: this.el.closest('.bdb-menu, .bdb-pause') || uiRoot(), bus: this.bus, alTerminar: () => { firma = null; } });
    });
    const probar = btn('Probar botones', () => prueba(estado.dataset.captura == null));
    const quitar = btn('Quitar lo asignado', () => { mando.borraAsignacion(); firma = null; nota.textContent = 'Vuelve a usarse la traducción de siempre'; });
    const copiar = btn('Copiar informe', async () => {
      informe.value = mando.informe();
      informe.hidden = false; // a la vista: se ve qué lleva, y si el navegador no deja copiar se copia a mano
      informe.scrollIntoView({ block: 'nearest' });
      nota.textContent = (await copia(informe.value, informe)) ? 'Copiado. No lleva tu nombre ni se envía a ningún sitio' : 'Selecciónalo y cópialo con Ctrl+C';
    });
    const prueba = (si) => { // los botones solo se encienden en el dibujo, sin mover el menú
      if (si && !mando.conectado) { nota.textContent = 'Primero pulsa un botón del mando, para que el navegador lo enseñe'; return; }
      if (si) estado.dataset.captura = 'Mantener para terminar'; else delete estado.dataset.captura;
      probar.textContent = si ? 'Terminar la prueba' : 'Probar botones';
      nota.textContent = si ? 'Pulsa lo que quieras: se enciende en el dibujo. Para terminar, mantén pulsado B un segundo' : '';
      conB = 0;
    };

    let firma = null, d = null, crudo = null, conB = 0, puesto = false, cuando = 0;
    const pinta = (dt = 0) => {
      if (estado.isConnected) puesto = true;
      else if (puesto) { quita(); return; }
      const f = `${mando.id}|${mando.reconocido}|${mando.familia}|${mando.lista().length}`;
      if (f !== firma) {
        firma = f;
        d = dibujoDeMando(mando.familia);
        estado.classList.toggle('sin', !mando.conectado); // sin mando, el sitio es para los pasos
        crudo = mando.conectado ? tiraCruda(mando.crudo()) : null;
        this._queMando(que, mando);
        if (mando.conectado && !mando.reconocido) asignar.dataset.foco = 0; else delete asignar.dataset.foco; // es lo primero que le hace falta
        if (crudo) que.append(crudo.el);
        estado.replaceChildren(...(mando.conectado ? [d.svg, que] : [que]));
        quitar.hidden = !this.settings.mando?.asignaciones?.[mando.id] && !mando.ajustes?.asignaciones?.[mando.id];
        if (!mando.conectado && estado.dataset.captura != null) prueba(false);
      }
      if (!mando.conectado) return;
      d.pinta(mando);
      const t = performance.now();
      if (t - cuando > 45) { cuando = t; crudo.pinta(mando.crudo()); }
      if (estado.dataset.captura != null) {
        conB = mando.mantiene('PadB') ? conB + dt : 0;
        if (conB > 1) prueba(false);
      }
    };
    const quita = mando.alSondear(pinta);
    pinta();
    return [estado, el('div.ag-botones', null, [probar, asignar, copiar, quitar]), nota, informe];
  }

  _queMando(que, mando) {
    const otros = mando.lista().filter((m) => !m.elegido).map((m) => m.nombre);
    if (mando.conectado) {
      que.dataset.es = mando.reconocido ? 'listo' : 'duda';
      const aMano = mando.lista().find((m) => m.elegido)?.tabla === 'asignada a mano';
      que.innerHTML = `<h4>${esc(mando.nombre)}</h4><p>${mando.reconocido ? `Conectado y ${aMano ? 'con los botones que le has asignado' : 'reconocido'}: listo para jugar.`
        : 'Conectado, pero <b>no se sabe qué botón es cada uno</b> y puede que estén cambiados. Pulsa «Asignar botones».'}${otros.length ? ` También está: ${esc(otros.join(', '))}; se usa el que toques.` : ''}</p>`;
      return;
    }
    que.dataset.es = 'nada';
    if (mando.fallo) { que.innerHTML = `<h4>Sin acceso a los mandos</h4><p>${esc(mando.fallo[0].toUpperCase() + mando.fallo.slice(1))}. Prueba con Brave, Chrome, Edge o Firefox al día.</p>`; return; }
    const orden = ordenFlatpak();
    que.innerHTML = `<h4>El navegador no ve ningún mando</h4><ol>
      <li>Con esta página delante, <b>pulsa la A del mando</b>. Hasta entonces el navegador no lo enseña, aunque el sistema diga que está conectado.</li>
      ${orden ? `<li>¿Instalaste el navegador desde la <b>tienda de aplicaciones</b> (Flatpak)? Lo es si en <code>${navigator.brave ? 'brave' : 'chrome'}://version</code> su ruta empieza por <code>/app/</code>, y así no ve los mandos. Pega esta orden en un terminal, <b>cierra el navegador del todo</b> y ábrelo con el mando ya encendido:<br><code class="ma-copia">${orden}</code></li>` : ''}
      <li>¿Parpadea la luz del mando? No ha terminado de conectarse: quítalo del Bluetooth y empareja otra vez, o usa el cable. Y cierra <b>Steam</b> del todo: se queda con el mando.</li></ol>`;
    if (!orden) return;
    const b = el('button.bdb-btn.ma-orden', { type: 'button', text: 'Copiar la orden' });
    b.addEventListener('click', async () => { uiSound(this.bus, 'click'); b.textContent = (await copia(orden, que.querySelector('.ma-copia'))) ? 'Copiada' : 'Cópiala con Ctrl+C'; });
    que.querySelector('.ma-copia').after(b);
  }
}

// -------------------------------------------------------------------- piezas de la pestaña Mando
/** La orden que deja ver los mandos a un navegador instalado como Flatpak en Linux: sin ella no puede leer /run/udev y los descarta todos. '' si no viene al caso. */
function ordenFlatpak() {
  const n = navigator, ua = n.userAgent;
  if (!/Linux/.test(ua) || /Android/.test(ua) || !/Chrome\//.test(ua)) return '';
  const id = n.brave ? 'com.brave.Browser' : /Edg\//.test(ua) ? 'com.microsoft.Edge' : n.userAgentData?.brands?.some((b) => b.brand === 'Google Chrome') ? 'com.google.Chrome' : 'org.chromium.Chromium';
  return `flatpak override --user --filesystem=/run/udev:ro ${id}`;
}

/** Al portapapeles; si no deja, lo selecciona en `nodo` y lo intenta a la antigua. → true si se ha copiado */
async function copia(texto, nodo) {
  try { await navigator.clipboard.writeText(texto); return true; } catch { /* sin permiso */ }
  if (nodo.select) { nodo.focus(); nodo.select(); } else getSelection().selectAllChildren(nodo);
  try { return document.execCommand('copy'); } catch { return false; }
}

/** Los botones y los ejes tal como los da el navegador: sirve aunque el mando no se reconozca. */
function tiraCruda({ botones, ejes }) {
  const b = botones.map((_, i) => el('i', { text: i })), a = ejes.map(() => el('u'));
  return {
    el: el('div.ma-crudo', null, [el('span', { text: `Lo que manda: ${botones.length} botones y ${ejes.length} ejes` }), ...b, ...a]),
    pinta(c) {
      if (!c) return;
      for (let i = 0; i < b.length; i++) b[i].classList.toggle('on', c.botones[i] > 0.3);
      for (let i = 0; i < a.length; i++) a[i].style.setProperty('--v', Math.max(-1, Math.min(1, c.ejes[i] || 0)).toFixed(2));
    },
  };
}

/** Dibujo de un mando cualquiera. pinta(mando) enciende lo que esté pulsado; pide(cod) señala un control. */
function dibujoDeMando(familia) {
  const ps = familia === 'ps';
  const izq = ps ? [121, 119] : [88, 83], cruz = ps ? [86, 83] : [119, 120], der = [181, 119], cara = [214, 83];
  const caras = ps ? { PadA: '×', PadB: '○', PadX: '□', PadY: '△' } : { PadA: 'A', PadB: 'B', PadX: 'X', PadY: 'Y' };
  const g = (cod, x, y, dentro) => `<g data-p="${cod}" transform="translate(${x} ${y})">${dentro}</g>`;
  const boton = (cod, x, y, r, t = '') => g(cod, x, y, `<circle class="pieza" r="${r}"/>${t ? `<text>${t}</text>` : ''}`);
  const palanca = (cod, [x, y], t) => `<circle class="hueco" cx="${x}" cy="${y}" r="20"/><g data-palo="${cod}">${g(cod, x, y, `<circle class="pieza" r="12.5"/><text>${t}</text>`)}</g>`;
  const brazo = (cod, giro) => `<g data-p="${cod}" transform="translate(${cruz}) rotate(${giro})"><path class="pieza" d="M-5.5-19H5.5V-6L0 0L-5.5-6Z"/></g>`;
  const gatillo = (cod, x, t) => `<g data-p="${cod}"><rect class="hueco" x="${x}" y="3" width="44" height="21" rx="6"/><rect class="nivel" data-nivel="${cod}" x="${x + 2}" y="22" width="40" height="0"/><text x="${x + 22}" y="13.5">${t}</text><rect class="pieza" fill-opacity="0" x="${x}" y="3" width="44" height="21" rx="6"/></g>`;
  const hombro = (cod, x, t) => g(cod, x, 34, `<rect class="pieza" x="-30" y="-6.5" width="60" height="13" rx="6"/><text>${t}</text>`);
  const caja = el('div', { html: `<svg class="ma-dibujo" viewBox="0 0 300 196" aria-hidden="true">
    ${gatillo('PadLT', 64, ps ? 'L2' : 'LT')}${gatillo('PadRT', 192, ps ? 'R2' : 'RT')}${hombro('PadLB', 86, ps ? 'L1' : 'LB')}${hombro('PadRB', 214, ps ? 'R1' : 'RB')}
    <path class="cuerpo" d="M72 46C92 40 112 42 126 49H174C188 42 208 40 228 46C254 55 267 94 276 134C284 172 268 192 250 188C231 184 221 158 205 147C196 141 188 143 181 143H119C112 143 104 141 95 147C79 158 69 184 50 188C32 192 16 172 24 134C33 94 46 55 72 46Z"/>
    <circle class="hueco" cx="${cruz[0]}" cy="${cruz[1]}" r="21.5"/>${brazo('PadUp', 0)}${brazo('PadRight', 90)}${brazo('PadDown', 180)}${brazo('PadLeft', 270)}
    ${palanca('PadLS', izq, 'L')}${palanca('PadRS', der, 'R')}
    ${boton('PadY', cara[0], cara[1] - 18, 9.5, caras.PadY)}${boton('PadX', cara[0] - 18, cara[1], 9.5, caras.PadX)}${boton('PadB', cara[0] + 18, cara[1], 9.5, caras.PadB)}${boton('PadA', cara[0], cara[1] + 18, 9.5, caras.PadA)}
    ${boton('PadView', 133, 74, 6)}${boton('PadMenu', 167, 74, 6)}<path class="flecha" data-flecha d=""/></svg>` });
  const svg = caja.firstElementChild, p = {}, palos = [svg.querySelector('[data-palo="PadLS"]'), svg.querySelector('[data-palo="PadRS"]')], flecha = svg.querySelector('[data-flecha]');
  for (const e of svg.querySelectorAll('[data-p]')) p[e.dataset.p] = e;
  const niveles = [...svg.querySelectorAll('[data-nivel]')];
  return {
    svg,
    piezas: p,
    pinta(m) {
      for (const c in p) p[c].classList.toggle('on', m.mantiene(c));
      palos[0].setAttribute('transform', `translate(${(m.izq.x * 8).toFixed(1)} ${(-m.izq.y * 8).toFixed(1)})`);
      palos[1].setAttribute('transform', `translate(${(m.der.x * 8).toFixed(1)} ${(-m.der.y * 8).toFixed(1)})`);
      niveles.forEach((n, i) => { const h = 17 * (i ? m.rt : m.lt); n.setAttribute('height', h.toFixed(1)); n.setAttribute('y', (22 - h).toFixed(1)); });
    },
    pide(cod) {
      for (const c in p) p[c].classList.toggle('pide', c === cod || (c === 'PadLS' && /^l[xy]$/.test(cod)) || (c === 'PadRS' && /^r[xy]$/.test(cod)));
      const c = /^([lr])([xy])$/.exec(cod || ''), [x, y] = c?.[1] === 'l' ? izq : der;
      flecha.setAttribute('d', !c ? '' : c[2] === 'x' ? `M${x + 17} ${y}H${x + 38}M${x + 30} ${y - 8}L${x + 38} ${y}L${x + 30} ${y + 8}` : `M${x} ${y - 17}V${y - 38}M${x - 8} ${y - 30}L${x} ${y - 38}L${x + 8} ${y - 30}`);
    },
  };
}

// Qué se pide, en este orden. Las palancas, hacia la derecha y hacia arriba (así lo espera Mando.guardaAsignacion)
const PASOS = [
  ['PadA', 'A', 'De los cuatro botones de la derecha, el de abajo'], ['PadB', 'B', 'De los cuatro botones de la derecha, el de la derecha'],
  ['PadX', 'X', 'De los cuatro botones de la derecha, el de la izquierda'], ['PadY', 'Y', 'De los cuatro botones de la derecha, el de arriba'],
  ['PadLB', 'LB', 'Arriba, por delante: el botón izquierdo, el que está sobre el gatillo'], ['PadRB', 'RB', 'Arriba, por delante: el botón derecho, el que está sobre el gatillo'],
  ['PadLT', 'LT', 'El gatillo izquierdo, hasta el fondo'], ['PadRT', 'RT', 'El gatillo derecho, hasta el fondo'],
  ['PadView', 'Vista', 'El pequeño del centro, a la izquierda. A veces pone «Back», «Select» o «Share»'], ['PadMenu', 'Menú', 'El pequeño del centro, a la derecha. A veces pone «Start» u «Options»'],
  ['PadUp', 'Cruceta arriba', 'La cruz de direcciones, hacia arriba'], ['PadDown', 'Cruceta abajo', 'La cruz de direcciones, hacia abajo'],
  ['PadLeft', 'Cruceta izquierda', 'La cruz de direcciones, a la izquierda'], ['PadRight', 'Cruceta derecha', 'La cruz de direcciones, a la derecha'],
  ['PadLS', 'Palanca izquierda, pulsada', 'Empújala hacia dentro, como un botón, hasta que haga clic'], ['PadRS', 'Palanca derecha, pulsada', 'Empújala hacia dentro, como un botón, hasta que haga clic'],
  ['lx', 'Palanca izquierda →', 'Muévela a la derecha hasta el tope'], ['ly', 'Palanca izquierda ↑', 'Muévela hacia arriba hasta el tope'],
  ['rx', 'Palanca derecha →', 'Muévela a la derecha hasta el tope'], ['ry', 'Palanca derecha ↑', 'Muévela hacia arriba hasta el tope'],
];
const esPalanca = (cod) => cod.length === 2;
const mismo = (a, b, ejeEntero) => !!a && !!b && (a.b !== undefined ? a.b === b.b : a.a !== undefined && a.a === b.a && (ejeEntero || (a.v !== undefined ? Math.abs(a.v - (b.v ?? 9)) < 0.1 : a.s === b.s)));

/** Pide uno a uno los botones y las palancas, los guarda para ese mando y deja probarlos. Mientras pide, el mando está ocupado: se sale manteniendo un botón. */
function asignaBotones({ mando, raiz, bus, alTerminar }) {
  const cf = el('div.bdb-confirm.ma-asigna', { role: 'dialog' }), caja = el('div'), d = dibujoDeMando(mando.familia);
  const paso = el('div.ma-paso'), titulo = el('h4'), dice = el('p', { role: 'status' }), fila = el('div.cf-b'), salir = el('div.ma-salir');
  caja.append(d.svg, paso, titulo, dice, fila, salir);
  cf.append(caja);
  raiz.append(cf);
  const antes = mando.ajustes?.asignaciones?.[mando.id];
  let mapa = {}, i = 0, orden = null, fin = false, prueba = null, conB = 0, quieto = 0;

  const cierra = () => { fin = true; mando.cancelaCaptura(); quita(); cf.remove(); alTerminar?.(); };
  const quita = mando.alSondear((dt) => {
    if (!cf.isConnected) { fin = true; quita(); mando.cancelaCaptura(); return; }
    if (cf.dataset.captura == null || prueba) d.pinta(mando);
    if (!prueba) return;
    conB = mando.mantiene('PadB') ? conB + dt : 0;
    quieto = mando.crudo()?.botones.some((v) => v > 0.3) ? 0 : quieto + dt;
    if (conB > 1 || quieto > 12) prueba(); // sin tocar nada también: puede que la B sea justo la que falta
  });
  const pon = (botones) => {
    fila.replaceChildren(...botones.map(([texto, hace, mas = {}]) => {
      const b = el('button.bdb-btn', { type: 'button', text: texto, ...mas });
      if (mas['data-foco']) b.classList.add('va');
      b.addEventListener('click', () => { uiSound(bus, 'click'); hace(); });
      return b;
    }));
    salir.textContent = '';
    NavegaMando.actual?.olvida(cf); // botones nuevos: el foco, en el que toca
  };
  const di = (p, t, x) => { paso.textContent = p; titulo.textContent = t; dice.textContent = x; };
  const manda = (o) => { orden = o; mando.cancelaCaptura(); };

  const empieza = () => { prueba = null; mapa = {}; i = 0; for (const c in d.piezas) d.piezas[c].classList.remove('hecho', 'on'); pide(); };

  const pide = async () => {
    cf.dataset.captura = '';
    pon([['Saltar', () => manda('salta')], ['Anterior', () => manda('atras')], ['Cancelar', cierra, { 'data-volver': 'Cancelar' }]]);
    salir.textContent = 'Mantén un botón para salir · Espera 12 s para saltar';
    let aviso = '', puesto = -1; // el último paso puesto en esta tanda
    while (i < PASOS.length) {
      const [cod, nombre, donde] = PASOS[i];
      d.pide(cod);
      di(`${esPalanca(cod) ? 'Mueve' : 'Pulsa'} · ${i + 1} de ${PASOS.length}`, nombre, aviso || donde);
      aviso = '';
      const c = await mando.captura({ sujeto: 1.5 }), o = orden;
      orden = null;
      if (fin) return;
      if (o === 'salta') { delete mapa[cod]; i++; puesto = -1; continue; }
      if (o === 'atras') { puesto = -1; i = Math.max(0, i - 1); d.piezas[PASOS[i][0]]?.classList.remove('hecho'); continue; }
      if (!c) { para(); return; }
      if (c.sujeto) { // ese botón se había apuntado al apretarlo: no cuenta
        if (puesto >= 0) { i = puesto; delete mapa[PASOS[i][0]]; d.piezas[PASOS[i][0]]?.classList.remove('hecho'); }
        if (Object.keys(mapa).length) para(true); else cierra();
        return;
      }
      const ya = PASOS.slice(0, i).find(([k]) => mismo(mapa[k], c, esPalanca(k) && esPalanca(cod)));
      if (ya) { aviso = `Ese ya lo has puesto en «${ya[1]}». Prueba otra vez, o salta este si tu mando no lo tiene`; uiSound(bus, 'hover'); puesto = -1; continue; }
      mapa[cod] = c;
      puesto = i;
      d.piezas[cod]?.classList.add('hecho');
      uiSound(bus, 'click');
      i++;
    }
    acaba();
  };

  const para = (sujeto = false) => { // doce segundos sin tocar nada, se ha ido el mando o han mantenido un botón para salir
    delete cf.dataset.captura;
    d.pide(null);
    if (!mando.conectado) { di('En espera', 'Se ha desconectado', 'Vuelve a conectar el mando, pulsa cualquiera de sus botones y sigue donde estabas.'); }
    else if (sujeto) di('En espera', '¿Lo dejas?', `Ibas por «${PASOS[i][1]}». Si lo dejas ahora, no se guarda nada.`);
    else di('En espera', '¿Sigues ahí?', `Ha pasado un rato sin pulsar nada. Ibas por «${PASOS[i][1]}»; si tu mando no lo tiene, sáltalo.`);
    pon([['Seguir', pide, { 'data-foco': 1 }], ['Saltar', () => { i++; if (i < PASOS.length) pide(); else acaba(); }], ['Cancelar', cierra, { 'data-volver': 'Cancelar' }]]);
  };

  const acaba = () => {
    d.pide(null);
    const faltan = PASOS.filter(([c]) => !mapa[c]).map(([, n]) => n);
    if (faltan.length === PASOS.length) { cierra(); return; }
    mando.guardaAsignacion(mapa);
    cf.dataset.captura = 'Mantener para terminar'; // probando, los botones no mueven el menú
    conB = quieto = 0;
    di('Guardado', 'Pruébalo', `Pulsa los botones y mira si se enciende el que toca.${faltan.length ? ` Sin asignar: ${faltan.join(', ')}.` : ''} Para terminar, mantén B un segundo.`);
    prueba = () => {
      prueba = null;
      delete cf.dataset.captura;
      di('Guardado', '¿Está bien?', 'Se recuerda para este mando. Si algo ha salido cambiado, repítelo.');
    };
    pon([['Está bien', cierra, { 'data-foco': 1, 'data-volver': 'Cerrar' }], ['Repetir', empieza],
      ['Deshacer', () => { if (antes) mando.guardaAsignacion(antes); else mando.borraAsignacion(); cierra(); }]]);
  };

  di('Asignar botones', 'Dile al juego qué es cada botón', `Se te pedirán ${PASOS.length} cosas, una a una: los 16 botones y las dos palancas. Lo que tu mando no tenga, se salta con el ratón o esperando 12 segundos.`);
  pon([['Empezar', empieza, { 'data-foco': 1 }], ['Cancelar', cierra, { 'data-volver': 'Cancelar' }]]);
}
