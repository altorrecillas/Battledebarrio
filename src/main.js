// Battle de Barrio: arranque, flujo menú → partida y cableado de sistemas.
import * as THREE from 'three/webgpu';
import { Engine } from './core/Engine.js';
import { GpuGuard } from './core/GpuGuard.js';
import { loadSettings, saveSettings, URLP, TEAMS } from './config.js';
import { Combat } from './combat/Combat.js';
import { Player } from './player/Player.js';
import { Match, MODES } from './game/Match.js';
import { Killstreaks } from './game/Killstreaks.js';
import { mapId, mapInfo, mapAvailable } from './world/maps.js';

// Módulos de otros equipos: se cargan solo si existen (el proyecto se construye en paralelo).
const OPTIONAL = import.meta.glob([
  './world/World.js',
  './weapons/WeaponSystem.js',
  './ai/BotManager.js',
  './audio/AudioSystem.js',
  './ui/MainMenu.js',
  './ui/HUD.js',
  './ui/PauseMenu.js',
]);

async function optional(path) {
  const loader = OPTIONAL[path];
  if (!loader) return null;
  try {
    return await loader();
  } catch (e) {
    console.error(`[main] error al cargar ${path}`, e);
    showDevError(`Error en ${path}: ${e.message}`);
    return null;
  }
}

const DEV = URLP.has('dev');
const LAB = import.meta.env.DEV && URLP.has('matlab'); // banco de materiales (src/world/MaterialLab.js)
const $ = (id) => document.getElementById(id);

function showDevError(msg) {
  const el = $('dev-error');
  if (!el || !(DEV || import.meta.env.DEV)) return; // en la web publicada, solo por consola
  el.style.display = 'block';
  // Se guardan los 6 últimos mensajes; un clic lo cierra
  const lines = (el.textContent ? el.textContent.split('\n') : []).concat(String(msg).split('\n').slice(0, 4));
  el.textContent = lines.slice(-6).join('\n');
  el.title = 'Clic para cerrar';
  el.onclick = () => { el.style.display = 'none'; el.textContent = ''; };
}
window.addEventListener('error', (e) => showDevError(e.message));
window.addEventListener('unhandledrejection', (e) => showDevError(String(e.reason?.message || e.reason)));

const T0 = performance.now();
const bootTimes = (window.__BDB_BOOT = {});
function mark(name) {
  bootTimes[name] = Math.round(performance.now() - T0);
  console.info(`[boot] ${name}: ${bootTimes[name]} ms`);
}

let caida = false; // la gráfica ha fallado: la pantalla de carga es del aviso (Game._graficaCaida)
function setLoading(p, msg) {
  if (caida) return;
  if (p != null) $('loading-bar').style.width = `${Math.round(p * 100)}%`;
  if (msg) $('loading-msg').textContent = msg;
}
function hideLoading() {
  if (caida) return;
  $('loading').classList.add('hidden');
}
function showLoading(msg) {
  $('loading').classList.remove('hidden');
  if (msg) $('loading-msg').textContent = msg;
}

const BOT_NAMES = [
  'El Rubio', 'Paco', 'La Chari', 'Moha', 'El Niño', 'Kike', 'Yeray', 'Toñi', 'El Gallego', 'Fran',
  'Lucía', 'Iker', 'Dani', 'Vane', 'Rocky', 'Jonny', 'La Mari', 'Curro', 'Nacho', 'Sole', 'Tito', 'Brenda',
];

class Game {
  constructor() {
    this.settings = loadSettings();
    this.engine = null;
    this.world = null;
    this.mods = {};
    this.state = 'boot';
    this.session = null; // partida actual
    // mapa: el de la URL (admite ids de prueba fuera del registro), el último elegido o el principal.
    // Con ?dev=1 y sin mapa, siempre Calle del Sol: es el banco de las pruebas y las capturas (tools/test)
    this.mapId = URLP.get('map') || (DEV ? 'calle_del_sol' : mapId(this.settings.map));
  }

  async boot() {
    setLoading(0.02, 'Iniciando motor gráfico…');
    const engine = new Engine({ container: $('app'), settings: this.settings });
    engine.bus.on('engine:gpu', (f) => this._graficaCaida(engine, f));
    await engine.init();
    this.engine = engine;
    mark('engine');
    window.__BDB = this;
    engine.assets.onProgress((l, t) => setLoading(0.1 + 0.75 * (l / Math.max(1, t)), `Cargando ${mapInfo(this.mapId).article}… ${l}/${t}`));

    // Módulos opcionales
    const [worldMod, weaponsMod, aiMod, audioMod, menuMod, hudMod, pauseMod] = await Promise.all([
      optional('./world/World.js'),
      optional('./weapons/WeaponSystem.js'),
      optional('./ai/BotManager.js'),
      optional('./audio/AudioSystem.js'),
      optional('./ui/MainMenu.js'),
      optional('./ui/HUD.js'),
      optional('./ui/PauseMenu.js'),
    ]);
    this.mods = { worldMod, weaponsMod, aiMod, audioMod, menuMod, hudMod, pauseMod };
    mark('modules');

    // Audio (se desbloquea con el primer gesto del usuario)
    if (audioMod?.AudioSystem) {
      try {
        this.audio = new audioMod.AudioSystem({ engine, bus: engine.bus });
        this.audio.setListener?.(engine.camera);
        this.audio.setVolumes?.(this.settings.volumes);
        if (this.audio.update) engine.addSystem({ priority: 95, runWhenPaused: true, update: (dt) => this.audio.update(dt) });
        const unlock = () => { this.audio.unlock?.(); };
        window.addEventListener('pointerdown', unlock, { once: true });
        window.addEventListener('keydown', unlock, { once: true });
      } catch (e) {
        console.error('[main] AudioSystem falló', e);
      }
    }

    if (!URLP.has('map') && !(await mapAvailable(this.mapId))) this.mapId = mapId(null);
    await this.loadWorld();
    mark('world');
    await this._warmWorld();

    engine.addSystem({ priority: 99, runWhenPaused: true, update: (dt) => this._updateFps(dt) });
    engine.addSystem({ priority: 5, update: (dt) => this.world?.update?.(dt, engine) });
    engine.start();
    setLoading(1, 'Listo');
    hideLoading();

    if (LAB) { window.__BDB_READY = true; return; }
    if (URLP.has('bench')) {
      this.runBenchmark(Number(URLP.get('bench')) || 20);
      window.__BDB_READY = true;
      return;
    }
    if (DEV || !menuMod?.MainMenu) {
      const mode = URLP.get('mode') || 'tdm';
      await this.startMatch({ mode, loadout: { primary: URLP.get('weapon') || 'toro_ar', secondary: 'bravo_pistol' } });
    } else {
      this.showMainMenu();
    }
    window.__BDB_READY = true;
  }

  /** La gráfica no puede seguir: se explica y se vuelve a arrancar con menos carga, en vez de dejar la pantalla en negro. */
  _graficaCaida(engine, { causa, recarga, webgl }) {
    console.warn(`[main] gráfica: ${causa}${recarga ? '; se reinicia con menos carga' : ''}`);
    const que = causa === 'memoria' ? 'La tarjeta gráfica se ha quedado sin memoria' : 'Se ha perdido la conexión con la tarjeta gráfica';
    showLoading(recarga ? `${que}. Reiniciando con texturas más ligeras${webgl ? ' y WebGL2' : ''}…`
      : `${que}. Cierra otros juegos, vídeos o pestañas y vuelve a probar.`);
    $('loading').classList.add('aviso');
    caida = true;
    engine.stop();
    engine.paused = true;
    engine.input?.exitLock();
    if (recarga) { setTimeout(() => location.reload(), 3000); return; }
    const b = $('loading-retry');
    b.style.display = 'block';
    b.onclick = () => { GpuGuard.olvida(); location.reload(); };
  }

  /** Compila los sombreadores del mundo recién cargado y captura sus reflejos (con la pantalla de carga delante). */
  async _warmWorld() {
    const { engine } = this;
    setLoading(0.92, 'Compilando sombreadores…');
    engine.guard.comprueba(); // texturas y geometría que no hayan cabido
    // Cámara inicial bonita para el precalentamiento
    this._placeMenuCamera(0);
    this.world?.update?.(0, engine); // reparte los props por distancia: sin esto los reflejos se capturaban sin sus sombras
    await engine.prewarm(2);
    mark('prewarm');
    if (engine.probes?.active) {
      setLoading(0.96, 'Capturando reflejos…');
      await engine.captureProbes((p) => setLoading(0.96 + 0.04 * p));
      mark('probes');
    }
    engine.guard.comprueba();
  }

  /** Cambia de mapa sin recargar la página: suelta el mundo actual, carga el nuevo y lo precalienta. */
  async switchMap(id) {
    if (this.mapId === id && this.world?.id === id) return;
    const { engine } = this;
    setLoading(0.03, `Rumbo a ${mapInfo(id).article}…`);
    showLoading();
    await new Promise((res) => setTimeout(res, 60)); // que se pinte la pantalla de carga antes de bloquear el hilo
    engine.stop();
    try {
      if (this._menuCam) { engine.removeSystem(this._menuCam); this._menuCam = null; }
      const old = this.world;
      this.world = null;
      engine.probes?.dispose();
      old?.dispose?.();
      engine.collision.clear();
      this._menuT = 0;
      this.mapId = id;
      await this.loadWorld();
      await this._warmWorld();
      this.settings.map = id;
      saveSettings(this.settings);
      engine.bus.emit('world:change', { id, world: this.world });
    } finally {
      engine.start();
    }
  }

  async loadWorld() {
    const engine = this.engine;
    setLoading(0.1, `Cargando ${mapInfo(this.mapId).article}…`);
    let world = null;
    if (LAB) {
      const { createMaterialLab } = await import('./world/MaterialLab.js');
      world = await createMaterialLab(engine, { mapId: this.mapId });
    } else if (this.mods.worldMod?.createWorld) {
      try {
        world = await this.mods.worldMod.createWorld(engine, { mapId: this.mapId, quality: engine.settings.quality });
      } catch (e) {
        console.error('[main] createWorld falló, se usa la arena de pruebas', e);
        showDevError('createWorld falló: ' + e.message);
        engine.collision.clear();
        world = null;
      }
    }
    if (!world) {
      const { createTestArena } = await import('./game/TestArena.js');
      world = await createTestArena(engine);
    }
    this.world = world;
    if (!engine.collision.ready) engine.collision.finalize();
    engine.setWorld(world);
  }

  /** Benchmark: recorre el mapa con la cámara cinemática y mide fps (window.__BDB_BENCH). */
  runBenchmark(seconds = 20) {
    const { engine } = this;
    const samples = [];
    let t = 0;
    const cam = engine.addSystem({
      priority: 1,
      update: (dt) => {
        this._placeMenuCamera(dt * 3);
        t += engine.time.realDt || dt;
        if (t > 1.5) samples.push(engine.time.realDt * 1000);
        if (t >= seconds && !window.__BDB_BENCH) {
          const sorted = [...samples].sort((a, b) => a - b);
          const avg = samples.reduce((a, b) => a + b, 0) / Math.max(1, samples.length);
          const p99 = sorted[Math.floor(sorted.length * 0.99)] || avg;
          const st = engine.stats();
          window.__BDB_BENCH = {
            seconds, frames: samples.length, avgFps: Math.round(1000 / avg), avgMs: +avg.toFixed(2),
            onePercentLowFps: Math.round(1000 / p99), drawCalls: st.drawCalls, triangles: st.triangles, backend: st.backend, quality: st.quality,
          };
          console.info('[bench]', JSON.stringify(window.__BDB_BENCH));
          engine.removeSystem(cam);
        }
      },
    });
  }

  // ------------------------------------------------------------------ menú
  showMainMenu() {
    const { engine } = this;
    this.state = 'menu';
    this._menuCam = engine.addSystem({ priority: 1, update: (dt) => this._placeMenuCamera(dt) });
    if (!this.menu) {
      this.menu = new this.mods.menuMod.MainMenu({ engine, bus: engine.bus, settings: this.settings });
      this.menu.onPlay?.((opts) => this.startMatch(opts));
      this.menu.onSettingsChange?.((s) => this.applySettings(s));
    }
    this.menu.show();
    engine.bus.emit('ui:menu', { open: true });
  }

  _placeMenuCamera(dt) {
    const cam = this.engine.camera;
    this._menuT = (this._menuT || 0) + dt;
    const w = this.world;
    const shots = w?.menuCameras;
    if (shots && shots.length) {
      const idx = Math.floor(this._menuT / 14) % shots.length;
      const s = shots[idx];
      const k = (this._menuT % 14) / 14;
      cam.position.lerpVectors(s.from, s.to, k);
      cam.lookAt(s.target);
    } else {
      const t = this._menuT * 0.03;
      const c = w?.bounds ? w.bounds.getCenter(new THREE.Vector3()) : new THREE.Vector3();
      cam.position.set(c.x + Math.cos(t) * 26, 7.5, c.z + Math.sin(t) * 26);
      cam.lookAt(c.x, 2.5, c.z);
    }
  }

  applySettings(s) {
    const prevQuality = this.settings.quality;
    Object.assign(this.settings, s);
    saveSettings(this.settings);
    const e = this.engine;
    // Solo se reconstruye el pipeline si la calidad cambia de verdad (s.quality es un id: 'low'…'ultra')
    if (s.quality && s.quality !== prevQuality) { GpuGuard.olvida(); e.setQuality(this.settings.quality); }
    e.baseFov = this.settings.fov;
    e.setWorldFov(this.settings.fov);
    e.setViewmodelFov(this.settings.vmFov);
    this.audio?.setVolumes?.(this.settings.volumes);
    $('fps').style.display = this.settings.showFps || URLP.has('fps') ? 'block' : 'none';
  }

  // ------------------------------------------------------------------ partida
  async startMatch(opts = {}) {
    try {
      await this._startMatch(opts);
    } catch (e) {
      // Si algo falla al desplegar, se informa y se vuelve al menú (sin dejar la pantalla de carga colgada)
      console.error('[main] error al empezar la partida', e);
      showDevError('startMatch: ' + (e.stack || e.message));
      setLoading(null, 'Error al desplegar: ' + e.message);
      setTimeout(() => {
        hideLoading();
        if (this.mods.menuMod?.MainMenu) this.quitToMenu();
      }, 4000);
    }
  }

  async _startMatch({ mode = 'tdm', loadout = {}, map = null } = {}) {
    const { engine } = this;
    if (this.session) this.endSession();
    if (map && map !== this.world?.id) {
      this.menu?.hide();
      await this.switchMap(map);
    }
    // Pantalla de despliegue: tapa la aparición de bots y el precalentamiento de sombreadores
    setLoading(0.95, `Desplegando en ${mapInfo(this.world?.id ?? this.mapId).article}…`);
    showLoading();
    this.menu?.hide();
    if (this._menuCam) { engine.removeSystem(this._menuCam); this._menuCam = null; }
    engine.bus.emit('ui:menu', { open: false });
    this.state = 'playing';

    const bus = engine.bus;
    const combat = new Combat({ engine, collision: engine.collision, bus });
    engine.addSystem(combat);
    const player = new Player({ engine, collision: engine.collision, bus, team: 'A', name: this.settings.playerName || 'Tú' });
    if (MODES[mode] && !MODES[mode].teams) player.team = null;
    engine.addSystem(player);
    combat.register(player);
    const playerLate = { priority: 90, update: () => player.lateUpdate() };
    engine.addSystem(playerLate);

    const match = new Match({ engine, bus, combat, world: this.world, player, mode });
    engine.addSystem(match);
    match.addParticipant(player);

    const session = { combat, player, match, mode, systems: [combat, player, playerLate, match] };
    this.session = session;

    // Rachas de bajas
    const streaks = new Killstreaks({ engine, bus, combat, match, collision: engine.collision, player });
    engine.addSystem(streaks);
    session.systems.push(streaks);
    session.killstreaks = streaks;

    // Armas
    if (this.mods.weaponsMod) {
      const WS = this.mods.weaponsMod.WeaponSystem;
      const create = this.mods.weaponsMod.createWeaponSystem;
      try {
        const ws = WS ? new WS({ engine, player, combat, bus }) : await create({ engine, player, combat, bus });
        session.weapons = ws;
        engine.addSystem(ws);
        session.systems.push(ws);
        await ws.equip?.({ primary: loadout.primary || 'toro_ar', secondary: loadout.secondary || 'bravo_pistol', grenades: 2 });
      } catch (e) {
        console.error('[main] WeaponSystem falló', e);
        showDevError('WeaponSystem: ' + e.message);
      }
    }

    // Spawn del jugador
    const spawn = match.pickSpawn(player);
    player.respawn(spawn.position.clone(), spawn.yaw);

    // Bots
    const noBots = URLP.has('nobots');
    if (this.mods.aiMod?.BotManager && !noBots) {
      try {
        const bm = new this.mods.aiMod.BotManager({ engine, world: this.world, combat, collision: engine.collision, bus, match, difficulty: this.settings.difficulty });
        await bm.init?.();
        session.bots = bm;
        match.setBotManager(bm);
        engine.addSystem(bm);
        session.systems.push(bm);
        const names = [...BOT_NAMES].sort(() => Math.random() - 0.5);
        let n = 0;
        const spawnBot = async (team) => {
          const fake = { team, alive: false, position: new THREE.Vector3() };
          const s = match.pickSpawn(fake);
          const bot = await bm.spawn({ team, name: names[n++ % names.length], position: s.position.clone(), yaw: s.yaw });
          if (bot) match.addParticipant(bot);
        };
        const m = MODES[mode] || MODES.tdm;
        if (m.teams) {
          const [allies, enemies] = m.botsPerTeam;
          for (let i = 0; i < allies; i++) await spawnBot('A');
          for (let i = 0; i < enemies; i++) await spawnBot('B');
        } else {
          for (let i = 0; i < m.bots; i++) await spawnBot(null);
        }
      } catch (e) {
        console.error('[main] BotManager falló', e);
        showDevError('BotManager: ' + e.message);
      }
    }

    // HUD
    if (this.mods.hudMod?.HUD) {
      try {
        const hud = new this.mods.hudMod.HUD({ engine, bus, player, weapons: session.weapons, match, world: this.world });
        session.hud = hud;
        const sys = { priority: 100, runWhenPaused: true, update: (dt) => hud.update(dt) };
        engine.addSystem(sys);
        session.systems.push(sys);
        hud.show?.();
      } catch (e) {
        console.error('[main] HUD falló', e);
        showDevError('HUD: ' + e.message);
      }
    }

    // Pausa al perder el pointer lock
    session.offs = [
      bus.on('input:unlock', () => { if (this.state === 'playing' && !DEV) this.pause(); }),
      bus.on('match:end', () => this._onMatchEnd()),
    ];
    this._setupClickToPlay();
    match.start();
    mark('match-setup');
    await engine.prewarm(2);
    mark('match-ready');
    engine.guard.comprueba();
    hideLoading();
    // Captura del ratón sin un clic extra: el clic en "Desplegar" sigue contando como gesto del usuario
    // durante unos segundos. Si el navegador no la concede, queda el aviso "Haz clic para jugar".
    if (!DEV && !engine.input.locked) engine.input.requestLock();
    window.__BDB_READY = true;
  }

  _setupClickToPlay() {
    const el = $('click-to-play');
    const canvas = this.engine.renderer.domElement;
    const lock = () => {
      if (this.state !== 'playing') return;
      this.engine.input.requestLock();
    };
    if (!this._clickBound) {
      canvas.addEventListener('click', lock);
      el.addEventListener('click', () => { el.style.display = 'none'; lock(); });
      this._clickBound = true;
    }
    if (!DEV && !this.engine.input.locked) el.style.display = 'flex';
    if (!this._lockHideBound) {
      this.engine.bus.on('input:lock', () => { el.style.display = 'none'; });
      this._lockHideBound = true;
    }
  }

  pause() {
    const { engine } = this;
    if (this.state !== 'playing') return;
    this.state = 'paused';
    engine.paused = true;
    $('click-to-play').style.display = 'none';
    if (this.mods.pauseMod?.PauseMenu) {
      if (!this.pauseMenu) {
        this.pauseMenu = new this.mods.pauseMod.PauseMenu({ engine, bus: engine.bus, settings: this.settings });
        this.pauseMenu.onResume?.(() => this.resume());
        this.pauseMenu.onQuit?.(() => this.quitToMenu());
        this.pauseMenu.onSettingsChange?.((s) => this.applySettings(s));
      }
      this.pauseMenu.show();
    } else {
      const el = $('click-to-play');
      el.textContent = 'Pausa — haz clic para continuar';
      el.style.display = 'flex';
      el.onclick = () => { el.style.display = 'none'; this.resume(); };
    }
    engine.bus.emit('ui:pause', { paused: true });
  }

  resume() {
    const { engine } = this;
    this.pauseMenu?.hide();
    this.state = 'playing';
    engine.paused = false;
    engine.input.requestLock();
    engine.bus.emit('ui:pause', { paused: false });
    // Si el navegador no concede el bloqueo del ratón, se pide un clic
    setTimeout(() => {
      if (this.state === 'playing' && !engine.input.locked && !DEV) $('click-to-play').style.display = 'flex';
    }, 400);
  }

  _onMatchEnd() {
    // El HUD muestra la pantalla final; tras unos segundos se vuelve al menú
    this.state = 'ended';
    this.engine.input.exitLock();
    setTimeout(() => {
      if (this.state === 'ended') this.quitToMenu();
    }, 12000);
  }

  endSession() {
    const s = this.session;
    if (!s) return;
    const { engine } = this;
    for (const off of s.offs || []) off();
    for (const sys of s.systems) {
      engine.removeSystem(sys);
      try { sys.dispose?.(); } catch (e) { console.warn(e); }
    }
    s.hud?.dispose?.();
    this.session = null;
  }

  quitToMenu() {
    this.endSession();
    this.engine.paused = false;
    this.pauseMenu?.hide();
    this.engine.input.exitLock();
    if (this.mods.menuMod?.MainMenu) this.showMainMenu();
    else location.reload();
  }

  _updateFps(dt) {
    const el = $('fps');
    if (el.style.display !== 'block') return;
    this._fpsT = (this._fpsT || 0) + dt;
    if (this._fpsT < 0.5) return;
    this._fpsT = 0;
    const s = this.engine.stats();
    el.textContent = `${s.backend} · ${s.fps} fps · ${s.frameMs} ms · ${s.drawCalls} dc · ${(s.triangles / 1e6).toFixed(2)}M tris · ${s.quality}`;
  }
}

const game = new Game();
if (URLP.has('fps') || game.settings.showFps) $('fps').style.display = 'block';
game.boot().catch((e) => {
  console.error(e);
  showDevError('Error fatal: ' + (e.stack || e.message));
  setLoading(null, 'Error al iniciar: ' + e.message);
});

export { game, TEAMS };
