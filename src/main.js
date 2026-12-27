// Battle de Barrio: arranque, flujo menú → partida y cableado de sistemas.
import * as THREE from 'three/webgpu';
import { Engine } from './core/Engine.js';
import { GpuGuard, pideAdaptador } from './core/GpuGuard.js';
import { cuentaMapa, siHayOtraVersion, hayCortes, recuperaCortes, EDICION } from './core/descarga.js';
import { Equipo } from './core/Equipo.js';
import { Turno } from './core/Turno.js';
import { EventBus } from './core/EventBus.js';
import { Mando } from './core/Mando.js';
import { loadSettings, saveSettings, getPreset, completaMando, URLP, TEAMS } from './config.js';
import { Combat } from './combat/Combat.js';
import { Player } from './player/Player.js';
import { AyudaPunteria } from './player/AyudaPunteria.js';
import { Match, MODES } from './game/Match.js';
import { Killstreaks } from './game/Killstreaks.js';
import { WEAPONS } from './weapons/WeaponDefs.js';
import { mapId, mapInfo, mapAvailable } from './world/maps.js';
import { Pipeline } from './render/Pipeline.js';
import SSRNode from 'three/addons/tsl/display/SSRNode.js';

// Módulos de otros equipos: se cargan solo si existen (el proyecto se construye en paralelo).
const OPTIONAL = import.meta.glob([
  './world/World.js',
  './weapons/WeaponSystem.js',
  './ai/BotManager.js',
  './audio/AudioSystem.js',
  './ui/MainMenu.js',
  './ui/HUD.js',
  './ui/PauseMenu.js',
  './ui/NavegaMando.js',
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

let caida = false; // hay un aviso en la pantalla de carga (la gráfica ha fallado, falta el mapa, se va a recargar) y ya no se toca
const carga = { p: 0, msg: '' };
function setLoading(p, msg) {
  if (caida) return;
  if (msg) carga.msg = msg;
  if (p != null) carga.p = Math.max(carga.p, Math.min(1, p)); // nunca hacia atrás
  $('loading-bar').style.width = `${(carga.p * 100).toFixed(1)}%`;
  $('loading-msg').textContent = p == null ? carga.msg : `${carga.msg} ${Math.floor(carga.p * 100)} %`;
}
/**
 * Segunda línea de la carga: megas que han llegado y, cuando hay con qué calcularlo, cuánto queda de descarga. Devuelve la función que la
 * pone al día. Lo que ya está en el equipo no se cuenta: si no hay que bajar nada, no sale.
 */
function notaDescarga() {
  const pasos = []; // [ms, bytes] de los últimos ocho segundos
  return ({ llegados, total }) => {
    const t = performance.now(), MB = (b) => Math.round(b / 1e6);
    pasos.push([t, llegados]);
    while (t - pasos[0][0] > 8000) pasos.shift();
    let nota = '';
    if (total > 1e6 && llegados < total && !caida) {
      const [t0, b0] = pasos[0], s = (total - llegados) / (llegados - b0) * (t - t0) / 1000;
      nota = `${MB(llegados)} de ${MB(total)} MB`;
      if (t - t0 > 3000 && s > 3 && s < 5400) nota += s < 55 ? ` · quedan unos ${Math.ceil(s / 5) * 5} s` : ` · quedan unos ${Math.max(1, Math.round(s / 60))} min`;
    }
    $('loading-nota').textContent = nota;
  };
}
/** Un trozo de la barra: devuelve una función que la mueve de `a` a `b` según el avance (0..1) de esa fase. */
const tramo = (a, b, msg) => (k) => setLoading(a + (b - a) * Math.min(1, Math.max(0, k)), msg);
function hideLoading() {
  if (caida) return;
  $('loading').classList.add('hidden');
}
function showLoading(msg) {
  if ($('loading').classList.contains('hidden')) carga.p = 0;
  $('loading').classList.remove('hidden');
  if (msg) { carga.msg = msg; $('loading-msg').textContent = msg; }
}
/** Deja que el navegador pinte (con la ventana tapada no hay fotogramas: sigue igual). */
const pinta = () => new Promise((r) => { const t = setTimeout(r, 60); requestAnimationFrame(() => { clearTimeout(t); setTimeout(r); }); });

// Cuántos archivos lleva cargar cada mapa: se apunta al acabar, y la siguiente vez la barra avanza con la cuenta exacta
const ARCHIVOS = { albanchez: 190, calle_del_sol: 150, mp_plaza: 190 };
const CLAVE_ARCHIVOS = 'bdb.archivos.v1';
const archivosDe = (id) => { try { return JSON.parse(localStorage.getItem(CLAVE_ARCHIVOS))?.[id] || ARCHIVOS[id] || 180; } catch (e) { return ARCHIVOS[id] || 180; } };
function apuntaArchivos(id, n) {
  try { localStorage.setItem(CLAVE_ARCHIVOS, JSON.stringify({ ...JSON.parse(localStorage.getItem(CLAVE_ARCHIVOS) || '{}'), [id]: n })); } catch (e) { /* sin almacenamiento */ }
}

// three r188 rehace los sombreadores del SSR (y los compila en el acto) cada vez que se compila CUALQUIER material que lo lee, que
// son todos los del mundo: era la mitad larga de la espera al cargar, y un parón por cada soldado o arma nueva. Con una vez basta.
const montaSSR = SSRNode.prototype.setup;
SSRNode.prototype.setup = function setup(builder) {
  if (this._montado) return this.getTextureNode();
  this._montado = true;
  return montaSSR.call(this, builder);
};

/**
 * Compilación en paralelo. three compila al dibujar: cada sombreador nuevo para el juego hasta que está listo, uno detrás de otro.
 * Aquí lo que se encuentra sin compilar al dibujar un fotograma se pide sin esperar (three no dibuja un objeto hasta que su
 * sombreador está listo) y `espera()` avisa cuando están todos. Solo vale para los fotogramas del juego y para lo que se dibuja de
 * paso durante compileAsync (SSR, sombras): lo que se dibuja una sola vez (sondas, compresión de texturas) sigue siendo inmediato.
 */
class Compilador {
  constructor(engine) {
    this.engine = engine;
    this.pend = new Set();
    this.curso = new Map(); // pipeline → promesa
    this.dibujando = false;
    const r = engine.renderer, P = r._pipelines, pide = P?.getForRender;
    this.activo = typeof pide === 'function' && URLP.get('paralelo') !== '0';
    if (!this.activo) return;
    P.getForRender = (ro, promesas = null) => {
      if (promesas || !(this.dibujando || r._precompilationState) || /^PMREM|^TextureCompressor/.test(ro.material?.name || '')) return pide.call(P, ro, promesas);
      const nuevas = [];
      const res = pide.call(P, ro, nuevas);
      for (const p of nuevas) {
        this.pend.add(p);
        this.curso.set(res, p);
        p.finally(() => { this.pend.delete(p); this.curso.delete(res); });
      }
      return res;
    };
    // si algo se deja de usar mientras se compila, se suelta al acabar: en WebGL se le seguiría preguntando a un programa borrado
    const suelta = P._releasePipeline;
    P._releasePipeline = (q) => {
      const p = this.curso.get(q);
      if (p) { if (URLP.has('paralelo')) console.info('[compilador] sobra', q.fragmentProgram?.name); p.finally(() => { if (q.usedTimes === 0) suelta.call(P, q); }); } else suelta.call(P, q);
    };
    const yo = this, dibuja = Pipeline.prototype.render;
    Pipeline.prototype.render = function render(...a) { // el pipeline se rehace al cambiar la calidad
      yo.dibujando = true;
      try { return dibuja.apply(this, a); } finally { yo.dibujando = false; }
    };
  }

  /** Espera a los sombreadores pedidos. avance(0..1). */
  async espera(avance) {
    let max = 0;
    while (this.pend.size) {
      max = Math.max(max, this.pend.size);
      avance?.(1 - this.pend.size / max);
      await Promise.race([...this.pend, new Promise((r) => { setTimeout(r, 200); })]);
    }
  }

  /** Compila todo lo que hay en las dos escenas y lo dibuja una vez. Con la pantalla de carga delante. */
  async todo(avance = () => {}) {
    const { engine } = this, r = engine.renderer;
    if (!this.activo) { await engine.prewarm(2); return; }
    const compila = r.compileAsync;
    r.compileAsync = (e, c, d = null, f = null) => compila.call(r, e, c, d, f || ((ev) => avance(0.7 * (ev.loaded / Math.max(1, ev.total)))));
    try {
      await engine.prewarm(1); // pide lo que falte: sombras, SSR, oclusión, composición…
      engine._holdRender = engine._prewarming = true; // ni se dibuja ni corre la partida mientras tanto
      try { await this.espera((k) => avance(0.7 + 0.25 * k)); } finally { engine._holdRender = engine._prewarming = false; }
    } finally {
      r.compileAsync = compila;
    }
    await engine.prewarm(1); // y ahora se dibuja todo de verdad
    await this.espera();
    avance(1);
  }

  /** Compila lo que cuelga de `grupo` como si estuviera en `escena`, sin añadirlo ni parar el juego. */
  async grupo(grupo, pase, escena, camara) {
    const r = this.engine.renderer;
    if (!this.activo || !pase?.renderTarget) return;
    const vacios = [];
    grupo.traverse((o) => {
      o.frustumCulled = false;
      if (o.isInstancedMesh && o.count === 0) { vacios.push(o); o.count = 1; }
    });
    const rt = r.getRenderTarget(), mrt = r.getMRT(), ctx = r.contextNode;
    let p;
    try {
      r.setRenderTarget(pase.renderTarget);
      r.setMRT(pase.getMRT?.() ?? null);
      if (pase.contextNode !== null && pase._getContextNode) r.contextNode = pase._getContextNode(r);
      p = r.compileAsync(grupo, camara, escena); // guarda el estado al llamarlo: se puede devolver ya
    } finally {
      r.setRenderTarget(rt);
      r.setMRT(mrt);
      r.contextNode = ctx;
    }
    try { await p; } finally { for (const o of vacios) o.count = 0; }
  }
}

/**
 * ¿Cabe el juego en la gráfica? El navegador no dice cuánta memoria hay libre, pero sí si una reserva falla: antes de arrancar se
 * piden texturas por lo que ocupa una partida y se sueltan enseguida (unos 100 ms). Si no caben, se empieza ya en el escalón ligero
 * de GpuGuard (texturas menores, o menores y WebGL2) en vez de cargar entero, quedarse sin memoria y tener que reiniciar.
 * Donde el sistema presta memoria del equipo a la gráfica (Windows) todo cabe siempre: ahí sigue decidiendo GpuGuard.
 */
const MB_LIGERA = 1000;
/** Lo que ocupa una partida en la gráfica (medido en Albanchez, Alta): mapa, soldados y armas, y las imágenes intermedias según la pantalla. */
function mbPartida(settings) {
  const p = getPreset(settings);
  const lado = Math.min(devicePixelRatio || 1, p.maxPixelRatio ?? 1) * (p.renderScale ?? 1);
  const armas = p.texMax <= 1024 ? 30 : p.texMax <= 2048 ? 110 : 400; // las que se pueden coger del suelo, además de las dos propias
  return armas + (p.texMax <= 1024 ? 1000 : p.texMax <= 2048 ? 1200 : p.maxPixelRatio > 1 ? 1750 : 1400) + 125 * Math.min(p.maxPixels, innerWidth * innerHeight * lado * lado) / 1e6;
}
async function eligeSegunMemoria(settings) { // → true si se ha bajado de escalón
  const pide = URLP.get('memoria'); // ?memoria=0 no mira; ?memoria=900 hace como si solo cupieran 900 MB
  if (!navigator.gpu || settings.backend === 'webgl' || pide === '0' || navigator.userAgentData?.mobile) return;
  const CLAVE = 'bdb.grafica'; // la de GpuGuard: { n: escalón, p: pérdidas, t: cuándo }
  try {
    const s = JSON.parse(sessionStorage.getItem(CLAVE));
    if (s?.sonda) sessionStorage.removeItem(CLAVE); // lo puso esta prueba en otra carga: se vuelve a mirar
    else {
      const g = new GpuGuard(() => {});
      if (g.nivel > 0 || g.perdidas > 0 || g.escalon.webgl) return; // viene de un fallo de verdad: manda ese escalón
    }
  } catch (e) { return; }
  let device = null;
  try {
    const t0 = performance.now();
    const adapter = await pideAdaptador({ powerPreference: 'high-performance', featureLevel: 'compatibility' });
    if (!adapter) return;
    device = await adapter.requestDevice();
    const hace = mbPartida(settings);
    let cabe = Infinity;
    if (pide) cabe = Number(pide);
    else {
      const tope = Math.ceil(hace / 128), pruebas = [];
      for (let i = 0; i < tope; i++) { // de 128 en 128 MB: así se sabe también cuánto cabe
        device.pushErrorScope('out-of-memory');
        device.createTexture({ size: [4096, 4096], format: 'rgba16float', usage: GPUTextureUsage.TEXTURE_BINDING | GPUTextureUsage.COPY_DST });
        pruebas.push(device.popErrorScope());
      }
      const i = (await Promise.race([Promise.all(pruebas), new Promise((r) => { setTimeout(r, 2000, []); })])).findIndex(Boolean);
      if (i >= 0) cabe = i * 128;
    }
    window.__BDB_MEMORIA = { hace: Math.round(hace), cabe: Number.isFinite(cabe) ? cabe : 'de sobra', ms: Math.round(performance.now() - t0) };
    console.info(`[main] memoria gráfica: ${Number.isFinite(cabe) ? `caben ${cabe} MB de los ${Math.round(hace)} que hacen falta` : `hay los ${Math.round(hace)} MB que hacen falta`} (${window.__BDB_MEMORIA.ms} ms)`);
    if (cabe < hace) {
      sessionStorage.setItem(CLAVE, JSON.stringify({ n: cabe >= MB_LIGERA ? 1 : 2, t: Date.now(), sonda: true }));
      return true;
    }
  } catch (e) {
    console.info('[main] sin medir la memoria gráfica:', e.message);
  } finally {
    device?.destroy(); // suelta todo lo reservado
  }
}

// Lo que se nota en la mano al disparar: [motor grave, motor agudo, ms]
const GOLPE = { pistol: [0.25, 0.5, 60], smg: [0.2, 0.45, 45], ar: [0.35, 0.5, 60], shotgun: [1, 0.7, 150], sniper: [1, 0.8, 170] };

/** Vibración del mando en partida. Devuelve las funciones para quitarla. */
function vibraciones(bus, mando, player) {
  let seguidos = 0, ultimo = 0;
  return [
    bus.on('weapon:fire', (e) => {
      if (!e.isPlayer) return;
      const [grave, agudo, ms] = GOLPE[WEAPONS[e.weaponId]?.class] || GOLPE.ar, t = performance.now();
      seguidos = t - ultimo < 200 ? seguidos + 1 : 1;
      ultimo = t;
      if (seguidos > 3) mando.vibra(grave * 0.1, agudo * 0.42, 26); // el motor no llega a parar entre dos tiros: una ráfaga entera sería un zumbido seguido
      else mando.vibra(grave, agudo, ms);
    }),
    bus.on('weapon:melee', (e) => { if (e.isPlayer && e.stage !== 'swing') mando.vibra(e.stage === 'hit' ? 0.75 : 0.45, 0.45, 90); }),
    bus.on('player:damaged', (e) => mando.vibra(Math.min(1, 0.3 + e.amount / 70), 0.5, 140)),
    bus.on('weapon:recoge', () => mando.vibra(0.35, 0.3, 70)),
    bus.on('player:death', () => mando.vibra(1, 0.7, 450)),
    bus.on('land', (e) => { if (e.isPlayer && e.impactSpeed > 6) mando.vibra(Math.min(1, e.impactSpeed / 18), 0.2, 110); }),
    bus.on('explosion', (e) => {
      const k = 1 - e.position.distanceTo(player.position) / ((e.radius || 6) * 4);
      if (k > 0 && player.alive) mando.vibra(k, k * 0.6, 160 + 220 * k);
    }),
  ];
}

const BOT_NAMES = [
  'El Rubio', 'Paco', 'La Chari', 'Moha', 'El Niño', 'Kike', 'Yeray', 'Toñi', 'El Gallego', 'Fran',
  'Lucía', 'Iker', 'Dani', 'Vane', 'Rocky', 'Jonny', 'La Mari', 'Curro', 'Nacho', 'Sole', 'Tito', 'Brenda',
];

/** ¿Nombra la página que da ahora el servidor otro programa que el que está en marcha? null: no contesta, o contesta otra cosa (el aviso de una wifi). */
async function publicadaOtra() {
  const programa = (texto) => texto.match(/<script[^>]+type="module"[^>]*\ssrc="([^"]+)"/)?.[1];
  try {
    const r = await fetch(import.meta.env.BASE_URL || '/', { cache: 'no-store', signal: AbortSignal.timeout(6000) });
    const suyo = r.ok ? programa(await r.text()) : null, mio = document.querySelector('script[type="module"][src]')?.getAttribute('src');
    return suyo && mio ? suyo !== mio : null;
  } catch { return null; }
}

class Game {
  constructor() {
    this.settings = loadSettings();
    this.engine = null;
    this.world = null;
    this.mods = {};
    this.state = 'boot';
    this._rejillas = []; // rejillas de luz de mapas ya soltados (_sueltaViejos)
    this.session = null; // partida actual
    // mapa: el de la URL (admite ids de prueba fuera del registro), el último elegido o el principal.
    // Con ?dev=1 y sin mapa, siempre Calle del Sol: es el banco de las pruebas y las capturas (tools/test)
    this.mapId = URLP.get('map') || (DEV ? 'calle_del_sol' : mapId(this.settings.map));
  }

  async boot() {
    this._preparaMando();
    try { sessionStorage.removeItem('bdb.programa'); } catch { /* datos bloqueados */ } // ha llegado: si otro día falta, se vuelve a recargar solo (index.html)
    siHayOtraVersion(() => this._otraVersion());
    window.addEventListener('vite:preloadError', () => this._otraVersion()); // falta un trozo del programa
    this.turno = new Turno(() => this._sinTurno());
    if (!(LAB || DEV || URLP.has('bench')) || URLP.has('turno')) await this.turno.pide(); // dos juegos a la vez no caben en la gráfica
    setLoading(0.01, 'Iniciando motor gráfico…');
    // Módulos opcionales: se piden ya, mientras arranca el motor
    const modulos = Promise.all(['world/World', 'weapons/WeaponSystem', 'ai/BotManager', 'audio/AudioSystem', 'ui/MainMenu', 'ui/HUD', 'ui/PauseMenu'].map((m) => optional(`./${m}.js`)));
    this.equipo = new Equipo({ settings: this.settings, params: URLP, pantalla: { pon: showLoading, quita: hideLoading } });
    await this.equipo.antesDeCargar(); // con qué calidad se empieza, y los avisos si este equipo no va a poder
    this.ligero = await eligeSegunMemoria(this.settings);
    if (this.ligero && await this.turno.pideSitio()) this.ligero = await eligeSegunMemoria(this.settings);
    const engine = new Engine({ container: $('app'), settings: this.settings, bus: this.bus, mando: this.mando });
    engine.bus.on('engine:gpu', (f) => this._graficaCaida(engine, f));
    await engine.init();
    this.engine = engine;
    this.equipo.conecta(this);
    mark('engine');
    window.__BDB = this;
    this.compilador = new Compilador(engine);
    engine.assets.onProgress((l, t) => this._archivo?.(l, t));
    // Un muro con sondas de reflexión lee hasta 19 texturas. Hay gráficas y navegadores que solo dan 16 (WebGL2 en Windows, por
    // ejemplo): allí esos muros no se dibujarían, así que se quedan con el reflejo del cielo.
    const b = engine.renderer.backend;
    const caben = b.isWebGPUBackend ? b.device.limits.maxSampledTexturesPerShaderStage : engine.maxTextures;
    if (caben < 20) {
      engine._probeSize = () => 0;
      console.info(`[main] ${caben} texturas por sombreador: sin sondas de reflexión locales`);
    }
    // Al compilar, las ranuras de sondas tienen todas la misma textura (el cielo) y three las juntaría en una sola para siempre: los
    // coches y los cristales reflejarían el cielo en vez de la calle. Se separan solo las que usa el mapa (dos de sala, dos de calle).
    const { probes } = engine, ponMundo = probes.setWorld;
    probes.setWorld = (mundo, opciones) => {
      ponMundo.call(probes, mundo, opciones);
      probes.u.slots.forEach((r, i) => { r.tex.mergeable = !probes.zones.some((z) => (z.kind === 'interior') === (i < 2)); });
    };
    // las sondas se guardan comprimidas (la octava parte): se pasan según se van capturando
    const captura = engine.captureProbes;
    engine.captureProbes = async (avance, turno) => {
      if (this._sinCapturar) { this._sinCapturar = 'pedida'; return; } // al cambiar la calidad, después de compilar
      const enMarcha = [];
      await captura.call(engine, (k) => { enMarcha.push(this._comprimeSondas()); avance?.(k); }, turno);
      await Promise.all(enMarcha);
    };

    const [worldMod, weaponsMod, aiMod, audioMod, menuMod, hudMod, pauseMod] = await modulos;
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
    const conMenu = !(LAB || DEV || URLP.has('bench')) && !!menuMod?.MainMenu;
    await this._warmWorld({ reflejos: !conMenu || URLP.get('reflejosantes') === '1' });

    engine.addSystem({ priority: 99, runWhenPaused: true, update: (dt) => this._updateFps(dt) });
    engine.addSystem({ priority: 5, update: (dt) => this.world?.update?.(dt, engine) });
    await this.equipo.antesDeJugar(); // la primera vez en este equipo, prueba corta para acertar con la calidad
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

  // ------------------------------------------------------------------ mando
  /** Lo primero de todo: hasta los avisos de antes de cargar se pueden pulsar con el mando. */
  _preparaMando() {
    const bus = (this.bus = new EventBus()), mando = (this.mando = new Mando({ bus, ajustes: this.settings.mando }));
    mando.alGuardar = (m) => { this.settings.mando = m; saveSettings(this.settings); };
    mando.alSondear(() => this._sondeado());
    optional('./ui/NavegaMando.js').then((m) => { if (m?.NavegaMando) this.navega = new m.NavegaMando({ mando, bus }); }).catch((e) => console.error('[main] menús con mando', e));
    bus.on('input:dispositivo', ({ tipo }) => {
      if (this.state !== 'playing') return;
      if (tipo === 'mando') $('click-to-play').style.display = 'none';
      else setTimeout(() => { if (mando.jugando) this._pideCaptura(); }, 60); // vuelve al ratón a mitad de partida (si no era Esc, que pausa)
    });
    bus.on('mando:desconectado', ({ activo }) => { if (activo && mando.jugando) this.pause(); });
    bus.on('input:lock', () => { if (this.state !== 'playing') this.engine.input.exitLock(); }); // ha llegado tarde, con la pausa ya puesta
    bus.on('match:continuar', () => { if (this.state === 'ended') this.quitToMenu(); });
    document.addEventListener('visibilitychange', () => { if (document.hidden && mando.jugando && !DEV) this.pause(); });
  }

  /** Los botones del mando son los del juego solo mientras se juega de verdad; si no, los de los menús. */
  _contexto() {
    const { engine } = this;
    this.mando.enJuego(this.state === 'playing' && !!this.session && !engine.paused && !engine._holdRender && !caida && $('loading').classList.contains('hidden'));
  }

  /** Tras cada lectura del mando, antes que los menús. */
  _sondeado() {
    const { mando, engine, audio } = this;
    this._contexto();
    // Un botón del mando no siempre le vale al navegador para dejar sonar: se prueba con cada uno y, si no hay manera, el HUD lo dice
    const parado = mando.activo && !this._callado && !!audio && audio.ctx?.state !== 'running';
    if (parado && (mando.algo || !this._sonidoT)) { audio.unlock?.(); this._sonidoT ??= performance.now(); }
    mando.sonidoParado = parado && performance.now() - (this._sonidoT ?? Infinity) > 800;
    if (mando.jugando) {
      const i = engine.input;
      if (mando.pulsado('PadMenu') || (!DEV && !i.locked && (i.pressed('Escape') || i.pressed('KeyP')))) this.pause();
    } else if (this.state === 'ended' && mando.pulsado('PadA') && performance.now() - this._finT > 1500) this.quitToMenu();
  }

  /** Pide la captura del ratón y, si el navegador no la concede, enseña el aviso para hacer clic. Con el mando no hace falta. */
  _pideCaptura() {
    if (DEV || this.mando.activo) return;
    this.engine.input.requestLock();
    setTimeout(() => {
      if (this.state === 'playing' && !this.engine.input.locked && !this.mando.activo) $('click-to-play').style.display = 'flex';
    }, 400);
  }

  /** La gráfica no puede seguir: se explica y se vuelve a arrancar con menos carga, en vez de dejar la pantalla en negro. */
  _graficaCaida(engine, { causa, recarga, webgl, igual }) {
    console.warn(`[main] gráfica: ${causa}${recarga ? (igual ? '; se reinicia igual' : '; se reinicia con menos carga') : ''}${webgl ? ', con WebGL2' : ''}`);
    const que = { memoria: 'La tarjeta gráfica se ha quedado sin memoria', perdida: 'Se ha perdido la conexión con la tarjeta gráfica', errores: 'El juego no se dibuja bien con WebGPU en este equipo' }[causa];
    const como = [igual ? '' : 'texturas más ligeras', webgl ? 'WebGL2' : ''].filter(Boolean).join(' y ');
    showLoading(recarga ? `${que}. Reiniciando${como ? ` con ${como}` : ''}…`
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

  /** Han pulsado «Jugar aquí» en otra pestaña. Con una partida a medias, se queda en pausa; si no, se recarga: suelta toda la memoria y se queda en el aviso. */
  async _sinTurno() {
    const { engine } = this;
    if (!this.session || !['playing', 'paused'].includes(this.state) || !$('loading').classList.contains('hidden')) { location.reload(); return; }
    engine.input.exitLock();
    this.pause();
    engine.stop();
    this._callado = true;
    this.audio?.ctx?.suspend?.();
    try { await this.turno.vuelve(); } catch { location.reload(); return; }
    this._callado = false;
    this.audio?.ctx?.resume?.();
    engine.start(); // y sigue en el menú de pausa
  }

  /**
   * Falta un trozo del programa o los archivos del mapa ya no son los suyos: puede que se haya publicado otra versión con esta abierta. Si es así se
   * recarga, para no jugar con mitad de cada una. Si solo se ha cortado la red no se toca nada: recargar dejaría al jugador en la página de error del
   * navegador, y los cortes ya tienen su aviso con «Reintentar». En partida se deja para cuando se vuelva al menú. Solo una vez por versión: si la
   * página que llega sigue siendo esta, se sigue como se pueda.
   */
  async _otraVersion() {
    this._hayOtra = true;
    const puede = () => !DEV && !caida && ['boot', 'menu'].includes(this.state);
    if (!puede() || this._mirandoVersion) return;
    this._mirandoVersion = true;
    const nueva = await publicadaOtra();
    this._mirandoVersion = false;
    if (nueva === false) this._hayOtra = false; // sin respuesta (null) se vuelve a mirar en el próximo menú
    if (!nueva || !puede()) return;
    const CLAVE = 'bdb.version', esta = String(EDICION);
    try { if (sessionStorage.getItem(CLAVE) === esta) return; sessionStorage.setItem(CLAVE, esta); } catch { return; } // sin poder apuntarlo sería un bucle
    showLoading('Hay una versión nueva del juego. Actualizando…');
    $('loading').classList.add('aviso');
    caida = true;
    setTimeout(() => {
      if (this.menu?.map) { this.settings.map = this.menu.map; saveSettings(this.settings); } // el mapa que tenía marcado
      location.reload();
    }, 1500);
  }

  /** El mapa no ha cargado: se dice y se ofrece repetir. No vuelve; se sale recargando la página. */
  _sinMapa(e) {
    if (caida) return new Promise(() => {}); // ya hay un aviso puesto, o se está recargando
    showLoading(`${e.corte ? 'Se ha cortado la descarga del mapa. Comprueba la conexión' : 'El mapa no se ha podido cargar. Espera un momento'} y vuelve a probar.`);
    $('loading').classList.add('aviso');
    caida = true;
    const b = $('loading-retry');
    b.style.display = 'block';
    b.onclick = () => { this.settings.map = this.mapId; saveSettings(this.settings); location.reload(); };
    return new Promise(() => {});
  }

  /** No han llegado los soldados o las armas: se dice y se espera a que pulsen «Reintentar». */
  _sinRed() {
    const marco = $('loading'), b = $('loading-retry');
    showLoading('Se ha cortado la conexión y faltan los soldados o las armas. Compruébala y vuelve a probar.');
    marco.classList.add('aviso');
    b.style.display = 'block';
    return new Promise((ok) => {
      b.onclick = () => { b.onclick = null; b.style.display = 'none'; marco.classList.remove('aviso'); ok(); };
    });
  }

  /** Comprime los reflejos capturados que sigan como salieron de la captura. */
  async _comprimeSondas() {
    const { probes, assets } = this.engine;
    if (URLP.get('sondas16') === '1') return; // sin comprimir, para comparar
    await Promise.all((probes.zones || []).filter((z) => z.pmrem && !z.pmrem.comprimido && z._enMarcha !== z.pmrem).map(async (z) => {
      const antes = (z._enMarcha = z.pmrem);
      let n = null;
      try { n = await assets.compressor.comprimeCubo(antes); } catch (e) { console.warn('[main] sonda sin comprimir:', e.message); }
      if (!n || n === antes) return; // la gráfica no puede
      if (z.pmrem !== antes || !probes.zones.includes(z)) { n.dispose(); return; } // ya hay otra captura u otro mapa
      z.pmrem = n;
      for (const s of probes._slots) if (s.zone === z) probes._bind(s, z);
      antes.dispose();
    }));
  }

  /**
   * Compila los sombreadores del mundo recién cargado y captura sus reflejos (con la pantalla de carga delante). reflejos: false, los
   * deja para `_prepara`: el menú sale tres o cuatro segundos antes.
   */
  async _warmWorld({ reflejos = true } = {}) {
    const { engine } = this;
    const avance = tramo(0.55, 0.93, 'Compilando sombreadores…');
    avance(0);
    engine.guard.comprueba(); // texturas y geometría que no hayan cabido
    // Cámara inicial bonita para el precalentamiento
    this._placeMenuCamera(0);
    this.world?.update?.(0, engine); // reparte los props por distancia: sin esto los reflejos se capturaban sin sus sombras
    await this.compilador.todo(avance);
    mark('prewarm');
    if (engine.probes?.active && reflejos) {
      await engine.captureProbes(tramo(0.93, 1, 'Capturando reflejos…'));
      mark('probes');
    }
    engine.guard.comprueba();
  }

  /**
   * Con el menú ya en pantalla se adelanta lo que hará falta al desplegar y no depende de la partida: malla de navegación,
   * soldados, armas y sus sombreadores. Si se despliega antes de que acabe, se espera a lo que quede.
   */
  _prepara() {
    const { engine, world } = this;
    if (this._listo?.world === world) return this._listo.promesa;
    const t0 = performance.now();
    const p = (this._listo = { world, avance: 0, armas: this._listo?.armas ?? null });
    p.promesa = (async () => {
      await this._recompilando;
      await pinta();
      const BM = this.mods.aiMod?.BotManager;
      const { pipeline, scene, vmScene, camera, vmCamera, probes } = engine;
      // Reflejos pendientes: a ratos de 7 ms entre fotogramas del menú; con una pantalla de carga delante, seguidos
      let desde = performance.now();
      const turno = () => {
        if (this.world !== world) throw new Error('se deja a medias: se ha cambiado de mapa');
        const tapado = !$('loading').classList.contains('hidden');
        if (performance.now() - desde < (tapado ? 150 : 7)) return null;
        return (tapado ? new Promise((ok) => { setTimeout(ok); }) : pinta()).then(() => { desde = performance.now(); });
      };
      if (probes.local && !probes.ready) await engine.captureProbes(null, turno);
      if (this.world !== world) return;
      const [soldados] = await Promise.all([
        BM?.prepara && !URLP.has('nobots') ? BM.prepara(engine, world, { paso: pinta, avance: (k) => { p.avance = 0.6 * k; } }) : null,
        (async () => { p.armas ??= await this._armasDeMuestra(); })(),
      ]);
      if (this.world !== world) return;
      p.avance = 0.6;
      if (soldados) await this.compilador.grupo(soldados, pipeline.scenePass, scene, camera);
      if (this.world !== world) return;
      p.avance = 0.85;
      if (p.armas) {
        await this.compilador.grupo(p.armas.mundo, pipeline.scenePass, scene, camera);
        await this.compilador.grupo(p.armas.mano, pipeline.vmPass, vmScene, vmCamera);
      }
      p.avance = 1;
      this._sueltaViejos();
      mark('preparado');
      console.info(`[main] despliegue preparado en ${Math.round(performance.now() - t0)} ms`);
    })().catch((e) => { console.warn('[main] preparar el despliegue:', e); });
    return p.promesa;
  }

  /** Con el mapa nuevo ya compilado (menú o partida), suelta lo que quedaba compilado de los anteriores. */
  _sueltaViejos() {
    if (!this._viejos) return;
    this.engine.sueltaDibujos(this._viejos, this._listo?.armas?.mundo);
    this._viejos = null;
    // al compilar para el mapa nuevo, three vuelve a subir la rejilla de luz del anterior (3 MB) con lo que aún la nombraba
    for (const r of this._rejillas.splice(0)) r.dispose();
  }

  /** Un juego de armas y efectos como el de la partida, fuera de la escena: deja en memoria sus modelos y sombreadores. */
  async _armasDeMuestra() {
    const WS = this.mods.weaponsMod?.WeaponSystem;
    if (!WS) return null;
    const { engine } = this;
    const mundo = new THREE.Group(), mano = new THREE.Group();
    const aparte = Object.create(engine, { scene: { value: mundo }, vmScene: { value: mano }, vmCamera: { value: mano } });
    const player = { yaw: 0, pitch: 0, team: 'A', position: new THREE.Vector3(), velocity: new THREE.Vector3() };
    const ws = new WS({ engine: aparte, player, combat: null, bus: new engine.bus.constructor() });
    ws.scope?.dispose?.();
    await ws.equip({ ...(this.menu?.loadout || { primary: 'toro_ar', secondary: 'bravo_pistol' }), grenades: 2 });
    await ws.trae?.(this.mods.aiMod?.ARMAS_BOTS || []); // las que se podrán coger del suelo
    for (const { holder: h } of Object.values(ws.models)) if (!h.parent) mano.add(h);
    mano.traverse((o) => { o.visible = true; });
    mundo.traverse((o) => { o.visible = true; });
    return { ws, mundo, mano };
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
      // lo que aún se preparaba de ese mapa se corta y se espera: si seguía después de soltarlo, volvía a crear sus sombras (128 MB)
      await this._listo?.promesa;
      this._viejos = engine.dibujosDelMundo();
      this.mods.aiMod?.BotManager?.suelta?.(old);
      engine.probes?.dispose();
      old?.dispose?.();
      if (old?.lightGrid) this._rejillas.push(old.lightGrid);
      engine.collision.clear();
      this._menuT = 0;
      this.mapId = id;
      engine.assets.cambiaMapa();
      await this.loadWorld();
      await engine.assets.sueltaAnterior();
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
    const { assets } = engine;
    const avance = tramo(0.02, 0.55, `Cargando ${mapInfo(this.mapId).article}${this.ligero ? ' con texturas ligeras: queda poca memoria gráfica' : ''}…`);
    avance(0);
    const antes = assets.loaded, previstos = archivosDe(this.mapId); // lo que ya estaba cargado (otro mapa) no cuenta
    const bytes = cuentaMapa(this.mapId), nota = notaDescarga();
    this._archivo = () => {
      const b = bytes(), listos = (assets.loaded - antes) / Math.max(previstos, assets.total - antes);
      avance(b.total > 1e6 ? 0.7 * b.llegados / b.total + 0.3 * listos : listos); // si hay que bajar, mandan los bytes; si no, los archivos
      nota(b);
    };
    const reloj = setInterval(this._archivo, 500);
    let world = null;
    if (LAB) {
      const { createMaterialLab } = await import('./world/MaterialLab.js');
      world = await createMaterialLab(engine, { mapId: this.mapId });
    } else if (this.mods.worldMod?.createWorld) {
      try {
        world = await this.mods.worldMod.createWorld(engine, { mapId: this.mapId, quality: engine.settings.quality });
      } catch (e) {
        console.error('[main] createWorld falló', e);
        showDevError('createWorld falló: ' + e.message);
        if (!DEV) await this._sinMapa(e);
        engine.collision.clear();
        world = null;
      }
    }
    if (!world && !DEV) await this._sinMapa({}); // ha faltado el propio programa
    if (!world) {
      const { createTestArena } = await import('./game/TestArena.js');
      world = await createTestArena(engine);
    }
    this.world = world;
    this._archivo = null;
    clearInterval(reloj);
    $('loading-nota').textContent = '';
    if (world.id === this.mapId && !antes) apuntaArchivos(world.id, assets.loaded);
    if (!engine.collision.ready) engine.collision.finalize();
    world.conColision?.();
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
    if (this._hayOtra) this._otraVersion();
    this._prepara();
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
    if (s.mando) this.settings.mando = completaMando(s.mando);
    saveSettings(this.settings);
    if (s.mando) this.mando.ajusta(this.settings.mando);
    const e = this.engine;
    // Solo se reconstruye el pipeline si la calidad cambia de verdad (s.quality es un id: 'low'…'ultra')
    if (s.backend === 'webgpu') { GpuGuard.olvida(); GpuGuard.olvidaWebGPU(); } // el fallo de otras visitas y el de esta pestaña
    if (s.quality && s.quality !== prevQuality) { GpuGuard.olvida(); this._cambiaCalidad(); }
    e.baseFov = this.settings.fov;
    e.setWorldFov(this.settings.fov);
    e.setViewmodelFov(this.settings.vmFov);
    this.audio?.setVolumes?.(this.settings.volumes);
    $('fps').style.display = this.settings.showFps || URLP.has('fps') ? 'block' : 'none';
  }

  /** Cambia la calidad con la pantalla de carga delante: rehace los sombreadores en paralelo y luego captura los reflejos. */
  _cambiaCalidad() {
    const { engine } = this;
    if (!this.compilador?.activo || !this.world) { engine.setQuality(this.settings.quality); return; }
    const previa = this._listo; // la que ya estuviera en marcha: una posterior espera ella a este cambio
    this._recompilando ??= (async () => {
      const avance = tramo(0, 0.8, 'Ajustando la calidad…');
      showLoading('Ajustando la calidad…');
      avance(0);
      try {
        await pinta();
        // lo que el menú prepara por detrás compila para las imágenes intermedias que se van a rehacer: que acabe antes
        const { probes } = engine;
        await previa?.promesa;
        while (probes._capturing) await probes._capturing;
        let hecha, pedida = false;
        do { // si se vuelve a cambiar mientras tanto, otra vuelta
          hecha = this.settings.quality;
          this._sinCapturar = true;
          engine.setQuality(hecha);
          pedida ||= this._sinCapturar === 'pedida';
          this._sinCapturar = false;
          await this.compilador.todo(avance);
        } while (hecha !== this.settings.quality);
        if (pedida) await engine.captureProbes(tramo(0.8, 1, 'Capturando reflejos…'));
      } catch (e) {
        console.error('[main] cambio de calidad', e);
      } finally {
        this._sinCapturar = false;
        this._recompilando = null;
        hideLoading();
      }
    })();
    return this._recompilando;
  }

  // ------------------------------------------------------------------ partida
  async startMatch(opts = {}) {
    try {
      await this._startMatch(opts);
    } catch (e) {
      if (e.corte && !caida) { // sin soldados, o con un arma provisional, no se empieza
        console.warn('[main] despliegue cortado:', e.message);
        this.endSession();
        await this._sinRed();
        this.startMatch(opts);
        return;
      }
      // Si algo falla al desplegar, se informa y se vuelve al menú (sin dejar la pantalla de carga colgada)
      console.error('[main] error al empezar la partida', e);
      this.engine._holdRender = false;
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
    await this._recompilando;
    if (map && map !== this.world?.id) {
      this.menu?.hide();
      await this.switchMap(map);
    }
    // Pantalla de despliegue: tapa la aparición de bots y el precalentamiento de sombreadores
    const lugar = `Desplegando en ${mapInfo(this.world?.id ?? this.mapId).article}…`;
    showLoading(lugar);
    setLoading(0, lugar);
    this.menu?.hide();
    // con la pantalla tapada no se dibuja: solo quitaba tiempo a la carga
    engine._holdRender = true;
    if (this._listo?.world === this.world) { // lo que quede por preparar del menú
      const reloj = setInterval(() => setLoading(0.5 * this._listo.avance, lugar), 100);
      try { await this._listo.promesa; } finally { clearInterval(reloj); }
    }
    await recuperaCortes(); // lo que no llegó mientras se preparaba
    await pinta();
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
    player.ayuda = new AyudaPunteria({ player, combat, collision: engine.collision, mando: this.mando });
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
        setLoading(0.55, lugar);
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
          setLoading(0.6 + 0.2 * (n / total), lugar);
        };
        const m = MODES[mode] || MODES.tdm;
        const total = m.teams ? m.botsPerTeam[0] + m.botsPerTeam[1] : m.bots;
        if (m.teams) {
          const [allies, enemies] = m.botsPerTeam;
          for (let i = 0; i < allies; i++) await spawnBot('A');
          for (let i = 0; i < enemies; i++) await spawnBot('B');
        } else {
          for (let i = 0; i < m.bots; i++) await spawnBot(null);
        }
      } catch (e) {
        if (e.corte) throw e;
        console.error('[main] BotManager falló', e);
        showDevError('BotManager: ' + e.message);
      }
    }

    // armas que se quedan en el suelo
    try { await session.weapons?.preparaSuelo?.((session.bots?.bots || []).map((b) => b.loadout.primary)); } catch (e) {
      if (e.corte) throw e;
      console.error('[main] armas del suelo', e);
    }

    if (hayCortes()) throw Object.assign(new Error('la red se ha cortado al desplegar'), { corte: true });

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
      ...vibraciones(bus, this.mando, player),
    ];
    this._setupClickToPlay();
    match.start();
    mark('match-setup');
    const recoge = session.weapons?.muestraTodas?.();
    session.bots?.assets?.subeTodo?.();
    try { await this.compilador.todo(tramo(0.8, 1, lugar)); } finally { recoge?.(); }
    engine._holdRender = false;
    for (let i = 0; i < 8; i++) await pinta(); // los primeros fotogramas de verdad (caminos de los bots, sondas, sombras) salen lentos: aún tapados
    mark('match-ready');
    this._sueltaViejos();
    engine.guard.comprueba();
    hideLoading();
    // Captura del ratón sin un clic extra: el clic en "Desplegar" sigue contando como gesto del usuario
    // durante unos segundos. Si el navegador no la concede, queda el aviso "Haz clic para jugar".
    if (!engine.input.locked) this._pideCaptura();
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
    if (!DEV && !this.engine.input.locked && !this.mando.activo) el.style.display = 'flex';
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
    this._contexto();
    if (engine.input.locked) engine.input.exitLock(); // se ha pausado con el mando: el ratón tiene que poder usar el menú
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
    this._contexto();
    for (const k of ['Escape', 'KeyP']) engine.input._pressed.delete(k); // la tecla con la que se sale de la pausa no vuelve a pausar
    if (DEV && !this.mando.activo) engine.input.requestLock();
    else this._pideCaptura();
    engine.bus.emit('ui:pause', { paused: false });
  }

  _onMatchEnd() {
    // El HUD muestra la pantalla final; tras unos segundos se vuelve al menú
    this.state = 'ended';
    this._finT = performance.now();
    this._contexto();
    this.engine.input.exitLock();
    clearTimeout(this._finReloj);
    this._finReloj = setTimeout(() => {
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
    clearTimeout(this._finReloj);
    this.endSession();
    this.mando.quema(); // el botón con el que se sale no pulsa nada en el menú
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
