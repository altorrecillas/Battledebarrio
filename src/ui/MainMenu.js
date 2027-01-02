// Menú principal de Battle de Barrio (DOM). Detrás se ve el mapa cargado (cámara cinemática de main.js); si no hay ninguno, o se está eligiendo
// otro, su foto (fotos.js). Funciona igual con engine.world a null.
//   const menu = new MainMenu({ engine, bus, settings });
//   menu.onPlay(({ mode, map, loadout }) => ...); menu.onSettingsChange((partial) => ...); menu.show(); menu.hide();
import { el, uiRoot, uiSound, esc } from './dom.js';
import { icon, weaponIcon } from './icons.js';
import { SettingsPanel } from './SettingsPanel.js';
import { NavegaMando } from './NavegaMando.js';
import { tecla } from './glifos.js';
import { buildFootprint } from './hud/Minimap.js';
import { WEAPONS, PRIMARY_IDS, SECONDARY_IDS, DEFAULT_LOADOUT, FRAG, KNIFE, weaponStats } from '../weapons/WeaponDefs.js';
import { Fotos, fotoTarjeta, traeFoto } from './fotos.js';
import { MODOS, cuantos } from './modos.js';
import { MAPS, DEFAULT_MAP, mapInfo, mapAvailable, mapasDelMenu, mapaDelMenu } from '../world/maps.js';
import { adelanta, pesoDe } from '../core/descarga.js';

const PASEO = 10e3; // ms que dura cada foto del fondo

const LOADOUT_KEY = 'bdb.loadout.v1';

export function loadLoadout() {
  try {
    const l = JSON.parse(localStorage.getItem(LOADOUT_KEY) || 'null');
    if (l && WEAPONS[l.primary] && WEAPONS[l.secondary]) return { ...DEFAULT_LOADOUT, ...l };
  } catch (e) { /* nada */ }
  return { ...DEFAULT_LOADOUT };
}

function saveLoadout(l) {
  try { localStorage.setItem(LOADOUT_KEY, JSON.stringify({ primary: l.primary, secondary: l.secondary })); } catch (e) { /* nada */ }
}

export class MainMenu {
  constructor({ engine, bus, settings }) {
    this.engine = engine;
    this.bus = bus || engine?.bus;
    this.settings = settings || engine?.settings || {};
    this._play = [];
    this._settingsCbs = [];
    this.mode = 'tdm';
    this.map = this.engine?.world?.id || this.settings.map || DEFAULT_MAP;
    this.pueblos = []; // los del menú, con sus mapas
    this.loadout = loadLoadout();
    this.panel = null;
    this._build();
    this.nav = new NavegaMando({ mando: this.engine?.mando, bus: this.bus }); // mando, flechas, Intro y Esc
    const pie = () => this._rotula();
    this._offs = [this.bus?.on('mando:conectado', () => { pie(); this._miraMando(); }), this.bus?.on('mando:desconectado', pie),
      this.bus?.on('world:change', () => { if (this.root.classList.contains('open')) this._detras(); })];
    this._listo = (async () => { // qué mapas hay y cuál sale marcado
      this.pueblos = await mapasDelMenu();
      if (!this.engine?.world) this.map = await mapaDelMenu(this.map);
    })();
  }

  onPlay(cb) { this._play.push(cb); }

  onSettingsChange(cb) { this._settingsCbs.push(cb); }

  _build() {
    const root = el('div.bdb-ui.bdb-menu');
    const caja = el('div.fotos');
    this.fotos = new Fotos(caja);
    this.fondo = el('div.m-fondo', null, caja);
    root.append(this.fondo, el('div.m-shade'), el('div.m-grain'));
    const left = el('div.m-left');
    left.append(
      (this.tag = el('div.m-tag')),
      el('h1.m-title', { html: 'Battle<b>de Barrio</b>' }),
      el('div.m-sub', { text: 'Combate urbano · Lobos contra Cuervos' }),
    );
    const nav = el('div.m-nav');
    const items = [
      ['play', 'Jugar', 'Elegir modo', true],
      ['loadout', 'Armamento', this._loadoutSummary()],
      ['settings', 'Ajustes', 'Controles, vídeo, audio'],
      ['credits', 'Créditos', ''],
      ['quit', 'Salir', ''],
    ];
    this.navItems = {};
    for (const [id, label, small, primary] of items) {
      const b = el('button.m-item', { type: 'button', class: `m-item${primary ? ' primary' : ''}` }, [el('i'), el('span', { text: label }), el('small', { text: small })]);
      b.addEventListener('mouseenter', () => uiSound(this.bus, 'hover'));
      b.addEventListener('click', () => {
        uiSound(this.bus, 'click');
        this._open(id);
      });
      this.navItems[id] = b;
      nav.append(b);
    }
    left.append(nav);
    root.append(left);
    const foot = el('div.m-foot');
    root.append(foot);
    this.root = root;
    this.foot = foot;
    uiRoot().appendChild(root);
    this._rotula();
  }

  // ------------------------------------------------------------------ lo que se ve detrás
  /** El mapa cargado, si es el que se está enseñando; si no, null: lo de detrás es una foto. */
  _vivo() {
    const w = this.engine?.world;
    return w && w.id === this.map ? w : null;
  }

  /** Pone detrás el mapa marcado: en vivo si está cargado, o su foto. Sin elegir ni nada cargado, las fotos de todos van pasando. */
  _detras() {
    clearInterval(this._paseo);
    const sigue = () => { if (this.root.classList.contains('open')) this._foto(this.map); };
    if (this._vivo()) sigue(); else this._listo.then(sigue);
    if (this.engine?.world || this.panel?.classList.contains('p-jugar') || navigator.connection?.saveData) return;
    this._paseo = setInterval(() => {
      if (document.hidden) return;
      const ids = this.pueblos.flatMap((p) => p.mapas.map((m) => m.id)), i = ids.indexOf(this.fotos.id);
      if (ids.length < 2) return;
      this._foto(ids[(i + 1) % ids.length], 1800);
      traeFoto(ids[(i + 2) % ids.length]);
    }, PASEO);
  }

  /** De vivo a foto se espera a tener la foto, y de foto a vivo el mapa ya está dibujado debajo: nunca se ve un hueco en negro. */
  async _foto(id, ms = 700) {
    const vivo = this.engine?.world?.id === id, n = (this._nFoto = (this._nFoto || 0) + 1);
    if (!vivo) {
      if (this.fondo.classList.contains('vivo')) ms = 0;
      const antes = this.fotos.id;
      await this.fotos.pon(id, ms);
      if (antes !== id) await new Promise((r) => { setTimeout(r, ms / 2); }); // el rótulo cambia a mitad del fundido, cuando ya se ve más la nueva
      if (n !== this._nFoto) return;
    }
    this.fondo.classList.toggle('vivo', vivo);
    this._rotula();
  }

  /** Los rótulos que nombran un mapa: solo «Operación …» si es el que está cargado; con una foto, se dice que es una foto. */
  _rotula() {
    const w = this._vivo();
    this.tag.textContent = w ? `Operación ${w.name || mapInfo(w.id).name}` : 'Elige tu barrio';
    this.foot.innerHTML = this._footHTML();
  }

  _footHTML() {
    const w = this._vivo(), f = !w && this.fotos.id && mapInfo(this.fotos.id);
    const que = w ? `<span><b>${esc(w.name || mapInfo(w.id).name)}</b> · Mapa</span>` : f ? `<span>En la foto, <b>${esc(f.name)}</b> · ${esc(f.place)}</span>` : '';
    return `${que}<span>Motor <b>${esc(this._backendName())}</b>${this.engine?.guard?.nivel ? ' · texturas ligeras (faltó memoria gráfica)' : ''}</span>${
      this.engine?.mando && !this.engine.mando.conectado ? '<span class="m-pad">¿Tienes mando? Pulsa A · Si no responde, Ajustes → Mando</span>' : ''}`;
  }

  _backendName() {
    const r = this.engine?.renderer;
    if (!r) return '—';
    const isGPU = r.backend?.isWebGPUBackend;
    return isGPU ? 'WebGPU' : 'WebGL2';
  }

  _loadoutSummary() {
    const p = WEAPONS[this.loadout.primary];
    const s = WEAPONS[this.loadout.secondary];
    return `${p?.name || ''} · ${s?.name || ''}`;
  }

  _setSel(id) {
    for (const [k, b] of Object.entries(this.navItems)) b.classList.toggle('sel', k === id);
  }

  _closePanel() {
    const jugar = this.panel?.classList.contains('p-jugar');
    if (this.panel) this.panel.remove();
    this.root.querySelector('.ma-asigna')?.remove();
    this.panel = null;
    clearInterval(this._cuenta);
    this._setSel(null);
    if (jugar && this.root.classList.contains('open')) this._detras();
  }

  /** Si el mando no se reconoce, se ofrece asignar sus botones. */
  async _miraMando() {
    const { mando } = this.engine || {}, abierto = () => this.root.classList.contains('open');
    if (!abierto() || !mando?.conectado || mando.reconocido) return;
    const { mandoSinReconocer } = await import('./Avisos.js');
    if (abierto()) mandoSinReconocer({ mando, bus: this.bus, alAsignar: () => { this._openSettings('mando'); this._setSel('settings'); } });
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

  _open(id) {
    if (id === 'play') this._openPlay();
    else if (id === 'loadout') this._openLoadout();
    else if (id === 'settings') this._openSettings();
    else if (id === 'credits') this._openCredits();
    else if (id === 'quit') this._openQuit();
    this._setSel(id); // al abrir un panel se cierra el de antes, que lo borra
  }

  /** Elegir modo y mapa: a la izquierda, el mapa marcado y «Desplegar»; a la derecha, los modos y los mapas por pueblos. */
  _openPlay() {
    const p = this._panel('Jugar', 'Elige modo y mapa, y a la calle');
    p.classList.add('p-jugar');
    const modos = el('div.bdb-modes');
    for (const m of MODOS) {
      const c = el('button.bdb-card', { type: 'button', 'data-luego': '.bdb-mapcard.sel', class: `bdb-card${m.id === this.mode ? ' sel' : ''}` }, [
        el('div.c-k', { text: m.k }), el('div.c-t', { text: m.t }), el('div.c-d', { text: m.d }), el('div.c-m', { text: cuantos(m, this.map) }),
      ]);
      c.addEventListener('click', () => {
        this.mode = m.id;
        for (const x of modos.children) x.classList.remove('sel');
        c.classList.add('sel');
        uiSound(this.bus, 'click');
      });
      c.addEventListener('dblclick', () => this._go());
      modos.append(c);
    }
    const armas = () => { uiSound(this.bus, 'click'); this._openLoadout(() => this._open('play')); this._setSel('loadout'); };
    const arma = (id, que) => el('div', null, [el('div', { html: weaponIcon(id) }), el('div', null, [el('b', { text: WEAPONS[id].name }), el('span', { text: que })])]);
    const cambia = el('button.j-cambia.nm-raton', { type: 'button', text: 'Cambiar' });
    cambia.addEventListener('click', armas);
    const go = el('button.bdb-go', { type: 'button', 'data-foco': 2, 'data-ayuda': 'Desplegar', 'data-arriba': '.bdb-mapcard.sel', html: 'Desplegar <span>Entrar en combate ▸</span>' });
    go.addEventListener('click', () => this._go());
    const pueblos = el('div.j-pueblos');
    this.info = el('div.j-info');
    this.modos = modos;
    p.append(
      el('div.j-lado', null, [this.info, el('div.bdb-equip', null, [arma(this.loadout.primary, WEAPONS[this.loadout.primary].type), arma(this.loadout.secondary, 'Secundaria'), cambia]), go]),
      el('div.j-elige', null, [el('h3', { text: 'Modo de juego' }), modos, pueblos]),
    );
    this._mapCards(pueblos);
    // con mando se llega a la partida con A, A, A: Jugar, el mapa (que ya está marcado) y Desplegar. Las armas, a un botón
    p.atajos = { PadX: ['Armamento', armas] };
    this._detras();
  }

  /** Lo que se dice del mapa marcado. */
  _informa() {
    const m = mapInfo(this.map);
    MODOS.forEach((x, i) => { this.modos.children[i].querySelector('.c-m').textContent = cuantos(x, m.id); });
    this.info.replaceChildren(
      el('div.j-lugar', { text: m.place }), el('div.j-nombre', { text: m.name, class: `j-nombre${m.name.length > 12 ? ' larga' : ''}` }), el('p', { text: m.desc }),
      el('div.j-rasgos', null, m.traits.map((t) => el('span', { text: t }))), (this.estado = el('div.j-estado')),
    );
  }

  /** Las tarjetas, un renglón por pueblo (world/maps.js, PUEBLOS). */
  async _mapCards(caja) {
    await this._listo;
    const tarjetas = new Map();
    const marca = (m) => {
      this.map = m.id;
      for (const [id, c] of tarjetas) c.classList.toggle('sel', id === m.id);
      this._informa();
      this._pesa(tarjetas);
    };
    for (const p of this.pueblos) {
      const mapas = el('div.bdb-maps');
      for (const m of p.mapas) {
        const pic = el('div.mp-pic'), img = el('img', { src: fotoTarjeta(m.id), alt: '', draggable: 'false' });
        img.addEventListener('error', () => {
          img.remove();
          if (m.id === this.engine?.world?.id) pic.append(this._mapThumb());
          else addEventListener('online', () => { img.src = fotoTarjeta(m.id); pic.append(img); }, { once: true }); // se había cortado la red
        });
        pic.append(img);
        const c = el('button.bdb-mapcard', { type: 'button', 'data-foco': m.id === this.map && 1, 'data-luego': '.bdb-go', class: `bdb-mapcard${m.id === this.map ? ' sel' : ''}` }, [
          pic, el('div.mp-body', null, [el('div.mp-n', { text: m.name }), el('div.mp-e')]), el('i.mp-b'),
        ]);
        c.addEventListener('click', () => {
          uiSound(this.bus, 'click');
          marca(m);
          this._foto(m.id);
          adelanta(m.id === this.engine?.world?.id ? null : m.id); // lo que falte de ese mapa se va bajando mientras elige lo demás
        });
        c.addEventListener('dblclick', () => this._go());
        tarjetas.set(m.id, c);
        mapas.append(c);
      }
      caja.append(el('section.j-pueblo', { class: `j-pueblo${p.mapas.length === 1 ? ' uno' : ''}` }, [el('h3', null, [el('b', { text: p.nombre }), el('span', { text: p.lugar })]), mapas]));
    }
    this._informa();
    this._pesa(tarjetas);
    clearInterval(this._cuenta);
    this._cuenta = setInterval(() => { if (caja.isConnected) this._pesa(tarjetas); else clearInterval(this._cuenta); }, 1000);
  }

  /** En cada tarjeta, si ya se puede entrar: cargado, descargado o lo que falta por bajar. En desarrollo no se sabe y no se dice nada. */
  _pesa(tarjetas) {
    for (const [id, c] of tarjetas) {
      const p = pesoDe(id), falta = p?.faltan, MB = Math.max(1, Math.round(falta / 1e6));
      let que = '', corto = '', largo = '';
      if (this.engine?.world?.id === id) [que, corto, largo] = ['cargado', 'Cargado', 'Ya está cargado: entras al momento'];
      else if (p && falta < 1e5) [que, corto, largo] = ['listo', 'Descargado', 'Ya está descargado en este equipo'];
      else if (p?.baja) [que, corto, largo] = ['baja', `Faltan ${MB} MB`, `Descargando: faltan ${MB} MB`];
      else if (p) [que, corto, largo] = ['falta', `Faltan ${MB} MB`, `Faltan ${MB} MB por descargar. Solo la primera vez`];
      const e = c.querySelector('.mp-e');
      if (e.textContent !== corto) e.textContent = corto;
      e.dataset.que = que;
      c.querySelector('.mp-b').style.transform = `scaleX(${que === 'baja' || que === 'falta' ? Math.max(0, 1 - falta / p.total) : 0})`;
      if (id === this.map && this.estado) { this.estado.dataset.que = que; if (this.estado.textContent !== largo) this.estado.textContent = largo; }
    }
  }

  /** Planta del mapa cargado (respaldo si no hay foto). */
  _mapThumb() {
    const t = el('div.mp-thumb');
    const world = this.engine?.world || window.__BDB?.world;
    if (this._thumbOf !== world) { this._thumbURL = null; this._thumbOf = world; }
    if (world?.root) {
      try {
        if (!this._thumbURL) {
          const fp = buildFootprint(world);
          // recorta al contenido y gira a apaisado si el mapa es vertical
          const src = fp.canvas;
          const portrait = src.height > src.width;
          const c = document.createElement('canvas');
          c.width = 264;
          c.height = 168;
          const g = c.getContext('2d');
          g.fillStyle = '#1d2023';
          g.fillRect(0, 0, c.width, c.height);
          g.save();
          g.translate(c.width / 2, c.height / 2);
          if (portrait) g.rotate(-Math.PI / 2);
          const sw = portrait ? src.height : src.width;
          const sh = portrait ? src.width : src.height;
          const k = Math.max(c.width / sw, c.height / sh);
          g.scale(k, k);
          g.drawImage(src, -src.width / 2, -src.height / 2);
          g.restore();
          this._thumbURL = c.toDataURL('image/png');
        }
        const img = el('img', { src: this._thumbURL, alt: '' });
        t.append(img);
        t.classList.add('has-img');
      } catch (e) { /* miniatura opcional */ }
    }
    return t;
  }

  _go() {
    uiSound(this.bus, 'confirm');
    const opts = { mode: this.mode, map: this.map, loadout: { primary: this.loadout.primary, secondary: this.loadout.secondary, grenades: FRAG.count } };
    this._closePanel();
    for (const cb of this._play) cb(opts);
  }

  _statBars(def) {
    const st = weaponStats(def);
    const rows = [['Daño', st.damage], ['Cadencia', st.fireRate], ['Alcance', st.range], ['Precisión', st.accuracy], ['Control', st.control], ['Movilidad', st.mobility]];
    const box = el('div.bdb-stats');
    for (const [n, v] of rows) box.append(el('span', { text: n }), el('div.bar', null, [el('i', { style: { width: `${Math.round(v * 100)}%` } })]));
    return box;
  }

  /** alVolver: adónde se vuelve con B, si no es al menú. */
  _openLoadout(alVolver = null) {
    const p = this._panel('Armamento', 'Se guarda automáticamente para las próximas partidas');
    if (alVolver) {
      p.querySelector('.p-close').removeAttribute('data-volver');
      const b = el('button', { type: 'button', hidden: true, 'data-volver': 'Volver a Jugar' });
      b.addEventListener('click', alVolver);
      p.append(b);
    }
    const list = (ids, slot, title) => {
      p.append(el('h3', { text: title }));
      const box = el('div.bdb-loadout');
      for (const id of ids) {
        const d = WEAPONS[id];
        const row = el('button.bdb-wpn', { type: 'button', 'data-ayuda': 'Equipar', 'data-foco': slot === 'primary' && this.loadout[slot] === id && 1, class: `bdb-wpn${this.loadout[slot] === id ? ' sel' : ''}` }, [
          el('div.w-ico', { html: weaponIcon(id) }),
          el('div', null, [el('div.w-t', { text: d.type }), el('div.w-n', { text: d.name }), el('div.w-d', { text: d.description })]),
          this._statBars(d),
        ]);
        row.addEventListener('click', () => {
          this.loadout[slot] = id;
          saveLoadout(this.loadout);
          for (const x of box.children) x.classList.remove('sel');
          row.classList.add('sel');
          uiSound(this.bus, 'equip');
          const sm = this.navItems.loadout?.querySelector('small');
          if (sm) sm.textContent = this._loadoutSummary();
        });
        box.append(row);
      }
      p.append(box);
    };
    list(PRIMARY_IDS, 'primary', 'Principal');
    list(SECONDARY_IDS, 'secondary', 'Secundaria');
    p.append(el('h3', { text: 'Equipo' }));
    p.append(el('div.bdb-equip', null, [
      el('div', null, [el('div', { html: icon('frag') }), el('div', null, [el('b', { text: `${FRAG.count} × ${FRAG.name}` }), el('span', { html: `${tecla('grenade')} · mantén para cocinar` })])]),
      el('div', null, [el('div', { html: icon('knife') }), el('div', null, [el('b', { text: KNIFE.name }), el('span', { html: `${tecla('melee')} · ataque rápido` })])]),
    ]));
  }

  _openSettings(tab = this.engine?.mando?.activo ? 'mando' : 'juego') {
    const p = this._panel('Ajustes', 'Los cambios se guardan al instante');
    const sp = new SettingsPanel({
      settings: this.settings,
      bus: this.bus,
      engine: this.engine,
      tab,
      onChange: this._settingsCbs.length ? (partial) => { for (const cb of this._settingsCbs) cb(partial); } : null,
    });
    p.append(sp.el);
  }

  async _openCredits() {
    const p = this._panel('Créditos', 'Un juego original');
    // de cada pueblo, los mapas que están publicados: los demás ni se nombran, ni sus datos
    const hay = async (...ids) => (await Promise.all(ids.map(async (id) => (await mapAvailable(id)) && mapInfo(id).name))).filter(Boolean);
    const miami = await hay('mp_plaza', 'mp_calas', 'mp_jaen'), trozos = await hay(...MAPS.albanchez.trozos);
    const junta = (l) => l.map((n) => `<b>${n}</b>`).join(', ').replace(/, (?=[^,]*$)/, ' y ');
    p.append(el('div.bdb-credits', { html: `
      <p><b>Battle de Barrio</b> es un juego de disparos en primera persona original: armas, mapas, personajes, interfaz y efectos se han creado para este proyecto.</p>
      <h3>Hecho para el juego</h3>
      <p>Armas, brazos y kit de entorno modelados en Blender para el juego.<br>
      Mapa <b>Calle del Sol</b> generado y horneado en Blender, con rótulos propios.<br>
      ${trozos.length === MAPS.albanchez.trozos.length ? `Mapas ${junta(trozos)}` : 'Mapa <b>Albanchez</b>'}: reconstrucción propia del pueblo de Albanchez (Almería) en Blender a partir de datos abiertos.<br>${miami.length ? `
      ${miami.length > 1 ? 'Mapas' : 'Mapa'} ${junta(miami)}: reconstrucción propia de Miami Platja (Tarragona) en Blender a partir de datos abiertos; el detalle de cada casa, los comercios, los rótulos y la fiesta, inventados.<br>` : ''}
      Música y parte de los sonidos: síntesis propia.<br>
      Efectos visuales (humo, fogonazos, chispas, impactos y casquillos) generados por código.</p>
      <h3>Recursos CC0 (dominio público)</h3>
      <p><b>Poly Haven</b> (polyhaven.com) — texturas, HDRI y modelos de atrezo.<br>
      <b>MakeHuman y MPFB</b> — cuerpo base, rasgos y pieles de los soldados.<br>
      <b>Mesh2Motion</b> — animaciones de respaldo de los soldados.<br>
      <b>The Free Firearm Sound Library, BigSoundBank, Kenney</b> y otros autores — grabaciones de sonido.</p>
      <h3>Movimiento de los soldados</h3>
      <p><b>100STYLE</b>, de Ian Mason, Sebastian Starke y Taku Komura, 2022 (zenodo.org/records/8127870) — CC BY 4.0.<br>
      <b>Open Motion Project by ACCAD/The Ohio State University</b> (accad.osu.edu) — CC BY 3.0.<br>
      Capturas de personas reales recortadas, limpiadas y adaptadas al esqueleto del juego.</p>
      <h3>Datos abiertos (Albanchez)</h3>
      <p>Edificios: <b>Dirección General del Catastro</b>.<br>
      Terreno y arbolado: derivado del LiDAR PNOA 2020-21, <b>REDIAM, Junta de Andalucía</b> (CC BY 4.0).<br>
      Relieve lejano: derivado de MDT05 y MDT25 <b>CC-BY 4.0 scne.es</b>.<br>
      Color de la sierra: <b>Obra derivada de PNOA 2022 CC-BY 4.0 scne.es</b>.<br>
      Calles: © colaboradores de <b>OpenStreetMap</b> (ODbL).</p>${miami.length ? `
      <h3>Datos abiertos (Miami Platja)</h3>
      <p>Edificios: <b>Dirección General del Catastro</b>.<br>
      Terreno, arbolado y color del entorno: derivado de datos del <b>Institut Cartogràfic i Geològic de Catalunya (ICGC)</b>, CC BY 4.0.<br>
      Relieve lejano: derivado de MDT25 <b>CC-BY 4.0 scne.es</b>.<br>
      Calles: © colaboradores de <b>OpenStreetMap</b> (ODbL).</p>` : ''}
      <h3>Tecnología</h3>
      <p><b>three.js</b> (MIT) con WebGPU y WebGL2 · <b>Vite</b> (MIT) · <b>three-mesh-bvh</b> (MIT) · <b>recast-navigation</b> (MIT)</p>
      <h3>Tipografías</h3>
      <p><b>Barlow Condensed</b> de Jeremy Tribby y <b>Teko</b> de Indian Type Foundry — SIL Open Font License 1.1, vía Fontsource.</p>
      <p class="cr-more">Lista completa de recursos y licencias en <code>docs/CREDITS.md</code>.</p>
      <h3>Agradecimientos</h3>
      <p>A todo el barrio. Nadie ha resultado herido en la Calle del Sol… fuera del juego.</p>` }));
  }

  _openQuit() {
    const p = this._panel('Salir', '');
    p.append(el('p', { class: 'bdb-credits', html: '<p>¿Seguro que quieres salir del juego?</p>' }));
    const row = el('div.cf-b', { style: { display: 'flex', gap: '10px' } });
    const yes = el('button.bdb-btn.danger', { type: 'button', text: 'Salir' });
    const no = el('button.bdb-btn', { type: 'button', text: 'Cancelar', 'data-foco': 1 });
    no.addEventListener('click', () => this._closePanel());
    yes.addEventListener('click', () => {
      this.bus?.emit?.('ui:quit', {});
      try { window.close(); } catch (e) { /* nada */ }
      // Si el navegador no deja cerrar la pestaña, despedida.
      setTimeout(() => {
        this._closePanel();
        this.root.querySelector('.m-left').innerHTML = '<div class="m-tag">Hasta la próxima</div><h1 class="m-title">Gracias<b>por jugar</b></h1><div class="m-sub">Ya puedes cerrar esta pestaña</div>';
        this.engine?.stop?.();
      }, 150);
    });
    row.append(yes, no);
    p.append(row);
  }

  show() {
    this.nav.olvida(this.root); // se empieza en Jugar
    if (this.engine?.world?.id) this.map = this.engine.world.id;
    this.root.classList.add('open');
    this._miraMando();
    this.engine?.input?.exitLock?.();
    this._rotula();
    this._detras();
  }

  hide() {
    this.root.classList.remove('open');
    this._closePanel();
    clearInterval(this._paseo);
  }

  dispose() {
    for (const off of this._offs) off?.();
    clearInterval(this._paseo);
    clearInterval(this._cuenta);
    this.root.remove();
  }
}
