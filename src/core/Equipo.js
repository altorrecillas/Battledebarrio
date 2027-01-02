// Qué equipo es y con qué calidad se empieza. El nombre de la gráfica aparta lo claramente flojo o bueno; una prueba corta, con el mundo ya
// cargado y antes de dar el mando, decide; y se recuerda. Lo que elija el jugador no se vuelve a tocar.
//
// Nada de lo que se lee aquí sale del navegador: se guarda en su almacenamiento local y, si el jugador pulsa «Copiar informe», en su portapapeles.
//
// La primera mitad es lógica pura (se prueba sin navegador con tools/test/calidad.mjs); la clase Equipo la conecta al juego.
import { clasifica, modeloDe } from './graficas.js';
import { GpuGuard, webgpuEntero } from './GpuGuard.js';
import { NIVELES, CARGA } from './Carga.js';
import { ESCALAS } from './Gobernador.js';

export const CALIDADES = ['low', 'medium', 'high', 'ultra'];
export const NOMBRE = { low: 'Baja', medium: 'Media', high: 'Alta', ultra: 'Ultra' };
export const NOMBRE_CARGA = { completa: 'Completa', aliviada: 'Aliviada', minima: 'Mínima' };
/** Súbelo cuando un cambio de dibujo haga que lo medido antes ya no valga: cada equipo se volverá a medir una vez. */
export const REVISION = 1;
const CLAVE = 'bdb.equipo.v1';
const DE_CLASE = { baja: 'low', media: 'medium', alta: 'high' };

// Presupuestos de la prueba, en ms. Se deja libre un 20 % del fotograma: a 60 imágenes, 13,3; en Baja la meta de la gráfica son 30.
const PRESUPUESTO = { js: 13.3, grafica: { low: 26.7, medium: 13.3, high: 13.3, ultra: 13.3 } };
// En el menú no hay soldados, ni arma, ni disparos: cuánto más cuesta la partida (percentil 90) que las vistas del menú (mediana).
// Sale de una sola tarjeta (RTX 3060 Ti, los dos mapas en Alta): al procesador le cuesta de 2,0 a 2,4 veces más y a la gráfica, lo mismo.
// Es lo primero que hay que afinar con los informes de otros equipos.
export const PARTIDA = { js: 2.2, grafica: 1 };

// ------------------------------------------------------------------------------------------------------------------ lógica pura

const PRUEBAS = ['dev', 'bench', 'matlab', 'cam', 'freecam'];
/**
 * ¿Manda la dirección? Con ?quality=, y en las pruebas y capturas (?dev=1 y parecidos), el juego no elige nada: la calidad es la pedida, o Alta.
 * ?auto=1 deja que elija también en esas direcciones (para probar esto mismo); ?auto=0 lo apaga en cualquiera.
 */
export function mandaLaDireccion(q) {
  if (CALIDADES.includes(q.get('quality')) || q.get('auto') === '0') return true;
  return q.get('auto') !== '1' && PRUEBAS.some((k) => q.has(k));
}

/**
 * Ajustes guardados por versiones que no elegían solas: siempre escribían la calidad, aunque nadie la hubiera tocado. Una distinta de Alta la
 * eligió el jugador y se respeta; Alta sin la marca nueva pasa a automática.
 */
export function migra(guardado) {
  const g = { ...guardado };
  if (!CALIDADES.includes(g.quality)) { delete g.quality; g.autoQuality = true; }
  if (typeof g.autoQuality !== 'boolean') g.autoQuality = g.quality === 'high';
  if (g.carga !== undefined && g.carga !== 'auto' && !NIVELES.includes(g.carga)) delete g.carga;
  if (g.limite !== undefined && g.limite !== 'auto' && !(g.limite >= 0)) delete g.limite;
  return g;
}

/** Ordenador, móvil o tableta. El iPad se hace pasar por un Mac; un portátil con pantalla táctil sigue siendo un ordenador. */
export function tipoDeAparato({ ua = '', plataforma = '', toques = 0, movil = false }) {
  if (/iPad/.test(ua) || (/Mac/.test(plataforma) && toques > 1)) return 'tableta';
  if (/Android/.test(ua)) return /Mobile/.test(ua) || movil ? 'movil' : 'tableta';
  return movil || /iPhone|iPod|Windows Phone|Mobile/.test(ua) ? 'movil' : 'ordenador';
}

export function sistemaDe({ ua = '', plataforma = '' }) {
  if (/Android/.test(ua)) return 'Android';
  if (/iPhone|iPad|iPod/.test(ua)) return 'iOS';
  if (/Windows/.test(ua) || /^Win/.test(plataforma)) return 'Windows';
  if (/Mac/.test(plataforma) || /Mac OS X/.test(ua)) return 'Mac';
  if (/CrOS/.test(ua)) return 'ChromeOS';
  return /Linux|X11/.test(ua + plataforma) ? 'Linux' : 'otro';
}

export function navegadorDe(ua = '') {
  for (const [n, r] of [['Edge', /Edg\/(\d+)/], ['Opera', /OPR\/(\d+)/], ['Samsung', /SamsungBrowser\/(\d+)/], ['Firefox', /Firefox\/(\d+)/], ['Chrome', /Chrom(?:e|ium)\/(\d+)/], ['Safari', /Version\/(\d+).*Safari/]]) {
    const m = r.exec(ua);
    if (m) return `${n} ${m[1]}`;
  }
  return 'otro';
}

/** Con qué se empieza, sin haber medido nada. nivelCpu: navigator.cpuPerformance (1 a 4; 0 o nada = no se sabe). */
export function dePartida({ clase, nucleos = 0, nivelCpu = 0 }) {
  const floja = nivelCpu > 0 ? nivelCpu <= 2 : nucleos > 0 && nucleos <= 4;
  return { calidad: DE_CLASE[clase] ?? 'medium', carga: floja ? 'aliviada' : 'completa' };
}

/** ¿Vale lo que se midió la otra vez? No, si la gráfica es otra, si se dibuja con otro motor (WebGL2 va más lento) o si el juego ya no dibuja igual. */
export const recuerdoVale = (r, nombre, motor) => !!r && r.rev === REVISION && r.motor === motor && modeloDe(r.gpu) === modeloDe(nombre) && ['low', 'medium', 'high'].includes(r.calidad) && NIVELES.includes(r.carga);

/**
 * Qué hacer con lo medido en la prueba corta. js y grafica: medianas en el menú, en ms; grafica null = el navegador no lo dice, y
 * entonces `ms` (lo que pasa entre dos imágenes) solo sirve si va lento y al procesador le sobra más de medio fotograma.
 * lento = tan lento que no ha dado tiempo ni a medirlo: se baja sin mirar quién frena.
 */
export function decide({ calidad, carga, js, grafica = null, ms = 0, hz = 60, lento = false }) {
  const J = js * PARTIDA.js;
  let G = grafica;
  if (G === null && ms > Math.max(1.4 * (1000 / (hz || 60)), 18.5) && js < ms * 0.45) G = ms;
  const tope = PRESUPUESTO.grafica[calidad], g = G === null ? null : G * PARTIDA.grafica;
  const r = { calidad, carga, js: J, grafica: g, baja: false, alivia: false, ofrece: null, suelto: grafica === null && ms > 0 && ms <= (hz >= 48 && hz < 60 ? 1110 / hz : 18.5) };
  if ((lento || J > PRESUPUESTO.js) && carga === 'completa') { r.carga = 'aliviada'; r.alivia = true; }
  if ((lento || (g !== null && g > 1.3 * tope)) && calidad !== 'low') { r.calidad = CALIDADES[CALIDADES.indexOf(calidad) - 1]; r.baja = true; }
  // si le sobra más de la mitad no se sube sola: se ofrece en Ajustes. Ultra pinta más del doble de píxeles que Alta, así que pide más sitio
  else if (g !== null && calidad !== 'ultra' && grafica !== null && g < PRESUPUESTO.grafica.high * (calidad === 'high' ? 0.33 : 0.5)) r.ofrece = CALIDADES[CALIDADES.indexOf(calidad) + 1];
  return r;
}

/** «¿Tu portátil tiene otra gráfica?»: en Windows el navegador usa casi siempre la integrada y no hace caso a lo que pida la página. */
export const quizaDosGraficas = ({ sistema, tipo, marca, integrada }) => sistema === 'Windows' && tipo === 'ordenador' && !!integrada && (marca === 'intel' || marca === 'amd');

const coma = (v, d = 1) => (v === null || v === undefined || !Number.isFinite(v) ? '¿?' : v.toFixed(d).replace('.', ','));
const FRENOS = [['procesador', 'el procesador'], ['grafica', 'la gráfica'], ['ninguno', 'otra cosa'], ['nada', 'nada']];

/** El texto de «Copiar informe». Sin nombre de jugador, ni rutas, ni nada que diga quién es. */
export function redacta(d) {
  const L = [`Battle de Barrio ${d.version || ''} · informe de rendimiento`.replace('  ', ' ')];
  L.push(`Gráfica: ${d.grafica || 'sin nombre'}${d.familia ? ` (${d.familia})` : ''}`);
  L.push(`Equipo: ${d.sistema} · ${d.navegador} · ${d.tipo} · ${d.nucleos || '¿?'} hilos${d.nivelCpu ? ` · procesador de nivel ${d.nivelCpu}` : ''}${d.memoria ? ` · ${d.memoria} GB o más` : ''}`);
  L.push(`Pantalla: ${d.ventana} a ${coma(d.densidad, 2)} · ${d.hz ? `${d.hz} Hz` : 'refresco sin medir'} · se dibuja a ${d.lienzo}`);
  L.push(`Motor: ${d.motor} · calidad ${NOMBRE[d.calidad]}${d.auto ? ' (automática)' : ' (elegida)'} · carga ${NOMBRE_CARGA[d.carga]}${d.cargaAuto ? ' (automática)' : ' (elegida)'} · escala ${coma(d.escala, 2)} · ${d.limite ? `límite de ${Math.round(d.limite)}` : 'sin límite de imágenes'}${d.ritmo ? ' (automático)' : ''}`);
  if (d.prueba) L.push(`Prueba al empezar: procesador ${coma(d.prueba.js)} ms · gráfica ${coma(d.prueba.grafica)} ms · con calidad ${NOMBRE[d.prueba.con]}${d.prueba.motor && d.prueba.motor !== d.motor ? `, en ${d.prueba.motor}` : ''}`);
  const p = d.partida;
  if (p) {
    L.push(`Última partida (${p.mapa}): ${Math.round(p.seg)} s a ${Math.round(1000 / p.media)} imágenes por segundo · media ${coma(p.media)} ms · p50 ${coma(p.p50)} · p90 ${coma(p.p90)} · p99 ${coma(p.p99)} · más de 33 ms: ${p.lentos[0]} · más de 50: ${p.lentos[1]}`);
    L.push(`  procesador: p50 ${coma(p.js[0])}, p90 ${coma(p.js[1])}, p99 ${coma(p.js[2])} ms · gráfica: ${p.grafica ? `${coma(p.grafica[0])}, en lo peor ${coma(p.grafica[1])} ms` : 'sin medir (solo se mira si va lento)'}`);
    const t = FRENOS.reduce((a, [k]) => a + (p.frena[k] || 0), 0);
    if (t) L.push(`  frenó: ${FRENOS.filter(([k]) => p.frena[k]).map(([k, n]) => `${n} ${Math.round((100 * p.frena[k]) / t)} %`).join(' · ')}`);
    L.push(`  cambios: ${p.cambios.length ? p.cambios.map((c) => `a los ${c.s} s, ${c.que} ${c.que === 'escala' ? `${coma(c.de, 2)} → ${coma(c.a, 2)}` : `${c.de} → ${c.a}`} (${c.por === 'grafica' ? 'gráfica' : c.por})`).join('; ') : 'ninguno'} · sombreadores creados jugando: ${p.creados}`);
  }
  L.push(`Texturas: ${d.texturasMB} MB${d.ligeras ? ' (reducidas: faltó memoria de vídeo)' : ''} · dibujos: ${d.dibujos} · triángulos: ${coma(d.triangulos / 1e6, 2)} M · veces que se ha perdido la gráfica: ${d.caidas}`);
  return L.join('\n');
}

// ------------------------------------------------------------------------------------------------------------------ en el navegador

/**
 * Lo que el navegador deja saber del equipo. Abre un lienzo de WebGL de usar y tirar: es quien da el nombre de la gráfica.
 * webgpu: false si el juego no va a usarlo. Entonces ni se toca: hay controladores en los que pedirlo no contesta nunca, y son justo los de quien
 * eligió WebGL2. Por lo mismo tiene un plazo.
 */
export async function identifica(q = new URLSearchParams(), { webgpu = true } = {}) {
  const N = navigator, ua = N.userAgent || '', plataforma = N.userAgentData?.platform || N.platform || '';
  let nombre = '', webgl2 = false, info = null, contesta = true;
  try {
    const gl = document.createElement('canvas').getContext('webgl2', { powerPreference: 'high-performance' });
    if (gl) {
      webgl2 = true;
      const firefox = /Firefox/.test(ua), x = firefox ? null : gl.getExtension('WEBGL_debug_renderer_info'); // Firefox lo da sin extensión y avisa si se pide
      nombre = String((x && gl.getParameter(x.UNMASKED_RENDERER_WEBGL)) || gl.getParameter(gl.RENDERER) || '');
      gl.getExtension('WEBGL_lose_context')?.loseContext();
    }
  } catch { /* sin WebGL */ }
  try {
    // sin WebGL2 no hay nada más con lo que saber si se puede jugar: ahí se espera más
    const a = webgpu && N.gpu ? await Promise.race([N.gpu.requestAdapter({ powerPreference: 'high-performance' }), espera(webgl2 ? 1500 : 8000).then(() => 'tarda')]) : null;
    if (a === 'tarda') { contesta = false; console.warn('[equipo] WebGPU no contesta: se sigue sin preguntarle'); } else if (webgpuEntero(a)) info = { vendor: a.info?.vendor || '', architecture: a.info?.architecture || '', isFallbackAdapter: !!(a.info?.isFallbackAdapter ?? a.isFallbackAdapter) };
  } catch { /* sin WebGPU */ }
  if (q.has('grafica')) nombre = q.get('grafica'); // ?grafica=Intel(R) UHD Graphics 620 · ?nucleos=4: hacerse pasar por otro equipo
  const c = clasifica(nombre, info);
  const id = {
    nombre: nombre.replace(/^ANGLE \((.*)\)$/, '$1').slice(0, 160), familia: info ? [info.vendor, info.architecture].filter(Boolean).join(' ') : '', ...c,
    sistema: sistemaDe({ ua, plataforma }), navegador: navegadorDe(ua), tipo: tipoDeAparato({ ua, plataforma: N.platform || '', toques: N.maxTouchPoints || 0, movil: !!N.userAgentData?.mobile }),
    nucleos: Number(q.get('nucleos')) || N.hardwareConcurrency || 0, nivelCpu: Number(N.cpuPerformance) || 0, memoria: N.deviceMemory || 0,
    motor: webgpu && N.gpu && (info || !contesta) ? 'WebGPU' : 'WebGL2', // con el que se va a dibujar, si no falla nada
  };
  id.nada = !webgl2 && !info; // ni WebGL2 ni WebGPU: el juego no puede ni arrancar
  if (id.nada) id.clase = 'sin';
  return id;
}

const lee = () => { try { return JSON.parse(localStorage.getItem(CLAVE)) || {}; } catch { return {}; } };
const escribe = (o) => { try { localStorage.setItem(CLAVE, JSON.stringify(o)); } catch { /* sin almacenamiento: se vuelve a medir la próxima vez */ } };
const ESPERA_GRAFICA = 120e3;
const espera = (ms) => new Promise((r) => { setTimeout(r, ms); });
const mitad = (l) => [...l].sort((a, b) => a - b)[l.length >> 1];

export class Equipo {
  /**
   * @param {object} o
   * @param {object} o.settings ajustes (se cambia `quality` cuando está en automática)
   * @param {URLSearchParams} o.params
   * @param {{pon:(msg:string)=>void, quita:()=>void}} o.pantalla la pantalla de carga
   */
  constructor({ settings, params, pantalla }) {
    Object.assign(this, { settings, params, pantalla });
    this.manda = mandaLaDireccion(params);
    this.recuerdo = lee();
    this.id = null;
    this.porMedir = false;
    this.pendiente = false; // «Volver a medir» pulsado en plena partida, o sin ningún mapa cargado: en cuanto se pueda
    this.avisos = null; // src/ui/Avisos.js, solo si hace falta
    this.game = null;
  }

  // ---------------------------------------------------------------- arranque
  /** Antes de cargar nada: quién es, con qué calidad se empieza y, si no va a poder jugar, el aviso. */
  async antesDeCargar() {
    const s = this.settings;
    if (this.manda) { // pruebas y capturas: Alta, salvo que la dirección diga otra o el jugador la haya elegido
      if (s.autoQuality !== false) s.quality = 'high';
      return;
    }
    const id = await this._identifica(), vale = recuerdoVale(this.recuerdo, id.nombre, id.motor), de = dePartida(id);
    if (!vale) { const { vistoDos, vistoAparato } = this.recuerdo; this.recuerdo = { vistoDos, vistoAparato }; } // lo demás es de otra gráfica, o de otro motor
    if (await this._avisaAntes(id)) return this.antesDeCargar(); // la gráfica ha vuelto: desde el principio
    this.carga = vale ? this.recuerdo.carga : de.carga;
    if (s.autoQuality !== false) s.quality = vale ? this.recuerdo.calidad : de.calidad;
    this.porMedir = !vale && id.clase !== 'sin'; // con la calidad elegida a mano no se mide, pero si vuelve a Automática hará falta
    console.info(`[equipo] ${id.nombre || 'gráfica sin nombre'}: clase ${id.clase ?? 'desconocida'}${vale ? ', ya medido' : ''} · ${id.nucleos} hilos · calidad ${NOMBRE[s.quality]}${s.autoQuality === false ? ' (elegida)' : ''}, carga ${this.carga}`);
  }

  /** Quién es el equipo, sin preguntar por WebGPU si no se va a usar: porque el jugador puso WebGL2 o porque GpuGuard ha pasado a él. */
  async _identifica() {
    const { escalon, nivel, perdidas } = new GpuGuard(() => {});
    this.reinicio = nivel > 0 || perdidas > 0; // el juego se ha vuelto a arrancar solo
    return (this.id = await identifica(this.params, { webgpu: this.settings.backend !== 'webgl' && !escalon.webgl }));
  }

  /** Motor creado. */
  conecta(game) {
    this.game = game;
    const { engine } = game;
    engine.equipo = this;
    engine.gobernador.munecos = () => game.session?.bots?._munecos;
    if (this.carga) engine.gobernador.empiezaCon(this.carga);
    if (this.manda) return;
    let ronda = false; // «Salir al menú» no avisa de que se acaba la ronda
    engine.bus.on('match:start', () => { ronda = true; });
    engine.bus.on('match:end', () => { ronda = false; this._finDeRonda(); });
    engine.bus.on('ui:menu', (e) => {
      if (!e?.open) return;
      if (ronda) { ronda = false; this._finDeRonda(); }
      this._enElMenu();
    });
    document.addEventListener('visibilitychange', () => this._alMirar());
  }

  /**
   * El mundo está cargado y compilado y la pantalla de carga sigue puesta: se mide, si toca, y se decide. En el camino normal, con el primer mapa
   * al que se juega; los siguientes no esperan nada.
   */
  async antesDeJugar() {
    if (this.game.engine.guard.caida) return; // se ha perdido la gráfica al cargar: en pantalla está el aviso de main.js
    if (this.pendiente) this._resultado = await this.vuelveAMedir(); // se pidió en Ajustes sin mapa: se dice al volver al menú
    else if (this.falta || this.params.has('prueba') && !this._probado) {
      this._probado = true;
      this.pantalla.pon('Midiendo tu equipo…');
      await this._mideYDecide();
    } else await this.refresco();
  }

  /** Mide el refresco de la pantalla si aún no se sabe. No se recuerda de una visita a otra: la pantalla o el ahorro de batería pueden haber cambiado. */
  async refresco() {
    if ((!this.manda || this.params.has('limite')) && !this.game.engine.gobernador.ritmo.hz) await this._refresco();
  }

  /** ¿Falta por medir este equipo? */
  get falta() { return this.porMedir && this.settings.autoQuality !== false; }

  /** Vuelven a mirar la página. Si se cargó en una pestaña de fondo no se pudo medir nada, porque ahí no se dibuja: ahora. */
  _alMirar() {
    const { game } = this, gob = game.engine.gobernador;
    if (document.hidden || game.state !== 'menu' || this.midiendo || game._desplegando) return; // desplegando ya se hace, si toca, al acabar de cargar
    if (this.falta) { if (game.world) this.vuelveAMedir(); } // sin mapa no hay con qué: con el primero que se cargue
    else if (!gob.ritmo.hz) gob.ritmo.vuelveAMedir();
  }

  /** Botón «Volver a medir mi equipo», y lo que se hace solo si la primera vez no se pudo. Devuelve lo que hay que decirle al jugador. */
  async vuelveAMedir() {
    const { game } = this;
    if (this.midiendo || game.engine.guard.caida) return 'Ahora no se puede medir';
    if (game.state !== 'menu') { this.pendiente = true; return 'Se medirá al volver al menú'; }
    if (!game.world) { this.pendiente = true; return 'Se medirá al entrar en el próximo mapa'; }
    const { engine } = game, s = this.settings, gob = engine.gobernador, antes = { calidad: s.quality, carga: NIVELES[gob.reg.carga] };
    this.midiendo = true;
    this.pendiente = false;
    this.pantalla.pon('Midiendo tu equipo…');
    let r = null;
    try {
      await this._identifica();
      await game._listo?.promesa; // lo que el menú prepara por detrás ocupa el procesador
      await game._recompilando;
      engine.stop();
      // en automática se empieza de cero, desde lo que diga el nombre; si la calidad la eligió el jugador, se mide con la suya y no se cambia
      const de = dePartida(this.id);
      gob.empiezaCon(de.carga);
      if (s.autoQuality !== false && !this.manda && s.quality !== de.calidad) { s.quality = de.calidad; await game._cambiaCalidad(); this.pantalla.pon('Midiendo tu equipo…'); }
      r = await this._mideYDecide();
      if (!r) return 'No se ha podido medir: deja la ventana a la vista y vuelve a probar';
      return `Medido: calidad ${NOMBRE[s.quality]}${s.autoQuality === false ? ' (la que elegiste)' : ''} · procesador ${coma(r.medido.js)} ms${r.medido.grafica === null ? '' : ` · gráfica ${coma(r.medido.grafica)} ms`}`;
    } finally {
      if (!engine.guard.caida) { // si se ha perdido la gráfica, la pantalla de carga es la del aviso de main.js
        if (!r) { // sin medida no hay motivo para cambiar nada
          gob.empiezaCon(antes.carga);
          if (s.quality !== antes.calidad) { s.quality = antes.calidad; await game._cambiaCalidad(); }
        }
        engine.start();
        this.pantalla.quita();
      }
      this.midiendo = false;
    }
  }

  async _mideYDecide() {
    const { engine } = this.game, s = this.settings, gob = engine.gobernador;
    const piensa = (x) => decide({ ...x, calidad: s.quality, carga: CARGA.nivel });
    let m = await this.prueba();
    if (!m) { console.info('[equipo] prueba sin acabar: se repetirá'); return null; }
    let r = piensa(m);
    if (r.baja) { // antes de quitar calidad se mide otra vez y manda la mejor: puede ser otro programa usando la gráfica en ese momento
      const otra = await this.prueba();
      if (engine.guard.caida) return null; // iba mal porque se estaba perdiendo la gráfica
      if (otra && (otra.grafica ?? otra.ms) < (m.grafica ?? m.ms)) { m = otra; r = piensa(m); }
    }
    r.medido = { js: +m.js.toFixed(2), grafica: m.grafica === null ? null : +m.grafica.toFixed(2), con: s.quality, motor: engine.backendName };
    console.info(`[equipo] prueba (${Math.round(m.dura)} ms, ${m.n} fotogramas${m.lento ? ', lentísimo' : ''}): procesador ${coma(m.js)} ms, gráfica ${coma(m.grafica)}, entre imágenes ${coma(m.ms)}, pantalla de ${m.hz} Hz → calidad ${NOMBRE[r.calidad]}, carga ${r.carga}`);
    window.__BDB_EQUIPO = { medido: { ...m, con: s.quality }, decide: r };
    if (this.manda) return r; // ?prueba=1 en una dirección que manda: se mide y no se toca nada
    const auto = s.autoQuality !== false;
    this.porMedir = false;
    this._recuerda({ rev: REVISION, gpu: modeloDe(this.id.nombre), motor: engine.backendName, calidad: auto ? r.calidad : this.recomendada, carga: r.carga, ofrece: r.ofrece, suelto: r.suelto, prueba: r.medido });
    if (this._propuesta !== 'hecha') this._propuesta = null; // era para lo que había antes
    gob.empiezaCon(r.carga);
    if (auto && r.baja) { s.quality = r.calidad; await this.game._cambiaCalidad(); } // con su «Ajustando la calidad…». Una sola vez: no se vuelve a medir
    return r;
  }

  /**
   * Para otra visita. Lo medido y lo aprendido (siempre = false) no se guarda si esta va de emergencia, con texturas recortadas o en WebGL2 porque se
   * perdió la gráfica: vale para hoy, no para cuando todo vaya bien.
   */
  _recuerda(o, siempre = false) {
    this.recuerdo = { ...this.recuerdo, ...o };
    const g = this.game?.engine.guard;
    if (siempre || !g || (g.nivel === 0 && g.perdidas < 2)) escribe({ ...lee(), ...o });
  }

  /** Refresco de la pantalla, con el juego parado: catorce avisos del navegador, un cuarto de segundo. */
  async _refresco() {
    const huecos = [];
    if (document.hidden) return;
    await Promise.race([espera(700), new Promise((ok) => { let a = 0, n = 0; const f = (t) => { if (a) huecos.push(t - a); a = t; if (++n > 14) ok(); else requestAnimationFrame(f); }; requestAnimationFrame(f); })]);
    this.game.engine.gobernador.ritmo.mira(huecos);
  }

  /**
   * Dos vistas del menú, 45 fotogramas cada una sin contar los 10 primeros, que en frío salen lentos. null si no se ha podido: la ventana no se ve o
   * se ha perdido la gráfica. lento: va tan mal que en cuatro segundos no han salido ni once imágenes.
   */
  async prueba() {
    const { game } = this, { engine } = game, gob = engine.gobernador, vistas = game.world?.menuCameras?.length || 1;
    if (document.hidden) return null;
    const t0 = performance.now(), grafica = [], js = [], ms = [], menuT = game._menuT;
    let tapada = false, bien = true, lento = false, total = 0;
    const mira = () => { tapada ||= document.hidden; };
    document.addEventListener('visibilitychange', mira);
    gob.escalaEntera(); // si viene de una partida con la resolución rebajada, se mediría de menos
    await this._refresco();
    for (const v of [0, Math.floor(vistas / 2)].slice(0, vistas > 1 ? 2 : 1)) {
      game._menuT = v * 14 + 7;
      game._placeMenuCamera(0);
      const G = [], J = [], M = [], todos = [], desde = performance.now();
      let n = 0, ultimo = desde;
      bien = await Promise.race([espera(4000).then(() => J.length >= 8), new Promise((ok) => {
        const cada = (dt, j) => {
          ultimo = performance.now();
          if (++n > 1) todos.push([dt, j]);
          if (n <= 3 || (n <= 10 && ultimo - desde < 1000)) return; // en un equipo muy lento no se tiran diez fotogramas de medio segundo
          J.push(j);
          M.push(dt);
          if (J.length >= 35) ok(true);
        };
        cada.grafica = (x) => { if (n > 3 && x > 0) G.push(x); };
        gob.cadaVez = cada;
        engine.start();
      })]);
      engine.stop();
      if (!bien) { // o va lentísimo, y siguen saliendo imágenes, o han dejado de salir porque la ventana no se ve
        const d = todos.length >= 2 ? mitad(todos.map((x) => x[0])) : 0;
        lento = !tapada && d > 0 && performance.now() - ultimo < 2.5 * d;
        if (lento) { js.push(mitad(todos.map((x) => x[1]))); ms.push(d); total += todos.length; }
        break;
      }
      await espera(60); // las últimas lecturas de la gráfica llegan tarde
      js.push(mitad(J));
      ms.push(mitad(M));
      total += J.length;
      if (G.length >= 8) grafica.push(mitad(G));
      if (ms[0] > 100) break; // a menos de diez por segundo no hace falta otra vista para saberlo
    }
    gob.cadaVez = null;
    game._menuT = menuT || 0;
    document.removeEventListener('visibilitychange', mira);
    if (!(bien || lento) || tapada || document.hidden || engine.guard.caida) return null;
    const media = (l) => l.reduce((a, b) => a + b, 0) / l.length;
    return { js: media(js), ms: media(ms), grafica: grafica.length === js.length ? Math.max(...grafica) : null, hz: gob.ritmo.hz, n: total, dura: performance.now() - t0, lento };
  }

  // ---------------------------------------------------------------- mientras se juega
  _finDeRonda() {
    const { gobernador: g } = this.game.engine, s = this.settings;
    // la carga con la que ha acabado es la buena para empezar la próxima vez
    const carga = NIVELES[g.reg.cargaBuena];
    if (g.reg.mueveCarga && this.recuerdo.rev && this.recuerdo.carga !== carga) this._recuerda({ carga });
    if (this._propuesta || !g.reg.fondo) return;
    // Si frena la gráfica, una calidad menos. Si es el procesador y ya va con la carga mínima, menos sombras (Media) y, si no, un ritmo parejo
    if (s.autoQuality !== false && s.quality !== 'low' && (g.reg.fondo === 'grafica' || s.quality !== 'medium')) this._propuesta = CALIDADES[CALIDADES.indexOf(s.quality) - 1];
    else if (g.reg.fondo === 'procesador' && s.limite !== 'auto') this._propuesta = 'limite';
  }

  async _enElMenu() {
    const { world } = this.game;
    if (this._resultado) { this._dice(this._resultado); this._resultado = null; return; }
    if (this.pendiente && world) { await espera(50); this._dice(await this.vuelveAMedir()); return; }
    if (this.falta && world && !document.hidden) { await espera(50); await this.vuelveAMedir(); return; } // al cargar no se pudo
    const s = this.settings, q = this._propuesta;
    if (q === 'limite') {
      this._propuesta = 'hecha';
      if (s.limite !== 'auto') (await this._ui()).tarjeta({ texto: 'El procesador va justo y las imágenes salen a saltos. ¿Dejar que el juego elija un ritmo que pueda sostener?', bus: this.game.engine.bus, botones: [['Sí', () => this.game.applySettings({ limite: 'auto' })], ['Ahora no']] });
      return;
    }
    if (q && q !== 'hecha' && s.autoQuality !== false && CALIDADES.indexOf(q) < CALIDADES.indexOf(s.quality)) {
      this._propuesta = 'hecha'; // una vez por visita: si dice que no, no se insiste
      (await this._ui()).tarjeta({ texto: `Este equipo iría más fluido en ${NOMBRE[q]}. ¿Cambiar?`, bus: this.game.engine.bus, botones: [['Cambiar', () => { this.game.applySettings({ quality: q }); this._recuerda({ calidad: q, ofrece: null, suelto: false }); }], ['Ahora no']] });
      return;
    }
    if (this.id && quizaDosGraficas(this.id) && !this.recuerdo.vistoDos) {
      (await this._ui()).tarjeta({ titulo: '¿Tu portátil tiene otra gráfica?', bus: this.game.engine.bus,
        texto: 'El navegador está usando la integrada, que es bastante más lenta. Asigna tu navegador a «Alto rendimiento» en Configuración de Windows → Sistema → Pantalla → Gráficos y reinícialo.',
        botones: [['Entendido', () => this._recuerda({ vistoDos: true }, true)]] });
    }
  }

  async _dice(texto) { (await this._ui()).tarjeta({ texto, bus: this.game.engine.bus, botones: [['Vale']] }); }

  async _ui() { return (this.avisos ??= await import('../ui/Avisos.js')); }

  async _avisaAntes(id) {
    const sin = id.nada || id.clase === 'sin';
    if (!sin && id.tipo === 'ordenador') return;
    // Lo que ya se ha aceptado no se vuelve a preguntar; y si el juego se ha reiniciado solo, menos: se quedaría esperando un clic
    if (!id.nada && (this.reinicio || (!sin && this.recuerdo.vistoAparato))) return;
    const { espera: pide } = await this._ui();
    if (id.nada && (this.reinicio || GpuGuard.reciente)) { // la tenía hace un momento: no son los ajustes, es que el navegador la apaga cuando falla varias veces seguidas
      if (await this._esperaGrafica(pide)) return true;
      await pide({ titulo: 'La tarjeta gráfica ha dejado de responder', sigue: false,
        texto: 'Ha fallado varias veces seguidas y el navegador la ha apagado. Ciérralo del todo, con todas sus ventanas, vuelve a abrirlo y entra otra vez.' });
    } else if (sin) {
      await pide({ titulo: 'Sin aceleración gráfica', sigue: !id.nada,
        texto: `Tu navegador ${id.nada ? 'no puede usar' : 'está dibujando sin'} la tarjeta gráfica${id.nada ? ', y el juego la necesita' : ' y así el juego iría a tirones'}. En Chrome o Edge: Configuración → Sistema → «Usar aceleración por hardware» (o «por gráficos»), y reinicia el navegador. En Firefox: Ajustes → Rendimiento. Si ya está puesta, actualiza el controlador de la tarjeta.` });
    } else {
      await pide({ titulo: 'Hace falta teclado y ratón', sigue: true,
        texto: `Battle de Barrio aún no se puede jugar con los dedos, y cargar un mapa son unos 200 MB. Ábrelo en un ordenador${id.tipo === 'tableta' ? ', o sigue si tienes conectados un teclado y un ratón' : ''}.` });
      this._recuerda({ vistoAparato: true }, true);
    }
  }

  /** El navegador la devuelve al cabo de un rato, o cuando el controlador acaba de reiniciarse: se le pregunta cada diez segundos, dos minutos. → true si vuelve */
  async _esperaGrafica(pide) {
    const hasta = performance.now() + ESPERA_GRAFICA;
    do {
      await pide({ titulo: 'Esperando a la tarjeta gráfica', boton: 'Reintentar', antes: espera(10e3),
        texto: 'Ha dejado de responder y puede tardar un par de minutos en volver. El juego lo comprueba solo y seguirá en cuanto pueda.' });
      if (!(await this._identifica()).nada) return true;
    } while (performance.now() < hasta);
    return false;
  }

  // ---------------------------------------------------------------- Ajustes
  /** Calidad que elige la automática en este equipo. */
  get recomendada() { return CALIDADES.includes(this.recuerdo.calidad) ? this.recuerdo.calidad : dePartida(this.id || {}).calidad; }

  /** «A tu equipo le sobra»: la calidad que podría probar a mano, o null. Se midió con la que hubiera entonces: solo vale si mejora la de ahora. */
  get ofrece() {
    const { ofrece: o } = this.recuerdo, { quality, autoQuality } = this.settings;
    return autoQuality !== false && CALIDADES.indexOf(o) > CALIDADES.indexOf(quality) ? o : null;
  }

  /** Va suelto en Media, pero ni se sabe qué gráfica es (Firefox y Safari la disfrazan) ni el navegador deja medirla: puede que dé para Alta. */
  get quizaMas() { return this.settings.autoQuality !== false && this.settings.quality === 'medium' && !!this.id?.disfrazado && !!this.recuerdo.suelto; }

  async informe() {
    const { engine } = this.game, g = engine.gobernador, e = engine.stats(), id = this.id ?? await this._identifica(), s = this.settings, p = g.partida, c = engine.renderer.domElement;
    return redacta({
      version: document.getElementById('version')?.textContent, grafica: id.nombre, familia: id.familia, sistema: id.sistema, navegador: id.navegador, tipo: id.tipo, nucleos: id.nucleos, nivelCpu: id.nivelCpu, memoria: id.memoria,
      ventana: `${innerWidth}×${innerHeight}`, densidad: devicePixelRatio, hz: g.ritmo.hz, lienzo: `${c.width}×${c.height}`, motor: engine.backendName, calidad: s.quality, auto: s.autoQuality !== false, carga: CARGA.nivel,
      cargaAuto: g.reg.mueveCarga, escala: ESCALAS[g.reg.escala], limite: g.limite, ritmo: g.auto, prueba: this.recuerdo.prueba,
      partida: p?.ms.n > 60 ? { mapa: engine.world?.name || '', seg: p.ms.suma / 1000, media: p.ms.media, p50: p.ms.p(0.5), p90: p.ms.p(0.9), p99: p.ms.p(0.99), lentos: p.ms.lentos, js: [p.js.p(0.5), p.js.p(0.9), p.js.p(0.99)],
        grafica: p.grafica.n ? [p.grafica.p(0.5), p.grafica.p(1)] : null, frena: p.frena, cambios: p.cambios, creados: p.creados } : null,
      texturasMB: e.texturesMB, ligeras: engine.guard.nivel > 0, dibujos: e.drawCalls, triangulos: e.triangles, caidas: engine.guard.perdidas,
    });
  }
}
