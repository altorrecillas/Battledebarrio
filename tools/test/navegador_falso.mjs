// Un navegador y un juego de mentira con el reloj trucado, para pasar por Equipo.js y Gobernador.js de verdad sin gráfica y sin esperar: una visita
// entera tarda milisegundos. Lo usa calidad_visitas.mjs. Cambia los globales del proceso (reloj, avisos de dibujo, almacenamiento, navegador).
import path from 'node:path'; import { pathToFileURL } from 'node:url';

let ahora = 1000, cola = [], num = 0, bloqueado = false, esperan = [];
const pon = (t, f) => { const id = ++num; cola.push({ t, id, f }); return id; }, oyen = new Set();
export const pantalla = { hz: 60, paso: 0, oculta: false }; // paso: ms a los que redondea la hora el navegador (1 en Firefox y Safari)
export const cajon = new Map(), sesion = new Map(); // almacenamiento local y de la sesión
/** gl: nombre que da WebGL, o null si no hay · info: lo que dice WebGPU, null si no hay, 'cuelga' si no contesta nunca · compatible: WebGPU solo da el modo compatible */
export const equipo = { gl: '', info: null, ua: '', nucleos: 16, pedidas: 0 };
export const RTX = 'ANGLE (NVIDIA, NVIDIA GeForce RTX 3060 (0x00002504) Direct3D11 vs_5_0 ps_5_0, D3D11)';
export const reloj = {
  /** `f`, dentro de tantos segundos. */
  alos: (seg, f) => pon(ahora + seg * 1000, f),
  /** Avanza `seg` segundos (o hasta que se cumpla `para`), dejando correr las promesas entre un aviso y el siguiente. */
  async corre(seg, para = () => false) {
    const fin = ahora + seg * 1000;
    while (!para()) {
      for (let i = 0; i < 6; i++) await null;
      await new Promise((r) => { setImmediate(r); });
      if (para()) break;
      cola.sort((a, b) => a.t - b.t || a.id - b.id);
      const s = cola[0];
      if (!s || s.t > fin) { ahora = Math.max(ahora, fin); break; }
      cola.shift(); ahora = Math.max(ahora, s.t); s.f(ahora);
    }
  },
};
/** Todo como en un ordenador normal con una RTX 3060 y nada guardado. */
export function limpia() {
  cajon.clear(); sesion.clear(); cola = []; esperan = []; oyen.clear(); bloqueado = false;
  Object.assign(pantalla, { hz: 60, paso: 0, oculta: false });
  Object.assign(equipo, { compatible: false, gl: RTX, info: { vendor: 'nvidia', architecture: 'ampere' }, nucleos: 16, pedidas: 0, ua: 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/143.0.0.0 Safari/537.36' });
}
/** Otra visita: se queda lo guardado y se olvida lo que estuviera en marcha. */
export const otraVisita = () => { cola = []; esperan = []; oyen.clear(); };
export const bloquea = () => { bloqueado = true; };
/** La pestaña se ve o deja de verse. */
export const ve = (si) => { pantalla.oculta = !si; for (const f of [...oyen]) f(); if (si) { const e = esperan; esperan = []; for (const f of e) requestAnimationFrame(f); } };

/** Pone el navegador de mentira. Se llama una vez. */
export function monta() {
  const redondea = (t) => (pantalla.paso ? Math.floor(t / pantalla.paso) * pantalla.paso : t), pide = () => { if (bloqueado) throw new Error('almacenamiento bloqueado'); };
  const almacen = (m) => ({ getItem: (k) => { pide(); return m.get(k) ?? null; }, setItem: (k, v) => { pide(); m.set(k, String(v)); }, removeItem: (k) => { pide(); m.delete(k); } });
  Object.defineProperty(globalThis, 'performance', { configurable: true, value: { now: () => redondea(ahora) } });
  Object.assign(globalThis, {
    window: globalThis, innerWidth: 1920, innerHeight: 1080, devicePixelRatio: 1, location: { search: '' }, localStorage: almacen(cajon), sessionStorage: almacen(sesion),
    setTimeout: (f, ms = 0, ...a) => pon(ahora + ms, () => f(...a)), clearTimeout: (id) => { cola = cola.filter((c) => c.id !== id); },
    requestAnimationFrame: (f) => { const T = 1000 / pantalla.hz; if (pantalla.oculta) return esperan.push(f); return pon((Math.floor(ahora / T + 1e-6) + 1) * T, (t) => (pantalla.oculta ? esperan.push(f) : f(redondea(t)))); }, // en una pestaña oculta no hay avisos: llegan al volver a verla
    document: { get hidden() { return pantalla.oculta; }, getElementById: () => null, addEventListener: (_, f) => { oyen.add(f); }, removeEventListener: (_, f) => { oyen.delete(f); },
      createElement: () => ({ getContext: () => (equipo.gl === null ? null : { RENDERER: 1, getExtension: (n) => (/debug/.test(n) ? { UNMASKED_RENDERER_WEBGL: 2 } : null), getParameter: () => equipo.gl }) }) },
  });
  Object.defineProperty(globalThis, 'navigator', { configurable: true, value: { get userAgent() { return equipo.ua; }, platform: 'Win32', maxTouchPoints: 0, get hardwareConcurrency() { return equipo.nucleos; },
    gpu: { requestAdapter: () => { equipo.pedidas++; return equipo.info === 'cuelga' ? new Promise(() => {}) : Promise.resolve(equipo.info && { info: equipo.info, features: new Set(equipo.compatible ? [] : ['core-features-and-limits']) }); } } } });
}

/** Un juego con lo justo. mapa: false = el camino normal, menú sin mapa. js y grafica: ms por fotograma a escala 1, número o función de (calidad, segundo). Devuelve { game, e, eq, tarjetas, … }. */
export async function hazJuego(SRC, { direccion = '', ajustes = {}, js = 5, grafica = 6, cronometro = true, webgpu = true, nivel = 0, perdidas = 0, mapa = true } = {}) {
  const trae = (f) => import(pathToFileURL(path.join(SRC, f))), { Gobernador } = await trae('core/Gobernador.js'), { Equipo } = await trae('core/Equipo.js');
  const oye = {}, val = (v, q) => (typeof v === 'function' ? v(q, ahora / 1000) : v), settings = { quality: 'high', autoQuality: true, carga: 'auto', limite: 0, backend: 'auto', ...ajustes };
  const e = { params: new URLSearchParams(direccion), settings, paused: false, dynScale: 1, tamanos: 0, vueltas: 0, backendName: webgpu ? 'WebGPU' : 'WebGL2', guard: { nivel, perdidas, caida: false }, input: { action: () => false },
    world: { menuCameras: [1, 2, 3, 4], sky: { csm: { cascades: 4, list: [1, 1, 2, 4].map((every, i) => ({ i, every })) } } }, _applySize: () => { e.tamanos++; }, pipeline: Object.create({ render() {} }),
    bus: { on: (ev, f) => { (oye[ev] ??= []).push(f); return () => { oye[ev] = oye[ev].filter((x) => x !== f); }; }, emit: (ev, p) => { for (const f of [...(oye[ev] || [])]) f(p); } } };
  let fn = null, vuelta = 0, libre = 0;
  const G = () => val(grafica, settings.quality) * e.dynScale ** 2;
  const be = { isWebGPUBackend: webgpu, hasTimestamp: cronometro, beginTimer: () => 1, endTimer: () => Promise.resolve({ delta: G() }), beginRender() {} };
  e.renderer = { backend: be, _pipelines: { caches: new Map() }, setAnimationLoop(f) { fn = f; const v = ++vuelta, da = (t) => { if (v !== vuelta || !fn) return; if (ahora >= libre) fn(t); requestAnimationFrame(da); }; if (f) requestAnimationFrame(da); } };
  const bucle = () => { e.vueltas++; if (!e.world) return; if (webgpu) be.beginRender(); e.pipeline.render(); libre = ahora + G(); ahora += val(js, settings.quality); };
  e.gobernador = new Gobernador(e); e.gobernador.conecta(e.renderer);
  e.start = () => { e.renderer.setAnimationLoop(bucle); }; e.stop = () => { e.renderer.setAnimationLoop(null); };
  const mundo = e.world; if (!mapa) e.world = null;
  const game = { engine: e, settings, world: e.world, state: 'boot', cambios: [], _placeMenuCamera() {}, applySettings(s) { Object.assign(settings, s); }, async _cambiaCalidad() { game.cambios.push(settings.quality); e.dynScale = 1; e.gobernador.calidadNueva(); e.bus.emit('engine:quality', {}); } };
  const tarjetas = [], rotulos = [], eq = new Equipo({ settings, params: e.params, pantalla: { pon(t) { rotulos.push(t); }, quita() { rotulos.push(''); } } });
  eq._ui = async () => ({ tarjeta: (t) => tarjetas.push(t), espera: async (t) => { tarjetas.push(t); await t.antes; } });
  const menu = (open) => { game.state = open ? 'menu' : 'playing'; e.bus.emit('ui:menu', { open }); };
  return { game, e, eq, tarjetas, rotulos, menu,
    async arranca() { await eq.antesDeCargar(); eq.conecta(game); if (mapa) await eq.antesDeJugar(); e.start(); menu(true); if (!mapa) await eq.refresco(); },
    /** Lo que hace main.js al desplegar en un mapa que no está cargado. */
    async despliega() { game._desplegando = true; e.stop(); game.world = e.world = mundo; await eq.antesDeJugar(); e.start(); game._desplegando = null; menu(false); },
    /** Una partida de tantos segundos. acaba: false = «Salir al menú» a medias */
    async partida(seg, acaba = true) { menu(false); e.bus.emit('match:start'); const v = e.vueltas; await reloj.corre(seg); const ips = (e.vueltas - v) / seg; if (acaba) { e.bus.emit('match:end', {}); await reloj.corre(12); } menu(true); await reloj.corre(1); return ips; } };
}
/** Corre `f` hasta que acabe o hasta `tope` segundos de reloj trucado. */
export async function hasta(f, tope = 60) { let ya = false, r; const t0 = ahora, p = f().then((x) => { ya = true; r = x; }); await reloj.corre(tope, () => ya); if (ya) await p; return { ya, seg: +((ahora - t0) / 1000).toFixed(1), r }; }
