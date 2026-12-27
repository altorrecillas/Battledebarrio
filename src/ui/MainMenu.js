// Menú principal de Battle de Barrio (DOM). El mundo se ve detrás (cámara cinemática de main.js).
//   const menu = new MainMenu({ engine, bus, settings });
//   menu.onPlay(({ mode, map, loadout }) => ...); menu.onSettingsChange((partial) => ...); menu.show(); menu.hide();
import { el, uiRoot, uiSound, esc } from './dom.js';
import { icon, weaponIcon } from './icons.js';
import { SettingsPanel } from './SettingsPanel.js';
import { NavegaMando } from './NavegaMando.js';
import { tecla } from './glifos.js';
import { buildFootprint } from './hud/Minimap.js';
import { WEAPONS, PRIMARY_IDS, SECONDARY_IDS, DEFAULT_LOADOUT, FRAG, KNIFE, weaponStats } from '../weapons/WeaponDefs.js';
import { MAPS, DEFAULT_MAP, mapInfo, mapAvailable } from '../world/maps.js';
import { adelanta, publicado } from '../core/descarga.js';

const BASE = import.meta.env.BASE_URL || '/';

const LOADOUT_KEY = 'bdb.loadout.v1';

const MODES = [
  { id: 'tdm', k: 'EQUIPOS', t: 'Duelo por equipos', d: 'Los Lobos contra los Cuervos. El primer equipo en llegar a 75 bajas gana.', m: '6 contra 6 · 10 min' },
  { id: 'ffa', k: 'LIBRE', t: 'Todos contra todos', d: 'Sin aliados. El primero en llegar a 30 bajas se lleva la partida.', m: '8 jugadores · 10 min' },
  { id: 'practice', k: 'ENTRENAMIENTO', t: 'Práctica', d: 'Calienta contra cuatro Cuervos, sin límite de tiempo ni de bajas.', m: 'Sin límite' },
];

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
    this.map = this.engine?.world?.id || DEFAULT_MAP;
    this.loadout = loadLoadout();
    this.panel = null;
    this._build();
    this.nav = new NavegaMando({ mando: this.engine?.mando, bus: this.bus }); // mando, flechas, Intro y Esc
    const pie = () => { this.foot.innerHTML = this._footHTML(); };
    this._offs = [this.bus?.on('mando:conectado', () => { pie(); this._miraMando(); }), this.bus?.on('mando:desconectado', pie)];
  }

  onPlay(cb) { this._play.push(cb); }

  onSettingsChange(cb) { this._settingsCbs.push(cb); }

  _build() {
    const root = el('div.bdb-ui.bdb-menu');
    root.append(el('div.m-shade'), el('div.m-grain'));
    if (!this.engine) root.append(el('div.m-fallback'));
    const left = el('div.m-left');
    left.append(
      (this.tag = el('div.m-tag', { text: `Operación ${this._worldName()}` })),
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
    const foot = el('div.m-foot', { html: this._footHTML() });
    root.append(foot);
    this.root = root;
    this.foot = foot;
    uiRoot().appendChild(root);
  }

  _worldName() { return this.engine?.world?.name || mapInfo(this.map).name; }

  _footHTML() {
    return `<span><b>${esc(this._worldName())}</b> · Mapa</span><span>Motor <b>${esc(this._backendName())}</b>${this.engine?.guard?.nivel ? ' · texturas ligeras (faltó memoria gráfica)' : ''}</span>${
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
    if (this.panel) this.panel.remove();
    this.root.querySelector('.ma-asigna')?.remove();
    this.panel = null;
    this._setSel(null);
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

  _openPlay() {
    const p = this._panel('Jugar', 'Elige modo y mapa, y a la calle');
    p.append(el('h3', { text: 'Modo de juego' }));
    const grid = el('div.bdb-modes');
    for (const m of MODES) {
      const c = el('button.bdb-card', { type: 'button', 'data-luego': '.bdb-mapcard.sel', class: `bdb-card${m.id === this.mode ? ' sel' : ''}` }, [
        el('div.c-k', { text: m.k }), el('div.c-t', { text: m.t }), el('div.c-d', { text: m.d }), el('div.c-m', { text: m.m }),
      ]);
      c.addEventListener('click', () => {
        this.mode = m.id;
        for (const x of grid.children) x.classList.remove('sel');
        c.classList.add('sel');
        uiSound(this.bus, 'click');
      });
      c.addEventListener('dblclick', () => this._go());
      grid.append(c);
    }
    p.append(grid);
    p.append(el('h3', { text: 'Mapa' }));
    const mapas = el('div.bdb-maps');
    this._mapCards(mapas);
    p.append(mapas);
    p.append(el('h3', { text: 'Tu equipo' }));
    const lo = el('div.bdb-equip');
    lo.append(
      el('div', null, [el('div', { html: weaponIcon(this.loadout.primary) }), el('div', null, [el('b', { text: WEAPONS[this.loadout.primary].name }), el('span', { text: WEAPONS[this.loadout.primary].type })])]),
      el('div', null, [el('div', { html: weaponIcon(this.loadout.secondary) }), el('div', null, [el('b', { text: WEAPONS[this.loadout.secondary].name }), el('span', { text: 'Secundaria' })])]),
    );
    p.append(lo);
    const go = el('button.bdb-go', { type: 'button', 'data-foco': 2, 'data-ayuda': 'Desplegar', html: 'Desplegar <span>Entrar en combate ▸</span>' });
    go.addEventListener('click', () => this._go());
    p.append(go);
    // con mando se llega a la partida con A, A, A: Jugar, el mapa (que ya está marcado) y Desplegar. Las armas, a un botón
    p.atajos = { PadX: ['Armamento', () => { uiSound(this.bus, 'click'); this._openLoadout(() => this._open('play')); this._setSel('loadout'); }] };
  }

  /** Tarjetas de mapa: foto del mapa en el juego (public/assets/ui/maps/<id>.jpg), nombre, lugar y rasgos. */
  async _mapCards(grid) {
    for (const m of Object.values(MAPS)) {
      if (!publicado(`${BASE}assets/env/maps/${m.id}.json`) && !(await mapAvailable(m.id))) continue; // los que no están publicados no salen
      const pic = el('div.mp-pic');
      const img = el('img', { src: `${BASE}assets/ui/maps/${m.id}.jpg`, alt: '', loading: 'lazy' });
      img.addEventListener('error', () => { img.remove(); if (m.id === this.engine?.world?.id) pic.append(this._mapThumb()); });
      pic.append(img);
      const c = el('button.bdb-mapcard', { type: 'button', 'data-foco': m.id === this.map && 1, 'data-luego': '.bdb-go', class: `bdb-mapcard${m.id === this.map ? ' sel' : ''}` }, [
        pic,
        el('div.mp-body', null, [
          el('div.mp-k', { text: m.place }), el('div.mp-n', { text: m.name }), el('div.mp-d', { text: m.desc }),
          el('div.mp-t', null, m.traits.map((t) => el('span', { text: t }))),
        ]),
      ]);
      c.addEventListener('click', () => {
        this.map = m.id;
        for (const x of grid.children) x.classList.toggle('sel', x === c);
        uiSound(this.bus, 'click');
        adelanta(m.id === this.engine?.world?.id ? null : m.id); // lo que falte de ese mapa se va bajando mientras elige lo demás
      });
      c.addEventListener('dblclick', () => this._go());
      grid.append(c);
      grid.classList.toggle('tres', grid.children.length > 2);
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
    const plaza = await mapAvailable('mp_plaza'); // sus datos solo se citan si el mapa está publicado
    p.append(el('div.bdb-credits', { html: `
      <p><b>Battle de Barrio</b> es un juego de disparos en primera persona original: armas, mapas, personajes, interfaz y efectos se han creado para este proyecto.</p>
      <h3>Hecho para el juego</h3>
      <p>Armas, brazos y kit de entorno modelados en Blender para el juego.<br>
      Mapa <b>Calle del Sol</b> generado y horneado en Blender, con rótulos propios.<br>
      Mapa <b>Albanchez</b>: reconstrucción propia del pueblo (Almería) en Blender a partir de datos abiertos.<br>${plaza ? `
      Mapa <b>Plaza de Tarragona</b>: reconstrucción propia de la plaza (Miami Platja) en Blender a partir de datos abiertos; comercios, rótulos y fiesta, inventados.<br>` : ''}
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
      <h3>Datos abiertos (mapa Albanchez)</h3>
      <p>Edificios: <b>Dirección General del Catastro</b>.<br>
      Terreno y arbolado: derivado del LiDAR PNOA 2020-21, <b>REDIAM, Junta de Andalucía</b> (CC BY 4.0).<br>
      Relieve lejano: derivado de MDT05 y MDT25 <b>CC-BY 4.0 scne.es</b>.<br>
      Color de la sierra: <b>Obra derivada de PNOA 2022 CC-BY 4.0 scne.es</b>.<br>
      Calles: © colaboradores de <b>OpenStreetMap</b> (ODbL).</p>${plaza ? `
      <h3>Datos abiertos (mapa Plaza de Tarragona)</h3>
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
    this.root.classList.add('open');
    this._miraMando();
    this.engine?.input?.exitLock?.();
    const f = this.foot;
    if (f) f.innerHTML = this._footHTML();
    if (this.engine?.world?.id) this.map = this.engine.world.id;
    if (this.tag) this.tag.textContent = `Operación ${this._worldName()}`;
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
